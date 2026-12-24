"""Bộ mẫu "thẻ kính xanh": MixText, StepTitle, GlassCards, BlurVeil, đo trên khung render thật."""
import shutil

import pytest

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import Timeline
from videoauto.timeline import _content
from videoauto.visual_qa import text_probes

A = "antigravity-glass"
needs_render = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()), reason="cần ffmpeg + remotion")


def comp(i, name, start, dur, box=None, **props):
    return {"id": i, "type": "component", "component": name, "start": start, "duration": dur, "props": props, **({"box": box} if box else {})}


def test_veil_is_not_measured_as_text_and_mixed_text_is_listed():
    mix = comp("m", "MixText", 0, 1, rows=[{"parts": [{"t": "có một"}, {"t": "bộ quà", "v": "key"}]}])
    tl = Timeline.model_validate({"version": 1, "width": 540, "height": 960, "fps": 30, "tracks": [
        {"id": "fx", "kind": "overlay", "items": [comp("v", "BlurVeil", 0, 1), mix]}]})
    assert {p["id"] for p in text_probes(tl)} == {"m"}
    assert _content(mix) == 'MixText "có một bộ quà"'


@needs_render
def test_glass_style_follows_its_times():
    import numpy as np
    from PIL import Image
    st = jobs.create_job("motion", "Thẻ kính", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    stripes = Image.new("RGB", (540, 540))
    stripes.putdata([(255, 255, 255) if x // 10 % 2 else (0, 0, 0) for _ in range(540) for x in range(540)])
    (d / "input").mkdir(exist_ok=True)
    stripes.save(d / "input" / "s.png")
    full = {"x": 0, "y": 0, "w": 1, "h": 1}
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 540, "fps": 30, "background": "#000000", "tracks": [
        {"id": "pic", "kind": "video", "items": [{"id": "s", "type": "image", "src": "input/s.png", "start": 4, "duration": 3}]},
        {"id": "fx", "kind": "overlay", "items": [
            comp("mix", "MixText", 0, 1.5, full, font_size=90, rows=[{"parts": [{"t": "HHHHH", "v": "key", "s": 0}]}, {"parts": [{"t": "HH", "v": "key", "box": "blue", "s": 0.5}]}]),
            comp("step", "StepTitle", 1.5, 1, full, font_size=90, number="8", title="HH", voice="key", times=[0, 0.5]),
            comp("cards", "GlassCards", 2.5, 1.5, full, font_size=30, focus=[{"t": 0.9, "card": 2}], cards=[
                {"icon": "gift", "label": "A", "at": 0, "rank": 1, "rank_at": 0.4}, {"icon": "check", "label": "B", "at": 0.3, "rank": 2, "rank_at": 0.4}]),
            comp("none", "BlurVeil", 4, 1, blur=20, fade_in=0.3), comp("light", "BlurVeil", 5, 1, tone="light"), comp("dark", "BlurVeil", 6, 1, tone="dark")]}]})
    out = render.render(jid, A)
    px = [np.asarray(Image.open(p).convert("RGB")).astype(int) for p in media.extract_frames(out, d / "work" / "f", every_sec=1 / 30)]

    def at(sec):
        return px[round(sec * 30)]

    # MixText: trắng ở trái, xanh ở phải; ô nền chỉ có từ mốc của nó và quét từ trái sang; ra thì mờ hết
    top = at(1.0)[:270]
    lit = top.max(-1) > 200
    cols = np.where(lit.any(0))[0]
    third = (cols.max() - cols.min()) // 5
    red = [top[:, a:a + third][lit[:, a:a + third]][:, 0].mean() for a in (cols.min(), cols.max() - third)]
    assert red[0] > 215 and red[1] < 175

    def box(sec):
        f = at(sec)[270:]
        return np.where(((f[..., 2] > 150) & (f[..., 0] < 100)).sum(0) > 8)[0]

    assert len(box(0.45)) == 0
    assert box(0.57).max() < box(1.0).max() - 10 and abs(box(0.57).min() - box(1.0).min()) < 6
    assert at(1.48).max() < 120

    # StepTitle: số chỉ có nét viền, rồi đổ đầy; tên ý vào sau
    def ink(sec, a=0, b=540):
        return int((at(sec)[:, a:b].max(-1) > 150).sum())
    assert 0 < ink(1.57, 0, 110) < 0.5 * ink(2.2, 0, 110)
    assert ink(1.9, 190) == 0 and ink(2.3, 190) > 500

    # GlassCards: thẻ vào đúng giây, bục hạng 1 cao hơn hạng 2, thẻ không được nói tới mờ đi
    def card(sec, right):
        f = at(sec)[:, 300:520] if right else at(sec)[:, 20:240]
        return np.where((f.min(-1) > 60).mean(1) > 0.5)[0]
    assert len(card(2.7, False)) > 40 and len(card(2.7, True)) == 0
    assert card(3.35, False).min() < card(3.35, True).min() - 15
    assert abs(card(3.35, False).max() - card(3.35, True).max()) <= 2       # chân bục thẳng hàng
    left, right = (np.percentile(at(3.8)[:, a:b].min(-1), 97) for a, b in ((20, 240), (300, 520)))
    assert left < 0.7 * right

    # BlurVeil: sọc đen trắng tan dần thành xám đều; sáng và xanh đêm đúng tông, mép không tối
    def contrast(sec):
        return at(sec)[270, 100:440].mean(-1).std()
    assert contrast(4.0) > 110 and contrast(4.5) < 12
    assert at(5.5).mean() > 175 and at(5.5)[:4].mean() > 0.85 * at(5.5).mean()
    dark = at(6.5).mean((0, 1))
    assert dark[2] > dark[0] + 25 and dark.mean() < 110


@needs_render
def test_digits_roll_and_cards_slide_into_each_other():
    import numpy as np
    from PIL import Image
    st = jobs.create_job("motion", "Số lăn", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    full = {"x": 0, "y": 0, "w": 1, "h": 1}

    def number(i, start, **kw):
        return comp(i, "MixText", start, 1, full, font_size=200, color_to="#FFFFFF", rows=[{"parts": [{"t": "35%", "v": "key", "s": 0, **kw}]}])
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 540, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [number("roll", 0, roll=True), number("flat", 1), comp("cards", "GlassCards", 2, 2, full, font_size=30, cards=[
            {"icon": "file", "label": "A", "at": 0, "into": 3, "into_at": 0.6}, {"icon": "check", "label": "B", "at": 0}, {"icon": "building", "label": "C", "at": 0}])]}]})
    out = render.render(jid, A)
    px = [np.asarray(Image.open(p).convert("L")).astype(int) for p in media.extract_frames(out, d / "work" / "f", every_sec=1 / 30)]

    def off(sec):  # khác bao nhiêu so với số viết thẳng, đã đứng yên
        return int((abs(px[round(sec * 30)] - px[round(1.7 * 30)]) > 90).sum())
    assert off(0.25) > 4000                       # đang lăn: chưa phải số đích
    assert off(0.75) < 600                        # lăn xong: trùng số viết thẳng, đúng chỗ, đúng cỡ
    rows = [np.where((px[round(s * 30)] > 150).any(1))[0] for s in (0.3, 0.75)]
    assert abs(rows[0].min() - rows[1].min()) < 25 and abs(rows[0].max() - rows[1].max()) < 25  # số lăn không tràn khỏi dòng

    def lit(sec, a, b):
        return float((px[round(sec * 30)][:, a:b] > 100).mean())
    first, last = (0, 170), (370, 540)
    assert lit(2.5, *first) > 0.1 and lit(3.3, *first) < 0.01                   # thẻ 1 rời chỗ
    assert lit(3.5, *last) == pytest.approx(lit(2.5, *last), rel=0.03)          # thẻ nhận trở lại cỡ cũ
    assert lit(2.6 + 0.38 * 0.7 + 0.15, *last) > 1.05 * lit(2.5, *last)         # phồng một nhịp lúc nhận
