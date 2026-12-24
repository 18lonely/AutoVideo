# Mười kiểu chữ động, người nói trước máy

**Trạng thái:** người dùng đã duyệt ngày 2026-12-24, giữ cả 10 kiểu.
**Nguồn:** `FDown.vn_…_e9a4.mp4` (Facebook, 720x1280, 20,3 giây), xem ngày 2026-12-24. **Người dùng thích:** 10 cách làm chữ (video tự đánh số 01–10).
**Hợp với:** một người nói trước máy (podcast, bình luận, bán khoá học), video dọc, nói nhanh.

Số đo lấy trong ô video ở giữa khung mẫu, đổi ra khung 1080x1920. `em` = cỡ chữ của chính chữ đó.

## Mười kiểu

| # | Kiểu | Trong video mẫu | Làm trong timeline |
|---|---|---|---|
| 01 | Chữ sau người | Từng từ trồi lên thành chồng ở cạnh đầu, tóc che mất phần đầu chữ (0,2–2,0 giây) | `RiseStack` ở track giữa clip gốc và bản `matte` |
| 02 | Từng từ một | Một từ nhỏ màu trắng giữa ngực, bật thẳng, đổi theo lời, không chuyển động (2,2–3,6) | `WordCaption` `mode: single` |
| 03 | Trượt nhoè | Từ trái lao vào, nhoè ngang thành vệt rồi rõ; 0,5 giây, 0,2 giây đầu đi gần hết quãng (3,6–4,1) | `PhraseText` `enter: whip` |
| 04 | Đèn neon | Trượt nhoè, ruột chữ sáng dần vào giữa, quầng cùng màu (5,5–6,5) | thêm `glow: true` |
| 05 | Đổi từ | Cả cụm lao ra phải 0,27 giây, trống 1–2 khung, cụm mới lao vào từ trái; từ to giữ nguyên, chỉ từ nhỏ đổi (7,2–8,0) | hai lượt `PhraseText` nối liền, `exit: whip` rồi `enter: whip` |
| 06 | Zoom giật | Hình phóng 11% trong đúng một khung, rồi về cỡ cũ trong 0,45 giây (9,1–9,6) | `keyframes` `scale` trên clip |
| 07 | Nét vẽ tay | Nét nhạt ngoằn ngoèo bên trái, nét đậm cong lên bên phải, tự vẽ sau lưng người; 0,4–0,6 giây (10,1–11,3) | `DrawLine` dưới bản `matte` |
| 08 | Chữ xếp chồng | Mỗi từ trồi từ dưới lên 0,4 giây, nhoè dọc, xếp khít dưới từ trước (11,6–13,4) | `RiseStack` ở trước người |
| 09 | Hai từ đè nhau | Từ to tím vào trước, 0,25 giây sau từ nhỏ trắng vào, đè lên mép dưới, trôi chậm sang phải (13,5–14,9) | hai `PhraseText` `whip`, box chồng nhau |
| 10 | Zoom chậm | Hình tiến đều khoảng 15% trong 1,5 giây (15,2–16,7) | `keyframes` `scale` 1 → 1,15 |

## Nhịp
Mỗi kiểu dài 1,3–2,2 giây, đổi kiểu theo từng câu; chữ thường (kiểu 02) làm nền giữa hai lần nhấn. Cả đoạn chỉ một góc máy, nhịp đến từ chữ và zoom.

## Chữ
- Vị trí: ngang ngực, tâm ở 0,54–0,62 chiều cao, không che mặt. Chồng chữ cạnh đầu (01) ở 0,33–0,48.
- Ba cỡ: từ nhấn in hoa 200–230 px, từ phụ khoảng 100 px, từng từ một khoảng 95 px.
- Hai màu: trắng và một màu nhấn tím hồng `#D61AC8`. Không viền, bóng mềm mờ.
- Font: không chân, đậm, kiểu Helvetica. Gần nhất có `font_vi`: Roboto Black `asset:33f2fdbd90de`, Bold `asset:cfb8ba989105`, Bold Italic `asset:7b44f70cb73c`.

## Áp dụng trong timeline
Ví dụ đầy đủ cho cả 10 kiểu: skill **typography-fonts**, file `muoi-kieu-chu.md`.
- Nhấn mạnh nhất (03, 04, 05, 09) dành cho từ khoá của câu; mỗi câu một kiểu.
- 06 đặt đúng khung nói từ khoá; 10 đặt ở câu kể dài. Không dùng 06 và 10 trong cùng một cảnh.
- Chữ tiếng Việt nhiều dấu: 08 giữ `leading` 0,9; 09 đặt từ nhỏ lệch khỏi dấu nặng của từ to.

## Không làm
- Không dùng cả 10 kiểu trong một video thật: video mẫu là bản trình diễn. Chọn 3–4 kiểu.
- 01 không để tóc che quá một phần ba từ; người chiếm gần hết khung thì dời khung cho người lệch sang một bên, hoặc dùng 08.

## Chưa xác định được
- Nhạc, SFX: máy không thấy lời nói trong tiếng của file, không biết có nhạc hay SFX. Hỏi người dùng.
- Tên font thật: chỉ thấy kiểu Helvetica, tạm dùng Roboto.
- Vạch dọc có nút tròn quét ngang giữa các đoạn (kiểu so sánh trước/sau) và lưới sáu ô ở 16,8–20,2 giây: không thuộc 10 kiểu chữ nên chưa làm.
- Kiểu 04 còn một dải sương màu rất nhạt sau chữ: chưa làm, thấy không đáng kể.
