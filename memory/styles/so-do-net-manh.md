# Sơ đồ nét mảnh, nền tối

**Trạng thái:** người dùng đã duyệt ngày 2026-12-24.
**Nguồn:** 3 file người dùng đưa, xem ngày 2026-12-24: `V_1.mp4` (94,6 giây), `FDown.vn_…_abb6.mp4` (115,9 giây), `FDown.vn_…_d7c0.mp4` (81,7 giây), đều
720x1280. **Người dùng thích:** cách vẽ ví dụ minh hoạ, animation, màu sắc, chuyển cảnh. Ghi chung điều cả ba giống nhau; chỗ khác nhau thì ghi rõ.
**Hợp với:** giải thích vì sao hỏng và cách sửa (công nghệ, quy trình bán hàng, vận hành, tiền bạc). Video dọc 45–120 giây, có giọng đọc, không cần
người quay. Không hợp: cảm xúc, kể chuyện bằng người thật.

## Nhịp
- 0 lần cắt cứng ở cả ba. Mỗi cảnh 5–20 giây, trong cảnh cứ 2–3 giây đổi một trạng thái (màu, số, thẻ mới).
- Chuyển cảnh lớn: `V_1` 5 lần, `d7c0` 4 lần, đúng chỗ sang phần mới. `abb6` không có, chỉ biến hình tại chỗ.
- Mỗi lần chỉ đổi thứ lời đang nói tới. Phần còn lại đứng yên hoặc mờ đi.

## Hook và cấu trúc
0–6 giây: sự cố đang xảy ra, hình đã đầy đủ từ khung đầu, kèm câu hỏi "vì sao" → vì sao hỏng → cách sửa dễ nghĩ tới nhưng sai → cách đúng →
giới hạn của cách đúng → so hai lựa chọn → câu hỏi cho người xem chọn (CTA là bình luận).

- **Một ví dụ xuyên suốt:** một hai nhân vật có tên và một dữ liệu nhỏ (`abb6`: Minh, Lan và chữ "CODE"). Mọi ý sau đều diễn trên đúng ví dụ đó.
- **Sai trước, đúng sau, cùng bố cục:** người xem so được ngay cái gì đổi.
- Hook vẫn phải theo `memory/rules/hook-different-from-niche.md`: mở bằng sơ đồ là kiểu cả ngách đang dùng, cần thêm một điểm lạ.

## Cách minh hoạ
Biến ý trừu tượng thành vật đếm được, có trạng thái. Bảng tra: `.agents/skills/script-writing/minh-hoa.md`.

- Vật giữ nguyên chỗ trong cả cảnh, và nếu được thì cả video (thẻ Postgres của `V_1` đứng một chỗ từ giây 5 đến 84).
- Tối đa 4 thẻ cùng lúc. Bắt đầu 1–2 thẻ, thêm thẻ khi lời nhắc tới.
- Ba tầng chữ: tiêu đề = đang ở đâu, chữ trong thẻ = trạng thái, câu chốt = kết luận.

## Chữ
- Không có phụ đề chạy theo lời. Tiêu đề IN HOA ở khoảng 12% chiều cao; câu chốt 4–7 từ ở 72–74%, từ khoá tô màu, gạch dưới bằng nét bút.
- Mẫu dùng font viết tay bo tròn, đậm (`abb6` thêm một font không chân và một font đều nét cho mã lệnh). Chưa xác định được tên font; tìm thử trong kho chưa
  thấy font viết tay tương tự có đủ dấu. Tạm dùng Montserrat Bold `asset:8c9e5b4a2a41`.
- Chữ trong mẫu nhỏ, khó đọc trên điện thoại. `FlowBoard` đã phóng to: tiêu đề 62, câu chốt 50, tên thẻ 42, nhãn 34–38 px (khung 1080).

## Hình và màu
Màu là trạng thái, không trang trí. Một màu một nghĩa trong cả video:

