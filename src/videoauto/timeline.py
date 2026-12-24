"""Xem, sửa và so sánh timeline.json mà không phải đọc/ghi lại cả file (tiết kiệm token cho agent).

  - `summary()`: mỗi item một dòng, phụ đề gộp lại.
  - `edit()`: sửa/thêm/xoá item bằng cặp khoá=giá trị.
  - `snapshot()` / `history()` / `diff_versions()`: lưu các bản timeline trong work/timeline_history/ để biết đã sửa gì.
"""
from __future__ import annotations

import json
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from filelock import FileLock  # đi kèm huggingface-hub (faster-whisper)

from .jobs import _read_lock, check_agent_id, job_dir, load_state, log_event, require_lock
from .schemas import TimelineItem, templates_manifest, validate_data
from .util import VAError, now_iso, read_json, write_json_atomic, write_text_atomic

CAPTION = "WordCaption"
TEXT_STYLE = {"font_size", "color", "font_family", "font_file", "font_weight", "stroke_color", "stroke_width",
              "background", "align", "position"}


# ---------------------------------------------------------------- đọc / ghi

def load(d: Path) -> dict[str, Any]:
    p = d / "timeline.json"
    if not p.exists():
        raise VAError(f"Job chưa có timeline.json ({p})")
    try:
        data = read_json(p)
    except ValueError as e:
        raise VAError(f"timeline.json không phải JSON hợp lệ: {e}") from e
    validate_data("timeline", data, "timeline.json")
    return data


def dumps(data: dict[str, Any]) -> str:
    """JSON mỗi item một dòng: gọn hơn indent=2 nhiều lần mà vẫn dễ đọc, dễ so sánh."""
    def one(v: Any) -> str:
        return json.dumps(v, ensure_ascii=False)

    head = [f"  {one(k)}: {one(v)}" for k, v in data.items() if k != "tracks"]
    tracks = []
    for t in data["tracks"]:
        attrs = "".join(f"{one(k)}: {one(v)}, " for k, v in t.items() if k != "items")
        items = ",\n".join(f"      {one(i)}" for i in t.get("items", []))
        tracks.append(f"    {{{attrs}\"items\": [" + (f"\n{items}\n    ]}}" if items else "]}"))
    return "{\n" + ",\n".join([*head, '  "tracks": [\n' + ",\n".join(tracks) + "\n  ]"]) + "\n}\n"


def require_open(job_id: str, agent: str) -> Path:
    """Chỉ được sửa khi giữ khoá và bước timeline đang mở, để bản render/QA không lệch với timeline."""
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    if load_state(job_id)["steps"].get("timeline", {}).get("status") == "done":
        raise VAError(f"Bước timeline đã xong. Mở lại trước khi sửa: "
                      f"va step reopen {job_id} timeline --agent {agent} --reason \"...\"")
    return job_dir(job_id)


def save(job_id: str, agent: str, old: dict[str, Any], new: dict[str, Any], label: str) -> list[str]:
    """Kiểm tra schema, ghi timeline.json, lưu bản trước và sau. Trả về danh sách thay đổi."""
    validate_data("timeline", new, "timeline.json (sau khi sửa)")
    d = job_dir(job_id)
    changes = diff(old, new)
    with _history_lock(d):
        _snapshot(d, old, "sửa trực tiếp file", None)
        write_text_atomic(d / "timeline.json", dumps(new))
        _snapshot(d, new, label, agent)
    log_event(job_id, agent, "tool.timeline.edit", label=label, changes=len(changes))
    return changes


# ---------------------------------------------------------------- tóm tắt

def _short(v: Any, n: int = 60) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = s.replace("\n", " / ")
    return s if len(s) <= n else s[: n - 1] + "…"


def _is_caption(item: dict[str, Any]) -> bool:
    return item["type"] == "component" and item.get("component") == CAPTION


def caption_text(item: dict[str, Any]) -> str:
    return " ".join(w["t"] for w in item["props"]["words"])


