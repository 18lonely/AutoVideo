"""Chuẩn hoá độ lớn tiếng sau render."""
import shutil
import subprocess

import pytest

from videoauto import media

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_normalize_loudness(tmp_path):
    clip = tmp_path / "nhỏ tiếng.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=160x120:d=4",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-af", "volume=-30dB", "-shortest",
                    "-c:v", "libx264", str(clip)], check=True)
    before = media.loudness_lufs(clip)
    res = media.normalize_loudness(clip, -14)
    after = media.loudness_lufs(clip)
    assert before < -35 and res["before_lufs"] == pytest.approx(before, abs=1)
    assert after == pytest.approx(-14, abs=1)
    assert media.probe(clip)["video"]["width"] == 160
