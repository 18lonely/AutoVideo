"""Bước transcript / edit_plan của pipeline footage. Không gọi mạng, không tải model: provider được thay bằng hàm giả."""
import shutil
import subprocess

import pytest

from helpers import BRIEF, PLATFORM, write
from videoauto import jobs, media, transcribe
from videoauto.schemas import EditPlan, Word
from videoauto.util import VAError, read_json

A = "claude-tr01"


def words(spec):
    """spec: [(text, start, end), ...]"""
    return [Word(text=t, start=s, end=e) for t, s, e in spec]


# Người nói vấp ở câu đầu, nói lại, rồi lặng 2 giây trước câu cuối
SAMPLE = words([
    ("Hôm", 0.9, 1.1), ("nay", 1.1, 1.3), ("mình", 1.3, 1.5),
    ("Hôm", 2.4, 2.6), ("nay", 2.6, 2.8), ("mình", 2.8, 3.0), ("sẽ", 3.0, 3.2), ("chỉ", 3.2, 3.4),
    ("bạn", 3.4, 3.6), ("dựng", 3.6, 3.8), ("video.", 3.8, 4.2),
    ("Bắt", 6.2, 6.4), ("đầu", 6.4, 6.6), ("nhé!", 6.6, 7.0),
])


def test_utterances_gaps_and_repeats():
    utts = transcribe.build_utterances(SAMPLE, "s1", split_pause=0.3)
    assert [u.text for u in utts] == ["Hôm nay mình", "Hôm nay mình sẽ chỉ bạn dựng video.", "Bắt đầu nhé!"]
    assert [u.id for u in utts] == ["s1.u1", "s1.u2", "s1.u3"]
    assert (utts[1].word_start, utts[1].word_end) == (3, 11)
    gaps = transcribe.find_gaps(SAMPLE, 0.6, duration=8.0)
    assert [(g.start, g.end) for g in gaps] == [(0.0, 0.9), (1.5, 2.4), (4.2, 6.2), (7.0, 8.0)]
    reps = transcribe.find_repeats([utts])
    assert [r.utterance_ids for r in reps] == [["s1.u1", "s1.u2"]]


def test_sentence_end_splits_on_short_pause():
    ws = words([("Xong.", 0, 0.5), ("Tiếp", 0.7, 1.0), ("theo", 1.0, 1.2)])
    assert len(transcribe.build_utterances(ws, "s1", split_pause=0.3)) == 2


def test_snap_to_speech_removes_stretched_silence():
    # Whisper kéo "Ở" trùm lên chỗ lặng 10.78–11.27 và kéo "3" sang cả phần lặng cuối
    ws = words([("3", 10.0, 10.56), ("Ở", 10.56, 11.42), ("đây", 11.42, 11.6), ("nhé", 11.6, 12.5)])
    spans = [(9.6, 10.78), (11.27, 12.1)]
    snapped = transcribe.snap_to_speech(ws, spans, duration=13.0)
    assert [(w.start, w.end) for w in snapped] == [(10.0, 10.56), (11.27, 11.42), (11.42, 11.6), (11.6, 12.1)]
    utts = transcribe.build_utterances(snapped, "s1", split_pause=0.3)
    assert [u.text for u in utts] == ["3", "Ở đây nhé"]
    assert transcribe.snap_to_speech(ws, None, 13.0) == ws


def test_similarity_and_cross_file_repeats():
    assert transcribe.similarity("Bắt đầu nhé", "Hôm nay mình sẽ chỉ bạn")[0] < 0.3
    assert transcribe.similarity("Xin chào các bạn", "xin chào, các bạn!")[0] == 1.0
    assert transcribe.similarity("Hôm nay", "Hôm nay mình sẽ nói về giá")[0] == 1.0  # vấp rồi nói lại
    # Chỉ chung cụm 5 từ thông dụng: không phải take
    assert transcribe.similarity("Bên em là đơn vị cung cấp quà tặng doanh nghiệp lâu năm uy tín",
                                 "Sói Gift chuyên cung cấp quà tặng doanh nghiệp với giá tốt nhất")[0] < 0.6
    a = transcribe.build_utterances(words([("Và", 0, .2), ("điểm", .2, .4), ("đặc", .4, .6), ("biệt", .6, .8),
                                           ("của", .8, 1), ("bên", 1, 1.2), ("em", 1.2, 1.4)]), "s1", 0.3)
    b = transcribe.build_utterances(words([("Và", 0, .2), ("điểm", .2, .4), ("đặc", .4, .6), ("biệt", .6, .8),
                                           ("của", .8, 1), ("bên", 1, 1.2), ("em", 1.2, 1.4), ("là", 1.4, 1.6)]),
                                    "s2", 0.3)
    reps = transcribe.find_repeats([a, b])
    assert reps[0].utterance_ids == ["s1.u1", "s2.u1"] and reps[0].phrase == "và điểm đặc biệt của bên em"


