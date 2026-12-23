"""Truy vấn và gắn nhãn catalog: tìm kiếm, xem chi tiết, thống kê, gắn nhãn thư mục / từng asset."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from . import catalog
from .catalog import connect, effective_labels, folder_labels, norm, reindex
from .util import VAError, now_iso, read_json


def _row_out(r, labels, full: bool = False) -> dict[str, Any]:
    lab = effective_labels(r, labels)
    out: dict[str, Any] = {
        "id": r["id"],
        "src": f"asset:{r['id']}",
        "path": str(catalog.abs_path(r)),
        "kind": r["kind"],
        "category": lab["category"],
        "tags": lab["tags"],
        "description": lab["description"],
    }
    for k in ("duration", "width", "height", "orientation", "peak_time", "font_family"):
        if r[k] is not None:
            out[k] = round(r[k], 2) if isinstance(r[k], float) else r[k]
    flags = []
    if r["has_alpha"]:
        flags.append("alpha")
    if r["animated"]:
        flags.append("animated")
    if (r["dark_ratio"] or 0) > 0.35:
        flags.append("dark_bg")
    if (r["green_ratio"] or 0) > 0.25:
        flags.append("greenscreen")
    if r["font_vi"]:
        flags.append("font_vi")
    if r["kind"] == "font" and not r["font_vi"]:
        flags.append("font_no_vi")
    out["flags"] = flags
    if r["thumb"]:
        out["thumb"] = str(catalog.catalog_dir() / r["thumb"])
    if full:
        out.update({k: r[k] for k in r.keys() if k not in out and k not in ("tags", "description")})
        out["use_cases"], out["avoid"] = lab["use_cases"], lab["avoid"]
    return out


def brief(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kết quả tìm kiếm rút gọn cho agent: đủ để chọn. Đường dẫn, nhãn, thumbnail xem bằng `get` (va assets show)."""
    out = []
    for r in rows:
        b = {"src": r["src"], "name": Path(r["path"]).stem, "category": r["category"], "description": r["description"]}
        b.update({k: r[k] for k in ("duration", "peak_time") if k in r})
        if r["kind"] in ("image", "video") and "width" in r:
            b["size"] = f"{r['width']}x{r['height']}"
        if r["flags"]:
            b["flags"] = ",".join(r["flags"])
        out.append({k: v for k, v in b.items() if v not in ("", None)})
    return out


def search(query: str = "", kind: str | None = None, category: str | None = None,
           min_duration: float | None = None, max_duration: float | None = None,
           orientation: str | None = None, alpha: bool | None = None, dark_bg: bool | None = None,
           greenscreen: bool | None = None, font_vi: bool | None = None, untagged: bool = False,
           limit: int = 20) -> list[dict[str, Any]]:
    conn = connect()
    labels = folder_labels(conn)
    where, params = ["a.present=1"], []
    if kind:
        where.append("a.kind=?"); params.append(kind)
    if min_duration is not None:
        where.append("a.duration>=?"); params.append(min_duration)
    if max_duration is not None:
        where.append("a.duration<=?"); params.append(max_duration)
    if orientation:
        where.append("a.orientation=?"); params.append(orientation)
    if alpha is not None:
        where.append("COALESCE(a.has_alpha,0)=?"); params.append(int(alpha))
    if dark_bg is not None:
        where.append("(COALESCE(a.dark_ratio,0)>0.35)=?"); params.append(int(dark_bg))
    if greenscreen is not None:
        where.append("(COALESCE(a.green_ratio,0)>0.25)=?"); params.append(int(greenscreen))
    if font_vi is not None:
        where.append("COALESCE(a.font_vi,0)=?"); params.append(int(font_vi))
    tokens = [t for t in norm(query).split() if t]
    # Lọc category/untagged/not-asset làm bằng Python sau truy vấn, nên không được cắt bớt kết quả SQL quá sớm.
    sql_limit = -1 if (category or untagged) else limit * 5 + 200
    rows = []
    if tokens:
        for joiner in (" AND ", " OR "):  # ưu tiên khớp mọi từ, không có thì khớp một phần
            match = joiner.join(f'"{t}"*' for t in tokens)
            sql = (f"SELECT a.* FROM assets_fts f JOIN assets a ON a.id=f.id WHERE assets_fts MATCH ? AND "
                   f"{' AND '.join(where)} ORDER BY bm25(assets_fts) LIMIT ?")
            rows = conn.execute(sql, [match, *params, sql_limit]).fetchall()
            if rows:
                break
    else:
        rows = conn.execute(f"SELECT a.* FROM assets a WHERE {' AND '.join(where)} ORDER BY a.rel_path LIMIT ?",
                            [*params, sql_limit]).fetchall()
    out = []
    for r in rows:
        lab = effective_labels(r, labels)
        if category and not lab["category"].startswith(category):
            continue
        if lab["category"].startswith("not-asset") and not (category or "").startswith("not-asset"):
            continue  # video hướng dẫn, ảnh cài đặt, preview macro DaVinci: ẩn trừ khi hỏi đích danh
        if untagged and (lab["category"] or lab["tags"]):
            continue
        out.append(_row_out(r, labels))
        if len(out) >= limit:
            break
    conn.close()
    return out


