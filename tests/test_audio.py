"""Nhạc tự nhỏ khi có giọng, fade, lọc ồn. Giọng giả là tiếng bíp nên VAD được thay bằng mốc cho sẵn."""
import shutil
import subprocess

import numpy as np
import pytest

from videoauto import audio, jobs, media, render, transcribe
from videoauto.config import ROOT
from videoauto.schemas import Duck, TimelineItem
from videoauto.util import VAError, read_json, write_json_atomic

A = "claude-au01"
SR = 48000
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
needs_remotion = pytest.mark.skipif(
    not (shutil.which("npx") and (ROOT / "remotion" / "node_modules" / "remotion").exists()), reason="cần Remotion")


def save(path, x):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    str(path)], input=x.astype(np.float32).tobytes(), check=True)


def read(path):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def tone(freq, sec, amp=0.3):
    return amp * np.sin(2 * np.pi * freq * np.arange(int(sec * SR)) / SR)


def level(x, freq, t, win=0.1):
    """Biên độ của tần số freq quanh giây t."""
    seg = x[int((t - win / 2) * SR):int((t + win / 2) * SR)]
    n = np.arange(len(seg))
    return 2 * abs(np.mean(seg * np.hanning(len(seg)) * 2 * np.exp(-2j * np.pi * freq * n / SR)))


def music_item(**kw):
    return TimelineItem(id="m", type="audio", src="m.wav", start=kw.pop("start", 0), duration=20, **kw)


def test_duck_points_merge_short_pauses():
    item = music_item(start=1)
    pts = audio.duck_points(item, Duck(level=0.3, fade=0.4), [(3, 5), (5.5, 7), (10, 11), (40, 41)])
    # nghỉ 0,5s thì giữ nhỏ; nghỉ 3s thì to lại; giọng ngoài item thì bỏ. Mốc tính từ đầu item
    assert pts == [[1.6, 1], [2, 0.3], [6, 0.3], [6.4, 1], [8.6, 1], [9, 0.3], [10, 0.3], [10.4, 1]]
    assert audio.duck_points(item, Duck(), []) == []


def test_schema_limits():
    with pytest.raises(ValueError, match="duck chỉ dùng cho audio"):
        TimelineItem(id="v", type="video", src="a.mp4", start=0, duration=1, duck={})
    with pytest.raises(ValueError, match="fade_in/fade_out/denoise"):
        TimelineItem(id="t", type="text", text="a", start=0, duration=1, fade_in=1)


@needs_ffmpeg
@pytest.mark.parametrize("ext", ["wav", "mp4"])
def test_denoise_keeps_voice_and_sync(tmp_path, monkeypatch, ext):
    rng = np.random.default_rng(0)
    clean = np.zeros(6 * SR)
    chirp = 0.3 * np.sin(2 * np.pi * (300 * np.arange(3 * SR) / SR + 150 * (np.arange(3 * SR) / SR) ** 2))
    clean[int(1.5 * SR):int(4.5 * SR)] = chirp
    src = tmp_path / "giọng ồn.wav"
    save(src, clean + 0.01 * rng.standard_normal(len(clean)))
    if ext == "mp4":
        wav, src = src, tmp_path / "giọng ồn.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=160x120:d=6", "-i", str(wav),
                        "-c:v", "libx264", "-c:a", "aac", "-b:a", "256k", str(src)], check=True)
    monkeypatch.setattr(audio, "speech_spans", lambda flac: [(1.5, 4.5)])
    before = src.read_bytes()
    out = audio.denoise(src, 12, tmp_path / "media", tmp_path / "work")
    assert src.read_bytes() == before and out.suffix == src.suffix
    x, y = read(src), read(out)
    quiet = slice(int(5 * SR), int(5.8 * SR))
    assert 20 * np.log10(np.std(x[quiet]) / np.std(y[quiet])) > 8
    seg = slice(int(1.4 * SR), int(4.6 * SR))
    a, b = clean[seg], y[seg]
    lag = int(np.argmax(np.fft.irfft(np.fft.rfft(b, 2 ** 19) * np.conj(np.fft.rfft(a, 2 ** 19)))))
    lag = lag - 2 ** 19 if lag > 2 ** 18 else lag
    assert abs(lag) <= SR * 0.002  # không lệch tiếng với hình
    assert np.std(b) == pytest.approx(np.std(a), rel=0.05)
    assert audio.denoise(src, 12, tmp_path / "media", tmp_path / "work") == out  # cache


@needs_ffmpeg
def test_denoise_needs_a_quiet_spot(tmp_path, monkeypatch):
    save(tmp_path / "a.wav", tone(300, 2))
    monkeypatch.setattr(audio, "speech_spans", lambda flac: [(0, 2)])
    with pytest.raises(VAError, match="không có chỗ lặng"):
        audio.denoise(tmp_path / "a.wav", 12, tmp_path / "media", tmp_path / "work")


