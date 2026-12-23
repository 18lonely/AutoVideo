---
name: graphic-elements
description: Chèn đồ hoạ vào timeline VideoAuto: emoji (tĩnh và 3D động), mũi tên, vòng tròn khoanh, khung viền, icon, logo mạng xã hội, sticker meme, bóng người, thẻ Views/doanh thu/biểu đồ, nền gradient/comic/anime, nét cọ dưới chữ. Dùng khi minh hoạ ý, nhấn mạnh chi tiết, tạo phản ứng cảm xúc, làm nền chữ.
---

# Đồ hoạ minh hoạ

Tìm bằng `uv run va assets search "<từ khoá>" --kind image [--alpha] [--category ...]`. Xem thumbnail trước khi chọn (thêm `--full` để có `thumb`).

## Đặt vị trí

- Dùng `box` (tỉ lệ khung 0–1) + `fit: "contain"` cho sticker/emoji/icon:
  `"box": {"x": 0.62, "y": 0.30, "w": 0.28, "h": 0.16}`.
- Luôn nằm trong `safe_area` của nền tảng (`config/platforms.yaml`). Video dọc: tránh 22% dưới và 15% phải.
- Không che mặt người nói: đặt cạnh/ phía trên đầu, cùng phía hướng nhìn.
- Hiện ra bằng `animation_in: "pop"` (sticker, emoji, icon) hoặc `"slide-up"`; biến mất bằng `fade`. Kèm SFX pop.
- Thời lượng 0,8–2,5 giây mỗi sticker; video ngắn tối đa ~1 sticker mỗi 3–4 giây.

## Chọn theo mục đích

| Mục đích | Tìm / category | Ghi chú |
|---|---|---|
| Phản ứng cảm xúc | `image/emoji` (140 PNG), `video/emoji-animated` (21 MOV alpha) | Emoji động: `"transparent": true`. Chuông = nhắc đăng ký |
| Chỉ vào chi tiết | `image/png-elements/arrows` (72) | Mũi tên vẽ tay đỏ hợp phong cách YouTube |
| Khoanh vùng | `image/png-elements/circle-ring` | Vòng neon phát sáng; vài file nền đen → `blend: screen` |
| Khung ảnh/clip minh hoạ | `image/png-elements/borders`, `ui-windows` (cửa sổ Win95, chat) | Đặt khung ở track trên, nội dung ở track dưới cùng `box` |
| Nhắc nền tảng / CTA | `image/png-elements/social-icons` | Icon TikTok/YouTube/Facebook… |
| Số liệu, kiếm tiền | `image/thumbnail-elements/youtube`, `image/backgrounds/charts` | Thẻ Views, doanh thu, biểu đồ tăng/giảm |
| Hài hước, meme | `image/stickers/meme`, tìm `meme` | Chỉ cho nội dung giải trí |
| Video faceless kể chuyện | `image/png-elements/silhouettes` (bóng doanh nhân), `video/overlays/minimal-motion` | Nền tối giản đen trắng |
| Nét cọ / highlight dưới chữ | `image/png-elements/brush` (331, trắng) | Đặt dưới text cùng `box`; trắng → đặt chữ màu tối lên trên |
| Trang trí phong cách | `y2k`, `chrome-3d`, `3d-objects`, `flora`, `cloud-oriental` (Tết/Á Đông), `comic` | Giữ 1 phong cách xuyên suốt video |
| Nền cho chữ / motion | `image/backgrounds/gradient` (233), `comic-burst`, `anime-scenic`, `streaks` | Ảnh nền tĩnh nên `animation_in: "zoom-in"` để có chuyển động |
| Năng lượng, bùng nổ | `image/png-elements/fire-explosion`, `image/overlays/energy-fx`, `lightning` | Nền đen → `blend: screen`; kèm SFX hit |

## Tránh

- PNG **trắng** (brush, shapes, halftone, y2k) trên nền sáng: sẽ không thấy.
- Ảnh có cờ `dark_bg` mà không đặt `blend: "screen"`: sẽ thấy khung đen.
- Nhân vật/logo game có bản quyền ngoài nội dung về game; logo thương hiệu thật cho mục đích quảng cáo.
- Quá nhiều sticker cùng lúc (> 2 trên màn hình).
