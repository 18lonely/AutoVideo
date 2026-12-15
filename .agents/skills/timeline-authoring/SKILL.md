---
name: timeline-authoring
description: Viết timeline.json cho VideoAuto (bước timeline): sắp xếp video, ảnh, chữ, âm thanh, SFX theo thời gian để Remotion render. Dùng khi dựng, sửa nhịp, thêm chữ/hiệu ứng/âm thanh vào video.
---

# Viết timeline.json

Schema đầy đủ: `schemas/timeline.schema.json`. Đơn vị thời gian: **giây**.

## Đọc trước

`platform.json` (kích thước, fps, safe_area), `script.json`, `voice.json` (nếu có), `ingest.json` (pipeline footage),
`memory/rules/`.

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
| `box` | `{x,y,w,h}` theo tỉ lệ khung (0–1); bỏ trống = phủ toàn khung |
| `fit` | `cover` (lấp đầy) / `contain` (vừa khung) |
| `blend` | `screen` cho light leak / ánh sáng nền đen, `multiply` cho texture giấy |
| `transparent` | `true` cho video có kênh alpha (MOV ProRes 4444) |
| `animation_in/out` | `none` · `fade` · `slide-up` · `pop` · `zoom-in` (zoom-in = Ken Burns chậm cho ảnh) |
| `lut`, `lut_strength` | LUT màu cho footage (`asset:<id>`), độ mạnh 0–1 — xem skill **color-lut** |
| `chroma_key` | `{"color": "#00ff00", "similarity": 0.3, "blend": 0.1}` tách phông xanh — xem skill **transitions-overlays** |
| `matte` | `{}` hoặc `{"box": {...}}`: chỉ giữ chủ thể chính của video/ảnh (chữ nằm sau chủ thể) — xem skill **text-in-scene** |
| `mask_gradient` | `{"direction": "to bottom", "start": 0.55, "end": 1.0}`: item mờ dần theo hướng |
| `style` (text) | `font_size`, `color`, `font_family`, `font_file` (`asset:<id>` font có `font_vi`), `font_weight`, `stroke_color`, `stroke_width`, `background`, `align`, `position` (`top`/`center`/`bottom`) |
| `style` (color) | `color` |
| `meta` | Ghi `asset_id`, `reason` (vì sao chọn asset này): dữ liệu để hệ thống học |

## Chọn tài nguyên

Tìm asset bằng `uv run va assets search ...` (skill **asset-library**), rồi theo skill chuyên biệt:
**sfx-sound-design** (âm thanh), **transitions-overlays** (chuyển cảnh, lớp phủ), **graphic-elements** (emoji, mũi tên,
sticker, nền), **typography-fonts** (font tiếng Việt), **color-lut** (màu). Ghi `meta.reason` cho mỗi asset đã chọn.
Áp đúng cờ của asset: `alpha` → `transparent: true` (video), `dark_bg` → `blend: "screen"`, `greenscreen` → `chroma_key`.

## Nguyên tắc dựng

- **Hook**: 1–3 giây đầu phải có chuyển động / chữ lớn / SFX. Không bắt đầu bằng khung tĩnh.
- **Ngắt nhịp** khoảng 3–5 giây/lần (đổi cảnh, zoom, chữ mới, SFX). Đặt SFX đúng frame chuyển cảnh.
- **Chữ** nằm trong safe_area của nền tảng; chữ trắng nên có `stroke_width` 6–10 hoặc `background` để đọc được trên mọi nền.
  Mỗi dòng ngắn, ≤ 2 dòng.
- **Âm thanh**: voice luôn rõ nhất; nhạc nền nhỏ dưới voice; không để SFX chồng lên từ quan trọng.
- Mọi item phải nằm trong tổng thời lượng mong muốn; không để khoảng trống đen trên track main.
- File DaVinci (`.drfx`…) không dùng được, chỉ dùng video/ảnh/âm thanh thường (catalog đã loại sẵn).
- Đồ hoạ/SFX canh theo sự kiện: `start = thời_điểm − peak_time` của asset.

Kiểm tra: `uv run va validate timeline <job-dir>/timeline.json` → `va step done <job> timeline --agent <id>`.
