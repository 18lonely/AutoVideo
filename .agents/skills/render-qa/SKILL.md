---
name: render-qa
description: Render bản xem trước/bản cuối và kiểm tra chất lượng video VideoAuto (bước render_preview, qa, render_final). Dùng khi render, xem lại video, kiểm tra lỗi hình/tiếng.
---

# Render và kiểm tra chất lượng

## render_preview

```
uv run va render <job> --agent <id> --preview
```
Ra `renders/preview.mp4` (50% độ phân giải). Trước khi render, footage lớn hơn khung hoặc HEVC được chuẩn bị sẵn vào `work/proxy/`
(tự động, có cache: chỉ sửa chữ rồi render lại thì không phải làm lại). Tham khảo: video 88 giây từ footage 3K mất khoảng 1,5 phút
cho preview, 4 phút cho bản cuối. Lỗi render: đọc thông báo, sửa `timeline.json` (reopen bước timeline nếu
bước đó đã xong), render lại. Xong: `va step done <job> render_preview --agent <id>`.

## qa

1. `uv run va qa <job> --agent <id>`: kiểm tra tự động thời lượng, kích thước, khớp nền tảng, luồng âm thanh, độ lớn
   (LUFS), giọng so với nhạc nền (`music_level`, kèm `volume` gợi ý), và hình:
   - `black_frames`: khung đen, kể cả một khung. Mức `error` = timeline không có hình ở đó, phải sửa. `warning` = có hình nhưng
     tối đen: xem khung đó, cảnh tối cố ý thì bỏ qua.
   - `still_picture`: hình gần như đứng yên từ 4 giây trở lên (chi tiết rất nhỏ vẫn có thể đang chạy). Chỉ nhắc, không chặn: xem đoạn đó,
     cố ý giữ cho người xem đọc thì bỏ qua và nói rõ khi báo người dùng; không thì đổi cảnh, cho phần tử kế tiếp vào hoặc rút ngắn.
     Không thêm hiệu ứng chỉ để hết cảnh báo.
   - `main_gaps`: track video chính bị hở, chỉ còn nền.
   - `text_safe_area`: đo chữ thật sau khi render (viền, xuống dòng, xoay, mốc chuyển động). "lấn" = vào vùng giao diện của app che;
     "chạm mép" = có thể bị cắt; "không thấy" = chữ ở ngoài khung. Chữ trang trí lớn cố ý tràn (chữ sau chủ thể) thì được phép.
   Ghi `qa.json`.
2. `uv run va frames <job> --sheet --every 2`: ghép 15 khung vào mỗi ảnh có ghi giây, rồi **tự xem các ảnh** và kiểm tra
   (chỗ nghi ngờ thì xem khung to: `va frames <job> --grid 3.5`):
   - chữ khó đọc trên nền, chồng lên nhau hoặc che mặt người;
   - màu lệch giữa các clip, da ám màu, cháy sáng;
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
