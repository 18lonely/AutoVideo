"""Bộ mẫu "khối vuông tím": PixelText, GlowRing, ArcText enter=roll, đo trên khung render thật."""
import shutil

import pytest

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import Timeline
from videoauto.visual_qa import text_probes

A = "antigravity-pixel"
needs_render = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()), reason="cần ffmpeg + remotion")


def comp(i, name, start, dur, box=None, **props):
    return {"id": i, "type": "component", "component": name, "start": start, "duration": dur, "props": props, **({"box": box} if box else {})}


def test_ring_is_not_measured_as_text():
    tl = Timeline.model_validate({"version": 1, "width": 540, "height": 960, "fps": 30, "tracks": [
        {"id": "fx", "kind": "overlay", "items": [comp("ring", "GlowRing", 0, 1), comp("key", "PixelText", 0, 1, text="HH")]}]})
    assert {p["id"] for p in text_probes(tl)} == {"key"}


@needs_render
def test_pixel_ring_and_rolling_arc_follow_their_times():
    import numpy as np
    from PIL import Image
    st = jobs.create_job("motion", "Khối vuông", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    box = {"x": 0.1, "y": 0.3, "w": 0.8, "h": 0.4}  # 54..486 ngang, 162..378 dọc
    red = {"color_from": "#ff0000", "color_to": "#0000ff"}
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 540, "fps": 30, "background": "#808080", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            comp("short", "PixelText", 0, 1.5, box, text="HHH", **red), comp("long", "PixelText", 1.5, 1.5, box, text="Ộ HHHH gH", **red),
            comp("ring", "GlowRing", 3, 1, x=0.5, y=0.5, size=0.4, color="#ff0000", line_color="#00ff00"),
            comp("arc", "ArcText", 4, 1.5, text="HHHHHH", x=0.5, y=0.4, radius=0.25, angle=180, font_size=50, color="#0000ff", outline_color="#ffffff",
                 enter="roll", trail="line", trail_color="#ff0000"),
            comp("fly", "ArcText", 5.5, 1.5, text="HHH", x=0.5, y=0.4, radius=0.25, angle=180, font_size=50, color="#0000ff", enter="roll",
                 trail="squares", trail_color="#ff0000")]}]})
    out = render.render(jid, A)
    px = [np.asarray(Image.open(p).convert("RGB")).astype(int) for p in media.extract_frames(out, d / "work" / "f", every_sec=1 / 30)]

    def spots(sec, test):
        ys, xs = np.where(test(px[round(sec * 30)]))
        return xs, ys

    def ink(sec):
        return spots(sec, lambda f: f.max(-1) - f.min(-1) > 60)

    # PixelText: quét từ trái sang phải; từ ngắn và từ dài xong cùng lúc; chữ vừa khít box, đứng yên, rồi mờ hết
    for start in (0, 1.5):
        assert 50 <= ink(start)[0].min() and ink(start)[0].max() < 260
        xs, ys = ink(start + 1.2)
        assert abs(xs.min() - 54) < 6 and abs(xs.max() - 486) < 6
        assert ys.min() > 158 and ys.max() < 382                              # cả dấu và đuôi chữ nằm trong box
        assert abs(px[round((start + 1.1) * 30)] - px[round((start + 1.25) * 30)]).mean() < 0.5
        assert len(ink(start + 0.72)[0]) == pytest.approx(len(xs), rel=0.05)
        assert len(ink(start + 1.46)[0]) < 0.05 * len(xs)
    f = px[36]
    assert f[270, 60:80, 0].mean() > f[270, 60:80, 2].mean() + 80 and f[270, 460:480, 2].mean() > f[270, 460:480, 0].mean() + 80  # đỏ sang xanh
    def solid(n):
        return px[n].max(-1) - px[n].min(-1) > 60
    assert sum(int((solid(n) & ~solid(36)).sum()) for n in range(3)) > 300    # có ô vuông lẻ nằm ngoài nét chữ

    # GlowRing: nở ra, rỗng ở giữa, có nét mảnh, hết sau 0,75 giây
    def ring(sec):
        xs, ys = spots(sec, lambda f: f[..., 0] - f[..., 1] > 60)
        return np.hypot(xs - 270, ys - 270)
    small, big = ring(3.1), ring(3.35)
    assert np.median(small) + 40 < np.median(big) < 230 and big.min() > 90
    assert len(spots(3.35, lambda f: f[..., 1] - f[..., 0] > 60)[0]) > 100
    assert len(ink(3.8)[0]) == 0

    # ArcText roll: từ trái lăn về giữa, có viền trắng, nét cong vẽ từ trái rồi xoá từ trái
    def blue(sec):
        return spots(sec, lambda f: f[..., 2] - f[..., 0] > 90)[0]

    def line(sec):
        return spots(sec, lambda f: f[..., 0] - f[..., 2] > 90)[0]
    assert blue(4.1).mean() < 262 and abs(blue(4.8).mean() - 270) < 4
    assert len(spots(4.8, lambda f: f.min(-1) > 230)[0]) > 300
    assert line(4.25).max() < 270 < line(4.9).max() - 80
    assert line(5.33).min() > line(4.9).min() + 60
    assert len(blue(5.47)) < 0.1 * len(blue(4.8))
    # ô vuông: chạy từ trái sang phải rồi tan; không có viền thì không có vùng trắng
    assert line(5.7).mean() < line(6.1).mean() and len(line(6.8)) == 0
    assert len(spots(6.3, lambda f: f.min(-1) > 230)[0]) == 0
