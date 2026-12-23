# Vlog chữ đỏ

**Nguồn:** `FDown.vn_…_b2bc.mp4` (Facebook, 960x720, 145 giây), xem ngày 2026-12-23. **Người dùng thích:** zoom, chuyển
cảnh, cách đi chữ, nhịp chữ xuất hiện, kiểu chữ, chuyển động.
**Hợp với:** vlog, hướng dẫn có nhiều footage, lồng tiếng kể chuyện.

## Nhịp
Cảnh dài khoảng 1–2 giây (đo: trung vị 1,08; 30 lần cắt/phút), 3 giây đầu cắt 1 lần. Khoe footage thì cắt đều mỗi 0,2 giây trong 1,5–3 giây,
rồi một cảnh dài 2–4 giây để nghỉ. Không cắt dồn cả video.

## Hook và cấu trúc
0–4s: một câu chốt "đây chính xác là quy tắc…", từ khoá đỏ hiện ở giây 0,8 → ví dụ lặp lại 3 lần cùng một khuôn → giải thích → các cấp độ → CTA
kêu gọi làm ngay ở câu cuối.

## Chữ
- Cụm tiêu đề ở 55–78% chiều cao, căn trái. Câu dẫn trắng, chữ thường, cỡ khoảng 0,65 từ khoá. Từ khoá đỏ `#E3001B`, IN HOA. Dòng thứ ba lệch
  sang phải, đè nhẹ lên từ khoá. Bóng mềm, không viền đen.
- Mỗi cụm hiện đúng lúc nói tới. Chữ của cảnh sau được phép lên trước điểm cắt hình 0,1–0,4 giây.
- Bộ ba khái niệm: mỗi từ một chỗ cố định (trái, giữa, phải), cộng dồn khi nói tới, ra cùng lúc.
- Vào: bật thẳng là chính; từng chữ cái cách nhau 0,035 giây cho câu hỏi; nhoè thành nét cho từ khoá hook. Ra: 0,35 giây, mờ hoặc trượt ngang.
- Phụ đề: một dòng 3–8 từ, đứng yên, cụm quan trọng đổi sang đỏ lúc nói. Video mẫu để ở 87% chiều cao; mình theo vùng an toàn nền tảng.
- Font mẫu là loại bè ngang rất đậm. Trong kho chưa có font loại này đủ dấu; dùng Montserrat Black `asset:7a9dcffd3043` (từ khoá) và
  Montserrat Bold `asset:8c9e5b4a2a41` (câu dẫn).

## Hình và màu
Toàn → trung → cận của cùng một việc. Chủ yếu cắt thẳng. Zoom mạnh 2,5–3 lần vào chi tiết trong 0,5 giây, mỗi video 1–3 lần.
Đo: sáng 0,31, tương phản 0,20, bão hoà 0,41, ấm 0,03.

## Tiếng
Tốc độ nói 4,3 âm tiết/giây, có lời 80% thời lượng. Nhạc, SFX: chưa rõ, hỏi người dùng.

## Áp dụng trong timeline
- `PhraseText`, mỗi cụm một item. Khung 1080x1920: câu dẫn `font_size` 76–84, từ khoá 128; bộ ba từ 82.
- Câu dẫn `enter: cut`, `exit: fade`; từ khoá `exit: slide` hoặc `fade`; câu hỏi `enter: letters`.
- Zoom chi tiết: `keyframes` `scale` 1 → 2,5 trong 0,5 giây, `ease: out`. Máy quay đang di chuyển thì `playback_rate` 0,4 để chi tiết không trôi
  khỏi khung.
- Phụ đề: `va captions <job> mode=phrase 'highlight=["cụm 1","cụm 2"]' active_color=#E3001B shadow=true stroke_width=0`.
- Chuyển cảnh `close` 0,35 giây khi hết đoạn cắt nhanh.

## Không làm
- Không viền đen quanh chữ, không quá 1 màu nhấn.
- Không tô đỏ cả câu: chỉ từ khoá.
