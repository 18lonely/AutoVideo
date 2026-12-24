---
name: typography-fonts
description: Chọn font và kiểu chữ cho chữ trên màn hình/phụ đề trong VideoAuto, bảo đảm hiển thị đủ dấu tiếng Việt (font_vi), nạp font từ kho qua style.font_file. Dùng khi đặt chữ tiêu đề, hook, phụ đề, CTA hoặc người dùng muốn đổi phong cách chữ.
---

# Font và chữ

Kho có ~3.600 font nhưng **chỉ 45 họ font có đủ dấu tiếng Việt**. Chữ tiếng Việt bắt buộc dùng font có cờ `font_vi`:

```
uv run va assets search "<tên font hoặc kiểu>" --kind font --font-vi
```
Mỗi kết quả có `font_family` và thumbnail chữ mẫu "Việt Nam 2026" để xem kiểu chữ.

```json
{"id": "hook", "type": "text", "text": "90% người mất khách\nở câu đầu tiên",
 "style": {"font_file": "asset:<font-id>", "font_size": 88, "font_weight": 800,
           "color": "#ffffff", "stroke_width": 10, "stroke_color": "#000000"}}
```
Không có `font_file` thì dùng font hệ thống "Segoe UI" (đủ dấu tiếng Việt).

## Gợi ý theo phong cách (đều có font_vi)

| Phong cách | Họ font |
|---|---|
| Hiện đại, sạch (mặc định tốt) | Montserrat, Roboto, Quicksand, Helvetica, Futura |
| Đậm, giật tít, thumbnail | Impact, Montserrat (Black/ExtraBold), ChunkFive Ex, Cocogoose ProTrial, Futura-Black |
| Sang trọng, điện ảnh | Cormorant, Cambria, Times New Roman, Gentium |
| Mềm mại, viết tay, cảm xúc | SVN-Last Paradise, Virgula Vulgaris |
| Công nghệ, game | CRYSIS, Resist Sans Display, Sports World, Consolas |

Font ghi `PERSONAL USE` / `Trial` trong tên: chỉ dùng cho video cá nhân (dự án hiện là dùng cá nhân).

## Quy tắc chữ trên video ngắn

- Hook: 60–100 px (khung 1080 rộng), ≤ 2 dòng, ≤ 6 từ/dòng; phụ đề: 48–64 px.
- Chữ trắng luôn có `stroke_width` 6–10 viền đen hoặc `background` (ví dụ `rgba(0,0,0,0.6)`). Ngoại lệ: `PhraseText` dùng bóng mềm, không viền;
  khung hình sáng hoặc rối thì lót nền tối dần phía dưới chữ (mẫu bên dưới).
- Tối đa 2 họ font trong một video (1 tiêu đề + 1 nội dung).
- Nằm trong safe area; không đặt chữ đè lên mặt người.
- `CC Ultimatum` có cờ `font_vi` nhưng vẽ "Ử/ử" thành "Ư/ư": tránh chữ này hoặc dùng font khác (Montserrat, Cocogoose, URW DIN đủ).
- Nhấn từ khoá bằng màu (vàng `#FFD60A`, đỏ `#E63946`) thay vì thêm font mới.

## Cụm chữ xếp chồng theo lời nói (`PhraseText`)

Dùng khi muốn ít chữ mà nhấn mạnh, hoặc hồ sơ `vlog-chu-do` / `nguoi-noi-chu-tim` (số đo đầy đủ nằm trong `memory/styles/`).

- Hai cấp: câu dẫn nhỏ, nhạt hơn; từ khoá to gấp 1,5–2,5 lần, một màu nhấn duy nhất. Mỗi cấp một item, các item ra cùng lúc.
- Mỗi cụm vào đúng lúc nói tới từ đó. Chữ của cảnh sau được lên trước điểm cắt hình 0,1–0,4 giây.
- Độ đậm, nghiêng lấy từ chính file font (chọn Montserrat Black, Light Italic…), không đặt được bằng prop.

```json
{"id": "dim", "type": "color", "start": 0.6, "duration": 2.45, "style": {"color": "#0b0b10"}, "opacity": 0.9,
 "box": {"x": 0, "y": 0.42, "w": 1, "h": 0.58}, "mask_gradient": {"direction": "to top", "start": 0.45, "end": 1},
 "animation_in": "fade", "animation_out": "fade"},
{"id": "lead", "type": "component", "component": "PhraseText", "start": 0.75, "duration": 2.25,
 "box": {"x": 0.05, "y": 0.625, "w": 0.83, "h": 0.045},
 "props": {"text": "KIẾM TIỀN CHỈ SAU", "font_file": "asset:a9f4c8afde01", "font_size": 58, "enter": "words", "exit": "drop"}},
{"id": "key", "type": "component", "component": "PhraseText", "start": 1.15, "duration": 1.85,
 "box": {"x": 0.05, "y": 0.675, "w": 0.83, "h": 0.085},
 "props": {"text": "30 NGÀY", "font_file": "asset:d0437071a8aa", "font_size": 140, "color": "#7B61FF", "enter": "blur", "exit": "drop"}}
```
`dim` nằm ở track dưới track chữ, vào trước chữ khoảng 0,15 giây.

## Khẩu hiệu hai dòng (`SloganText`)

