"""QA bằng hình: khung đen, đoạn đứng hình, chỗ trống trên track chính, chữ nằm ngoài vùng an toàn hoặc bị cắt ở mép."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import platforms_config
from .media import _bin, run
from .schemas import QACheck, Timeline, TimelineItem
from .util import VAError, read_json, write_json_atomic

FADE_SEC = 0.35  # độ dài hiệu ứng vào/ra trong remotion/src/Items.tsx
TOLERANCE = 0.01  # lệch dưới 1% khung thì bỏ qua
SCALE = 0.25
STILL_WARN = 4.0  # giây; skill dựng yêu cầu đổi nhịp mỗi 3–5 giây, video mẫu đã duyệt đứng lâu nhất 3,5 giây
SHOWN = 8  # số mục tối đa kể ra trong một dòng báo cáo
SIDES = {"left": "trái", "right": "phải", "top": "trên", "bottom": "dưới"}


def _visible(tl: Timeline) -> list[TimelineItem]:
    return [i for t in tl.tracks if not t.hidden for i in t.items if i.type != "audio"]


def _dark(color: Any) -> bool:
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", str(color))
    return color == "black" or bool(m) and all(int(m.group(1)[k:k + 2], 16) < 26 for k in (0, 2, 4))


def _times(spans: list[tuple[float, float]]) -> str:
    out = ", ".join(f"{s:.2f}–{e:.2f}s" for s, e in spans[:SHOWN])
    return out + (f" và {len(spans) - SHOWN} chỗ nữa" if len(spans) > SHOWN else "")


# ---------------------------------------------------------------- khung đen

def black_spans(video: Path, fps: float) -> list[tuple[float, float]]:
    """Các đoạn hình đen, kể cả chỉ một khung."""
    r = run([_bin("ffmpeg"), "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf",
             f"blackdetect=d={0.9 / fps:.4f}:pic_th=0.98:pix_th=0.10", "-f", "null", "-"])
    if r.returncode != 0:
        raise VAError(f"Không dò được khung đen: {r.stderr.strip()[-300:]}")
    return [(float(s), float(e)) for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)]


def _meant_black(tl: Timeline) -> list[tuple[float, float]]:
    """Những lúc màn đen là do người dựng đặt: chuyển qua màn đen, hiện/ẩn mờ dần, tấm màu đen."""
    out = []
    for i in _visible(tl):
        end = i.start + i.duration
        if i.type == "color" and _dark(i.style.get("color")):
            out.append((i.start, end))
        if i.transition and i.transition.type in ("fade-black", "collapse"):
            out.append((i.start, i.start + i.transition.duration))
        if i.animation_in == "fade":
            out.append((i.start, i.start + FADE_SEC))
        if i.animation_out == "fade":
            out.append((end - FADE_SEC, end))
    return out


def black_check(tl: Timeline, video: Path) -> QACheck:
    slack = 1.5 / tl.fps
    meant = _meant_black(tl)
    spans = [(s, e) for s, e in black_spans(video, tl.fps)
             if not any(a - slack <= s and e <= b + slack for a, b in meant)]
    items = _visible(tl)
    empty = [(s, e) for s, e in spans if not any(i.start < e - slack / 3 and i.start + i.duration > s + slack / 3 for i in items)]
    if not spans:
        return QACheck(name="black_frames", passed=True, detail="không có khung đen ngoài ý muốn")
    # chắc chắn là lỗi khi timeline không có gì ở đó; còn lại có thể là cảnh quay tối
    return QACheck(name="black_frames", passed=False, severity="error" if empty else "warning",
                   detail=f"hình đen ở {_times(empty or spans)}"
                          + (" (timeline không có hình ở đó)" if empty else "; xem lại có phải cảnh tối cố ý không"))


def still_check(video: Path, dur: float) -> QACheck:
    from .style import motion, motion_levels
    spans = [(s, e) for s, e in motion(motion_levels(video, dur))["still_spans"] if e - s >= STILL_WARN]
    if not spans:
        return QACheck(name="still_picture", passed=True, detail=f"không có đoạn đứng hình từ {STILL_WARN:g} giây")
    return QACheck(name="still_picture", passed=False, severity="warning",
                   detail=f"hình gần như đứng yên ở {_times(spans)}; xem lại có cố ý không")


def main_gaps(tl: Timeline) -> list[tuple[float, float]]:
    """Khoảng hở giữa các clip của track video chính mà không có hình nào khác che (chữ thì không tính)."""
    main = next((t for t in tl.tracks if t.kind == "video" and not t.hidden and t.items), None)
    if not main:
        return []
    start = min(i.start for i in main.items)
    stop = max(i.start + i.duration for i in main.items)
    pictures = [i for i in _visible(tl) if i.box is None and (i.type in ("video", "image", "color") or i.props.get("background"))]
    out, at = [], start
    for i in sorted(pictures, key=lambda i: i.start):
        if i.start > at + 0.6 / tl.fps and i.start <= stop and at < stop:
            out.append((round(at, 3), round(i.start, 3)))
        at = max(at, i.start + i.duration)
    return out


# ---------------------------------------------------------------- chữ

def text_probes(tl: Timeline) -> list[dict[str, Any]]:
    """Giữa mỗi mục chữ; chữ có chuyển động thì đo thêm ở từng mốc."""
    out = []
    for i in _visible(tl):
        if i.type not in ("text", "component") or i.component in ("BlurVeil", "GlowRing"):  # hiệu ứng phủ khung, không phải chữ
            continue
        times = {i.duration / 2, *(k.t for k in i.keyframes), *(k["t"] for k in i.props.get("path", []) if "t" in k)}
        inner = min(FADE_SEC, i.duration / 2)  # tránh lúc chữ đang bật vào hoặc mờ đi
        times = {round(min(max(t, inner), i.duration - inner), 3) for t in times if 0 <= t <= i.duration}
        out += [{"id": i.id, "at": round(i.start + t, 3)} for t in sorted(times)]
    return out


def measure_text(d: Path, probes: list[dict[str, Any]]) -> dict[str, list[tuple[float, float, float, float] | None]]:
    """Khung chữ thật (trái, trên, phải, dưới; 0..1), đo trên chữ đã render: gồm cả viền, xuống dòng, xoay, phóng."""
    from PIL import Image

    from .proxy import slim_public
    from .render import REMOTION_DIR, _npx, gl_args, stage
    props = read_json(stage(d.name))
    work = d / "work" / "text_bounds"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    write_json_atomic(work / "props.json", {**props, "probes": probes})
    public = slim_public(d, "text_public", {f["src"]: d / "public" / f["src"] for f in props["fonts"]})  # chữ chỉ cần font
    r = subprocess.run([_npx(), "remotion", "render", "src/index.ts", "TextBounds", str(work / "frames"), "--sequence",
                        "--image-format=png", f"--frames=0-{len(probes) - 1}", f"--scale={SCALE}", f"--props={work / 'props.json'}",
                        f"--public-dir={public}", "--log=error", *gl_args(Timeline.model_validate(read_json(d / "timeline.json")))],
                       cwd=REMOTION_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
    frames = sorted((work / "frames").glob("*.png"))
    if r.returncode != 0 or len(frames) != len(probes):
        raise VAError(f"Không đo được vị trí chữ:\n{(r.stderr or r.stdout).strip()[-1500:]}")
    out: dict[str, list[tuple[float, float, float, float] | None]] = {}
    for p, f in zip(probes, frames):
        with Image.open(f) as im:
            b = im.convert("RGBA").getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox()
            out.setdefault(p["id"], []).append((b[0] / im.width, b[1] / im.height, b[2] / im.width, b[3] / im.height) if b else None)
    return out


def _problem(boxes: list[tuple[float, float, float, float] | None], safe: dict[str, float]) -> tuple[float, str] | None:
    """(mức nặng, mô tả) của lần đo tệ nhất."""
    seen = [b for b in boxes if b]
    if not seen:
        return 1.0, "không thấy trong khung hình"
    edge = {"left": min(b[0] for b in seen), "top": min(b[1] for b in seen),
            "right": 1 - max(b[2] for b in seen), "bottom": 1 - max(b[3] for b in seen)}
    parts, worst = [], 0.0
    for side, room in edge.items():
        over = safe.get(side, 0) - room
        if room < 0.004:
            parts.append(f"chạm mép {SIDES[side]}, có thể bị cắt")
            worst = max(worst, 0.5 + over)
        elif over > TOLERANCE:
            parts.append(f"lấn {SIDES[side]} {over * 100:.0f}%")
            worst = max(worst, over)
    return (worst, ", ".join(parts)) if parts else None


def text_check(tl: Timeline, d: Path) -> QACheck | None:
    probes = text_probes(tl)
    if not probes:
        return None
    safe: dict[str, float] = {}
    if (d / "platform.json").exists():
        safe = platforms_config()["platforms"].get(read_json(d / "platform.json").get("platform_id"), {}).get("safe_area", {})
    items = {i.id: i for i in _visible(tl)}
    bad = [(worst, i, text) for i, boxes in measure_text(d, probes).items() if (p := _problem(boxes, safe)) for worst, text in [p]]
    where = "vùng an toàn của nền tảng" if safe else "khung hình"
    if not bad:
        return QACheck(name="text_safe_area", passed=True, detail=f"{len(items.keys() & {p['id'] for p in probes})} mục chữ nằm trong {where}")
    bad.sort(key=lambda b: -b[0])
    captions = [b for b in bad if items[b[1]].component == "WordCaption"]
    rest = [b for b in bad if b not in captions]
    lines = [f"{i}: {text}" for _, i, text in rest[:SHOWN]]
    if len(rest) > SHOWN:
        lines.append(f"và {len(rest) - SHOWN} mục nữa")
    if captions:  # phụ đề cùng một kiểu: gộp lại, nêu dòng tệ nhất
        lines.append(f"{len(captions)} phụ đề, nặng nhất {captions[0][1]}: {captions[0][2]}")
    return QACheck(name="text_safe_area", passed=False, severity="warning", detail=f"chữ ngoài {where} — " + "; ".join(lines))


def checks(tl: Timeline, d: Path, video: Path) -> list[QACheck]:
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        text = pool.submit(text_check, tl, d)
        still = pool.submit(still_check, video, tl.duration())
        out = [black_check(tl, video), still.result()]
        gaps = main_gaps(tl)
        if gaps:
            out.append(QACheck(name="main_gaps", passed=False, severity="warning",
                               detail=f"track video chính hở ở {_times(gaps)}, chỉ còn nền"))
        if (t := text.result()) is not None:
            out.append(t)
    return out