| Nghĩa | `tone` | Mẫu đo được | `FlowBoard` |
|---|---|---|---|
| Hỏng, quá tải, sai | `bad` | `#D96974` – `#FF708A` | `#F0687C` |
| Chờ, tạm, cảnh báo | `warn` | `#DEA762` – `#F1B239` | `#F0B638` |
| Dữ liệu, đang chạy | `info` | `#40B4CE` – `#5CADBC` | `#45B8D2` |
| Xong, an toàn | `ok` | `#2EBE84` – `#50CC86` | `#48CB8E` |

- Nền `#060808`; `V_1` và `d7c0` có lưới ô rất mờ, `abb6` nền trơn. Thẻ phẳng, viền mảnh, bo góc. Không phát sáng, không đổ bóng.
- Đo cả khung: sáng 0,06–0,08, tương phản 0,06–0,08, bão hoà 0,31–0,40, ấm/lạnh khoảng -0,02.

## Chuyển động
- Thẻ mới: viền tự vẽ quanh thẻ, nội dung hiện sau khoảng 0,3–0,45 giây. Dây mọc xong thì chấm mới chạy.
- Đổi trạng thái: chữ và màu đổi gần như tức thì, đồng loạt.
- Mỗi video vài cú nhấn, đặt đúng chỗ đổi ý: thẻ lệnh bay (1,1 giây), bảng nứt đôi, sóng tròn lúc giải quyết xong, gạch chân.
- Sang phần mới: cảnh cũ phóng 1→1,06 và mờ, vạch mảnh toả từ giữa, khoảng 0,6 giây (`rays`).

## Tiếng
3,9–4,1 âm tiết/giây, có lời 89–94% thời lượng, nghỉ dài nhất 0,57–0,74 giây, vào lời ngay trong 0,1 giây đầu, -14,1 LUFS. Nhạc: `V_1` có thể có nhạc nền rất nhỏ và
ngắt ngay trước hai điểm lật (24,0 và 51,8 giây); hai video kia có vẻ không có. Suy từ sóng âm, **chưa ai nghe xác nhận**. SFX: chưa rõ.

## Áp dụng trong timeline
- Mỗi phần một item `FlowBoard` trên track main, không `box`, `background: "#060808"`, đặt liền nhau. `background` của timeline cũng `#060808`.
- Trong một phần: không cắt, chỉ dùng `states`, `beats`, `focus`. Sang phần: `transition: {"type": "rays", "duration": 0.6}`, 3–5 lần mỗi video.
- Thay đổi trong cảnh mới bắt đầu sau giây 0,6 của item.
- Thẻ nằm từ y 0,17 đến 0,70, x 0,05 đến 0,88 (TikTok: 0,85); hai thẻ cách nhau ít nhất 0,06.
- `flights`: thẻ đích đổi `states` đúng giây `t + len`. `pulses` 1–2 lần, `crack` 1 lần mỗi video.
- `beats[].underline: true` cho câu chốt; không thêm `WordCaption`.
- Mốc giây lấy từ `voice.json`: đổi trạng thái đúng lúc đọc tới từ đó.
- Đã dựng thử: job 20261224-090621 (thẻ, thanh đo, lưới, dãy ký tự), 20261224-091824 (thẻ bay, nứt, sóng, gạch chân), 20261224-093849 (`rays`). Chưa thử với
  giọng đọc và kịch bản thật.
- **Chưa làm được bằng `FlowBoard`:** thẻ dời chỗ hoặc đổi cỡ, làm nhoè phần không nói tới (hiện chỉ làm mờ), cân bập bênh, khiên chắn, bầy robot, đồng hồ, chữ
  gõ dần, tem nghiêng.

## Không làm
- Không chép lời, ví dụ, tên nhân vật, số liệu của ba video mẫu. Số trên hình phải là số thật người dùng đưa, hoặc nói rõ là ví dụ.
- Không để nhãn nhỏ hơn 34 px, tiêu đề chạm mép thẻ, bố cục lệch hẳn một bên (lỗi của mẫu).
- Không dùng màu trạng thái để trang trí, không thêm màu thứ năm.
- Không để hook đứng cùng một hình quá 5 giây (`d7c0` đứng hơn 10 giây).
- Không để đồ vật lắc hay chạy mà không mang nghĩa (cân của `d7c0` lắc đều suốt).