def get(aid: str) -> dict[str, Any]:
    conn = connect()
    r = conn.execute("SELECT * FROM assets WHERE id=?", (aid.removeprefix("asset:"),)).fetchone()
    if not r:
        raise VAError(f"Không có asset '{aid}' trong catalog. Chạy `va assets scan` nếu vừa thêm file.")
    out = _row_out(r, folder_labels(conn), full=True)
    conn.close()
    return out


def resolve(src: str) -> Path:
    """'asset:<id>' -> đường dẫn tuyệt đối trong kho."""
    info = get(src)
    p = Path(info["path"])
    if not p.exists():
        raise VAError(f"Asset {src} có trong catalog nhưng file không còn ở {p}. Chạy `va assets scan`.")
    return p


def stats() -> dict[str, Any]:
    conn = connect()
    labels = folder_labels(conn)
    rows = conn.execute("SELECT * FROM assets WHERE present=1").fetchall()
    by_kind: dict[str, int] = {}
    by_root: dict[str, int] = {}
    untagged = 0
    for r in rows:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
        by_root[r["root"]] = by_root.get(r["root"], 0) + 1
        lab = effective_labels(r, labels)
        untagged += not (lab["category"] or lab["tags"])
    res = {
        "total": len(rows), "by_kind": by_kind, "by_root": by_root, "untagged": untagged,
        "folders_labeled": len(labels),
        "analysis_errors": conn.execute("SELECT COUNT(*) FROM assets WHERE present=1 AND analysis_error IS NOT NULL")
        .fetchone()[0],
        "fonts_with_vietnamese": conn.execute("SELECT COUNT(*) FROM assets WHERE present=1 AND font_vi=1").fetchone()[0],
        "last_scan": (conn.execute("SELECT value FROM meta WHERE key='last_scan'").fetchone() or [None])[0],
        "catalog": str(catalog.catalog_dir()),
    }
    conn.close()
    return res


def folders(kind: str | None = None, untagged: bool = False, samples: int = 5) -> list[dict[str, Any]]:
    """Danh sách thư mục lá có asset, kèm số lượng và vài tên file mẫu (để gắn nhãn theo tên, nhất là audio)."""
    conn = connect()
    labels = folder_labels(conn)
    q = "SELECT root, folder, kind, COUNT(*) n FROM assets WHERE present=1"
    params: list[Any] = []
    if kind:
        q += " AND kind=?"; params.append(kind)
    q += " GROUP BY root, folder, kind ORDER BY root, folder"
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for r in conn.execute(q, params):
        g = groups.setdefault((r["root"], r["folder"]), {"root": r["root"], "folder": r["folder"], "kinds": {}, "count": 0})
        g["kinds"][r["kind"]] = r["n"]
        g["count"] += r["n"]
    out = []
    for (root, folder), g in groups.items():
        lab = labels.get((root, folder))
        inherited = effective_labels({"root": root, "folder": folder, "tags": "", "description": ""}, labels)
        if untagged and (inherited["category"] or inherited["tags"]):
            continue
        names = [x["name"] for x in conn.execute(
            "SELECT name FROM assets WHERE present=1 AND root=? AND folder=? ORDER BY name LIMIT ?",
            (root, folder, samples))]
        g["sample_names"] = names
        g["label"] = dict(lab) if lab else None
        g["inherited_category"] = inherited["category"]
        out.append(g)
    conn.close()
    return out