def _span(start: float, end: float) -> str:
    return f"{start:.2f}–{end:.2f}s"


def _content(item: dict[str, Any]) -> str:
    """Nội dung chính: chữ, asset, màu."""
    if _is_caption(item):
        return f'"{caption_text(item)}"'
    if item["type"] == "component":
        p = item.get("props", {})
        text = p.get("text") or p.get("title") or " ".join(x["t"] for r in p.get("rows", []) for x in r.get("parts") or r.get("words", []))
        return f"{item['component']}" + (f' "{_short(text)}"' if text else "")
    if item["type"] == "text":
        return f'"{_short(item["text"])}"'
    if item["type"] == "color":
        return item["style"]["color"]
    src = item["src"]
    return src if src.startswith("asset:") else Path(src).name


def _line(item: dict[str, Any]) -> str:
    extra = []
    for k, v in item.items():
        if k in ("id", "type", "component", "start", "duration", "src", "text", "meta", "props"):
            continue
        default = TimelineItem.model_fields[k].default
        if v == default or (k == "style" and item["type"] == "color"):
            continue
        extra.append(f"{k}={','.join(f'{x:g}' for x in v.values()) if k == 'box' and v else _short(v, 90)}")
    span = _span(item["start"], item["start"] + item["duration"])
    return " | ".join([item["id"], span, item["type"], _content(item), *extra])


def summary(job_id: str, track: str | None = None, item: str | None = None) -> dict[str, Any]:
    """Mỗi item một dòng. track: liệt kê cả phụ đề của track đó. item: JSON đầy đủ của item (nhận mẫu `key*`)."""
    data = load(job_dir(job_id))
    if item:
        found = [{"track": t["id"], **i} for t in data["tracks"] for i in t.get("items", []) if fnmatchcase(i["id"], item)]
        if not found:
            raise VAError(f"Không có item '{item}' trong timeline")
        return {"items": found}
    out: dict[str, Any] = {}
    for t in data["tracks"]:
        if track and t["id"] != track:
            continue
        items = sorted(t.get("items", []), key=lambda i: i["start"])
        caps = [] if track else [i for i in items if _is_caption(i)]
        lines = [_line(i) for i in items if i not in caps]
        if caps:
            lines.append(f"{len(caps)} phụ đề {CAPTION} | {_span(caps[0]['start'], caps[-1]['start'] + caps[-1]['duration'])}"
                         f" | xem từng dòng: --track {t['id']}")
        flags = "".join(f" [{f}]" for f in ("muted", "hidden") if t.get(f))
        out[f"{t['id']} ({t['kind']}){flags}"] = lines
    if track and not out:
        raise VAError(f"Không có track '{track}'. Có: {', '.join(t['id'] for t in data['tracks'])}")
    end = max(i["start"] + i["duration"] for t in data["tracks"] for i in t.get("items", []))
    return {"size": f"{data['width']}x{data['height']}@{data['fps']}", "duration": round(end, 3), "tracks": out}


# ---------------------------------------------------------------- sửa

def _parse(raw: str) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return raw.replace("\\n", "\n")


def _apply(item: dict[str, Any], pair: str) -> None:
    key, eq, raw = pair.partition("=")
    if not eq or not key:
        raise VAError(f"'{pair}' sai dạng, cần khoá=giá trị (ví dụ start=0.8)")
    path = key.split(".")
    # viết tắt: color=... -> style.color (chữ) / props.color (template); chữ của template nằm trong props.text
    if path[0] not in TimelineItem.model_fields or (path == ["text"] and item["type"] == "component"):
        path.insert(0, "props" if item["type"] == "component" else "style")
    if path[0] == "id":
        raise VAError("Không đổi id của item")
    if item["type"] == "text" and path[0] == "style" and len(path) > 1 and path[1] not in TEXT_STYLE:
        raise VAError(f"Không có thuộc tính '{key}'. Kiểu chữ có: {', '.join(sorted(TEXT_STYLE))}")
    value = _parse(raw)
    is_string = path in (["text"], ["src"], ["component"])
    if path[0] == "props" and len(path) == 2:
        spec = templates_manifest().get(item.get("component") or "", {}).get("props", {}).get(path[1], {})
        is_string = spec.get("type") == "string"
    if is_string and value is not None and not isinstance(value, str):
        value = raw  # nội dung là số, ví dụ text=1000
    node = item
    for k in path[:-1]:
        if not isinstance(node.get(k), dict):
            node[k] = {}
        node = node[k]
    if value is None:
        node.pop(path[-1], None)  # về mặc định
    else:
        node[path[-1]] = value


