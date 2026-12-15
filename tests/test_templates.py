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
