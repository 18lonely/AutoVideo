"""Chuẩn bị riêng cho lúc render để Remotion chạy nhanh. Timeline, xem trước và file gốc không đổi.

  - Footage lớn hơn khung hình được thu nhỏ trước bằng ffmpeg (chỉ đoạn được dùng, có cache). Phần chậm nhất của render là
    chuyển từng khung hình lớn sang trình duyệt, không phải giải mã.
  - Footage HEVC (máy quay, điện thoại) luôn được chuyển sang H.264: Remotion đọc thẳng HEVC thì lấy sai thứ tự khung, hình giật
    (đo trên clip thật: 200 khung có 11 lần lùi, 52 lần nhảy).
  - Tiếng vẫn lấy từ file gốc, nên không bị nén lại hay lệch.
  - Remotion chép cả thư mục public mỗi lần chạy, nên chỉ đưa các file thật sự dùng (liên kết cứng, không tốn chỗ).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .media import _bin, probe, run
from .schemas import Timeline
from .util import VAError, read_json, write_json_atomic

WORTH = 0.85  # chỉ thu nhỏ khi còn dưới mức này so với cỡ gốc
LEAD = 8  # số khung lấy dư phía trước điểm cắt
HDR = {"smpte2084", "arib-std-b67"}  # Remotion tự chuyển HDR về SDR; ffmpeg thu nhỏ thì không, nên để nguyên


def shrink(item: dict[str, Any], width: int, height: int, scale: float) -> float:
    """Cỡ lớn nhất mà hình nguồn hiện ra khi render, so với cỡ gốc. Cách tính khung giống Media trong Items.tsx."""
    src, box, crop = item["source"], item.get("box") or {}, item.get("crop") or {}
    fit = min if item.get("fit") == "contain" else max
    k = fit(box.get("w", 1) * width / (src["width"] * crop.get("w", 1)), box.get("h", 1) * height / (src["height"] * crop.get("h", 1)))
    zoom = max([1.0, *(key["scale"] for key in item.get("keyframes") or [] if key.get("scale"))])
    if item.get("animation_in") == "zoom-in":
        zoom *= 1.12
    return k * zoom * scale


def _is_hdr(path: Path) -> bool:
    r = run([_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer", "-of", "csv=p=0", str(path)])
    return r.stdout.strip().strip(",") in HDR


def _encode(src: Path, out: Path, start: float, span: float, size: tuple[int, int], crf: int) -> None:
    if out.exists():
        return
    tmp = out.with_suffix(".tmp.mp4")
    r = run([_bin("ffmpeg"), "-y", "-loglevel", "error", "-ss", f"{start:.6f}", "-i", str(src), "-t", f"{span:.3f}", "-an", "-sn", "-dn",
             "-vf", f"scale={size[0]}:{size[1]}:flags=lanczos:out_range=tv,setsar=1,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", str(crf), "-g", "30", "-bf", "0", "-fps_mode", "passthrough", "-video_track_timescale", "90000", str(tmp)])
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise VAError(f"Thu nhỏ {src.name} để render bị lỗi: {r.stderr.strip()[-500:]}")
    tmp.replace(out)


def _link(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return
    try:
        os.link(src, dest)
    except OSError:  # khác ổ đĩa hoặc ổ không hỗ trợ
        shutil.copy2(src, dest)


def slim_public(d: Path, name: str, files: dict[str, Path]) -> Path:
    """Thư mục public chỉ gồm các file cần dùng. files: đường dẫn trong public → file thật."""
    out = d / "work" / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for rel, src in files.items():
        _link(src, out / rel)
    return out


def prepare(d: Path, tl: Timeline, props_path: Path, preview: bool) -> tuple[Path, Path]:
    """Trả về (props, thư mục public) để render."""
    from .render import transition_tails
    props = read_json(props_path)
    data, public = props["timeline"], d / "public"
    scale, crf = (0.5, 20) if preview else (1.0, 16)
    store = d / "work" / "proxy" / ("preview" if preview else "final")
    store.mkdir(parents=True, exist_ok=True)
    tails = {k: v for t in tl.tracks for k, v in transition_tails(t).items()}
    fps = data["fps"]
    files = {f["src"]: public / f["src"] for f in props["fonts"]}
    jobs: dict[Path, tuple[Any, ...]] = {}
    for track in data["tracks"]:
        if track.get("hidden"):
            continue
        sounds = []
        for item in track["items"]:
            rel = item.get("src")
            if not rel or rel.startswith(("http://", "https://")):
                continue
            src = public / rel
            factor = shrink(item, data["width"], data["height"], scale) if item["type"] == "video" and item.get("source") else 1
            big = factor <= WORTH
            if item["type"] != "video" or not item.get("source") or item.get("transparent") \
                    or not (big or probe(src)["video"]["codec"] == "hevc") or _is_hdr(src):
                files[rel] = src
                continue
            source, rate = item["source"], item.get("playback_rate") or 1
            size = tuple(max(2, math.ceil(source[k] * min(1, factor) / 2) * 2) for k in ("width", "height"))
            cut = round((item.get("trim_start") or 0) * fps)  # Remotion làm tròn điểm cắt theo khung: giữ đúng khung đó
            first = max(0, cut - LEAD)
            start, span = first / fps, (item["duration"] + tails.get(item["id"], 0)) * rate + LEAD / fps + 0.5
            key = hashlib.sha1(json.dumps([rel, src.stat().st_mtime_ns, src.stat().st_size, first, round(span, 3), size, crf, fps]).encode()).hexdigest()[:12]
            out = store / f"{key}.mp4"
            jobs[out] = (src, out, start, span, size, crf)
            files[f"proxy/{out.name}"] = out
            if (item.get("volume") or 0) > 0 and not track.get("muted") and probe(src)["audio"]:
                files[rel] = src
                sounds.append({**item, "id": f"{item['id']}__audio", "type": "audio", "transition": None})
            item.update(src=f"proxy/{out.name}", trim_start=(cut - first) / fps, volume=0,
                        source={"width": size[0], "height": size[1],
                                "duration": min(span, source["duration"] - start) if source.get("duration") else None})
        track["items"] += sounds
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda j: _encode(*j), jobs.values()))
    for old in store.glob("*.mp4"):  # bản của lần dựng trước, không còn dùng
        if old not in jobs:
            old.unlink()
    path = d / "work" / "render_props.json"
    write_json_atomic(path, props)
    return path, slim_public(d, "render_public", files)
