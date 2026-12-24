"""Xem / sửa / so sánh timeline và sinh phụ đề mà không đọc, ghi lại cả file."""
import json
import subprocess
import sys
import threading
import time

import pytest

from helpers import timeline, write
from videoauto import assets, captions, jobs, media, render
from videoauto import timeline as tl
from videoauto.util import VAError, read_json

A = "claude-tl01"


@pytest.fixture
def job():
    st = jobs.create_job("footage", "Thử sửa", A)
    write(jobs.job_dir(st["id"]), "timeline.json", timeline())
    return st["id"]


def items(job):
    return {i["id"]: i for t in read_json(jobs.job_dir(job) / "timeline.json")["tracks"] for i in t["items"]}


def test_summary_one_line_per_item(job):
    s = tl.summary(job)
    assert s["duration"] == 4
    assert s["tracks"]["text (text)"][0] == ('t1 | 0.00–2.00s | text | "Dựng video tự động" | animation_in=pop | '
                                             'style={"stroke_width": 8}')
    assert tl.summary(job, item="t*")["items"][1]["track"] == "text"
    with pytest.raises(VAError, match="Không có track"):
        tl.summary(job, track="x")


def test_edit_changes_only_what_was_asked(job):
    before = items(job)
    res = tl.edit(job, A, "t1", ["start=0.5", "color=#FFD60A", "text=1000", "box.x=0.1", "box.y=0.1", "box.w=0.5", "box.h=0.2"])
    after = items(job)
    assert after["t1"]["start"] == 0.5 and after["t1"]["text"] == "1000"
    assert after["t1"]["style"] == {"stroke_width": 8, "color": "#FFD60A"}
    assert {k: v for k, v in after.items() if k != "t1"} == {k: v for k, v in before.items() if k != "t1"}
    assert len(res["changes"]) == 1 and "start 0 → 0.5" in res["changes"][0]
    tl.edit(job, A, "t1", ["color=null", "box=null"])
    assert items(job)["t1"]["style"] == {"stroke_width": 8} and "box" not in items(job)["t1"]


def test_edit_pattern_add_delete(job):
    tl.edit(job, A, "t*", ["font_size=70"])
    assert [items(job)[i]["style"]["font_size"] for i in ("t1", "t2")] == [70, 70]
    tl.edit(job, A, "k1", ["text=Chốt", "start=1", "duration=1", "component=KineticTitle", "type=component",
                           "props.style=rise"], add_to="text")
    assert items(job)["k1"]["props"] == {"text": "Chốt", "style": "rise"}
    tl.edit(job, A, "k1", [], delete=True)
    assert "k1" not in items(job)


@pytest.mark.parametrize("sets", [["start=-1"], ["fontsize=3"], ["start"], ["id=x"], []])
def test_bad_edit_leaves_file_untouched(job, sets):
    p = jobs.job_dir(job) / "timeline.json"
    before = p.read_bytes()
    with pytest.raises(VAError):
        tl.edit(job, A, "t1", sets)
    assert p.read_bytes() == before


def test_edit_needs_lock_and_open_step(job):
    with pytest.raises(VAError, match="không được ghi"):
        tl.edit(job, "codex-0001", "t1", ["start=1"])
    sf = jobs.job_dir(job) / "state.json"
    st = read_json(sf)
    st["steps"]["timeline"]["status"] = "done"
    sf.write_text(json.dumps(st), encoding="utf-8")
    with pytest.raises(VAError, match="step reopen"):
        tl.edit(job, A, "t1", ["start=1"])


def test_history_and_diff(job):
    tl.edit(job, A, "t1", ["start=1"])
    data = read_json(jobs.job_dir(job) / "timeline.json")
    data["tracks"][1]["items"].pop()  # agent sửa thẳng file, không qua lệnh
    write(jobs.job_dir(job), "timeline.json", data)
    assert tl.diff_versions(job)["changes"] == ['- t2 (text): "Tiếng Việt có dấu: ắ ổ ữ ệ"']
    tl.edit(job, A, "t1", ["start=0.2"])
    assert [h["label"] for h in tl.history(job)] == ["sửa trực tiếp file", "sửa t1", "sửa trực tiếp file", "sửa t1"]
    assert len(tl.diff_versions(job, since=1)["changes"]) == 2
    assert tl.diff_versions(job)["changes"] == ["~ t1: start 1 → 0.2"]


