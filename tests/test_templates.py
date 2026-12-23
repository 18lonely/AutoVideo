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
