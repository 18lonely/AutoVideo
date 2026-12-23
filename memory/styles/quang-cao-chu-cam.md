# Quảng cáo hành trình, chữ cam

**Nguồn:** `FDown.vn_…_179c.mp4` (Facebook, 720x1280, 42 giây), xem ngày 2026-12-23. **Người dùng thích:** kiểu chữ (phần
"Chữ" là phần chính; nhịp, chuyển cảnh, mở đầu chỉ để tham khảo). Đã duyệt bản thử `SloganText` ngày 2026-12-23
(job 20261223-173234).
**Hợp với:** quảng cáo sản phẩm, du lịch, phượt, thể thao; video dọc không lời đọc, có footage đẹp và một khẩu hiệu.

## Nhịp
Máy đo: trung vị 1,27 giây, 31 lần cắt/phút, nhưng số này tính cả ảnh bay ở đoạn mở đầu. Nhìn hình thì:
- Cảnh có khẩu hiệu hoặc phong cảnh: 2–3,5 giây. Cảnh dùng sản phẩm: cắt dồn 0,25–0,6 giây một lần trong khoảng 2,7 giây (22,4–25,1), một lần duy nhất
  ở giữa video.
- Cảnh dài luôn có chuyển động lớn: máy lùi xa dần, xe chạy từ xa tới sát máy, người leo.

## Hook và cấu trúc
0–2,8s: máy lùi qua nhiều ảnh nổi trên nền đen, lộ ra tên chiến dịch → 3,4–6,5s: sản phẩm hiện từng món rồi thành cả bộ → 6,8s: chui
qua miệng ba lô vào cảnh thật → các thử thách, mỗi thử thách một khẩu hiệu → dùng sản phẩm (cắt dồn) → phong cảnh → 35–38s: thẻ thương hiệu →
cảnh hoàng hôn kèm khẩu hiệu cuối. Không có lời kêu gọi mua.

## Chữ
- Một khuôn lặp lại: dòng 1 luôn là cùng 2 từ khẩu hiệu, dòng 2 đổi theo cảnh (2–4 từ). Không phụ đề, không câu dài.
- Dòng 1: IN HOA, rất đậm, hẹp ngang, chuyển màu vàng cam `#FFB020` (trên) → `#F06A10` (dưới), có cạnh nổi mỏng, rộng khoảng 80% khung.
  Dòng 2: trắng, cỡ khoảng 0,5–0,6 dòng 1; nền sáng thì đổi sang xám đen.
- Vị trí: 8–27% chiều cao, trên vùng trời hoặc vùng tối. Cảnh đường đèo: 28–50%, nghiêng xuôi theo con đường.
- Phối cảnh theo cảnh: hai đầu chữ to, giữa nhỏ (bẻ chữ V) khi chủ thể ở giữa; nghiêng một chiều khi cảnh có đường chéo.
- Chủ thể tiến lại gần thì che lên chữ (giây 11): chữ nằm sau người.
- Vào: khoảng 0,1–0,4 giây sau điểm cắt; dòng 1 lao ngang vào có nhoè chuyển động trong 0,2–0,3 giây (hai từ từ hai bên khi bẻ chữ V), dòng 2 vào sau
  khoảng 0,1 giây. Sau đó đứng yên, giữ qua cả điểm cắt sang cảnh kế cùng ý.
- Font gần nhất trong kho, đã thử đủ dấu: `unicode.impact` `asset:81f6cf4a814f` (chữ đứng), CC Ultimatum Heavy Italic `asset:e7c878ba23c9` (chữ nghiêng).

## Hình và màu
- Màu nhấn cam/đỏ lặp ở chữ, áo, xe, hoàng hôn. Nền đồ hoạ đen, đáy ửng cam.
- Chủ yếu cắt thẳng, 5 chỗ nối nhấn, mỗi chỗ một kiểu: chui qua miệng ba lô; đêm tan sang ngày cùng bố cục lúc người gần máy nhất; film burn; dải
  chéo mở rộng thành thẻ thương hiệu; phóng xuyên qua lỗ chữ số 4 sang hoàng hôn.
- Đo: sáng 0,38, tương phản 0,22, bão hoà 0,34, ấm 0,06.

## Tiếng
Không có lời (đo: 0% thời lượng). Độ to chung -14,1 LUFS, lặng xuống lúc giới thiệu sản phẩm (giây 5), to nhất ở giây 11 và 31,5, tắt dần ở giây cuối.
Nhạc, SFX: chưa rõ, hỏi người dùng.

## Áp dụng trong timeline
- Chữ: `SloganText`, mỗi cảnh một item, bắt đầu 0,2 giây sau điểm cắt. Chủ thể ở giữa: `shape: bend` (`horizon` 1 đáy thẳng, 1,6 cả chữ chúc vào
  giữa). Cảnh có đường chéo: `shape: slant`. Số cụ thể và ví dụ: skill `typography-fonts`.
- Chữ sau chủ thể: clip gốc → chữ → cùng clip với `"matte": {"subject": "person"}` (skill `text-in-scene`).
- Film burn: asset ở `video/transitions/film-burn`, `blend: screen`, canh `peak_time` vào điểm cắt.
- Đêm sang ngày: `transition` `dissolve` 0,3 giây giữa hai clip cùng bố cục. Đi xuyên vật: gần nhất là `transition` `zoom`.
- **Chưa làm được bằng template hiện có:** ảnh nổi nhiều lớp ở mở đầu, chui qua miệng ba lô, dải chéo mở thẻ thương hiệu.

## Không làm
- Không chép khẩu hiệu, logo, hình, nhạc của video mẫu.
- Không đổi kiểu chữ giữa các cảnh; chỉ đổi dòng 2 và phối cảnh.
- Không cắt dồn cả video: chỉ ở đoạn dùng sản phẩm.
