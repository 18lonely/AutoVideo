# Mười kiểu chữ động

Học từ hồ sơ `memory/styles/muoi-kieu-chu-dong.md` (số đo ở đó). Chọn 3–4 kiểu cho một video. Ví dụ cho khung 1080x1920; bỏ `id`, `type: component` cho gọn.

Màu nhấn `#D61AC8` hoặc màu của video. Font đậm `asset:33f2fdbd90de`, vừa `asset:cfb8ba989105`.

## Chữ

**02 Từng từ một.** Từ ghép gộp thành một mục (`"sản phẩm"`), mốc lấy từ `transcript.json`/`voice.json` trừ `start`. `highlight` tô màu cụm chính.
```json
{"component": "WordCaption", "start": 2, "duration": 2, "box": {"x": 0.06, "y": 0.6, "w": 0.88, "h": 0.08},
 "props": {"mode": "single", "words": [{"t": "tập trung", "s": 0, "e": 0.4}, {"t": "vào", "s": 0.4, "e": 0.6}], "font_size": 96, "stroke_width": 0,
           "shadow": true, "highlight": ["tập trung"], "active_color": "#D61AC8", "font_file": "asset:cfb8ba989105"}}
```

**03 Trượt nhoè, 04 Đèn neon.** Neon = thêm `"glow": true`, chỉ một lần mỗi video. Từ ngắn, in hoa.
```json
{"component": "PhraseText", "start": 4.1, "duration": 1.8, "box": {"x": 0.06, "y": 0.6, "w": 0.88, "h": 0.12},
 "props": {"text": "NHANH", "enter": "whip", "exit": "whip", "color": "#D61AC8", "font_size": 230, "font_file": "asset:33f2fdbd90de"}}
```

**09 Hai từ đè nhau.** Từ to như 03. Từ nhỏ ở track trên, vào sau 0,25 giây, box thấp hơn 0,07, lệch phải, trôi chậm, hết cùng lúc với từ to.
```json
{"component": "PhraseText", "start": 4.35, "duration": 1.55, "box": {"x": 0.24, "y": 0.67, "w": 0.88, "h": 0.06},
 "keyframes": [{"t": 0, "x": 0}, {"t": 1.55, "x": 0.03, "ease": "linear"}],
 "props": {"text": "mong đợi", "enter": "whip", "exit": "whip", "font_size": 105, "font_file": "asset:cfb8ba989105"}}
```

**05 Đổi từ.** Hai cụm 09 nối liền, cụm sau bắt đầu đúng lúc cụm trước hết. Từ to giữ nguyên chữ, chỉ đổi từ nhỏ.

**08 Chữ xếp chồng.** `s` của mỗi từ = lúc nói tới từ đó, cách nhau ít nhất 0,4 giây. Ra bằng `"animation_out": "fade"`.
```json
{"component": "RiseStack", "start": 14, "duration": 2, "box": {"x": 0.06, "y": 0.56, "w": 0.88, "h": 0.2}, "animation_out": "fade",
 "props": {"words": [{"t": "khát khao", "s": 0.1, "color": "#D61AC8"}, {"t": "bền bỉ", "s": 0.5}, {"t": "đáng tin", "s": 0.95}], "font_size": 130,
           "font_file": "asset:33f2fdbd90de"}}
```

## Sau người (cần `matte`, xem skill **text-in-scene**)

Thứ tự track: clip gốc → chữ hoặc nét → bản `matte`.

**01 Chữ sau người.** `RiseStack` như 08, `box` cạnh đầu, `leading` 0.85, `align` về phía xa người. Tóc che nhiều nhất một phần ba từ.

**07 Nét vẽ tay.** Không đặt `box`. Hai nét hai bên, một nhạt một đậm, lệch nhau khoảng 0,5 giây.
```json
{"component": "DrawLine", "start": 12.6, "duration": 1.4, "props": {"points": [[0.6, 0.24], [0.74, 0.262], [0.82, 0.23], [0.95, 0.16]], "color": "#D61AC8"}}
```

## Zoom trên clip (bản `matte` phải có cùng `keyframes`)

- **06 Zoom giật** đúng lúc nói từ khoá (ở đây là giây 0,8): `[{"t": 0.77, "scale": 1}, {"t": 0.8, "scale": 1.11, "ease": "linear"}, {"t": 1.25, "scale": 1, "ease": "out"}]`
- **10 Zoom chậm:** `[{"t": 0, "scale": 1}, {"t": 2, "scale": 1.15}]`

## Kiểm tra

`va frames <job> --at` quanh lúc vào và ra, cách nhau 0,07 giây: thấy vệt nhoè rồi chữ rõ, dấu tiếng Việt không bị từ khác che, chữ không đè mặt.
