"""Đồng bộ một nguồn hướng dẫn/skill/MCP sang định dạng riêng của từng agent (config/agents.yaml)."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from .config import ROOT, load_yaml
from .util import VAError

MARKER = ".videoauto-generated"


def _cfg() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "agents.yaml")


def _tree_hashes(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    # Bỏ qua khác biệt CRLF/LF: git trên Windows (core.autocrlf) đổi kiểu xuống dòng của bản nguồn
    return {p.relative_to(root).as_posix(): hashlib.sha1(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and p.name != MARKER}


def _mcp_command() -> tuple[str, list[str]]:
    uv = shutil.which("uv")
    if not uv:
        raise VAError("Không tìm thấy uv trên PATH")
    # Không chạy va-mcp.exe: server giữ file .exe đó, uv không cài lại được gói và mọi lệnh `uv run va` sẽ lỗi.
    # --no-sync: mở server không cài lại gói khi agent khác đang dùng.
    return Path(uv).as_posix(), ["run", "--no-sync", "--project", ROOT.as_posix(),
                                 "python", "-m", "videoauto.mcp_server"]


def _render_mcp(fmt: str, name: str) -> str:
    cmd, args = _mcp_command()
    if fmt == "json-mcpServers":
        return json.dumps({"mcpServers": {name: {"command": cmd, "args": args}}}, indent=2) + "\n"
    if fmt == "codex-toml":
        arr = ", ".join(json.dumps(a) for a in args)
        return (f"# Sinh bởi `va agents sync`. Không sửa tay.\n[mcp_servers.{name}]\n"
                f"command = {json.dumps(cmd)}\nargs = [{arr}]\n")
    if fmt == "manual":
        return (f"# Kết nối MCP server VideoAuto với DeepSeek Harness\n\n"
                f"Sinh bởi `va agents sync`. Tài liệu chính thức của DeepSeek Harness chưa nêu đường dẫn file cấu hình MCP,\n"
                f"nên thêm thủ công trong giao diện (Settings → MCP / plugin MCP) với thông số:\n\n"
                f"- Tên: `{name}`\n- Kiểu: stdio\n- Command: `{cmd}`\n- Args: `{' '.join(args)}`\n\n"
                f"Không có MCP vẫn làm việc đầy đủ: mọi chức năng đều có qua CLI `uv run va ...` (xem AGENTS.md).\n")
    raise VAError(f"Định dạng MCP lạ: {fmt}")


def _sync_skills(src: Path, dest: Path) -> None:
    if dest.exists() and any(dest.iterdir()) and not (dest / MARKER).exists():
        raise VAError(f"{dest} đã có nội dung không do VideoAuto sinh ra; không ghi đè. Hãy chuyển skill đó vào {src}.")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    (dest / MARKER).write_text(f"Bản sao sinh tự động từ {src.relative_to(ROOT).as_posix()}. Sửa ở nguồn rồi chạy "
                               f"`va agents sync`.\n", encoding="utf-8")


def plan() -> list[tuple[Path, str | None]]:
    """Danh sách (đường dẫn, nội dung) cần sinh; nội dung None = thư mục skill sao chép."""
    cfg = _cfg()
    out: list[tuple[Path, str | None]] = []
    for target in cfg["targets"].values():
        if target.get("skills_copy_to"):
            out.append((ROOT / target["skills_copy_to"], None))
        for rel, content in (target.get("instruction_files") or {}).items():
            out.append((ROOT / rel, content))
        mcp = target.get("mcp")
        if mcp:
            out.append((ROOT / mcp["path"], _render_mcp(mcp["format"], cfg["mcp_server_name"])))
    return out


def sync() -> list[str]:
    cfg = _cfg()
    src = ROOT / cfg["canonical_skills_dir"]
    if not src.exists():
        raise VAError(f"Không có thư mục skill chuẩn {src}")
    done = []
    for path, content in plan():
        if content is None:
            _sync_skills(src, path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        done.append(path.relative_to(ROOT).as_posix())
    return done


def check() -> list[str]:
    """Trả về danh sách sai lệch (rỗng = mọi agent đang đồng bộ)."""
    cfg = _cfg()
    src = ROOT / cfg["canonical_skills_dir"]
    issues = []
    src_hashes = _tree_hashes(src)
    for path, content in plan():
        rel = path.relative_to(ROOT).as_posix()
        if content is None:
            if _tree_hashes(path) != src_hashes:
                issues.append(f"{rel} lệch với {cfg['canonical_skills_dir']} (chạy `va agents sync`; "
                              f"nếu ai đó sửa trong bản sao thì chuyển thay đổi về nguồn trước)")
        elif not path.exists() or path.read_text(encoding="utf-8") != content:
            issues.append(f"{rel} chưa sinh hoặc đã bị sửa tay (chạy `va agents sync`)")
    for skill_dir in sorted(p for p in src.iterdir() if p.is_dir()) if src.exists() else []:
        if not (skill_dir / "SKILL.md").exists():
            issues.append(f"{skill_dir.relative_to(ROOT).as_posix()} thiếu SKILL.md")
    return issues