# ---------------------------------------------------------------- tagging

class FolderLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    root: str
    folder: str = Field(description="Đường dẫn thư mục tương đối trong kho, '/' phân cách")
    category: str = Field(default="", description="Ví dụ: audio/sfx/whoosh, video/transitions/light-leak")
    tags: list[str] = []
    description: str = ""
    use_cases: list[str] = []
    avoid: list[str] = []


class AssetLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    tags: list[str] = []
    description: str = ""


def _clean_tags(tags: list[str]) -> str:
    return ",".join(sorted({t.strip().lower() for t in tags if t.strip() and "," not in t}))


def tag_folders(file: Path, agent: str) -> dict[str, Any]:
    data = read_json(file)
    items = [FolderLabel.model_validate(x) for x in (data if isinstance(data, list) else data["folders"])]
    for x in items:
        x.folder = x.folder.replace("\\", "/").strip("/")
    conn = connect()
    known = {(r["root"], r["folder"]) for r in conn.execute("SELECT DISTINCT root, folder FROM assets")}
    known_prefixes = {(root, "/".join(f.split("/")[:i])) for root, f in known for i in range(len(f.split("/")) + 1)}
    unknown = [f"{x.root}:{x.folder}" for x in items if (x.root, x.folder) not in known_prefixes]
    if unknown:
        conn.close()
        raise VAError("Thư mục không có trong catalog:\n  " + "\n  ".join(unknown[:20]))
    for x in items:
        conn.execute(
            "INSERT INTO folders(root, folder, category, tags, description, use_cases, avoid, tagged_by, tagged_at) "
            "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(root, folder) DO UPDATE SET category=excluded.category, "
            "tags=excluded.tags, description=excluded.description, use_cases=excluded.use_cases, "
            "avoid=excluded.avoid, tagged_by=excluded.tagged_by, tagged_at=excluded.tagged_at",
            (x.root, x.folder, x.category, _clean_tags(x.tags), x.description, "|".join(x.use_cases),
             "|".join(x.avoid), agent, now_iso()))
    conn.commit()
    n = reindex(conn)
    conn.close()
    return {"folders_labeled": len(items), "indexed_assets": n}


def tag_assets(file: Path, agent: str) -> dict[str, Any]:
    data = read_json(file)
    items = [AssetLabel.model_validate(x) for x in (data if isinstance(data, list) else data["assets"])]
    conn = connect()
    missing = [x.id for x in items if not conn.execute("SELECT 1 FROM assets WHERE id=?", (x.id,)).fetchone()]
    if missing:
        conn.close()
        raise VAError(f"Asset không có trong catalog: {', '.join(missing[:20])}")
    for x in items:
        conn.execute("UPDATE assets SET tags=?, description=?, tagged_by=?, tagged_at=? WHERE id=?",
                     (_clean_tags(x.tags), x.description, agent, now_iso(), x.id))
    conn.commit()
    n = reindex(conn)
    conn.close()
    return {"assets_labeled": len(items), "indexed_assets": n}


def export_labels() -> Path:
    """Sao lưu nhãn ra JSON (phòng khi catalog.sqlite bị xoá/quét lại)."""
    conn = connect()
    data = {
        "exported_at": now_iso(),
        "folders": [dict(r) for r in conn.execute("SELECT * FROM folders ORDER BY root, folder")],
        "assets": [{"id": r["id"], "root": r["root"], "rel_path": r["rel_path"], "tags": r["tags"],
                    "description": r["description"]}
                   for r in conn.execute("SELECT * FROM assets WHERE tags!='' OR description!=''")],
    }
    conn.close()
    out = catalog.catalog_dir() / "labels_backup.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
