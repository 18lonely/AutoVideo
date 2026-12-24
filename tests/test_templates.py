"""Template GSAP: schema kiểm tra props theo remotion/templates.json, sổ đăng ký khớp, và render thật có chuyển động."""
import re
import shutil

import pytest
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import TimelineItem, templates_manifest

A = "antigravity-gsap"


def item(**kw):
    return TimelineItem.model_validate({"id": "c", "type": "component", "start": 0, "duration": 2, **kw})


def test_component_schema():
    item(component="KineticTitle", props={"text": "Xin chào"})
    with pytest.raises(ValidationError, match="không có"):
        item(component="Khong Co", props={})
    with pytest.raises(ValidationError, match="thiếu \\['text'\\]"):
        item(component="KineticTitle", props={})
    with pytest.raises(ValidationError, match="lạ \\['txt'\\]"):
        item(component="KineticTitle", props={"text": "a", "txt": "b"})
    with pytest.raises(ValidationError, match="chỉ dùng cho type=component"):
        TimelineItem.model_validate({"id": "t", "type": "text", "start": 0, "duration": 1, "text": "a",
                                     "props": {"x": 1}})


def test_manifest_matches_registry():
    src = (ROOT / "remotion" / "src" / "templates" / "index.ts").read_text(encoding="utf-8")
    block = re.search(r"TEMPLATES[^=]*=\s*\{([^}]*)\}", src).group(1)
    registered = {n.strip() for n in block.split(",") if n.strip()}
    files = {p.stem for p in (ROOT / "remotion" / "src" / "templates").glob("*.tsx")}
    assert registered == set(templates_manifest()) == files


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()),
                    reason="cần ffmpeg + @remotion/gsap")
def test_gsap_templates_animate_in_render():
    st = jobs.create_job("motion", "GSAP", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1920, "fps": 30, "background": "#000000",
                               "tracks": [{"id": "fx", "kind": "overlay", "items": [
                                   {"id": "k", "type": "component", "component": "KineticTitle", "start": 0,
                                    "duration": 2, "props": {"text": "Một hai ba bốn năm", "stagger": 0.15,
                                                             "stroke_width": 0}},
                                   {"id": "l", "type": "component", "component": "LowerThird", "start": 0,
                                    "duration": 2, "box": {"x": 0.06, "y": 0.75, "w": 0.8, "h": 0.12},
                                    "props": {"title": "Nguyễn Văn A", "subtitle": "Nhà sáng tạo"}}]}]})
    out = render.render(jid, A, preview=True)
    frames = media.extract_frames(out, d / "work" / "f", every_sec=0.1)
    from PIL import Image

    def bright(p):
        return sum(1 for px in Image.open(p).convert("L").get_flattened_data() if px > 128)

    start, settled, end = bright(frames[0]), bright(frames[12]), bright(frames[-1])
    assert start < settled * 0.3, (start, settled)  # khung đầu gần như chưa có chữ: GSAP đang chạy theo khung hình
    assert settled > 2000
    assert end < settled  # lower third đã thu về ở cuối


def test_wrong_numbers_are_refused():
    item(component="BarChart", props={"labels": ["A", "B"], "values": [1, 2.5]})
    for bad, why in (({"labels": ["A"], "values": [1, 2]}, "cùng số lượng"), ({"labels": ["A"], "values": ["1"]}, "danh sách số"),
                     ({"labels": [], "values": []}, "ít nhất 1"), ({"labels": ["A"], "values": [-1]}, "không âm")):
        with pytest.raises(ValidationError, match=why):
            item(component="BarChart", props=bad)
    item(component="LineChart", props={"labels": ["A", "B"], "values": [-1, 2]})
    with pytest.raises(ValidationError, match="phải là số"):
        item(component="CountUp", props={"value": "1.000"})
    with pytest.raises(ValidationError, match="0 đến 100"):
        item(component="ProgressRing", props={"percent": 120})


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()),
                    reason="cần ffmpeg + @remotion/gsap")
