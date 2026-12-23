"""Chấm chất lượng: video agent dựng giống bản người dùng dựng đến đâu, và agent có theo đúng quy trình không.

Một bài kiểm tra (evals/cases/<tên>.json) = footage gốc + bản người dùng đã dựng + nền tảng và brief người dùng đã duyệt.
`start` tạo job từ bài đó, agent làm như video thường, `score` so bản render với bản của người dùng rồi ghi vào
evals/results.jsonl kèm phiên bản skill, để biết sửa skill xong thì tốt lên hay kém đi.
Điểm chỉ đo được phần máy so được. Đẹp hay không vẫn phải người xem.
"""
from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from statistics import mean
from typing import Any

from . import style, transcribe
from .agents_sync import _tree_hashes
from .config import ROOT, settings
from .jobs import check_agent_id, complete_step, create_job, job_dir, list_jobs, load_state, log_event, read_events
from .pipeline import load_pipeline
from .schemas import EvalCase, validate_file
from .util import VAError, append_jsonl, now_iso, parse_iso, read_json, write_json_atomic

VIDEOS = (".mp4", ".mov", ".mkv", ".webm", ".m4v")
WEIGHTS = {"words_kept": 3, "order": 2, "rhythm": 2, "duration": 1, "speech_rate": 1, "colour": 1}
FAST_APPROVAL_SEC = 15  # người dùng không thể đọc và trả lời nhanh hơn mức này


def evals_dir() -> Path:
    return ROOT / "evals"


# ---------------------------------------------------------------- bài kiểm tra

def load_case(name: str) -> EvalCase:
    p = evals_dir() / "cases" / f"{name}.json"
    if not p.exists():
        raise VAError(f"Không có bài '{name}'. Có: {', '.join(c['case'] for c in cases()) or '(chưa có)'}")
    return validate_file("eval_case", p)  # type: ignore[return-value]


def reference(name: str, case: EvalCase) -> Path:
    p = Path(case.final)
    if p.is_file():
        return p
    found = sorted(x for x in p.glob("*") if x.suffix.lower() in VIDEOS) if p.is_dir() else []
    if len(found) != 1:
        raise VAError(f"Bài '{name}': cần đúng 1 video bản dựng của người dùng ở {p}, đang có {len(found)}")
    return found[0]


def cases() -> list[dict[str, Any]]:
    """Bài đã có, và thư mục trong kho đủ raw/final mà chưa viết thành bài."""
    out = [{"case": p.stem, "ready": True} for p in sorted((evals_dir() / "cases").glob("*.json"))]
    known = {c["case"] for c in out}
    root = settings().asset_root / "eval"
    for d in sorted(x for x in root.iterdir() if x.is_dir()) if root.exists() else []:
        if d.name not in known and all((d / k).is_dir() and any((d / k).iterdir()) for k in ("raw", "final")):
            out.append({"case": d.name, "ready": False, "raw": str(d / "raw"), "final": str(d / "final"),
                        "todo": f"viết evals/cases/{d.name}.json (skill quality-eval)"})
    return out


def _version() -> dict[str, str]:
    """Phiên bản mã và skill lúc chấm."""
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    import hashlib
    skills = json.dumps(_tree_hashes(ROOT / ".agents" / "skills"), sort_keys=True)
    return {"commit": r.stdout.strip() or "?", "skills": hashlib.sha1(skills.encode()).hexdigest()[:8]}


def start(name: str, agent: str) -> dict[str, Any]:
    """Tạo job làm bài kiểm tra. Nền tảng và brief lấy từ bài (người dùng đã duyệt khi viết bài)."""
    agent = check_agent_id(agent)
    case = load_case(name)
    reference(name, case)
    if not Path(case.raw).exists():
        raise VAError(f"Bài '{name}': không thấy footage gốc ở {case.raw}")
    job = create_job("footage", f"Eval {name}", agent)["id"]
    d = job_dir(job)
    write_json_atomic(d / "eval.json", {"case": name, **_version()})
    write_json_atomic(d / "platform.json", case.platform.model_dump())
    write_json_atomic(d / "brief.json", case.brief.model_copy(update={"inputs": [case.raw]}).model_dump())
    for step in ("platform", "brief"):
        complete_step(job, step, agent, approved_by="user", note=f"theo bài kiểm tra {name}")
    return {"job": job, "case": name, "next": f"va next {job} --agent {agent}",
            "rules": "Không mở bản dựng của người dùng trước khi chấm. Làm đến hết bước qa rồi chạy `va eval score`."}


