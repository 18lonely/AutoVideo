"""Kiểm tra máy: công cụ, GPU, bộ mã hoá phần cứng, ổ đĩa. Kết quả lưu config/machine.json cho các tool khác."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .config import ROOT, settings
from .util import now_iso, write_json_atomic


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)


def _version(cmd: list[str]) -> str | None:
    if not shutil.which(cmd[0]):
        return None
    code, out = _run(cmd)
    return out.splitlines()[0] if code == 0 and out else None


def _gpus() -> list[dict[str, Any]]:
    code, out = _run(["powershell", "-NoProfile", "-Command",
                      "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json"])
    if code != 0 or not out:
        return []
    try:
        data = json.loads(out)
    except ValueError:
        return []
    data = data if isinstance(data, list) else [data]
    return [{"name": g.get("Name"), "vram_gb_reported": round((g.get("AdapterRAM") or 0) / 1024**3, 1)} for g in data]


def _nvidia() -> dict[str, Any]:
    if not shutil.which("nvidia-smi"):
        return {"usable": False, "detail": "không có nvidia-smi"}
    code, out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])
    if code != 0:
        return {"usable": False, "detail": out.splitlines()[0] if out else f"mã lỗi {code}"}
    name, _, mem = out.splitlines()[0].partition(",")
    return {"usable": True, "name": name.strip(), "memory": mem.strip()}


def _hw_encoders() -> dict[str, bool]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {}
    result = {}
    for enc in ("h264_nvenc", "h264_amf", "h264_qsv"):
        code, _ = _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=black:s=256x256:d=0.2", "-c:v", enc, "-f", "null", "-"], timeout=30)
        result[enc] = code == 0
    return result


def _disk_free_gb(path: Path) -> float | None:
    try:
        anchor = Path(path.anchor) if path.anchor else path
        return round(shutil.disk_usage(anchor).free / 1024**3, 1)
    except OSError:
        return None


def run_doctor(save: bool = True) -> dict[str, Any]:
    s = settings()
    tools = {
        "python": sys.version.split()[0],
        "uv": _version(["uv", "--version"]),
        "node": _version(["node", "--version"]),
        "ffmpeg": _version(["ffmpeg", "-hide_banner", "-version"]),
        "ffprobe": _version(["ffprobe", "-hide_banner", "-version"]),
        "git": _version(["git", "--version"]),
        "remotion_installed": (ROOT / "remotion" / "node_modules" / "remotion").exists(),
    }
    from . import voice, whiteboard
    nvidia = _nvidia()
    voicestudio = voice.running()
    encoders = _hw_encoders()
    report: dict[str, Any] = {
        "checked_at": now_iso(),
        "tools": tools,
        "gpus": _gpus(),
        "nvidia_cuda": nvidia,
        "hw_encoders": encoders,
        "voicestudio": {"url": voice.options()["url"], "running": voicestudio},
        "recommended_encoder": next((e for e in ("h264_nvenc", "h264_amf", "h264_qsv") if encoders.get(e)), "libx264"),
        "whiteboard_installed": whiteboard.installed(),
        "paths": {
            "asset_root": {"path": str(s.asset_root), "exists": s.asset_root.exists(),
                           "free_gb": _disk_free_gb(s.asset_root)},
            "legacy_asset_roots": [{"path": str(p), "exists": p.exists()} for p in s.legacy_asset_roots],
            "jobs_dir": {"path": str(s.jobs_dir), "free_gb": _disk_free_gb(s.jobs_dir)},
        },
    }
    problems = []
    for k in ("uv", "node", "ffmpeg", "ffprobe"):
        if not tools[k]:
            problems.append(f"Thiếu {k}")
    if not tools["remotion_installed"]:
        problems.append("Chưa cài Remotion: npm install --prefix remotion")
    if not s.asset_root.exists():
        problems.append(f"Không thấy kho asset {s.asset_root}")
    if not nvidia["usable"]:
        problems.append("Không dùng được GPU NVIDIA/CUDA: vẽ tay sẽ chạy CPU (chậm)")
    if not voicestudio:
        problems.append("VoiceStudio chưa chạy: chưa tạo được giọng đọc AI (mở ứng dụng, hoặc cài theo README)")
    report["problems"] = problems
    if save:
        write_json_atomic(ROOT / "config" / "machine.json", report)
    return report
