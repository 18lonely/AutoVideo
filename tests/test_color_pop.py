"""Giữ màu cục bộ: matte.areas chọn vùng bất kỳ trong ảnh bằng điểm chấm."""
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, matte, render
from videoauto.config import ROOT
from videoauto.schemas import Timeline, TimelineItem
from videoauto.util import VAError

BASE = {"id": "a", "type": "image", "start": 0, "duration": 1, "src": "x.png"}


def test_areas_schema():
    area = {"points": [[0.5, 0.5]]}
    TimelineItem.model_validate({**BASE, "matte": {"areas": [area, {**area, "exclude": [[0.1, 0.1]]}]}})
    with pytest.raises(ValidationError, match="chỉ dùng cho image"):
        TimelineItem.model_validate({**BASE, "type": "video", "matte": {"areas": [area]}})
    with pytest.raises(ValidationError, match="không dùng chung"):
        TimelineItem.model_validate({**BASE, "matte": {"areas": [area], "subject": "person"}})
    for bad in ([], [[1.2, 0.5]], [[0.5]]):
        with pytest.raises(ValidationError):
            TimelineItem.model_validate({**BASE, "matte": {"areas": [{"points": bad}]}})


def test_specks_are_dropped():
    m = Image.new("L", (200, 200), 0)
    d = ImageDraw.Draw(m)
    d.rectangle([20, 20, 119, 119], fill=255)
    d.rectangle([150, 150, 179, 179], fill=255)  # mảng nhỏ nhưng thật: giữ
    d.rectangle([5, 190, 8, 193], fill=255)      # đốm vụn: bỏ
    d.rectangle([40, 40, 45, 45], fill=0)        # lỗ thủng nhỏ: lấp
    d.rectangle([80, 80, 109, 109], fill=0)      # chỗ trống thật (vật khác che): giữ
    out = np.asarray(matte._no_specks(m))
    assert out[60, 60] == 255 and out[165, 165] == 255 and out[191, 6] == 0
    assert out[42, 42] == 255 and out[95, 95] == 0


def test_region_reaches_image_edge():
    m = Image.new("L", (1000, 500), 0)
    ImageDraw.Draw(m).rectangle([600, 100, 996, 300], fill=255)  # dừng cách mép phải 3 điểm ảnh
    out = np.asarray(matte._to_edges(m))
    assert out.shape == (500, 1000) and (out[100:301, 600:] == 255).all()
    assert (out > 0).sum() == 201 * 400  # các mép khác giữ nguyên


@pytest.mark.skipif(not list((Path.home() / ".rembg").rglob("sam_vit_b_01ec64.decoder.onnx")), reason="cần model SAM")
def test_areas_keep_only_pointed_regions(tmp_path):
    src = tmp_path / "ảnh.png"
    im = Image.new("RGB", (900, 1200), (120, 150, 170))
    d = ImageDraw.Draw(im)
    d.ellipse([100, 150, 400, 450], fill=(220, 30, 30))
    d.rectangle([500, 700, 800, 1000], fill=(240, 200, 20))
    d.ellipse([120, 800, 380, 1060], fill=(20, 60, 200))
    im.save(src)
    out = tmp_path / "out.png"
    red, yellow = {"points": [(250 / 900, 300 / 1200)], "exclude": []}, {"points": [(650 / 900, 850 / 1200)], "exclude": []}
    matte.area_matte(src, out, [red, yellow], 2700)
    got = Image.open(out)
    a = np.asarray(got.getchannel("A"))
    assert got.size == im.size
    assert a[300, 250] > 250 and a[850, 650] > 250          # hai vùng được chấm
    assert a[930, 250] < 5 and a[600, 450] < 5               # vùng không chấm và nền
    truth = np.zeros((1200, 900), bool)
    yy, xx = np.mgrid[:1200, :900]
    truth |= (xx - 250) ** 2 + (yy - 300) ** 2 <= 150 ** 2
    truth[700:1001, 500:801] = True
    mine = a > 127
    assert (mine & truth).sum() / (mine | truth).sum() > 0.95


def test_missed_area_is_reported(tmp_path, monkeypatch):
    src = tmp_path / "a.png"
    Image.new("RGB", (40, 40)).save(src)

    class Sam:
        def predict(self, sam_prompt):
            return [Image.new("L", (40, 40), 0)]
    monkeypatch.setattr(matte, "_sam_image", lambda *a: (Image.open(src), Sam()))
    with pytest.raises(VAError, match="không tìm được vùng"):
        matte.area_matte(src, tmp_path / "o.png", [{"points": [(0.5, 0.5)], "exclude": []}], 100)


def test_shake_schema():
    base = {"version": 1, "width": 100, "height": 100, "fps": 30, "tracks": [{"id": "t", "kind": "video", "items": [BASE]}]}
    Timeline.model_validate({**base, "shake": {"hits": [[0.5, 1], [0.9, 0.6]]}})
    for hits in ([], [[0.9, 1], [0.5, 1]], [[0.5, 1.5]], [[0.5, 0]]):
        with pytest.raises(ValidationError):
            Timeline.model_validate({**base, "shake": {"hits": hits}})


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()),
                    reason="cần ffmpeg + remotion")
def test_shake_jerks_on_the_hit_then_settles():
    A = "claude-shake"
    st = jobs.create_job("motion", "Giật khung", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    im = Image.new("RGB", (540, 960), (90, 90, 90))
    ImageDraw.Draw(im).rectangle([240, 0, 299, 959], fill=(255, 255, 255))  # vạch dọc: méo và dời là thấy ngay
    im.save(d / "input" / "vach.png")
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 960, "fps": 30, "background": "#ff0000", "shake": {"hits": [[0.5, 1]]},
                               "tracks": [{"id": "v", "kind": "video", "items": [{"id": "a", "type": "image", "src": "input/vach.png", "start": 0, "duration": 1.5}]}]})
    out = render.render(jid, A)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 960, 540, 3).astype(int)
    mid = [np.array([np.where(r[:, 1] > 180)[0].mean() for r in x[5::10]]) for x in f]  # tâm vạch theo từng hàng
    still = [np.ptp(m) < 2 and abs(m.mean() - 269.5) < 2 for m in mid]
    assert all(still[:15]) and all(still[36:])                       # trước cú trống và khi đã lắng: đứng yên
    assert abs(mid[15].mean() - 269.5) > 5 and np.ptp(mid[15]) > 12  # đúng khung có trống: dời và uốn sóng
    assert not any(((x[..., 0] > 150) & (x[..., 1] < 70)).any() for x in f)  # mép không hở nền đỏ