def test_dumps_roundtrip():
    data = timeline(image="a.png", audio="b.wav")
    data["tracks"].append({"id": "trống", "kind": "audio", "items": []})
    assert json.loads(tl.dumps(data)) == data


# ---------------------------------------------------------------- phụ đề

def w(text, start, end):
    return {"text": text, "start": start, "end": end}


@pytest.fixture
def talk(job):
    d = jobs.job_dir(job)
    words = [w("Bỏ", 0, 0.3), w("Xin", 1.0, 1.2), w("chào", 1.2, 1.5), w("Hộp", 1.5, 1.8), w("sợp", 1.8, 2.0),
             w("sệt", 2.0, 2.3), w("quà", 3.5, 3.7), w("Tết", 3.7, 4.0)]
    write(d, "transcript.json", {"gap_threshold_sec": 0.6, "split_pause_sec": 0.3, "sources": [
        {"id": "s1", "source": "input/a.mp4", "provider": "whisper", "model": "x", "language": "vi", "words": words,
         "utterances": [{"id": "s1.u1", "start": 0, "end": 4, "text": "…", "word_start": 1, "word_end": 3}],
         "gaps": [{"start": 0.3, "end": 1.0}]}]})
    clip = {"id": "c1", "type": "video", "src": "input/a.mp4", "start": 10, "duration": 3.2, "trim_start": 0.9}
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "main", "kind": "video", "items": [clip]},
        {"id": "ov", "kind": "overlay", "items": [{**clip, "id": "copy", "volume": 0}]}]})
    return job


def test_captions_follow_clips_and_keep_style(talk):
    res = captions.build(talk, A, ["font_size=66"], ["sợp sệt=xộc xệch"])
    assert res["text"] == "Xin chào / Hộp xộc xệch / quà Tết"
    c = items(talk)
    assert (c["c1_sub1"]["start"], c["c1_sub1"]["duration"]) == (10.1, 0.5)
    assert c["c1_sub2"]["props"]["words"][1] == {"t": "xộc", "s": 0.3, "e": 0.5}
    assert c["c1_sub3"]["start"] == 12.6
    # dời + tăng tốc clip rồi sinh lại: mốc mới, giữ kiểu chữ và chỗ sửa nghe nhầm
    tl.edit(talk, A, "c1", ["start=0", "playback_rate=2"])
    tl.edit(talk, A, "c1_sub3", ['props.words=[{"t":"SỬA TAY","s":0,"e":0.2}]'])
    res = captions.build(talk, A)
    assert res["text_changes"] == ["xệch SỬA TAY → xệch quà Tết"]
    c = items(talk)
    assert c["c1_sub1"]["start"] == 0.05 and c["c1_sub1"]["props"]["font_size"] == 66
    assert len([i for i in c if "_sub" in i]) == 3


def test_split_lines_balanced():
    ws = [{"t": str(i), "s": i / 10, "e": (i + 1) / 10} for i in range(11)]
    assert [len(x) for x in captions.split_lines(ws)] == [4, 4, 3]
    assert max(len(x) for x in captions.split_lines(ws, 3)) == 3


def _lines(text, n=captions.MAX_SYLLABLES):
    ws = [{"t": t, "s": i / 10, "e": (i + 1) / 10} for i, t in enumerate(text.split())]
    lines = captions.split_lines(ws, n, vietnamese=True)
    assert [w for x in lines for w in x] == ws  # không mất, không đổi thứ tự
    return [" ".join(w["t"] for w in x) for x in lines]


