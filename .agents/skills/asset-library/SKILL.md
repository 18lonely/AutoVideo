---
name: asset-library
description: Tìm và dùng tài nguyên trong kho VideoAuto (11.000+ ảnh PNG, video chuyển cảnh, emoji, SFX, font, LUT) qua catalog. Dùng khi cần chọn asset cho timeline, thêm tài nguyên mới vào kho, hoặc gắn nhãn/phân loại kho.
---

# Kho tài nguyên (catalog)

Kho **chỉ đọc**: không sửa, đổi tên, di chuyển hay xoá file trong `D:\VideoAssets` và kho cũ (`config/settings.toml`).
Mọi tra cứu đi qua catalog `D:\VideoAssets\_catalog\catalog.sqlite` bằng lệnh `uv run va assets ...` (hoặc MCP
`assets_search`, `assets_show`, `assets_stats`).

## Tìm asset

```
uv run va assets search "<từ khoá>" [--kind image|video|audio|font|lut] [--category <tiền tố>]
    [--min-dur N] [--max-dur N] [--orientation vertical|horizontal|square]
    [--alpha] [--dark-bg] [--greenscreen] [--font-vi] [--limit 8] [--full]
```
- Từ khoá có dấu hay không dấu đều được ("khói" = "khoi"). Tìm theo tên file, thư mục, nhãn, mô tả.
- Kết quả có `src` dạng **`asset:<id>`**: dùng thẳng làm `src`/`lut`/`style.font_file` trong `timeline.json`
  (khi render, file được chép sang job, file gốc không bị đụng).
- Xem kỹ một asset: `uv run va assets show <id>` (đường dẫn, thông số, `use_cases`, `avoid`, thumbnail).
- Muốn **nhìn** trước khi chọn: mở `thumb` (có trong `assets show` hoặc `search --full`, ảnh JPG), hoặc tạo bảng ảnh cả thư mục:
  `uv run va assets sheet <root> "<folder>"`.

## Ý nghĩa các cờ (`flags`)

| Cờ | Ý nghĩa | Cách dùng trong timeline |
|---|---|---|
| `alpha` | Có nền trong suốt (PNG, MOV ProRes 4444) | Video: `"transparent": true`. Ảnh: dùng thẳng |
| `dark_bg` | Nền đen, phần sáng là hiệu ứng (light leak, khói, lửa, hạt) | `"blend": "screen"` |
| `greenscreen` | Có phông xanh lá | `"chroma_key": {}` (mặc định #00ff00) |
| `animated` | GIF động | Hiện chỉ render khung đầu, ưu tiên bản video |
| `font_vi` / `font_no_vi` | Font có / thiếu dấu tiếng Việt | Chữ tiếng Việt CHỈ dùng font có `font_vi` |

Trường `peak_time` (giây): video = khung sáng nhất (light leak, film burn); audio = điểm to nhất (whoosh, hit).
Dùng để canh đúng điểm cắt: `start = thời_điểm_cắt − peak_time`.

## Bản đồ kho (category → khi nào dùng)

| Nhóm | Số lượng | Dùng khi |
|---|---|---|
| `audio/sfx/*` (whoosh, hit-impact, riser, glitch, paper, camera, fire, ambience, atmosphere, mixed) | ~340 | Xem skill **sfx-sound-design** |
| `video/transitions/*` (light-leak, film-burn, light-wipe, flash, bokeh, flame, letters, greenscreen, greenscreen-paper, vehicle-swipe, ink) | ~195 (72 bản dọc) | Xem skill **transitions-overlays** |
| `video/overlays/*` (light-leak, dust, minimal-motion, particles) | ~68 (14 bản dọc) | Phủ chất phim, hạt, chuyển động nền tối giản |
| `video/backgrounds-motion` | 32 (dọc) | Nền động cho chữ, số liệu, trích dẫn |
| `video/emoji-animated` | 21 | Emoji 3D động có alpha |
| `image/overlays/*` (energy-fx, particles, light-fx, hud-tech, lens-flare, glow, lightning…) | ~1.250 | Phủ hiệu ứng; phần lớn nền đen → blend screen |
| `image/png-elements/*` (brush, smoke, fire-explosion, arrows, borders, circle-ring, icons, social-icons, silhouettes, y2k, chrome-3d, flora, 3d-objects, comic…) | ~3.500 | Xem skill **graphic-elements** |
| `image/emoji`, `image/stickers/meme` | ~200 | Phản ứng cảm xúc, meme |
| `image/thumbnail-elements/*` | ~680 | Thẻ Views, doanh thu, biểu đồ, mũi tên — video kiếm tiền/số liệu, thumbnail |
| `image/backgrounds/*` (gradient, anime-scenic, comic-burst, charts, game, streaks) | ~700 | Nền cho chữ, video faceless, motion graphics |
| `image/textures/*` (grunge, paper, halftone, color) | ~330 | Phủ chất liệu: `blend` multiply/overlay/screen |
| `image/frames/polaroid-greenscreen` | 7 | Khung ảnh kỷ niệm (cần chroma_key) |
| `font/*` | ~3.600 (45 họ font có tiếng Việt) | Xem skill **typography-fonts** |
| `lut/color` | 20 | Xem skill **color-lut** |
| `video/footage/*`, `video/reference/*` | ~110 | RAW để dựng thử / video mẫu để học — KHÔNG chèn vào video khác |
| `not-asset/*` | 70 | Video hướng dẫn, ảnh cài đặt, preview macro DaVinci — bị ẩn khỏi tìm kiếm |

Asset nhân vật/logo game (Fortnite, GTA, PUBG, Call of Duty) có bản quyền của hãng game: chỉ dùng cho nội dung về game.
Clip dọc trong `D:\VideoAssets\video` (gói Pro Edit Pack) chưa rõ giấy phép: hỏi người dùng trước khi dùng cho video thương mại.

## Thêm tài nguyên mới

1. Người dùng chép file vào `D:\VideoAssets\<nhóm>\...` hoặc `00_inbox\` (xem `D:\VideoAssets\_HUONG_DAN.md`).
2. `uv run va assets scan` (chỉ xử lý file mới/đổi; có khoá để 2 agent không quét cùng lúc).
3. Gắn nhãn (mục dưới). **Chỉ phân loại/sắp xếp lại thư mục khi người dùng yêu cầu.**

## Gắn nhãn (khi có thư mục mới chưa có nhãn)

1. `uv run va assets folders --untagged` → danh sách thư mục chưa có nhãn (kèm tên file mẫu).
2. Thư mục có hình: `uv run va assets sheet-folders --untagged` → mở các ảnh `folders_NNN.jpg` và xem
   (mỗi hàng một thư mục, kèm file `.json` cùng tên ghi đường dẫn từng hàng). Audio: gắn nhãn theo tên file.
3. Viết file JSON rồi áp:
   ```json
   [{"root": "new", "folder": "audio/sfx/whoosh", "category": "audio/sfx/whoosh",
     "tags": ["whoosh", "chuyen canh"], "description": "...", "use_cases": ["..."], "avoid": ["..."]}]
   ```
   `uv run va assets tag-folders <file.json> --agent <id>`. Gắn riêng từng file: `uv run va assets tag <file.json>`
   với `[{"id": "...", "tags": [...], "description": "..."}]`.
4. Nhãn thư mục con ghi đè hoàn toàn nhãn thư mục cha. Category theo cùng hệ thống như bảng trên.
5. Nhãn tự sao lưu ra `_catalog/labels_backup.json`.

Model không xem được ảnh: gắn nhãn theo tên file/thư mục và ghi rõ trong `description` là chưa xem hình.
