---
name: timeline-authoring
description: Viết timeline.json cho VideoAuto (bước timeline): sắp xếp video, ảnh, chữ, âm thanh, SFX theo thời gian để Remotion render. Dùng khi dựng, sửa nhịp, thêm chữ/hiệu ứng/âm thanh vào video.
---

# Viết timeline.json

Schema đầy đủ: `schemas/timeline.schema.json`. Đơn vị thời gian: **giây**.

## Xem và sửa timeline đã có

Không đọc hay ghi lại cả `timeline.json` khi chỉ sửa vài chỗ:

| Việc | Lệnh |
|---|---|
| Xem tổng thể, mỗi item một dòng | `uv run va timeline <job>` (`--track subs` kể cả từng dòng phụ đề, `--item key*` JSON đầy đủ) |
| Sửa | `uv run va edit <job> hook start=0.8 color=#FFD60A box.y=0.2 --agent <id>` |
| Sửa hàng loạt | `uv run va edit <job> "key*" props.font_size=100 --agent <id>` |
| Về mặc định / xoá | `uv run va edit <job> hook lut=null` · `uv run va edit <job> hook --delete` (kèm `--agent <id>`) |
| Thêm item | `uv run va edit <job> sfx8 --add-to sfx type=audio src=asset:<id> start=3 duration=1 --agent <id>` |
| Phụ đề từng từ | `uv run va captions <job> --agent <id>` (skill **footage-editing**) |
| Đã đổi gì | `uv run va diff <job>` · `--list` các bản · `--from <số>` |

- Khoá viết tắt (`color`, `font_size`...) tự vào `style` của item chữ hoặc `props` của template. Prop trùng tên trường của
  item thì ghi đủ: `props.style=rise`.
- Bước timeline đã xong thì phải `va step reopen` trước, lệnh sẽ nhắc.
- Dựng lần đầu thì vẫn viết `timeline.json` bằng tay, trừ phụ đề.

## Đọc trước

`platform.json` (kích thước, fps, safe_area), `script.json`, `voice.json` (nếu có), `ingest.json` (pipeline footage),
`edit_plan.json` (pipeline footage, nếu có; cách đổi sang timeline ở cuối skill `footage-editing`),
`memory/rules/`, `memory/styles/<style_profile>.md` (nếu brief có; sau khi render thì so lại theo skill `style-learning`).

Có `voice.json` (giọng đọc) thì giọng quyết định nhịp: đặt một item `{"id": "voice", "type": "audio", "src":
"audio/voice.wav", "start": 0, "duration": <voice.json duration>}` ở track `voice`, hình và chữ của mỗi segment bắt đầu theo
`segments[].start`, phụ đề sinh bằng `va captions`.

## Cấu trúc

```json
{
  "version": 1,
  "width": 1080, "height": 1920, "fps": 30,
  "background": "#000000",
  "tracks": [
    {"id": "main",  "kind": "video",   "items": []},
    {"id": "fx",    "kind": "overlay", "items": []},
    {"id": "text",  "kind": "text",    "items": []},
    {"id": "voice", "kind": "audio",   "items": []},
    {"id": "sfx",   "kind": "audio",   "items": []},
    {"id": "music", "kind": "audio",   "items": []}
  ]
}
```
Track sau nằm **đè lên** track trước. `width/height/fps` phải trùng `platform.json`.

## Item

| Trường | Ý nghĩa |
|---|---|
| `id` | Duy nhất trong cả timeline |
| `type` | `video` · `image` · `audio` · `text` · `color` · `component` (template GSAP, kèm `component` + `props` — xem skill **remotion-gsap**, `va templates`) |
| `start`, `duration` | Giây bắt đầu và thời lượng trên timeline |
| `src` | **`asset:<id>`** (từ `va assets search`, ưu tiên), đường dẫn tuyệt đối, hoặc tương đối so với thư mục job |
| `trim_start` | Bỏ qua N giây đầu của file nguồn |
| `playback_rate` | Tốc độ (speed ramp đơn giản) |
| `volume` | 0–4 (voice ≈ 1, SFX 0,4–0,8, nhạc nền 0,1–0,25) |
| `fade_in`, `fade_out` | Số giây tiếng to dần / nhỏ dần (video, audio) |
| `duck` | Chỉ cho nhạc nền: `{}` = tự nhỏ khi có giọng — xem skill **sfx-sound-design** |
| `denoise` | Lọc ồn nền của clip có giọng, số dB muốn giảm (12 vừa, 20 mạnh) — xem skill **sfx-sound-design** |
| `box` | `{x,y,w,h}` theo tỉ lệ khung (0–1); bỏ trống = phủ toàn khung |
| `fit` | `cover` (lấp đầy) / `contain` (vừa khung) |
| `blend` | `screen` cho light leak / ánh sáng nền đen, `multiply` cho texture giấy |
| `transparent` | `true` cho video có kênh alpha (MOV ProRes 4444) |
| `animation_in/out` | `none` · `fade` · `slide-up` · `pop` · `zoom-in` (zoom-in = Ken Burns chậm cho ảnh). Riêng `animation_in` có `flash`: bóng trắng chớp hai lần trong 0,17 giây, cho chữ hoặc hình đã tách nền (`matte`, `transparent`, `chroma_key`) |
| `rotation`, `flip_h`, `flip_v` | Xoay (độ); lật trái–phải, trên–dưới (video, ảnh) |
| `crop` | `{"x": 0.2, "y": 0, "w": 0.6, "h": 1}`: phần hình nguồn giữ lại (0–1), rồi mới lấp khung theo `fit` |
| `keyframes` | Mốc chuyển động, xem mục "Chuyển động" bên dưới |
| `transition` | `{"type": "dissolve", "duration": 0.5}` đặt ở clip **sau**: chuyển từ clip liền trước cùng track — xem skill **transitions-overlays** |
| `grade` | `{"brightness": 0.1, "contrast": 0.1, "saturation": 0, "temperature": 0.1, "tint": 0}` (−1 đến 1): chỉnh màu cơ bản — xem skill **color-lut** |
| `lut`, `lut_strength` | LUT màu cho footage (`asset:<id>`), độ mạnh 0–1 — xem skill **color-lut** |
| `chroma_key` | `{"color": "#00ff00", "similarity": 0.3, "blend": 0.1}` tách phông xanh — xem skill **transitions-overlays** |
| `matte` | `{}` hoặc `{"box": {...}}`: chỉ giữ chủ thể chính của video/ảnh (chữ nằm sau chủ thể) — xem skill **text-in-scene**. `{"areas": [{"points": [[x, y]]}]}`: giữ vùng bất kỳ của ảnh — xem skill **color-pop** |
| `mask_gradient` | `{"direction": "to bottom", "start": 0.55, "end": 1.0}`: item mờ dần theo hướng |
| `style` (text) | `font_size`, `color`, `font_family`, `font_file` (`asset:<id>` font có `font_vi`), `font_weight`, `stroke_color`, `stroke_width`, `background`, `align`, `position` (`top`/`center`/`bottom`) |
| `style` (color) | `color` |
| `meta` | Ghi `asset_id`, `reason` (vì sao chọn asset này): dữ liệu để hệ thống học |

