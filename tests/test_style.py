"""Học phong cách: đo nhịp cắt, tiếng, màu của video mẫu. Không ra mạng (link là máy chủ trên máy), không tải model."""
import functools
import http.server
import shutil
import subprocess
import threading

import pytest

from helpers import BRIEF
from videoauto import config, schemas, style, transcribe
from videoauto.schemas import Word
from videoauto.util import VAError

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")


def test_find_cuts():
    s = [(i / 30, 0.004) for i in range(120)]
    s[0] = (0.0, 0.5)  # khung đầu không phải chỗ cắt
    s[40] = (40 / 30, 0.105)  # jump cut cùng góc quay
    s[41] = (41 / 30, 0.09)  # dư âm ngay sau chỗ cắt
    s[70] = (70 / 30, 0.05)  # chữ bật lên
    s[90] = (90 / 30, 0.45)
    assert style.find_cuts(s) == [1.33, 3.0]
    # Quay lắc mạnh: khung nào cũng cao, không phải cắt
    assert style.find_cuts([(i / 30, 0.12 + 0.01 * (i % 3)) for i in range(90)]) == []


def test_sample_times_dense_hook_and_capped():
    t = style.sample_times([4.0, 5.0], 12.0)
    assert t[:3] == [0.0, 0.5, 1.0]
    assert all(b - a >= 0.2 for a, b in zip(t, t[1:]))
    assert t == sorted(set(t)) and any(4 < x < 5 for x in t) and max(t) < 12
    many = style.sample_times([i * 0.5 for i in range(1, 500)], 250.0)
    assert len(many) == style.MAX_FRAMES and many[-1] > 230
    assert style.sample_times([], 0.4) == [0.0, 0.2]


def test_long_speech_is_split_into_short_lines():
    ws = [Word(text=str(i), start=i * 0.5, end=i * 0.5 + 0.5) for i in range(30)]
    rows = style._lines(ws)
    assert len(rows) == 3 and rows[1].startswith("5.0–10.0 | 10 11")


def test_motion_finds_still_spans_and_small_changes():
    m = style.motion([0.0, 0.0, 0.0, 0.01, 0.0, 1.0, 0.3, 0.0, 0.001, 0.0, 0.0])
    assert m["levels"] == "00010950000"  # đổi 1% diện tích (chữ nhỏ hiện lên) vẫn khác 0
    assert m["still_spans"] == [[0.0, 1.5], [3.5, 5.5]]  # 0,5 giây lặng ở giữa không tính
    assert m["still_share"] == 0.73


@pytest.fixture
def sample(tmp_path, monkeypatch):
    """Đỏ 2 giây, xanh dương 1 giây, đỏ 3 giây kèm tiếng bíp."""
    f = tmp_path / "mẫu.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=180x320:r=30:d=2",
                    "-f", "lavfi", "-i", "color=blue:s=180x320:r=30:d=1", "-f", "lavfi", "-i", "color=red:s=180x320:r=30:d=3",
                    "-f", "lavfi", "-i", "sine=440:duration=6", "-filter_complex",
                    "[0][1][2]concat=n=3:v=1[v];[3]anull[a]",
                    "-map", "[v]", "-map", "[a]", str(f)], check=True)
    monkeypatch.setattr(transcribe, "speech_spans", lambda *a: [(0.0, 2.0)])
    monkeypatch.setattr(transcribe, "_raw", lambda *a: (
        [Word(text=t, start=i * 0.5, end=i * 0.5 + 0.4) for i, t in enumerate("một hai ba bốn".split())], []))
    return f


