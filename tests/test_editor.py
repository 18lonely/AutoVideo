"""Máy chủ của trình chỉnh sửa: quyền sửa, lưu, xung đột với AI, chặn trang web lạ."""
import json
import shutil
import subprocess

import pytest
from starlette.testclient import TestClient

from helpers import timeline, write
from videoauto import editor, jobs
from videoauto import timeline as tl
from videoauto.util import VAError, read_json

A = "claude-ed01"
BASE = "http://127.0.0.1:3210"
HEAD = {"origin": BASE}


@pytest.fixture
def job():
    jid = jobs.create_job("footage", "Thử giao diện", A)["id"]
    write(jobs.job_dir(jid), "timeline.json", timeline())
    return jid


@pytest.fixture
def web():
    return TestClient(editor.create_app(), base_url=BASE)


def post(web, path, body):
    return web.post(path, json=body, headers=HEAD)


def saved(job):
    return read_json(jobs.job_dir(job) / "timeline.json")


def test_edit_flow(web, job):
    path = f"/api/jobs/{job}"
    doc = web.get(path).json()
    assert doc["title"] == "Thử giao diện" and not doc["access"]["editable"]
    assert doc["access"]["holder"] == A and doc["access"]["holder_active"]
    new = json.loads(json.dumps(doc["timeline"]))
    new["tracks"][1]["items"][0].update(text="Chữ mới", start=0.5)

    # AI đang giữ: chưa xác nhận thì không lấy được quyền, không lưu được
    assert "giữ" in post(web, f"{path}/take", {}).json()["error"]
    assert post(web, f"{path}/save", {"base": doc["rev"], "timeline": new}).status_code == 400
    assert saved(job) == doc["timeline"]

    assert post(web, f"{path}/take", {"force": True}).json()["editable"]
    r = post(web, f"{path}/save", {"base": doc["rev"], "timeline": new}).json()
    assert saved(job)["tracks"][1]["items"][0]["text"] == "Chữ mới"
    assert web.get(f"{path}/staged").json()["timeline"]["tracks"][1]["items"][0]["start"] == 0.5
    h = web.get(f"{path}/history").json()
    assert h[0]["agent"] == editor.HUMAN and "Chữ mới" in h[0]["changes"][0]

    # bản cũ không ghi đè được bản mới; dữ liệu sai không được ghi
    assert post(web, f"{path}/save", {"base": doc["rev"], "timeline": doc["timeline"]}).status_code == 409
    bad = json.loads(json.dumps(new))
    bad["tracks"][1]["items"][0]["duration"] = -1
    assert post(web, f"{path}/save", {"base": r["rev"], "timeline": bad}).status_code == 400
    missing = json.loads(json.dumps(new))
    missing["tracks"][0]["items"].append({"id": "v", "type": "video", "src": "khong-co.mp4", "start": 0, "duration": 1})
    assert "Không tìm thấy file" in post(web, f"{path}/save", {"base": r["rev"], "timeline": missing}).json()["error"]
    assert saved(job) == new

    # trả lại thì AI làm tiếp được và giao diện thấy thay đổi của AI
    assert not post(web, f"{path}/release", {}).json()["mine"]
    jobs.claim(job, A)
    tl.edit(job, A, "t1", ["text=AI sửa"])
    assert web.get(f"{path}/rev").json()["rev"] != r["rev"]
    assert web.get(f"{path}/history").json()[0]["agent"] == A


