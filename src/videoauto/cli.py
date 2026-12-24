"""CLI `va`: cửa ngõ duy nhất để agent thao tác với job. Mọi lệnh in JSON ra stdout (dễ đọc cho mọi agent).

Lỗi nghiệp vụ in ra stderr dạng `LỖI: ...` và thoát mã 1.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

import typer

from . import agents_sync, captions, doctor, jobs, media, render, schemas, timeline
from .config import ROOT, platforms_config
from .pipeline import list_pipelines, load_pipeline
from .util import VAError

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

app = typer.Typer(add_completion=False, no_args_is_help=True, help="VideoAuto: CLI điều phối dựng video.")
job_app = typer.Typer(no_args_is_help=True, help="Tạo và xem job (mỗi job là một video).")
step_app = typer.Typer(no_args_is_help=True, help="Hoàn thành / bỏ qua / mở lại bước.")
schema_app = typer.Typer(no_args_is_help=True, help="Schema của các file agent tạo ra.")
agents_app = typer.Typer(no_args_is_help=True, help="Đồng bộ hướng dẫn, skill, MCP cho 4 agent.")
app.add_typer(job_app, name="job")
app.add_typer(step_app, name="step")
app.add_typer(schema_app, name="schema")
app.add_typer(agents_app, name="agents")
assets_app = typer.Typer(no_args_is_help=True, help="Catalog tài nguyên: quét (chỉ đọc), tìm kiếm, gắn nhãn.")
app.add_typer(assets_app, name="assets")
eval_app = typer.Typer(no_args_is_help=True, help="Chấm chất lượng: so với bản người dùng dựng, kiểm tra quy trình.")
app.add_typer(eval_app, name="eval")
whiteboard_app = typer.Typer(no_args_is_help=True, help="Video vẽ tay.")
app.add_typer(whiteboard_app, name="whiteboard")
style_app = typer.Typer(no_args_is_help=True, help="Học phong cách từ video mẫu.")
app.add_typer(style_app, name="style")

AgentOpt = typer.Option(None, "--agent", "-a", help="Agent ID lấy từ `va agent-id` (hoặc biến môi trường VA_AGENT)")


def out(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def out_lines(rows: list[Any]) -> None:
    """Danh sách JSON, mỗi phần tử một dòng (ít token hơn indent=2)."""
    print("[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False, default=str) for r in rows) + "\n]" if rows else "[]")


# ---------------------------------------------------------------- chung

@app.command("agent-id")
def agent_id(kind: str = typer.Argument(..., help="claude | codex | antigravity | deepseek | human")) -> None:
    """Tạo Agent ID cho phiên làm việc này (gọi một lần đầu phiên, dùng cho mọi lệnh --agent)."""
    out({"agent_id": jobs.new_agent_id(kind)})


@app.command("doctor")
def doctor_cmd() -> None:
    """Kiểm tra công cụ, GPU, bộ mã hoá, ổ đĩa. Lưu kết quả vào config/machine.json."""
    out(doctor.run_doctor())


@app.command("platforms")
def platforms_cmd() -> None:
    """Danh sách nền tảng và ngôn ngữ để đưa người dùng chọn."""
    cfg = platforms_config()
    out({"platforms": [{"id": k, **v} for k, v in cfg["platforms"].items()], "languages": cfg["languages"]})


@app.command("pipelines")
def pipelines_cmd() -> None:
    """Danh sách loại video (pipeline) và các bước của từng loại."""
    res = []
    for pid in list_pipelines():
        p = load_pipeline(pid)
        res.append({"id": p.id, "name": p.name, "description": p.description.strip(),
                    "steps": [{"id": s.id, "title": s.title, "implemented": s.implemented} for s in p.steps]})
    out(res)


@app.command("templates")
def templates_cmd() -> None:
    """Template chuyển động (GSAP/Remotion) dùng được trong timeline với type=component."""
    out(schemas.templates_manifest())


@app.command("next")
def next_cmd(job: str, agent: Optional[str] = AgentOpt) -> None:
    """Bước tiếp theo của job: làm gì, đọc skill nào, tạo file nào, kết thúc bằng lệnh nào."""
    out(jobs.describe_next(job, agent))


@app.command("claim")
def claim_cmd(job: str, agent: Optional[str] = AgentOpt,
              force: bool = typer.Option(False, help="Chiếm khoá của agent khác (chỉ khi người dùng xác nhận)")) -> None:
    """Giữ khoá job trước khi làm (gọi lại để gia hạn)."""
    out(jobs.claim(job, jobs.check_agent_id(agent), force=force))


@app.command("release")
def release_cmd(job: str, agent: Optional[str] = AgentOpt) -> None:
    """Nhả khoá job khi dừng làm."""
    jobs.release(job, jobs.check_agent_id(agent))
    out({"released": job})


# ---------------------------------------------------------------- job

@job_app.command("new")
def job_new(pipeline: str = typer.Argument(..., help="motion | footage | whiteboard"),
            title: str = typer.Argument(..., help="Tên ngắn của video"),
            agent: Optional[str] = AgentOpt) -> None:
    """Tạo job mới (tự giữ khoá cho agent tạo)."""
    st = jobs.create_job(pipeline, title, jobs.check_agent_id(agent))
    out({"job": st["id"], "dir": str(jobs.job_dir(st["id"])), "next": jobs.describe_next(st["id"], agent)})


@job_app.command("list")
def job_list() -> None:
    """Danh sách job."""
    out(jobs.list_jobs())


@job_app.command("status")
def job_status(job: str, events: int = typer.Option(10, help="Số sự kiện gần nhất")) -> None:
    """Trạng thái từng bước và nhật ký gần nhất."""
    st = jobs.load_state(job)
    out({"state": st, "recent_events": jobs.read_events(job)[-events:]})


# ---------------------------------------------------------------- step

@step_app.command("done")
def step_done(job: str, step: str, agent: Optional[str] = AgentOpt,
              approved_by: Optional[str] = typer.Option(None, "--approved-by",
                                                        help="Chỉ ghi 'user' khi người dùng THẬT SỰ đã đồng ý"),
              note: str = typer.Option("", help="Ghi chú ngắn")) -> None:
    """Đánh dấu bước xong (kiểm tra file và schema trước)."""
    out(jobs.complete_step(job, step, jobs.check_agent_id(agent), approved_by=approved_by, note=note))


@step_app.command("skip")
def step_skip(job: str, step: str, agent: Optional[str] = AgentOpt,
              reason: str = typer.Option(..., help="Lý do bỏ qua")) -> None:
    """Bỏ qua bước tuỳ chọn (optional)."""
    out(jobs.skip_step(job, step, jobs.check_agent_id(agent), reason))


@step_app.command("reopen")
def step_reopen(job: str, step: str, agent: Optional[str] = AgentOpt,
                reason: str = typer.Option(..., help="Lý do mở lại")) -> None:
    """Mở lại một bước đã xong để sửa (các bước sau cũng phải làm lại)."""
    out(jobs.reopen_step(job, step, jobs.check_agent_id(agent), reason))


# ---------------------------------------------------------------- schema

@schema_app.command("export")
def schema_export() -> None:
    """Xuất JSON Schema ra thư mục schemas/."""
    out([str(p) for p in schemas.export_schemas()])


@app.command("validate")
def validate_cmd(schema: str = typer.Argument(..., help=", ".join(schemas.SCHEMAS)), file: Path = typer.Argument(...)) -> None:
    """Kiểm tra một file JSON theo schema."""
    schemas.validate_file(schema, file)
    out({"valid": True, "schema": schema, "file": str(file)})


# ---------------------------------------------------------------- media

@app.command("probe")
def probe_cmd(file: Path) -> None:
    """Đo thông số một file media (ffprobe)."""
    out(media.probe(file))


@app.command("beats")
def beats_cmd(file: Path = typer.Argument(..., help="File nhạc hoặc video có nhạc"),
              start: float = typer.Option(0, "--from", help="Từ giây"),
              end: Optional[float] = typer.Option(None, "--to", help="Đến giây"),
              min_gap: float = typer.Option(0.1, help="Hai phách cách nhau ít nhất mấy giây (lớn hơn = chỉ giữ phách mạnh)")) -> None:
    """Tìm các phách của nhạc: [giây trong file, độ mạnh 0..1], để đổi hình đúng nhịp."""
    if not file.exists():
        raise VAError(f"Không có file: {file}")
    from .audio import beats
    out_lines(beats(file, start, end, min_gap))


@app.command("ingest")
def ingest_cmd(job: str, agent: Optional[str] = AgentOpt) -> None:
    """Đo mọi file trong brief.inputs, ghi ingest.json."""
    out({"written": str(media.ingest(job, jobs.check_agent_id(agent)))})


@app.command("transcribe")
def transcribe_cmd(job: str, agent: Optional[str] = AgentOpt,
                   provider: Optional[str] = typer.Option(None, help="auto | elevenlabs | whisper "
                                                                     "(mặc định theo config/settings.toml)")) -> None:
    """Chép lời mọi file có tiếng trong ingest.json, kèm mốc từng từ, khoảng lặng, câu nói lặp. Ghi transcript.json."""
    from . import transcribe
    out(transcribe.transcribe(job, jobs.check_agent_id(agent), provider=provider))


@app.command("transcript")
def transcript_cmd(job: str, words: Optional[str] = typer.Option(None, help="ID câu, vd s2.u3,s2.u4: xem mốc từng từ")
                   ) -> None:
    """Xem transcript rút gọn: mỗi câu một dòng, khoảng lặng, câu nói lặp (thay cho việc đọc cả transcript.json)."""
    out(captions.transcript_summary(job, words))


@app.command("voices")
def voices_cmd() -> None:
    """Giọng đọc có trong VoiceStudio để đưa người dùng chọn."""
    from . import voice
    out(voice.list_voices())


@app.command("voice")
def voice_cmd(job: str, agent: Optional[str] = AgentOpt,
              voice_: Optional[str] = typer.Option(None, "--voice", help="Giọng người dùng chọn từ `va voices`"),
              engine: Optional[str] = typer.Option(None, help="Engine từ `va voices` (mặc định: engine đang bật)"),
              speed: Optional[float] = typer.Option(None, help="Tốc độ đọc, 1 = bình thường"),
              pause: Optional[float] = typer.Option(None, help="Giây nghỉ giữa hai segment"),
              redo: Optional[str] = typer.Option(None, help="Đọc lại các segment này, vd s2,s5"),
              file: Optional[str] = typer.Option(None, help="Dùng file người dùng tự thu thay cho VoiceStudio")) -> None:
    """Tạo giọng đọc cho script.json kèm mốc từng từ. Ghi audio/voice.wav, voice.json, transcript.json."""
    from . import voice
    out(voice.make(job, jobs.check_agent_id(agent), voice_, engine, speed, pause,
                   [x.strip() for x in redo.split(",") if x.strip()] if redo else None, file))


# ---------------------------------------------------------------- chấm chất lượng

@eval_app.command("cases")
def eval_cases() -> None:
    """Các bài kiểm tra, và cặp raw/final trong kho chưa viết thành bài."""
    from . import evals
    out(evals.cases())


@eval_app.command("start")
def eval_start(case: str, agent: Optional[str] = AgentOpt) -> None:
    """Tạo job để làm một bài kiểm tra."""
    from . import evals
    out(evals.start(case, jobs.check_agent_id(agent)))


@eval_app.command("score")
def eval_score(job: str, agent: Optional[str] = AgentOpt,
               note: str = typer.Option("", help="Vì sao chấm lần này, vd 'sau khi sửa skill footage-editing'")) -> None:
    """So bản render với bản người dùng dựng, ghi điểm vào evals/results.jsonl."""
    from . import evals
    out(evals.score(job, jobs.check_agent_id(agent), note))


@eval_app.command("report")
def eval_report() -> None:
    """Điểm qua các lần chấm: tăng hay giảm, theo skill và agent."""
    from . import evals
    out(evals.report())


@eval_app.command("process")
def eval_process(job: str = typer.Argument(None, help="Bỏ trống = mọi job")) -> None:
    """Tìm chỗ agent làm sai quy trình (tự duyệt, bỏ qua QA...) trong nhật ký job."""
    from . import evals
    out(evals.process(job) if job else evals.process_all())


# ---------------------------------------------------------------- vẽ tay

@app.command("scenes")
def scenes_cmd(job: str, agent: Optional[str] = AgentOpt) -> None:
    """Nhận ảnh minh hoạ trong input/scenes/ (s1.png, s2.png...) cho từng đoạn kịch bản. Ghi scenes.json."""
    from . import whiteboard
    out(whiteboard.collect(job, jobs.check_agent_id(agent)))


@whiteboard_app.command("draw")
def whiteboard_draw(job: str, agent: Optional[str] = AgentOpt,
                    hand: bool = typer.Option(True, "--hand/--no-hand", help="Hiện bàn tay cầm bút")) -> None:
    """Vẽ tay từng ảnh trong scenes.json, khớp thời lượng từng đoạn. Ghi whiteboard.json."""
    from . import whiteboard
    out(whiteboard.draw(job, jobs.check_agent_id(agent), hand))


@whiteboard_app.command("install")
def whiteboard_install() -> None:
    """Cài công cụ vẽ tay vào tools/whiteboard (tải khoảng 1 GB, một lần mỗi máy)."""
    from . import whiteboard
    out(whiteboard.install())


# ---------------------------------------------------------------- học từ chỗ người dùng sửa

@app.command("feedback")
def feedback_cmd(job: str = typer.Argument(None, help="Bỏ trống = video nào có chỗ sửa chưa học, kiểu sửa nào lặp lại"),
                 all_: bool = typer.Option(False, "--all", help="Kể cả phần đã học")) -> None:
    """Chỗ người dùng tự sửa trong `va editor`, gộp theo kiểu sửa, để rút quy tắc."""
    from . import feedback
    out(feedback.job_feedback(job, all_) if job else feedback.overview())


# ---------------------------------------------------------------- phong cách

@style_app.command("measure")
def style_measure(source: str = typer.Argument(..., help="File video hoặc link người dùng đưa"),
                  name: Optional[str] = typer.Option(None, help="Tên ngắn của phong cách (bắt buộc với link)"),
                  language: Optional[str] = typer.Option(None, help="vi | en; bỏ trống = tự nhận")) -> None:
    """Đo nhịp cắt, lời, tiếng, màu của một video và trích khung hình để xem."""
    from . import style
    out(style.measure(source, name, language))


@style_app.command("list")
def style_list() -> None:
    """Hồ sơ phong cách đã học (memory/styles)."""
    from . import style
    out(style.profiles())


# ---------------------------------------------------------------- timeline

@app.command("timeline")
def timeline_cmd(job: str, track: Optional[str] = typer.Option(None, help="Chỉ một track, liệt kê cả từng dòng phụ đề"),
                 item: Optional[str] = typer.Option(None, help="JSON đầy đủ của item, nhận mẫu như key*")) -> None:
    """Xem timeline rút gọn: mỗi item một dòng (thay cho việc đọc cả timeline.json)."""
    out(timeline.summary(job, track=track, item=item))


@app.command("edit")
def edit_cmd(job: str, item: str = typer.Argument(..., help="ID item, nhận mẫu như key*"),
             sets: list[str] = typer.Argument(None, help="khoá=giá trị: start=0.8 color=#FFD60A box.y=0.2 props.style=rise; "
                                                         "khoá=null để về mặc định"),
             add_to: Optional[str] = typer.Option(None, "--add-to", help="Thêm item mới vào track này (cần type=...)"),
             delete: bool = typer.Option(False, "--delete", help="Xoá item"),
             agent: Optional[str] = AgentOpt) -> None:
    """Sửa/thêm/xoá item trong timeline mà không ghi lại cả file. In ra đúng những gì đã đổi."""
    out(timeline.edit(job, jobs.check_agent_id(agent), item, sets or [], add_to=add_to, delete=delete))


@app.command("captions")
def captions_cmd(job: str, sets: list[str] = typer.Argument(None, help="Kiểu chữ: font_size=66 font_file=asset:<id> box.y=0.63"),
                 fix: list[str] = typer.Option([], "--fix", help='Sửa chỗ nghe nhầm: "sai=đúng" (dùng được nhiều lần)'),
                 max_syllables: int = typer.Option(captions.MAX_SYLLABLES, help="Số âm tiết tối đa mỗi dòng"),
                 agent: Optional[str] = AgentOpt) -> None:
    """Tạo lại toàn bộ phụ đề tô sáng từng từ từ transcript.json, khớp với các clip đang có trong timeline."""
    out(captions.build(job, jobs.check_agent_id(agent), sets or [], fix, max_syllables))


@app.command("diff")
def diff_cmd(job: str, since: Optional[int] = typer.Option(None, "--from", help="So với bản số mấy (xem --list)"),
             list_: bool = typer.Option(False, "--list", help="Liệt kê các bản: lúc nào, agent nào, sửa gì")) -> None:
    """Timeline đã đổi gì so với bản trước."""
    if list_:
        out_lines(timeline.history(job))
    else:
        out(timeline.diff_versions(job, since))


# ---------------------------------------------------------------- khung hình / render

@app.command("frames")
def frames_cmd(target: str = typer.Argument(..., help="Job ID (dùng preview/final), asset:<id> hoặc đường dẫn video"),
               every: float = typer.Option(2.0, help="Lấy 1 khung mỗi N giây"),
               grid: Optional[str] = typer.Option(None, help="Thời điểm (giây) cách nhau bởi dấu phẩy, vd 0,2,4: "
                                                              "trích khung có lưới toạ độ 10% để đo vị trí"),
               sheet: bool = typer.Option(False, help="Ghép 15 khung vào một ảnh, có ghi giây (ít ảnh phải xem)"),
               at: Optional[str] = typer.Option(None, help="Ghép ảnh chỉ các giây này, vd 3.2,4,5.5")) -> None:
    """Trích khung hình để agent tự xem lại video, hoặc khung có lưới toạ độ để đo vị trí đường nét/chủ thể."""
    if target.startswith("asset:"):
        from .assets import resolve
        p = resolve(target)
        from .config import settings
        video, dest = p, settings().jobs_dir / "_grid" / target.removeprefix("asset:")
    elif Path(target).exists():
        video = Path(target)
        dest = video.parent / f"{video.stem}_frames"
    else:
        d = jobs.job_dir(target)
        video = d / "renders" / ("final.mp4" if (d / "renders" / "final.mp4").exists() else "preview.mp4")
        dest = d / "work" / "frames"
    if grid:
        times = [float(x) for x in grid.split(",") if x.strip()]
        out({"video": str(video), "grid_frames": [str(f) for f in media.grid_frames(video, times, dest)]})
        return
    if sheet or at:
        times = [float(x) for x in at.split(",") if x.strip()] if at else None
        out({"video": str(video), "sheets": [str(f) for f in media.contact_sheets(video, dest, times, every)]})
        return
    out({"video": str(video), "frames": [str(f) for f in media.extract_frames(video, dest, every)]})


@app.command("render")
def render_cmd(job: str, agent: Optional[str] = AgentOpt,
               preview: bool = typer.Option(False, help="Bản xem trước 50% độ phân giải")) -> None:
    """Render timeline.json bằng Remotion ra renders/preview.mp4 hoặc renders/final.mp4."""
    out({"output": str(render.render(job, jobs.check_agent_id(agent), preview=preview))})


@app.command("qa")
def qa_cmd(job: str, agent: Optional[str] = AgentOpt) -> None:
    """Kiểm tra tự động video đã render (thời lượng, kích thước, âm thanh, độ lớn). Ghi qa.json."""
    out(media.qa(job, jobs.check_agent_id(agent)).model_dump())


@app.command("studio")
def studio_cmd(job: str) -> None:
    """Mở Remotion Studio để xem timeline của job; tự cập nhật khi timeline.json đổi (chạy đến khi tắt)."""
    print(f"Mở Remotion Studio cho {job}. Timeline đổi thì Studio tự cập nhật. Nhấn Ctrl+C để tắt.", file=sys.stderr)
    render.studio(job)


@app.command("editor")
def editor_cmd(job: str = typer.Argument(None, help="Bỏ trống = chọn video trong giao diện"),
               port: int = 3210,
               browser: bool = typer.Option(True, "--open/--no-open", help="Tự mở trình duyệt")) -> None:
    """Mở trình chỉnh sửa tiếng Việt: xem video, kéo thả timeline, sửa chữ/màu/font/âm lượng, lưu thẳng vào timeline.json."""
    from . import editor
    editor.serve(job, port, browser)


# ---------------------------------------------------------------- agents

@agents_app.command("sync")
def agents_sync_cmd() -> None:
    """Sinh CLAUDE.md, .claude/skills, cấu hình MCP cho từng agent từ nguồn chuẩn."""
    out({"written": agents_sync.sync(), "issues": agents_sync.check()})


@agents_app.command("check")
def agents_check_cmd() -> None:
    """Kiểm tra mọi agent đang dùng đúng bản hướng dẫn/skill mới nhất."""
    issues = agents_sync.check()
    out({"ok": not issues, "issues": issues})
    if issues:
        raise typer.Exit(1)


# ---------------------------------------------------------------- assets

@assets_app.command("scan")
def assets_scan(workers: int = typer.Option(8, help="Số luồng phân tích song song"),
                limit: Optional[int] = typer.Option(None, help="Chỉ quét N file đầu (thử nghiệm)"),
                reanalyze: Optional[str] = typer.Option(None, help="Phân tích lại: all | image | video | audio | font")
                ) -> None:
    """Quét kho (chỉ đọc): đo thông số, phân tích, tạo thumbnail. Lần sau chỉ xử lý file mới/đổi."""
    from . import catalog

    def progress(done: int, total: int) -> None:
        if done == total or done % 250 == 0:
            print(f"  {done}/{total}", file=sys.stderr, flush=True)

    out(catalog.scan(workers=workers, progress=progress, limit=limit, reanalyze=reanalyze))


@assets_app.command("stats")
def assets_stats() -> None:
    """Thống kê catalog."""
    from . import assets
    out(assets.stats())


@assets_app.command("search")
def assets_search(query: str = typer.Argument("", help="Từ khoá (có dấu hay không dấu đều được)"),
                  kind: Optional[str] = typer.Option(None, help="image | video | audio | font | lut"),
                  category: Optional[str] = typer.Option(None, help="Tiền tố category, vd audio/sfx"),
                  min_duration: Optional[float] = typer.Option(None, "--min-dur"),
                  max_duration: Optional[float] = typer.Option(None, "--max-dur"),
                  orientation: Optional[str] = typer.Option(None, help="vertical | horizontal | square"),
                  alpha: Optional[bool] = typer.Option(None, "--alpha/--no-alpha", help="Có nền trong suốt"),
                  dark_bg: Optional[bool] = typer.Option(None, "--dark-bg/--no-dark-bg", help="Nền đen (dùng blend screen)"),
                  greenscreen: Optional[bool] = typer.Option(None, "--greenscreen/--no-greenscreen"),
                  font_vi: Optional[bool] = typer.Option(None, "--font-vi/--no-font-vi", help="Font đủ dấu tiếng Việt"),
                  untagged: bool = typer.Option(False, help="Chỉ asset chưa có nhãn"),
                  limit: int = typer.Option(8),
                  full: bool = typer.Option(False, help="Đủ mọi trường (đường dẫn, nhãn, thumbnail)")) -> None:
    """Tìm asset. Kết quả có `src` dạng asset:<id> dùng thẳng trong timeline.json."""
    from . import assets
    rows = assets.search(query, kind=kind, category=category, min_duration=min_duration, max_duration=max_duration,
                         orientation=orientation, alpha=alpha, dark_bg=dark_bg, greenscreen=greenscreen,
                         font_vi=font_vi, untagged=untagged, limit=limit)
    out_lines(rows if full else assets.brief(rows))


@assets_app.command("show")
def assets_show(asset: str = typer.Argument(..., help="ID hoặc asset:<id>")) -> None:
    """Chi tiết một asset (đường dẫn, thông số, nhãn, thumbnail)."""
    from . import assets
    out(assets.get(asset))


@assets_app.command("folders")
def assets_folders(kind: Optional[str] = typer.Option(None), untagged: bool = typer.Option(False),
                   samples: int = typer.Option(5, help="Số tên file mẫu mỗi thư mục")) -> None:
    """Danh sách thư mục có asset (kèm tên file mẫu, nhãn hiện tại)."""
    from . import assets
    out(assets.folders(kind=kind, untagged=untagged, samples=samples))


@assets_app.command("sheet-folders")
def assets_sheet_folders(untagged: bool = typer.Option(False, help="Chỉ thư mục chưa gắn nhãn"),
                         root: Optional[str] = typer.Option(None)) -> None:
    """Tạo bảng ảnh: mỗi hàng một thư mục + thumbnail mẫu. Agent xem ảnh để gắn nhãn thư mục."""
    from . import sheets
    out(sheets.folder_sheets(untagged=untagged, root=root))


@assets_app.command("sheet")
def assets_sheet(root: str, folder: str, page: int = typer.Option(1)) -> None:
    """Tạo bảng ảnh lưới các asset trong một thư mục (đánh số) để gắn nhãn từng asset."""
    from . import sheets
    out(sheets.asset_sheet(root, folder, page=page))


@assets_app.command("tag-folders")
def assets_tag_folders(file: Path, agent: Optional[str] = AgentOpt) -> None:
    """Ghi nhãn thư mục từ file JSON [{root, folder, category, tags, description, use_cases, avoid}]."""
    from . import assets
    res = assets.tag_folders(file, jobs.check_agent_id(agent))
    res["backup"] = str(assets.export_labels())
    out(res)


@assets_app.command("tag")
def assets_tag(file: Path, agent: Optional[str] = AgentOpt) -> None:
    """Ghi nhãn từng asset từ file JSON [{id, tags, description}]."""
    from . import assets
    res = assets.tag_assets(file, jobs.check_agent_id(agent))
    res["backup"] = str(assets.export_labels())
    out(res)


def main() -> None:
    try:
        app()
    except VAError as e:
        print(f"LỖI: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
