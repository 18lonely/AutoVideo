# Bộ mẫu "thẻ kính xanh"

Dùng với hồ sơ `memory/styles/nguoi-noi-the-kinh-xanh.md`. Bốn mẫu ghép với nhau; mốc trong `props` đều là giây trong item, lấy từ `transcript.json` trừ `start`.

Font (có sẵn trên máy, thư mục `C:/Users/BaoHaiyan18/AppData/Local/Microsoft/Windows/Fonts/`): `font_file` BeVietnamPro-ExtraBold.ttf, `lead_font`
BeVietnamPro-SemiBold.ttf, `soft_font` PlayfairDisplay-BoldItalic.ttf. Máy khác không có thì dùng Montserrat và Times Bold Italic trong kho.

## Thứ tự track, từ dưới lên

1. `main`: clip người nói.
2. `BlurVeil` `tone: none` → bản `matte: {"subject": "person"}` của **cùng clip, cùng `trim_start`, `keyframes`, `grade`**, `volume: 0`: chỉ cho đoạn mở đầu.
3. Dải tối `color` `#0B1533`, `opacity` 0,62, `mask_gradient`: một dải trên (`to bottom`), một dải ở ngực (`to top`). Cần khi nền quay nhiều màu.
4. `BlurVeil` `tone: light` hoặc `dark`: câu chốt.
5. Chữ và thẻ. Hai cụm nối nhau sát giờ thì đặt hai track.

## Câu mẫu

```json
{"id": "gia", "type": "component", "component": "MixText", "start": 9.92, "duration": 2.03, "box": {"x": 0.07, "y": 0.615, "w": 0.8, "h": 0.15},
 "props": {"font_size": 84, "font_file": "…", "lead_font": "…", "soft_font": "…", "rows": [
   {"x": -1.2, "parts": [{"t": "6S Gift mang đến", "s": 0.02}]},
   {"parts": [{"t": "mức giá", "s": 0.93, "v": "key", "box": "blue"}, {"t": "cạnh tranh", "s": 1.36, "v": "soft"}]}]}}
```

- Cả cụm mờ đi trong 0,18 giây cuối item: cho item kết thúc ngay khi cụm sau bắt đầu.
- Muốn chữ có sẵn ở khung đầu tiên (ảnh bìa) thì đặt `s` âm, ví dụ -0,4.
- Trên màn nhoè sáng: `tone: "dark"`. Con số chốt: `scale` 2,5–2,8 cho dòng đó.
- `roll: true` ở một phần có số: từng chữ số lăn từ 0 tới đích, xong sau khoảng 0,7 giây. Chỉ dùng cho con số chốt, đặt `s` trước lúc đọc số khoảng 0,05 giây.
- `GlassCards` `into`: thẻ trượt vào thẻ nhận đúng lúc nói "cho…", "đưa vào…". Thẻ nhận hiện sẵn từ đầu; nhiều thẻ thì thẻ gần trượt trước, cách nhau khoảng 0,2 giây;
  để item kéo dài thêm ít nhất 0,6 giây sau cú trượt cuối.
- Nhãn thẻ khi có 3 thẻ: tối đa khoảng 10 ký tự (`font_size` 44), dài hơn thì đưa xuống `sub`.
- Chữ không tự co. `font_size` 84: dòng có ô nền và chữ `soft` 17 ký tự rộng khoảng 78% khung; dòng 11 ký tự thì 100–112.
- Mỗi cụm tối đa một ô nền. Vùng trên đầu và vùng ngực không nói hai ý khác nhau cùng lúc.
- `BlurVeil` làm nhoè cả chữ ở track dưới nó: chữ phải nằm track trên.
