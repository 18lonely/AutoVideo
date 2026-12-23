"""Video vẽ tay: biến ảnh minh hoạ của từng đoạn kịch bản thành clip bàn tay vẽ (pipeline whiteboard).

Dùng công cụ whiteboard-animation-vi (github.com/letuandat131/whiteboard-animation-vi), cài riêng trong tools/whiteboard/ vì nó
cần PyTorch và các phiên bản thư viện khác dự án. Mã và ảnh bàn tay của công cụ không đưa vào git của dự án.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import ROOT
from .jobs import check_agent_id, job_dir, log_event, require_lock
from .media import _bin, run
from .schemas import PlatformChoice, Scenes, Script, Voice, Whiteboard, validate_file
from .util import VAError, read_json, write_json_atomic

REPO = "https://github.com/letuandat131/whiteboard-animation-vi.git"
COMMIT = "7c750e629819fc53d8de76cd8c13b2d78e7b4f41"
TORCH = ["torch==2.8.0", "torchvision==0.23.0"]
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
DRAW_SHARE = 0.7  # vẽ xong ở 70% thời lượng đoạn, phần còn lại giữ hình
MAX_DRAW_SEC = 12.0
HAND_SCALE = 0.55  # cỡ gốc của công cụ che gần nửa khung dọc


# ---------------------------------------------------------------- cài đặt

def tool_dir() -> Path:
    return ROOT / "tools" / "whiteboard"


def _python() -> Path:
    return tool_dir() / ".venv" / "Scripts" / "python.exe"


def installed() -> bool:
    return _python().exists() and (tool_dir() / "assets" / "v181d" / "model.safetensors").exists()


def _step(cmd: list[str], cwd: Path) -> None:
    print("> " + " ".join(cmd), flush=True)
    if subprocess.run(cmd, cwd=cwd).returncode != 0:
        raise VAError(f"Cài công cụ vẽ tay lỗi ở lệnh: {' '.join(cmd)}. Chạy lại lệnh cài sẽ làm tiếp từ chỗ dở.")


def install() -> dict[str, Any]:
    """Tải khoảng 1 GB. Dùng PyTorch bản CUDA nếu máy có GPU NVIDIA dùng được, không thì bản CPU."""
    from .doctor import _nvidia
    git, uv = shutil.which("git"), shutil.which("uv")
    if not git or not uv:
        raise VAError("Cần git và uv trên PATH")
    d = tool_dir()
    if not (d / ".git").exists():
        d.mkdir(parents=True, exist_ok=True)
        _step([git, "init", "-q"], d)
    _step([git, "fetch", "-q", "--depth", "1", REPO, COMMIT], d)
    _step([git, "checkout", "-q", "--force", COMMIT], d)
    cuda = _nvidia()["usable"]
    if not _python().exists():
        _step([uv, "venv", "-q", "--python", "3.12", ".venv"], d)
    py = str(_python())
    _step([uv, "pip", "install", "--python", py, *TORCH, "--index-url",
           f"https://download.pytorch.org/whl/{'cu128' if cuda else 'cpu'}"], d)
    # gradio chỉ dùng cho giao diện web của công cụ
    reqs = [r for r in (d / "requirements.txt").read_text(encoding="utf-8").split()
            if not r.startswith(("gradio", "torch"))]
    _step([uv, "pip", "install", "--python", py, *reqs], d)
    _step([py, "scripts/download_model.py"], d)
    return {"installed": installed(), "path": str(d), "device": "cuda" if cuda else "cpu"}


# ---------------------------------------------------------------- ảnh của từng đoạn

def scenes_dir(d: Path) -> Path:
    return d / "input" / "scenes"


def _script(d: Path) -> Script:
    return validate_file("script", d / "script.json")  # type: ignore[return-value]


def collect(job_id: str, agent: str) -> dict[str, Any]:
    """Ghép ảnh người dùng bỏ vào input/scenes/ (tên file = id đoạn, vd s1.png) với kịch bản, ghi scenes.json."""
    from PIL import Image, UnidentifiedImageError
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    segs = _script(d).segments
    size = PlatformChoice.model_validate(read_json(d / "platform.json"))
    folder = scenes_dir(d)
    folder.mkdir(parents=True, exist_ok=True)
    files = {p.stem.lower(): p for p in sorted(folder.iterdir()) if p.suffix.lower() in IMAGES}
    missing = [s.id for s in segs if s.id.lower() not in files]
    if missing:
        raise VAError(f"Còn thiếu ảnh cho đoạn: {', '.join(missing)}. Nhờ người dùng bỏ ảnh vào {folder}, đặt tên theo id đoạn "
                      f"(ví dụ {missing[0]}.png)")
    rows, notes = [], []
    for s in segs:
        p = files[s.id.lower()]
        try:
            with Image.open(p) as im:
                w, h = im.size
        except (UnidentifiedImageError, OSError) as e:
            raise VAError(f"{p.name} không phải ảnh đọc được") from e
        rows.append({"segment_id": s.id, "image": p.relative_to(d).as_posix(), "width": w, "height": h})
        if (w > h) != (size.width > size.height) and w != h:
            notes.append(f"{p.name}: ảnh {w}x{h} khác hướng khung {size.width}x{size.height}, sẽ có khoảng trắng lớn")
        elif min(w / size.width, h / size.height) < 0.5:
            notes.append(f"{p.name}: ảnh {w}x{h} nhỏ, phóng lên sẽ mờ")
    data = Scenes.model_validate({"scenes": rows})
    write_json_atomic(d / "scenes.json", data.model_dump())
    extra = sorted(set(files) - {s.id.lower() for s in segs})
    if extra:
        notes.append(f"Ảnh không khớp đoạn nào, bỏ qua: {', '.join(files[x].name for x in extra)}")
    log_event(job_id, agent, "tool.scenes", scenes=len(rows), notes=notes)
    return {"written": str(d / "scenes.json"), "scenes": len(rows), "notes": notes}


# ---------------------------------------------------------------- render nét vẽ

def slots(d: Path, fps: int) -> list[tuple[str, float, float]]:
    """(id đoạn, giây bắt đầu, thời lượng). Có giọng đọc thì hình đổi đúng lúc sang câu mới, không có thì theo kịch bản."""
    segs = _script(d).segments
    if (d / "voice.json").exists():
        voice: Voice = validate_file("voice", d / "voice.json")  # type: ignore[assignment]
        at = {s.id: s.start for s in voice.segments}
        lost = [s.id for s in segs if s.id not in at]
        if lost or len(at) != len(segs):
            raise VAError(f"voice.json không khớp script.json (đoạn {', '.join(lost) or 'thừa'}): chạy lại `va voice`")
        edges = [0.0, *(at[s.id] for s in segs[1:]), voice.duration]
    else:
        no = [s.id for s in segs if not s.est_duration_sec]
        if no:
            raise VAError(f"Chưa có giọng đọc, và đoạn {', '.join(no)} chưa có est_duration_sec trong script.json")
        edges = [0.0]
        for s in segs:
            edges.append(edges[-1] + s.est_duration_sec)  # type: ignore[operator]
    frames = [*(round(e * fps) for e in edges[:-1]), math.ceil(edges[-1] * fps - 1e-6)]  # clip cuối phủ hết giọng
    return [(s.id, round(a / fps, 4), round((b - a) / fps, 4)) for s, a, b in zip(segs, frames, frames[1:])]


def _draw(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gọi công cụ trong môi trường riêng của nó."""
    if not installed():
        raise VAError("Chưa cài công cụ vẽ tay: `uv run va whiteboard install` (tải khoảng 1 GB, hỏi người dùng trước)")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    r = subprocess.run([str(_python()), "-P", str(Path(__file__).with_name("whiteboard_worker.py"))], env=env, cwd=tool_dir(),
                       input=json.dumps({"tool": str(tool_dir()), "items": items}).encode("utf-8"), capture_output=True)
    if r.returncode != 0:
        raise VAError(f"Vẽ tay lỗi: {r.stderr.decode('utf-8', 'replace').strip()[-800:]}")
    return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines() if x.startswith("{")]


