"""Gom những chỗ người dùng tự sửa trong `va editor` để agent rút quy tắc (skill `learn-from-edits`).

Lịch sử timeline ghi rõ bản nào do người dùng (`human-editor`) lưu. Mỗi đợt sửa liền nhau được so một lần: bản ngay trước
đợt sửa với bản cuối đợt, nên thao tác thử rồi hoàn tác không bị tính. Thay đổi giống nhau trên nhiều item được gộp.
Máy chỉ gom; vì sao người dùng sửa và có thành quy tắc hay không là do người dùng quyết định.
"""
from __future__ import annotations

import re
from pathlib import Path
from statistics import median
from typing import Any

from .config import settings
from .jobs import job_dir, list_jobs, read_events
from .timeline import _content, _flat, _is_caption, _short, _span, _versions, caption_text
from .util import parse_iso, read_json

HUMAN = "human-editor"
MARK = "Đã đọc đến:"  # dòng trong memory/feedback/<job>.md: chỗ sửa tới lúc này đã được học
RIPPLE = 3  # từ ngần này item dời cùng một khoảng thì coi là tự dồn theo, không phải chủ ý từng cái
Change = dict[str, Any]


def note_path(job_id: str) -> Path:
    return settings().memory_dir / "feedback" / f"{job_id}.md"


def _seen(job_id: str) -> str | None:
    p = note_path(job_id)
    marks = re.findall(rf"{MARK}\W*(\d{{4}}-\d\d-\d\dT[\d:]+[+-]\d\d:\d\d)", p.read_text(encoding="utf-8")) if p.exists() else []
    return max(marks, key=parse_iso) if marks else None


def _is_new(at: str, seen: str | None) -> bool:
    return seen is None or parse_iso(at) > parse_iso(seen)


def _saves(job_id: str) -> list[str]:
    """Lúc người dùng lưu, theo nhật ký (không phải mở các bản timeline)."""
    return [e["at"] for e in read_events(job_id) if e["agent"] == HUMAN and e["event"] == "tool.timeline.edit"]


def unread(job_id: str) -> int:
    """Số lần người dùng lưu mà chưa được học."""
    seen = _seen(job_id)
    return sum(_is_new(at, seen) for at in _saves(job_id))


def _runs(job_id: str, seen: str | None) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """(bản trước, bản cuối) của từng đợt người dùng sửa chưa học."""
    out: list[tuple[dict[str, Any], dict[str, Any]]] = []
    prev, base = None, None
    for v in (read_json(p) for p in _versions(job_dir(job_id))):
        if v["agent"] == HUMAN and _is_new(v["at"], seen):
            if base is None:
                base = prev
                if base is not None:
                    out.append((base, v))
            else:
                out[-1] = (base, v)
        else:
            base = None
        prev = v
    return out


# ---------------------------------------------------------------- so và gộp

def _role(item: dict[str, Any], track: str) -> str:
    if _is_caption(item):
        return "phụ đề"
    return item["component"] if item["type"] == "component" else f"{item['type']} ({track})"


def changes(old: dict[str, Any], new: dict[str, Any]) -> tuple[list[Change], list[str]]:
    """Từng thay đổi {role, field, old, new, id}; kèm ghi chú cho phần dời thời gian hàng loạt."""
    a, b = ({i["id"]: (t["id"], i) for t in tl["tracks"] for i in t.get("items", [])} for tl in (old, new))
    out: list[Change] = []
    moved: dict[float, list[Change]] = {}
    for iid, (ta, x) in a.items():
        role = _role(x, ta)
        if iid not in b:
            why = (x.get("meta") or {}).get("reason")
            out.append({"role": role, "field": "xoá", "old": _content(x) + (f" (AI chọn vì: {why})" if why else ""),
                        "new": None, "id": iid})
            continue
        tb, y = b[iid]
        if ta != tb:
            out.append({"role": role, "field": "hàng", "old": ta, "new": tb, "id": iid})
        fa, fb = (_flat({k: v for k, v in i.items() if k != "meta"}) for i in (x, y))
        for k in dict.fromkeys([*fa, *fb]):
            u, v = fa.get(k), fb.get(k)
            if u == v:
                continue
            if k == "props.words":
                u, v = caption_text(x), caption_text(y)
                if u == v:
                    continue
                k = "chữ"
            row = {"role": role, "field": k, "old": u, "new": v, "id": iid}
            if k == "start":
                moved.setdefault(round(v - u, 2), []).append(row)
            else:
                out.append(row)
    notes = []
    for delta, rows in moved.items():
        if len(rows) >= RIPPLE:
            notes.append(f"{len(rows)} mục cùng dời {delta:+g} giây (tự dồn theo chỗ cắt)")
        else:
            out += rows
    for iid, (tb, y) in b.items():
        if iid not in a:
            out.append({"role": _role(y, tb), "field": "thêm", "old": None, "id": iid,
                        "new": f"{_content(y)} | {_span(y['start'], y['start'] + y['duration'])}"})
    for k in ("width", "height", "fps", "background"):
        if old.get(k) != new.get(k):
            out.append({"role": "video", "field": k, "old": old.get(k), "new": new.get(k), "id": ""})
    before = {t["id"]: t for t in old["tracks"]}
    for t in new["tracks"]:
        for k in ("muted", "hidden"):
            if bool(t.get(k)) != bool(before.get(t["id"], {}).get(k)):
                out.append({"role": f"hàng {t['id']}", "field": k, "old": not t.get(k), "new": bool(t.get(k)), "id": ""})
    return out, notes


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _show(v: Any) -> str:
    return "(mặc định)" if v is None else _short(v)