def test_parse_elevenlabs_response():
    data = {"language_code": "vie", "text": "Chào (cười)", "words": [
        {"text": "Chào", "type": "word", "start": 0.1, "end": 0.4, "speaker_id": "speaker_0", "logprob": -0.1},
        {"text": " ", "type": "spacing", "start": 0.4, "end": 0.5, "logprob": 0},
        {"text": "(cười)", "type": "audio_event", "start": 0.5, "end": 1.2, "logprob": 0},
        {"text": "x", "type": "word", "start": None, "end": None, "logprob": 0},
    ]}
    ws, events = transcribe.parse_elevenlabs(data)
    assert [(w.text, w.speaker) for w in ws] == [("Chào", "speaker_0")]
    assert [e.text for e in events] == ["(cười)"]


def test_edit_plan_schema():
    clip = {"id": "c1", "src": "a.mp4", "source_in": 2.3, "source_out": 4.4}
    plan = EditPlan.model_validate({"clips": [clip], "broll": [
        {"id": "b1", "clip_id": "c1", "offset": 0.5, "duration": 1.5, "query": "bàn phím"}]})
    assert abs(plan.duration() - 2.1) < 1e-9
    bad = [
        {"clips": [{**clip, "source_out": 2.0}]},
        {"clips": [clip], "broll": [{"id": "b1", "clip_id": "c9", "offset": 0, "duration": 1, "query": "x"}]},
        {"clips": [clip], "broll": [{"id": "b1", "clip_id": "c1", "offset": 1, "duration": 3, "query": "x"}]},
        {"clips": [clip], "broll": [{"id": "b1", "clip_id": "c1", "offset": 0, "duration": 1}]},
        {"clips": [clip, clip]},
    ]
    for data in bad:
        with pytest.raises(ValueError):
            EditPlan.model_validate(data)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_footage_job_transcript_step(tmp_path, monkeypatch):
    clip = tmp_path / "quay thử.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=8",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=8", "-shortest", str(clip)], check=True)
    calls = []

    def fake(audio, language, model, keyterms):
        calls.append((audio.suffix, language, keyterms))
        return SAMPLE, []

    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setattr(transcribe, "whisper", fake)
    monkeypatch.setattr(transcribe, "speech_spans", lambda audio: None)

    st = jobs.create_job("footage", "Footage thử", A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    write(d, "platform.json", PLATFORM)
    jobs.complete_step(jid, "platform", A, approved_by="user")
    write(d, "brief.json", {**BRIEF, "inputs": [str(clip)], "keyterms": ["Sói Gift"]})
    jobs.complete_step(jid, "brief", A, approved_by="user")
    media.ingest(jid, A)
    jobs.complete_step(jid, "ingest", A)

    res = transcribe.transcribe(jid, A)  # auto, không có key → whisper (giả)
    assert res["sources"][0]["provider"] == "whisper" and res["repeat_pairs"] == 1
    assert calls == [(".flac", "vi", ["Sói Gift"])]
    transcribe.transcribe(jid, A)  # lần 2 lấy từ cache, không gọi lại
    assert len(calls) == 1
    data = read_json(d / "transcript.json")
    assert data["sources"][0]["source"] == str(clip)
    assert data["sources"][0]["gaps"][-1]["end"] == pytest.approx(8.0, abs=0.1)
    nxt = jobs.complete_step(jid, "transcript", A)
    assert nxt["step"] == "edit_plan" and nxt["skill"] == "footage-editing"

    with pytest.raises(VAError, match="provider"):
        transcribe.transcribe(jid, A, provider="google")

