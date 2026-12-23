---
name: color-lut
description: Chỉnh màu footage trong timeline VideoAuto bằng grade (sáng, tương phản, bão hoà, ấm/lạnh) và LUT .cube (lut, lut_strength). Dùng khi footage quay thật cần tông màu điện ảnh/ấm/lạnh, đồng bộ màu giữa các clip, hoặc người dùng yêu cầu "chỉnh màu".
---

# Chỉnh màu

## Chỉnh cơ bản (`grade`)

```json
{"id": "clip1", "type": "video", "src": "...", "start": 0, "duration": 5,
 "grade": {"brightness": 0.15, "contrast": 0.1, "saturation": 0.08, "temperature": 0.1}}
```
| Thanh (−1 đến 1, 0 = giữ nguyên) | Tác dụng |
|---|---|
| `brightness` | Sáng/tối (1 = gấp đôi) |
| `contrast` | Tương phản |
| `saturation` | Bão hoà (−1 = đen trắng) |
| `temperature` | Dương = ấm, âm = lạnh |
| `tint` | Dương = hồng, âm = xanh lá (sửa ám xanh đèn huỳnh quang) |

- Dùng để **sửa lỗi** (tối, ám màu) và cho các clip khớp nhau; LUT dùng để **tạo tông**. Có cả hai thì `grade` áp sau LUT.
- Mỗi lần chỉnh nhẹ: ±0,05–0,2. Vượt ±0,3 thường làm cháy sáng hoặc da mất tự nhiên.
- Cùng cảnh thì cùng `grade`: `uv run va edit <job> "c*" grade.brightness=0.1 grade.temperature=0.08 --agent <id>`; bỏ: `grade=null`.
- Dùng được cho `video`/`image`, kể cả item có `matte`, `chroma_key`, `transparent`. Bản `matte` phải cùng `grade` với clip gốc.

## Tạo tông bằng LUT

Kho có 20 LUT: `uv run va assets search "" --kind lut`.

```json
{"id": "clip1", "type": "video", "src": "asset:<footage>", "start": 0, "duration": 5,
 "lut": "asset:<lut-id>", "lut_strength": 0.7}
```

- Khi render, ffmpeg áp LUT lên **bản sao** đoạn được dùng (file gốc không đổi). Hỗ trợ `video` và `image`.
- `lut_strength` 0,5–0,8 là an toàn; 1,0 dễ gắt với LUT điện ảnh.
- Cùng một cảnh/người nói: dùng **cùng một LUT và cùng strength** cho mọi clip để màu đồng nhất.
- LUT `1.0 NC - Amber.cube` (thư mục RAW talking head): tông ấm, đã dùng cho video talking head mẫu của người dùng —
  ưu tiên cho talking head trong nhà nếu người dùng không yêu cầu khác.
- Các LUT `*-STD` / `* - Standard` (Adoras, Choweed, Esromen, Gyrenam, Suppol, C-/F-/H-/W-/X-xxxx): bộ màu chuẩn
  điện ảnh; thử 2–3 LUT trên một khung (`va frames`) rồi chọn, ghi lý do vào `meta.reason`.

## Không dùng

- Cho chữ, đồ hoạ, emoji, ảnh minh hoạ PNG (LUT làm sai màu thương hiệu/chữ).
- Cho video có alpha (`transparent`) hoặc item có `chroma_key` (schema sẽ báo lỗi).
- Chồng 2 LUT lên một clip.

Sau khi render, xem khung hình (`va frames`): da người phải tự nhiên, không ám xanh/cam quá mức; nếu có thì giảm
`lut_strength`.
