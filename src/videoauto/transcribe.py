"""Chép lời footage kèm mốc thời gian từng từ (bước transcript của pipeline footage).

Hai nguồn, cùng một định dạng đầu ra:
- `elevenlabs`: dịch vụ Scribe trên mạng (chính). Cần biến môi trường ELEVENLABS_API_KEY. Audio được gửi lên ElevenLabs.
- `whisper`: faster-whisper chạy trên máy (dự phòng, chậm trên CPU). Lần đầu tự tải model.

`auto` (mặc định) dùng elevenlabs khi có key, lỗi mạng thì chuyển sang whisper.
Sau khi có từ, tool kéo mốc từ về đúng chỗ có giọng (VAD), rồi tính: utterance (câu), khoảng lặng, cặp câu nói lặp
(take, cả trong một file lẫn giữa các file) để agent lập edit_plan. Tên riêng trong brief.keyterms giúp chép đúng.
File gốc không bị sửa; audio tách ra và kết quả thô được lưu trong work/transcribe/ để chạy lại không tốn phí.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import unicodedata
import urllib.error
import urllib.request
import uuid
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from .config import settings
from .jobs import check_agent_id, job_dir, log_event, require_lock
from .media import _bin, run
from .schemas import Brief, Gap, PlatformChoice, RepeatGroup, SourceTranscript, Transcript, Utterance, Word
from .util import VAError, read_json, write_json_atomic

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/speech-to-text"
LANG3 = {"vi": "vie", "en": "eng"}


def options() -> dict[str, Any]:
    cfg = settings().raw.get("transcribe", {})
    return {
        "provider": cfg.get("provider", "auto"),
        "elevenlabs_model": cfg.get("elevenlabs_model", "scribe_v2"),
        "whisper_model": cfg.get("whisper_model", "large-v3-turbo"),
        "gap_threshold_sec": float(cfg.get("gap_threshold_sec", 0.6)),
        "split_pause_sec": float(cfg.get("split_pause_sec", 0.3)),
    }


# ---------------------------------------------------------------- audio

def extract_audio(src: Path, dest_dir: Path) -> Path:
    """Tách audio mono 16 kHz FLAC (nhẹ để gửi đi, đủ cho nhận dạng giọng)."""
    st = src.stat()
    key = hashlib.sha1(f"{src.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]
    out = dest_dir / f"{src.stem}_{key}.flac"
    if out.exists():
        return out
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.flac")
    r = run([_bin("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vn",
             "-ac", "1", "-ar", "16000", "-c:a", "flac", str(tmp)])
    if r.returncode != 0 or not tmp.exists():
        raise VAError(f"Không tách được audio từ {src}: {r.stderr.strip()[:300]}")
    tmp.replace(out)
    return out


# ---------------------------------------------------------------- providers (trả về words, events thô)

def decode(audio: Path):
    """Giải mã audio thành mảng float32 mono 16 kHz bằng ffmpeg (không dùng PyAV: faster-whisper 1.2.1 lỗi với av >= 19)."""
    import numpy as np
    r = subprocess.run([_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-i", str(audio),
                        "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True)
    if r.returncode != 0:
        raise VAError(f"Không giải mã được {audio}: {r.stderr.decode('utf-8', 'replace')[:300]}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def _multipart(fields: list[tuple[str, str]], file_field: str, file_path: Path) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for k, v in fields:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
                 f'filename="{file_path.name}"\r\nContent-Type: audio/flac\r\n\r\n'.encode())
    parts.append(file_path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def parse_elevenlabs(data: dict[str, Any]) -> tuple[list[Word], list[Word]]:
    words, events = [], []
    for w in data.get("words", []):
        if w.get("start") is None or w.get("end") is None:
            continue
        text = (w.get("text") or "").strip()
        if not text:
            continue
        item = Word(text=text, start=w["start"], end=w["end"], speaker=w.get("speaker_id"))
        if w.get("type") == "word":
            words.append(item)
        elif w.get("type") == "audio_event":
            events.append(item)
    return words, events


def elevenlabs(audio: Path, language: str, model: str, keyterms: list[str]) -> tuple[list[Word], list[Word]]:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise VAError("Chưa có ELEVENLABS_API_KEY trong biến môi trường")
    fields = [("model_id", model), ("language_code", LANG3.get(language, language)),
              ("timestamps_granularity", "word"), ("tag_audio_events", "true"), ("diarize", "true")]
    fields += [("keyterms", k) for k in keyterms]
    body, ctype = _multipart(fields, "file", audio)
    req = urllib.request.Request(ELEVENLABS_URL, data=body, method="POST",
                                 headers={"xi-api-key": key, "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=900) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise VAError(f"ElevenLabs trả lỗi {e.code}: {detail}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ConnectionError(f"Không gọi được ElevenLabs: {e}") from e
    return parse_elevenlabs(data)


_whisper_models: dict[str, Any] = {}


def whisper(audio: Path, language: str, model: str, keyterms: list[str]) -> tuple[list[Word], list[Word]]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise VAError("Chưa cài faster-whisper: uv add faster-whisper (chạy trong terminal thật)") from e
    if model not in _whisper_models:
        _whisper_models[model] = WhisperModel(model, device="cpu", compute_type="int8")
    segments, _info = _whisper_models[model].transcribe(decode(audio), language=language, word_timestamps=True,
                                                        vad_filter=True, hotwords=", ".join(keyterms) or None)
    words = [Word(text=w.word.strip(), start=round(w.start, 3), end=round(w.end, 3))
             for seg in segments for w in (seg.words or []) if w.word.strip()]
    return words, []


def speech_spans(audio: Path) -> list[tuple[float, float]] | None:
    """Đoạn có giọng người theo VAD Silero (đi kèm faster-whisper), không phụ thuộc độ ồn nền. None nếu chưa cài."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except ImportError:
        return None
    ts = get_speech_timestamps(decode(audio), VadOptions(min_silence_duration_ms=250, speech_pad_ms=30))
    return [(round(t["start"] / 16000, 3), round(t["end"] / 16000, 3)) for t in ts]


