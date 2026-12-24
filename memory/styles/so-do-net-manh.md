# Sơ đồ nét mảnh, nền tối

**Trạng thái:** người dùng đã duyệt ngày 2026-12-24, gồm cả các ý ghi `292a`.
**Nguồn:** 3 file người dùng đưa, xem ngày 2026-12-24: `V_1.mp4` (94,6 giây), `FDown.vn_…_abb6.mp4` (115,9 giây), `FDown.vn_…_d7c0.mp4` (81,7 giây), đều
720x1280. Thêm cùng ngày: `FDown.vn_…_292a.mp4` (116,9 giây, 720x1280); người dùng duyệt hết, không nêu riêng điểm thích nhất. **Người dùng thích (ba video đầu):** cách vẽ ví dụ minh hoạ, animation, màu sắc, chuyển cảnh. Ghi chung điều các video giống nhau; chỗ khác nhau thì ghi rõ.
**Hợp với:** giải thích vì sao hỏng và cách sửa (công nghệ, quy trình bán hàng, vận hành, tiền bạc). Video dọc 45–120 giây, có giọng đọc, không cần
người quay. Không hợp: cảm xúc, kể chuyện bằng người thật.

## Nhịp
- 0 lần cắt cứng ở cả bốn. Mỗi cảnh 5–25 giây, trong cảnh cứ 2–3 giây đổi một trạng thái (màu, số, thẻ mới).
- Chuyển cảnh lớn: `V_1` 5 lần, `d7c0` 4 lần, `292a` 5 lần (9 · 32 · 54 · 78 · 104 giây), đúng chỗ sang phần mới. `abb6` không có, chỉ biến hình tại chỗ.
- Mỗi lần chỉ đổi thứ lời đang nói tới. Phần còn lại đứng yên hoặc mờ đi.

## Hook và cấu trúc
0–6 giây: sự cố đang xảy ra, hình đã đầy đủ từ khung đầu, kèm câu hỏi "vì sao" → vì sao hỏng → cách sửa dễ nghĩ tới nhưng sai → cách đúng →
giới hạn của cách đúng → so hai lựa chọn → câu hỏi cho người xem chọn (CTA là bình luận).

- **Một ví dụ xuyên suốt:** một hai nhân vật có tên và một dữ liệu nhỏ (`abb6`: Minh, Lan và chữ "CODE"). Mọi ý sau đều diễn trên đúng ví dụ đó.
- **Sai trước, đúng sau, cùng bố cục:** người xem so được ngay cái gì đổi.
- **Hai cách sai rồi mới tới cách đúng** (`292a`): cách dễ nghĩ nhất (9–32 giây) → cách nghe gọn hơn nhưng vẫn hụt (32–54) → cách đúng (54–78) → "chưa hết đâu",
  lỡ hỏng giữa chừng thì sao (78–104) → chọn phe A hay B (104–hết). Mỗi cách sai có một lý do hỏng riêng, và lý do đó được cách đúng giải quyết.
- **Kết quả trước, câu hỏi sau** (`292a`): 0–4 giây cho thấy việc quen thuộc đã xong rất nhanh, 4–8 giây loại dần lời giải thích dễ đoán bằng dấu ✕, còn lại một dấu hỏi.
- Hook vẫn phải theo `memory/rules/hook-different-from-niche.md`: mở bằng sơ đồ là kiểu cả ngách đang dùng, cần thêm một điểm lạ.

## Cách minh hoạ
Biến ý trừu tượng thành vật đếm được, có trạng thái. Bảng tra: `.agents/skills/script-writing/minh-hoa.md`.

- Vật giữ nguyên chỗ trong cả cảnh, và nếu được thì cả video (thẻ Postgres của `V_1` đứng một chỗ từ giây 5 đến 84).
- Tối đa 4 thẻ cùng lúc. Bắt đầu 1–2 thẻ, thêm thẻ khi lời nhắc tới.
- **Một trong đám đông** (`292a`, 9–24 giây): lưới 54 chấm, chấm của nhân vật màu vàng nháy một mình trước; tới lúc nói "nhân lên" thì cả lưới đổi màu lan ra, số chạy lên.
  Người xem thấy phần nhỏ trước rồi mới thấy quy mô.
- **So đúng tỉ lệ rồi mổ ra** (`292a`, 70–76 giây): thanh cũ dài hết cỡ, thanh mới chỉ bằng 8% đặt ngay dưới; thanh nhỏ được phóng to thành các phần có nhãn, phần lớn nhất hiện sau cùng.
- **Hỏng giữa đường** (`292a`, 79–92 giây): dây đi và dây về là hai dây riêng. Dây về đứt (đỏ, dấu ✕) → gửi lại → dây về thành xanh, lúc đó nơi gửi mới xoá.
- **Loại dần** (`292a`, 95–103 giây): ba cột cùng khung, mỗi cột có hình, đặc điểm, kết luận (✕ Bỏ, trễ, ✓); cột nào nói tới mới hiện.
- **Kim nghiêng hai phe** (`292a`, 104 giây–hết): kim ở giữa, nói phe nào kim nghiêng và cả nửa đó đổi màu; dưới mỗi phe một dấu + và một dấu −.
- Số có điều kiện thì ghi điều kiện ngay cạnh, cỡ nhỏ (`292a`: "chưa gồm…").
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
| Hỏng, quá tải, sai | `bad` | `#D96974` – `#FF708A`, `292a` đậm hơn: `#F03C5A` – `#FC486C` | `#F0687C` |
| Chờ, tạm, cảnh báo | `warn` | `#DEA762` – `#F1B239`, `292a` `#EA9600` | `#F0B638` |
| Dữ liệu, đang chạy | `info` | `#40B4CE` – `#5CADBC` | `#45B8D2` |
| Xong, an toàn | `ok` | `#2EBE84` – `#50CC86` | `#48CB8E` |

