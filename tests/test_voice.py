"""Bước voice: gọi VoiceStudio (máy chủ giả), nối tiếng, căn mốc từ, phụ đề. Không tải model: whisper được thay bằng hàm giả."""
import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from helpers import BRIEF, PLATFORM, REVIEW, SCRIPT, write
from videoauto import captions, jobs, transcribe, voice
from videoauto.schemas import Word
from videoauto.util import VAError, read_json

A = "claude-vo01"
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")


def W(*spec):
    return [Word(text=t, start=s, end=e) for t, s, e in spec]


def test_align_keeps_script_text_and_fills_unmatched():
    heard = W(("mất", 0.1, 0.3), ("chín", 0.3, 0.5), ("mươi", 0.5, 0.7), ("khách", 0.9, 1.2))
    got, hit = voice.align(["Mất", "90%", "khách!"], heard, 0.1, 1.2)
    assert [(w.text, w.start, w.end) for w in got] == [("Mất", 0.1, 0.3), ("90%", 0.3, 0.9), ("khách!", 0.9, 1.2)]
    assert hit == [True, False, True]


@pytest.mark.parametrize("heard", [[], W(("a", 0.0, 0.2), ("d", 0.2, 0.4)), W(("d", 0.5, 0.6)), W(("a", 0.1, 0.9))])
def test_align_times_always_in_order(heard):
    got, _ = voice.align(["a", "b", "c", "d"], heard, 0.0, 1.0)
    marks = [x for w in got for x in (w.start, w.end)]
    assert marks == sorted(marks) and all(w.end > w.start for w in got)


def test_tokens_attach_lone_punctuation():
    assert voice._tokens("Đúng – sai ?") == ["Đúng –", "sai ?"]


@pytest.fixture
def studio(tmp_path, monkeypatch):
    """VoiceStudio giả: trả 1 giây tiếng bíp, ghi lại các yêu cầu."""
    wav = tmp_path / "bip.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=440:duration=1", str(wav)], check=True)
    calls = []

    class H(BaseHTTPRequestHandler):
        def _send(self, data):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/engines/tts":
                return self._send(b'{"active": "omnivoice"}')
            self._send(json.dumps({"voices": [
                {"voice_id": "alloy", "name": "Alloy", "type": "openai_alias"},
                {"voice_id": "p1", "name": "Giọng tôi", "type": "profile", "language": "vi"}],
                "engines": [{"id": "omnivoice", "display_name": "OmniVoice", "available": True, "preset_voices": []},
                            {"id": "kitten", "available": False, "preset_voices": ["Bella"]}]}).encode())

        def do_POST(self):
            calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self._send(wav.read_bytes())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(voice, "options", lambda: {"url": f"http://127.0.0.1:{srv.server_port}", "engine": "tts-1",
                                                   "pause_sec": 0.25})
    monkeypatch.setattr(transcribe, "_raw", lambda *a: (W(("cách", 0.2, 0.5)), []))
    monkeypatch.setattr(transcribe, "speech_spans", lambda *a: [(0.1, 0.9)])
    yield calls
    srv.shutdown()
    srv.server_close()


def job_at_voice():
    jid = jobs.create_job("motion", "Giọng", A)["id"]
    d = jobs.job_dir(jid)
    for name, data, ok in (("platform", PLATFORM, "user"), ("brief", BRIEF, "user"), ("script", SCRIPT, None),
                           ("script_review", REVIEW, "user")):
        write(d, f"{name}.json", data)
        jobs.complete_step(jid, name, A, approved_by=ok)
    return jid, d


@needs_ffmpeg
def test_voicestudio_to_captions(studio):
    jid, d = job_at_voice()
    assert voice.list_voices()["voices"] == [{"voice": "p1", "name": "Giọng tôi", "language": "vi"}]
    with pytest.raises(VAError, match="Chưa chọn giọng"):
        voice.make(jid, A)
    with pytest.raises(VAError, match="Không có giọng 'Bella'"):  # engine đó chưa dùng được
        voice.make(jid, A, voice="Bella")
    res = voice.make(jid, A, voice="p1", speed=1.1)
    assert [c["input"] for c in studio] == [s["text"] for s in SCRIPT["segments"]]
    assert studio[0]["voice"] == "p1" and studio[0]["language"] == "vi" and studio[0]["speed"] == 1.1
    assert res["duration"] == pytest.approx(2.25, abs=0.01)
    v = read_json(d / "voice.json")
    assert v["engine"] == studio[0]["model"] == "omnivoice"
    assert v["segments"][1]["start"] == pytest.approx(1.35, abs=0.01)  # câu 2: 1 s + nghỉ 0,25 + 0,1 lặng đầu
    assert res["listen_again"]

    # Đọc lại một câu: chỉ câu đó được gửi đi, giữ giọng và tốc độ cũ; chạy lại lần nữa không gửi gì
    voice.make(jid, A, redo=["s2"])
    assert len(studio) == 3 and studio[2]["input"] == SCRIPT["segments"][1]["text"] and "seed" in studio[2]
    assert studio[2]["speed"] == 1.1
    voice.make(jid, A)
    assert len(studio) == 3
    with pytest.raises(VAError, match="s9"):
        voice.make(jid, A, redo=["s9"])

    assert jobs.complete_step(jid, "voice", A)["step"] == "timeline"
    write(d, "timeline.json", {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": [
        {"id": "voice", "kind": "audio", "items": [
            {"id": "voice", "type": "audio", "src": "audio/voice.wav", "start": 0.5, "duration": 2.25}]}]})
    subs = captions.build(jid, A)
    assert subs["text"].replace(" / ", " ") == "Bạn đang dựng video sai cách? Đây là cách đúng"


@needs_ffmpeg
def test_own_recording(studio, tmp_path):
    jid, d = job_at_voice()
    with pytest.raises(VAError, match="không dùng chung"):
        voice.make(jid, A, file=str(tmp_path / "bip.wav"), voice="p1")
    voice.make(jid, A, file=str(tmp_path / "bip.wav"))
    assert not studio
    v = read_json(d / "voice.json")
    assert v["source"] == "file" and [s["id"] for s in v["segments"]] == ["s1", "s2"]
    assert v["segments"][0]["end"] <= v["segments"][1]["start"]


def test_studio_not_running(monkeypatch):
    monkeypatch.setattr(voice, "options", lambda: {"url": "http://127.0.0.1:9", "engine": "tts-1", "pause_sec": 0})
    assert voice.running() is False
    with pytest.raises(VAError, match="mở ứng dụng VoiceStudio"):
        voice.list_voices()
