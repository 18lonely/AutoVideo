---
name: platform-select
description: Cho người dùng chọn nền tảng đăng video (TikTok, Reels, Shorts, YouTube...) và ngôn ngữ (vi/en) ở bước platform của mọi job VideoAuto, rồi ghi platform.json.
---

# Chọn nền tảng và ngôn ngữ

1. Chạy `uv run va platforms`.
2. Đưa người dùng danh sách dạng đánh số: tên nền tảng, tỉ lệ, thời lượng khuyến nghị. Hỏi thêm ngôn ngữ: Tiếng Việt (vi)
   hay English (en), và thời lượng mong muốn nếu người dùng chưa nói.
3. **Chờ người dùng trả lời.** Không tự chọn, không chọn "mặc định".
4. Ghi `platform.json` trong thư mục job, lấy width/height/fps/aspect đúng theo preset:

```json
{
  "platform_id": "tiktok",
  "language": "vi",
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "aspect": "9:16",
  "target_duration_sec": 45,
  "approved_by_user": true
}
```

5. Kết thúc: `uv run va step done <job> platform --agent <id> --approved-by user`.

Ghi nhớ `safe_area` của nền tảng đã chọn: bước timeline phải giữ chữ quan trọng nằm trong vùng an toàn.
