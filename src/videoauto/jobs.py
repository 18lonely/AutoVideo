"""Job = một video. Trạng thái job chỉ được thay đổi qua module này, nên mọi agent đi đúng một quy trình.

Thư mục job:
  jobs/<id>/state.json     trạng thái các bước (KHÔNG sửa tay)
  jobs/<id>/events.jsonl   nhật ký: agent nào làm bước nào, lúc nào
  jobs/<id>/.lock          khoá: agent nào đang giữ job
  jobs/<id>/input/ work/ public/ renders/ audio/
"""
from __future__ import annotations

import os
import secrets
import socket
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .config import settings
from .pipeline import Pipeline, Step, load_pipeline
from .schemas import schema_path, validate_file
from .util import VAError, append_jsonl, now_iso, parse_iso, read_json, slugify, write_json_atomic

AGENT_KINDS = ("claude", "codex", "antigravity", "deepseek", "human")
JOB_SUBDIRS = ("input", "work", "public", "renders", "audio")


# ---------------------------------------------------------------- agent id

def new_agent_id(kind: str) -> str:
    kind = kind.lower().strip()
    if kind not in AGENT_KINDS:
        raise VAError(f"Loại agent lạ: {kind}. Dùng một trong: {', '.join(AGENT_KINDS)}")
    return f"{kind}-{secrets.token_hex(2)}"


def check_agent_id(agent: str | None) -> str:
    agent = agent or os.environ.get("VA_AGENT")
    if not agent:
        raise VAError("Thiếu --agent. Lấy ID một lần mỗi phiên: `va agent-id <claude|codex|antigravity|deepseek>`")
    if agent.split("-", 1)[0] not in AGENT_KINDS:
        raise VAError(f"Agent ID '{agent}' không hợp lệ. Lấy ID bằng `va agent-id <loại>`")
    return agent


# ---------------------------------------------------------------- paths / state

def job_dir(job_id: str) -> Path:
    d = settings().jobs_dir / job_id
    if not (d / "state.json").exists():
        raise VAError(f"Không có job '{job_id}'. Xem danh sách: `va job list`")
    return d


def load_state(job_id: str) -> dict[str, Any]:
    return read_json(job_dir(job_id) / "state.json")


def _save_state(job_id: str, state: dict[str, Any]) -> None:
    state["updated_at"] = now_iso()
    write_json_atomic(job_dir(job_id) / "state.json", state)


def log_event(job_id: str, agent: str, event: str, **data: Any) -> None:
    append_jsonl(job_dir(job_id) / "events.jsonl", {"at": now_iso(), "agent": agent, "event": event, **data})


def read_events(job_id: str) -> list[dict[str, Any]]:
    p = job_dir(job_id) / "events.jsonl"
    if not p.exists():
        return []
    import json
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def create_job(pipeline_id: str, title: str, agent: str) -> dict[str, Any]:
    agent = check_agent_id(agent)
    pipe = load_pipeline(pipeline_id)
    root = settings().jobs_dir
    root.mkdir(parents=True, exist_ok=True)
    job_id = f"{datetime.now():%Y%m%d-%H%M%S}-{slugify(title)}-{secrets.token_hex(2)}"
    d = root / job_id
    d.mkdir()
    for sub in JOB_SUBDIRS:
        (d / sub).mkdir()
    state = {
        "id": job_id,
        "title": title,
        "pipeline": pipe.id,
        "pipeline_version": pipe.version,
        "created_at": now_iso(),
        "created_by": agent,
        "steps": {s.id: {"status": "pending"} for s in pipe.steps},
        "current": pipe.steps[0].id,
    }
    write_json_atomic(d / "state.json", state)
    log_event(job_id, agent, "job.created", pipeline=pipe.id, title=title)
    claim(job_id, agent)
    return state


def list_jobs() -> list[dict[str, Any]]:
    root = settings().jobs_dir
    if not root.exists():
        return []
    out = []
    for d in sorted(root.iterdir()):
        sf = d / "state.json"
        if sf.exists():
            st = read_json(sf)
            lock = _read_lock(d)
            out.append({"id": st["id"], "title": st["title"], "pipeline": st["pipeline"],
                        "current": st.get("current"), "locked_by": lock["agent"] if lock else None})
    return out


