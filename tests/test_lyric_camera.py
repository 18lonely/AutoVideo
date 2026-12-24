"""Cụm lời vào ra có chuyển động, emoji nhún theo phách và máy quay 3D không hở mép: render thật rồi đo."""
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image
from pydantic import ValidationError

from helpers import write
from videoauto import jobs, render, timeline
from videoauto.config import ROOT
from videoauto.schemas import Camera

A = "claude-lyric"
needs_render = pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "@remotion" / "gsap").exists()),
                                  reason="cần ffmpeg + remotion")


def shoot(name, tracks, **extra):
    st = jobs.create_job("motion", name, A)
    d = jobs.job_dir(st["id"])
    Image.new("RGB", (540, 960), (90, 90, 90)).save(d / "input" / "nen.png")
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 960, "fps": 30, "background": "#ff0000", "tracks": tracks, **extra})
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(render.render(st["id"], A)), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 960, 540, 3).astype(int)


def test_camera_schema():
    Camera.model_validate({"moves": [{"t": 0, "zoom": 1.1}, {"t": 1, "ry": -10, "len": 0}], "front": ["chu"]})
    for moves in ([], [{"t": 1}, {"t": 0}], [{"t": 0, "ry": 40}], [{"t": 0, "zoom": 0.5}]):
        with pytest.raises(ValidationError):
            Camera.model_validate({"moves": moves})


def test_diff_survives_a_template_swap():
    def tl(component, props):
        return {"tracks": [{"id": "c", "items": [{"id": "l", "type": "component", "component": component, "start": 0, "duration": 1, "props": props}]}]}
    words = [{"t": "một", "s": 0}]
    lines = timeline.diff(tl("RiseStack", {"words": words}), tl("LyricText", {"rows": [{"words": words}]}))
    assert len(lines) == 1 and "RiseStack → LyricText" in lines[0]


@needs_render
def test_tilted_camera_never_shows_the_background():
    moves = [{"t": 0, "len": 0, "ry": 14}, {"t": 0.3, "ry": -14, "rx": 6, "rz": 3}, {"t": 0.8, "zoom": 1.3, "x": 0.2, "y": 0.8, "rx": -8, "ry": 8},
             {"t": 1.3, "len": 0.2}]
    f = shoot("Máy quay", [{"id": "v", "kind": "video", "items": [{"id": "n", "type": "image", "src": "input/nen.png", "start": 0, "duration": 2}]}],
              camera={"moves": moves})
    assert not ((f[..., 0] > 150) & (f[..., 1] < 70)).any()


@needs_render
def test_words_enter_on_time_and_leave_moving():
    rows = [{"words": [{"t": "HHHH", "s": 0.2}, {"t": "HHHH", "s": 0.8}], "color": "#00ff00"}]
    f = shoot("Cụm lời", [{"id": "c", "kind": "overlay", "items": [
        {"id": "l", "type": "component", "component": "LyricText", "start": 0, "duration": 2, "box": {"x": 0.05, "y": 0.4, "w": 0.9, "h": 0.2},
         "props": {"rows": rows, "by": "letter", "enter": "flip", "exit": "fly", "font_size": 80}},
        {"id": "e", "type": "component", "component": "EmojiPop", "start": 0.5, "duration": 1, "box": {"x": 0.35, "y": 0.05, "w": 0.3, "h": 0.15},
         "props": {"icon": "💙", "beat": 0.5}}]}], background="#000000")
    green = [((x[..., 1] > 150) & (x[..., 0] < 90) & (x[..., 2] < 90)) for x in f]
    n = [int(g.sum()) for g in green]
    assert n[5] == 0 and 0 < n[8] and n[20] > 1000 and n[40] > n[20] * 1.7  # từ thứ hai chỉ hiện từ giây 0,8
    top = [np.where(g.any(1))[0].min() if g.any() else None for g in green]
    assert n[59] < n[40] * 0.5 and min(t for t in top[52:59] if t is not None) < top[40] - 10  # ra: bay lên và mất dần
    emoji = [int((x[:250].max(-1) > 60).sum()) for x in f]
    assert emoji[14] == 0 and emoji[30] > 1500 and emoji[46] == 0