## Chuyển động (`keyframes`)

Mỗi mốc có `t` (giây từ đầu item) và các thuộc tính cần đổi: `x`, `y` (dời thêm, 0.1 = 10% khung), `scale` (1 = cỡ gốc),
`rotate` (độ), `opacity` và `volume` (nhân với giá trị của item). Giữa hai mốc thì chạy dần; `ease`: `smooth` (mặc định), `linear`, hoặc `out`
(nhanh lúc đầu rồi hãm lại, hợp với zoom nhấn).

```json
{"id": "c3", "type": "video", "src": "...", "start": 12, "duration": 4,
 "keyframes": [{"t": 0, "scale": 1}, {"t": 0.3, "scale": 1.2, "y": 0.04}]}
```
- Phóng nhấn vào mặt/sản phẩm: `scale` 1 → 1,15–1,3 trong 0,2–0,4 giây đúng lúc nói từ quan trọng. Phóng quanh tâm khung,
  nên dời `x`, `y` để điểm cần nhìn vào giữa; giữ |x|, |y| ≤ (scale − 1) / 2 để không hở nền.
- Zoom xong thì đứng yên, không chạy chậm suốt cảnh. Có chữ sắp vào thì lùi ra (1,2 → 1) ngay trước chữ, tiến lại khi chữ ra.
- Phóng mạnh vào chi tiết (2–3 lần trong 0,5 giây) mà máy quay đang di chuyển: đặt `playback_rate` khoảng 0,4 để chi tiết không trôi khỏi khung.
- Item có `matte` nằm trên chữ thì phải có **cùng** `keyframes`, `rotation`, `crop` với clip gốc.
- Sửa nhanh: `uv run va edit <job> c3 'keyframes=[{"t":0,"scale":1},{"t":0.3,"scale":1.2}]' --agent <id>`; bỏ: `keyframes=null`.

## Chọn tài nguyên

Tìm asset bằng `uv run va assets search ...` (skill **asset-library**), rồi theo skill chuyên biệt:
**sfx-sound-design** (âm thanh), **transitions-overlays** (chuyển cảnh, lớp phủ), **graphic-elements** (emoji, mũi tên,
sticker, nền), **typography-fonts** (font tiếng Việt), **color-lut** (màu). Ghi `meta.reason` cho mỗi asset đã chọn.
Áp đúng cờ của asset: `alpha` → `transparent: true` (video), `dark_bg` → `blend: "screen"`, `greenscreen` → `chroma_key`.

## Nguyên tắc dựng

- **Hook**: 1–3 giây đầu phải có chuyển động / chữ lớn / SFX. Không bắt đầu bằng khung tĩnh.
- **Ngắt nhịp** khoảng 3–5 giây/lần (đổi cảnh, zoom, chữ mới, SFX). Đặt SFX đúng frame chuyển cảnh.
- **Chữ** nằm trong safe_area của nền tảng; chữ trắng nên có `stroke_width` 6–10 hoặc `background` để đọc được trên mọi nền (trừ `PhraseText`, xem **typography-fonts**).
  Mỗi dòng ngắn, ≤ 2 dòng.
- **Âm thanh**: voice luôn rõ nhất; nhạc nền luôn có `duck: {}`; không để SFX chồng lên từ quan trọng.
- Mọi item phải nằm trong tổng thời lượng mong muốn; không để khoảng trống đen trên track main.
- File DaVinci (`.drfx`…) không dùng được, chỉ dùng video/ảnh/âm thanh thường (catalog đã loại sẵn).
- Đồ hoạ/SFX canh theo sự kiện: `start = thời_điểm − peak_time` của asset.

Kiểm tra: `uv run va validate timeline <job-dir>/timeline.json` → `va step done <job> timeline --agent <id>`.