def group(rows: list[Change]) -> list[str]:
    """Mỗi dòng một kiểu sửa: loại item | thuộc tính | trước → sau | mấy mục."""
    kinds: dict[tuple[str, str], list[Change]] = {}
    for r in rows:
        kinds.setdefault((r["role"], r["field"]), []).append(r)
    out = []
    for (role, field), rs in kinds.items():
        n = f"{len(rs)} mục" if len(rs) > 1 else rs[0]["id"]
        if len({(str(r["old"]), str(r["new"])) for r in rs}) == 1 and field not in ("thêm", "xoá"):
            what = f"{_show(rs[0]['old'])} → {_show(rs[0]['new'])}"
        elif len(rs) > 3 and all(_number(r["old"]) and _number(r["new"]) for r in rs):
            d = [r["new"] - r["old"] for r in rs]
            what = f"{min(d):+.3g} đến {max(d):+.3g}, trung vị {median(d):+.3g}"
        else:
            def one(r: Change) -> str:
                return str(r["old"] if field == "xoá" else r["new"] if field == "thêm" else f"{_show(r['old'])} → {_show(r['new'])}")
            what = "; ".join(one(r) for r in rs[:8]) + (f"; … còn {len(rs) - 8}" if len(rs) > 8 else "")
        out.append(" | ".join(x for x in (role, field, what, n) if x))
    return out


def _trend(r: Change) -> tuple[str, str, str]:
    """Hướng sửa, để nhận ra cùng một kiểu sửa ở nhiều video."""
    if r["field"] in ("xoá", "thêm"):
        way = ""
    elif _number(r["old"]) and _number(r["new"]):
        way = "tăng" if r["new"] > r["old"] else "giảm"
    else:
        way = f"→ {_show(r['new'])}"
    return r["role"], r["field"], way


# ---------------------------------------------------------------- lệnh

def job_feedback(job_id: str, everything: bool = False) -> dict[str, Any]:
    """Chỗ người dùng sửa trong một video, chưa được học (everything: kể cả phần đã học)."""
    last = _saves(job_id)[-1:]  # nhật ký ghi sau bản lưu một chút, nên mốc lấy từ nhật ký
    seen = None if everything else _seen(job_id)
    runs = _runs(job_id, seen)
    if not runs:
        return {"job": job_id, "edits": [], "message": "Không có chỗ người dùng sửa nào chưa học."}
    edits = []
    for old, new in runs:
        rows, notes = changes(old["timeline"], new["timeline"])
        edits.append({"at": new["at"], "ai_version": f"{old['agent']}: {old['label']}", "changes": group(rows) + notes})
    return {"job": job_id, "edits": edits, "note_file": str(note_path(job_id)), "mark": f"{MARK} {(last or [runs[-1][1]['at']])[0]}"}


def overview() -> dict[str, Any]:
    """Video nào có chỗ sửa chưa học, và kiểu sửa lặp lại ở từ 2 video trở lên."""
    todo, trends = {}, {}
    for j in list_jobs():
        if n := unread(j["id"]):
            todo[j["id"]] = n
        for old, new in _runs(j["id"], None):
            for r in changes(old["timeline"], new["timeline"])[0]:
                trends.setdefault(_trend(r), set()).add(j["id"])
    return {"unread": todo, "repeated": [f"{' | '.join(x for x in k if x)} | {len(v)} video: {', '.join(sorted(v))}"
                                         for k, v in sorted(trends.items(), key=lambda kv: -len(kv[1])) if len(v) > 1]}
