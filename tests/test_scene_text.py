"""Chữ hoà vào cảnh: mask_gradient, matte (chủ thể che chữ thật khi render), AlongLine, lưới toạ độ."""
import shutil
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT
from videoauto.schemas import TimelineItem

A = "deepseek-scen"


def test_schema_rules():
    base = {"id": "v", "type": "video", "start": 0, "duration": 1, "src": "x.mp4"}
    TimelineItem.model_validate({**base, "matte": {}, "lut": "a.cube"})  # matte + lut được phép
    with pytest.raises(ValidationError, match="matte chỉ cho"):
        TimelineItem.model_validate({**base, "matte": {}, "chroma_key": {}})
    with pytest.raises(ValidationError, match="end phải lớn hơn start"):
        TimelineItem.model_validate({**base, "mask_gradient": {"start": 0.8, "end": 0.5}})
    with pytest.raises(ValidationError, match="mask_gradient không dùng cho audio"):
        TimelineItem.model_validate({"id": "a", "type": "audio", "start": 0, "duration": 1, "src": "a.wav",
                                     "mask_gradient": {}})


needs_all = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()
         and list((Path.home() / ".rembg").rglob("isnet-general-use.onnx"))),
    reason="cần ffmpeg, Remotion và model rembg isnet-general-use",
)


@needs_all
def test_subject_occludes_text_in_render(tmp_path):
    from PIL import Image, ImageDraw
    scene = tmp_path / "cảnh.png"
    im = Image.new("RGB", (1080, 1920), (90, 110, 130))
    ImageDraw.Draw(im).ellipse([290, 710, 790, 1210], fill=(220, 30, 30))  # chủ thể: hình tròn đỏ ở giữa
    im.save(scene)
    st = jobs.create_job("motion", "Scene text", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": [
            {"id": "bg", "type": "image", "src": str(scene), "start": 0, "duration": 1}]},
        {"id": "behind", "kind": "text", "items": [
            {"id": "t", "type": "color", "start": 0, "duration": 1, "style": {"color": "#ffffff"},
             "box": {"x": 0.0, "y": 0.45, "w": 1.0, "h": 0.1}}]},  # dải trắng chạy ngang qua chủ thể
        {"id": "subject", "kind": "overlay", "items": [
            {"id": "cut", "type": "image", "src": str(scene), "start": 0, "duration": 1, "matte": {}}]},
        {"id": "front", "kind": "text", "items": [
            {"id": "al", "type": "component", "component": "AlongLine", "start": 0, "duration": 1,
             "props": {"text": "AB", "path": [{"t": 0, "from": [0.1, 0.8], "to": [0.9, 0.85]}]}}]}]})
    out = render.render(jid, A, preview=True)
    frame = media.extract_frames(out, d / "work" / "f", every_sec=0.5)[-1]
    f = Image.open(frame).convert("RGB")
    w, h = f.size
    on_subject = f.getpixel((w // 2, h // 2))          # dải trắng đi qua giữa hình tròn -> phải bị che (đỏ)
    off_subject = f.getpixel((int(w * 0.08), h // 2))  # ngoài chủ thể -> vẫn thấy dải trắng
    assert on_subject[0] > 150 and on_subject[1] < 90, on_subject
    assert min(off_subject) > 200, off_subject


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_grid_frames(tmp_path):
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=gray:s=320x568:d=2",
                    str(v)], check=True)
    out = media.grid_frames(v, [0, 1.5], tmp_path / "g")
    assert [p.name for p in out] == ["grid_000.00.png", "grid_001.50.png"]
