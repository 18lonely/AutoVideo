"""Tách chủ thể (xe, người, sản phẩm) khỏi nền theo từng khung hình bằng rembg (chạy CPU).
Model: isnet-general-use (mọi chủ thể) hoặc u2net_human_seg (chỉ người: không lẫn đồ vật đặt trước người).

Dùng cho hiệu ứng "chữ nằm sau chủ thể": đặt clip gốc ở track dưới, chữ ở giữa, bản đã tách chủ thể ở track trên.

Chủ thể bị khung hình cắt mất một phần (ví dụ xe tràn ra mép) thì model dễ bỏ sót mui/đuôi. Vì vậy chạy 2 lượt:
lượt 1 tách nhanh vài khung để tìm vùng chứa chủ thể, lượt 2 cắt vùng đó (nới rộng) rồi tách từng khung.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .util import VAError

MODELS = {"auto": "isnet-general-use", "person": "u2net_human_seg"}
_sessions: dict[str, object] = {}


def _get_session(subject: str = "auto"):
    model = MODELS[subject]
    if model not in _sessions:
        try:
            from rembg import new_session
        except ImportError as e:
            raise VAError("Chưa cài rembg: uv add \"rembg[cpu]\"") from e
        _sessions[model] = new_session(model)
    return _sessions[model]


def _mask(im, subject: str = "auto"):
    from rembg import remove
    return remove(im, session=_get_session(subject), only_mask=True)


def _hex(c: str) -> tuple[float, float, float]:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def glow_layer(mask, t: float, colors: list[str], width: float, blur: float, speed: float, intensity: float):
    """Viền phát sáng bám theo dáng chủ thể (ảnh RGBA cùng cỡ mask). Màu gradient trải vòng quanh tâm chủ thể và
    xoay theo thời gian `t` (`speed` vòng/giây), thêm một đoạn sáng hơn chạy dọc viền, nên nhìn như ánh sáng chạy.
    Cạnh dưới chủ thể (chỗ bị bàn hoặc mép khung che) không có viền."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = np.asarray(mask, dtype=np.float32) / 255.0
    if a.max() < 0.1:
        return Image.new("RGBA", mask.size, (0, 0, 0, 0))
    grown = np.clip(np.asarray(mask.filter(ImageFilter.GaussianBlur(width)), np.float32) / 255.0 * 4, 0, 1)
    ring = np.clip(grown - a, 0, 1)
    # Bỏ viền ở cạnh dưới chủ thể: đó thường là chỗ bị bàn/đồ vật/khung hình che, không phải dáng thật
    d = max(1, int(width * 3))
    above = np.zeros_like(a)
    above[d:] = a[:-d]
    ring = ring * (1 - np.clip(above * 2, 0, 1))
    ring_im = Image.fromarray((ring * 255).astype(np.uint8))
    halo = np.asarray(ring_im.filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255.0
    alpha = np.clip(ring + halo * 1.8, 0, 1)
    h, w = a.shape
    ys, xs = np.nonzero(a > 0.5)
    cy, cx = (ys.mean(), xs.mean()) if len(ys) else (h / 2, w / 2)
    yy, xx = np.mgrid[0:h, 0:w]
    ang = (np.arctan2(yy - cy, xx - cx) / (2 * np.pi)) % 1.0
    u = (ang + t * speed) % 1.0
    pal = np.array([_hex(c) for c in colors], np.float32)
    pos = u * len(pal)
    i0 = np.floor(pos).astype(int) % len(pal)
    f = (pos - np.floor(pos))[..., None]
    rgb = pal[i0] * (1 - f) + pal[(i0 + 1) % len(pal)] * f
    sweep = 0.5 + 0.5 * np.cos(2 * np.pi * ((ang - t * speed * 2) % 1.0))
    alpha = alpha * (0.55 + 0.45 * sweep) * intensity
    out = np.dstack([rgb, np.clip(alpha, 0, 1) * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _auto_box(frames: list[Path], margin: float = 0.2, subject: str = "auto") -> tuple[int, int, int, int]:
    """Hợp vùng chứa chủ thể trên vài khung mẫu, nới thêm `margin` mỗi phía."""
    from PIL import Image
    boxes = []
    sample = [frames[0], frames[len(frames) // 2], frames[-1]] if len(frames) > 2 else frames
    for f in sample:
        im = Image.open(f).convert("RGB")
        bb = _mask(im, subject).point(lambda v: 255 if v > 64 else 0).getbbox()
        if bb:
            boxes.append(bb)
    w, h = Image.open(frames[0]).size
    if not boxes:
        return (0, 0, w, h)
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    mx, my = (x1 - x0) * margin, (y1 - y0) * margin
    return (max(0, int(x0 - mx)), max(0, int(y0 - my)), min(w, int(x1 + mx)), min(h, int(y1 + my)))


def _matte_frame(src: Path, dst: Path, box: tuple[int, int, int, int], subject: str = "auto",
                 glow: dict | None = None, t: float = 0.0) -> None:
    from PIL import Image
    im = Image.open(src).convert("RGB")
    mask = Image.new("L", im.size, 0)
    mask.paste(_mask(im.crop(box), subject), box[:2])
    rgba = im.convert("RGBA")
    rgba.putalpha(mask)
    if glow:
        rgba = Image.alpha_composite(glow_layer(mask, t, **glow), rgba)
    rgba.save(dst)


def subject_matte(src: Path, out: Path, *, is_image: bool, trim: float, span: float, fps: int, speed: float,
                  max_w: int, max_h: int, box_frac: tuple[float, float, float, float] | None,
                  subject: str = "auto", glow: dict | None = None) -> None:
    """Ghi `out` (.png cho ảnh, .webm VP9 alpha cho video) chỉ giữ chủ thể, nền trong suốt.
    Video: lấy `span` giây nguồn với `fps*speed` khung/giây rồi ghép ở `fps` → đã tính sẵn tốc độ phát."""
    work = out.parent / f".{out.stem}_frames"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        scale = f"scale=w={max_w}:h={max_h}:force_original_aspect_ratio=decrease:force_divisible_by=2"
        args = ["ffmpeg", "-y", "-loglevel", "error"]
        args += ["-i", str(src), "-frames:v", "1"] if is_image else \
            ["-ss", f"{trim:.3f}", "-i", str(src), "-t", f"{span:.3f}", "-r", f"{fps * speed:.4f}"]
        r = subprocess.run(args + ["-vf", scale, str(work / "in_%05d.png")], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        frames = sorted(work.glob("in_*.png"))
        if r.returncode != 0 or not frames:
            raise VAError(f"Không trích được khung hình để tách chủ thể: {r.stderr.strip()[-500:]}")
        from PIL import Image
        w, h = Image.open(frames[0]).size
        if box_frac:
            x, y, bw, bh = box_frac
            box = (max(0, int(x * w)), max(0, int(y * h)), min(w, int((x + bw) * w)), min(h, int((y + bh) * h)))
        else:
            box = _auto_box(frames, subject=subject)
        for i, f in enumerate(frames):
            _matte_frame(f, work / f.name.replace("in_", "a_"), box, subject, glow, t=i / fps)
        if is_image:
            shutil.copy2(work / "a_00001.png", out)
            return
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i",
                            str(work / "a_%05d.png"), "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0",
                            "-crf", "28", "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1",
                            "-auto-alt-ref", "0", str(out)], capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        if r.returncode != 0 or not out.exists():
            out.unlink(missing_ok=True)
            raise VAError(f"Ghép video chủ thể lỗi: {r.stderr.strip()[-500:]}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
