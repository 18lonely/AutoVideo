"""Chữ uốn quanh vòng tròn (ArcText) và hiệu ứng vào chớp bóng trắng (animation_in: flash), đo trên khung render thật."""
import shutil

import pytest
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import TimelineItem

A = "antigravity-arc"
needs_render = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()), reason="cần ffmpeg + remotion")


def test_flash_needs_a_cut_out_shape():
    def video(**kw):
        return TimelineItem.model_validate({"id": "v", "type": "video", "src": "a.mp4", "start": 0, "duration": 1, "animation_in": "flash", **kw})
    video(matte={"subject": "person"})
    with pytest.raises(ValidationError, match="flash cần"):
        video()  # cả khung là một hình đặc: chớp sẽ trắng xoá màn hình
    with pytest.raises(ValidationError):
        video(matte={}, animation_out="flash")


@needs_render
def test_arc_text_and_flash():
    import numpy as np
    from PIL import Image, ImageDraw
    st = jobs.create_job("motion", "Chữ uốn cong", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    dot = Image.new("RGBA", (540, 540), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse((220, 220, 320, 320), fill=(0, 255, 0, 255))
    (d / "input").mkdir(exist_ok=True)
    dot.save(d / "input" / "dot.png")

    def arc(i, start, **props):
        return {"id": i, "type": "component", "component": "ArcText", "start": start, "duration": 1,
                "props": {"text": "HHHHHH", "x": 0.5, "y": 0.5, "radius": 0.25, "font_size": 60, "color": "#0000ff", **props}}

    flash = {"id": "f", "type": "component", "component": "ArcText", "start": 3, "duration": 1, "animation_in": "flash",
             "props": {"text": "HHHHHH", "x": 0.5, "y": 0.9, "radius": 0.4, "font_size": 60, "color": "#ff0000", "enter": "cut"}}
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 540, "fps": 30, "background": "#000000", "tracks": [
        {"id": "arc", "kind": "overlay", "items": [arc("top", 0), arc("under", 1, angle=180), arc("grow", 2, taper=3, enter="cut"), flash]},
        {"id": "dot", "kind": "overlay", "items": [{"id": "dot", "type": "image", "src": "input/dot.png", "start": 3, "duration": 1, "animation_in": "flash"}]}]})
    out = render.render(jid, A)
    px = [np.asarray(Image.open(p).convert("RGB")).astype(int) for p in media.extract_frames(out, d / "work" / "f", every_sec=1 / 30)]  # ảnh trích ra rộng tối đa 540 px

    def blue(sec):
        f = px[round(sec * 30)]
        ys, xs = np.where((f[..., 2] > 130) & (f[..., 0] < 90))
        return xs - 270, ys - 270

    for sec, sign in ((0.8, -1), (1.8, 1)):  # trên đầu rồi dưới cằm: đều nằm ngoài vòng, bán kính 135, cao tối đa một chữ hoa
        xs, ys = blue(sec)
        dist = np.hypot(xs, ys)
        assert 132 < np.percentile(dist, 1) and np.percentile(dist, 99) < 190
        assert (ys * sign > 0).mean() > 0.95 and abs(xs.mean()) < 8       # đúng phía, cân giữa
        turned = np.degrees(np.arctan2(xs, np.abs(ys)))
        assert np.ptp(turned) > 70                                        # uốn thật, không phải một dòng thẳng
    assert len(blue(0.03)[0]) < 0.5 * len(blue(0.8)[0])                   # từng chữ cái nối nhau hiện ra
    xs, ys = blue(2.5)
    dist = np.hypot(xs, ys)
    assert dist[xs > xs.max() - 25].max() - 135 > 1.8 * (dist[xs < xs.min() + 25].max() - 135)  # chữ cuối vươn cao hơn hẳn chữ đầu

    def white(n):
        return int((px[n].min(-1) > 200).sum())

    def solid(n):
        f = px[n]
        return int(((f[..., 0] > 150) & (f[..., 1] < 90)).sum()), int(((f[..., 1] > 150) & (f[..., 0] < 90)).sum())

    assert [white(n) > 1500 for n in range(90, 96)] == [True, False, True, False, False, False]  # chớp hai lần, cách một khung
    assert solid(90)[1] > 0.9 * solid(95)[1]                              # vật tách nền: bóng nằm sau, vật vẫn nguyên
    assert solid(93)[0] == pytest.approx(solid(100)[0], rel=0.05)         # chữ đứng yên ngay sau cú chớp
    left, right = (np.where(px[n][210:330].min(-1) > 200)[1].mean() for n in (92, 90))
    assert left < 270 < right                                             # hai bóng lệch hai phía ngược nhau