def _hold(src: Path, seconds: float, frames: int, out: Path) -> None:
    """Giữ khung cuối cho đủ thời lượng đoạn (nhanh hơn nhiều so với để công cụ vẽ từng khung đứng yên)."""
    tmp = out.with_suffix(".tmp.mp4")
    r = run([_bin("ffmpeg"), "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf",
             f"tpad=stop_mode=clone:stop_duration={seconds + 1:.3f}", "-frames:v", str(frames), "-c:v", "libx264",
             "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)])
    if r.returncode != 0:
        raise VAError(f"Không ghép được clip vẽ tay: {r.stderr.strip()[-300:]}")
    tmp.replace(out)


def draw(job_id: str, agent: str, hand: bool = True) -> dict[str, Any]:
    """Vẽ tay mọi ảnh trong scenes.json, khớp thời lượng từng đoạn. Đoạn không đổi thì dùng lại clip cũ."""
    agent = check_agent_id(agent)
    require_lock(job_id, agent)
    d = job_dir(job_id)
    scenes: Scenes = validate_file("scenes", d / "scenes.json")  # type: ignore[assignment]
    images = {s.segment_id: d / s.image for s in scenes.scenes}
    p = PlatformChoice.model_validate(read_json(d / "platform.json"))
    work = d / "work" / "whiteboard"
    work.mkdir(parents=True, exist_ok=True)
    todo, clips, holds = [], [], []
    for seg, start, dur in slots(d, p.fps):
        img = images.get(seg)
        if img is None or not img.exists():
            raise VAError(f"Thiếu ảnh của đoạn {seg}: chạy lại `va scenes {job_id}`")
        drawing = round(max(min(dur * DRAW_SHARE, MAX_DRAW_SEC), min(dur, 0.5)), 3)
        settings = {"duration": drawing, "draw_percent": 100.0, "width": p.width, "height": p.height, "fit": "contain",
                    "fps": p.fps, "quality": 18, "show_hand": hand, "hand_scale": HAND_SCALE}
        key = hashlib.sha1(img.read_bytes() + json.dumps([COMMIT, settings]).encode()).hexdigest()[:10]
        raw = work / f"{seg}-{key}.draw.mp4"
        clip = work / f"{seg}-{key}-{round(dur * p.fps)}.mp4"
        if not raw.exists():
            todo.append({"image": str(img), "out": str(raw), "settings": settings})
        holds.append((raw, dur, round(dur * p.fps), clip))
        clips.append({"segment_id": seg, "src": clip.relative_to(d).as_posix(), "start": start, "duration": dur})
    done = _draw(todo) if todo else []
    for raw, dur, frames, clip in holds:
        if not clip.exists():
            _hold(raw, dur, frames, clip)
    result = Whiteboard.model_validate({"clips": clips, "duration": round(clips[-1]["start"] + clips[-1]["duration"], 4)})
    write_json_atomic(d / "whiteboard.json", result.model_dump())
    log_event(job_id, agent, "tool.whiteboard", clips=len(clips), drawn=len(done))
    return {"written": str(d / "whiteboard.json"), "duration": result.duration, "drawn": len(done),
            "draw_seconds": {Path(x["out"]).name.split("-")[0]: x["seconds"] for x in done},
            "clips": [f"{c['segment_id']} | {c['start']:.2f}–{c['start'] + c['duration']:.2f} | {c['src']}" for c in clips]}
