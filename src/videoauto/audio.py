"""Âm thanh của timeline: nhạc tự nhỏ khi có giọng (`duck`), lọc ồn (`denoise`) và đo giọng so với nhạc.

Giọng được nhận bằng VAD chạy trên máy (đi kèm faster-whisper), nên không cần transcript và không nhầm SFX là giọng.
"""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from statistics import median
from typing import Any

from .media import _bin, loudness_lufs, probe, run
from .schemas import Duck, Timeline, TimelineItem
from .transcribe import decode, extract_audio, speech_spans
from .util import VAError, read_json, write_json_atomic

HOLD_SEC = 1.0  # giọng nghỉ ngắn hơn mức này thì nhạc giữ nhỏ, không phập phồng theo từng câu
NOISE_SEC = 0.3  # độ dài mẫu ồn lấy từ chỗ không có lời
LEARN_SEC = 2.0
NOISE_MARGIN = 4  # dB cộng vào mức ồn đo được: đo với ồn hồng/quạt/trắng thì giảm đúng cỡ yêu cầu mà giọng không đổi
AFFTDN_DELAY = 0.025  # afftdn trả tiếng trễ đúng 25 ms
VOICE_OVER_MUSIC = (10, 30)  # giọng nên to hơn nhạc bao nhiêu dB khi đang nói
TARGET_OVER_MUSIC = 16


def _spans(src: Path, work: Path) -> list[tuple[float, float]]:
    """Các đoạn có lời của file nguồn (giây trong file), có cache."""
    flac = extract_audio(src, work)
    cache = flac.with_suffix(".speech.json")
    if not cache.exists():
        spans = speech_spans(flac)
        if spans is None:
            raise VAError("Chưa cài faster-whisper (cần để nhận chỗ có giọng): uv sync")
        write_json_atomic(cache, spans)
    return [(s, e) for s, e in read_json(cache)]


# ---------------------------------------------------------------- nhạc tự nhỏ khi có giọng

def voices(tl: Timeline, d: Path) -> list[tuple[TimelineItem, Path, list[tuple[float, float]]]]:
    """Item có lời nói kèm các đoạn có lời (giây trên timeline). Bỏ qua chính nhạc có `duck`, item tắt tiếng, URL."""
    from .render import resolve_source
    out = []
    for t in tl.tracks:
        if t.muted or t.hidden:
            continue
        for i in t.items:
            if i.type not in ("video", "audio") or not i.volume or i.duck or i.src.startswith(("http://", "https://")):
                continue
            src = resolve_source(i.src, d)
            if not probe(src)["audio"]:
                continue
            spans = [(max(0.0, (s - i.trim_start) / i.playback_rate), min(i.duration, (e - i.trim_start) / i.playback_rate))
                     for s, e in _spans(src, d / "work" / "transcribe")]
            spans = [(round(i.start + s, 3), round(i.start + e, 3)) for s, e in spans if e > s]
            if spans:
                out.append((i, src, spans))
    return out


def duck_points(item: TimelineItem, duck: Duck, speech: list[tuple[float, float]]) -> list[list[float]]:
    """Đường âm lượng [giây trong item, hệ số]: nhỏ xong trước khi giọng bắt đầu, to lại sau khi giọng dứt."""
    hold = max(HOLD_SEC, 2 * duck.fade + 0.05)
    merged: list[list[float]] = []
    for s, e in sorted(speech):
        if merged and s - merged[-1][1] < hold:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    pts: list[list[float]] = []
    for s, e in merged:
        if e + duck.fade > item.start and s - duck.fade < item.start + item.duration:
            pts += [[s - duck.fade, 1], [s, duck.level], [e, duck.level], [e + duck.fade, 1]]
    return [[round(t - item.start, 3), v] for t, v in pts]


# ---------------------------------------------------------------- lọc ồn

def _noise_window(src: Path, work: Path) -> float | None:
    """Giây bắt đầu của đoạn NOISE_SEC yên nhất không có lời. None nếu nền đã im hẳn."""
    import numpy as np
    flac = extract_audio(src, work)
    a = decode(flac)
    speech = _spans(src, work)
    n, best = int(NOISE_SEC * 16000), None
    edges = [0.0, *(x for s, e in speech for x in (s - 0.05, e + 0.05)), len(a) / 16000]
    for s, e in zip(edges[::2], edges[1::2]):
        for k in range(int(s * 16000), int(e * 16000) - n + 1, 800):
            level = float(np.sqrt(np.mean(a[k:k + n] ** 2)))
            if best is None or level < best[0]:
                best = (level, k / 16000)
    if best is None:
        raise VAError(f"Không lọc ồn được {src.name}: lời nói kín cả file, không có chỗ lặng {NOISE_SEC} giây để lấy mẫu ồn")
    return best[1] if best[0] > 1e-4 else None  # dưới -80 dB: không có gì để lọc


