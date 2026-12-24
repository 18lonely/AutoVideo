---
name: color-pop
description: Làm hiệu ứng giữ màu cục bộ theo nhịp nhạc trong VideoAuto — ảnh chuyển trắng đen tối, mỗi phách một vùng (xe, bầu trời, mái nhà, cái ghế...) bật màu, cuối đoạn cả ảnh lên màu. Dùng khi người dùng nói "giữ lại màu", "đen trắng chỉ một chỗ có màu", "color pop", "màu theo nhịp nhạc", hoặc cần đổi hình đúng phách nhạc (va beats), tách một vùng bất kỳ trong ảnh (matte.areas).
---

# Giữ màu cục bộ theo nhịp nhạc

Cần: 1–3 **ảnh** nhiều mảng màu tươi tách bạch, và một file nhạc trống rõ. Thiếu thì hỏi người dùng (kho không có nhạc). Ảnh ít màu thì không hợp, nói thẳng.

## Làm

1. **Tìm phách**: `uv run va beats <nhạc> [--from 12 --to 20]` → `[giây trong file, độ mạnh]`. Nhạc có `trim_start` thì giây trên
   timeline = giây trong file − `trim_start`. Chỉ lấy phách mạnh thì tăng `--min-gap` (0.3).
2. **Kẻ lưới ảnh** để đọc toạ độ: `uv run va frames "<ảnh hoặc asset:id>" --grid 0`. Với đường dẫn file, ảnh lưới nằm trong thư mục
   `<tên>_frames` cạnh ảnh.
3. **Chọn 6–12 vùng** mỗi ảnh, chấm điểm **vào giữa** từng vùng, toạ độ 0–1 của ảnh gốc (chưa `crop`).
4. **Viết timeline**: hai track, ảnh nền đen trắng ở dưới, các vùng có màu ở trên, nối đuôi nhau đúng phách:

```json
{"id": "nen", "kind": "video", "items": [
  {"id": "nen-1", "type": "image", "src": "asset:<ảnh>", "start": 0, "duration": 3.43,
   "grade": {"saturation": -1, "brightness": -1, "contrast": 0.05}}]},
{"id": "mau", "kind": "overlay", "items": [
  {"id": "xe", "type": "image", "src": "asset:<ảnh>", "start": 1.72, "duration": 0.42,
   "matte": {"areas": [{"points": [[0.62, 0.64], [0.8, 0.64], [0.68, 0.57]]}]}},
  {"id": "troi", "type": "image", "src": "asset:<ảnh>", "start": 2.14, "duration": 0.43,
   "matte": {"areas": [{"points": [[0.45, 0.15]]}, {"points": [[0.7, 0.15]]}]}},
  {"id": "ca-anh", "type": "image", "src": "asset:<ảnh>", "start": 2.57, "duration": 0.86}]}
```

5. Render, rồi `uv run va frames <job> --at <giữa mỗi phách>` và xem từng vùng.

## Chấm vùng (`matte.areas`, chỉ cho ảnh)

- Một vật nhiều phần (thân xe, kính, mui): nhiều `points` trong **một** `area`. Hai vật rời (trời hai bên thân cây, ba cái ghế): **mỗi vật một** `area`.
- Lem sang vật bên cạnh: thêm `"exclude": [[x, y]]` lên chỗ lem. Thiếu một phần: thêm điểm lên phần thiếu.
- Mọi item của một ảnh phải cùng `crop`, `box`, `fit`, `keyframes` với ảnh nền, nếu không vùng màu lệch khỏi ảnh.
- Lần đầu dùng trên máy mới sẽ tải model SAM 376 MB: xin phép người dùng trước.

## Nhịp (đo từ video mẫu, nhạc khoảng 140 BPM)

| Đoạn | Làm gì |
|---|---|
| Mở, 0,5–1 giây | Cả ảnh trắng đen tối, chưa vùng nào có màu |
| Trống dồn | Vùng nhỏ, đổi mỗi khoảng 0,1 giây (3 khung), 6–9 vùng, đi theo một hướng cho mắt kịp theo |
| Phách chính | Vùng to, màu tươi nhất (xe, trời, nước), giữ 0,4–0,45 giây |
| Áp chót | Nhóm nhiều vùng cùng lúc, 0,2 giây |
| Phách cuối | Cả ảnh có màu (bản gốc, không `matte`), giữ 0,2–0,5 giây rồi sang ảnh sau |

- Mỗi lúc **chỉ một** vùng (hoặc một nhóm) có màu: vùng mới bật thì vùng cũ tắt. Đổi cứng, không fade, không `animation_in`.
- Từ ảnh thứ hai: bật màu vùng đầu ngay khi ảnh vào, không cần đoạn trắng đen chờ.
- Không chọn vùng vốn xám, đen, trắng đục (đường nhựa, bàn đen): bật màu mà không thấy gì. Hai phách liền nhau chọn hai vùng xa nhau hoặc khác màu.
- Không thêm SFX, chuyển cảnh, chữ: nhạc và màu đã là nhịp.