def test_save_does_not_wait_for_media(web, job, monkeypatch):
    path = f"/api/jobs/{job}"
    post(web, f"{path}/take", {"force": True})
    doc = web.get(path).json()
    new = json.loads(json.dumps(doc["timeline"]))
    new["tracks"][1]["items"][0]["text"] = "Đã lưu"

    def broken(job_id):
        raise VAError("không có chỗ lặng")
    monkeypatch.setattr(editor, "stage", broken)
    assert post(web, f"{path}/save", {"base": doc["rev"], "timeline": new}).status_code == 200
    r = web.get(f"{path}/staged")
    assert r.status_code == 400 and "chỗ lặng" in r.json()["error"]
    # file không chuẩn bị được thì vẫn mở lại được để sửa
    again = web.get(path).json()
    assert again["timeline"] == new and again["staged"]["timeline"]


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js")
def test_timeline_model():
    """Dồn, tách, cắt clip: test viết cạnh mã giao diện, chạy bằng Node."""
    r = subprocess.run(["node", "--test", str(editor.UI_SRC / "model.test.ts")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout


def test_take_reopens_finished_timeline(web, job):
    d = jobs.job_dir(job)
    st = read_json(d / "state.json")
    for s in ("platform", "brief", "ingest", "transcript", "edit_plan", "timeline"):
        st["steps"][s] = {"status": "done"}
    st["current"] = "render_preview"
    write(d, "state.json", st)
    jobs.release(job, A)
    assert web.get(f"/api/jobs/{job}").json()["access"]["timeline_done"]
    assert post(web, f"/api/jobs/{job}/take", {}).json()["editable"]
    assert jobs.load_state(job)["current"] == "timeline"


def test_only_own_page_can_write_and_no_path_escape(web, job):
    take = f"/api/jobs/{job}/take"
    assert web.post(take, json={"force": True}).status_code == 403
    assert web.post(take, json={"force": True}, headers={"origin": "http://evil.test"}).status_code == 403
    assert web.post(take, content="{}", headers={**HEAD, "content-type": "text/plain"}).status_code == 403
    assert web.get("/api/jobs", headers={"host": "evil.test"}).status_code == 403
    d = jobs.job_dir(job)
    (d / "public" / "a.txt").write_text("0123456789")
    r = web.get(f"/media/{job}/a.txt", headers={"range": "bytes=2-4"})
    assert (r.status_code, r.text) == (206, "234")
    assert web.get(f"/media/{job}/..%2Fstate.json").status_code == 404
    assert jobs._read_lock(d)["agent"] == A


def test_job_list(web, job):
    [row] = web.get("/api/jobs").json()
    assert row["id"] == job and row["has_timeline"] and row["step"] == "Chọn nền tảng và ngôn ngữ"


def upload(web, job, name, data):
    return web.post(f"/api/jobs/{job}/upload?name={name}", content=data,
                    headers={**HEAD, "content-type": "application/octet-stream"})


def test_upload_wave_and_own_files(web, job, tmp_path):
    wav = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=440:duration=1", "-af",
                    "volume='if(lt(t,0.5),0,4)':eval=frame", str(wav)], check=True)
    data = wav.read_bytes()
    assert "giữ" in upload(web, job, "a.wav", data).json()["error"]  # AI đang giữ thì chưa thêm được
    post(web, f"/api/jobs/{job}/take", {"force": True})
    assert web.post(f"/api/jobs/{job}/upload?name=a.wav", content=data).status_code == 403
    media = jobs.job_dir(job) / "media"
    src = upload(web, job, "..%2F..%2FNhạc nền.wav", data).json()["src"]
    again = upload(web, job, "Nhạc nền.wav", data).json()["src"]
    assert src != again and {f"media/{p.name}" for p in media.iterdir()} == {src, again}
    assert upload(web, job, "x.exe", data).status_code == 400
    r = upload(web, job, "hong.mp4", b"khong phai video")
    assert r.status_code == 400 and r.json()["error"] == "File hỏng hoặc không phải video, ảnh, âm thanh"
    assert len(list(media.iterdir())) == 2  # file hỏng không để lại gì

    rows = web.get(f"/api/jobs/{job}/media").json()
    assert {r["src"] for r in rows} == {src, again} and rows[0]["kind"] == "audio" and rows[0]["duration"] == pytest.approx(1, abs=0.05)
    assert web.get(rows[0]["url"]).content == data
    assert web.get(f"/api/jobs/{job}/media/file?src=state.json").status_code == 404

    doc = web.get(f"/api/jobs/{job}").json()
    doc["timeline"]["tracks"].append({"id": "sfx", "kind": "audio", "items": [
        {"id": "a1", "type": "audio", "src": src, "start": 0, "duration": 1}]})
    r = post(web, f"/api/jobs/{job}/save", {"base": doc["rev"], "timeline": doc["timeline"]}).json()
    assert r["sources"][src]["audio"]
    w = web.get(f"/api/jobs/{job}/wave/a1").json()
    assert len(w["peaks"]) == pytest.approx(w["rate"], abs=2) and max(w["peaks"][:20]) == 0 and min(w["peaks"][30:45]) > 20
    assert web.get(f"/api/jobs/{job}/wave/t1").status_code == 400


def test_library_presets(web, monkeypatch):
    def fake(query, kind, limit):
        base = {"kind": kind, "path": "D:/kho/x.mp4", "id": "1", "src": "asset:1", "duration": 1.0}
        return [{**base, "category": c, "flags": f} for c, f in (
            ("video/transitions/light-leak", ["dark_bg"]), ("video/transitions/greenscreen", ["greenscreen"]),
            ("video/transitions/vehicle-swipe", ["alpha"]), ("video/footage/broll", ["dark_bg", "greenscreen"]),
            ("video/transitions/flash", []), ("video/overlays/particles", []),
            ("video/backgrounds-motion", ["dark_bg"]))]
    monkeypatch.setattr("videoauto.assets.search", fake)
    rows = web.get("/api/library?kind=video").json()
    assert [r["preset"] for r in rows] == [{"blend": "screen"}, {"chroma_key": {}}, {"transparent": True}, {},
                                            {"blend": "screen"}, {"blend": "screen"}, {}]
