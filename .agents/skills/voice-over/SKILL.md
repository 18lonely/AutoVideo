---
name: voice-over
description: Tạo giọng đọc cho video VideoAuto (bước voice) bằng VoiceStudio trên máy hoặc file người dùng tự thu, kèm mốc từng từ cho phụ đề. Dùng khi video cần thuyết minh, lồng tiếng, đọc kịch bản, đổi giọng, đọc lại một câu.
---

# Giọng đọc

## Làm

1. `uv run va voices` → đưa người dùng chọn: `voices` là giọng họ tạo trong VoiceStudio, `preset_voices` là giọng có sẵn
   của từng engine. Không tự chọn thay. Người dùng có file tự thu thì không cần bước này.
2. Tạo tiếng:
   ```
   uv run va voice <job> --voice <giọng> --agent <id>
   uv run va voice <job> --file "D:/thu am.m4a" --agent <id>
   ```
   Thêm khi cần: `--engine <id>` (bắt buộc nếu chọn `preset_voices` của engine không phải engine đang bật), `--speed 1.1`,
   `--pause 0.4` (giây nghỉ giữa hai segment). Lần sau bỏ trống thì giữ như lần trước.
3. Xem `listen_again`: các câu máy nghe lại khác kịch bản. Số và tên riêng thường bị báo dù đọc đúng ("90%" ↔ "chín mươi
   phần trăm"), nên so `kịch bản` với `máy nghe` trước khi kết luận.
4. Câu đọc sai:
   - Đọc lại câu đó: `uv run va voice <job> --redo s2 --agent <id>`. Các câu khác giữ nguyên.
   - Vẫn sai vì tên riêng, chữ viết tắt: thêm cách đọc trong mục phát âm của VoiceStudio, để chữ trên phụ đề vẫn đúng.
5. Đưa người dùng nghe `audio/voice.wav` rồi mới `va step done <job> voice --agent <id>`.

VoiceStudio chưa chạy thì lệnh báo lỗi: nhờ người dùng mở ứng dụng. Không tự cài.

## Kết quả

- `voice.json`: `start`/`end` của từng segment trong `audio/voice.wav`, dùng để đặt hình và chữ ở bước timeline.
- `transcript.json`: mốc từng từ, chữ đúng như kịch bản → `va captions` sinh phụ đề, không viết tay.
- Ba file này do lệnh sinh, không sửa tay. Sửa lời thì `va step reopen <job> script`, rồi chạy lại `va voice`:
  chỉ câu đã đổi bị đọc lại.

## Lưu ý

- `emotion` của segment được gửi cho engine, nhưng chỉ engine nhận chỉ dẫn tự do mới theo. OmniVoice bỏ qua: cảm xúc đến từ
  file mẫu và dấu câu, nên muốn giọng hào hứng thì clone từ mẫu hào hứng.
- Tốc độ ngoài khoảng 0,9–1,15 dễ mất tự nhiên. Quá dài so với `duration_target_sec` thì rút lời trước, không tăng tốc.
- Chỉ dùng giọng clone mà người dùng nói là của họ hoặc đã được phép.