# ---------------------------------------------------------------- chấm điểm

def _lines(m: dict[str, Any]) -> list[str]:
    return [x.split(" | ", 1)[1] for x in (m["sound"] or {}).get("text", [])]


def _ratio(a: float, b: float) -> float:
    return 100.0 if a == b else 100 * min(a, b) / max(a, b)


def _f1(hit: float, a: int, b: int) -> float:
    return 200 * hit / (a + b) if a + b else 0.0


def _only_in(lines: list[str], other: list[str]) -> list[str]:
    """Câu mà bên kia gần như không có (so cụm 3 âm tiết, nên nghe nhầm vài chữ vẫn nhận ra)."""
    def grams(ws: list[str]) -> list[tuple[str, ...]]:
        return [tuple(ws[i:i + 3]) for i in range(len(ws) - 2)]  # câu dưới 3 âm tiết: quá ngắn để kết luận
    there = set(grams([w for x in other for w in transcribe._norm(x)]))
    return [x for x in lines if (g := grams(transcribe._norm(x))) and sum(k in there for k in g) < 0.4 * len(g)]


def compare(mine: dict[str, Any], ref: dict[str, Any]) -> dict[str, Any]:
    """So hai kết quả của `style.measure`. Mỗi mục 0–100, 100 = giống bản người dùng."""
    s: dict[str, float] = {"duration": _ratio(mine["duration"], ref["duration"]),
                           "rhythm": _ratio(mine["rhythm"]["cuts_per_min"], ref["rhythm"]["cuts_per_min"]),
                           "colour": max(0.0, 100 - 400 * mean(abs(mine["colour"][k] - ref["colour"][k]) for k in ref["colour"]))}
    a, b = ([w for x in _lines(m) for w in transcribe._norm(x)] for m in (mine, ref))
    out: dict[str, Any] = {}
    if b:
        s["words_kept"] = _f1(sum((Counter(a) & Counter(b)).values()), len(a), len(b))
        s["order"] = _f1(sum(x.size for x in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()), len(a), len(b))
        s["speech_rate"] = _ratio((mine["sound"] or {}).get("words_per_sec", 0), ref["sound"]["words_per_sec"])
        out = {"dropped": _only_in(_lines(ref), _lines(mine)), "extra": _only_in(_lines(mine), _lines(ref))}
    total = sum(v * WEIGHTS[k] for k, v in s.items()) / sum(WEIGHTS[k] for k in s)
    return {"total": round(total, 1), "scores": {k: round(s[k], 1) for k in WEIGHTS if k in s}, **out}


def _facts(m: dict[str, Any]) -> dict[str, Any]:
    return {"duration": m["duration"], "cuts_per_min": m["rhythm"]["cuts_per_min"], "shot_median_sec": m["rhythm"]["shot_median_sec"],
            "words_per_sec": (m["sound"] or {}).get("words_per_sec"), **m["colour"], "sheets": m["sheets"]}


def score(job_id: str, agent: str, note: str = "") -> dict[str, Any]:
    """Chấm bản render của job làm bài kiểm tra, ghi một dòng vào evals/results.jsonl."""
    agent = check_agent_id(agent)
    d = job_dir(job_id)
    if not (d / "eval.json").exists():
        raise VAError(f"Job này không phải bài kiểm tra. Tạo bằng `va eval start <bài>`; bài có: {', '.join(c['case'] for c in cases())}")
    info = read_json(d / "eval.json")
    if load_state(job_id)["steps"]["qa"]["status"] != "done":
        raise VAError("Làm xong bước qa rồi mới chấm")
    videos = [p for p in (d / "renders" / "preview.mp4", d / "renders" / "final.mp4") if p.exists()]
    video = max(videos, key=lambda p: p.stat().st_mtime)
    case = load_case(info["case"])
    lang = case.platform.language
    ref = style.measure(str(reference(info["case"], case)), f"eval-{info['case']}-nguoi-dung", lang)
    mine = style.measure(str(video), f"eval-{job_id}", lang)
    result = compare(mine, ref)
    checks = process(job_id)["problems"]
    makers = sorted({e["agent"].split("-")[0] for e in read_events(job_id) if e["event"] == "step.done"})
    old = [r for r in _results() if r["case"] == info["case"]]
    row = {"at": now_iso(), "case": info["case"], "job": job_id, "agents": makers, "commit": info["commit"], "skills": info["skills"],
           "total": result["total"], "scores": result["scores"], "process_problems": len(checks), "note": note}
    append_jsonl(evals_dir() / "results.jsonl", row)
    log_event(job_id, agent, "tool.eval", total=result["total"])
    return {**result, "previous_total": old[-1]["total"] if old else None, "process_problems": checks,
            "mine": _facts(mine), "user_version": _facts(ref)}


