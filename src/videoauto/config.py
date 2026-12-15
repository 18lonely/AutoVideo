from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .util import VAError


def _find_root() -> Path:
    env = os.environ.get("VIDEOAUTO_ROOT")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[2]


ROOT = _find_root()


def _deep_merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (ROOT / p)


@dataclass(frozen=True)
class Settings:
    root: Path
    asset_root: Path
    legacy_asset_roots: list[Path]
    jobs_dir: Path
    memory_dir: Path
    lock_stale_minutes: int
    ignore_extensions: list[str] = field(default_factory=list)
    ignore_dirs: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@lru_cache(maxsize=1)
def settings() -> Settings:
    data: dict[str, Any] = {}
    for name in ("settings.toml", "settings.local.toml"):
        p = ROOT / "config" / name
        if p.exists():
            data = _deep_merge(data, tomllib.loads(p.read_text(encoding="utf-8")))
    paths = data.get("paths", {})
    assets = data.get("assets", {})
    legacy = paths.get("legacy_asset_roots", [])
    if "VIDEOAUTO_LEGACY_ROOTS" in os.environ:  # dùng cho test: chuỗi phân cách bằng ';', rỗng = không có
        legacy = [x for x in os.environ["VIDEOAUTO_LEGACY_ROOTS"].split(";") if x]
    return Settings(
        root=ROOT,
        asset_root=_resolve(os.environ.get("VIDEOAUTO_ASSET_ROOT") or paths.get("asset_root", "D:/VideoAssets")),
        legacy_asset_roots=[_resolve(x) for x in legacy],
        jobs_dir=_resolve(os.environ.get("VIDEOAUTO_JOBS_DIR") or paths.get("jobs_dir", "jobs")),
        memory_dir=_resolve(paths.get("memory_dir", "memory")),
        lock_stale_minutes=int(data.get("locks", {}).get("stale_minutes", 30)),
        ignore_extensions=[e.lower() for e in assets.get("ignore_extensions", [])],
        ignore_dirs=list(assets.get("ignore_dirs", [])),
        raw=data,
    )


def load_yaml(path: Path) -> Any:
    if not path.exists():
        raise VAError(f"Không tìm thấy file cấu hình: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def platforms_config() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "platforms.yaml")
