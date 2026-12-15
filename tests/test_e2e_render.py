"""Chạy trọn pipeline motion: các bước bằng file mẫu, render thật bằng Remotion, QA thật bằng ffmpeg."""
import shutil
import subprocess

import pytest

from helpers import BRIEF, PLATFORM, REVIEW, SCRIPT, timeline, write
from videoauto import jobs, media, render
from videoauto.config import ROOT

A = "claude-e2e0"

needs_tools = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("npx") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
    reason="cần ffmpeg + Remotion",
)


@needs_tools
def test_motion_pipeline_end_to_end(tmp_path):
    # Asset nằm ngoài job, đường dẫn có dấu tiếng Việt và khoảng trắng (giống kho thật)
    assets = tmp_path / "Tài nguyên thử"
    assets.mkdir()
    img, wav = assets / "ảnh mẫu.png", assets / "tiếng bíp.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=1",
                    "-frames:v", "1", str(img)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                    "-ar", "48000", str(wav)], check=True)

    st = jobs.create_job("motion", "E2E thử nghiệm", A)
    jid, d = st["id"], jobs.job_dir(st["id"])

    write(d, "platform.json", PLATFORM)
    jobs.complete_step(jid, "platform", A, approved_by="user")
    write(d, "brief.json", BRIEF)
    jobs.complete_step(jid, "brief", A, approved_by="user")
    write(d, "script.json", SCRIPT)
    jobs.complete_step(jid, "script", A)
    write(d, "script_review.json", REVIEW)
    jobs.complete_step(jid, "script_review", A, approved_by="user")
    jobs.skip_step(jid, "voice", A, "chưa có TTS")
    write(d, "timeline.json", timeline(image=str(img), audio=str(wav)))
    jobs.complete_step(jid, "timeline", A)

    out = render.render(jid, A, preview=True)
    assert out.exists()
    info = media.probe(out)
    assert info["video"]["width"] == 540 and info["video"]["height"] == 960
    assert abs(info["duration"] - 4) < 0.3
    assert info["audio"] is not None
    assert list((d / "public" / "media").iterdir()), "asset phải được chép vào public/media"
    jobs.complete_step(jid, "render_preview", A)

    report = media.qa(jid, A)
    assert report.passed, report.model_dump()
    frames = media.extract_frames(out, d / "work" / "frames", every_sec=1)
    assert len(frames) >= 3
    jobs.complete_step(jid, "qa", A)

    assert jobs.describe_next(jid, A)["step"] == "render_final"
    events = [e["event"] for e in jobs.read_events(jid)]
    assert events.count("step.done") == 7 and "step.skipped" in events
