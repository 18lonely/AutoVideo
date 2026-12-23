"""Giọng đọc cho kịch bản (bước voice của pipeline motion, whiteboard).

Hai nguồn, cùng một định dạng đầu ra:
- VoiceStudio chạy trên máy (http://127.0.0.1:3900), gọi qua API kiểu OpenAI: mỗi segment một lần, lưu lại trong
  work/voice/ nên sửa một câu chỉ phải đọc lại câu đó.
- File người dùng tự thu (`file`).

Sau đó nghe lại bằng faster-whisper trên máy để lấy mốc từng từ, nhưng giữ đúng chữ trong script.json.
Ghi audio/voice.wav, voice.json (mốc từng segment) và transcript.json (mốc từng từ, để `va captions` làm phụ đề).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import urllib.error
import urllib.request
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from . import transcribe
from .config import settings
from .jobs import check_agent_id, job_dir, log_event, require_lock
from .media import _bin, run
from .schemas import Brief, PlatformChoice, Script, ScriptSegment, Transcript, Voice, VoiceSegment, Word, validate_file
from .util import VAError, read_json, write_json_atomic

RATE = 48000
OUT = "audio/voice.wav"
LOW_MATCH = 0.7  # máy nghe lại khớp ít hơn mức này thì nhắc nghe kiểm tra
MIN_WORD = 0.05


def options() -> dict[str, Any]:
    cfg = settings().raw.get("voice", {})
    return {"url": cfg.get("url", "http://127.0.0.1:3900").rstrip("/"), "engine": cfg.get("engine", "tts-1"),
            "pause_sec": float(cfg.get("pause_sec", 0.25))}


# ---------------------------------------------------------------- VoiceStudio

def _call(path: str, body: dict[str, Any] | None = None, timeout: float = 30) -> bytes:
    url = options()["url"]
    headers = {"Content-Type": "application/json"}
    if os.environ.get("OMNIVOICE_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['OMNIVOICE_API_KEY']}"
    req = urllib.request.Request(url + path, headers=headers,
                                 data=json.dumps(body).encode("utf-8") if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise VAError(f"VoiceStudio trả lỗi {e.code}: {e.read().decode('utf-8', 'replace')[:500]}") from e
    except OSError as e:
        raise VAError(f"Không gọi được VoiceStudio ở {url} ({e}). Nhờ người dùng mở ứng dụng VoiceStudio rồi chạy lại; "
                      f"chưa cài thì xem README, mục Giọng đọc AI.") from e


def running() -> bool:
    try:
        _call("/.well-known/voicestudio-speech", timeout=2)
        return True
    except VAError:
        return False


def list_voices() -> dict[str, Any]:
    """Giọng để người dùng chọn: giọng đã tạo trong VoiceStudio (clone, thiết kế) và giọng có sẵn của engine đang dùng được."""
    data = json.loads(_call("/v1/audio/voices", timeout=60))
    return {
        "voices": [{"voice": v["voice_id"], "name": v["name"], "language": v.get("language")}
                   for v in data["voices"] if v.get("type") == "profile"],
        "engines": [{"engine": e["id"], "name": e.get("display_name"), "device": e.get("effective_device"),
                     "preset_voices": e.get("preset_voices") or []}
                    for e in data["engines"] if e.get("available")],
    }


def _check_voice(voice: str, engine: str) -> None:
    """VoiceStudio có thể lặng lẽ đọc bằng giọng mặc định khi tên giọng sai, nên kiểm tra trước."""
    if voice == "default":
        return
    known = list_voices()
    names = [x for v in known["voices"] for x in (v["voice"], v["name"])]
    names += [p for e in known["engines"] if engine == e["engine"] for p in e["preset_voices"]]
    if voice not in names:
        raise VAError(f"Không có giọng '{voice}' trong VoiceStudio. Xem `va voices` rồi hỏi người dùng chọn.")


def _speak(seg: ScriptSegment, voice: str, engine: str, speed: float, language: str, seed: int | None,
           work: Path) -> Path:
    body: dict[str, Any] = {"model": engine, "input": seg.text, "voice": voice, "speed": speed, "language": language,
                            "response_format": "wav"}
    if seg.emotion and seg.emotion != "neutral":
        body["instructions"] = seg.emotion
    if seed is not None:
        body["seed"] = seed
    key = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    out = work / f"{key}.wav"
    if not out.exists():
        work.mkdir(parents=True, exist_ok=True)
        raw = work / f"{key}.raw"
        raw.write_bytes(_call("/v1/audio/speech", body, timeout=1800))  # lần đầu phải nạp model, CPU đọc chậm
        _to_wav(raw, out)
        raw.unlink()
    return out


# ---------------------------------------------------------------- audio

def _to_wav(src: Path, out: Path) -> None:
    """WAV 48 kHz mono 16 bit."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.wav")
    r = run([_bin("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "1",
             "-ar", str(RATE), "-c:a", "pcm_s16le", str(tmp)])
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise VAError(f"Không đọc được tiếng trong {src}: {r.stderr.strip()[-300:]}")
    tmp.replace(out)


def _duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def join(parts: list[Path], pause: float, out: Path) -> list[float]:
    """Nối các file theo thứ tự, nghỉ `pause` giây ở giữa. Trả giây bắt đầu của từng file."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.wav")
    starts, n = [], 0
    gap = round(pause * RATE)
    with wave.open(str(tmp), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        for i, p in enumerate(parts):
            if i:
                w.writeframes(b"\0\0" * gap)
                n += gap
            starts.append(n / RATE)
            with wave.open(str(p), "rb") as r:
                w.writeframes(r.readframes(r.getnframes()))
                n += r.getnframes()
    tmp.replace(out)
    return starts


# ---------------------------------------------------------------- mốc từng từ

def _tokens(text: str) -> list[str]:
    """Từ của kịch bản; dấu đứng riêng (–, ...) nhập vào từ trước."""
    out: list[str] = []
    for t in text.split():
        if transcribe._norm(t) or not out:
            out.append(t)
        else:
            out[-1] += f" {t}"
    return out


def align(tokens: list[str], heard: list[Word], start: float, end: float) -> tuple[list[Word], list[bool]]:
    """Gán mốc của lời máy nghe được cho chữ trong kịch bản. Từ không khớp (số, tên riêng) thì chia theo độ dài chữ
    vào khoảng giữa hai từ khớp gần nhất. Trả thêm từ nào khớp."""
    a = ["".join(transcribe._norm(t)) for t in tokens]
    b = ["".join(transcribe._norm(w.text)) for w in heard]
    times: list[tuple[float, float] | None] = [None] * len(tokens)
    for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(m.size):
            times[m.a + k] = (heard[m.b + k].start, heard[m.b + k].end)
    hit = [t is not None for t in times]
    i = 0
    while i < len(tokens):
        if times[i] is not None:
            i += 1
            continue
        j = next((k for k in range(i, len(tokens)) if times[k] is not None), len(tokens))
        lo = times[i - 1][1] if i else start  # type: ignore[index]
        hi = times[j][0] if j < len(tokens) else end  # type: ignore[index]
        need = MIN_WORD * (j - i)
        if hi - lo < need:  # không còn chỗ: lấy bớt nửa sau của từ trước, nửa đầu của từ sau
            if i:
                s, e = times[i - 1]  # type: ignore[misc]
                lo = (s + e) / 2
                times[i - 1] = (s, lo)
            if j < len(tokens):
                s, e = times[j]  # type: ignore[misc]
                hi = max(hi, (s + e) / 2)
                times[j] = (hi, max(e, hi))
        hi = max(hi, lo)
        size = [max(1, len(x)) for x in a[i:j]]
        at = lo
        for k, n in zip(range(i, j), size):
            step = (hi - lo) * n / sum(size)
            times[k] = (at, at + step)
            at += step
        i = j
    return [Word(text=t, start=round(s, 3), end=round(e, 3))
            for t, (s, e) in zip(tokens, times)], hit  # type: ignore[misc]


def _listen(wav: Path, language: str, keyterms: list[str], work: Path) -> tuple[list[Word], float, float]:
    """Lời máy nghe được trong file và chỗ bắt đầu / kết thúc có tiếng nói."""
    flac = transcribe.extract_audio(wav, work)
    heard, _ = transcribe._raw(flac, language, "whisper", transcribe.options()["whisper_model"], keyterms, work)
    spans = transcribe.speech_spans(flac)
    heard = transcribe.snap_to_speech(heard, spans, _duration(wav))
    return heard, *((spans[0][0], spans[-1][1]) if spans else (0.0, _duration(wav)))


# ---------------------------------------------------------------- job

def make(job_id: str, agent: str, voice: str | None = None, engine: str | None = None, speed: float | None = None,
         pause: float | None = None, redo: list[str] | None = None, file: str | None = None) -> dict[str, Any]:
    """Tạo giọng đọc cho script.json. Bỏ trống voice/engine/speed/pause thì giữ như lần trước (voice.json)."""
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    script: Script = validate_file("script", d / "script.json")  # type: ignore[assignment]
    language = PlatformChoice.model_validate(read_json(d / "platform.json")).language
    keyterms = Brief.model_validate(read_json(d / "brief.json")).keyterms
    segs = [s for s in script.segments if s.text.strip()]
    if not segs:
        raise VAError("script.json không có lời thoại nào để đọc")
    if file and (voice or engine or speed or pause is not None or redo):
        raise VAError("--file là tiếng đã thu sẵn, không dùng chung với --voice/--engine/--speed/--pause/--redo")
    out, work, heard_dir = d / OUT, d / "work" / "voice", d / "work" / "transcribe"

    seeds: dict[str, int | None] = {}
    pieces: list[tuple[Path, float, list[ScriptSegment]]]
    if file:
        src = Path(file)
        if not src.exists():
            raise VAError(f"Không có file: {src}")
        _to_wav(src, out)
        pieces = [(out, 0.0, segs)]
        info: dict[str, Any] = {"source": "file"}
    else:
        old = read_json(d / "voice.json") if (d / "voice.json").exists() else {}
        old = old if old.get("source") == "voicestudio" else {}
        voice = voice or old.get("voice")
        if not voice:
            raise VAError("Chưa chọn giọng: chạy `va voices`, hỏi người dùng chọn, rồi thêm --voice <giọng>")
        engine = engine or old.get("engine") or options()["engine"]
        speed = speed or old.get("speed") or 1.0
        if not 0.25 <= speed <= 4:
            raise VAError("--speed phải từ 0.25 đến 4")
        pause = pause if pause is not None else old.get("pause_sec", options()["pause_sec"])
        if pause < 0:
            raise VAError("--pause không được âm")
        unknown = set(redo or []) - {s.id for s in segs}
        if unknown:
            raise VAError(f"--redo: không có segment {', '.join(sorted(unknown))} trong script.json")
        seeds = {s["id"]: s.get("seed") for s in old.get("segments", [])}
        seeds.update({sid: secrets.randbelow(2**31) for sid in redo or []})
        if engine == "tts-1":  # ghi tên engine thật: sau này đổi engine trong ứng dụng thì câu đọc lại vẫn cùng giọng
            engine = json.loads(_call("/engines/tts", timeout=60))["active"]
        _check_voice(voice, engine)
        parts = [_speak(s, voice, engine, speed, language, seeds.get(s.id), work) for s in segs]
        starts = join(parts, pause, out)
        pieces = [(p, at, [s]) for p, at, s in zip(parts, starts, segs)]
        info = {"source": "voicestudio", "voice": voice, "engine": engine, "speed": speed, "pause_sec": pause}

    words: list[Word] = []
    rows: list[VoiceSegment] = []
    for wav, at, group in pieces:
        heard, first, last = _listen(wav, language, keyterms, heard_dir)
        toks = [(s, _tokens(s.text)) for s in group]
        aligned, hit = align([t for _, ts in toks for t in ts], heard, first, last)
        aligned = [w.model_copy(update={"start": round(w.start + at, 3), "end": round(w.end + at, 3)}) for w in aligned]
        words += aligned
        i = 0
        for s, ts in toks:
            mine, ok = aligned[i:i + len(ts)], hit[i:i + len(ts)]
            i += len(ts)
            rows.append(VoiceSegment(id=s.id, text=s.text, start=mine[0].start, end=mine[-1].end,
                                     match=round(sum(ok) / len(ok), 2), seed=seeds.get(s.id),
                                     heard=" ".join(w.text for w in heard) if len(group) == 1 else ""))

    total = round(_duration(out), 3)
    opts = transcribe.options()
    source = transcribe.analyse(0, OUT, "whisper", opts["whisper_model"], language, total, words, [],
                                opts["gap_threshold_sec"], opts["split_pause_sec"])
    write_json_atomic(d / "transcript.json", Transcript(
        gap_threshold_sec=opts["gap_threshold_sec"], split_pause_sec=opts["split_pause_sec"], keyterms=keyterms,
        sources=[source]).model_dump())
    result = Voice(audio=OUT, duration=total, segments=rows, **info)
    write_json_atomic(d / "voice.json", result.model_dump())
    check = [f"{r.id} | kịch bản: {r.text}" + (f" | máy nghe: {r.heard}" if r.heard else "")
             for r in rows if r.match < LOW_MATCH]
    log_event(job_id, agent, "tool.voice", **info, duration=total, segments=len(rows), check=len(check))
    return {"written": str(d / "voice.json"), "audio": str(out), "duration": total,
            "segments": [f"{r.id} | {r.start:.2f}–{r.end:.2f} | khớp {r.match:.0%} | {r.text}" for r in rows],
            "listen_again": check}
