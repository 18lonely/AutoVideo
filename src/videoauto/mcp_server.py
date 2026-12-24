"""MCP server: cùng chức năng với CLI `va`, cho agent nào thích gọi tool qua MCP.

Hai đường (CLI và MCP) gọi chung một code, nên kết quả luôn giống nhau.
"""
from __future__ import annotations

from typing import Any

import functools

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import doctor as _doctor
from . import captions as _captions
from . import jobs, media, render as _render, schemas
from . import timeline as _timeline
from .config import platforms_config
from .pipeline import list_pipelines, load_pipeline
from .util import VAError

mcp = MCPServer(
    "videoauto",
    instructions="Điều phối dựng video VideoAuto. Đọc AGENTS.md ở thư mục gốc dự án trước khi dùng. "
                 "Luôn gọi next_step để biết bước hiện tại; không nhảy bước.",
)


def tool(fn):
    """Đăng ký tool MCP; lỗi nghiệp vụ (VAError) được trả nguyên văn cho agent để nó tự sửa."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except VAError as e:
            raise ToolError(str(e)) from e
    return mcp.tool()(wrapper)


@tool
def agent_id(kind: str) -> dict[str, str]:
    """Tạo Agent ID cho phiên (kind: claude|codex|antigravity|deepseek|human). Gọi một lần đầu phiên."""
    return {"agent_id": jobs.new_agent_id(kind)}


@tool
def doctor() -> dict[str, Any]:
    """Kiểm tra công cụ, GPU, bộ mã hoá, ổ đĩa."""
    return _doctor.run_doctor()


@tool
def platforms() -> dict[str, Any]:
    """Danh sách nền tảng/ngôn ngữ để đưa người dùng chọn (không tự chọn thay)."""
    cfg = platforms_config()
    return {"platforms": [{"id": k, **v} for k, v in cfg["platforms"].items()], "languages": cfg["languages"]}


@tool
def pipelines() -> list[dict[str, Any]]:
    """Các loại video và các bước của từng loại."""
    return [{"id": p.id, "name": p.name, "steps": [s.id for s in p.steps]}
            for p in (load_pipeline(x) for x in list_pipelines())]


@tool
def job_new(pipeline: str, title: str, agent: str) -> dict[str, Any]:
    """Tạo job mới (motion|footage|whiteboard)."""
    st = jobs.create_job(pipeline, title, agent)
    return {"job": st["id"], "dir": str(jobs.job_dir(st["id"])), "next": jobs.describe_next(st["id"], agent)}


@tool
def job_list() -> list[dict[str, Any]]:
    """Danh sách job."""
    return jobs.list_jobs()


@tool
def job_status(job: str) -> dict[str, Any]:
    """Trạng thái job và 10 sự kiện gần nhất."""
    return {"state": jobs.load_state(job), "recent_events": jobs.read_events(job)[-10:]}


@tool
def next_step(job: str, agent: str | None = None) -> dict[str, Any]:
    """Bước tiếp theo: làm gì, đọc skill nào, tạo file nào, kết thúc bằng lệnh nào."""
    return jobs.describe_next(job, agent)


@tool
def claim(job: str, agent: str, force: bool = False) -> dict[str, Any]:
    """Giữ khoá job trước khi làm."""
    return jobs.claim(job, agent, force=force)


@tool
def release(job: str, agent: str) -> dict[str, str]:
    """Nhả khoá job."""
    jobs.release(job, agent)
    return {"released": job}


@tool
def step_done(job: str, step: str, agent: str, approved_by: str | None = None, note: str = "") -> dict[str, Any]:
    """Đánh dấu bước xong. approved_by='user' chỉ khi người dùng thật sự đồng ý."""
    return jobs.complete_step(job, step, agent, approved_by=approved_by, note=note)


@tool
def step_skip(job: str, step: str, agent: str, reason: str) -> dict[str, Any]:
    """Bỏ qua bước tuỳ chọn."""
    return jobs.skip_step(job, step, agent, reason)


@tool
def step_reopen(job: str, step: str, agent: str, reason: str) -> dict[str, Any]:
    """Mở lại bước đã xong để sửa."""
    return jobs.reopen_step(job, step, agent, reason)


@tool
def validate(schema: str, file: str) -> dict[str, Any]:
    """Kiểm tra file JSON theo schema (platform|brief|script|script_review|timeline|transcript|edit_plan|qa)."""
    from pathlib import Path
    schemas.validate_file(schema, Path(file))
    return {"valid": True}


@tool
def probe(file: str) -> dict[str, Any]:
    """Đo thông số file media."""
    return media.probe(file)


@tool
def ingest(job: str, agent: str) -> dict[str, str]:
    """Đo mọi file trong brief.inputs, ghi ingest.json (bước ingest của pipeline footage)."""
    return {"written": str(media.ingest(job, agent))}


@tool
def transcribe(job: str, agent: str, provider: str | None = None) -> dict[str, Any]:
    """Chép lời file có tiếng trong ingest.json (provider: auto|elevenlabs|whisper). Ghi transcript.json."""
    from . import transcribe as _transcribe
    return _transcribe.transcribe(job, agent, provider=provider)


@tool
def voices() -> dict[str, Any]:
    """Giọng đọc có trong VoiceStudio để đưa người dùng chọn."""
    from . import voice as _voice
    return _voice.list_voices()


@tool
def voice(job: str, agent: str, voice: str | None = None, engine: str | None = None, speed: float | None = None,
          pause: float | None = None, redo: list[str] | None = None, file: str | None = None) -> dict[str, Any]:
    """Tạo giọng đọc cho script.json bằng VoiceStudio, hoặc từ file người dùng tự thu (file). redo: đọc lại các segment.
    Ghi audio/voice.wav, voice.json, transcript.json."""
    from . import voice as _voice
    return _voice.make(job, agent, voice, engine, speed, pause, redo, file)


@tool
def eval_cases() -> list[dict[str, Any]]:
    """Các bài kiểm tra chất lượng, và cặp raw/final trong kho chưa viết thành bài."""
    from . import evals
    return evals.cases()


@tool
def eval_start(case: str, agent: str) -> dict[str, Any]:
    """Tạo job để làm một bài kiểm tra chất lượng."""
    from . import evals
    return evals.start(case, agent)


@tool
def eval_score(job: str, agent: str, note: str = "") -> dict[str, Any]:
    """So bản render với bản người dùng dựng, ghi điểm vào evals/results.jsonl."""
    from . import evals
    return evals.score(job, agent, note)


@tool
def eval_report() -> dict[str, Any]:
    """Điểm qua các lần chấm: tăng hay giảm, theo skill và agent."""
    from . import evals
    return evals.report()


@tool
def eval_process(job: str | None = None) -> dict[str, Any]:
    """Tìm chỗ agent làm sai quy trình trong nhật ký job. Bỏ trống job: mọi job."""
    from . import evals
    return evals.process(job) if job else evals.process_all()


@tool
def feedback(job: str | None = None, everything: bool = False) -> dict[str, Any]:
    """Chỗ người dùng tự sửa trong editor, gộp theo kiểu sửa, để rút quy tắc. Bỏ trống job: video nào chưa học, kiểu sửa lặp lại."""
    from . import feedback as _feedback
    return _feedback.job_feedback(job, everything) if job else _feedback.overview()


@tool
def beats(file: str, start: float = 0, end: float | None = None, min_gap: float = 0.1) -> list[tuple[float, float]]:
    """Tìm các phách của nhạc: [giây trong file, độ mạnh 0..1], để đổi hình đúng nhịp."""
    from pathlib import Path

    from .audio import beats as find
    return find(Path(file), start, end, min_gap)


@tool
def style_measure(source: str, name: str | None = None, language: str | None = None) -> dict[str, Any]:
    """Đo nhịp cắt, lời, tiếng, màu của video mẫu (file hoặc link người dùng đưa) và trích khung hình để xem."""
    from . import style
    return style.measure(source, name, language)


@tool
def style_list() -> list[str]:
    """Hồ sơ phong cách đã học (memory/styles)."""
    from . import style
    return style.profiles()


@tool
def scenes(job: str, agent: str) -> dict[str, Any]:
    """Nhận ảnh minh hoạ trong input/scenes/ (s1.png, s2.png...) cho từng đoạn kịch bản. Ghi scenes.json."""
    from . import whiteboard
    return whiteboard.collect(job, agent)


@tool
def whiteboard_draw(job: str, agent: str, hand: bool = True) -> dict[str, Any]:
    """Vẽ tay từng ảnh trong scenes.json, khớp thời lượng từng đoạn. Ghi whiteboard.json. Chạy CPU thì lâu."""
    from . import whiteboard
    return whiteboard.draw(job, agent, hand)


@tool
def transcript_show(job: str, words: str | None = None) -> dict[str, Any]:
    """Transcript rút gọn, mỗi câu một dòng. words='s2.u3,s2.u4': mốc từng từ của các câu đó."""
    return _captions.transcript_summary(job, words)


@tool
def timeline_show(job: str, track: str | None = None, item: str | None = None) -> dict[str, Any]:
    """Timeline rút gọn, mỗi item một dòng. track: kể cả từng dòng phụ đề. item: JSON đầy đủ (nhận mẫu key*)."""
    return _timeline.summary(job, track=track, item=item)


@tool
def timeline_edit(job: str, agent: str, item: str, sets: list[str] | None = None, add_to: str | None = None,
                  delete: bool = False) -> dict[str, Any]:
    """Sửa item bằng cặp khoá=giá trị (vd ["start=0.8", "color=#FFD60A"]); add_to=<track> để thêm; delete để xoá."""
    return _timeline.edit(job, agent, item, sets or [], add_to=add_to, delete=delete)


@tool
def timeline_diff(job: str, since: int | None = None) -> dict[str, Any]:
    """Timeline đã đổi gì so với bản trước (hoặc bản số `since`), kèm danh sách các bản."""
    return {**_timeline.diff_versions(job, since), "history": _timeline.history(job)}


@tool
def captions(job: str, agent: str, sets: list[str] | None = None, fixes: list[str] | None = None,
             max_syllables: int = _captions.MAX_SYLLABLES) -> dict[str, Any]:
    """Tạo lại phụ đề từng từ từ transcript.json. sets: kiểu chữ (khoá=giá trị); fixes: ["nghe nhầm=đúng"]."""
    return _captions.build(job, agent, sets, fixes, max_syllables)


@tool
def render(job: str, agent: str, preview: bool = True) -> dict[str, str]:
    """Render timeline.json bằng Remotion."""
    return {"output": str(_render.render(job, agent, preview=preview))}


@tool
def qa(job: str, agent: str) -> dict[str, Any]:
    """Kiểm tra tự động video đã render."""
    return media.qa(job, agent).model_dump()


@tool
def frames(job: str, every: float = 2.0, sheet: bool = True, at: list[float] | None = None) -> list[str]:
    """Trích khung hình của bản render để agent tự xem. sheet: ghép 15 khung vào một ảnh; at: chỉ các giây này."""
    d = jobs.job_dir(job)
    video = d / "renders" / ("final.mp4" if (d / "renders" / "final.mp4").exists() else "preview.mp4")
    if sheet or at:
        return [str(p) for p in media.contact_sheets(video, d / "work" / "frames", at, every)]
    return [str(p) for p in media.extract_frames(video, d / "work" / "frames", every)]


@tool
def templates() -> dict[str, Any]:
    """Template chuyển động (GSAP/Remotion) dùng trong timeline với type=component."""
    return schemas.templates_manifest()


@tool
def assets_search(query: str = "", kind: str | None = None, category: str | None = None,
                  min_duration: float | None = None, max_duration: float | None = None,
                  orientation: str | None = None, alpha: bool | None = None, dark_bg: bool | None = None,
                  greenscreen: bool | None = None, font_vi: bool | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Tìm asset trong kho. Dùng trường `src` (asset:<id>) trong timeline.json; chi tiết và thumbnail: assets_show."""
    from . import assets
    return assets.brief(assets.search(
        query, kind=kind, category=category, min_duration=min_duration, max_duration=max_duration,
        orientation=orientation, alpha=alpha, dark_bg=dark_bg, greenscreen=greenscreen, font_vi=font_vi, limit=limit))


@tool
def assets_show(asset: str) -> dict[str, Any]:
    """Chi tiết một asset."""
    from . import assets
    return assets.get(asset)


@tool
def assets_stats() -> dict[str, Any]:
    """Thống kê catalog tài nguyên."""
    from . import assets
    return assets.stats()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
