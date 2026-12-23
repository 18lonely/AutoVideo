# Người nói, chữ tím

**Nguồn:** `FDown.vn_…_3cf3.mp4` (Facebook, 720x1280, 100 giây), xem ngày 2026-12-23. **Người dùng thích:** zoom, chuyển
cảnh, cách đi chữ, nhịp chữ xuất hiện, kiểu chữ, chuyển động.
**Hợp với:** một người nói trước máy, bình luận, giới thiệu công cụ; video dọc.

## Nhịp
Cảnh dài khoảng 1–4 giây (đo: trung vị 1,67; 25 lần cắt/phút), 3 giây đầu không cắt cứng nhưng có hình minh hoạ bay vào ở giây 1,6. Nói gần như liên tục
(khoảng nghỉ dài nhất 0,7 giây).

## Hook và cấu trúc
0–4s: đối thủ cũ, kèm hình minh hoạ → 5s: nhân vật mới → "đầu tiên / thứ hai / thứ ba" → câu đùa đen trắng → chốt vui.

## Chữ
- Rất ít: khoảng một cụm cho mỗi ý chính, không có phụ đề chạy suốt.
- Hai dòng căn giữa ở 62–80% chiều cao. Dòng 1 nghiêng, mảnh, trắng hoặc tím. Dòng 2 rất đậm, tím, cỡ khoảng 2–2,5 lần dòng 1.
- Thứ tự: nửa dưới khung tối dần 0,25 giây → từng từ trồi lên, cách nhau 0,13 giây → từ khoá nhoè thành nét 0,45 giây → giữ 1,5–4 giây.
- Ra: cả cụm rơi khỏi khung có nhoè chuyển động trong 0,35 giây, nền sáng lại cùng lúc.
- Font: Montserrat Light Italic `asset:a9f4c8afde01`, Montserrat ExtraBold `asset:d0437071a8aa`.

## Hình và màu
- Zoom nhích 17–25% trong 0,4–0,9 giây rồi đứng yên. Lùi ra ngay trước khi chữ hoặc bảng minh hoạ vào, tiến vào khi nó ra.
- Câu chêm, câu đùa: cắt sang cỡ hình gần hơn và đen trắng, hết câu thì trả lại màu.
- Chủ yếu cắt thẳng; mỗi video 3–5 chuyển cảnh nhấn (khép vào giữa, mực loang, loé sáng, tan mờ), chỉ khi đổi hẳn sang cảnh khác.
- Đo: sáng 0,41, tương phản 0,20, bão hoà 0,15, ấm 0,01.

## Tiếng
Tốc độ nói 4,4 âm tiết/giây, có lời 96% thời lượng. Nhạc, SFX: chưa rõ, hỏi người dùng.

## Áp dụng trong timeline
- Nền tối: item `color` `#0b0b10`, `opacity` 0,9, `box` y 0,42 h 0,58, `mask_gradient` `to top` 0,45 → 1, `animation_in/out: fade`; vào trước
  chữ 0,15 giây.
- Dòng 1: `PhraseText` `font_size` 58, `enter: words`, `exit: drop`. Dòng 2: `font_size` 140, `#7B61FF`, `enter: blur`, `exit: drop`, vào sau dòng 1
  khoảng 0,4 giây. Hai dòng kết thúc cùng lúc.
- Zoom: `keyframes` `scale` 1,2 → 1 → 1,2, mỗi lần 0,45–0,5 giây, `ease: out`.
- Câu chêm: `grade: {"saturation": -1}`, `scale` 1,4.

## Không làm
- Không dùng chuyển cảnh `close` giữa hai cảnh cùng một khuôn mặt: vệt khép cắt ngang mặt (đã thử, xấu).
- Không để zoom chạy chậm suốt cảnh.