# ---------------------------------------------------------------- lock

def _read_lock(d: Path) -> dict[str, Any] | None:
    p = d / ".lock"
    if not p.exists():
        return None
    try:
        return read_json(p)
    except (ValueError, OSError):
        return None


def _is_stale(lock: dict[str, Any]) -> bool:
    beat = parse_iso(lock.get("heartbeat") or lock["acquired_at"])
    return datetime.now(beat.tzinfo) - beat > timedelta(minutes=settings().lock_stale_minutes)


def claim(job_id: str, agent: str, force: bool = False) -> dict[str, Any]:
    agent = check_agent_id(agent)
    d = job_dir(job_id)
    p = d / ".lock"
    info = {"agent": agent, "host": socket.gethostname(), "pid": os.getpid(),
            "acquired_at": now_iso(), "heartbeat": now_iso()}
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            import json
            json.dump(info, f, ensure_ascii=False)
        log_event(job_id, agent, "lock.claimed")
        return info
    except FileExistsError:
        cur = _read_lock(d)
        if cur and cur.get("agent") == agent:
            cur["heartbeat"] = now_iso()
            write_json_atomic(p, cur)
            return cur
        if cur is None or force or _is_stale(cur):
            write_json_atomic(p, info)
            log_event(job_id, agent, "lock.taken_over", previous=cur, forced=force)
            return info
        raise VAError(
            f"Job đang được agent '{cur['agent']}' giữ (heartbeat {cur.get('heartbeat')}). "
            f"Không làm job này. Khoá tự hết hạn sau {settings().lock_stale_minutes} phút không hoạt động; "
            f"chỉ dùng --force khi người dùng xác nhận agent kia đã dừng."
        )


def release(job_id: str, agent: str) -> None:
    agent = check_agent_id(agent)
    d = job_dir(job_id)
    cur = _read_lock(d)
    if cur and cur.get("agent") != agent:
        raise VAError(f"Khoá đang thuộc về '{cur['agent']}', không phải '{agent}'")
    (d / ".lock").unlink(missing_ok=True)
    log_event(job_id, agent, "lock.released")


def require_lock(job_id: str, agent: str) -> None:
    """Mọi thao tác ghi đều phải giữ khoá. Gọi lại = gia hạn heartbeat."""
    d = job_dir(job_id)
    cur = _read_lock(d)
    if cur is None:
        raise VAError(f"Chưa giữ khoá job. Chạy: va claim {job_id} --agent {agent}")
    if cur.get("agent") != agent:
        raise VAError(f"Job đang do '{cur['agent']}' giữ, '{agent}' không được ghi. Chạy `va claim` nếu khoá đã hết hạn.")
    cur["heartbeat"] = now_iso()
    write_json_atomic(d / ".lock", cur)


# ---------------------------------------------------------------- steps

def _pipeline_for(state: dict[str, Any]) -> Pipeline:
    pipe = load_pipeline(state["pipeline"])
    if pipe.version != state["pipeline_version"]:
        raise VAError(f"Job tạo với pipeline {pipe.id} v{state['pipeline_version']}, hiện là v{pipe.version}. "
                      "Cần migrate job trước khi làm tiếp.")
    return pipe


def next_step(job_id: str) -> Step | None:
    state = load_state(job_id)
    pipe = _pipeline_for(state)
    for s in pipe.steps:
        if state["steps"][s.id]["status"] == "pending":
            return s
    return None


