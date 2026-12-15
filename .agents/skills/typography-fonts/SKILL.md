---
name: typography-fonts
description: Chọn font và kiểu chữ cho chữ trên màn hình/phụ đề trong VideoAuto, bảo đảm hiển thị đủ dấu tiếng Việt (font_vi), nạp font từ kho qua style.font_file. Dùng khi đặt chữ tiêu đề, hook, phụ đề, CTA hoặc người dùng muốn đổi phong cách chữ.
---

# Font và chữ

Kho có ~3.600 font nhưng **chỉ 45 họ font có đủ dấu tiếng Việt**. Chữ tiếng Việt bắt buộc dùng font có cờ `font_vi`:

```
uv run va assets search "<tên font hoặc kiểu>" --kind font --font-vi
```
Mỗi kết quả có `font_family` và thumbnail chữ mẫu "Việt Nam 2026" để xem kiểu chữ.

```json
{"id": "hook", "type": "text", "text": "90% người mất khách\nở câu đầu tiên",
 "style": {"font_file": "asset:<font-id>", "font_size": 88, "font_weight": 800,
           "color": "#ffffff", "stroke_width": 10, "stroke_color": "#000000"}}
```
Không có `font_file` thì dùng font hệ thống "Segoe UI" (đủ dấu tiếng Việt).

## Gợi ý theo phong cách (đều có font_vi)

| Phong cách | Họ font |
|---|---|
| Hiện đại, sạch (mặc định tốt) | Montserrat, Roboto, Quicksand, Helvetica, Futura |
| Đậm, giật tít, thumbnail | Impact, Montserrat (Black/ExtraBold), ChunkFive Ex, Cocogoose ProTrial, Futura-Black |
| Sang trọng, điện ảnh | Cormorant, Cambria, Times New Roman, Gentium |
| Mềm mại, viết tay, cảm xúc | SVN-Last Paradise, Virgula Vulgaris |
| Công nghệ, game | CRYSIS, Resist Sans Display, Sports World, Consolas |

Font ghi `PERSONAL USE` / `Trial` trong tên: chỉ dùng cho video cá nhân (dự án hiện là dùng cá nhân).

## Quy tắc chữ trên video ngắn

- Hook: 60–100 px (khung 1080 rộng), ≤ 2 dòng, ≤ 6 từ/dòng; phụ đề: 48–64 px.
- Chữ trắng luôn có `stroke_width` 6–10 viền đen hoặc `background` (ví dụ `rgba(0,0,0,0.6)`).
- Tối đa 2 họ font trong một video (1 tiêu đề + 1 nội dung).
- Nằm trong safe area; không đặt chữ đè lên mặt người.
- Nhấn từ khoá bằng màu (vàng `#FFD60A`, đỏ `#E63946`) thay vì thêm font mới.

Sau render, xem khung hình: thấy ô vuông/thiếu dấu → font không đủ tiếng Việt, đổi font có `font_vi`.
