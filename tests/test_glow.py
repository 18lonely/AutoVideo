"""Viền gradient phát sáng quanh chủ thể (matte.glow)."""
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from videoauto.matte import glow_layer
from videoauto.schemas import MatteGlow, TimelineItem

G = MatteGlow().model_dump()


def blob():
    m = Image.new("L", (200, 300), 0)
    ImageDraw.Draw(m).ellipse((60, 40, 140, 200), fill=255)   # "đầu và thân"
    ImageDraw.Draw(m).rectangle((60, 120, 140, 299), fill=255)  # bị mép dưới khung cắt
    return m


def alpha_at(im, x, y):
    return im.getpixel((x, y))[3]


def test_glow_hugs_outline_not_inside_or_bottom():
    g = glow_layer(blob(), 0.0, **G)
    assert alpha_at(g, 100, 34) > 100          # ngay trên đỉnh đầu: sáng
    assert alpha_at(g, 54, 150) > 100          # sát cạnh trái: sáng
    assert alpha_at(g, 100, 10) < 40           # xa chủ thể: tối
    m = blob().copy()
    ImageDraw.Draw(m).rectangle((0, 260, 199, 299), fill=0)  # cạnh dưới nằm trong khung (bàn che)
    g2 = glow_layer(m, 0.0, **G)
    assert alpha_at(g2, 100, 266) < 40         # không có viền ở cạnh dưới


def test_glow_colors_move_with_time():
    a = glow_layer(blob(), 0.0, **G).getpixel((100, 34))
    b = glow_layer(blob(), 1.0, **G).getpixel((100, 34))
    assert a[:3] != b[:3]


def test_glow_schema():
    TimelineItem.model_validate({"id": "v", "type": "video", "src": "a.mp4", "start": 0, "duration": 1,
                                 "matte": {"subject": "person", "glow": {"width": 7}}})
    with pytest.raises(ValidationError, match="RRGGBB"):
        MatteGlow(colors=["red", "#ffffff"])
    with pytest.raises(ValidationError):
        TimelineItem.model_validate({"id": "v", "type": "video", "src": "a.mp4", "start": 0, "duration": 1,
                                     "matte": {"subject": "car"}})