def edit(job_id: str, agent: str, item: str, sets: list[str], add_to: str | None = None,
         delete: bool = False) -> dict[str, Any]:
    """Sửa các item khớp id (nhận mẫu `key*`), thêm item mới vào track add_to, hoặc xoá."""
    d = require_open(job_id, agent)
    if delete == bool(sets) or (delete and add_to):
        raise VAError("Cần đúng một việc: các cặp khoá=giá trị để sửa/thêm, hoặc --delete để xoá")
    old = load(d)
    new = json.loads(json.dumps(old))
    if add_to:
        track = next((t for t in new["tracks"] if t["id"] == add_to), None)
        if track is None:
            raise VAError(f"Không có track '{add_to}'. Có: {', '.join(t['id'] for t in new['tracks'])}")
        # type/component trước: các khoá viết tắt cần biết loại item
        sets = sorted(sets, key=lambda s: not s.startswith(("type=", "component=")))
        if not any(s.startswith("type=") for s in sets):
            raise VAError("Thêm item cần type=... (video|image|audio|text|color|component)")
        fresh: dict[str, Any] = {"id": item, "type": ""}
        for s in sets:
            _apply(fresh, s)
        track.setdefault("items", []).append(fresh)
    else:
        hits = [i for t in new["tracks"] for i in t.get("items", []) if fnmatchcase(i["id"], item)]
        if not hits:
            raise VAError(f"Không có item '{item}'. Xem: va timeline {job_id}")
        if delete:
            ids = {i["id"] for i in hits}
            for t in new["tracks"]:
                t["items"] = [i for i in t.get("items", []) if i["id"] not in ids]
        for i in hits:
            for s in sets:
                _apply(i, s)
    label = f"thêm {item}" if add_to else f"xoá {item}" if delete else f"sửa {item}"
    return {"changes": save(job_id, check_agent_id(agent), old, new, label)}


# ---------------------------------------------------------------- so sánh

