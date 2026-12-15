"""File mẫu hợp lệ cho từng bước, dùng chung giữa các test."""
from __future__ import annotations

from pathlib import Path

from videoauto.schemas import REVIEW_CRITERIA
from videoauto.util import write_json_atomic

PLATFORM = {"platform_id": "tiktok", "language": "vi", "width": 1080, "height": 1920, "fps": 30,
            "aspect": "9:16", "target_duration_sec": 4, "approved_by_user": True}

BRIEF = {"topic": "Thử nghiệm", "audience": "Người làm video", "goal": "views", "style": "education",
         "duration_target_sec": 4}

SCRIPT = {
    "title": "Thử nghiệm", "language": "vi", "hook": "Bạn đang dựng video sai cách?",
    "segments": [
        {"id": "s1", "role": "hook", "text": "Bạn đang dựng video sai cách?", "on_screen_text": "Sai cách?"},
        {"id": "s2", "role": "payoff", "text": "Đây là cách đúng."},
    ],
    "payoff": "Cách đúng", "cta": "Theo dõi để xem tiếp",
}

REVIEW = {"criteria": {c: {"score": 8, "comment": "ok"} for c in REVIEW_CRITERIA},
          "total": 8, "verdict": "pass", "fixes": []}


def timeline(image: str | None = None, audio: str | None = None) -> dict:
    tracks = [
        {"id": "bg", "kind": "video", "items": [
            {"id": "bg1", "type": "color", "start": 0, "duration": 4, "style": {"color": "#1d3557"}}]},
        {"id": "text", "kind": "text", "items": [
            {"id": "t1", "type": "text", "start": 0, "duration": 2, "text": "Dựng video tự động",
             "animation_in": "pop", "style": {"stroke_width": 8}},
            {"id": "t2", "type": "text", "start": 2, "duration": 2, "text": "Tiếng Việt có dấu: ắ ổ ữ ệ",
             "animation_in": "slide-up", "animation_out": "fade", "style": {"position": "bottom"}}]},
    ]
    if image:
        tracks.insert(1, {"id": "fx", "kind": "overlay", "items": [
            {"id": "img1", "type": "image", "start": 1, "duration": 2, "src": image, "fit": "contain",
             "box": {"x": 0.3, "y": 0.35, "w": 0.4, "h": 0.25}, "animation_in": "zoom-in"}]})
    if audio:
        tracks.append({"id": "sfx", "kind": "audio", "items": [
            {"id": "a1", "type": "audio", "start": 0, "duration": 4, "src": audio, "volume": 0.5}]})
    return {"version": 1, "width": 1080, "height": 1920, "fps": 30, "tracks": tracks}


def write(job_dir: Path, name: str, data: dict) -> None:
    write_json_atomic(job_dir / name, data)
