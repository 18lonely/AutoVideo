"""Sinh phụ đề tô sáng từng từ (WordCaption) từ transcript.json và các clip có tiếng trong timeline.

Mốc lấy từ chính timeline, không từ edit_plan: cắt/dời clip xong chạy lại là phụ đề khớp.
"""
from __future__ import annotations

import difflib
import json
import math
import re
import warnings
from pathlib import Path
from typing import Any

from .jobs import check_agent_id, job_dir
from .schemas import SourceTranscript, Transcript, validate_file
from .timeline import CAPTION, _apply, _is_caption, caption_text, load, require_open, save
from .util import VAError, read_json

MAX_SYLLABLES = 5
HOLD_SEC = 0.6  # ngắt ngắn hơn mức này thì giữ dòng phụ đề đến khi dòng sau xuất hiện
_PUNCT = ".,!?;:…\"“”"
_HIDE = ".,;:…\"“”"  # không hiện trên phụ đề; giữ ! và ?


def _norm(t: str) -> str:
    return t.strip(_PUNCT).casefold()


def apply_fixes(words: list[dict[str, Any]], fixes: list[list[str]]) -> list[dict[str, Any]]:
    """Sửa cụm nghe nhầm. Cùng số từ thì thay từng từ (giữ mốc), khác số từ thì gộp thành một cụm."""
    for wrong, right in fixes:
        a, b = [_norm(x) for x in wrong.split()], right.split()
        out: list[dict[str, Any]] = []
        i = 0
        while i < len(words):
            hit = words[i:i + len(a)]
            if [_norm(w["t"]) for w in hit] != a:
                out.append(words[i])
                i += 1
                continue
            first, last = hit[0]["t"], hit[-1]["t"]
            tail = last[len(last.rstrip(_PUNCT)):]
            new = list(b)
            if first[:1].isupper():
                new[0] = new[0][:1].upper() + new[0][1:]
            new[-1] += tail
            if len(b) == len(a):
                out += [{**w, "t": t} for w, t in zip(hit, new)]
            else:
                out.append({**hit[0], "t": " ".join(new), "e": hit[-1]["e"]})
            i += len(a)
        words = out
    return words


def mark_sentences(words: list[dict[str, Any]], keyterms: list[str]) -> None:
    """Lời chép không có dấu chấm câu: coi từ viết hoa (trừ tên riêng trong keyterms, chữ in hoa hết) là đầu câu."""
    if any(re.search(r"[.!?…]$", w["t"]) for w in words[:-1]):
        return
    names = {"tết", *(_norm(x) for k in keyterms for x in k.split())}
    for w in words[1:]:
        if w["t"][:1].isupper() and w["t"][1:].islower() and _norm(w["t"]) not in names:
            w["new"] = True