# ---------------------------------------------------------------- phân tích

_SENTENCE_END = re.compile(r"[.!?…]$")
MIN_WORD = 0.05


def snap_to_speech(words: list[Word], spans: list[tuple[float, float]] | None,
                   duration: float | None) -> list[Word]:
    """Kéo mốc từ ra khỏi chỗ lặng mà VAD đo được. Whisper hay kéo dài từ trùm lên chỗ ngắt nghỉ, làm mất khoảng
    lặng và làm điểm cắt lệch. Lặng che đầu từ → dời start; che cuối từ → dời end; nằm gọn trong từ → coi như
    từ bị kéo dài phần đầu (kiểu sai hay gặp của Whisper) → dời start."""
    if not spans or not words:
        return words
    end = duration or max(spans[-1][1], words[-1].end)
    silences = [(a, b) for a, b in zip([0.0] + [e for _, e in spans], [s for s, _ in spans] + [end]) if b - a > 0]
    out = []
    for w in words:
        start, stop = w.start, w.end
        for s, e in silences:
            if e <= start or s >= stop:
                continue
            if s <= start:
                start = min(e, stop - MIN_WORD)
            elif e >= stop:
                stop = max(s, start + MIN_WORD)
            else:
                start = min(e, stop - MIN_WORD)
        out.append(w.model_copy(update={"start": round(start, 3), "end": round(stop, 3)}))
    return out


def build_utterances(words: list[Word], prefix: str, split_pause: float) -> list[Utterance]:
    """Tách câu khi ngắt nghỉ >= split_pause, hoặc hết câu (dấu chấm/hỏi) kèm ngắt >= 0,15 giây."""
    out: list[Utterance] = []
    start = 0
    for i in range(1, len(words) + 1):
        if i < len(words):
            pause = words[i].start - words[i - 1].end
            if pause < split_pause and not (_SENTENCE_END.search(words[i - 1].text) and pause >= 0.15):
                continue
        chunk = words[start:i]
        out.append(Utterance(id=f"{prefix}.u{len(out) + 1}", start=chunk[0].start, end=chunk[-1].end,
                             text=" ".join(w.text for w in chunk), word_start=start, word_end=i))
        start = i
    return out


def find_gaps(words: list[Word], gap: float, duration: float | None) -> list[Gap]:
    marks = [(0.0, words[0].start)] if words else []
    marks += [(a.end, b.start) for a, b in zip(words, words[1:])]
    if words and duration:
        marks.append((words[-1].end, duration))
    if not words and duration:
        marks = [(0.0, duration)]
    return [Gap(start=round(s, 3), end=round(e, 3)) for s, e in marks if e - s >= gap]


def _norm(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"\w+", text)


def similarity(a: str, b: str, min_run: int = 8) -> tuple[float, str]:
    """Độ giống của hai câu và cụm từ chung dài nhất. Lấy mức cao nhất trong 3 cách đo:
    tỉ lệ khớp từ; câu ngắn là phần mở đầu câu dài (nói vấp rồi nói lại); cụm chung >= min_run âm tiết (nói lại một đoạn).
    Cụm 6 âm tiết như "cung cấp quà tặng doanh nghiệp" hay trùng giữa các câu khác nhau, nên giữa hai file cần cụm dài
    hơn; trong cùng một file (nói lại ngay sau đó) thì cụm ngắn hơn đã đủ."""
    wa, wb = _norm(a), _norm(b)
    if not wa or not wb:
        return 0.0, ""
    sm = SequenceMatcher(None, wa, wb, autojunk=False)
    m = sm.find_longest_match(0, len(wa), 0, len(wb))
    phrase = " ".join(wa[m.a:m.a + m.size])
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    prefix = 0
    for x, y in zip(short, long_):
        if x != y:
            break
        prefix += 1
    restart = prefix / len(short) if len(short) >= 2 else 0.0
    run = m.size / min(len(short), 10) if m.size >= min_run else 0.0
    return round(min(1.0, max(sm.ratio(), restart, run)), 3), phrase


