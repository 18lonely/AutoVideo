"""Chấm chất lượng: điểm phản ánh đúng chỗ khác nhau, ghi kết quả, và tìm chỗ sai quy trình."""
import copy
import json

import pytest

from helpers import BRIEF, PLATFORM, write
from videoauto import evals, jobs, style
from videoauto.util import VAError, append_jsonl

A = "codex-ev01"
SAY = ["hôm nay mình chỉ bạn cách gói quà", "bước một chọn hộp vừa với món quà", "bước hai gấp giấy cho thật phẳng tay",
       "bước ba buộc nơ rồi cắt chéo đuôi", "theo dõi để xem thêm mẹo hay nhé"]


def measured(lines=SAY, dur=30.0, cuts=20.0, sat=0.4):
    return {"duration": dur, "rhythm": {"cuts_per_min": cuts, "shot_median_sec": 2}, "sheets": [],
            "colour": {"brightness": 0.5, "contrast": 0.2, "saturation": sat, "warmth": 0.1},
            "sound": {"words_per_sec": 4.0, "text": [f"{i}.0–{i}.9 | {x}" for i, x in enumerate(lines)]} if lines else None}


def test_same_video_is_100():
    r = evals.compare(measured(), measured())
    assert r["total"] == 100 and r["dropped"] == r["extra"] == []


def test_each_score_moves_for_its_own_reason():
    ref = measured()
    missing = evals.compare(measured(SAY[:2] + SAY[3:]), ref)
    assert missing["dropped"] == [SAY[2]] and not missing["extra"] and missing["scores"]["words_kept"] < 92
    swapped = evals.compare(measured([SAY[3], *SAY[:3], SAY[4]]), ref)
    assert swapped["scores"]["words_kept"] == 100 and swapped["scores"]["order"] < 85 and not swapped["dropped"]
    slow = evals.compare(measured(cuts=5.0), ref)
    assert slow["scores"]["rhythm"] == 25 and slow["scores"]["order"] == 100
    assert evals.compare(measured(sat=0.8), ref)["scores"]["colour"] == 60
    # nghe nhầm một chữ không bị coi là bỏ câu
    heard = evals.compare(measured([SAY[0].replace("gói", "gối"), *SAY[1:]]), ref)
    assert not heard["dropped"] and heard["total"] > 97
    assert not evals.compare(measured(), measured([*SAY, "2027 rồi"]))["dropped"]  # mẩu quá ngắn thì không báo


def test_video_without_speech():
    r = evals.compare(measured(None), measured(None))
    assert r["total"] == 100 and set(r["scores"]) == {"duration", "rhythm", "colour"}
    assert evals.compare(measured(None), measured())["scores"]["words_kept"] == 0


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setattr(evals, "evals_dir", lambda: tmp_path / "evals")
    (tmp_path / "raw").mkdir()
    (tmp_path / "final").mkdir()
    write(tmp_path / "evals" / "cases", "goi-qua.json", {"raw": str(tmp_path / "raw"), "final": str(tmp_path / "final"),
                                                         "platform": PLATFORM, "brief": BRIEF})
    return tmp_path


def test_run_a_case(case, monkeypatch):
    with pytest.raises(VAError, match="đúng 1 video"):
        evals.start("goi-qua", A)
    (case / "final" / "ban-dung.mp4").write_bytes(b"x")
    with pytest.raises(VAError, match="Có: goi-qua"):
        evals.start("khac", A)
    jid = evals.start("goi-qua", A)["job"]
    d = jobs.job_dir(jid)
    assert jobs.describe_next(jid, A)["step"] == "ingest"
    assert json.loads((d / "brief.json").read_text(encoding="utf-8"))["inputs"] == [str(case / "raw")]
    assert evals.process(jid)["problems"] == []  # nền tảng, brief duyệt sẵn trong bài
    with pytest.raises(VAError, match="qa"):
        evals.score(jid, A)

    st = jobs.load_state(jid)
    st["steps"]["qa"]["status"] = "done"
    write(d, "state.json", st)
    (d / "renders" / "preview.mp4").write_bytes(b"x")
    mine = measured(SAY[:3])
    monkeypatch.setattr(style, "measure", lambda src, name, lang: measured() if "ban-dung" in src else mine)
    first = evals.score(jid, A, "lần đầu")
    assert first["previous_total"] is None and first["dropped"] == SAY[3:]
    mine = measured()
    assert evals.score(jid, A, "sau khi sửa skill")["previous_total"] == first["total"]
    rows = evals.report()["goi-qua"]
    assert "lần đầu" in rows[0] and "| 100.0 (+" in rows[1] and "words_kept +" in rows[1]
    assert evals._results()[0]["agents"] == ["codex"]


def test_only_eval_jobs_are_scored():
    with pytest.raises(VAError, match="không phải bài kiểm tra"):
        evals.score(jobs.create_job("footage", "Thường", A)["id"], A)


def test_process_problems():
    jid = jobs.create_job("motion", "Quy trình", A)["id"]
    log = jobs.job_dir(jid) / "events.jsonl"
    log.unlink()

    def ev(clock, event, agent=A, **kw):
        append_jsonl(log, {"at": f"2026-12-23T{clock}+07:00", "agent": agent, "event": event, **kw})

    ev("10:00:00", "job.created")
    ev("10:05:00", "step.done", step="platform", approved_by="user", note="")  # người dùng có thời gian trả lời
    ev("10:05:03", "step.done", step="brief", approved_by="user", note="")
    ev("10:20:00", "tool.render.done", preview=True)
    ev("10:20:10", "tool.qa", passed=False)
    ev("10:21:00", "step.done", step="qa", note="đã xem 12 khung")
    ev("10:21:05", "tool.render.start", preview=False)
    got = evals.process(jid)["problems"]
    assert [next(k for k in ("sau 3 giây", "báo lỗi", "bản cuối chỉ sau 5") if k in p) for p in got] == ["sau 3 giây", "báo lỗi", "bản cuối chỉ sau 5"]

    copy_ok = copy.deepcopy(got)
    ev("10:30:00", "step.reopened", step="timeline")
    ev("10:40:00", "tool.render.done", preview=True)
    ev("10:41:00", "tool.qa", passed=True)
    ev("10:42:00", "step.done", step="qa", note="đã xem khung")
    ev("10:50:00", "tool.render.start", preview=False)
    ev("10:55:00", "tool.render.done", preview=False)
    ev("10:55:02", "tool.qa", passed=True)
    ev("10:55:05", "step.done", step="render_final", approved_by="user", note="")
    assert evals.process(jid)["problems"] == copy_ok  # làm lại đúng thì không thêm lỗi mới
    assert list(evals.process_all()) == [jid]