def _results() -> list[dict[str, Any]]:
    p = evals_dir() / "results.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def report() -> dict[str, list[str]]:
    """Điểm qua các lần chấm của từng bài: phiên bản skill nào, agent nào, tăng hay giảm mục nào."""
    out: dict[str, list[str]] = {}
    last: dict[str, dict[str, Any]] = {}
    for r in _results():
        was = last.get(r["case"])
        moves = [f"{k} {r['scores'][k] - was['scores'][k]:+.0f}" for k in r["scores"] if was and k in was["scores"]
                 and abs(r["scores"][k] - was["scores"][k]) >= 5]
        change = f" ({r['total'] - was['total']:+.1f})" if was else ""
        out.setdefault(r["case"], []).append(" | ".join(x for x in (
            r["at"][:16], ",".join(r["agents"]), f"skill {r['skills']}", f"{r['total']}{change}", ", ".join(moves),
            f"{r['process_problems']} lỗi quy trình" if r["process_problems"] else "", r["note"]) if x))
        last[r["case"]] = r
    return out


# ---------------------------------------------------------------- quy trình

def _seconds(a: str, b: str) -> float:
    return (parse_iso(b) - parse_iso(a)).total_seconds()


def process(job_id: str) -> dict[str, Any]:
    """Dấu hiệu làm sai quy trình, đọc từ events.jsonl. Thứ tự bước và khoá thì chính `va` đã chặn, ở đây tìm chỗ `va` không chặn được."""
    gates = {s.id for s in load_pipeline(load_state(job_id)["pipeline"]).steps if s.gate == "user"}
    preset = (job_dir(job_id) / "eval.json").exists()  # bài kiểm tra: nền tảng và brief đã duyệt sẵn
    problems = []
    qa_ok: bool | None = None
    prev = qa_done = None
    for e in read_events(job_id):
        kind, step, at = e["event"], e.get("step"), e["at"][5:16].replace("T", " ")
        human = e["agent"].startswith("human")
        if kind == "tool.qa":
            qa_ok = e["passed"]
        elif kind == "tool.render.done" or (kind == "step.reopened" and step == "timeline"):
            qa_ok = None  # bản mới, phải kiểm tra lại
        elif kind == "tool.render.start" and not e.get("preview") and qa_done and _seconds(qa_done, e["at"]) < FAST_APPROVAL_SEC:
            problems.append(f"{at} {e['agent']} render bản cuối chỉ sau {_seconds(qa_done, e['at']):.0f} giây kể từ lúc QA xong: người dùng đã xem bản xem trước chưa?")
        elif kind == "lock.taken_over" and e.get("forced") and not human:
            problems.append(f"{at} {e['agent']} chiếm khoá bằng --force: người dùng đã xác nhận agent kia dừng chưa?")
        elif kind == "step.done" and not human:
            note = e.get("note") or ""
            if step == "qa":
                qa_done = e["at"]
                if not qa_ok:
                    problems.append(f"{at} {e['agent']} cho qua bước qa khi `va qa` {'báo lỗi' if qa_ok is False else 'chưa chạy trên bản render mới nhất'}")
                if not note.strip():
                    problems.append(f"{at} {e['agent']} không ghi đã xem khung hình ở bước qa")
            if step in gates and not (preset and step in ("platform", "brief")):
                wait = _seconds(prev, e["at"]) if prev else 0
                if re.search(r"(không|khong) (duyệt|duyet)|agent cho qua", note, re.I):
                    problems.append(f"{at} {e['agent']} tự duyệt bước {step} (ghi chú: {note[:80]})")
                elif wait < FAST_APPROVAL_SEC and step != "render_final":  # bản cuối: duyệt trước khi render, xét ở trên
                    problems.append(f"{at} {e['agent']} ghi người dùng duyệt bước {step} chỉ sau {wait:.0f} giây")
        prev = e["at"]
    return {"job": job_id, "problems": problems}


def process_all() -> dict[str, list[str]]:
    return {j["id"]: p for j in list_jobs() if (p := process(j["id"])["problems"])}