def describe_next(job_id: str, agent: str | None = None) -> dict[str, Any]:
    from .feedback import unread
    learn = {"learn": f"Người dùng đã tự sửa timeline ({n} lần lưu) mà chưa rút kinh nghiệm: đọc "
                      f".agents/skills/learn-from-edits/SKILL.md rồi chạy `va feedback {job_id}`"} \
        if (n := unread(job_id)) else {}
    state = load_state(job_id)
    step = next_step(job_id)
    d = job_dir(job_id)
    if step is None:
        return {"job": job_id, "done": True, "message": "Tất cả các bước đã xong.",
                "outputs": [str(d / "renders" / "final.mp4")], **learn}
    pipe = _pipeline_for(state)
    agent_s = agent or "<agent-id>"
    return {
        "job": job_id,
        "done": False,
        "step": step.id,
        "title": step.title,
        "position": f"{pipe.index(step.id) + 1}/{len(pipe.steps)}",
        "skill": step.skill,
        "skill_path": f".agents/skills/{step.skill}/SKILL.md" if step.skill else None,
        "instructions": step.instructions.strip(),
        "produces": [str(d / p) for p in step.produces],
        "schema": str(schema_path(step.schema_name)) if step.schema_name else None,
        "gate": step.gate,
        "implemented": step.implemented,
        "optional": step.optional,
        "command": step.command.format(job=job_id, agent=agent_s) if step.command else None,
        "finish_with": (f"va step done {job_id} {step.id} --agent {agent_s}"
                        + (" --approved-by user" if step.gate == "user" else "")),
        **learn,
    }


def _expect_current(job_id: str, step_id: str) -> Step:
    step = next_step(job_id)
    if step is None:
        raise VAError("Job đã hoàn tất, không còn bước nào.")
    if step.id != step_id:
        raise VAError(f"Sai thứ tự: bước hiện tại là '{step.id}', không phải '{step_id}'. "
                      f"Xem `va next {job_id}`. Muốn làm lại bước cũ thì dùng `va step reopen`.")
    return step


def complete_step(job_id: str, step_id: str, agent: str, approved_by: str | None = None,
                  note: str = "") -> dict[str, Any]:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    step = _expect_current(job_id, step_id)
    d = job_dir(job_id)
    missing = [p for p in step.produces if not (d / p).exists()]
    if missing:
        raise VAError(f"Bước '{step_id}' chưa tạo đủ file: {', '.join(missing)} (trong {d})")
    if step.schema_name:
        validate_file(step.schema_name, d / step.produces[0])
    if step.gate == "user":
        if approved_by != "user":
            raise VAError(f"Bước '{step_id}' cần người dùng duyệt. Hỏi người dùng; chỉ khi họ đồng ý mới chạy lại "
                          f"với --approved-by user.")
    state = load_state(job_id)
    state["steps"][step_id] = {"status": "done", "by": agent, "at": now_iso(),
                               "approved_by": approved_by, "note": note}
    _advance(job_id, state)
    log_event(job_id, agent, "step.done", step=step_id, approved_by=approved_by, note=note)
    return describe_next(job_id, agent)


def skip_step(job_id: str, step_id: str, agent: str, reason: str) -> dict[str, Any]:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    step = _expect_current(job_id, step_id)
    if not step.optional:
        raise VAError(f"Bước '{step_id}' bắt buộc, không được bỏ qua.")
    if not reason.strip():
        raise VAError("Cần --reason khi bỏ qua bước.")
    state = load_state(job_id)
    state["steps"][step_id] = {"status": "skipped", "by": agent, "at": now_iso(), "note": reason}
    _advance(job_id, state)
    log_event(job_id, agent, "step.skipped", step=step_id, reason=reason)
    return describe_next(job_id, agent)


def reopen_step(job_id: str, step_id: str, agent: str, reason: str) -> dict[str, Any]:
    """Mở lại một bước đã xong (để sửa). Mọi bước sau nó cũng quay về pending."""
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    if not reason.strip():
        raise VAError("Cần --reason khi mở lại bước.")
    state = load_state(job_id)
    pipe = _pipeline_for(state)
    idx = pipe.index(step_id)
    for s in pipe.steps[idx:]:
        if state["steps"][s.id]["status"] != "pending":
            state["steps"][s.id] = {"status": "pending", "reopened_from": state["steps"][s.id]}
    _advance(job_id, state)
    log_event(job_id, agent, "step.reopened", step=step_id, reason=reason)
    return describe_next(job_id, agent)


def _advance(job_id: str, state: dict[str, Any]) -> None:
    pipe = _pipeline_for(state)
    state["current"] = next((s.id for s in pipe.steps if state["steps"][s.id]["status"] == "pending"), None)
    _save_state(job_id, state)
