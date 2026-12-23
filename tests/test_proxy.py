"""Bản thu nhỏ để render nhanh: đúng khung hình, đúng tiếng, không đụng file gốc."""
import re
import shutil
import subprocess

import pytest

from helpers import write
from videoauto import jobs, proxy, render
from videoauto.config import ROOT
from videoauto.schemas import validate_file
from videoauto.util import read_json

A = "claude-prox"


def test_shrink_keeps_enough_pixels():
    item = {"source": {"width": 2160, "height": 3840}}
    assert proxy.shrink(item, 1080, 1920, 1) == 0.5
    assert proxy.shrink(item, 1080, 1920, 0.5) == 0.25
    assert proxy.shrink({**item, "keyframes": [{"t": 0, "scale": 1}, {"t": 1, "scale": 1.6}]}, 1080, 1920, 1) == 0.8
    assert proxy.shrink({**item, "crop": {"x": 0, "y": 0, "w": 0.5, "h": 0.5}}, 1080, 1920, 1) == 1
    assert proxy.shrink({**item, "box": {"x": 0, "y": 0, "w": 0.5, "h": 0.5}}, 1080, 1920, 1) == 0.25
    wide = {"source": {"width": 3840, "height": 2160}}
    assert proxy.shrink({**wide, "fit": "contain"}, 1080, 1920, 1) == pytest.approx(1080 / 3840)
    assert proxy.shrink(wide, 1080, 1920, 1) == pytest.approx(1920 / 2160)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
@pytest.mark.parametrize("codec, converted", [("libx265", True), ("libx264", False)])
def test_hevc_always_converted(tmp_path, codec, converted):
    src = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=1", "-c:v", codec, "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    d = jobs.job_dir(jobs.create_job("motion", "HEVC", A)["id"])
    write(d, "timeline.json", {"version": 1, "width": 270, "height": 480, "fps": 30, "tracks": [{"id": "main", "kind": "video", "items": [
        {"id": "a", "type": "video", "src": str(src), "start": 0, "duration": 0.5}]}]})
    props, public = proxy.prepare(d, validate_file("timeline", d / "timeline.json"), render.stage(d.name), preview=False)
    [item] = read_json(props)["timeline"]["tracks"][0]["items"]
    assert item["src"].startswith("proxy/") == converted and (public / item["src"]).is_file()
    assert (item["source"]["width"], item["source"]["height"]) == (270, 480)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and (ROOT / "remotion" / "node_modules" / "remotion").exists()),
                    reason="cần ffmpeg + Remotion")
def test_render_matches_original_frame_by_frame(tmp_path, monkeypatch):
    src = tmp_path / "gốc.mp4"  # 29,97 khung/giây như máy quay thật, timeline 30
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30000/1001:d=5", "-f", "lavfi", "-i",
                    "aevalsrc='0.3*sin(2*PI*(300+200*t)*t)':d=5", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-shortest", str(src)], check=True)
    before = src.read_bytes()
    jid = jobs.create_job("motion", "Thu nhỏ", A)["id"]
    d = jobs.job_dir(jid)
    clip = {"type": "video", "src": str(src)}
    write(d, "timeline.json", {"version": 1, "width": 270, "height": 480, "fps": 30, "tracks": [{"id": "main", "kind": "video", "items": [
        {"id": "a", **clip, "start": 0, "duration": 0.8, "trim_start": 1.217, "fade_out": 0.2},
        {"id": "b", **clip, "start": 0.8, "duration": 0.8, "trim_start": 0.1, "playback_rate": 1.5, "transition": {"type": "dissolve", "duration": 0.3}},
        {"id": "c", **clip, "start": 1.6, "duration": 0.6, "trim_start": 4.3, "crop": {"x": 0.1, "w": 0.8, "h": 0.8}},
        {"id": "d", **clip, "start": 2.2, "duration": 0.3, "transition": {"type": "push-up", "duration": 0.2}}]}]})
    fast = render.render(jid, A)
    assert len(list((d / "work" / "proxy" / "final").glob("*.mp4"))) == 4
    fast = fast.replace(d / "fast.mp4")
    monkeypatch.setattr(proxy, "WORTH", 0)  # không thu nhỏ gì
    slow = render.render(jid, A)
    assert not list((d / "work" / "proxy" / "final").glob("*.mp4"))  # bản cũ được dọn
    assert src.read_bytes() == before

    def compare(graph, pattern):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(fast), "-i", str(slow), "-lavfi", graph, "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8")
        return [float(x) for x in re.findall(pattern, r.stderr + r.stdout)]
    same = compare("ssim=stats_file=-", r"n:\d+ .*?All:([\d.]+)")
    late = compare("[0:v]trim=start_frame=1,setpts=PTS-STARTPTS[a];[a][1:v]ssim=stats_file=-:shortest=1", r"n:\d+ .*?All:([\d.]+)")
    assert len(same) == 75 and min(same) > 0.93, min(same)
    assert sum(late) / len(late) < sum(same) / len(same) - 0.02  # phép đo đủ nhạy để thấy lệch một khung
    # tiếng giống hệt: trừ nhau gần như im lặng
    [left] = compare("[0:a][1:a]amerge=inputs=2,pan=mono|c0=c0-c2,astats=measure_perchannel=none", r"RMS level dB: (-?[\d.]+|-inf)")[:1]
    assert left < -60
