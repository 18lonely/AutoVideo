---
name: whiteboard-drawing
description: Làm hình cho video vẽ tay VideoAuto (bước scene_images, whiteboard_render của pipeline whiteboard) — viết mô tả ảnh cho người dùng tạo, nhận ảnh, biến ảnh thành clip bàn tay vẽ khớp giọng đọc, đặt lên timeline. Dùng khi làm video vẽ tay, whiteboard, doodle, hoặc đổi ảnh một đoạn.
---

# Video vẽ tay

## Bước scene_images

1. Viết `scene_prompts.md` trong thư mục job: mỗi đoạn một mục gồm id (`s1`...), lời thoại và **prompt tạo ảnh** để người dùng chép.
   Mở đầu mọi prompt bằng cùng một câu phong cách để các hình đồng bộ, ví dụ:
   > Whiteboard doodle illustration, clean black ink outlines, flat simple colors, pure white background, no text, no shadow, vertical 9:16.

   - Mỗi hình một ý, 1–3 vật thể to rõ. Nhiều chi tiết nhỏ thì vẽ rối và chậm hiểu.
   - Nền trắng tinh, viền đen rõ: công cụ dò nét theo độ tương phản. Ảnh chụp, tranh màu nước cho nét xấu.
   - Đúng tỉ lệ khung trong `platform.json`. Chủ thể ở 2/3 trên, chừa trống phần dưới cho phụ đề.
   - Không để chữ trong ảnh: AI hay viết sai tiếng Việt. Chữ thêm ở timeline.
   - Nhân vật lặp lại thì tả y hệt (tóc, áo, màu) ở mọi prompt.
2. Gửi prompt cho người dùng, nhờ họ bỏ ảnh vào `input/scenes/`, đặt tên theo id: `s1.png`, `s2.jpg`... **Dừng lại chờ.** Không tự tải ảnh
   trên mạng, không thay bằng ảnh khác.
3. `uv run va scenes <job> --agent <id>`. Báo thiếu ảnh nào thì nói lại cho người dùng; `notes` có cảnh báo (sai hướng, ảnh nhỏ) thì
   hỏi họ muốn đổi không. Tự xem từng ảnh: đúng ý đoạn, không có chữ sai.

## Bước whiteboard_render

`uv run va whiteboard draw <job> --agent <id>` (thêm `--no-hand` nếu người dùng không muốn bàn tay).

- Thời lượng tự khớp `voice.json`; không có giọng thì theo `est_duration_sec`. Vẽ xong ở 70% đoạn (tối đa 12 giây), sau đó giữ hình.
- Chạy CPU mất khoảng 5–6 giây cho mỗi giây video: video dài thì chạy nền. Đổi một ảnh hay một câu thì chỉ đoạn đó phải vẽ lại.
- Chưa cài công cụ: hỏi người dùng trước (tải khoảng 1 GB), họ đồng ý thì `uv run va whiteboard install`.

## Dựng timeline

- `background` là `#ffffff`. Mỗi clip trong `whiteboard.json` → một item `video` ở track `main`: `src`, `start`, `duration` chép nguyên,
  `fit: "contain"`.
- Giọng đọc như skill **timeline-authoring**. Phụ đề trên nền trắng dùng chữ tối, không viền:
  `uv run va captions <job> color=#1a1a1a active_color=#D62828 stroke_width=0 --agent <id>`.
- SFX bút viết (`va assets search "viết"`) để nhỏ, chỉ trong lúc đang vẽ (70% đầu đoạn). Không cần chuyển cảnh.

## Kiểm tra

`va frames <job> --sheet`: nét vẽ hiện dần, tay ở đúng đầu nét, hình hoàn chỉnh trước khi đổi câu, phụ đề không đè lên chủ thể.
