"""Render timeline.json bằng Remotion.

Mỗi job là một project tự chứa: media được chép vào jobs/<id>/public/media/, nên có thể mở lại
bằng Remotion Studio (`va studio <job>`) để xem và chỉnh timeline bất cứ lúc nào.

Trước khi render, `stage()`:
  - đổi `asset:<id>` thành file thật trong kho (qua catalog),
  - chép media vào public/media/ (file gốc trong kho không bao giờ bị sửa),
  - áp LUT màu bằng ffmpeg lên bản sao (chỉ đoạn được dùng),
  - nạp font riêng (`style.font_file`) cho chữ.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from .config import ROOT
from .jobs import check_agent_id, job_dir, log_event, require_lock
from .schemas import Timeline, TimelineItem, validate_file
from .util import VAError, slugify, write_json_atomic

REMOTION_DIR = ROOT / "remotion"
COMPOSITION = "Timeline"


def _npx() -> str:
    path = shutil.which("npx")
    if not path:
        raise VAError("Không tìm thấy npx (Node.js). Chạy `va doctor`.")
    if not (REMOTION_DIR / "node_modules" / "remotion").exists():
        raise VAError("Chưa cài Remotion. Chạy: npm install --prefix remotion")
    return path


def _sha(text: str, n: int = 10) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:n]


def resolve_source(src: str, d: Path) -> Path:
    """asset:<id> | đường dẫn tuyệt đối | đường dẫn tương đối so với thư mục job."""
    if src.startswith("asset:"):
        from .assets import resolve
        return resolve(src)
    p = Path(src)
    p = p if p.is_absolute() else d / p
    if not p.exists():
        raise VAError(f"Không tìm thấy file: {src}")
    return p.resolve()


def _stage_copy(src: Path, public: Path) -> str:
    try:
        return src.relative_to(public.resolve()).as_posix()
    except ValueError:
        pass
    media = public / "media"
    media.mkdir(parents=True, exist_ok=True)
    dest = media / f"{_sha(str(src))}-{slugify(src.stem, 50)}{src.suffix.lower()}"
    if not dest.exists() or dest.stat().st_size != src.stat().st_size:
        shutil.copy2(src, dest)
    return f"media/{dest.name}"


def _apply_lut(item: TimelineItem, src: Path, lut: Path, d: Path) -> str:
    """Áp LUT lên bản sao (chỉ đoạn video được dùng). Trả về đường dẫn trong public/."""
    is_image = item.type == "image"
    span = item.duration * item.playback_rate + 0.5
    key = _sha(f"{src}|{src.stat().st_mtime}|{lut}|{item.lut_strength}|{item.trim_start}|{span}", 12)
    media = d / "public" / "media"
    media.mkdir(parents=True, exist_ok=True)
    out = media / f"{key}-lut{'.png' if is_image else '.mp4'}"
    if not out.exists():
        lut_dir = d / "work" / "luts"
        lut_dir.mkdir(parents=True, exist_ok=True)
        lut_name = f"{_sha(str(lut))}.cube"
        shutil.copy2(lut, lut_dir / lut_name)  # chạy ffmpeg trong lut_dir để tránh lỗi dấu ':' của ổ đĩa trong filter
        if item.lut_strength >= 0.999:
            vf = f"lut3d=file={lut_name}"
        else:
            vf = (f"split[a][b];[b]lut3d=file={lut_name}[c];"
                  f"[a][c]blend=all_mode=normal:all_opacity={item.lut_strength:.3f}")
        if is_image:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-frames:v", "1", str(out)]
        else:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{item.trim_start:.3f}", "-i", str(src),
                   "-t", f"{span:.3f}", "-vf", vf, "-c:v", "libx264", "-crf", "16", "-preset", "fast",
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(out)]
        r = subprocess.run(cmd, cwd=lut_dir, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not out.exists():
            out.unlink(missing_ok=True)
            raise VAError(f"Áp LUT lỗi cho item {item.id}: {r.stderr.strip()[-800:]}")
    if not is_image:
        item.trim_start = 0  # bản sao đã bắt đầu đúng từ điểm trim
    return f"media/{out.name}"


def _apply_chroma_key(item: TimelineItem, src: Path, d: Path, max_w: int, max_h: int) -> str:
    """Tách phông xanh thành kênh alpha: video -> WebM VP9 có alpha, ảnh -> PNG. Thu nhỏ về khung timeline cho nhanh."""
    ck = item.chroma_key
    assert ck is not None
    is_image = item.type == "image"
    span = item.duration * item.playback_rate + 0.5
    key = _sha(f"{src}|{src.stat().st_mtime}|{ck.model_dump_json()}|{item.trim_start}|{span}|{max_w}x{max_h}", 12)
    media = d / "public" / "media"
    media.mkdir(parents=True, exist_ok=True)
    out = media / f"{key}-key{'.png' if is_image else '.webm'}"
    if not out.exists():
        color = "0x" + ck.color.lstrip("#").upper()
        vf = (f"scale=w={max_w}:h={max_h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
              f"chromakey={color}:{ck.similarity:.3f}:{ck.blend:.3f},format=yuva420p")
        if is_image:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf.replace("yuva420p", "rgba"),
                   "-frames:v", "1", str(out)]
        else:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{item.trim_start:.3f}", "-i", str(src),
                   "-t", f"{span:.3f}", "-vf", vf, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0",
                   "-crf", "30", "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", "-auto-alt-ref", "0",
                   "-c:a", "libopus", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not out.exists():
            out.unlink(missing_ok=True)
            raise VAError(f"Tách phông xanh lỗi cho item {item.id}: {r.stderr.strip()[-800:]}")
    if not is_image:
        item.trim_start = 0
        item.transparent = True
    item.chroma_key = None
    return f"media/{out.name}"


def _apply_matte(item: TimelineItem, src: Path, d: Path, tl: Timeline) -> str:
    """Bản sao chỉ còn chủ thể (nền trong suốt). Có cache: tách lại chỉ khi nguồn/đoạn/vùng đổi."""
    from .matte import subject_matte
    assert item.matte is not None
    is_image = item.type == "image"
    span = item.duration * item.playback_rate + 0.5
    box = item.matte.box
    box_t = (box.x, box.y, box.w, box.h) if box else None
    key = _sha(f"{src}|{src.stat().st_mtime}|{item.trim_start}|{span}|{box_t}|{tl.width}x{tl.height}@{tl.fps}", 12)
    out = d / "public" / "media" / f"{key}-matte{'.png' if is_image else '.webm'}"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        subject_matte(src, out, is_image=is_image, trim=item.trim_start, span=span, fps=tl.fps,
                      speed=item.playback_rate, max_w=tl.width, max_h=tl.height, box_frac=box_t)
    if not is_image:
        item.trim_start = 0
        item.playback_rate = 1  # bản tách đã ở đúng tốc độ khung hình đầu ra
        item.transparent = True
    item.matte = None
    return f"media/{out.name}"


def stage(job_id: str) -> Path:
    """Chuẩn bị media vào public/ và ghi work/props.json để Remotion đọc."""
    d = job_dir(job_id)
    tl: Timeline = validate_file("timeline", d / "timeline.json")  # type: ignore[assignment]
    public = d / "public"
    errors: list[str] = []
    fonts: dict[str, str] = {}
    for track in tl.tracks:
        for item in track.items:
            try:
                if item.src and not item.src.startswith(("http://", "https://")):
                    src = resolve_source(item.src, d)
                    if item.chroma_key:
                        item.src = _apply_chroma_key(item, src, d, tl.width, tl.height)
                    elif item.matte:
                        if item.lut:  # áp LUT trước để màu chủ thể khớp clip gốc bên dưới
                            src = public / _apply_lut(item, src, resolve_source(item.lut, d), d)
                        item.src = _apply_matte(item, src, d, tl)
                    elif item.lut:
                        item.src = _apply_lut(item, src, resolve_source(item.lut, d), d)
                    else:
                        item.src = _stage_copy(src, public)
                    item.lut = None
                # font riêng: style.font_file (text) hoặc props.font_file (template) -> font_family đã nạp
                holder = item.props if item.type == "component" else item.style
                font_file = holder.pop("font_file", None)
                if font_file:
                    fp = resolve_source(str(font_file), d)
                    family = f"va-{_sha(str(fp), 8)}"
                    fonts[family] = _stage_copy(fp, public)
                    holder["font_family"] = f'"{family}", "Segoe UI", Arial, sans-serif'
            except VAError as e:
                errors.append(f"{item.id}: {e}")
    if errors:
        raise VAError("Lỗi chuẩn bị media:\n  " + "\n  ".join(errors))
    props = d / "work" / "props.json"
    write_json_atomic(props, {"timeline": tl.model_dump(mode="json"),
                              "fonts": [{"family": k, "src": v} for k, v in fonts.items()]})
    return props


def render(job_id: str, agent: str, preview: bool = False) -> Path:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    props = stage(job_id)
    out = d / "renders" / ("preview.mp4" if preview else "final.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [_npx(), "remotion", "render", "src/index.ts", COMPOSITION, str(out),
           f"--props={props}", f"--public-dir={d / 'public'}", "--codec=h264", "--log=error"]
    if preview:
        cmd += ["--scale=0.5", "--crf=28"]
    log_event(job_id, agent, "tool.render.start", preview=preview)
    r = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not out.exists():
        log_event(job_id, agent, "tool.render.failed", preview=preview)
        tail = (r.stderr or r.stdout).strip()[-2000:]
        raise VAError(f"Render lỗi (mã {r.returncode}):\n{tail}")
    log_event(job_id, agent, "tool.render.done", preview=preview, output=str(out))
    return out


def studio_command(job_id: str) -> list[str]:
    d = job_dir(job_id)
    props = stage(job_id)
    return [_npx(), "remotion", "studio", "src/index.ts", f"--props={props}", f"--public-dir={d / 'public'}"]