def test_split_lines_keeps_vietnamese_compounds():
    assert _lines("Vì họ nói về sản phẩm trước khi hỏi khách đang cần gì.") == [
        "Vì họ nói về", "sản phẩm trước khi hỏi", "khách đang cần gì."]
    long = "90% khách của doanh nghiệp luôn lựa chọn những sản phẩm chất lượng có thiết kế sang trọng"
    for n in (3, 4, 5):
        got = _lines(long, n)
        assert max(len(x.split()) for x in got) <= n
        for word in ("doanh nghiệp", "lựa chọn", "sản phẩm", "chất lượng", "thiết kế", "sang trọng"):
            assert any(word in x for x in got), (n, word, got)
    assert max(len(x.split()) for x in _lines(long, 1)) == 1


def test_transcript_summary(talk):
    s = captions.transcript_summary(talk)
    assert s["sources"]["s1"]["utterances"] == ["s1.u1 | 0.00–4.00 | …"] and s["sources"]["s1"]["gaps"] == "0.30–1.00"
    assert captions.transcript_summary(talk, "s1.u1") == {"s1.u1": "Xin[1.00-1.20] chào[1.20-1.50]"}


# ---------------------------------------------------------------- studio, khung hình, tìm asset

def test_studio_restages_when_timeline_changes(job, monkeypatch, capsys):
    d = jobs.job_dir(job)
    monkeypatch.setattr(render, "_studio_command", lambda d, p: [sys.executable, "-c", "import time; time.sleep(6)"])
    t = threading.Thread(target=render.studio, args=(job,))
    t.start()
    props = d / "work" / "props.json"

    def wait(ok):
        end = time.time() + 4
        while time.time() < end and not ok():
            time.sleep(0.05)
        assert ok()

    wait(lambda: len(tl.history(job)) == 1)
    (d / "timeline.json").write_text("{ghi dở", encoding="utf-8")
    time.sleep(0.8)
    new = timeline()
    new["tracks"][1]["items"][0]["start"] = 0.7
    write(d, "timeline.json", new)
    wait(lambda: read_json(props)["timeline"]["tracks"][1]["items"][0]["start"] == 0.7)
    t.join()
    err = capsys.readouterr().err
    assert "chưa nạp được" in err and "~ t1: start 0 → 0.7" in err


def test_contact_sheet(tmp_path):
    from PIL import Image
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=180x320:d=4:r=10", str(v)], check=True)
    assert len(media.contact_sheets(v, tmp_path, every_sec=0.25)) == 2  # 16 khung, 15 khung/ảnh
    one = media.contact_sheets(v, tmp_path, times=[0.5, 3])
    assert len(one) == 1 and Image.open(one[0]).width == 600
    with pytest.raises(VAError, match="nằm ngoài"):
        media.contact_sheets(v, tmp_path, times=[9])


@pytest.mark.parametrize("ext", ["mp4", "mkv"])
def test_contact_sheet_when_sound_outlasts_picture(tmp_path, ext):
    from PIL import Image
    v = tmp_path / f"v.{ext}"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=180x320:d=3:r=30",
                    "-f", "lavfi", "-i", "sine=440:duration=6", "-pix_fmt", "yuv420p", str(v)], check=True)
    sheets = media.contact_sheets(v, tmp_path, every_sec=1)
    assert Image.open(sheets[0]).width == 300 * 3  # giây 0, 1, 2: chỉ đoạn có hình
    with pytest.raises(VAError, match=r"\[4\] nằm ngoài phần có hình \(3\.00s\)"):
        media.contact_sheets(v, tmp_path, times=[1, 4])


def test_brief_search_rows():
    row = {"id": "a", "src": "asset:a", "path": "D:\\x\\Whoosh001.wav", "kind": "audio", "category": "audio/sfx",
           "tags": ["x"], "description": "Whoosh.", "duration": 1.0, "peak_time": 0.2, "flags": [], "thumb": "t.jpg"}
    assert assets.brief([row]) == [{"src": "asset:a", "name": "Whoosh001", "category": "audio/sfx",
                                    "description": "Whoosh.", "duration": 1.0, "peak_time": 0.2}]
