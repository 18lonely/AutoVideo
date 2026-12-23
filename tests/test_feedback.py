"""Gom chỗ người dùng tự sửa: đúng người, đúng đợt, gộp theo kiểu, không hỏi lại phần đã học."""
import copy

import pytest

from helpers import timeline, write
from videoauto import editor, feedback, jobs
from videoauto import timeline as tl

A = "claude-fb01"


@pytest.fixture(autouse=True)
def notes(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "note_path", lambda j: tmp_path / f"{j}.md")
    return tmp_path


def new_job(title="Học"):
    jid = jobs.create_job("footage", title, A)["id"]
    data = timeline()
    data["tracks"].append({"id": "sfx", "kind": "audio", "items": [
        {"id": f"x{i}", "type": "audio", "start": i, "duration": 0.5, "src": f"w{i}.wav", "meta": {"reason": "nhấn chữ"}}
        for i in range(4)]})
    write(jobs.job_dir(jid), "timeline.json", data)
    return jid


def by_user(jid, *steps):
    """Người dùng lấy quyền, lưu lần lượt từng bước, rồi trả lại cho AI."""
    editor.take(jid, force=True)
    for change in steps:
        old = tl.load(jobs.job_dir(jid))
        new = copy.deepcopy(old)
        change({i["id"]: i for t in new["tracks"] for i in t["items"]}, new)
        tl.save(jid, editor.HUMAN, old, new, "chỉnh bằng tay")
    editor.give_back(jid)
    jobs.claim(jid, A)


def bigger(items, _):
    for i in ("t1", "t2"):
        items[i]["style"]["font_size"] = 90


def test_groups_net_changes_and_ignores_undone():
    jid = new_job()

    def try_red(items, _):
        items["t1"]["style"]["color"] = "#ff0000"

    def undo(items, _):
        del items["t1"]["style"]["color"]

    def drop_sfx(items, data):
        data["tracks"][-1]["items"] = [items["x0"]]

    tl.edit(jid, A, "bg1", ["color=#000000"])  # AI sửa: không phải bài học
    by_user(jid, try_red, undo, bigger, drop_sfx)
    [e] = feedback.job_feedback(jid)["edits"]
    assert e["changes"] == [
        "text (text) | style.font_size | (mặc định) → 90 | 2 mục",
        "audio (sfx) | xoá | " + "; ".join(f"w{i}.wav (AI chọn vì: nhấn chữ)" for i in (1, 2, 3)) + " | 3 mục"]


def test_ripple_is_one_note_but_single_move_is_kept():
    old = timeline()
    old["tracks"].append({"id": "sfx", "kind": "audio", "items": [
        {"id": f"x{i}", "type": "audio", "start": i + 1, "duration": 0.5, "src": "w.wav"} for i in range(5)]})
    new = copy.deepcopy(old)
    for i in new["tracks"][-1]["items"][:4]:
        i["start"] -= 0.4
        i["volume"] = 0.3  # đổi thêm thứ khác thì phần dời vẫn là dồn theo
    new["tracks"][-1]["items"][4]["start"] += 0.2
    rows, notes_ = feedback.changes(old, new)
    assert notes_ == ["4 mục cùng dời -0.4 giây (tự dồn theo chỗ cắt)"]
    assert [(r["id"], r["field"]) for r in rows] == [
        *((f"x{i}", "volume") for i in range(4)), ("x4", "start")]


def test_next_reminds_until_noted(notes):
    jid = new_job()
    assert "learn" not in jobs.describe_next(jid, A)
    by_user(jid, bigger)
    assert "learn-from-edits" in jobs.describe_next(jid, A)["learn"]
    mark = feedback.job_feedback(jid)["mark"]
    (notes / f"{jid}.md").write_text(f"# Phản hồi\n\n**{mark}**\n", encoding="utf-8")
    assert "learn" not in jobs.describe_next(jid, A)
    assert feedback.job_feedback(jid)["edits"] == []
    assert len(feedback.job_feedback(jid, everything=True)["edits"]) == 1


def test_only_new_edits_after_note(notes, monkeypatch):
    jid = new_job()
    by_user(jid, bigger)
    (notes / f"{jid}.md").write_text(feedback.job_feedback(jid)["mark"], encoding="utf-8")
    monkeypatch.setattr(tl, "now_iso", lambda: "2099-01-01T00:00:00+07:00")
    monkeypatch.setattr(jobs, "now_iso", lambda: "2099-01-01T00:00:00+07:00")

    def text(items, _):
        items["t1"]["text"] = "Chữ mới"

    by_user(jid, text)
    [e] = feedback.job_feedback(jid)["edits"]
    assert e["changes"] == ["text (text) | text | Dựng video tự động → Chữ mới | t1"]


def test_overview_finds_repeated_across_videos():
    a, b, c = new_job("A"), new_job("B"), new_job("C")
    by_user(a, bigger)
    by_user(b, bigger)
    got = feedback.overview()
    assert got["unread"] == {a: 1, b: 1} and c not in got["unread"]
    assert got["repeated"] == [f"text (text) | style.font_size | → 90 | 2 video: {', '.join(sorted((a, b)))}"]
