"""Catalog tài nguyên: quét kho tại chỗ (CHỈ ĐỌC), phân tích, tạo thumbnail, lưu SQLite + tìm kiếm toàn văn.

Dữ liệu sinh ra nằm trong <asset_root>/_catalog/:
  catalog.sqlite   bảng assets, folders (nhãn theo thư mục), assets_fts (tìm kiếm)
  thumbs/          thumbnail JPG
  sheets/          bảng ảnh xem nhanh để agent gắn nhãn
Không file nào trong kho bị sửa, di chuyển hay xoá.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from .config import settings
from .util import VAError, now_iso

KINDS: dict[str, set[str]] = {
    "image": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".bmp", ".tif", ".tiff"},
    "video": {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"},
    "audio": {".wav", ".mp3", ".aac", ".m4a", ".ogg", ".flac", ".aif", ".aiff"},
    "font": {".ttf", ".otf", ".woff", ".woff2", ".ttc"},
    "lut": {".cube", ".3dl"},
}
SKIP_REASONS = {
    "archive": {".zip", ".rar", ".7z"},
    "document": {".txt", ".pdf", ".md", ".html", ".htm", ".xmp", ".json", ".doc", ".docx"},
}
_VI_LOWER = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
VI_CHARS = _VI_LOWER + _VI_LOWER.upper()
THUMB_SIZE = 320
SHORT_MEDIA_SEC = 60  # chỉ phân tích sâu (độ sáng, đỉnh âm) cho media ngắn

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets(
  id TEXT PRIMARY KEY, root TEXT NOT NULL, rel_path TEXT NOT NULL, folder TEXT NOT NULL, name TEXT NOT NULL,
  ext TEXT, kind TEXT NOT NULL, size INTEGER, mtime REAL,
  duration REAL, width INTEGER, height INTEGER, fps REAL, codec TEXT,
  has_alpha INTEGER, animated INTEGER, has_audio INTEGER, orientation TEXT,
  peak_time REAL, mean_luma REAL, dark_ratio REAL, green_ratio REAL,
  font_family TEXT, font_style TEXT, font_vi INTEGER,
  thumb TEXT, analysis_error TEXT, scanned_at TEXT, present INTEGER DEFAULT 1,
  tags TEXT DEFAULT '', description TEXT DEFAULT '', tagged_by TEXT, tagged_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_assets_kind ON assets(kind);
CREATE INDEX IF NOT EXISTS ix_assets_folder ON assets(root, folder);
CREATE TABLE IF NOT EXISTS folders(
  root TEXT NOT NULL, folder TEXT NOT NULL, category TEXT DEFAULT '', tags TEXT DEFAULT '',
  description TEXT DEFAULT '', use_cases TEXT DEFAULT '', avoid TEXT DEFAULT '',
  tagged_by TEXT, tagged_at TEXT, PRIMARY KEY(root, folder)
);
CREATE VIRTUAL TABLE IF NOT EXISTS assets_fts USING fts5(id UNINDEXED, text, tokenize='unicode61');
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


# ---------------------------------------------------------------- paths / db

def catalog_dir() -> Path:
    return settings().asset_root / "_catalog"


def roots() -> list[tuple[str, Path]]:
    s = settings()
    out = [("new", s.asset_root)] + [(f"legacy{i}", p) for i, p in enumerate(s.legacy_asset_roots)]
    return [(k, p) for k, p in out if p.exists()]


def root_path(key: str) -> Path:
    for k, p in roots():
        if k == key:
            return p
    raise VAError(f"Không có kho '{key}'. Có: {', '.join(k for k, _ in roots())}")


def connect() -> sqlite3.Connection:
    d = catalog_dir()
    d.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(d / "catalog.sqlite", timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.executescript(SCHEMA)
    return conn


def norm(text: str) -> str:
    """Chuẩn hoá để tìm kiếm: bỏ dấu tiếng Việt, chữ thường, tách ký tự đặc biệt."""
    t = text.replace("đ", "d").replace("Đ", "D")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return "".join(ch if ch.isalnum() else " " for ch in t)


def asset_id(root_key: str, rel: str) -> str:
    return hashlib.sha1(f"{root_key}:{rel}".encode("utf-8")).hexdigest()[:12]


def abs_path(row: sqlite3.Row | dict) -> Path:
    return root_path(row["root"]) / Path(row["rel_path"])


def thumb_path(aid: str) -> Path:
    return catalog_dir() / "thumbs" / aid[:2] / f"{aid}.jpg"


@contextmanager
def scan_lock() -> Iterator[None]:
    p = catalog_dir() / ".scan.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and time.time() - p.stat().st_mtime > 3 * 3600:
        p.unlink(missing_ok=True)
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise VAError("Một agent khác đang quét kho (_catalog/.scan.lock). Đợi xong rồi chạy lại.") from None
    os.write(fd, f"{os.getpid()} {now_iso()}".encode())
    os.close(fd)
    try:
        yield
    finally:
        p.unlink(missing_ok=True)


# ---------------------------------------------------------------- walk

def kind_of(ext: str) -> str | None:
    for k, exts in KINDS.items():
        if ext in exts:
            return k
    return None


def walk() -> tuple[list[tuple[str, Path, Path]], dict[str, int]]:
    s = settings()
    ignore_dirs = set(s.ignore_dirs) | {"_catalog"}
    ignore_ext = set(s.ignore_extensions)
    files: list[tuple[str, Path, Path]] = []
    skipped: dict[str, int] = {}
    for key, root in roots():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ignore_dirs and not d.endswith(".drfx")]
            for fn in filenames:
                if fn.startswith("._") or fn.lower() == ".ds_store":
                    skipped["macos_junk"] = skipped.get("macos_junk", 0) + 1
                    continue
                ext = os.path.splitext(fn)[1].lower()
                if ext in ignore_ext:
                    skipped["davinci"] = skipped.get("davinci", 0) + 1
                    continue
                if kind_of(ext) is None:
                    reason = next((r for r, exts in SKIP_REASONS.items() if ext in exts), "other")
                    skipped[reason] = skipped.get(reason, 0) + 1
                    continue
                files.append((key, root, Path(dirpath) / fn))
    return files, skipped


# ---------------------------------------------------------------- analysis

def _ffmpeg(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args], capture_output=True,
                          timeout=timeout)


def _orientation(w: int | None, h: int | None) -> str | None:
    if not w or not h:
        return None
    r = w / h
    return "horizontal" if r > 1.1 else ("vertical" if r < 0.9 else "square")


def _checker(size: tuple[int, int]):
    from PIL import Image, ImageDraw
    bg = Image.new("RGB", size, (200, 200, 200))
    d = ImageDraw.Draw(bg)
    step = 16
    for y in range(0, size[1], step):
        for x in range((y // step % 2) * step, size[0], step * 2):
            d.rectangle([x, y, x + step - 1, y + step - 1], fill=(235, 235, 235))
    return bg


def _save_thumb(im, aid: str) -> str:
    """im: ảnh PIL (có thể có alpha). Lưu JPG, nền ca-rô cho vùng trong suốt."""
    im = im.convert("RGBA")
    im.thumbnail((THUMB_SIZE, THUMB_SIZE))
    bg = _checker(im.size)
    bg.paste(im, (0, 0), im)
    out = thumb_path(aid)
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out, "JPEG", quality=80)
    return out.relative_to(catalog_dir()).as_posix()


def _thumb_from_video(path: Path, at: float, aid: str, alpha: bool) -> str | None:
    from PIL import Image
    import io
    args = ["-ss", f"{max(at, 0):.3f}", "-i", str(path), "-frames:v", "1", "-vf", f"scale={THUMB_SIZE}:-2"]
    args += (["-c:v", "png", "-pix_fmt", "rgba"] if alpha else ["-c:v", "png"]) + ["-f", "image2pipe", "-"]
    r = _ffmpeg(args, timeout=60)
    if r.returncode != 0 or not r.stdout:
        return None
    return _save_thumb(Image.open(io.BytesIO(r.stdout)), aid)


def _analyze_image(path: Path, rec: dict[str, Any]) -> None:
    from PIL import Image
    try:
        with Image.open(path) as im:
            im.draft("RGB", (THUMB_SIZE * 2, THUMB_SIZE * 2))
            rec["width"], rec["height"] = im.size
            rec["animated"] = int(getattr(im, "n_frames", 1) > 1)
            alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
            if alpha:
                a = im.convert("RGBA").getchannel("A")
                alpha = a.getextrema()[0] < 250
            rec["has_alpha"] = int(bool(alpha))
            if not alpha:
                # ảnh nền đen (khói, lửa, ánh sáng) -> dùng blend screen; ảnh nhiều xanh lá -> phông xanh
                small = im.convert("RGB").resize((32, 18))
                px = list(small.get_flattened_data())
                rec["dark_ratio"] = round(sum(1 for r_, g_, b_ in px if 0.299 * r_ + 0.587 * g_ + 0.114 * b_ < 24)
                                          / len(px), 3)
                rec["green_ratio"] = round(sum(1 for r_, g_, b_ in px if g_ > 90 and g_ > 1.35 * r_ and g_ > 1.35 * b_)
                                           / len(px), 3)
            rec["thumb"] = _save_thumb(im, rec["id"])
    except Exception:
        # Pillow không đọc được (định dạng lạ): thử ffmpeg
        from .media import probe
        info = probe(path)
        v = info.get("video") or {}
        rec["width"], rec["height"] = v.get("width"), v.get("height")
        rec["has_alpha"] = int(bool(v.get("has_alpha")))
        rec["thumb"] = _thumb_from_video(path, 0, rec["id"], bool(v.get("has_alpha")))
    rec["orientation"] = _orientation(rec.get("width"), rec.get("height"))


def _frame_stats(path: Path, duration: float) -> dict[str, float]:
    """Độ sáng theo thời gian (32x18): đỉnh sáng, tỉ lệ điểm tối (nền đen), tỉ lệ xanh lá (phông xanh).
    Clip ngắn (< 3 giây, ví dụ film burn) lấy 12 khung/giây để không trượt khoảnh khắc sáng nhất."""
    rate = 12 if duration < 3 else 4
    r = _ffmpeg(["-i", str(path), "-vf", f"fps={rate},scale=32:18:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24",
                 "-"], timeout=180)
    data = r.stdout
    px = 32 * 18
    frame_bytes = px * 3
    n = len(data) // frame_bytes
    if n == 0:
        return {}
    lumas, dark, green = [], 0, 0
    for i in range(n):
        chunk = data[i * frame_bytes:(i + 1) * frame_bytes]
        total = 0.0
        for j in range(0, frame_bytes, 3):
            r_, g_, b_ = chunk[j], chunk[j + 1], chunk[j + 2]
            y = 0.299 * r_ + 0.587 * g_ + 0.114 * b_
            total += y
            if y < 24:
                dark += 1
            if g_ > 90 and g_ > 1.35 * r_ and g_ > 1.35 * b_:
                green += 1
        lumas.append(total / px)
    peak = max(range(n), key=lambda k: lumas[k])
    return {"peak_time": round(peak / rate, 2), "mean_luma": round(sum(lumas) / n, 1),
            "dark_ratio": round(dark / (n * px), 3), "green_ratio": round(green / (n * px), 3)}


def _analyze_video(path: Path, rec: dict[str, Any]) -> None:
    from .media import probe
    info = probe(path)
    v = info.get("video") or {}
    rec.update(duration=info.get("duration"), width=v.get("width"), height=v.get("height"), fps=v.get("fps"),
               codec=v.get("codec"), has_alpha=int(bool(v.get("has_alpha"))), has_audio=int(info.get("audio") is not None))
    rec["orientation"] = _orientation(rec["width"], rec["height"])
    dur = rec["duration"] or 0
    at = dur / 2
    if 0 < dur <= SHORT_MEDIA_SEC and not rec["has_alpha"]:
        stats = _frame_stats(path, dur)
        rec.update(stats)
        if stats.get("dark_ratio", 0) > 0.35:
            at = stats["peak_time"]  # light leak / overlay nền đen: lấy khung sáng nhất
    rec["thumb"] = _thumb_from_video(path, min(at, max(dur - 0.05, 0)), rec["id"], bool(rec["has_alpha"]))


def _analyze_audio(path: Path, rec: dict[str, Any]) -> None:
    from .media import probe
    import array
    info = probe(path)
    rec["duration"] = info.get("duration")
    a = info.get("audio") or {}
    rec["codec"] = a.get("codec")
    rec["has_audio"] = 1
    dur = rec["duration"] or 0
    if 0 < dur <= SHORT_MEDIA_SEC:
        r = _ffmpeg(["-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], timeout=120)
        samples = array.array("h")
        samples.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
        win = 160  # 20 ms
        best, best_i = -1.0, 0
        for i in range(0, max(len(samples) - win, 1), win):
            seg = samples[i:i + win]
            e = sum(x * x for x in seg) / max(len(seg), 1)
            if e > best:
                best, best_i = e, i
        rec["peak_time"] = round(best_i / 8000, 2)
    out = thumb_path(rec["id"])
    out.parent.mkdir(parents=True, exist_ok=True)
    r = _ffmpeg(["-i", str(path), "-filter_complex", "showwavespic=s=320x80:colors=0x2a9d8f", "-frames:v", "1",
                 "-y", str(out)], timeout=120)
    if r.returncode == 0 and out.exists():
        rec["thumb"] = out.relative_to(catalog_dir()).as_posix()


def _analyze_font(path: Path, rec: dict[str, Any]) -> None:
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont
    with TTFont(path, lazy=True, fontNumber=0) as f:
        names = f["name"]
        fam = names.getDebugName(16) or names.getDebugName(1) or path.stem
        sty = names.getDebugName(17) or names.getDebugName(2) or ""
        cmap = f.getBestCmap() or {}
    rec["font_family"], rec["font_style"] = fam, sty
    rec["font_vi"] = int(all(ord(c) in cmap for c in VI_CHARS))
    try:
        font = ImageFont.truetype(str(path), 40)
        im = Image.new("RGB", (THUMB_SIZE * 2, 120), "white")
        d = ImageDraw.Draw(im)
        d.text((10, 8), "Việt Nam 2026", font=font, fill="black")
        d.text((10, 62), "ABC xyz đẹp!", font=font, fill="black")
        rec["thumb"] = _save_thumb(im, rec["id"])
    except Exception:
        pass


ANALYZERS: dict[str, Callable[[Path, dict[str, Any]], None]] = {
    "image": _analyze_image, "video": _analyze_video, "audio": _analyze_audio, "font": _analyze_font,
    "lut": lambda p, r: None,
}


def analyze(root_key: str, root: Path, path: Path) -> dict[str, Any]:
    rel = path.relative_to(root).as_posix()
    st = path.stat()
    ext = path.suffix.lower()
    rec: dict[str, Any] = {
        "id": asset_id(root_key, rel), "root": root_key, "rel_path": rel,
        "folder": rel.rsplit("/", 1)[0] if "/" in rel else "", "name": path.name, "ext": ext,
        "kind": kind_of(ext), "size": st.st_size, "mtime": st.st_mtime, "scanned_at": now_iso(),
        "analysis_error": None, "present": 1,
    }
    try:
        ANALYZERS[rec["kind"]](path, rec)
    except Exception as e:  # một file lỗi không được làm hỏng cả lượt quét
        rec["analysis_error"] = f"{type(e).__name__}: {e}"[:300]
    return rec


# ---------------------------------------------------------------- scan

_COLS = ["id", "root", "rel_path", "folder", "name", "ext", "kind", "size", "mtime", "duration", "width", "height",
         "fps", "codec", "has_alpha", "animated", "has_audio", "orientation", "peak_time", "mean_luma", "dark_ratio",
         "green_ratio", "font_family", "font_style", "font_vi", "thumb", "analysis_error", "scanned_at", "present"]


def _upsert(conn: sqlite3.Connection, rec: dict[str, Any]) -> None:
    vals = [rec.get(c) for c in _COLS]
    updates = ", ".join(f"{c}=excluded.{c}" for c in _COLS if c != "id")
    conn.execute(f"INSERT INTO assets({', '.join(_COLS)}) VALUES({', '.join('?' * len(_COLS))}) "
                 f"ON CONFLICT(id) DO UPDATE SET {updates}", vals)


def scan(workers: int = 8, progress: Callable[[int, int], None] | None = None,
         limit: int | None = None, reanalyze: str | None = None) -> dict[str, Any]:
    """reanalyze: 'all' hoặc một loại (image/video/audio/font/lut) để phân tích lại dù file không đổi."""
    t0 = time.time()
    with scan_lock():
        conn = connect()
        files, skipped = walk()
        if limit:
            files = files[:limit]
        known = {r["id"]: (r["size"], r["mtime"], r["thumb"], r["analysis_error"])
                 for r in conn.execute("SELECT id, size, mtime, thumb, analysis_error FROM assets")}
        seen: set[str] = set()
        todo = []
        for key, root, path in files:
            aid = asset_id(key, path.relative_to(root).as_posix())
            seen.add(aid)
            st = path.stat()
            old = known.get(aid)
            forced = reanalyze in ("all", kind_of(path.suffix.lower()))
            if old and not forced and old[0] == st.st_size and abs((old[1] or 0) - st.st_mtime) < 1 and not old[3]:
                continue
            todo.append((key, root, path))
        new = sum(1 for k, r, p in todo if asset_id(k, p.relative_to(r).as_posix()) not in known)
        errors = 0
        done = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(analyze, *t) for t in todo]
            for fut in as_completed(futures):
                rec = fut.result()
                errors += bool(rec["analysis_error"])
                _upsert(conn, rec)
                done += 1
                if done % 200 == 0:
                    conn.commit()
                if progress:
                    progress(done, len(todo))
        removed = [aid for aid in known if aid not in seen]
        if not limit:
            conn.executemany("UPDATE assets SET present=0 WHERE id=?", [(a,) for a in removed])
            conn.executemany("UPDATE assets SET present=1 WHERE id=?", [(a,) for a in seen])
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('last_scan', ?)", (now_iso(),))
        conn.commit()
        reindex(conn)
        conn.close()
    return {"files": len(files), "analyzed": len(todo), "new": new, "changed": len(todo) - new,
            "unchanged": len(files) - len(todo), "missing_now": 0 if limit else len(removed),
            "analysis_errors": errors, "skipped": skipped, "seconds": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- folder labels / fts

def _folder_chain(folder: str) -> list[str]:
    parts = folder.split("/") if folder else []
    return [""] + ["/".join(parts[: i + 1]) for i in range(len(parts))]


def folder_labels(conn: sqlite3.Connection) -> dict[tuple[str, str], sqlite3.Row]:
    return {(r["root"], r["folder"]): r for r in conn.execute("SELECT * FROM folders")}


def effective_labels(row: sqlite3.Row | dict, labels: dict[tuple[str, str], sqlite3.Row]) -> dict[str, Any]:
    """Nhãn hiệu lực của một asset = nhãn của thư mục tổ tiên GẦN NHẤT có nhãn (ghi đè hoàn toàn nhãn xa hơn)
    + nhãn riêng của asset. Nhờ vậy thư mục con dùng được có thể nằm trong thư mục cha bị đánh dấu không dùng."""
    category, tags, desc, uses, avoid = "", [], [], [], []
    lab = None
    for f in _folder_chain(row["folder"]):
        lab = labels.get((row["root"], f)) or lab
    if lab:
        category = lab["category"] or ""
        tags = [t for t in (lab["tags"] or "").split(",") if t]
        desc = [lab["description"]] if lab["description"] else []
        uses = [u for u in (lab["use_cases"] or "").split("|") if u]
        avoid = [u for u in (lab["avoid"] or "").split("|") if u]
    tags += [t for t in (row["tags"] or "").split(",") if t]
    if row["description"]:
        desc.append(row["description"])
    return {"category": category, "tags": sorted(set(tags)), "description": " ".join(desc),
            "use_cases": uses, "avoid": avoid}


def reindex(conn: sqlite3.Connection) -> int:
    labels = folder_labels(conn)
    conn.execute("DELETE FROM assets_fts")
    rows = conn.execute("SELECT * FROM assets WHERE present=1").fetchall()
    batch = []
    for r in rows:
        lab = effective_labels(r, labels)
        extra = [r["kind"], r["orientation"] or "", r["font_family"] or ""]
        if r["has_alpha"]:
            extra.append("alpha transparent trong suot")
        if (r["dark_ratio"] or 0) > 0.35:
            extra.append("nen den screen blend")
        if (r["green_ratio"] or 0) > 0.25:
            extra.append("phong xanh greenscreen chromakey")
        text = " ".join([r["rel_path"], lab["category"].replace("/", " "), " ".join(lab["tags"]),
                         lab["description"], " ".join(lab["use_cases"]), *extra])
        batch.append((r["id"], norm(text)))
    conn.executemany("INSERT INTO assets_fts(id, text) VALUES(?, ?)", batch)
    conn.commit()
    return len(batch)
