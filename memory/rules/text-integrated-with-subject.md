# Chữ hoà vào cảnh, bám theo chủ thể

**Nguồn:** người dùng dạy trực tiếp ngày 2026-12-15 khi xem demo xe Supra
(job `20261215-104641-day-chu-sau-xe-05fa`). Đây là phong cách người dùng muốn, ưu tiên hơn kiểu chữ đặt phẳng giữa
khung.

**Áp dụng khi:** cảnh có một chủ thể nổi bật (xe, người, sản phẩm) và cần chữ tiêu đề / con số / tên chủ thể.

## Quy tắc

1. **Tên chủ thể chạy xiên theo đường nét của chủ thể** — ví dụ "SUPRA" chạy dọc theo chân xe (đường mép dưới thân
   xe), nghiêng đúng góc của đường đó, bám theo khi camera di chuyển. Công cụ: template `AlongLine`, keyframe đường thẳng
   đo bằng `va frames <src> --grid 0,2,4`.
2. **Chữ lớn / con số đặt SAU chủ thể, chỉ lộ khoảng nửa trên** — ví dụ "1.000" nằm sau xe, xe che nửa dưới. Công cụ:
   clip gốc ở track dưới → chữ → cùng clip với `"matte": {}` ở track trên.
3. **Phần chữ gần chủ thể mờ dần (gradient)** — `mask_gradient` hướng `to bottom`, nửa trên phải rõ nét:
   `start` ≈ 0.55, `end` = 1.0 (bắt đầu mờ từ 0.4 thì phần còn thấy cũng bị nhạt — người xem thấy "ma mờ").
4. **Cỡ chữ được phép khác nhau để phân cấp** — số/từ khoá to (≈300px), đơn vị/chú thích nhỏ hơn (≈90–100px) và đổi
   màu nhấn (vàng `#FFD60A`). Không ép mọi chữ cùng một cỡ.

## Bài học khi làm

- Khi camera tiến lại gần, chủ thể to dần và che chữ nhiều hơn: đặt chữ sao cho **ở cuối đoạn** vẫn còn thấy ~nửa chữ
  (lần đầu đặt ở y=0.29 thì cuối đoạn bị che quá nửa; y=0.25 là vừa với cảnh này).
- Đường viền trên của xe dốc lên phía mui → phần chữ nằm trên mui bị che nhiều hơn phần trên mũi xe. Chấp nhận được;
  nếu cần đều hơn thì dời chữ sang phía mũi xe.
- Chủ thể bị khung cắt mất một phần (xe tràn mép phải) thì tách nền toàn khung bị sót mui/đuôi → công cụ matte đã tự
  cắt vùng quanh chủ thể (lượt 2). Nếu vẫn sót, chỉ định `matte.box`.
