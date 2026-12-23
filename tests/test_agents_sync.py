"""Đồng bộ skill/MCP cho các agent và tool MCP."""
import asyncio

from videoauto import agents_sync, mcp_server


def test_skill_hash_ignores_line_endings_only(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d, data in ((a, b"x\r\ny\r\n"), (b, b"x\ny\n")):
        d.mkdir()
        (d / "SKILL.md").write_bytes(data)
    assert agents_sync._tree_hashes(a) == agents_sync._tree_hashes(b)
    (b / "SKILL.md").write_bytes(b"x\nz\n")
    assert agents_sync._tree_hashes(a) != agents_sync._tree_hashes(b)


def test_mcp_command_does_not_lock_va_mcp_exe():
    _, args = agents_sync._mcp_command()
    assert "va-mcp" not in args and "--no-sync" in args


def test_mcp_has_ingest_tool(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_server.media, "ingest", lambda job, agent: tmp_path / job / agent)
    assert "ingest" in {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert mcp_server.ingest("j", "a") == {"written": str(tmp_path / "j" / "a")}
