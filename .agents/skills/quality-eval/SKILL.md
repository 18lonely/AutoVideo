---
name: quality-eval
description: Chấm chất lượng video agent dựng so với bản người dùng tự dựng, viết bài kiểm tra từ cặp footage gốc và bản dựng, so điểm trước và sau khi sửa skill, kiểm tra agent có theo đúng quy trình. Dùng khi người dùng nói "chấm thử", "đo chất lượng", "so với bản tôi dựng", hoặc sau khi sửa skill về cắt ghép, nhịp dựng.
---

# Chấm chất lượng

## Viết bài kiểm tra

1. `uv run va eval cases`: dòng `ready: false` là cặp raw/final trong kho chưa thành bài.
2. Hỏi người dùng nền tảng, ngôn ngữ và các trường brief như một video thường (skill **platform-select**, **script-writing**). Hỏi thêm: bản
   dựng này có đúng ý họ chưa, vì nó sẽ là chuẩn để so.
3. Viết `evals/cases/<tên>.json` theo `schemas/eval_case.schema.json`, đưa người dùng duyệt:
   ```json
   {"raw": "D:/VideoAssets/eval/<tên>/raw", "final": "D:/VideoAssets/eval/<tên>/final",
    "platform": {"platform_id": "tiktok", "language": "vi", "width": 1080, "height": 1920, "fps": 30, "aspect": "9:16", "approved_by_user": true},
    "brief": {"topic": "...", "audience": "...", "goal": "sales", "style": "ads", "duration_target_sec": 45}}
   ```
   `duration_target_sec` là yêu cầu người dùng đặt ra lúc đó, không phải độ dài đo từ bản dựng. Không ghi vào brief điều chỉ biết nhờ xem bản dựng.

## Chạy một lần

1. `uv run va eval start <bài> --agent <id>` rồi làm như video thường theo `va next`, đến hết bước `qa`.
   **Không mở, không đo bản người dùng dựng trước khi chấm**: biết đáp án thì điểm vô nghĩa.
2. `uv run va eval score <job> --agent <id> --note "<vì sao chấm>"`.
3. Đọc kết quả:
   - `dropped`: câu người dùng giữ mà mình bỏ. `extra`: câu mình giữ mà người dùng bỏ. Đây là chỗ học được nhiều nhất.
   - `scores` thấp ở đâu thì so `mine` với `user_version`.
   - Xem ảnh `sheets` của cả hai bản: chữ, cỡ cảnh, hiệu ứng. Máy không chấm phần này; ghi nhận xét cho người dùng.
4. Báo người dùng điểm, chỗ khác nhau, và đề xuất sửa skill (nếu có). Khác không có nghĩa là sai: hỏi họ thích bản nào.

## Trước và sau khi sửa skill

- Chấm trước khi sửa, sửa, rồi chạy lại **cùng bài** bằng job mới. `uv run va eval report` cho biết tăng hay giảm.
- Cùng skill, mỗi lần dựng cũng lệch vài điểm. Chênh dưới khoảng 5 điểm, hoặc chỉ một bài, thì chưa kết luận được.
- Không sửa skill để khớp riêng một bài (ví dụ ghi thẳng câu cần giữ). Sửa phải đúng cho mọi video cùng loại.
- Ghi điểm trước và sau vào cột "Lý do" của `memory/skill-changelog.md`.

## Quy trình

`uv run va eval process [<job>]` tìm dấu hiệu: ghi người dùng duyệt nhưng thực ra tự duyệt, cho qua QA khi chưa chạy hoặc báo lỗi, chiếm khoá, không
ghi đã xem khung hình. Là dấu hiệu, không phải kết luận: đưa người dùng xác nhận.
