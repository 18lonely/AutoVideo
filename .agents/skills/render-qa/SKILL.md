---
name: render-qa
description: Render bản xem trước/bản cuối và kiểm tra chất lượng video VideoAuto (bước render_preview, qa, render_final). Dùng khi render, xem lại video, kiểm tra lỗi hình/tiếng.
---

# Render và kiểm tra chất lượng

## render_preview

```
uv run va render <job> --agent <id> --preview
```
Ra `renders/preview.mp4` (50% độ phân giải). Lỗi render: đọc thông báo, sửa `timeline.json` (reopen bước timeline nếu
bước đó đã xong), render lại. Xong: `va step done <job> render_preview --agent <id>`.

## qa

1. `uv run va qa <job> --agent <id>`: kiểm tra tự động thời lượng, kích thước, khớp nền tảng, luồng âm thanh, độ lớn
   (LUFS), giọng so với nhạc nền (`music_level`, kèm `volume` gợi ý). Ghi `qa.json`.
2. `uv run va frames <job> --sheet --every 2`: ghép 15 khung vào mỗi ảnh có ghi giây, rồi **tự xem các ảnh** và kiểm tra
   (chỗ nghi ngờ thì xem khung to: `va frames <job> --grid 3.5`):
   - chữ bị tràn / cắt / nằm ngoài safe area, khó đọc trên nền;
   - khung đen hoặc khoảng trống ngoài ý muốn;
   - asset sai ngữ cảnh, logo lạ, watermark;
   - hook 3 giây đầu có đủ mạnh về hình ảnh.
3. Có lỗi: `va step reopen <job> timeline --agent <id> --reason "..."`, sửa, render và QA lại.
   Sau khi sửa vài chỗ, chỉ cần xem quanh chỗ đó: `uv run va frames <job> --at 0.8,1.2,3.5`.
4. Không lỗi: báo người dùng đường dẫn `renders/preview.mp4` và tóm tắt QA, rồi
   `va step done <job> qa --agent <id>`. Nếu model không xem được ảnh, ghi rõ trong `--note`.

## render_final

Bước này cần người dùng duyệt: hỏi người dùng đã xem preview và đồng ý render bản cuối chưa. Chỉ khi họ đồng ý:
```
uv run va render <job> --agent <id>
uv run va step done <job> render_final --agent <id> --approved-by user
```
Báo người dùng: `renders/final.mp4` và cách mở timeline để xem: `uv run va studio <job>`.