@needs_ffmpeg
@needs_remotion
def test_render_ducks_and_fades(tmp_path, monkeypatch):
    save(tmp_path / "giọng.wav", np.concatenate([np.zeros(SR), tone(400, 2), np.zeros(5 * SR)]))
    save(tmp_path / "nhạc.wav", tone(3000, 12))
    monkeypatch.setattr(audio, "speech_spans", lambda flac: [(1, 3)])
    monkeypatch.setattr(media, "normalize_loudness", lambda *a: None)
    jid = jobs.create_job("motion", "Âm thanh", A)["id"]
    d = jobs.job_dir(jid)
    write_json_atomic(d / "timeline.json", {"version": 1, "width": 160, "height": 160, "fps": 30, "tracks": [
        {"id": "bg", "kind": "video", "items": [
            {"id": "c", "type": "color", "start": 0, "duration": 8, "style": {"color": "#224466"}}]},
        {"id": "voice", "kind": "audio", "items": [
            {"id": "v", "type": "audio", "src": str(tmp_path / "giọng.wav"), "start": 1.5, "duration": 6}]},
        {"id": "music", "kind": "audio", "items": [
            {"id": "m", "type": "audio", "src": str(tmp_path / "nhạc.wav"), "start": 0.5, "duration": 7.5, "trim_start": 2,
             "volume": 0.5, "fade_in": 1, "fade_out": 1, "duck": {"level": 0.3, "fade": 0.4}}]}]})
    x = read(render.render(jid, A))
    full = level(x, 3000, 5.5)  # giọng ở 2,5–4,5s
    assert full == pytest.approx(0.15, rel=0.1)
    assert level(x, 3000, 1.0) == pytest.approx(full / 2, rel=0.15)  # giữa fade_in
    assert level(x, 3000, 1.8) == pytest.approx(full, rel=0.1)
    assert [level(x, 3000, t) for t in (2.6, 3.5, 4.4)] == pytest.approx([full * 0.3] * 3, rel=0.1)
    assert level(x, 3000, 7.5) == pytest.approx(full / 2, rel=0.15)  # giữa fade_out
    assert level(x, 400, 3.5) == pytest.approx(0.3, rel=0.1)  # giọng không bị nhỏ


@needs_ffmpeg
def test_voice_vs_music_suggests_volume(tmp_path, monkeypatch):
    from videoauto.schemas import Timeline
    save(tmp_path / "v.wav", tone(1000, 5, 0.1))
    save(tmp_path / "m.wav", tone(1000, 5, 0.1))
    monkeypatch.setattr(audio, "speech_spans", lambda flac: [(0, 5)])
    tl = Timeline.model_validate({"width": 160, "height": 160, "fps": 30, "tracks": [
        {"id": "a", "kind": "audio", "items": [
            {"id": "v", "type": "audio", "src": "v.wav", "start": 0, "duration": 5},
            {"id": "m", "type": "audio", "src": "m.wav", "start": 0, "duration": 5, "duck": {"level": 0.5}}]}]})
    got = audio.voice_vs_music(tl, tmp_path)
    assert got == [{"id": "m", "voice_over_music_db": pytest.approx(6, abs=0.2),
                    "suggested_volume": pytest.approx(0.316, abs=0.01)}]


@needs_ffmpeg
def test_beats_found_at_the_real_hit_times(tmp_path):
    """Trống đặt ở mốc biết trước (có lúc dồn 0,1 giây) trên nền tiếng ngân: tìm đủ, không thừa, lệch dưới một khung hình."""
    hits = [0.5, 1.0, 1.1, 1.2, 1.3, 1.73, 2.16, 2.9]
    t = np.arange(int(3.5 * SR)) / SR
    x = 0.05 * np.sin(2 * np.pi * 220 * t) * np.minimum(1, t / 0.4)
    rng = np.random.default_rng(1)
    for h in hits:
        k = int(h * SR)
        n = int(0.08 * SR)
        env = np.exp(-np.arange(n) / (0.015 * SR))
        x[k:k + n] += env * (0.5 * np.sin(2 * np.pi * 90 * np.arange(n) / SR) + 0.3 * rng.standard_normal(n))
    save(tmp_path / "trống.wav", x)
    found = [b for b, _ in audio.beats(tmp_path / "trống.wav")]
    assert len(found) == len(hits), found
    assert max(abs(a - b) for a, b in zip(found, hits)) < 1 / 30, found
    part = [b for b, _ in audio.beats(tmp_path / "trống.wav", start=1.5, end=2.5)]
    assert len(part) == 2 and abs(part[0] - 1.73) < 1 / 30
    save(tmp_path / "im.wav", np.zeros(SR))
    assert audio.beats(tmp_path / "im.wav") == []