def denoise(src: Path, amount: float, media: Path, work: Path) -> Path:
    """Bản sao đã bớt ồn nền khoảng `amount` dB (hình chép nguyên). Cả file, nên trim_start không đổi."""
    st = src.stat()
    key = hashlib.sha1(f"{src}|{st.st_size}|{st.st_mtime_ns}|{amount}".encode()).hexdigest()[:12]
    info = probe(src)
    if not info["audio"]:
        raise VAError(f"Không lọc ồn được {src.name}: file không có tiếng")
    out = media / f"{key}-denoise{src.suffix.lower() if info['video'] else '.wav'}"
    if out.exists():
        return out
    at = _noise_window(src, work)
    if at is None:
        return src
    r = run([_bin("ffmpeg"), "-hide_banner", "-nostats", "-ss", f"{at:.4f}", "-t", str(NOISE_SEC), "-i", str(src), "-vn",
             "-af", "highpass=f=70,astats=measure_perchannel=none", "-f", "null", "-"])
    m = re.search(r"RMS level dB: (-?[\d.]+)", r.stderr)
    if not m:
        raise VAError(f"Không đo được mức ồn của {src.name}: {r.stderr.strip()[-300:]}")
    floor = min(-20.0, max(-80.0, float(m.group(1)) + NOISE_MARGIN))
    media.mkdir(parents=True, exist_ok=True)
    # nối mẫu ồn vào trước cho afftdn học, rồi cắt bỏ phần đó cùng độ trễ của bộ lọc
    af = (f"[0:a:0]aresample=48000:async=1:first_pts=0,highpass=f=70,asplit[a][b];"
          f"[a]atrim=start={at:.4f}:duration={NOISE_SEC},asetpts=PTS-STARTPTS,"
          f"aloop=loop=-1:size={int(NOISE_SEC * 48000)},atrim=duration={LEARN_SEC},asetpts=PTS-STARTPTS[n];"
          f"[n][b]concat=n=2:v=0:a=1,asendcmd=c='0.1 afftdn sn start; {LEARN_SEC - 0.2} afftdn sn stop',"
          f"afftdn=nr={amount}:nf={floor:.1f},atrim=start={LEARN_SEC + AFFTDN_DELAY},asetpts=PTS-STARTPTS[out]")
    cmd = [_bin("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-filter_complex", af]
    if info["video"]:
        cmd += ["-map", "0:v:0", "-c:v", "copy", "-map", "[out]", "-c:a",
                *(["libopus"] if out.suffix == ".webm" else ["aac", "-b:a", "256k"])]
    else:
        cmd += ["-map", "[out]"]
    tmp = out.with_name(f"{out.stem}.tmp{out.suffix}")
    r = run([*cmd, str(tmp)])
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise VAError(f"Lọc ồn lỗi: {r.stderr.strip()[-500:]}")
    tmp.replace(out)
    return out


# ---------------------------------------------------------------- phách nhạc

def beats(src: Path, start: float = 0, end: float | None = None, min_gap: float = 0.1) -> list[tuple[float, float]]:
    """Các chỗ nhạc đánh vào (trống, nốt mới): (giây trong file, độ mạnh 0..1). Đặt hình đổi đúng các mốc này."""
    import numpy as np
    sr, n, hop = 16000, 512, 80  # hop 5 ms
    # thêm n mẫu phía trước: có thật thì lấy thật, để chỗ cắt giữa tiếng đang ngân không bị nhận nhầm là phách
    a = np.concatenate([np.zeros(n, np.float32), decode(src)])[int(start * sr):int(end * sr) + n if end else None]
    if len(a) < 4 * n or np.abs(a).max() < 1e-3:
        return []
    frames = np.lib.stride_tricks.sliding_window_view(a / np.abs(a).max(), n)[::hop] * np.hanning(n).astype(np.float32)
    mag = np.log1p(100 * np.abs(np.fft.rfft(frames, axis=1)))
    lag = 4  # so với 20 ms trước: tiếng mới vào làm phổ tăng vọt, tiếng ngân thì không
    flux = np.maximum(mag[lag:] - mag[:-lag], 0).mean(axis=1)
    if flux.max() <= 0:
        return []
    flux /= flux.max()
    wide = 50  # ±250 ms
    floor = np.array([np.median(flux[max(0, k - wide):k + wide]) for k in range(len(flux))])
    gap = max(1, round(min_gap * sr / hop))
    out: list[tuple[int, float]] = []
    for k in np.argsort(-flux):
        if flux[k] < floor[k] + 0.12:
            continue
        if flux[k] >= flux[max(0, k - 3):k + 4].max() and all(abs(k - j) >= gap for j, _ in out):
            out.append((int(k), float(flux[k])))
    # khung k + lag bắt đầu ở (k + lag) * hop - n (đã đệm n mẫu); đỉnh rơi vào lúc tiếng mới ở khoảng giữa cửa sổ
    return sorted((round(max(0.0, start + ((k + lag) * hop - n / 2) / sr), 3), round(s, 2)) for k, s in out)


# ---------------------------------------------------------------- đo giọng so với nhạc

def voice_vs_music(tl: Timeline, d: Path) -> list[dict[str, Any]]:
    """Với mỗi item nhạc (có `duck`): giọng to hơn nhạc bao nhiêu dB lúc đang nói, và volume gợi ý."""
    from .render import resolve_source
    music = [i for t in tl.tracks if not (t.muted or t.hidden) for i in t.items if i.duck and i.volume]
    if not music:
        return []

    def level(i: TimelineItem, src: Path) -> float | None:
        lufs = loudness_lufs(src, i.trim_start, i.duration * i.playback_rate)
        return None if lufs is None or lufs <= -69 else lufs + 20 * math.log10(i.volume)

    spoken = [(i, spans, level(i, src)) for i, src, spans in voices(tl, d)]
    out = []
    for m in music:
        near = [v for _, spans, v in spoken if v is not None
                and any(s < m.start + m.duration and e > m.start for s, e in spans)]
        quiet = level(m, resolve_source(m.src, d)) if near and not m.src.startswith(("http://", "https://")) else None
        if quiet is None:
            continue
        over = median(near) - quiet - 20 * math.log10(m.duck.level)
        out.append({"id": m.id, "voice_over_music_db": round(over, 1),
                    "suggested_volume": round(min(4, m.volume * 10 ** ((over - TARGET_OVER_MUSIC) / 20)), 3)})
    return out
