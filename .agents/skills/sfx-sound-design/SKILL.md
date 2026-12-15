---
name: sfx-sound-design
description: Chọn và đặt hiệu ứng âm thanh (SFX) trong timeline VideoAuto: whoosh, hit, riser, pop, click, notification, tiền, meme, glitch, gõ phím, viết. Dùng khi thêm âm thanh cho chuyển cảnh, chữ xuất hiện, nhấn mạnh, hoặc khi người dùng nói video "thiếu nhịp", "nhạt".
---

# Thiết kế âm thanh với SFX

Tìm: `uv run va assets search "<loại>" --kind audio [--max-dur 2]`. Mỗi kết quả có `duration` và `peak_time`
(giây có âm to nhất).

## Canh đúng khoảnh khắc

- **Công thức:** `start = thời_điểm_sự_kiện − peak_time`. Ví dụ cắt cảnh ở 4,00s, whoosh có `peak_time` 0,54 →
  `start` = 3,46.
- `duration` của item = thời lượng file (hoặc ngắn hơn để cắt đuôi). Không đặt `start` âm.
- Riser: canh **kết thúc** riser trùng lúc tiết lộ/payoff (`start = payoff − duration`), thường nối thêm 1 hit.

## Bảng chọn SFX

| Sự kiện trong video | SFX | Tìm |
|---|---|---|
| Chuyển cảnh, chữ/ảnh bay vào | whoosh ngắn | `whoosh --max-dur 1.5`, category `audio/sfx/whoosh` |
| Hook mở đầu, chữ lớn đập vào, tiết lộ | hit / impact | category `audio/sfx/hit-impact` |
| Dẫn vào cao trào | riser (+ hit cuối) | category `audio/sfx/riser` |
| Sticker, emoji, icon xuất hiện | pop | `pop` |
| Chỉ chuột, bấm nút, UI | click | `click` |
| Thông báo, tin nhắn, lượt like | notification | `notification` |
| Nói về tiền, doanh thu | tiền / kaching | `tiền` |
| Đúng / sai, quiz | success / wrong buzzer | `đúng`, `sai` |
| Gõ chữ, typewriter effect | gõ phím | `go phim` |
| Gạch chân, viết, highlight chữ | bút viết | `viet` |
| Glitch, công nghệ, lỗi | glitch | category `audio/sfx/glitch` |
| Chụp ảnh, khung hình đứng | camera shutter | category `audio/sfx/camera` |
| Chuyển cảnh giấy, lật trang | paper | category `audio/sfx/paper` |
| Hài hước, phản ứng | meme (bruh, cười, dế kêu "awkward") | `meme` |
| Không khí nền | ambience/atmosphere | category `audio/sfx/ambience`, `audio/sfx/atmosphere` |

## Âm lượng và mật độ

- Voice ≈ 1,0 · SFX 0,4–0,8 · ambience 0,1–0,3 · nhạc nền 0,1–0,25 (khi có).
- SFX không được đè lên **từ quan trọng** của lời thoại: lệch sang khoảng nghỉ gần nhất.
- Video ngắn: khoảng 1 SFX mỗi lần ngắt nhịp (2–4 giây). Không lặp **cùng một file** quá 2 lần liền nhau: đổi sang
  file khác cùng loại.
- Sau khi render, `va qa` đo độ lớn (LUFS): nếu quá to/nhỏ, chỉnh `volume` các SFX trước, không chỉnh voice.

## Tránh

- SFX meme trong video nghiêm túc (tài chính, y tế, tin buồn).
- Ambience quá dài phủ cả video gây ồn: cắt theo đoạn cần.
- File trong `not-asset` hay video hướng dẫn: đã bị ẩn khỏi tìm kiếm, không tìm cách dùng.