Dùng cho quảng cáo, du lịch, thể thao, hoặc hồ sơ `quang-cao-chu-cam`. Dòng 1 giữ nguyên cả video, chỉ đổi `sub` và `shape` theo cảnh.

```json
{"id": "s1", "type": "component", "component": "SloganText", "start": 0.2, "duration": 2.2,
 "box": {"x": 0.04, "y": 0.12, "w": 0.92, "h": 0.24},
 "props": {"text": "BỨT PHÁ", "sub": "MỌI GIỚI HẠN", "shape": "bend", "horizon": 1.6, "font_file": "asset:81f6cf4a814f", "font_size": 285}}
```
- `bend` cần dòng chính từ 2 từ. `slant` dùng font nghiêng `asset:e7c878ba23c9`, `tilt` 0,42, `horizon` 0,25; chữ lệch về phía to nên dời `box.x` khoảng -0,05.
- Chữ không tự co: chỉnh `font_size` để dòng chính rộng khoảng 80% khung; dòng phụ trên 12 ký tự thì giảm `sub_scale` còn khoảng 0,38.
- Nền sáng: `sub_color` `#2B2B2B`. Để chủ thể che chữ: đặt bản `matte` ở track trên (skill **text-in-scene**).

## Cụm 3 tầng so le (`StackText`)

Dùng khi người nói trước máy, hoặc hồ sơ `nguoi-noi-xanh-ngoc`. Một item cho cả cụm, đặt ở ngực, không che mặt.

```json
{"id": "s1", "type": "component", "component": "StackText", "start": 0.1, "duration": 1.9,
 "box": {"x": 0.06, "y": 0.58, "w": 0.88, "h": 0.17},
 "props": {"lead": "Không ai", "text": "TIN TÔI KỂ", "tail": "CHUYỆN NÀY", "times": [0, 0.15, 0.4, 0.55, 0.7, 0.95, 1.15],
           "font_file": "asset:8c9e5b4a2a41", "lead_font": "asset:ec3450490ee1", "tail_font": "asset:81f6cf4a814f"}}
```
- `times`: mỗi từ một mốc, đếm liền dẫn → chính → đuôi, tính theo giây trong item. Tầng chính một dòng, không tự co: trên 14 ký tự thì giảm `font_size`.
- Là ngoại lệ của luật tối đa 2 họ font: tầng đuôi dùng font hẹp riêng.

## Từ khoá uốn quanh người (`ArcText`), chớp bóng trắng (`flash`)

Hồ sơ `chu-cong-quanh-nguoi` thì dùng chữ 3D `SceneText`, đọc `chu-3d.md` cùng thư mục: người dùng đã chê bản phẳng này là thiếu chiều sâu. `ArcText` chỉ cho một từ
cong đơn giản. Từ nối nhỏ, trắng, thẳng (`PhraseText` `enter: cut`); từ khoá to, một màu nhấn, uốn cong.

```json
{"id": "key", "type": "component", "component": "ArcText", "start": 0.71, "duration": 0.8, "animation_in": "flash",
 "props": {"text": "QUẢNG CÁO", "x": 0.51, "y": 0.43, "radius": 0.31, "font_size": 132, "color": "#D00000", "enter": "cut", "font_file": "asset:33f2fdbd90de"}}
```
- `x`, `y` = giữa đầu người, đo bằng `va frames <file> --grid`; clip có `keyframes` thì tính theo vị trí **sau** khi phóng, dời. Không đặt `box`.
- Vòng trên (`angle` 0): đặt ở track giữa clip gốc và bản `matte` để tóc che chân chữ. Vòng dưới (`angle` 180): đặt trên bản `matte`, nằm ở ngực.
- `flash` chỉ cho từ mạnh nhất, tối đa 3–4 lần mỗi 10 giây, luôn kèm `enter: cut`. Từ khoá khác để `enter: letters`. Nhấn vào người: tách bản `matte` tại giây đó, đoạn sau có `animation_in: "flash"`.
- Đọc từ trên xuống, trái sang phải: từ nối trước ở trên vòng chữ, phần sau ở ngực.

## Thẻ kính xanh (`MixText`, `StepTitle`, `GlassCards`, `BlurVeil`)

Người nói trước máy chia ý 1, 2, 3, hoặc hồ sơ `nguoi-noi-the-kinh-xanh`: đọc `the-kinh-xanh.md` cùng thư mục.

## Khối vuông tím (`PixelText`, `GlowRing`, `ArcText` `enter: roll`)

Nền trắng, chủ thể tách nền, từ khoá rất to; hoặc hồ sơ `khoi-vuong-tim-nen-trang`: đọc `khoi-vuong-tim.md` cùng thư mục.

## Mười kiểu chữ động

Từng từ một, trượt nhoè, neon, đổi từ, chữ xếp chồng, hai từ đè nhau, chữ sau người, nét vẽ tay, zoom giật, zoom chậm: đọc `muoi-kieu-chu.md` cùng
thư mục khi người dùng muốn chữ động mạnh hoặc chọn hồ sơ `muoi-kieu-chu-dong`. Mỗi video chọn 3–4 kiểu.

Sau render, xem khung hình: thấy ô vuông/thiếu dấu → font không đủ tiếng Việt, đổi font có `font_vi`.