def compounds(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Gom các âm tiết của cùng một từ ghép tiếng Việt (sản phẩm, doanh nghiệp) thành nhóm."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)  # pyvi viết regex kiểu cũ
        from pyvi import ViTokenizer
    texts = ["".join(w["t"].strip(_PUNCT).split()) for w in words]
    glued, at = set(), 0  # vị trí ký tự (không tính khoảng trắng) có dấu nối của pyvi
    for ch in ViTokenizer.tokenize(" ".join(texts)):
        if ch == "_":
            glued.add(at)
        elif not ch.isspace():
            at += 1
    groups: list[list[dict[str, Any]]] = []
    at = 0
    for w, t in zip(words, texts):
        if groups and at in glued:
            groups[-1].append(w)
        else:
            groups.append([w])
        at += len(t)
    return groups


def split_lines(words: list[dict[str, Any]], max_syllables: int = MAX_SYLLABLES,
                gap: float = HOLD_SEC, vietnamese: bool = False) -> list[list[dict[str, Any]]]:
    """Ngắt ở cuối câu, dấu phẩy, chỗ nghỉ; cụm dài thì chia đều thành các dòng ≤ max_syllables âm tiết.
    Tiếng Việt: không ngắt giữa từ ghép."""
    phrases: list[list[dict[str, Any]]] = [[]]
    for i, w in enumerate(words):
        phrases[-1].append(w)
        if i + 1 < len(words) and (re.search(r"[.,!?;:…]$", w["t"]) or words[i + 1]["s"] - w["e"] >= gap
                                   or words[i + 1].get("new")):
            phrases.append([])
    lines = []
    for ph in phrases:
        left = sum(len(w["t"].split()) for w in ph)
        n = math.ceil(left / max_syllables)
        line: list[dict[str, Any]] = []
        size = 0
        units = []
        for u in compounds(ph) if vietnamese and n > 1 else [[w] for w in ph]:
            if sum(len(w["t"].split()) for w in u) <= max_syllables:
                units.append(u)
            else:  # cụm dài hơn một dòng: tách từng cặp, vì từ ghép đa số có 2 âm tiết
                step = min(2, max_syllables)
                units += [u[i:i + step] for i in range(0, len(u), step)]
        for u in units:
            k = sum(len(w["t"].split()) for w in u)
            if line and size + k > math.ceil(left / n):
                lines.append(line)
                left, line, size = left - size, [], 0
                n = max(1, n - 1, math.ceil(left / max_syllables))
            line += u
            size += k
        if line:
            lines.append(line)
    return lines


def _source_words(tr: Transcript, src: str, d: Path) -> SourceTranscript | None:
    if src.startswith(("http://", "https://")):
        return None
    if src.startswith("asset:"):
        from .assets import resolve
        path = resolve(src)
    else:
        path = d / src  # đường dẫn tuyệt đối thì giữ nguyên
    return next((s for s in tr.sources if (d / s.source).resolve() == path.resolve()), None)


def _clip_captions(clip: dict[str, Any], source: SourceTranscript, fixes: list[list[str]],
                   keyterms: list[str], template: dict[str, Any], max_syllables: int) -> list[dict[str, Any]]:
    trim, rate, dur = clip.get("trim_start", 0), clip.get("playback_rate", 1), clip["duration"]
    words = []
    for w in source.words:
        s, e = (w.start - trim) / rate, (w.end - trim) / rate
        if 0 <= (s + e) / 2 <= dur:  # từ nằm phần lớn trong đoạn được giữ
            words.append({"t": w.text, "s": max(0.0, s), "e": min(dur, e)})
    mark_sentences(words, [*keyterms, *(right for _, right in fixes)])
    lines = split_lines(apply_fixes(words, fixes), max_syllables, vietnamese=source.language == "vi") if words else []
    items = []
    for n, line in enumerate(lines):
        start, end = line[0]["s"], line[-1]["e"]
        if n + 1 < len(lines) and lines[n + 1][0]["s"] - end < HOLD_SEC:
            end = lines[n + 1][0]["s"]
        item = json.loads(json.dumps(template))
        item.update(id=f"{clip['id']}_sub{n + 1}", start=round(clip["start"] + start, 3),
                    duration=round(max(end - start, 0.05), 3))
        item["props"]["words"] = [{"t": w["t"].strip(_HIDE) or w["t"], "s": round(w["s"] - start, 3),
                                   "e": round(w["e"] - start, 3)} for w in line]
        items.append(item)
    return items


def _default_box(d: Path, tl: dict[str, Any]) -> dict[str, float]:
    """Ngay trên vùng giao diện dưới đáy của nền tảng."""
    from .config import platforms_config
    safe = {"bottom": 0.22, "left": 0.05, "right": 0.15}
    if (d / "platform.json").exists():
        preset = platforms_config()["platforms"].get(read_json(d / "platform.json")["platform_id"], {})
        safe.update(preset.get("safe_area", {}))
    h = 0.12 if tl["height"] > tl["width"] else 0.16
    return {"x": safe["left"], "y": round(1 - safe["bottom"] - h - 0.02, 3),
            "w": round(1 - safe["left"] - safe["right"], 3), "h": h}


def _text_changes(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[str]:
    """Chữ khác với phụ đề cũ (bỏ qua chỗ ngắt dòng): để thấy chỗ sửa tay trước đó bị mất khi sinh lại."""
    a, b = ([w for i in x for w in caption_text(i).split()] for x in (sorted(old, key=lambda i: i["start"]), new))
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    return [f"{' '.join(a[max(0, i1 - 1):i2 + 1])} → {' '.join(b[max(0, j1 - 1):j2 + 1])}"
            for op, i1, i2, j1, j2 in ops if op != "equal"]


def build(job_id: str, agent: str, sets: list[str] | None = None, fixes: list[str] | None = None,
          max_syllables: int = MAX_SYLLABLES, track: str = "subs") -> dict[str, Any]:
    """Tạo lại toàn bộ phụ đề. Kiểu chữ lấy từ phụ đề đang có, đổi bằng sets (khoá=giá trị).
    fixes ("nghe nhầm=đúng") được nhớ trong meta.caption_fixes của timeline."""
    if max_syllables < 1:
        raise VAError("--max-syllables phải từ 1 trở lên")
    d = require_open(job_id, agent)
    old = load(d)
    tr: Transcript = validate_file("transcript", d / "transcript.json")  # type: ignore[assignment]
    new = json.loads(json.dumps(old))
    saved: list[list[str]] = new.setdefault("meta", {}).setdefault("caption_fixes", [])
    for f in fixes or []:
        wrong, eq, right = f.partition("=")
        if not eq or not wrong.strip() or not right.strip():
            raise VAError(f"--fix '{f}' sai dạng, cần \"nghe nhầm=đúng\"")
        saved[:] = [x for x in saved if x[0] != wrong.strip()] + [[wrong.strip(), right.strip()]]
    if not saved:
        del new["meta"]["caption_fixes"]

    existing = [i for t in new["tracks"] for i in t.get("items", []) if _is_caption(i)]
    template = json.loads(json.dumps(existing[0])) if existing else {
        "id": "", "type": "component", "component": CAPTION, "start": 0, "duration": 1,
        "box": _default_box(d, new), "props": {}}
    template["props"].pop("words", None)
    for s in sets or []:
        if s.split("=", 1)[0] in ("start", "duration", "type", "component", "words", "props.words"):
            raise VAError(f"'{s}': phụ đề tự tính nội dung và thời gian, chỉ đổi được kiểu (font_size, color, box.y...)")
        _apply(template, s)

    items: list[dict[str, Any]] = []
    missing = []
    for t in old["tracks"]:
        if t.get("muted") or t.get("hidden"):
            continue
        for clip in t.get("items", []):
            if clip["type"] not in ("video", "audio") or not clip.get("volume", 1):
                continue
            source = _source_words(tr, clip["src"], d)
            if source:
                items += _clip_captions(clip, source, saved, tr.keyterms, template, max_syllables)
            elif t["kind"] == "video":
                missing.append(clip["id"])
    if not items:
        raise VAError("Không có clip có tiếng nào trong timeline khớp với transcript.json")
    items.sort(key=lambda i: i["start"])

    home = next((t for t in new["tracks"] if any(_is_caption(i) for i in t.get("items", []))), None) \
        or next((t for t in new["tracks"] if t["id"] == track), None)
    for t in new["tracks"]:
        t["items"] = [i for i in t.get("items", []) if not _is_caption(i)]
    if home is None:
        home = {"id": track, "kind": "text", "items": []}
        # trên hình, dưới các track chữ khác
        at = next((n for n, t in enumerate(new["tracks"]) if t["kind"] in ("text", "audio")), len(new["tracks"]))
        new["tracks"].insert(at, home)
    home["items"] += items
    changes = save(job_id, check_agent_id(agent), old, new, "sinh phụ đề")
    out = {"captions": len(items), "track": home["id"], "text": " / ".join(caption_text(i) for i in items),
           "changes": changes}
    if existing:
        out["text_changes"] = _text_changes(existing, items)
    if missing:
        out["no_transcript"] = missing
    return out


def transcript_summary(job_id: str, words: str | None = None) -> dict[str, Any]:
    """Transcript rút gọn: mỗi câu một dòng. words = id câu (vd s2.u3, cách nhau dấu phẩy): kèm mốc từng từ."""
    tr: Transcript = validate_file("transcript", job_dir(job_id) / "transcript.json")  # type: ignore[assignment]
    if words:
        utts = {u.id: (s, u) for s in tr.sources for u in s.utterances}
        out = {}
        for uid in (x.strip() for x in words.split(",")):
            if uid not in utts:
                raise VAError(f"Không có câu '{uid}' trong transcript.json")
            s, u = utts[uid]
            out[uid] = " ".join(f"{w.text}[{w.start:.2f}-{w.end:.2f}]" for w in s.words[u.word_start:u.word_end])
        return out
    res: dict[str, Any] = {}
    for s in tr.sources:
        info: dict[str, Any] = {"source": s.source, "duration": s.duration,
                                "utterances": [f"{u.id} | {u.start:.2f}–{u.end:.2f} | {u.text}" for u in s.utterances]}
        if s.gaps:
            info["gaps"] = ", ".join(f"{g.start:.2f}–{g.end:.2f}" for g in s.gaps)
        if s.events:
            info["events"] = ", ".join(f"{e.text} {e.start:.2f}–{e.end:.2f}" for e in s.events)
        res[s.id] = info
    return {"sources": res, "repeats": [f"{' ~ '.join(r.utterance_ids)} | {r.phrase}" for r in tr.repeats]}
