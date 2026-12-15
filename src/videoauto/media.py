"""Các tool đo/kiểm tra media bằng ffmpeg/ffprobe. Không tool nào sửa file gốc."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .jobs import job_dir, load_state, log_event, require_lock, check_agent_id
from .schemas import PlatformChoice, QACheck, QAReport, Timeline, validate_file
from .util import VAError, read_json, write_json_atomic


def _bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise VAError(f"Không tìm thấy {name}. Chạy `va doctor` để kiểm tra cài đặt.")
    return path


def run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def probe(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise VAError(f"Không có file: {path}")
    r = run([_bin("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    if r.returncode != 0:
        raise VAError(f"ffprobe lỗi với {path}: {r.stderr.strip()[:500]}")
    data = json.loads(r.stdout)
    fmt = data.get("format", {})
    out: dict[str, Any] = {
        "path": str(path),
        "duration": float(fmt["duration"]) if fmt.get("duration") else None,
        "size_bytes": int(fmt.get("size", 0)),
        "video": None,
        "audio": None,
    }
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and out["video"] is None and s.get("disposition", {}).get("attached_pic") != 1:
            rate = s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1"
            num, _, den = rate.partition("/")
            fps = float(num) / float(den) if den and float(den) else None
            out["video"] = {
                "codec": s.get("codec_name"),
                "width": s.get("width"),
                "height": s.get("height"),
                "fps": round(fps, 3) if fps else None,
                "variable_fps": s.get("avg_frame_rate") != s.get("r_frame_rate"),
                "pix_fmt": s.get("pix_fmt"),
                "has_alpha": (s.get("pix_fmt") or "").startswith(
                    ("yuva", "rgba", "argb", "bgra", "abgr", "gbrap", "ya")),
                "rotation": _rotation(s),
            }
        elif s.get("codec_type") == "audio" and out["audio"] is None:
            out["audio"] = {"codec": s.get("codec_name"), "sample_rate": int(s.get("sample_rate", 0)),
                            "channels": s.get("channels")}
    return out


def _rotation(stream: dict[str, Any]) -> int:
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            return int(sd["rotation"])
    return int(stream.get("tags", {}).get("rotate", 0) or 0)


def loudness_lufs(path: Path) -> float | None:
    r = run([_bin("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=framelog=quiet",
             "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    return float(m[-1]) if m else None


def extract_frames(video: Path, out_dir: Path, every_sec: float = 2.0, width: int = 540) -> list[Path]:
    """Trích khung hình JPG để agent tự xem (kiểm tra bằng mắt)."""
    if not video.exists():
        raise VAError(f"Không có video: {video}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.jpg"):
        old.unlink()
    r = run([_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-i", str(video),
             "-vf", f"fps=1/{every_sec},scale={width}:-2", "-q:v", "3", str(out_dir / "frame_%03d.jpg")])
    if r.returncode != 0:
        raise VAError(f"ffmpeg trích khung lỗi: {r.stderr.strip()[:500]}")
    return sorted(out_dir.glob("frame_*.jpg"))


def grid_frames(video: Path, times: list[float], out_dir: Path, width: int = 720) -> list[Path]:
    """Khung hình tại các thời điểm, kẻ lưới 10% có nhãn toạ độ tỉ lệ (0.1…0.9) để đo vị trí đường nét trong cảnh
    (ví dụ đường chân xe cho template AlongLine, vùng chủ thể cho matte.box)."""
    from PIL import Image, ImageDraw, ImageFont
    if not video.exists():
        raise VAError(f"Không có video: {video}")
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    out = []
    for t in times:
        p = out_dir / f"grid_{t:06.2f}.png"
        r = run([_bin("ffmpeg"), "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                 "-vf", f"scale={width}:-2", str(p)])
        if r.returncode != 0 or not p.exists():
            raise VAError(f"Không trích được khung tại {t}s: {r.stderr.strip()[:300]}")
        im = Image.open(p).convert("RGB")
        d = ImageDraw.Draw(im)
        w, h = im.size
        for k in range(1, 10):
            x, y = w * k / 10, h * k / 10
            d.line([(x, 0), (x, h)], fill=(255, 230, 0), width=1)
            d.line([(0, y), (w, y)], fill=(255, 230, 0), width=1)
            d.text((x + 2, 2), f"{k / 10:.1f}", fill=(255, 230, 0), font=font)
            d.text((2, y + 2), f"{k / 10:.1f}", fill=(255, 230, 0), font=font)
        d.text((w - 90, h - 22), f"t={t:.2f}s", fill=(255, 255, 255), font=font)
        im.save(p)
        out.append(p)
    return out


# ---------------------------------------------------------------- job-level tools

def ingest(job_id: str, agent: str) -> Path:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    brief = validate_file("brief", d / "brief.json")
    if not brief.inputs:
        raise VAError("brief.inputs trống: hỏi người dùng đường dẫn footage/audio rồi cập nhật brief.json")
    items, errors = [], []
    for raw in brief.inputs:
        p = Path(raw)
        files = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
        for f in files:
            if f.suffix.lower() in (".txt", ".md", ".docx", ".pdf", ".srt"):
                items.append({"path": str(f), "kind": "document"})
                continue
            try:
                info = probe(f)
                info["kind"] = "video" if info["video"] else ("audio" if info["audio"] else "other")
                items.append(info)
            except VAError as e:
                errors.append(str(e))
    out = d / "ingest.json"
    write_json_atomic(out, {"files": items, "errors": errors})
    log_event(job_id, agent, "tool.ingest", files=len(items), errors=len(errors))
    return out


def qa(job_id: str, agent: str, video: Path | None = None) -> QAReport:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    if video is None:
        final = d / "renders" / "final.mp4"
        use_final = final.exists() and load_state(job_id).get("current") != "qa"
        video = final if use_final else d / "renders" / "preview.mp4"
    if not video.exists():
        raise VAError(f"Chưa có video để kiểm tra: {video}")
    tl = Timeline.model_validate(read_json(d / "timeline.json"))
    platform = PlatformChoice.model_validate(read_json(d / "platform.json")) if (d / "platform.json").exists() else None
    info = probe(video)
    checks: list[QACheck] = []

    expected = tl.duration()
    got = info["duration"] or 0
    checks.append(QACheck(name="duration", passed=abs(got - expected) <= 0.5,
                          detail=f"video {got:.2f}s, timeline {expected:.2f}s"))
    v = info["video"] or {}
    is_preview = video.name == "preview.mp4"
    if v:
        ratio_ok = abs(v["width"] / v["height"] - tl.width / tl.height) < 0.01
        size_ok = ratio_ok if is_preview else (v["width"], v["height"]) == (tl.width, tl.height)
        checks.append(QACheck(name="resolution", passed=size_ok,
                              detail=f"{v['width']}x{v['height']} (timeline {tl.width}x{tl.height})"))
    else:
        checks.append(QACheck(name="resolution", passed=False, detail="không có luồng video"))
    if platform:
        checks.append(QACheck(name="platform_match",
                              passed=(tl.width, tl.height, tl.fps) == (platform.width, platform.height, platform.fps),
                              detail=f"timeline {tl.width}x{tl.height}@{tl.fps}, nền tảng "
                                     f"{platform.width}x{platform.height}@{platform.fps}"))
    has_audio_items = any(i.type in ("audio", "video") and i.volume > 0
                          for t in tl.tracks if not t.muted for i in t.items)
    if has_audio_items:
        checks.append(QACheck(name="audio_stream", passed=info["audio"] is not None,
                              detail="có" if info["audio"] else "timeline có âm thanh nhưng video không có luồng audio"))
        lufs = loudness_lufs(video) if info["audio"] else None
        if lufs is not None:
            checks.append(QACheck(name="loudness", passed=-16.5 <= lufs <= -11.5, severity="warning",
                                  detail=f"{lufs:.1f} LUFS (khuyến nghị khoảng -14 cho mạng xã hội)"))
    report = QAReport(video=str(video), checks=checks,
                      passed=all(c.passed for c in checks if c.severity == "error"))
    write_json_atomic(d / "qa.json", report.model_dump())
    log_event(job_id, agent, "tool.qa", passed=report.passed)
    return report
