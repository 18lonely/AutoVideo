"""Catalog: quét kho thử (ảnh alpha, video nền đen, SFX, font, LUT), tìm kiếm, gắn nhãn, render bằng asset:<id> + LUT + font."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from helpers import BRIEF, PLATFORM, REVIEW, SCRIPT, write
from videoauto import assets, catalog, config, jobs, media, render
from videoauto.config import ROOT
from videoauto.util import VAError

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
A = "codex-cat0"


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


@pytest.fixture
def library(tmp_path, monkeypatch):
    lib = tmp_path / "Kho thử"
    (lib / "Hiệu ứng âm thanh (SFX)" / "Whoosh").mkdir(parents=True)
    (lib / "Chuyển cảnh" / "Light Leaks").mkdir(parents=True)
    (lib / "Emoji").mkdir()
    (lib / "Fonts").mkdir()
    (lib / "LUT").mkdir()
    (lib / "Macro").mkdir()
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([20, 20, 180, 180], fill=(255, 200, 0, 255))
    im.save(lib / "Emoji" / "mặt cười.png")
    # video nền đen, lóe sáng ở giây 1.5–2
    ff("-f", "lavfi", "-i", "color=black:s=320x180:d=3:r=30", "-vf",
       "drawbox=x=0:y=0:w=320:h=180:color=orange:t=fill:enable='between(t,1.5,2)'", str(lib / "Chuyển cảnh" / "Light Leaks" / "leak 1.mp4"))
    # SFX: im lặng rồi tiếng bíp ở giây 0.8
    ff("-f", "lavfi", "-i", "sine=frequency=800:duration=0.2", "-af", "adelay=800|800,apad=pad_dur=0.5",
       str(lib / "Hiệu ứng âm thanh (SFX)" / "Whoosh" / "Whoosh nhanh 01.wav"))
    shutil.copy("C:/Windows/Fonts/arial.ttf", lib / "Fonts" / "arial.ttf")
    (lib / "LUT" / "warm.cube").write_text(
        "LUT_3D_SIZE 2\n0 0 0\n1 0.1 0\n0 1 0\n1 1 0\n0 0 0.8\n1 0.1 0.8\n0 1 0.8\n1 1 0.8\n", encoding="utf-8")
    (lib / "Macro" / "Title.drfx").write_text("x")
    (lib / "Emoji" / "._mặt cười.png").write_text("x")
    monkeypatch.setenv("VIDEOAUTO_ASSET_ROOT", str(lib))
    monkeypatch.setenv("VIDEOAUTO_LEGACY_ROOTS", "")
    config.settings.cache_clear()
    yield lib
    config.settings.cache_clear()


@needs_ffmpeg
def test_scan_search_tag(library):
    res = catalog.scan(workers=2)
    assert res["files"] == 5 and res["analysis_errors"] == 0
    assert res["skipped"]["davinci"] == 1 and res["skipped"]["macos_junk"] == 1
    assert not (library / "_catalog" / "catalog.sqlite").samefile(library / "Emoji" / "mặt cười.png")

    emoji = assets.search("mat cuoi")[0]
    assert "alpha" in emoji["flags"] and emoji["src"].startswith("asset:")
    leak = assets.search("light leak", kind="video")[0]
    assert "dark_bg" in leak["flags"] and 1.4 <= leak["peak_time"] <= 2.0
    sfx = assets.search("whoosh", kind="audio")[0]
    assert 0.7 <= sfx["peak_time"] <= 0.9
    font = assets.search("", kind="font")[0]
    assert "font_vi" in font["flags"] and font["font_family"] == "Arial"
    assert Path(emoji["thumb"]).exists()

    # quét lại: không phân tích lại file không đổi
    assert catalog.scan(workers=2)["analyzed"] == 0

    labels = library / "labels.json"
    labels.write_text(json.dumps([{"root": "new", "folder": "Chuyển cảnh/Light Leaks", "category":
                                   "video/transitions/light-leak", "tags": ["anh sang", "chuyen canh"],
                                   "description": "Ánh sáng nền đen", "use_cases": ["chuyển cảnh"]}]), encoding="utf-8")
    assets.tag_folders(labels, A)
    hit = assets.search("ánh sáng chuyển cảnh")[0]
    assert hit["id"] == leak["id"] and hit["category"] == "video/transitions/light-leak"
    assert assets.search("", category="video/transitions")[0]["id"] == leak["id"]
    # lọc category không được bị cắt mất khi asset khớp nằm sau nhiều asset khác theo thứ tự đường dẫn
    assert assets.search("", category="video/transitions", limit=1)[0]["id"] == leak["id"]

    bad = library / "bad.json"
    bad.write_text(json.dumps([{"root": "new", "folder": "Không tồn tại"}]), encoding="utf-8")
    with pytest.raises(VAError, match="không có trong catalog"):
        assets.tag_folders(bad, A)


@needs_ffmpeg
@pytest.mark.skipif(not (ROOT / "remotion" / "node_modules" / "remotion").exists(), reason="cần Remotion")
def test_render_with_asset_ids_lut_and_font(library):
    catalog.scan(workers=2)
    leak = assets.search("leak", kind="video")[0]["src"]
    emoji = assets.search("mat cuoi")[0]["src"]
    lut = assets.search("warm", kind="lut")[0]["src"]
    font = assets.search("", kind="font")[0]["src"]
    st = jobs.create_job("motion", "Catalog render", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    for name, data in (("platform.json", PLATFORM), ("brief.json", BRIEF), ("script.json", SCRIPT),
                       ("script_review.json", REVIEW)):
        write(d, name, data)
    tl = {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": [
            {"id": "v", "type": "video", "start": 0, "duration": 2, "src": leak, "trim_start": 1,
             "lut": lut, "lut_strength": 0.7}]},
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "e", "type": "image", "start": 0, "duration": 2, "src": emoji, "fit": "contain",
             "box": {"x": 0.35, "y": 0.4, "w": 0.3, "h": 0.17}}]},
        {"id": "text", "kind": "text", "items": [
            {"id": "t", "type": "text", "start": 0, "duration": 2, "text": "Font riêng: đẹp",
             "style": {"font_file": font, "font_size": 90}}]}]}
    write(d, "timeline.json", tl)
    props = json.loads(render.stage(jid).read_text(encoding="utf-8"))
    items = {i["id"]: i for t in props["timeline"]["tracks"] for i in t["items"]}
    assert items["v"]["src"].endswith("-lut.mp4") and items["v"]["trim_start"] == 0
    assert props["fonts"] and items["t"]["style"]["font_family"].startswith('"va-')
    # nguồn 3s, bỏ 1s đầu -> bản sao áp LUT chỉ chứa 2s còn lại
    assert abs(media.probe(d / "public" / items["v"]["src"])["duration"] - 2.0) < 0.2
    out = render.render(jid, A, preview=True)
    assert abs(media.probe(out)["duration"] - 2) < 0.2


@needs_ffmpeg
@pytest.mark.skipif(not (ROOT / "remotion" / "node_modules" / "remotion").exists(), reason="cần Remotion")
def test_chroma_key_green_screen(library, tmp_path):
    green = tmp_path / "phông xanh.mp4"
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=640x360:d=2:r=30", "-vf",
       "drawbox=x=200:y=100:w=240:h=160:color=red:t=fill", str(green))
    st = jobs.create_job("motion", "Chroma", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    tl = {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "bg", "kind": "video", "items": [
            {"id": "b", "type": "color", "start": 0, "duration": 2, "style": {"color": "#0000ff"}}]},
        {"id": "fx", "kind": "overlay", "items": [
            {"id": "g", "type": "video", "start": 0, "duration": 2, "src": str(green), "fit": "contain",
             "chroma_key": {"similarity": 0.3}}]}]}
    write(d, "timeline.json", tl)
    props = json.loads(render.stage(jid).read_text(encoding="utf-8"))
    g = props["timeline"]["tracks"][1]["items"][0]
    assert g["src"].endswith("-key.webm") and g["transparent"] is True and g["chroma_key"] is None
    out = render.render(jid, A, preview=True)
    frame = media.extract_frames(out, d / "work" / "f", every_sec=1)[0]
    from PIL import Image
    im = Image.open(frame).convert("RGB")
    w, h = im.size
    corner = im.getpixel((w // 2, int(h * 0.36)))  # vùng phông xanh cũ, phía trên ô đỏ -> phải thấy nền xanh dương
    center = im.getpixel((w // 2, h // 2))          # ô đỏ giữ nguyên
    assert corner[2] > 150 and corner[1] < 100, corner
    assert center[0] > 150 and center[1] < 100, center
