"""Bảng ảnh xem nhanh (contact sheet) để agent nhìn nhiều asset trong một ảnh và gắn nhãn hàng loạt."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import catalog
from .assets import folders as list_folders
from .catalog import connect
from .util import VAError

VISUAL = ("image", "video", "font")


def _font(size: int):
    from PIL import ImageFont
    for p in ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _thumb(rel: str | None, box: int):
    from PIL import Image
    if rel:
        p = catalog.catalog_dir() / rel
        if p.exists():
            im = Image.open(p).convert("RGB")
            im.thumbnail((box, box))
            return im
    im = Image.new("RGB", (box, box // 2), (60, 60, 60))
    return im


def _wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= width:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    return lines


def folder_sheets(untagged: bool = False, per_row: int = 8, rows_per_sheet: int = 6, cell: int = 150,
                  root: str | None = None) -> list[dict[str, Any]]:
    """Mỗi hàng = một thư mục: nhãn bên trái + N thumbnail lấy đều. Chỉ thư mục có asset hình (ảnh/video/font)."""
    from PIL import Image, ImageDraw
    groups = [g for g in list_folders(untagged=untagged)
              if any(k in g["kinds"] for k in VISUAL) and (root is None or g["root"] == root)]
    if not groups:
        raise VAError("Không còn thư mục nào cần xem.")
    conn = connect()
    out_dir = catalog.catalog_dir() / "sheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("folders_*.*"):
        old.unlink()
    label_w, pad = 360, 8
    font, small = _font(18), _font(14)
    results = []
    for s in range(0, len(groups), rows_per_sheet):
        chunk = groups[s:s + rows_per_sheet]
        sheet = Image.new("RGB", (label_w + per_row * (cell + pad) + pad, len(chunk) * (cell + 2 * pad)), (24, 24, 24))
        draw = ImageDraw.Draw(sheet)
        manifest = []
        for i, g in enumerate(chunk):
            y = i * (cell + 2 * pad) + pad
            row_no = s + i + 1
            ids = [r["id"] for r in conn.execute(
                "SELECT id FROM assets WHERE present=1 AND root=? AND folder=? AND kind IN ('image','video','font') "
                "ORDER BY name", (g["root"], g["folder"]))]
            step = max(1, len(ids) // per_row)
            pick = ids[::step][:per_row]
            draw.text((pad, y), f"#{row_no}  [{g['root']}]", fill=(255, 210, 80), font=font)
            ly = y + 24
            for line in _wrap(g["folder"] or "(gốc)", 34)[:4]:
                draw.text((pad, ly), line, fill="white", font=small)
                ly += 18
            kinds = ", ".join(f"{k}:{n}" for k, n in g["kinds"].items())
            draw.text((pad, ly + 4), f"{g['count']} file  ({kinds})", fill=(160, 220, 160), font=small)
            for j, aid in enumerate(pick):
                th = conn.execute("SELECT thumb FROM assets WHERE id=?", (aid,)).fetchone()["thumb"]
                im = _thumb(th, cell)
                x = label_w + pad + j * (cell + pad)
                sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2))
            manifest.append({"row": row_no, "root": g["root"], "folder": g["folder"], "count": g["count"],
                             "kinds": g["kinds"], "sample_names": g["sample_names"],
                             "current_label": g["label"]})
        n = s // rows_per_sheet + 1
        img_path = out_dir / f"folders_{n:03d}.jpg"
        sheet.save(img_path, "JPEG", quality=82)
        (out_dir / f"folders_{n:03d}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                                       encoding="utf-8")
        results.append({"sheet": str(img_path), "manifest": str(img_path.with_suffix(".json")), "rows": len(chunk)})
    conn.close()
    return results


def asset_sheet(root: str, folder: str, cols: int = 6, rows: int = 6, cell: int = 200, page: int = 1) -> dict[str, Any]:
    """Lưới các asset trong một thư mục, có số thứ tự, để gắn nhãn từng asset."""
    from PIL import Image, ImageDraw
    conn = connect()
    items = conn.execute("SELECT id, name, thumb, kind, duration FROM assets WHERE present=1 AND root=? AND folder=? "
                         "ORDER BY name", (root, folder)).fetchall()
    if not items:
        conn.close()
        raise VAError(f"Thư mục {root}:{folder} không có asset.")
    per = cols * rows
    pages = (len(items) + per - 1) // per
    chunk = items[(page - 1) * per: page * per]
    if not chunk:
        conn.close()
        raise VAError(f"Chỉ có {pages} trang.")
    label_h = 36
    sheet = Image.new("RGB", (cols * cell, ((len(chunk) + cols - 1) // cols) * (cell + label_h)), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    small = _font(13)
    manifest = []
    for k, it in enumerate(chunk):
        x, y = (k % cols) * cell, (k // cols) * (cell + label_h)
        im = _thumb(it["thumb"], cell - 8)
        sheet.paste(im, (x + (cell - im.width) // 2, y + 4 + (cell - 8 - im.height) // 2))
        n = (page - 1) * per + k + 1
        dur = f" {it['duration']:.1f}s" if it["duration"] else ""
        draw.text((x + 4, y + cell), f"{n}. {it['name'][:24]}{dur}", fill="white", font=small)
        manifest.append({"n": n, "id": it["id"], "name": it["name"], "kind": it["kind"], "duration": it["duration"]})
    conn.close()
    out_dir = catalog.catalog_dir() / "sheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    img_path = out_dir / f"assets_{catalog.asset_id(root, folder)}_{page:02d}.jpg"
    sheet.save(img_path, "JPEG", quality=82)
    img_path.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"sheet": str(img_path), "manifest": str(img_path.with_suffix(".json")), "page": page, "pages": pages,
            "items": len(chunk)}
