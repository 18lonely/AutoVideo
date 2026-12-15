# VideoAuto

Agent tự động dựng video, chạy được với **Claude Code, Codex, Antigravity, DeepSeek Harness**.
Hướng dẫn cho agent nằm trong [AGENTS.md](AGENTS.md). File này dành cho người dùng.

## Cài đặt (một lần mỗi máy)

Cần: Windows, [uv](https://docs.astral.sh/uv/), Node.js ≥ 22, ffmpeg.

```powershell
uv sync
npm install --prefix remotion
uv run va doctor
uv run va agents sync
```

`va doctor` báo thiếu gì (công cụ, GPU, ổ đĩa). Kết quả lưu ở `config/machine.json`.

## Dùng với từng agent

Mở thư mục `E:\VideoAuto` bằng agent rồi nói, ví dụ: *"Làm video mới"* hoặc *"Tiếp tục job ..."*.

| Agent | Hướng dẫn | Skill | MCP (tuỳ chọn) |
|---|---|---|---|
| Claude Code | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/` (bản sao) | `.mcp.json` (Claude sẽ hỏi bạn cho phép server `videoauto`) |
| Codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` |
| Antigravity | `AGENTS.md` | `.agents/skills/` | `.agents/mcp_config.json` |
| DeepSeek Harness | `AGENTS.md` (cần kiểm chứng) | `.agents/skills/` (cần kiểm chứng) | thêm tay theo `config/agents/deepseek-harness-mcp.md` |

MCP chỉ là tiện ích: mọi chức năng đều có qua lệnh `uv run va ...`, nên agent nào chạy được lệnh shell là dùng được.

## Lệnh hay dùng

```powershell
uv run va job list
uv run va job status <job>
uv run va studio <job>
uv run va agents check
uv run pytest
```

- `va job list`: xem các video.
- `va job status <job>`: xem từng bước và agent nào đã làm.
- `va studio <job>`: mở project trong Remotion Studio để xem và chỉnh timeline.
- `va agents check`: kiểm tra 4 agent đang dùng cùng bản hướng dẫn mới nhất.
- `pytest`: chạy kiểm thử.

## Kho tài nguyên

- Kho mới: `D:\VideoAssets` (xem `_HUONG_DAN.md` trong đó).
- Kho cũ: đường dẫn trong `config/settings.toml`.
- Agent chỉ đọc kho, không xoá, không di chuyển.
- Máy khác có đường dẫn khác thì tạo file `config/settings.local.toml` để ghi đè.
