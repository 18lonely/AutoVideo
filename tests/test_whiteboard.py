"""Video vẽ tay: nhận ảnh, chia thời lượng theo giọng, chỉ vẽ lại đoạn đổi. Công cụ vẽ được thay bằng clip giả."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from helpers import BRIEF, PLATFORM, REVIEW, SCRIPT, write
from videoauto import jobs, media, whiteboard
from videoauto.util import VAError, read_json

A = "claude-wb01"
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
TIMED = {**SCRIPT, "segments": [{**s, "est_duration_sec": 1 + i} for i, s in enumerate(SCRIPT["segments"])]}
VOICE = {"version": 1, "source": "file", "audio": "audio/voice.wav", "duration": 5.0, "segments": [
    {"id": "s1", "text": "a", "start": 0.12, "end": 1.9, "match": 1}, {"id": "s2", "text": "b", "start": 2.31, "end": 4.9, "match": 1}]}


@pytest.fixture
def job():
    jid = jobs.create_job("whiteboard", "Vẽ", A)["id"]
    d = jobs.job_dir(jid)
    for name, data, ok in (("platform", PLATFORM, "user"), ("brief", BRIEF, "user"), ("script", TIMED, None),
                           ("script_review", REVIEW, "user")):
        write(d, f"{name}.json", data)
        jobs.complete_step(jid, name, A, approved_by=ok)
    jobs.skip_step(jid, "voice", A, "không cần")
    return jid


def put(job, name, size=(1080, 1920), color="white"):
    f = whiteboard.scenes_dir(jobs.job_dir(job)) / name
    f.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(f)


def test_collect_needs_every_image(job):
    with pytest.raises(VAError, match="s1, s2"):
        whiteboard.collect(job, A)
    put(job, "S1.PNG")
    put(job, "s2.jpg", (640, 360))
    put(job, "s9.png")
    res = whiteboard.collect(job, A)
    assert len(res["notes"]) == 2 and "khác hướng" in res["notes"][0] and "s9.png" in res["notes"][1]
    assert jobs.complete_step(job, "scene_images", A)["step"] == "whiteboard_render"
    (whiteboard.scenes_dir(jobs.job_dir(job)) / "s2.jpg").write_text("hỏng", encoding="utf-8")
    with pytest.raises(VAError, match="s2.jpg"):
        whiteboard.collect(job, A)


def test_slots_follow_voice_then_script(job):
    d = jobs.job_dir(job)
    assert whiteboard.slots(d, 30) == [("s1", 0.0, 1.0), ("s2", 1.0, 2.0)]
    write(d, "voice.json", VOICE)
    got = whiteboard.slots(d, 30)
    assert got == [("s1", 0.0, 2.3), ("s2", 2.3, 2.7)]  # đổi hình đúng lúc sang câu 2, kín tới hết giọng
    write(d, "voice.json", {**VOICE, "segments": VOICE["segments"][:1]})
    with pytest.raises(VAError, match="va voice"):
        whiteboard.slots(d, 30)


@needs_ffmpeg
def test_draw_fits_time_and_redraws_only_changes(job, monkeypatch):
    d = jobs.job_dir(job)
    put(job, "s1.png")
    put(job, "s2.png", color="red")
    whiteboard.collect(job, A)
    drawn = []

    def fake(items):
        for it in items:
            drawn.append((Path(it["image"]).stem, it["settings"]["duration"]))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"color=white:s=108x192:r=30:d={it['settings']['duration']}", it["out"]], check=True)
        return [{"out": it["out"], "device": "cpu", "seconds": 1} for it in items]

    monkeypatch.setattr(whiteboard, "_draw", fake)
    res = whiteboard.draw(job, A)
    assert drawn == [("s1", 0.7), ("s2", 1.4)] and res["duration"] == 3.0
    clips = read_json(d / "whiteboard.json")["clips"]
    assert [media.probe(d / c["src"])["duration"] for c in clips] == pytest.approx([1.0, 2.0], abs=0.02)
    assert jobs.describe_next(job, A)["step"] == "scene_images"

    whiteboard.draw(job, A)
    assert len(drawn) == 2
    put(job, "s2.png", color="blue")
    whiteboard.collect(job, A)
    whiteboard.draw(job, A)
    assert [x[0] for x in drawn] == ["s1", "s2", "s2"]


def test_not_installed_is_explained(job, monkeypatch, tmp_path):
    put(job, "s1.png")
    put(job, "s2.png")
    whiteboard.collect(job, A)
    monkeypatch.setattr(whiteboard, "tool_dir", lambda: tmp_path / "chua-co")
    with pytest.raises(VAError, match="whiteboard install"):
        whiteboard.draw(job, A)
    assert json.loads((jobs.job_dir(job) / "scenes.json").read_text(encoding="utf-8"))["scenes"][0]["image"] == "input/scenes/s1.png"
