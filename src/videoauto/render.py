"""Render timeline.json bằng Remotion.

Mỗi job là một project tự chứa: media được chép vào jobs/<id>/public/media/, nên có thể mở lại
bằng Remotion Studio (`va studio <job>`) để xem timeline bất cứ lúc nào.

Trước khi render, `stage()`:
  - đổi `asset:<id>` thành file thật trong kho (qua catalog),
  - chép media vào public/media/ (file gốc trong kho không bao giờ bị sửa),
  - áp LUT màu bằng ffmpeg lên bản sao (chỉ đoạn được dùng),
  - nạp font riêng (`style.font_file`) cho chữ,
  - lọc ồn (`denoise`) trên bản sao, tính đường âm lượng cho nhạc tự nhỏ khi có giọng (`duck`).
Sau khi render, độ lớn tiếng được chuẩn hoá về `[render] loudness_target` (mặc định -14 LUFS, chuẩn mạng xã hội).
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

from filelock import FileLock  # đi kèm huggingface-hub (faster-whisper)

from . import timeline as _timeline
from .config import ROOT
from .jobs import check_agent_id, job_dir, log_event, require_lock
from .schemas import Timeline, TimelineItem, Track, validate_file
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


def transition_tails(track: Track) -> dict[str, float]:
    """Số giây hình của mỗi clip phải chạy tiếp sau khi hết clip, để chuyển cảnh sang clip sau.
    Cùng cách tính với planTransitions trong remotion/src/motion.ts."""
    clips = [i for i in track.items if i.type in ("video", "image", "color", "component")]
    out: dict[str, float] = {}
    for b in clips:
        prev = [a for a in clips if a.start < b.start and a.start + a.duration >= b.start - 0.05] if b.transition else []
        if prev and b.transition:
            a = max(prev, key=lambda i: i.start)
            out[a.id] = max(0.0, b.start + min(b.transition.duration, b.duration) - a.start - a.duration)
    return out


@lru_cache(maxsize=1024)
def _measure(path: str, mtime: int, is_image: bool) -> dict[str, Any] | None:
    if is_image:
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            w, h = ImageOps.exif_transpose(im).size
        return {"width": w, "height": h, "duration": None}
    from .media import probe
    info = probe(path)
    v = info["video"]
    if not v:
        return None
    w, h = (v["height"], v["width"]) if v["rotation"] % 180 else (v["width"], v["height"])
    return {"width": w, "height": h, "duration": info["duration"]}


def _apply_lut(item: TimelineItem, src: Path, lut: Path, d: Path, tail: float = 0) -> str:
    """Áp LUT lên bản sao (chỉ đoạn video được dùng). Trả về đường dẫn trong public/."""
    is_image = item.type == "image"
    span = (item.duration + tail) * item.playback_rate + 0.5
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


def _apply_chroma_key(item: TimelineItem, src: Path, d: Path, max_w: int, max_h: int, tail: float = 0) -> str:
    """Tách phông xanh thành kênh alpha: video -> WebM VP9 có alpha, ảnh -> PNG. Thu nhỏ về khung timeline cho nhanh."""
    ck = item.chroma_key
    assert ck is not None
    is_image = item.type == "image"
    span = (item.duration + tail) * item.playback_rate + 0.5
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


def _apply_matte(item: TimelineItem, src: Path, d: Path, tl: Timeline, tail: float = 0) -> str:
    """Bản sao chỉ còn chủ thể (nền trong suốt). Có cache: tách lại chỉ khi nguồn/đoạn/vùng đổi."""
    from .matte import area_matte, subject_matte
    assert item.matte is not None
    is_image = item.type == "image"
    span = (item.duration + tail) * item.playback_rate + 0.5
    box = item.matte.box
    box_t = (box.x, box.y, box.w, box.h) if box else None
    glow = item.matte.glow.model_dump() if item.matte.glow else None
    subject = item.matte.subject
    areas = [a.model_dump() for a in item.matte.areas]
    key = _sha(f"{src}|{src.stat().st_mtime}|{item.trim_start}|{span}|{box_t}|{tl.width}x{tl.height}@{tl.fps}"
               + (f"|{subject}|{glow}" if subject != "auto" or glow else "")
               + (f"|v3|{areas}" if areas else ""), 12)
    out = d / "public" / "media" / f"{key}-matte{'.png' if is_image else '.webm'}"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists() and areas:
        area_matte(src, out, areas, 2 * max(tl.width, tl.height))
    elif not out.exists():
        subject_matte(src, out, is_image=is_image, trim=item.trim_start, span=span, fps=tl.fps,
                      speed=item.playback_rate, max_w=tl.width, max_h=tl.height, box_frac=box_t,
                      subject=subject, glow=glow)
    if not is_image:
        item.trim_start = 0
        item.playback_rate = 1  # bản tách đã ở đúng tốc độ khung hình đầu ra
        item.transparent = True
    item.matte = None
    return f"media/{out.name}"


def stage(job_id: str) -> Path:
    """Chuẩn bị media vào public/ và ghi work/props.json để Remotion đọc.

    Khoá file: Studio đang mở tự stage khi timeline đổi, có thể trùng lúc agent render; không để hai bên cùng ghi media."""
    d = job_dir(job_id)
    (d / "work").mkdir(exist_ok=True)
    with FileLock(d / "work" / ".stage.lock"):
        return _stage(d)


def _stage(d: Path) -> Path:
    tl: Timeline = validate_file("timeline", d / "timeline.json")  # type: ignore[assignment]
    public = d / "public"
    errors: list[str] = []
    fonts: dict[str, str] = {}
    from .audio import denoise, duck_points, voices
    music = [i for t in tl.tracks for i in t.items if i.duck]
    speech = [s for _, _, spans in voices(tl, d) for s in spans] if music else []
    volume_points = {i.id: duck_points(i, i.duck, speech) for i in music if i.duck}
    sizes: dict[str, dict[str, Any]] = {}
    for track in tl.tracks:
        tails = transition_tails(track)
        for item in track.items:
            tail = tails.get(item.id, 0)
            try:
                if item.src and not item.src.startswith(("http://", "https://")):
                    src = resolve_source(item.src, d)
                    if item.denoise:
                        src = denoise(src, item.denoise, public.resolve() / "media", d / "work" / "transcribe")
                    if item.chroma_key:
                        item.src = _apply_chroma_key(item, src, d, tl.width, tl.height, tail)
                    elif item.matte:
                        if item.lut:  # áp LUT trước để màu chủ thể khớp clip gốc bên dưới
                            src = public / _apply_lut(item, src, resolve_source(item.lut, d), d, tail)
                        item.src = _apply_matte(item, src, d, tl, tail)
                    elif item.lut:
                        item.src = _apply_lut(item, src, resolve_source(item.lut, d), d, tail)
                    else:
                        item.src = _stage_copy(src, public)
                    item.lut = None
                    if item.type in ("video", "image"):
                        ready = public / item.src
                        size = _measure(str(ready), ready.stat().st_mtime_ns, item.type == "image")
                        if size:
                            sizes[item.id] = size
                # font riêng: style.font_file (text) hoặc props.font_file (template) -> font_family đã nạp
                holder = item.props if item.type == "component" else item.style
                for key in [k for k in holder if k == "font_file" or k.endswith("_font")]:
                    font_file = holder.pop(key)
                    if font_file:
                        fp = resolve_source(str(font_file), d)
                        family = f"va-{_sha(str(fp), 8)}"
                        fonts[family] = _stage_copy(fp, public)
                        holder["font_family" if key == "font_file" else key] = f'"{family}", "Segoe UI", Arial, sans-serif'
            except VAError as e:
                errors.append(f"{item.id}: {e}")
    if errors:
        raise VAError("Lỗi chuẩn bị media:\n  " + "\n  ".join(errors))
    data = tl.model_dump(mode="json")
    for t in data["tracks"]:
        for i in t["items"]:
            if i["id"] in sizes:
                i["source"] = sizes[i["id"]]
            if volume_points.get(i["id"]):
                i["volume_points"] = volume_points[i["id"]]
    props = d / "work" / "props.json"
    write_json_atomic(props, {"timeline": data,
                              "fonts": [{"family": k, "src": v} for k, v in fonts.items()]})
    return props


def gl_args(tl: Timeline) -> list[str]:
    """Cảnh chữ 3D (three.js) vẽ bằng GPU: nhanh gần gấp ba. Timeline khác giữ nguyên cách render cũ."""
    return ["--gl=angle"] if any(i.component == "SceneText" for t in tl.tracks for i in t.items) else []


def render(job_id: str, agent: str, preview: bool = False) -> Path:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    _timeline.snapshot(job_id, "render")
    from .proxy import prepare
    tl: Timeline = validate_file("timeline", d / "timeline.json")  # type: ignore[assignment]
    props, public = prepare(d, tl, stage(job_id), preview)
    out = d / "renders" / ("preview.mp4" if preview else "final.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [_npx(), "remotion", "render", "src/index.ts", COMPOSITION, str(out),
           f"--props={props}", f"--public-dir={public}", "--codec=h264", "--log=error", *gl_args(tl)]
    if preview:
        cmd += ["--scale=0.5", "--crf=28"]
    log_event(job_id, agent, "tool.render.start", preview=preview)
    r = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not out.exists():
        log_event(job_id, agent, "tool.render.failed", preview=preview)
        tail = (r.stderr or r.stdout).strip()[-2000:]
        raise VAError(f"Render lỗi (mã {r.returncode}):\n{tail}")
    from .config import settings
    from .media import normalize_loudness
    target = settings().raw.get("render", {}).get("loudness_target", -14)
    norm = normalize_loudness(out, float(target)) if target else None
    log_event(job_id, agent, "tool.render.done", preview=preview, output=str(out), loudness=norm)
    return out


def studio(job_id: str) -> None:
    """Mở Remotion Studio và nạp lại mỗi khi timeline.json đổi (Studio tự đọc lại props.json khi file này đổi)."""
    d = job_dir(job_id)
    tl_path = d / "timeline.json"
    seen = tl_path.stat().st_mtime_ns if tl_path.exists() else 0
    cmd = _studio_command(d, stage(job_id))
    shown = _timeline.load(d)
    _timeline.snapshot(job_id, "mở studio")
    proc = subprocess.Popen(cmd, cwd=REMOTION_DIR)
    try:
        while proc.poll() is None:
            time.sleep(0.5)
            try:
                mtime = tl_path.stat().st_mtime_ns
                if mtime == seen:
                    continue
                seen = mtime
                stage(job_id)
                current = _timeline.load(d)
                _timeline.snapshot(job_id, "sửa trực tiếp file")
            except (VAError, OSError) as e:  # file đang ghi dở hoặc sai schema: giữ bản cũ, chờ lần ghi sau
                print(f"Timeline chưa nạp được: {e}", file=sys.stderr, flush=True)
                continue
            for line in _timeline.diff(shown, current):
                print(f"  {line}", file=sys.stderr, flush=True)
            shown = current
    except KeyboardInterrupt:
        proc.wait()


def _studio_command(d: Path, props: Path) -> list[str]:
    return [_npx(), "remotion", "studio", "src/index.ts", f"--props={props}", f"--public-dir={d / 'public'}"]
