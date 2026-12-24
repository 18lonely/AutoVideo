# Bộ mẫu "khối vuông tím"

Dùng với hồ sơ `memory/styles/khoi-vuong-tim-nen-trang.md`: nền trắng, chủ thể tách nền, mỗi câu gồm câu dẫn nhỏ → từ khoá to từ khối vuông → vòng sáng → chữ cong.
Mốc trong `props` là giây trong item. Font: Be Vietnam Pro ExtraBold (từ khoá, chữ cong), Regular (câu dẫn); đường dẫn ở `the-kinh-xanh.md` cùng thư mục.

## Thứ tự track, từ dưới lên

1. `voice`: item `audio`, `src` là chính clip quay (lấy tiếng).
2. `color` `#FFFFFF` phủ khung.
3. Câu dẫn (`MixText`) và từ khoá (`PixelText`).
4. `GlowRing`: trên từ khoá, dưới chủ thể.
5. Clip quay có `"matte": {"subject": "person"}`, `volume: 0`.
6. `ArcText` `enter: roll`: trên chủ thể, ở ngực.

## Câu mẫu (từ khoá đọc ở giây 1,15)

```json
{"id": "k1", "type": "component", "component": "PixelText", "start": 1.06, "duration": 1.09, "box": {"x": 0.06, "y": 0.18, "w": 0.81, "h": 0.135},
 "props": {"text": "quà tặng", "font_file": "…"}}
{"id": "v1", "type": "component", "component": "GlowRing", "start": 1.3, "duration": 0.8, "props": {"x": 0.53, "y": 0.4, "seed": 1}}
{"id": "c1", "type": "component", "component": "ArcText", "start": 1.45, "duration": 0.85,
 "props": {"text": "doanh nghiệp", "x": 0.53, "y": 0.45, "radius": 0.33, "angle": 180, "font_size": 104, "color": "#692AD8", "outline_color": "#FFFFFF",
           "enter": "roll", "trail": "squares", "font_file": "…"}}
```

- `PixelText`: `start` sớm hơn lúc đọc khoảng 0,1 giây. Bỏ trống `font_size` để chữ tự vừa khít `box`; mọi từ khoá dùng chung một `box`. Item dài ít nhất 0,75 giây: đọc
  được sau khoảng 0,6 giây, mờ đi ở 0,2 giây cuối. Từ 1–2 âm tiết là đẹp nhất, trên 12 ký tự thì chữ nhỏ và mất lực.
- `GlowRing`: bắt đầu sau `PixelText` 0,2–0,25 giây, `x`, `y` = giữa đầu chủ thể tại giây đó. Mỗi lần một `seed`. Hai từ khoá sát nhau thì bỏ vòng ở từ sau.
- `ArcText` `roll`: lăn 0,4 giây rồi mới đọc được, nên `start` sớm hơn lời khoảng 0,1 giây và item dài ít nhất 0,8 giây. `x` = tâm người; chữ nằm ở `y` + `radius` × rộng / cao.
  `trail`: `squares` một lần mỗi video, còn lại `line` hoặc `none`. Trên áo tối hoặc nền rối phải có `outline_color`.
- Câu dẫn: `MixText` `align: left`, phần `v: key` với `font_file` là font mảnh, `color_from` `#8F78D6`, `color_to` `#1D084D`, `tone: dark`. Chuyển màu tính lại ở mỗi phần, không
  chạy liền cả dòng.
- Cụm cũ và cụm mới đặt sát hoặc gối nhau khoảng 0,05 giây.

## Lưu ý

- Nền trắng làm lộ mọi vết tách nền sót. Kho hàng, kệ đồ sau lưng dễ dính vào tóc và tay áo khi người di chuyển: chọn clip nền trơn, hoặc xem từng khung trước khi dùng.
- Màu mặc định cho nền sáng. Nền tối thì đổi `color_from`, `color_to` sang tông sáng.
