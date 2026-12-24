"""Học phong cách từ video mẫu: đo những gì đo được bằng máy, trích khung hình để agent xem phần còn lại.

`va style measure <file|link>` ghi jobs/_styles/<tên>/ (measure.json, ảnh khung hình; link thì có source.mp4). Agent đọc
số đo, xem ảnh rồi viết hồ sơ memory/styles/<tên>.md theo skill `style-learning`. Video mẫu không đưa vào git.
Lệnh này dùng được cho cả video mình render, để so với hồ sơ.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from statistics import median
from typing import Any

from . import transcribe
from .config import settings
from .media import _bin, contact_sheets, loudness_lufs, probe, run
from .schemas import Word
from .util import VAError, slugify, write_json_atomic

LIMIT_SEC = 300.0  # video dài chỉ đo phần đầu: chép lời trên CPU chậm
CUT_SCORE = 0.09  # điểm đổi cảnh của ffmpeg; jump cut cùng góc quay đo được từ 0,10
CUT_OVER_NEARBY = 8  # và phải nổi hẳn so với các khung bên cạnh (cảnh chuyển động mạnh thì khung nào cũng cao)
MIN_SHOT = 0.15
MAX_FRAMES = 60
LINE_SEC = 5.0
COLOUR_GAP = 70  # hai màu gần nhau hơn mức này (khoảng cách RGB) thì coi là một
VIVID = 90  # kênh màu cao nhất và thấp nhất cách nhau từ mức này là màu tươi
MOTION_STEP = 0.5
STILL = 0.003  # dưới 0,3% diện tích đổi thì coi là đứng hình
STILL_SEC = 1.5


def styles_dir() -> Path:
    return settings().memory_dir / "styles"


def profiles() -> list[str]:
    return sorted(p.stem for p in styles_dir().glob("*.md"))


def download(url: str, dest: Path) -> Path:
    """Tải video từ link người dùng đưa."""
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    opts = {"outtmpl": str(dest / "source.%(ext)s"), "format": "bv*[height<=1920][width<=1920]+ba/b", "noplaylist": True,
            "merge_output_format": "mp4", "quiet": True, "no_warnings": True, "noprogress": True, "logtostderr": True,
            "overwrites": True}
    try:
        with YoutubeDL(opts) as y:
            info = y.extract_info(url)
            return Path(info["requested_downloads"][0]["filepath"])
    except DownloadError as e:
        raise VAError(f"Không tải được {url}: {str(e)[:400]}. Nhờ người dùng tự tải rồi đưa đường dẫn file; nếu link vẫn "
                      f"xem được thì có thể yt-dlp đã cũ (uv lock --upgrade-package yt-dlp && uv sync).") from e


# ---------------------------------------------------------------- hình

def find_cuts(scores: list[tuple[float, float]]) -> list[float]:
    """Giây của các chỗ cắt, từ điểm đổi cảnh của từng khung. Chuyển cảnh mờ dần không bắt được."""
    out: list[float] = []
    for i, (t, s) in enumerate(scores):
        near = [x for _, x in scores[max(0, i - 6):i] + scores[i + 1:i + 7]]
        if s >= CUT_SCORE and near and s >= CUT_OVER_NEARBY * median(near) and t - (out[-1] if out else 0) >= MIN_SHOT:
            out.append(round(t, 2))
    return out


def _scene_scores(video: Path, dur: float) -> list[tuple[float, float]]:
    r = run([_bin("ffmpeg"), "-hide_banner", "-nostats", "-loglevel", "error", "-t", f"{dur:.3f}", "-i", str(video), "-an",
             "-vf", "scale=180:-2,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"])
    if r.returncode != 0:
        raise VAError(f"Không đọc được hình của {video.name}: {r.stderr.strip()[-300:]}")
    return [(float(t), float(s)) for t, s in re.findall(r"pts_time:([\d.]+).*?scene_score=([\d.]+)", r.stdout, re.S)]


def rhythm(cuts: list[float], dur: float) -> dict[str, Any]:
    edges = [0.0, *cuts, dur]
    shots = [round(b - a, 2) for a, b in zip(edges, edges[1:])]
    return {"cuts": len(cuts), "cuts_per_min": round(len(cuts) * 60 / dur, 1), "shot_median_sec": round(median(shots), 2),
            "shot_min_sec": min(shots), "shot_max_sec": max(shots), "cuts_first_3s": sum(c <= 3 for c in cuts),
            "cuts_at": cuts}


def sample_times(cuts: list[float], dur: float) -> list[float]:
    """Khung để xem: 3 giây đầu dày (hook), sau đó giữa mỗi cảnh, cảnh dài thì cứ khoảng 2 giây một khung."""
    end = max(0.0, dur - 0.1)
    times = {round(i * 0.5, 2) for i in range(7) if i * 0.5 <= end}
    edges = [0.0, *cuts, dur]
    for a, b in zip(edges, edges[1:]):
        n = max(1, round((b - a) / 2))
        mids = (round(a + (b - a) * (k + 0.5) / n, 2) for k in range(n))
        times |= {t for t in mids if all(abs(t - x) >= 0.2 for x in times if a <= x < b)}  # bỏ khung gần trùng
    rows = sorted(t for t in times if t <= end)
    hook = [t for t in rows if t <= 3]
    rest = [t for t in rows if t > 3]
    room = MAX_FRAMES - len(hook)
    if len(rest) > room:
        rest = [rest[int(i * len(rest) / room)] for i in range(room)]
    return hook + rest


def _pixels(video: Path, dur: float, vf: str, shape: tuple[int, ...]) -> Any:
    import subprocess

    import numpy as np
    r = subprocess.run([_bin("ffmpeg"), "-loglevel", "error", "-t", f"{dur:.3f}", "-i", str(video), "-an", "-vf", vf,
                        "-f", "rawvideo", "-"], capture_output=True)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    if r.returncode != 0 or not a.size:
        raise VAError(f"Không đọc được hình của {video.name}")
    return a.reshape(-1, *shape)


def colour(video: Path, dur: float) -> dict[str, float]:
    """Màu trung bình của 24 khung rải đều, thang 0–1. warmth > 0 là ngả ấm."""
    import numpy as np
    a = _pixels(video, dur, f"fps={24 / dur:.6f},scale=64:64,format=rgb24", (64 * 64, 3)) / 255
    luma = a @ np.array([0.2126, 0.7152, 0.0722])
    hi, lo = a.max(axis=2), a.min(axis=2)
    return {"brightness": round(float(luma.mean()), 2), "contrast": round(float(luma.std(axis=1).mean()), 2),
            "saturation": round(float(((hi - lo) / np.maximum(hi, 1e-6)).mean()), 2),
            "warmth": round(float((a[..., 0] - a[..., 2]).mean()), 2)}


def _distinct(px: Any, total: int, least: float) -> list[dict[str, Any]]:
    """Các màu khác hẳn nhau trong px, kèm phần diện tích tính trên total điểm ảnh; dưới least thì bỏ."""
    import numpy as np
    if not len(px):
        return []
    _, group, count = np.unique(px // 16 @ np.array([256, 16, 1]), return_inverse=True, return_counts=True)
    means = np.stack([np.bincount(group, px[:, c]) for c in range(3)], axis=1) / count[:, None]
    picked: list[int] = []
    for i in np.argsort(-count, kind="stable"):
        if all(np.linalg.norm(means[i] - means[j]) >= COLOUR_GAP for j in picked):
            picked.append(int(i))
    near = np.argmin(np.linalg.norm(means[:, None] - means[picked][None], axis=2), axis=1)
    share = np.bincount(near, count, len(picked)) / total
    rows = [{"hex": "#" + "".join(f"{round(v):02X}" for v in means[i]), "share": round(float(s), 4)}
            for i, s in zip(picked, share) if s >= least]
    return sorted(rows, key=lambda r: -r["share"])[:6]


def palette(video: Path, dur: float) -> dict[str, Any]:
    """Màu của 24 khung rải đều. main: chiếm nhiều diện tích. accent: màu tươi, kể cả chữ và viền chỉ chiếm vài phần nghìn."""
    # neighbor: không trộn màu chữ với màu nền
    px = _pixels(video, dur, f"fps={24 / dur:.6f},scale=128:128:flags=neighbor,format=rgb24", (3,)).astype(int)
    vivid = px[px.max(axis=1) - px.min(axis=1) >= VIVID]
    return {"main": _distinct(px, len(px), 0.01), "accent": _distinct(vivid, len(px), 0.0003)}


def motion_levels(video: Path, dur: float) -> list[float]:
    """Phần diện tích khung đổi khác so với 0,5 giây trước đó. Số thứ k ứng với giây k/2 đến (k+1)/2."""
    import numpy as np
    a = _pixels(video, dur, f"fps={1 / MOTION_STEP:g},scale=90:160:flags=area,format=gray", (90 * 160,)).astype(int)
    return [round(float((np.abs(y - x) > 12).mean()), 3) for x, y in zip(a, a[1:])]


def motion(levels: list[float]) -> dict[str, Any]:
    """levels: 0 = đứng hình, 9 = đổi cả khung (thang căn bậc hai, để chữ nhỏ hiện lên vẫn thấy)."""
    still, at = [], None
    for k, v in enumerate([*levels, 1.0]):
        if v < STILL:
            at = k if at is None else at
        elif at is not None:
            if (k - at) * MOTION_STEP >= STILL_SEC:
                still.append([at * MOTION_STEP, k * MOTION_STEP])
            at = None
    return {"levels": "".join(str(max(1, round(9 * v ** 0.5)) if v >= STILL else 0) for v in levels),
            "still_share": round(sum(v < STILL for v in levels) / max(1, len(levels)), 2), "still_spans": still}


# ---------------------------------------------------------------- tiếng

def sound(video: Path, dur: float, language: str | None, work: Path) -> dict[str, Any]:
    """Lời nói: tốc độ, chỗ nghỉ, nội dung theo thời gian. Không đoán nhạc nền: đo thử thì mức nền của video có nhạc và
    của phòng quay ồn trùng nhau."""
    out: dict[str, Any] = {"loudness_lufs": loudness_lufs(video, 0, dur)}
    # Tên theo video nguồn để đo lại không phải chép lời lại
    st = video.stat()
    key = hashlib.sha1(f"{video}|{st.st_size}|{st.st_mtime_ns}|{dur}".encode()).hexdigest()[:12]
    flac = work / f"audio_{key}.flac"
    if not flac.exists():
        tmp = flac.with_suffix(".tmp.flac")
        r = run([_bin("ffmpeg"), "-y", "-loglevel", "error", "-t", f"{dur:.3f}", "-i", str(video), "-vn", "-ac", "1",
                 "-ar", "16000", str(tmp)])
        if r.returncode != 0:
            raise VAError(f"Không đọc được tiếng của {video.name}: {r.stderr.strip()[-300:]}")
        tmp.replace(flac)
    spans = transcribe.speech_spans(flac) or []
    talking = sum(e - s for s, e in spans)
    out["speech_share"] = round(talking / dur, 2)
    if not spans:
        return out
    words, _ = transcribe._raw(flac, language, "whisper", transcribe.options()["whisper_model"], [], work)  # type: ignore[arg-type]
    words = transcribe.snap_to_speech(words, spans, dur)
    if words:
        gaps = [b.start - a_.end for a_, b in zip(words, words[1:])]
        out |= {"first_word_sec": words[0].start, "words_per_sec": round(len(words) / talking, 1),
                "longest_pause_sec": round(max(gaps, default=0), 2),
                "text": _lines(words)}
    return out


def _lines(words: list[Word]) -> list[str]:
    """Lời theo thời gian, mỗi dòng một câu và không quá LINE_SEC giây (nói liền mạch thì câu dài cả phút)."""
    out = []
    for u in transcribe.build_utterances(words, "v", transcribe.options()["split_pause_sec"]):
        line: list[Word] = []
        for w in words[u.word_start:u.word_end]:
            if line and w.end - line[0].start > LINE_SEC:
                out.append(line)
                line = []
            line.append(w)
        out.append(line)
    return [f"{x[0].start:.1f}–{x[-1].end:.1f} | {' '.join(w.text for w in x)}" for x in out]


# ---------------------------------------------------------------- lệnh

def measure(source: str, name: str | None = None, language: str | None = None) -> dict[str, Any]:
    is_url = source.startswith(("http://", "https://"))
    if not is_url and not Path(source).is_file():
        raise VAError(f"Không có file: {source}")
    if is_url and not name:
        raise VAError("Link cần kèm --name <tên ngắn>")
    slug = slugify(name or Path(source).stem)
    work = settings().jobs_dir / "_styles" / slug
    work.mkdir(parents=True, exist_ok=True)
    video = download(source, work) if is_url else Path(source).resolve()
    info = probe(video)
    if not info["video"] or not info["duration"]:
        raise VAError(f"{video.name} không phải video")
    dur = min(info["duration"], LIMIT_SEC)
    scores = _scene_scores(video, dur)
    cuts = find_cuts(scores)
    v = info["video"]
    w, h = (v["height"], v["width"]) if v["rotation"] % 180 else (v["width"], v["height"])
    result: dict[str, Any] = {
        "name": slug, "source": source, "video": str(video), "duration": round(info["duration"], 2),
        "measured_sec": round(dur, 2), "size": f"{w}x{h}", "fps": v["fps"],
        "rhythm": rhythm(cuts, dur), "motion": motion(motion_levels(video, dur)),
        "colour": colour(video, dur), "palette": palette(video, dur),
        "sound": sound(video, dur, language, work) if info["audio"] else None,
    }
    seen = min(dur, scores[-1][0] + 0.1)  # tiếng có thể dài hơn hình: không lấy khung sau khung cuối (sample_times chừa 0,1 giây)
    result["sheets"] = [str(p) for p in contact_sheets(video, work, sample_times(cuts, seen))]
    write_json_atomic(work / "measure.json", result)
    return result