- Nền `#060808`; `V_1` và `d7c0` có lưới ô rất mờ, `abb6` nền trơn, `292a` nền trơn có bụi sáng li ti trôi chậm. Thẻ phẳng, viền mảnh, bo góc. Không phát sáng, không đổ bóng.
- Đo cả khung: sáng 0,05–0,08, tương phản 0,06–0,08, bão hoà 0,31–0,42, ấm/lạnh khoảng -0,02.

## Chuyển động
- Thẻ mới: viền tự vẽ quanh thẻ, nội dung hiện sau khoảng 0,3–0,45 giây. Dây mọc xong thì chấm mới chạy.
- Đổi trạng thái: chữ và màu đổi gần như tức thì, đồng loạt.
- Mỗi video vài cú nhấn, đặt đúng chỗ đổi ý: thẻ lệnh bay (1,1 giây), bảng nứt đôi, sóng tròn lúc giải quyết xong, gạch chân.
- Sang phần mới: cảnh cũ phóng 1→1,06 và mờ, vạch mảnh toả từ giữa, khoảng 0,6 giây (`rays`).
- `292a`, thứ tự lúc sang phần (31,7–32,8 giây): câu chốt mất trước → cảnh cũ phóng nhẹ và tối dần khoảng 0,6 giây → cảnh mới hiện ra → câu chốt mới vào sau cùng, khoảng 0,3 giây sau.
  Lần 1, 3, 5 dùng vạch toả từ giữa; lần 2, 4 dùng vạch dọc rơi.
- Khoảnh khắc giải quyết xong (`292a`, 65,4–66,4 giây): gói vàng chạy tới sát đích → chạm đích thì gói mất và mọi thứ liên quan sang xanh cùng một nhịp (dưới 0,13 giây) →
  nhãn kết quả hiện, gạch chân kéo tiếp khoảng 0,1 giây.

## Tiếng
3,9–4,1 âm tiết/giây, có lời 89–94% thời lượng, nghỉ dài nhất 0,51–0,74 giây, vào lời ngay trong 0,1 giây đầu, -14,1 LUFS. Nhạc: `V_1` có thể có nhạc nền rất nhỏ và
ngắt ngay trước hai điểm lật (24,0 và 51,8 giây); ba video kia có vẻ không có (`292a`: giữa các câu lặng hẳn dưới -50 dB). Suy từ sóng âm, **chưa ai nghe xác nhận**. SFX: chưa rõ.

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
- Ba ý của `292a` làm được bằng `FlowBoard`, đã dựng thử và xem khung hình ngày 2026-12-24 (bản thử trong thư mục tạm, không lưu job):
  - Một trong đám đông: `grid` 15×3, `cells` tô `warn` ô của nhân vật từ giây 0, rồi `fill` `bad`. `fill` sẽ đè mất ô đó: thêm lại `cells` `warn` ở giây `fill.end` + 0,1.
  - So đúng tỉ lệ: hai `meter` trong một thẻ, 100 và 8. Hai `label` phải dài bằng nhau, không thì hai thanh lệch nhau; `suffix` tối đa 2 ký tự.
    `value` chỉ là 0–100 nên số thật để ở `footer` hoặc câu chốt.
  - Hỏng giữa đường: hai `links` ngược chiều, `shift` -0,025 và 0,025; dây về `dashed`, `flow: false`, `bad` rồi `states` sang `ok` (nét vẫn đứt). Thẻ rộng 0,33 thì
    `status` tối đa 5 ký tự, dài hơn sẽ tràn mép.
- **Chưa làm được bằng `FlowBoard` (từ `292a`):** dòng phụ có màu dưới tiêu đề, kim nghiêng hai phe, thanh chia phần có nhãn, bảng nhiều hàng sáng từng hàng, vòng khoanh tay quanh số,
  vạch dọc rơi khi chuyển cảnh.
- **Chưa làm được bằng `FlowBoard`:** thẻ dời chỗ hoặc đổi cỡ, làm nhoè phần không nói tới (hiện chỉ làm mờ), cân bập bênh, khiên chắn, bầy robot, đồng hồ, chữ
  gõ dần, tem nghiêng.

## Không làm
- Không chép lời, ví dụ, tên nhân vật, số liệu của ba video mẫu. Số trên hình phải là số thật người dùng đưa, hoặc nói rõ là ví dụ.
- Không để nhãn nhỏ hơn 34 px, tiêu đề chạm mép thẻ, bố cục lệch hẳn một bên (lỗi của mẫu).
- Không để hình nói trước lời (lỗi của `292a`: dòng phụ ghi sẵn "99,9% rỗng" từ giây 9,5 trong khi giây 24 mới nói tới).
- Không dồn thuật ngữ chưa giải thích lên màn hình (`292a` có hơn chục từ viết tắt); mỗi từ lạ phải có một câu ví dụ đời thường đi kèm, không thì bỏ.
- Không để trống phần thẻ quá 2 giây trước khi nội dung tới (`292a` có thẻ trống hơn nửa, giây 0–4).
- Không dùng màu trạng thái để trang trí, không thêm màu thứ năm.
- Không để hook đứng cùng một hình quá 5 giây (`d7c0` đứng hơn 10 giây).
- Không để đồ vật lắc hay chạy mà không mang nghĩa (cân của `d7c0` lắc đều suốt).