def test_data_templates_draw_true_proportions():
    from PIL import Image
    st = jobs.create_job("motion", "Số liệu", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    green = {"accent_color": "#00ff00"}
    specs = [("BarChart", {"labels": ["A", "B", "C"], "values": [25, 50, 100], **green}),
             ("ProgressRing", {"percent": 25, "track_color": "#000000", "color": "#ffffff", **green}),
             ("LineChart", {"labels": ["1", "2", "3"], "values": [0, 50, 100], **green}),
             ("CountUp", {"value": 1500, "stroke_width": 0, **green}),
             ("BulletList", {"text": "Một\nHai\nBa", "times": [0, 0.5, 1.0], "stroke_width": 0, **green})]
    write(d, "timeline.json", {"version": 1, "width": 600, "height": 600, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": f"i{n}", "type": "component", "component": c, "start": n * 2, "duration": 2, "props": p}
            for n, (c, p) in enumerate(specs)]}]})
    out = render.render(jid, A)
    frames = media.extract_frames(out, d / "work" / "f", every_sec=0.1)

    def greens(sec):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        w, h = im.size
        return [(i % w / w, i // w / h) for i, (r, g, b) in enumerate(im.get_flattened_data()) if g > 150 and r < 110 and b < 110]

    for n in range(len(specs)):  # khung đầu trống, sau đó hiện dần
        assert len(greens(n * 2)) < len(greens(n * 2 + 1.9)) * 0.5, specs[n][0]

    # thanh: dài đúng tỉ lệ 25 : 50 : 100
    wide = Image.open(frames[0]).width
    rows = {}
    for x, y in greens(1.9):
        rows.setdefault(round(y, 3), []).append(x)
    widths = {max(v) - min(v) for v in rows.values() if len(v) > 0.95 * (max(v) - min(v)) * wide > 0.15 * wide}  # hàng kín, không phải chữ
    assert [min(widths, key=lambda w: abs(w - k)) for k in (0.25, 0.5, 1.0)] == pytest.approx([0.25, 0.5, 1.0], abs=0.02)
    # vòng 25%: chỉ nằm ở góc phần tư trên bên phải (cộng đầu nét bo tròn)
    ring = greens(3.9)
    assert sum(x > 0.49 and y < 0.51 for x, y in ring) / len(ring) > 0.85
    # đường: điểm cuối ở góc trên bên phải
    line = greens(5.9)
    assert max(x for x, _ in line) > 0.95
    # danh sách: từng dòng hiện đúng giây đã đặt
    assert len(greens(8.45)) * 2.5 < len(greens(9.9))


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_phrase_text_and_phrase_captions():
    """Cụm chữ vào dần, rơi xuống lúc ra; phụ đề kiểu phrase chỉ đổi màu cụm quan trọng đúng lúc nói."""
    from PIL import Image
    jid = jobs.create_job("motion", "Cụm chữ", A)["id"]
    d = jobs.job_dir(jid)
    top = {"x": 0, "y": 0.1, "w": 1, "h": 0.2}
    words = [{"t": w, "s": n * 0.4, "e": n * 0.4 + 0.4} for n, w in enumerate(["bạn", "phải", "bấm", "máy,"])]
    items = [{"id": e, "type": "component", "component": "PhraseText", "start": n * 2, "duration": 2, "box": top,
              "props": {"text": "Từ khoá", "enter": e, "exit": "drop", "color": "#00ff00", "font_size": 90, "shadow": False}}
             for n, e in enumerate(["cut", "letters", "words", "blur"])]
    items.append({"id": "sub", "type": "component", "component": "WordCaption", "start": 8, "duration": 2, "box": top,
                  "props": {"words": words, "mode": "phrase", "highlight": ["Bấm máy"], "active_color": "#00ff00",
                            "stroke_width": 0}})
    write(d, "timeline.json", {"version": 1, "width": 600, "height": 600, "fps": 30, "background": "#000000",
                               "tracks": [{"id": "fx", "kind": "overlay", "items": items}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def greens(sec):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        return [i // im.width / im.height for i, (r, g, b) in enumerate(im.get_flattened_data()) if g > 150 and r < 110 and b < 110]

    full = len(greens(1))
    assert full > 1000
    assert len(greens(0)) > full * 0.9  # bật thẳng: đủ chữ ngay khung đầu
    for n in (1, 2, 3):
        assert len(greens(n * 2)) < full * 0.1 and len(greens(n * 2 + 1)) > full * 0.9
    low = greens(1.8)  # đang rơi: thấp hơn chỗ đứng
    assert low and sum(low) / len(low) > sum(greens(1)) / full + 0.03
    assert not greens(8.6) and len(greens(9)) > 500  # "bấm" nói ở giây 0,8 của dòng


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_ten_text_effects():
    """Trượt nhoè vào từ trái ra bên phải, neon có quầng sáng, từng từ một ở cùng chỗ, chữ xếp chồng đẩy nhau lên, nét bút vẽ từ đầu đến cuối."""
    from PIL import Image
    jid = jobs.create_job("motion", "Mười kiểu chữ", A)["id"]
    d = jobs.job_dir(jid)
    whip = {"text": "HHHH", "enter": "whip", "exit": "whip", "color": "#00ff00", "font_size": 100, "shadow": False}
    specs = [("PhraseText", whip), ("PhraseText", {**whip, "glow": True}),
             ("WordCaption", {"mode": "single", "color": "#00ff00", "stroke_width": 0, "font_size": 90,
                              "words": [{"t": "HH", "s": 0.2, "e": 0.6}, {"t": "HHHH", "s": 1, "e": 1.5}]}),
             ("RiseStack", {"font_size": 100, "words": [{"t": "HHHH", "s": 0.2, "color": "#00ff00"}, {"t": "HHHH", "s": 1, "color": "#0000ff"}]}),
             ("DrawLine", {"points": [[0.1, 0.5], [0.5, 0.3], [0.9, 0.5]], "color": "#00ff00", "draw": 1})]
    write(d, "timeline.json", {"version": 1, "width": 600, "height": 600, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [{"id": f"i{n}", "type": "component", "component": c, "start": n * 2, "duration": 2, "props": p}
                                                  for n, (c, p) in enumerate(specs)]}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def spots(sec, ch=1, least=150):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        return [(i % im.width / im.width, i // im.width / im.height) for i, px in enumerate(im.get_flattened_data())
                if px[ch] > least and px[2 if ch == 1 else 1] < 110]

    def mid(pts, axis=0):
        return sum(p[axis] for p in pts) / len(pts)

    assert mid(spots(0.1, least=60)) < 0.45 and mid(spots(1)) == pytest.approx(0.5, abs=0.02) and mid(spots(1.9, least=60)) > 0.55
    assert len(spots(0.1, least=230)) < len(spots(1, least=230)) * 0.5  # đang trượt thì nhoè
    assert len(spots(3, least=25)) > len(spots(1, least=25)) * 1.3  # quầng sáng quanh chữ
    assert not spots(4.1)
    one, gap, two = spots(4.4), spots(4.8), spots(5.5)
    assert len(gap) == pytest.approx(len(one), rel=0.02) and len(two) == pytest.approx(len(one) * 2, rel=0.1)  # giữ từ cũ đến khi có từ mới
    assert mid(two) == pytest.approx(mid(one), abs=0.02) and mid(two, 1) == pytest.approx(mid(one, 1), abs=0.02)
    assert not spots(6.1) and mid(spots(6.3), 1) > mid(spots(6.8), 1) + 0.02  # đang trồi lên
    assert not spots(6.8, 2) and mid(spots(7.8), 1) < mid(spots(6.8), 1) - 0.04 < mid(spots(7.8, 2), 1) - 0.1  # từ sau đẩy từ trước lên
    first, last = spots(8.3), spots(9.3)
    assert min(x for x, _ in first) < 0.12 and max(x for x, _ in first) < 0.5 and max(x for x, _ in last) > 0.88


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_system_diagram_follows_its_times():
    """Khối hiện đúng giây, dời đúng chỗ, đỏ khi quá tải; gói dữ liệu chạy từ khối này sang khối kia."""
    from PIL import Image
    jid = jobs.create_job("motion", "Sơ đồ", A)["id"]
    d = jobs.job_dir(jid)
    props = {"nodes": [{"id": "a", "x": 0.2, "y": 0.5, "color": "#0000ff", "states": [{"t": 2, "state": "hot"}]},
                       {"id": "b", "x": 0.8, "y": 0.5, "color": "#0000ff", "at": 0.5,
                        "moves": [{"t": 2, "y": 0.8}]}],
             "links": [{"from": "a", "to": "b"}],
             "flows": [{"path": ["a", "b"], "start": 1, "end": 1, "hop": 1, "color": "#00ff00"}]}
    write(d, "timeline.json", {"version": 1, "width": 1200, "height": 600, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "s", "type": "component", "component": "SystemDiagram", "start": 0, "duration": 3, "props": props}]}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def centre(sec, want, left=0.0, right=1.0):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        pts = [(i % im.width / im.width, i // im.width / im.height) for i, px in enumerate(im.get_flattened_data()) if want(*px)]
        pts = [p for p in pts if left <= p[0] < right]
        return [sorted(v)[len(v) // 2] for v in zip(*pts)] if len(pts) > 30 else None  # trung vị: bỏ qua vài điểm của emoji

    def blue(r, g, b):
        return b > 150 and r < 90 and g < 90

    def red(r, g, b):
        return r > 200 and g < 120 and b < 140

    def green(r, g, b):
        return g > 180 and r < 90 and b < 90

    assert centre(0.3, blue, 0.5) is None and centre(1.8, blue, 0.5) == pytest.approx([0.8, 0.5], abs=0.03)
    assert centre(2.8, blue, 0.5) == pytest.approx([0.8, 0.8], abs=0.03)
    assert centre(1.8, red) is None and centre(2.8, red) == pytest.approx([0.2, 0.5], abs=0.03)
    x1, x2 = centre(1.35, green)[0], centre(1.65, green)[0]
    assert 0.3 < x1 < x2 < 0.7


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_system_diagram_status_palette():
    """palette=status: quá tải đỏ trầm, xong xanh lá, bảng mạch mờ hơn; không đặt palette thì giữ màu cũ."""
    from PIL import Image
    jid = jobs.create_job("motion", "Màu trạng thái", A)["id"]
    d = jobs.job_dir(jid)
    props = {"nodes": [{"id": "a", "x": 0.25, "y": 0.5, "scale": 1.2, "states": [{"t": 0, "state": "hot"}]},
                       {"id": "b", "x": 0.75, "y": 0.5, "scale": 1.2, "states": [{"t": 0, "state": "done"}]}],
             "background": "#060808", "board": "#0A0E13", "pattern": "circuit"}
    write(d, "timeline.json", {"version": 1, "width": 1200, "height": 600, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "old", "type": "component", "component": "SystemDiagram", "start": 0, "duration": 1, "props": props},
            {"id": "new", "type": "component", "component": "SystemDiagram", "start": 1, "duration": 1, "props": {**props, "palette": "status"}}]}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)
    old, new = (Image.open(frames[n]).convert("RGB") for n in (7, 17))

    def side(im, x):  # mép khối phía giữa khung: không vướng icon, nhãn, lớp tối viền khung
        return im.getpixel((round(im.width * (x + (0.09 if x < 0.5 else -0.09))), im.height // 2))

    assert side(old, 0.25) == pytest.approx((0xD9, 0x2B, 0x45), abs=14)
    assert side(new, 0.25) == pytest.approx((0xA8, 0x3A, 0x4B), abs=14)
    assert side(new, 0.75) == pytest.approx((0x1F, 0x6B, 0x4C), abs=14)

    def circuit(im):  # đường mạch nổi hơn mặt bàn bao nhiêu, đo ở khe giữa hai khối
        low, high = im.crop((im.width * 47 // 100, im.height // 5, im.width * 53 // 100, im.height * 4 // 5)).convert("L").getextrema()
        return high - low

    assert 0 < circuit(new) < circuit(old) / 2


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_slogan_text_perspective_and_gradient():
    """Khẩu hiệu: đầu item chưa đủ chữ, chữ V to ở hai đầu, slant to dần về phải (tilt âm thì ngược lại), màu chuyển từ trên xuống."""
    from PIL import Image
    jid = jobs.create_job("motion", "Khẩu hiệu", A)["id"]
    d = jobs.job_dir(jid)
    shapes = [{"shape": "flat"}, {"shape": "bend"}, {"shape": "slant"}, {"shape": "slant", "tilt": -0.5}]
    items = [{"id": f"s{n}", "type": "component", "component": "SloganText", "start": n, "duration": 1,
              "props": {"text": "HHH HHH", "font_size": 110, "top_color": "#ffff00", "bottom_color": "#ff0000",
                        "edge_color": "#0000ff", **p}} for n, p in enumerate(shapes)]
    write(d, "timeline.json", {"version": 1, "width": 800, "height": 400, "fps": 30, "background": "#000000",
                               "tracks": [{"id": "fx", "kind": "overlay", "items": items}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def letters(sec):
        """Cột → (hàng, độ xanh lá) của các điểm thuộc mặt chữ."""
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        cols = {}
        for i, (r, g, b) in enumerate(im.get_flattened_data()):
            if r > 200 and b < 60:
                cols.setdefault(i % im.width, []).append((i // im.width, g))
        return cols

    def heights(n):
        """Chiều cao nét đứng ở đầu trái, giữa, đầu phải."""
        cols = letters(n + 0.8)
        x0, x1 = min(cols), max(cols)
        tall = lambda a, b: max(len(v) for x, v in cols.items() if a <= (x - x0) / (x1 - x0) <= b)
        return tall(0, 0.15), tall(0.38, 0.62), tall(0.85, 1)

    for n in range(4):
        begin, full = (sum(map(len, letters(n + at).values())) for at in (0, 0.8))
        assert begin < full * 0.5  # đang lao vào, còn nhoè và ở ngoài khung
    a, m, b = heights(0)
    assert a == pytest.approx(m, abs=3) and b == pytest.approx(m, abs=3)
    a, m, b = heights(1)
    assert a > m * 1.2 and b > m * 1.2 and a == pytest.approx(b, rel=0.08)
    a, m, b = heights(2)
    assert a < m < b
    a, m, b = heights(3)
    assert a > m > b
    stem = max(letters(0.8).values(), key=len)
    assert stem[0][1] > 150 > 100 > stem[-1][1]


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_stack_text_dot_burst_and_glow_chart():
    """Từng từ hiện đúng mốc, màu chuyển ngang; vành chấm nở ra rồi mất hẳn; số của mốc bật đúng giây, mốc chính ở góc trên phải."""
    from PIL import Image
    jid = jobs.create_job("motion", "Xanh ngọc", A)["id"]
    d = jobs.job_dir(jid)
    stack = {"lead": "ab", "text": "HHH HHH HHH", "tail": "cd", "side_color": "#0000ff", "mid_color": "#00ff00", "lead_color": "#ff0000",
             "tail_color": "#ff0000", "font_size": 90}
    items = [("StackText", {**stack, "times": [0.1, 0.4, 0.8, 1.2, 1.6]}), ("StackText", {**stack, "times": [0, 0, 0.5], "reveal": "block"}),
             ("DotBurst", {"color": "#00ff00", "spread": 1}),
             ("GlowChart", {"labels": ["1", "2", "3"], "values": [0, 50, 100], "marks": [2, 3], "times": [1.3, 1.6], "grow": 0.8,
                            "accent_color": "#0000ff", "panel_color": "#000000", "focus_color": "#ffff00"})]
    write(d, "timeline.json", {"version": 1, "width": 800, "height": 600, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": f"i{n}", "type": "component", "component": c, "start": n * 2, "duration": 2, "props": p,
             **({"box": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.8}} if c == "GlowChart" else {})} for n, (c, p) in enumerate(items)]}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)

    def pixels(sec, want):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        return [(i % im.width / im.width, i // im.width / im.height, px) for i, px in enumerate(im.get_flattened_data()) if want(*px)]

    def main(r, g, b):
        return r < 90 and g + b > 150

    def bright_green(r, g, b):
        return g > 180 and r < 90 and b < 90

    counts = [len(pixels(s, main)) for s in (0.3, 0.7, 1.1, 1.5)]  # 0, 1, 2, 3 từ của tầng chính
    assert counts[0] < 50 and counts[2] == pytest.approx(counts[1] * 2, rel=0.1) and counts[3] == pytest.approx(counts[1] * 3, rel=0.1)
    row = sorted(pixels(1.9, main))
    left, middle, right = (row[int(len(row) * q)][2] for q in (0.02, 0.5, 0.98))
    assert left[2] > 180 and right[2] > 180 and middle[1] > 180 > 60 > middle[2]
    red = [y for _, y, _ in pixels(1.9, lambda r, g, b: r > 180 and g < 60 and b < 60)]
    ys = [y for _, y, _ in row]
    assert min(red) < min(ys) and max(red) > max(ys)  # dẫn ở trên, đuôi ở dưới
    assert len(pixels(2.5, bright_green)) > len(pixels(3.5, bright_green)) * 1.3  # khối đặc trước khi thành chữ

    def reach(sec):
        return max(abs(x - 0.5) for x, _, _ in pixels(sec, bright_green))

    assert reach(4.1) < reach(4.3) and not pixels(5.2, bright_green)

    def yellow(r, g, b):
        return r > 200 and g > 200 and b < 120

    assert not pixels(7.5, yellow)
    hot = pixels(7.9, yellow)
    assert hot and min(x for x, _, _ in hot) > 0.6 and sum(y for _, y, _ in hot) / len(hot) < 0.5


def tone_columns(frames):
    """Hàm (giây, màu, vùng 0..1) -> hoành độ 0..1 của các điểm mang màu trạng thái đó trong FlowBoard."""
    from colorsys import rgb_to_hsv

    from PIL import Image
    hue = {"ok": 152, "bad": 351, "warn": 42, "info": 193}  # nén video làm lệch màu, sắc độ thì gần như giữ nguyên

    def is_tone(px, name):
        h, sat, v = rgb_to_hsv(*(c / 255 for c in px))
        return sat > 0.35 and v > 0.55 and abs((h * 360 - hue[name] + 180) % 360 - 180) < 16

    def xs(sec, name, x0, y0, x1, y1):
        im = Image.open(frames[round(sec * 10)]).convert("RGB")
        full = im.width
        im = im.crop([round(v * full) for v in (x0, y0, x1, y1)])
        return [i % im.width / full + x0 for i, px in enumerate(im.get_flattened_data()) if is_tone(px, name)]
    return xs


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_flow_board_follows_its_times():
    """Thẻ hiện đúng giây và đổi màu theo trạng thái; thanh đo, lưới ô, dãy ký tự đúng số; thẻ không nhắc tới thì mờ."""
    jid = jobs.create_job("motion", "Sơ đồ phẳng", A)["id"]
    d = jobs.job_dir(jid)
    props = {"cards": [
        {"id": "a", "x": 0.05, "y": 0.05, "w": 0.4, "h": 0.25, "tone": "ok", "states": [{"t": 2, "tone": "bad"}]},
        {"id": "b", "x": 0.55, "y": 0.05, "w": 0.4, "h": 0.25, "tone": "info", "at": 1},
        {"id": "m", "x": 0.05, "y": 0.4, "w": 0.9, "h": 0.12,
         "body": [{"kind": "meter", "points": [{"t": 1, "value": 20}, {"t": 2, "value": 90}]}]},
        {"id": "g", "x": 0.05, "y": 0.55, "w": 0.9, "h": 0.2,
         "body": [{"kind": "grid", "cols": 10, "rows": 1, "fill": {"t": 1, "end": 2, "count": 6, "tone": "warn"}}]},
        {"id": "k", "x": 0.05, "y": 0.78, "w": 0.9, "h": 0.17, "body": [{"kind": "tokens", "text": "ABC", "ops": [
            {"t": 1, "op": "insert", "i": 0, "text": "X", "tone": "ok"}, {"t": 1.5, "op": "delete", "i": 3}]}]}],
        "links": [{"from": "a", "to": "b", "at": 2, "tone": "warn"}],
        "beats": [{"t": 3.5, "title": "", "focus": ["a"]}]}
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1080, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "f", "type": "component", "component": "FlowBoard", "start": 0, "duration": 4.5, "props": props}]}]})
    frames = media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1)
    xs = tone_columns(frames)
    left, right, wire = (0, 0, 0.47, 0.32), (0.53, 0, 1, 0.32), (0.46, 0.05, 0.54, 0.3)
    assert len(xs(0, "ok", *left)) > 500 and not xs(0.8, "info", *right) and len(xs(2.5, "info", *right)) > 500
    assert len(xs(2.8, "bad", *left)) > 500 and not xs(2.8, "ok", *left)
    assert not xs(1.8, "warn", *wire) and len(xs(2.8, "warn", *wire)) > 50
    bar = (0.08, 0.42, 0.82, 0.5)
    low, high = xs(0.5, "ok", *bar), xs(2.8, "bad", *bar)
    assert len(high) > len(low) * 2.5  # 20% -> 90%, xanh lá -> đỏ
    cells = xs(2.8, "warn", 0.05, 0.56, 0.95, 0.74)
    assert 0.55 < max(cells) < 0.62  # đầy 6/10 ô
    row = (0.06, 0.8, 0.94, 0.94)
    assert not xs(0.8, "ok", *row) and max(xs(1.45, "ok", *row)) < 0.45  # X chèn vào đầu dãy
    assert min(xs(1.8, "bad", *row)) > 0.55 and not xs(2.8, "bad", *row)  # C (cuối dãy) đỏ rồi biến mất
    assert not xs(4.2, "info", *right) and len(xs(4.2, "bad", *left)) > 500  # chỉ thẻ đang nói còn sáng


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_flow_board_key_moments():
    """Thẻ lệnh bay tới đích đúng giờ, sóng tròn nở ra, thẻ nứt ở giữa, nét gạch dưới kéo từ trái sang."""
    jid = jobs.create_job("motion", "Khoảnh khắc", A)["id"]
    d = jobs.job_dir(jid)
    props = {"cards": [{"id": "a", "x": 0.05, "y": 0.1, "w": 0.25, "h": 0.2}, {"id": "b", "x": 0.7, "y": 0.1, "w": 0.25, "h": 0.2},
                       {"id": "k", "x": 0.2, "y": 0.6, "w": 0.6, "h": 0.2, "tone": "bad", "crack": 1.5}],
             "flights": [{"t": 0.5, "from": "a", "to": "b", "text": "MUA"}],
             "pulses": [{"t": 1.6, "card": "b", "from": "k"}],
             "beats": [{"t": 2, "note": "*mmmmmmmm*", "tone": "warn", "underline": True}], "note_y": 0.9}
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1080, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "f", "type": "component", "component": "FlowBoard", "start": 0, "duration": 3, "props": props}]}]})
    xs = tone_columns(media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=0.1))
    sky, below = (0, 0, 1, 0.35), (0.5, 0.31, 1, 0.55)

    def middle(sec):
        found = xs(sec, "info", *sky)
        return (min(found) + max(found)) / 2 if found else None

    assert middle(0.4) is None and middle(0.7) < 0.4 and middle(1.3) > 0.6 and middle(1.7) is None
    assert not xs(1.5, "ok", *below)
    early, late = xs(1.8, "ok", *below), xs(2.1, "ok", *below)
    assert max(late) - min(late) > max(early) - min(early) > 0.05
    seam = (0.45, 0.65, 0.55, 0.75)
    assert not xs(1.4, "bad", *seam) and len(xs(2.5, "bad", *seam)) > 60
    under = (0.1, 0.925, 0.9, 0.96)
    assert not xs(2.1, "warn", *under)
    drawing, drawn = xs(2.3, "warn", *under), xs(2.8, "warn", *under)
    assert max(drawing) < max(drawn) - 0.02 and min(drawing) == pytest.approx(min(drawn), abs=0.02)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()),
                    reason="cần ffmpeg + @remotion/gsap")
def test_wave_text_follows_words_and_beats():
    import numpy as np
    from PIL import Image
    st = jobs.create_job("motion", "Chữ sóng", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    words = [{"t": "HHHHHH", "s": 0.2}, {"t": "HHHHHH", "s": 1.0}]
    write(d, "timeline.json", {"version": 1, "width": 800, "height": 300, "fps": 30, "background": "#000000", "tracks": [
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "w", "type": "component", "component": "WaveText", "start": 0, "duration": 3,
             "props": {"words": words, "beat": 0.5, "font_size": 70, "stroke_width": 0, "color": "#0000ff", "active_color": "#ff0000"}}]}]})
    out = render.render(jid, A)
    px = [np.asarray(Image.open(p).convert("RGB")).astype(int) for p in media.extract_frames(out, d / "work" / "f", every_sec=0.1)]
    red = [int(((f[..., 0] > 120) & (f[..., 2] < 100)).sum()) for f in px]
    blue = [int(((f[..., 2] > 120) & (f[..., 0] < 100)).sum()) for f in px]
    assert red[1] == 0 and red[5] > 500 and blue[5] == 0   # từ đầu bật đúng 0,2 giây, từ sau chưa hiện
    assert blue[9] == 0 and blue[13] > 500 and red[13] > 500  # 1,0 giây: từ đầu đổi màu đã hát, từ sau thành màu đang hát

    def tops(f):  # mép trên của chữ theo từng cột: đường sóng
        on = f.max(-1) > 120
        cols = np.where(on.sum(0) > 20)[0]
        return on[:, cols].argmax(0)

    at_beat, between = tops(px[20]), tops(px[24])
    assert at_beat.max() - at_beat.min() > 14                    # các chữ cao thấp khác nhau
    assert np.ptp(at_beat) > np.ptp(between) * 1.3               # đúng phách sóng cao hơn hẳn giữa hai phách