def find_repeats(sources: list[list[Utterance]], threshold: float = 0.6, window: int = 3) -> list[RepeatGroup]:
    """Cặp câu có thể là các take của cùng một lời: câu gần nhau trong một file, hoặc câu ở hai file khác nhau."""
    flat = [(si, ui, u) for si, utts in enumerate(sources) for ui, u in enumerate(utts)]
    out = []
    for i, (si, ui, u) in enumerate(flat):
        for sj, uj, v in flat[i + 1:]:
            if si == sj and uj - ui > window:
                continue
            score, phrase = similarity(u.text, v.text, min_run=5 if si == sj else 8)
            if score >= threshold:
                out.append(RepeatGroup(utterance_ids=[u.id, v.id], similarity=score, phrase=phrase))
    return out


def analyse(index: int, source: str, provider: str, model: str, language: str, duration: float | None,
            words: list[Word], events: list[Word], gap: float, split_pause: float,
            spans: list[tuple[float, float]] | None = None) -> SourceTranscript:
    sid = f"s{index + 1}"
    words = snap_to_speech(words, spans, duration)
    return SourceTranscript(id=sid, source=source, provider=provider, model=model, language=language,
                            duration=duration, words=words, events=events,
                            utterances=build_utterances(words, sid, split_pause),
                            gaps=find_gaps(words, gap, duration))


# ---------------------------------------------------------------- job

def _raw(audio: Path, language: str, provider: str, model: str, keyterms: list[str],
         cache: Path) -> tuple[list[Word], list[Word]]:
    kt = hashlib.sha1("|".join(keyterms).encode()).hexdigest()[:8] if keyterms else "none"
    cached = cache / f"{audio.stem}.{provider}.{model}.{language}.{kt}.json"
    if cached.exists():
        d = read_json(cached)
        return [Word(**w) for w in d["words"]], [Word(**w) for w in d["events"]]
    fn = elevenlabs if provider == "elevenlabs" else whisper
    words, events = fn(audio, language, model, keyterms)
    write_json_atomic(cached, {"words": [w.model_dump() for w in words], "events": [w.model_dump() for w in events]})
    return words, events


def transcribe(job_id: str, agent: str, provider: str | None = None) -> dict[str, Any]:
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    opts = options()
    provider = provider or opts["provider"]
    if provider not in ("auto", "elevenlabs", "whisper"):
        raise VAError("provider phải là auto | elevenlabs | whisper")
    if not (d / "ingest.json").exists():
        raise VAError("Chưa có ingest.json: chạy bước ingest trước")
    language = PlatformChoice.model_validate(read_json(d / "platform.json")).language
    keyterms = Brief.model_validate(read_json(d / "brief.json")).keyterms
    files = [f for f in read_json(d / "ingest.json")["files"] if f.get("audio")]
    if not files:
        raise VAError("ingest.json không có file nào có tiếng: không có gì để chép lời")
    auto = provider == "auto"
    if auto:
        provider = "elevenlabs" if os.environ.get("ELEVENLABS_API_KEY") else "whisper"
    work = d / "work" / "transcribe"
    sources, notes = [], []
    for i, f in enumerate(files):
        audio = extract_audio(Path(f["path"]), work)
        used = provider
        try:
            words, events = _raw(audio, language, used, opts[f"{used}_model"], keyterms, work)
        except ConnectionError as e:
            if not auto:
                raise VAError(str(e)) from e
            notes.append(f"{Path(f['path']).name}: {e}; chuyển sang whisper")
            used = "whisper"
            words, events = _raw(audio, language, used, opts["whisper_model"], keyterms, work)
        sources.append(analyse(i, f["path"], used, opts[f"{used}_model"], language, f.get("duration"),
                               words, events, opts["gap_threshold_sec"], opts["split_pause_sec"],
                               speech_spans(audio)))
    result = Transcript(gap_threshold_sec=opts["gap_threshold_sec"], split_pause_sec=opts["split_pause_sec"],
                        keyterms=keyterms, sources=sources, repeats=find_repeats([s.utterances for s in sources]))
    out = d / "transcript.json"
    write_json_atomic(out, result.model_dump())
    summary = [{"id": s.id, "source": s.source, "provider": s.provider, "words": len(s.words),
                "utterances": len(s.utterances), "gaps": len(s.gaps)} for s in sources]
    log_event(job_id, agent, "tool.transcribe", sources=summary, repeats=len(result.repeats), notes=notes)
    return {"written": str(out), "sources": summary, "repeat_pairs": len(result.repeats), "notes": notes}
