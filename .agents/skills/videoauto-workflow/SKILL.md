---
name: videoauto-workflow
description: Bắt đầu hoặc tiếp tục một video trong dự án VideoAuto. Dùng khi người dùng muốn làm video mới, tiếp tục job dở, hỏi trạng thái job, hoặc nói "làm video", "dựng video", "tiếp tục video".
---

# Quy trình làm video VideoAuto

Mọi thao tác đi qua CLI `uv run va` (chạy ở thư mục gốc dự án). Đọc AGENTS.md nếu chưa đọc.

## Đầu phiên

```
uv run va agent-id <claude|codex|antigravity|deepseek>
```
Giữ `agent_id` trả về cho cả phiên.

## Video mới

1. Hỏi người dùng muốn làm loại video nào (`uv run va pipelines`): motion, footage hay whiteboard. Không tự chọn.
2. Tạo job: `uv run va job new <pipeline> "<tên ngắn>" --agent <id>` (job tự được khoá cho bạn).
3. Vào vòng làm việc bên dưới.

## Tiếp tục job

1. `uv run va job list` để tìm job; job có `locked_by` là agent khác thì không đụng vào.
2. `uv run va claim <job> --agent <id>`.

## Vòng làm việc

```
uv run va next <job> --agent <id>
```
Kết quả JSON cho biết:
- `skill_path`: đọc skill này trước khi làm.
- `instructions`: việc phải làm.
- `produces`: file phải tạo (đường dẫn tuyệt đối).
- `schema`: JSON Schema của file đầu tiên trong `produces`.
- `command`: lệnh tool cần chạy (nếu có).
- `gate`: `user` = phải hỏi và chờ người dùng đồng ý.
- `finish_with`: lệnh kết thúc bước.
- `learn` (nếu có): người dùng đã tự sửa timeline. Làm skill **learn-from-edits** trước khi sửa tiếp hoặc báo xong video.

Làm xong thì chạy đúng `finish_with`. Nếu lệnh báo LỖI, đọc lỗi, sửa file, chạy lại. Không sửa state.json.

## Sửa lại bước cũ

```
uv run va step reopen <job> <step> --agent <id> --reason "<lý do>"
```
Các bước sau cũng quay về chưa làm và phải làm lại theo thứ tự.

## Kết thúc phiên

`uv run va release <job> --agent <id>`. Báo người dùng: job đang ở bước nào, file đầu ra ở đâu.
