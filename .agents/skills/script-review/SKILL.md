---
name: script-review
description: Chấm điểm kịch bản VideoAuto theo 12 tiêu chí giữ chân người xem (bước script_review), quyết định pass hoặc revise và ghi script_review.json.
---

# Chấm điểm kịch bản (12 tiêu chí)

Đọc `script.json`, `brief.json`, `platform.json`, `memory/rules/` (nếu có). Đóng vai chuyên gia chiến lược video ngắn và tối ưu giữ chân người xem,
chấm **khắt khe**: điểm 9–10 chỉ dành cho mức thật sự xuất sắc. Mỗi tiêu chí 1–10, kèm nhận xét cụ thể (trích câu
trong kịch bản).

| Khoá | Tiêu chí | Câu hỏi khi chấm |
|---|---|---|
| `hook` | Móc câu | 1–3 giây đầu có tạo tò mò / bất ngờ / khoảng trống thông tin ngay không? |
| `core_idea` | Ý tưởng cốt lõi | Người xem nhận được giá trị gì, có rõ và đáng xem không? |
| `retention_structure` | Cấu trúc giữ chân | Có đủ Hook → Tò mò → Giá trị → Ngắt nhịp → Lợi ích → CTA không? |
| `outline` | Dàn ý | Thứ tự ý hợp lý, không lộ phần thưởng quá sớm? |
| `visuals` | Gợi ý hình ảnh | Mỗi đoạn có hình ảnh / B-roll / minh hoạ đủ sinh động? |
| `on_screen_text` | Chữ trên màn hình | Ngắn, nhấn đúng khoảnh khắc, không lặp lời thoại? |
| `pattern_interrupts` | Ngắt nhịp | Có đổi hình / âm thanh / thông tin đủ dày (≈ 3–5 giây/lần với video ngắn)? |
| `emotion` | Yếu tố cảm xúc | Cảm xúc chính (tò mò, bất ngờ, FOMO, khát vọng, hài hước…) có rõ và hợp đối tượng? |
| `payoff` | Phần thưởng | Có thoả mãn và trả lời đúng hook không? |
| `cta` | Kêu gọi hành động | Tự nhiên, cụ thể, không ép buộc, hợp mục tiêu brief? |
| `retention_risk` | Rủi ro giữ chân | Điểm cao = ít đoạn dễ khiến người xem lướt đi. Nêu đoạn rủi ro nhất và cách sửa. |
| `virality` | Khả năng lan truyền | Khả năng được chia sẻ, bình luận, xem lại. |

## Quy tắc quyết định

- `total` = trung bình cộng 12 điểm (làm tròn 2 chữ số).
- `verdict = "pass"` chỉ khi `total ≥ 7` **và** `hook ≥ 7`. Ngược lại `"revise"`.
- Kịch bản trái một quy tắc trong `memory/rules/` (xét dòng **Áp dụng khi**): trừ điểm ở tiêu chí liên quan, nêu tên file quy tắc
  trong `comment` và cách sửa trong `fixes`.
- `fixes`: danh sách sửa cụ thể, ưu tiên theo mức ảnh hưởng tới giữ chân.

## Ghi `script_review.json`

```json
{
  "criteria": {
    "hook": {"score": 8, "comment": "..."},
    "core_idea": {"score": 7, "comment": "..."}
  },
  "total": 7.5,
  "verdict": "pass",
  "fixes": ["..."]
}
```
(phải có đủ 12 khoá.)

## Sau khi chấm

- `revise`: báo người dùng điểm và các sửa đổi; sửa bằng `va step reopen <job> script --agent <id> --reason "..."`,
  viết lại script rồi chấm lại.
- `pass`: đưa bảng điểm cho người dùng; chỉ khi họ đồng ý mới chạy
  `va step done <job> script_review --agent <id> --approved-by user`.
- Người dùng muốn đi tiếp dù điểm thấp: ghi `verdict` đúng như chấm (không nâng điểm), giải thích lý do trong `fixes`, chờ
  người dùng xác nhận rõ ràng.
