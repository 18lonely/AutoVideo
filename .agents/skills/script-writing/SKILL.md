---
name: script-writing
description: Thu thập brief và viết kịch bản video ngắn giữ chân người xem cho VideoAuto (bước brief và script). Dùng khi cần ý tưởng, hook, dàn ý, lời thoại, chữ trên màn hình, CTA.
---

# Brief và kịch bản

## Bước brief → `brief.json`

Hỏi người dùng những trường họ chưa nói. **Không tự điền thay**:

| Trường | Giá trị |
|---|---|
| `topic` | Chủ đề / ngách |
| `audience` | Đối tượng mục tiêu |
| `goal` | `views` · `followers` · `engagement` · `leads` · `sales` · `brand` |
| `style` | `education` · `storytelling` · `entertainment` · `commentary` · `tutorial` · `ads` |
| `duration_target_sec` | Thời lượng mong muốn (giây) |
| `unique_angle` | Góc nhìn / chuyên môn riêng của người dùng |
| `avoid` | Chủ đề cần tránh |
| `inputs` | Đường dẫn tuyệt đối tới footage / kịch bản / audio có sẵn |
| `keyterms` | Tên riêng có trong lời nói (thương hiệu, sản phẩm, tên người) đúng chính tả. Pipeline footage: hỏi người dùng, giúp bước transcript chép đúng |
| `style_profile` | Hồ sơ phong cách muốn theo. Đưa `uv run va style list` cho người dùng chọn; chưa có mà họ có video mẫu thì làm skill **style-learning** trước. Không theo mẫu nào thì bỏ trống |
| `notes` | Ghi chú thêm |

Đưa brief cho người dùng xác nhận → `va step done <job> brief --agent <id> --approved-by user`.

Nếu người dùng chưa có ý tưởng: đề xuất 5–10 ý tưởng (mỗi ý: hook, ý cốt lõi, cảm xúc chính, điểm lan truyền 1–10 kèm lý do),
để người dùng chọn rồi mới viết kịch bản.

## Bước script → `script.json`

Đọc trước: `brief.json`, `platform.json`, `memory/rules/` (nếu có), `memory/styles/<style_profile>.md` (nếu brief có).

### Cấu trúc giữ chân

Hook → Tò mò → Câu chuyện/Giá trị → Ngắt nhịp → Lợi ích → Payoff → CTA. Mỗi segment có `role` tương ứng:
`hook`, `curiosity`, `value`, `pattern_interrupt`, `benefit`, `payoff`, `cta`. Segment đầu tiên bắt buộc là `hook`.

### Nguyên tắc

- **Hook 1–3 giây đầu**: một câu hoặc hành động hình ảnh tạo tò mò, bất ngờ hoặc khoảng trống thông tin. Không chào hỏi,
  không giới thiệu bản thân.
- **Không lộ phần thưởng sớm**: payoff chỉ đến gần cuối và phải trả lời đúng câu hỏi hook đã mở.
- **Ngắt nhịp** khoảng mỗi 3–5 giây với video ngắn: đổi hình, góc, âm thanh, chữ, hoặc luồng thông tin. Đánh dấu
  segment `pattern_interrupt` và mô tả cách ngắt trong `visual`.
- **Chữ trên màn hình** (`on_screen_text`): ngắn (≤ 6 từ), nhấn khoảnh khắc quan trọng, không chép nguyên lời thoại.
- **Gợi ý hình ảnh** (`visual`): cảnh quay, B-roll, minh hoạ, đồ hoạ, emoji, SFX gợi ý. Video giải thích bằng sơ đồ: đọc `minh-hoa.md`
  (cùng thư mục) để chọn hình cho từng ý.
- **Cảm xúc** (`emotion`): cảm xúc giọng đọc cho segment (dùng cho TTS): neutral, excited, curious, serious, warm, funny, urgent…
- **CTA tự nhiên**, gắn với nội dung (bình luận / lưu / chia sẻ / theo dõi / nhắn tin), không ép buộc.
- `est_duration_sec`: ước lượng ~2,5 từ/giây (tiếng Việt) hoặc ~2,7 từ/giây (tiếng Anh). Tổng gần `duration_target_sec`.
- Viết đúng ngôn ngữ trong `platform.json`.

### Mẫu

```json
{
  "title": "3 bước tiếp cận khách hàng",
  "language": "vi",
  "hook": "90% người bán hàng mất khách ngay ở câu đầu tiên.",
  "segments": [
    {"id": "s1", "role": "hook", "text": "90% người bán hàng mất khách ngay ở câu đầu tiên.",
     "emotion": "urgent", "visual": "Zoom nhanh vào mặt, SFX hit", "on_screen_text": "90% mất khách", "est_duration_sec": 3}
  ],
  "payoff": "Câu mở đầu đúng là hỏi về vấn đề của khách, không phải giới thiệu sản phẩm.",
  "cta": "Bình luận 'MẪU' để nhận 5 câu mở đầu."
}
```

Kiểm tra: `uv run va validate script <job-dir>/script.json`, rồi `va step done <job> script --agent <id>`.