def _flat(v: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(v, dict) and v:
        return {k2: x for k, sub in v.items() for k2, x in _flat(sub, f"{prefix}.{k}" if prefix else k).items()}
    return {prefix: v}


def _item_changes(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    fa, fb = ({k: v for k, v in _flat({k: v for k, v in i.items() if k != "meta"}).items()} for i in (a, b))
    out = []
    for k in [*fa, *(k for k in fb if k not in fa)]:
        x, y = fa.get(k), fb.get(k)
        if x == y:
            continue
        if k == "props.words" and x and y:
            x, y = caption_text(a), caption_text(b)
            if x == y:
                out.append("đổi mốc từ")
                continue
        out.append(f"{k} {'(mặc định)' if x is None else _short(x)} → {'(mặc định)' if y is None else _short(y)}")
    return out


def diff(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Thay đổi giữa hai bản, mỗi item một dòng: ~ sửa, + thêm, - xoá. Phụ đề đổi hàng loạt được gộp."""
    def index(tl: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
        return {i["id"]: (t["id"], i) for t in tl["tracks"] for i in t.get("items", [])}

    a, b = index(old), index(new)
    lines: list[str] = []
    captions: list[str] = []
    for k in ("width", "height", "fps", "background", "shake", "camera"):
        if old.get(k) != new.get(k):
            lines.append(f"~ {k}: {_short(old.get(k))} → {_short(new.get(k))}")
    for iid in [*a, *(i for i in b if i not in a)]:
        if iid not in b:
            line = f"- {iid} ({a[iid][0]}): {_content(a[iid][1])}"
        elif iid not in a:
            line = f"+ {_line(b[iid][1])} ({b[iid][0]})"
        else:
            ch = _item_changes(a[iid][1], b[iid][1])
            if a[iid][0] != b[iid][0]:
                ch.insert(0, f"track {a[iid][0]} → {b[iid][0]}")
            if not ch:
                continue
            line = f"~ {iid}: " + "; ".join(ch)
        (captions if _is_caption((b.get(iid) or a[iid])[1]) else lines).append(line)
    ta, tb = ([(t["id"], bool(t.get("muted")), bool(t.get("hidden"))) for t in x["tracks"]] for x in (old, new))
    if ta != tb:
        def names(ts: list[tuple[str, bool, bool]]) -> str:
            return ", ".join(n + (" [muted]" if m else "") + (" [hidden]" if h else "") for n, m, h in ts)
        lines.append(f"~ track: {names(ta)} → {names(tb)}")
    if len(captions) > 6:
        n = {s: sum(c.startswith(s) for c in captions) for s in "~+-"}
        captions = [*captions[:3], f"… tổng cộng phụ đề: {n['~']} sửa, {n['+']} thêm, {n['-']} xoá"]
    return lines + captions


# ---------------------------------------------------------------- lịch sử

def _history_dir(d: Path) -> Path:
    return d / "work" / "timeline_history"


def _history_lock(d: Path) -> FileLock:
    _history_dir(d).mkdir(parents=True, exist_ok=True)
    return FileLock(_history_dir(d) / ".lock")


def _versions(d: Path) -> list[Path]:
    return sorted(_history_dir(d).glob("[0-9]*.json"))


def _snapshot(d: Path, data: dict[str, Any], label: str, agent: str | None) -> None:
    versions = _versions(d)
    if versions and read_json(versions[-1])["timeline"] == data:
        return
    if agent is None:  # không biết ai sửa file: ghi agent đang giữ khoá job
        lock = _read_lock(d)
        agent = lock["agent"] if lock else "?"
    n = int(versions[-1].stem) + 1 if versions else 1
    write_json_atomic(_history_dir(d) / f"{n:04d}.json", {"at": now_iso(), "agent": agent, "label": label, "timeline": data})


def snapshot(job_id: str, label: str) -> None:
    """Lưu bản timeline hiện tại nếu khác bản gần nhất."""
    d = job_dir(job_id)
    data = load(d)
    with _history_lock(d):
        _snapshot(d, data, label, None)


def history(job_id: str) -> list[dict[str, Any]]:
    out, prev = [], None
    for p in _versions(job_dir(job_id)):
        v = read_json(p)
        out.append({"version": int(p.stem), "at": v["at"], "agent": v["agent"], "label": v["label"],
                    "changes": len(diff(prev, v["timeline"])) if prev else None})
        prev = v["timeline"]
    return out


def diff_versions(job_id: str, since: int | None = None) -> dict[str, Any]:
    """So bản hiện tại với bản số `since`; bỏ trống = bản khác gần nhất trước đó."""
    d = job_dir(job_id)
    current = load(d)
    paths = _versions(d)
    if since is not None:
        paths = [p for p in paths if int(p.stem) == since]
        if not paths:
            raise VAError(f"Không có bản {since}. Xem: va diff {job_id} --list")
    for p in reversed(paths):
        v = read_json(p)
        if since is not None or v["timeline"] != current:
            return {"from": f"bản {int(p.stem)} ({v['at']}, {v['agent']}: {v['label']})",
                    "changes": diff(v["timeline"], current)}
    return {"from": None, "changes": [], "note": "Chưa có bản nào khác để so sánh"}