@needs_ffmpeg
def test_measure(sample, isolated_jobs):
    r = style.measure(str(sample), "Thử Mẫu")
    assert r["name"] == "thu-mau" and r["size"] == "180x320"
    assert r["rhythm"]["cuts_at"] == [2.0, 3.0] and r["rhythm"]["shot_max_sec"] == pytest.approx(3, abs=0.05)
    assert r["rhythm"]["cuts_first_3s"] == 2
    s = r["sound"]
    assert s["words_per_sec"] == 2.0 and s["first_word_sec"] == 0
    assert s["speech_share"] == pytest.approx(0.33, abs=0.01) and s["text"] == ["0.0–1.9 | một hai ba bốn"]
    assert r["colour"]["warmth"] > 0.4 and r["colour"]["saturation"] > 0.9
    assert set(r["colour"]) == {"brightness", "contrast", "saturation", "warmth"}  # evals.compare dùng mọi khoá
    main = r["palette"]["main"]
    assert [c["share"] for c in main] == pytest.approx([5 / 6, 1 / 6], abs=0.05)
    assert int(main[0]["hex"][1:3], 16) > 240 and int(main[1]["hex"][5:7], 16) > 240  # đỏ rồi xanh dương
    levels = r["motion"]["levels"]
    assert len(levels) == 11 and [k / 2 for k, v in enumerate(levels) if v == "9"] == [1.5, 2.5]  # khoảng ngay trước giây 2 và 3
    assert r["motion"]["still_spans"][-1][1] == 5.5
    assert (isolated_jobs / "_styles" / "thu-mau" / "measure.json").exists() and len(r["sheets"]) == 1


@needs_ffmpeg
def test_palette_keeps_small_accent_colour(tmp_path):
    f = tmp_path / "nhan.mp4"  # ô vàng 0,4% diện tích trên nền tối
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=0x060808:s=360x640:r=30:d=1",
                    "-vf", "drawbox=x=100:y=200:w=32:h=32:color=0xF0B638:t=fill", str(f)], check=True)
    p = style.palette(f, 1.0)
    assert len(p["main"]) == 1 and len(p["accent"]) == 1
    got = [int(p["accent"][0]["hex"][k:k + 2], 16) for k in (1, 3, 5)]
    assert got == pytest.approx([0xF0, 0xB6, 0x38], abs=12)


@needs_ffmpeg
def test_measure_without_sound_and_bad_input(tmp_path):
    f = tmp_path / "im.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=180x320:r=30:d=1", str(f)], check=True)
    r = style.measure(str(f))
    assert r["sound"] is None and r["rhythm"]["cuts"] == 0
    with pytest.raises(VAError, match="Không có file"):
        style.measure(str(tmp_path / "x.mp4"))
    with pytest.raises(VAError, match="--name"):
        style.measure("https://example.com/v")


@needs_ffmpeg
@pytest.mark.parametrize("sound_sec", [3.3, 6])  # tiếng dài hơn hình một chút (file tải từ Facebook) và dài hơn nhiều
def test_measure_when_sound_outlasts_picture(tmp_path, monkeypatch, sound_sec):
    from PIL import Image
    monkeypatch.setattr(transcribe, "speech_spans", lambda *a: [])
    f = tmp_path / "tieng-dai.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=180x320:r=30:d=3",
                    "-f", "lavfi", "-i", f"sine=440:duration={sound_sec}", "-pix_fmt", "yuv420p", str(f)], check=True)
    m = style.measure(str(f))
    assert m["duration"] == pytest.approx(sound_sec, abs=0.1) and m["rhythm"]["cuts"] == 0
    assert Image.open(m["sheets"][0]).size == (300 * 5, 534 * 2)  # hai hàng khung, đều trong 3 giây có hình


@needs_ffmpeg
def test_measure_from_link(sample, tmp_path):
    shutil.copy(sample, tmp_path / "clip.mp4")
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}"
        r = style.measure(f"{url}/clip.mp4", "tu-link")
        assert r["rhythm"]["cuts"] == 2 and r["video"].endswith("source.mp4")
        with pytest.raises(VAError, match="Không tải được"):
            style.measure(f"{url}/khong-co.mp4", "hong")
    finally:
        srv.shutdown()
        srv.server_close()


def test_brief_style_profile_must_exist(tmp_path, monkeypatch):
    monkeypatch.setattr(style, "styles_dir", lambda: tmp_path)
    (tmp_path / "vlog-am.md").write_text("# Vlog ấm", encoding="utf-8")
    assert style.profiles() == ["vlog-am"]
    assert schemas.Brief.model_validate({**BRIEF, "style_profile": "vlog-am"}).style_profile == "vlog-am"
    assert schemas.Brief.model_validate(BRIEF).style_profile is None
    with pytest.raises(ValueError, match="vlog-am"):
        schemas.Brief.model_validate({**BRIEF, "style_profile": "la"})
    assert config.settings().memory_dir.name == "memory"
