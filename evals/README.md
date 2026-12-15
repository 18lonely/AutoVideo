# Bộ kiểm thử chất lượng (evals)

Dùng để (1) kiểm tra 4 agent chạy cùng một quy trình, (2) chấm điểm khi agent tự cải tiến skill.

Giai đoạn 0 có:
- `uv run pytest`: kiểm thử máy trạng thái job, khoá, schema.
- `tests/test_e2e_render.py`: tạo job motion, đi qua mọi bước bằng file mẫu, render và QA thật (chạy khi có Remotion + ffmpeg).

Kế hoạch (giai đoạn 6):
- `cases/<ten>/`: brief + đầu vào + tiêu chí chấm, lấy từ các cặp RAW / bản dựng trong `D:\VideoAssets\eval`.
- Kiểm thử tuân thủ: cùng một case chạy qua từng agent, so `events.jsonl` để phát hiện agent làm lệch quy trình.
