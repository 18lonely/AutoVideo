"""Mốc chuyển động, xoay/lật/cắt khung và chuyển cảnh: schema, phần hình chạy tiếp, và render thật."""
import shutil
import subprocess

import pytest
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import TimelineItem, Track

A = "claude-moti"
V = {"id": "v", "type": "video", "start": 0, "duration": 1, "src": "x.mp4"}


@pytest.mark.parametrize("bad, message", [
    ({"crop": {"x": 0.6, "w": 0.5}}, "không được quá 1"),
    ({"type": "text", "text": "a", "crop": {}}, "crop/flip_h/flip_v chỉ dùng"),
    ({"type": "audio", "rotation": 5}, "rotation không dùng"),
    ({"type": "text", "text": "a", "transition": {}}, "transition chỉ dùng"),
    ({"keyframes": [{"t": 1, "x": 0}, {"t": 1, "y": 0}]}, "trùng giây"),
])
def test_schema_rules(bad, message):
    with pytest.raises(ValidationError, match=message):
        TimelineItem.model_validate({**V, **bad})


def test_transition_tails():
    def clip(i, start, dur, **kw):
        return {**V, "id": i, "start": start, "duration": dur, **kw}
    track = Track.model_validate({"id": "m", "kind": "video", "items": [
        clip("a", 0, 2), clip("b", 2, 0.4, transition={"duration": 1}), clip("c", 2.4, 2, transition={}),
        clip("d", 6, 1, transition={}),  # có khoảng trống phía trước: không có gì để chuyển
        clip("e", 6.8, 1, transition={"duration": 0.5})]})
    assert render.transition_tails(track) == pytest.approx({"a": 0.4, "b": 0.5, "d": 0.3})


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_render_motion(tmp_path):
    from PIL import Image, ImageDraw
    red = tmp_path / "red.mp4"  # đúng 1 giây: hết hình ngay điểm cắt, phải đứng khung cuối chứ không đen
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=270x480:d=1:r=30",
                    "-f", "lavfi", "-i", "sine=440:d=1", "-pix_fmt", "yuv420p", "-shortest", str(red)], check=True)
    quad = tmp_path / "quad.png"  # trái xanh lá, phải xanh dương
    im = Image.new("RGB", (400, 200), (0, 200, 0))
    ImageDraw.Draw(im).rectangle([200, 0, 399, 199], fill=(0, 0, 220))
    im.save(quad)
    jid = jobs.create_job("motion", "Chuyển động", A)["id"]
    d = jobs.job_dir(jid)

    def color(i, start, c, **kw):
        return {"id": i, "type": "color", "start": start, "duration": 1, "style": {"color": c}, **kw}

    def pic(i, start, **kw):
        return {"id": i, "type": "image", "src": str(quad), "start": start, "duration": 1, **kw}
    write(d, "timeline.json", {"version": 1, "width": 270, "height": 480, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": [
            {"id": "r", "type": "video", "src": str(red), "start": 0, "duration": 1},
            color("push", 1, "#0000ff", transition={"type": "push-left", "duration": 0.6}),
            color("mix", 2, "#00ff00", transition={"type": "dissolve", "duration": 0.6}),
            pic("crop", 3, crop={"x": 0.5, "w": 0.5}),
            pic("flip", 4, fit="contain", flip_h=True),
            color("bg", 5, "#000000"),
            color("shut", 6, "#ffffff", transition={"type": "close", "duration": 0.6})]},
        {"id": "fx", "kind": "overlay", "items": [
            color("k", 5, "#ffffff", box={"x": 0.4, "y": 0.4, "w": 0.2, "h": 0.2}, rotation=90,
                  keyframes=[{"t": 0, "x": -0.3}, {"t": 0.8, "x": 0.3, "ease": "linear"}])]}]})
    out = render.render(jid, A)

    def at(t):
        r = d / "work" / f"{t}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", str(r)], check=True)
        f = Image.open(r).convert("RGB")
        return lambda x, y: f.getpixel((int(x * f.width), int(y * f.height)))

    def near(got, want):
        assert all(abs(a - b) < 45 for a, b in zip(got, want)), (got, want)
    f = at(1.3)  # giữa lúc đẩy: đỏ còn nửa trái, xanh vào nửa phải
    near(f(0.2, 0.5), (255, 0, 0))
    near(f(0.8, 0.5), (0, 0, 255))
    near(at(2.3)(0.5, 0.5), (0, 128, 128))
    near(at(3.5)(0.1, 0.5), (0, 0, 220))  # đã cắt nửa trái
    f = at(4.5)
    near(f(0.2, 0.5), (0, 0, 220))
    near(f(0.8, 0.5), (0, 200, 0))
    near(at(5.02)(0.2, 0.5), (255, 255, 255))
    near(at(5.4)(0.5, 0.5), (255, 255, 255))
    f = at(5.9)
    near(f(0.8, 0.5), (255, 255, 255))
    near(f(0.2, 0.5), (0, 0, 0))
    # ô 54x96 xoay 90° thành 96x54: rộng ra hai bên, thấp lại
    near(f(0.8 - 0.15, 0.5), (255, 255, 255))
    near(f(0.8, 0.5 + 0.08), (0, 0, 0))
    f = at(6.3)  # khép nửa chừng: trắng ở mép trên và dưới, giữa còn cảnh cũ
    near(f(0.5, 0.1), (255, 255, 255))
    near(f(0.5, 0.9), (255, 255, 255))
    near(f(0.1, 0.5), (0, 0, 0))
    near(at(6.8)(0.1, 0.5), (255, 255, 255))
    assert media.loudness_lufs(out, 1.1, 0.8) in (None, -70.0)  # tiếng clip trước không lọt qua điểm cắt


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_3d_and_circle_transitions():
    """Giữa chuyển cảnh thấy đúng cảnh cũ và mới ở đúng phía; xong thì cảnh mới phủ kín khung. Dùng được cho component."""
    from PIL import Image
    jid = jobs.create_job("motion", "Chuyển cảnh 3D", A)["id"]
    d = jobs.job_dir(jid)
    kinds = ["cube-left", "cube-up", "flip", "circle", "portal", "strips", "glide-up"]
    red, blue = "#ff0000", "#0000ff"
    items = [{"id": f"s{n}", "type": "component", "component": "SystemDiagram", "start": n, "duration": 1,
              "props": {"nodes": [], "background": blue if n % 2 else red},
              **({"transition": {"type": kinds[n - 1], "duration": 0.6}} if n else {})} for n in range(8)]
    write(d, "timeline.json", {"version": 1, "width": 400, "height": 400, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": items}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def side(sec, x, y):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        r, _, b = im.getpixel((int(x * (im.width - 1)), int(y * (im.height - 1))))
        return "red" if r > 150 and b < 100 else "blue" if b > 150 and r < 100 else "none"

    assert (side(1.3, 0.3, 0.5), side(1.3, 0.7, 0.5)) == ("red", "blue")
    assert (side(2.3, 0.5, 0.3), side(2.3, 0.5, 0.7)) == ("blue", "red")
    assert side(3.1, 0.5, 0.5) == "red" and side(3.5, 0.5, 0.5) == "blue" and side(3.3, 0.05, 0.5) == "none"
    assert (side(4.3, 0.5, 0.5), side(4.3, 0.03, 0.03)) == ("red", "blue")
    assert (side(5.3, 0.5, 0.5), side(5.3, 0.03, 0.03)) == ("blue", "red")
    assert (side(6.3, 0.04, 0.5), side(6.3, 0.96, 0.5)) == ("red", "blue")
    assert (side(7.2, 0.5, 0.97), side(7.2, 0.5, 0.04)) == ("blue", "red")
    for n, new in enumerate(["blue", "red", "blue", "red", "blue", "red", "blue"], 1):
        assert {side(n + 0.8, x, y) for x in (0.02, 0.98) for y in (0.02, 0.98)} == {new}, kinds[n - 1]


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_velocity_collapse_and_pixels_transitions():
    """velocity cắt giữa chừng và không bao giờ hở mép; collapse thu cảnh cũ thành ô vuông trên nền; pixels tràn từ góc
    trên trái. Mốc bắt đầu lẻ khung để bắt lỗi hở một khung đen do làm tròn."""
    from PIL import Image
    jid = jobs.create_job("motion", "Chuyển cảnh Cinetic", A)["id"]
    d = jobs.job_dir(jid)
    red, blue, green = "#ff0000", "#0000ff", "#00ff00"
    starts = [0, 1.12, 2.12, 3.62, 5.0]
    items = [{"id": f"s{n}", "type": "color", "start": starts[n], "duration": round(starts[n + 1] - starts[n], 3),
              "style": {"color": blue if n % 2 else red},
              **({"transition": {"type": kind, "duration": dur}} if kind else {})}
             for n, (kind, dur) in enumerate([(None, 0), ("velocity", 0.45), ("collapse", 0.85), ("pixels", 0.85)])]
    write(d, "timeline.json", {"version": 1, "width": 360, "height": 640, "fps": 30, "background": green, "tracks": [
        {"id": "main", "kind": "video", "items": items}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=1 / 30)

    def side(f, x, y):
        im = Image.open(frames[f]).convert("RGB")
        r, g, b = im.getpixel((int(x * (im.width - 1)), int(y * (im.height - 1))))
        return "red" if r > 150 and b < 100 else "blue" if b > 150 and r < 100 else "ground" if g > 150 else "none"

    corners = [(x, y) for x in (0.02, 0.98) for y in (0.02, 0.98)]
    for f in range(30, 60):  # velocity: chỉ có cảnh cũ hoặc cảnh mới, phủ kín
        assert len({side(f, *c) for c in corners}) == 1 and side(f, 0.02, 0.5) in ("red", "blue"), f
    assert (side(37, 0.5, 0.5), side(43, 0.5, 0.5)) == ("red", "blue")
    f = 64 + 20  # collapse: ô vuông cảnh cũ ở giữa, nền ở quanh
    assert (side(f, 0.5, 0.5), side(f, 0.1, 0.5), side(f, 0.5, 0.2)) == ("blue", "ground", "ground")
    assert all(side(f, 0.5, 0.5) in ("red", "blue") for f in range(60, 110))
    assert side(64 + 27, 0.02, 0.02) == "red"
    f = 109 + 11  # pixels: góc trên trái đã là cảnh mới, góc dưới phải còn cảnh cũ
    assert (side(f, 0.02, 0.02), side(f, 0.98, 0.98)) == ("blue", "red")
    assert {side(109 + 28, *c) for c in corners} == {"blue"}


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_rays_transition():
    """rays: cảnh cũ phóng nhẹ và mờ đi, giữa chừng gần như chỉ còn vạch toả ra bốn phía, rồi cảnh mới hiện đủ."""
    from PIL import Image
    jid = jobs.create_job("motion", "Vạch toả", A)["id"]
    d = jobs.job_dir(jid)
    items = [{"id": "a", "type": "color", "start": 0, "duration": 1, "style": {"color": "#ff0000"}},
             {"id": "b", "type": "color", "start": 1, "duration": 1, "style": {"color": "#0000ff"},
              "transition": {"type": "rays", "duration": 0.6}}]
    write(d, "timeline.json", {"version": 1, "width": 720, "height": 1280, "fps": 30, "background": "#000000", "tracks": [
        {"id": "main", "kind": "video", "items": items}]})
    frames = [Image.open(p).convert("RGB") for p in
              media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=1 / 30)]
    w, h = frames[0].size

    def middle(f):
        return frames[f].getpixel((w // 2, h // 2))

    def grey(f):  # điểm của vạch: sáng và không ngả hẳn đỏ hay xanh dương
        return [(i % w / w, i // w / h) for i, (r, g, b) in enumerate(frames[f].get_flattened_data()) if g > 60]

    reds, blues = [middle(f)[0] for f in range(29, 49)], [middle(f)[2] for f in range(29, 49)]
    assert reds[0] > 200 and blues[-1] > 200 and max(middle(39)) < 70  # khung giữa gần như trống
    assert all(p >= q - 6 for p, q in zip(reds, reds[1:])) and all(p <= q + 6 for p, q in zip(blues, blues[1:]))
    lines = grey(39)
    assert all(sum((x > 0.5) == right and (y > 0.5) == low for x, y in lines) > 20 for right in (0, 1) for low in (0, 1))
    assert not grey(28) and not grey(49)
    assert min(max(frames[49].getpixel(c)) for c in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))) > 200  # không hở mép
