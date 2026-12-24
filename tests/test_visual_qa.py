"""Chỉnh màu khi render và QA tự bắt khung đen, chỗ hở, chữ ngoài vùng an toàn."""
import shutil
import subprocess

import pytest
from pydantic import ValidationError

from helpers import PLATFORM, write
from videoauto import jobs, media, render, visual_qa
from videoauto.config import ROOT
from videoauto.schemas import Timeline, TimelineItem

A = "claude-vqa0"
needs_tools = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()), reason="cần ffmpeg + Remotion")


def tl(*tracks, **kw):
    return Timeline.model_validate({"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": f"t{n}", "kind": kind, "items": items} for n, (kind, items) in enumerate(tracks)], **kw})


def color(i, start, dur, c="#3366cc", **kw):
    return {"id": i, "type": "color", "start": start, "duration": dur, "style": {"color": c}, **kw}


def text(i, start, dur, x, y, w=0.4, h=0.1, **kw):
    return {"id": i, "type": "text", "text": "Xin chào", "start": start, "duration": dur, "box": {"x": x, "y": y, "w": w, "h": h},
            "style": {"font_size": 80}, **kw}


def test_grade_only_for_pictures():
    with pytest.raises(ValidationError, match="grade chỉ dùng"):
        TimelineItem.model_validate({"id": "t", "type": "text", "text": "a", "start": 0, "duration": 1, "grade": {}})


def test_main_gaps_ignore_covered_and_tiny():
    t = tl(("video", [color("a", 0, 2), color("b", 2.01, 1), color("c", 4, 1), color("d", 6, 1)]),
           ("overlay", [color("cover", 2.9, 1.2), color("pip", 5, 1, box={"x": 0, "y": 0, "w": 0.3, "h": 0.3})]),
           ("text", [text("s", 5, 1, 0.3, 0.5)]))
    assert visual_qa.main_gaps(t) == [(5.0, 6.0)]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_black_frames(tmp_path):
    v = tmp_path / "v.mp4"  # đen: đúng 1 khung ở 1.0s, 0.5 giây ở 2.0s, 0.5 giây ở 3.0s
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=0x3366cc:s=180x320:d=4:r=30", "-vf",
                    "drawbox=c=black:t=fill:enable='eq(n,30)+between(n,60,74)+between(n,90,104)'", "-pix_fmt", "yuv420p", str(v)], check=True)
    assert [round(s, 2) for s, _ in visual_qa.black_spans(v, 30)] == [1, 2, 3]
    full = visual_qa.black_check(tl(("video", [color("a", 0, 4)])), v)
    assert not full.passed and full.severity == "warning" and "1.00" in full.detail  # có hình: có thể là cảnh tối
    hole = visual_qa.black_check(tl(("video", [color("a", 0, 1), color("b", 1.034, 2.966)])), v)
    assert hole.severity == "error" and hole.detail.count("–") == 1
    meant = tl(("video", [color("a", 0, 1.0), color("x", 1, 0.034, "#000000"), color("b", 1.034, 0.966),
                          color("c", 2, 1, transition={"type": "fade-black", "duration": 0.5}), color("d", 3, 1, "#050505")]))
    assert visual_qa.black_check(meant, v).passed


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_still_picture_warns_but_does_not_block(tmp_path):
    v = tmp_path / "v.mp4"  # đứng yên 0–3s, ô trắng chạy 3–5s, đứng yên 5–10s
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=0x3366cc:s=180x320:d=10:r=30",
                    "-f", "lavfi", "-i", "color=white:s=60x60:d=10:r=30", "-filter_complex",
                    "[0][1]overlay=x=40*(clip(t\\,3\\,5)-3):y=100", "-pix_fmt", "yuv420p", str(v)], check=True)
    c = visual_qa.still_check(v, 10)
    assert not c.passed and c.severity == "warning"
    assert c.detail.count("–") == 1 and "5.00–" in c.detail  # đoạn 3 giây đầu chưa tới mức báo
    assert visual_qa.still_check(v, 5).passed


@needs_tools
def test_render_grade_and_text_bounds(tmp_path):
    from PIL import Image
    img = tmp_path / "g.png"
    Image.new("RGB", (100, 100), (100, 100, 100)).save(img)
    jid = jobs.create_job("motion", "QA hình", A)["id"]
    d = jobs.job_dir(jid)
    write(d, "platform.json", PLATFORM)
    pic = {"type": "image", "src": str(img), "start": 0, "duration": 2}
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": [{"id": "p", **pic, "grade": {"brightness": 0.5, "temperature": 0.6}}]},
        {"id": "fx", "kind": "overlay", "items": [{"id": "q", **pic, "box": {"x": 0, "y": 0, "w": 0.5, "h": 0.1}}]},
        {"id": "text", "kind": "text", "items": [
            text("ok", 0, 2, 0.2, 0.4),
            text("wide_box", 0, 2, 0, 0.5, w=1),  # khung chữ rộng nhưng chữ ở giữa: không phải lỗi
            text("low", 0, 2, 0.2, 0.86),
            text("cut", 0, 2, 0.75, 0.3),
            text("gone", 0, 2, 1.2, 0.3),
            text("moves", 0, 2, 0.2, 0.6, keyframes=[{"t": 0, "x": 0}, {"t": 1.6, "x": 0.35}])]}]})
    out = render.render(jid, A, preview=True)
    f = Image.open(media.extract_frames(out, d / "work" / "f", every_sec=1)[0]).convert("RGB")
    r, g, b = f.getpixel((f.width // 2, int(f.height * 0.75)))
    assert r > g > b and 130 < g < 155 and r - b > 30
    assert all(abs(c - 100) < 6 for c in f.getpixel((20, 20)))  # item bên cạnh không bị ảnh hưởng

    check = next(c for c in media.qa(jid, A).checks if c.name == "text_safe_area")
    assert not check.passed and check.severity == "warning"
    assert "ok:" not in check.detail and "wide_box" not in check.detail
    assert "low: lấn dưới" in check.detail and "moves: lấn phải" in check.detail
    assert "cut: chạm mép phải" in check.detail and "gone: không thấy" in check.detail
