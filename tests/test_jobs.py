import json
from datetime import datetime, timedelta

import pytest

from helpers import BRIEF, PLATFORM, write
from videoauto import jobs
from videoauto.util import VAError

A = "claude-aaaa"
B = "codex-bbbb"


def new_job():
    st = jobs.create_job("motion", "Video thử nghiệm", A)
    return st["id"], jobs.job_dir(st["id"])


def test_agent_id_format():
    assert jobs.new_agent_id("codex").startswith("codex-")
    with pytest.raises(VAError):
        jobs.new_agent_id("gpt")
    with pytest.raises(VAError, match="Thiếu --agent"):
        jobs.check_agent_id(None)


def test_first_step_is_platform_and_order_enforced():
    jid, d = new_job()
    nxt = jobs.describe_next(jid, A)
    assert nxt["step"] == "platform" and nxt["gate"] == "user"
    with pytest.raises(VAError, match="Sai thứ tự"):
        jobs.complete_step(jid, "brief", A)


def test_requires_files_schema_and_user_gate():
    jid, d = new_job()
    with pytest.raises(VAError, match="chưa tạo đủ file"):
        jobs.complete_step(jid, "platform", A, approved_by="user")
    write(d, "platform.json", {**PLATFORM, "fps": 0})
    with pytest.raises(VAError, match="sai schema"):
        jobs.complete_step(jid, "platform", A, approved_by="user")
    write(d, "platform.json", PLATFORM)
    with pytest.raises(VAError, match="cần người dùng duyệt"):
        jobs.complete_step(jid, "platform", A)
    nxt = jobs.complete_step(jid, "platform", A, approved_by="user")
    assert nxt["step"] == "brief"


def test_lock_blocks_other_agent_and_expires():
    jid, d = new_job()
    write(d, "platform.json", PLATFORM)
    with pytest.raises(VAError, match="đang được agent"):
        jobs.claim(jid, B)
    with pytest.raises(VAError, match="không được ghi"):
        jobs.complete_step(jid, "platform", B, approved_by="user")
    lock = json.loads((d / ".lock").read_text(encoding="utf-8"))
    lock["heartbeat"] = (datetime.now().astimezone() - timedelta(hours=2)).isoformat()
    (d / ".lock").write_text(json.dumps(lock), encoding="utf-8")
    assert jobs.claim(jid, B)["agent"] == B
    events = [e["event"] for e in jobs.read_events(jid)]
    assert "lock.taken_over" in events


def test_release_then_other_agent_can_claim():
    jid, _ = new_job()
    with pytest.raises(VAError, match="Khoá đang thuộc về"):
        jobs.release(jid, B)
    jobs.release(jid, A)
    assert jobs.claim(jid, B)["agent"] == B


def test_skip_only_optional_and_reopen_resets_later_steps():
    jid, d = new_job()
    write(d, "platform.json", PLATFORM)
    jobs.complete_step(jid, "platform", A, approved_by="user")
    with pytest.raises(VAError, match="bắt buộc"):
        jobs.skip_step(jid, "brief", A, "không cần")
    write(d, "brief.json", BRIEF)
    jobs.complete_step(jid, "brief", A, approved_by="user")
    nxt = jobs.reopen_step(jid, "platform", A, "đổi nền tảng")
    assert nxt["step"] == "platform"
    st = jobs.load_state(jid)
    assert st["steps"]["brief"]["status"] == "pending"
    assert st["current"] == "platform"
