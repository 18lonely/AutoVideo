---
name: transitions-overlays
description: Dùng chuyển cảnh và lớp phủ trong timeline VideoAuto: light leak, film burn, light wipe, chuyển cảnh phông xanh, mask giấy xé, xe lướt qua, bụi phim, tuyết, khói, hạt sáng. Dùng khi nối 2 cảnh, tạo chất phim, hoặc tăng năng lượng hình ảnh.
---

# Chuyển cảnh và lớp phủ

Tìm: `uv run va assets search "<loại>" --kind video --category video/transitions` (hoặc `video/overlays`).
Đặt chuyển cảnh trên track `overlay` (nằm trên track `main`).

## 0. Chuyển cảnh trực tiếp giữa hai clip (`transition`)

Đặt ở clip **sau**, hai clip liền nhau trên cùng track. Không cần asset, không đổi thời gian của clip nào nên phụ đề và giọng
không lệch: hình clip trước chạy tiếp sau điểm cắt (tắt tiếng), hết file thì đứng ở khung cuối.

```json
{"id": "c2", "type": "video", "src": "...", "start": 3.4, "duration": 5, "transition": {"type": "dissolve", "duration": 0.5}}
```

| `type` | Hợp với |
|---|---|
| `dissolve` | Đổi thời gian, cảm xúc, nối hai cảnh cùng tông |
| `fade-black` | Hết một phần, sang ý mới |
| `push-left` / `push-right` / `push-up` / `push-down` | Liệt kê, so sánh, nhịp nhanh (0,25–0,4 giây, kèm whoosh) |
| `wipe` | Trước/sau |
| `zoom` | Đi sâu vào chi tiết, năng lượng cao |
| `close` | Cảnh mới khép từ mép trên và dưới vào giữa (0,3–0,4 giây): hết một đoạn cắt nhanh, sang cảnh khác hẳn. Không dùng giữa hai cảnh cùng một khuôn mặt, vệt khép cắt ngang mặt |
| `cube-left` / `cube-up` | Xoay khối 3D: sang ý mới cùng chủ đề (0,6 giây, kèm whoosh) |
| `flip` | Lật mặt sau 3D: điều bất ngờ, mặt trái của vấn đề |
| `circle` | Vòng tròn mở từ giữa: mở ra câu trả lời |
| `portal` | Lao vào điểm `x`, `y` (0..1) rồi cảnh mới mở ra từ đó: đi vào bên trong một khối, đào sâu (0,9–1 giây). Đặt điểm đúng vào icon/khối đang nói |
| `strips` | Các dải đứng buông so le từ trái sang: sang danh sách, hàng máy, nhịp nhanh (1 giây) |
| `glide-up` | Cảnh mới lướt lên phủ, cảnh cũ lùi và tối dần: sang ý kế tiếp (0,9 giây) |
| `velocity` | Cảnh cũ trôi sang trái nhanh dần, cắt ở khung nhanh nhất, cảnh mới vào cùng hướng rồi hãm lại: nhịp nhanh, năng lượng cao (0,35–0,45 giây, kèm whoosh). Điểm cắt nằm ở 45% `duration`: canh whoosh vào đó |
| `collapse` | Cả khung thu thành ô vuông nhỏ giữa nền rồi cắt sang cảnh mới: khép một phần, trước câu chốt (0,8–1 giây). Nền là `background` của timeline (mặc định đen), đặt theo màu video. Chữ sát mép bị cắt: đừng dùng khi chữ ở đó còn phải đọc |
| `pixels` | Cảnh mới tràn từ góc trên trái bằng ô vuông lớn: công nghệ, game, trước/sau (0,8–1 giây) |
| `rays` | Cảnh cũ phóng nhẹ rồi mờ, vạch mảnh toả từ giữa, cảnh mới hiện lên: sang phần mới trong video sơ đồ `FlowBoard` (0,6 giây, 3–5 lần mỗi video). Giữa chừng lộ `background` của timeline: đặt cùng màu nền cảnh. Thay đổi trong cảnh mới (nét gạch, thẻ bay) đặt sau giây 0,6 |

- Mượt nhất là không cắt: đặt nhiều khu trong một `SystemDiagram`, máy quay lùi nhẹ rồi lướt sang khu kế (khoảng 1,2 giây).
- `flip` có một nhịp mỏng dính lộ nền giữa chừng: tránh khi cần liền mạch.
- Dùng được cho cả item `component` phủ khung có nền (`SystemDiagram` có `background`).
- Phần chạy tiếp lấy ngay sau chỗ cắt của clip trước: nếu ở đó là câu vấp hay ekip thì dùng thời lượng ngắn (≤ 0,3 giây) hoặc cắt thẳng.
- `transition` thay cho `animation_out` của clip trước và `animation_in` của clip sau.

## 1. Chuyển cảnh ánh sáng nền đen

`video/transitions/light-leak` (49), `film-burn` (40, rất ngắn 0,2–1,2s), `light-wipe` (10, 0,7s), `flash` (7, chớp trắng),
`bokeh` (10, 0,13–0,37s), `flame` (8, tàn lửa 4 màu, 1,33s), `letters` (8, ký tự chạy phát sáng, 2–2,8s).

**Video dọc: thêm `--orientation vertical`** để lấy bản 9:16 (đủ khung, không bị cắt hai bên). `light-wipe` chỉ có bản ngang;
`flash`, `bokeh`, `flame`, `letters` chỉ có bản dọc.

```json
{"id": "tr1", "type": "video", "src": "asset:<id>", "start": 3.42, "duration": 0.9,
 "blend": "screen", "fit": "cover"}
```
- **Luôn `blend: "screen"`** cho cả nhóm này, kể cả clip không có cờ `dark_bg` (clip quá sáng không được gắn cờ, thiếu
  `screen` sẽ che kín hình). Vì vậy lọc bằng `--category`, đừng lọc bằng `--dark-bg`.
- Canh khung sáng nhất vào điểm cắt: `start = điểm_cắt − peak_time`. Ánh sáng che chỗ nối giữa clip A và B.
  Clip dọc có ghi "Khung sáng nhất ở giây ..." trong mô tả: dùng số đó thay `peak_time` (`peak_time` của clip ngắn sai tới
  0,1 giây, của `flame` xanh dương và đỏ sai hẳn vì chớp ở đầu).
- Kèm 1 whoosh (canh `peak_time` của whoosh cũng vào điểm cắt).
- Light leak: cảm xúc, vlog, du lịch. Film burn: cổ điển, điện ảnh, nhịp nhanh. Light wipe: hiện đại, gọn.
  Flash: đúng phách nhạc, tiết lộ. Bokeh: ấm, rất nhanh. Flame: thể thao, xe, game. Letters: công nghệ, mã hoá.

## 2. Chuyển cảnh phông xanh (cờ `greenscreen`)

`video/transitions/greenscreen` (20: bubble, khói đen, vòng tròn, ống kính, nổ, lửa, splat…),
`video/transitions/greenscreen-paper` (28 mask giấy xé/băng keo).

```json
{"id": "tr2", "type": "video", "src": "asset:<id>", "start": 5.0, "duration": 2.5,
 "chroma_key": {"similarity": 0.3, "blend": 0.1}}
```
- Item phông xanh đặt **trên** clip A; clip B nằm ở track dưới bắt đầu sớm hơn để lộ ra qua vùng xanh.
- Còn viền xanh: tăng `similarity` (0,35–0,45). Mất chi tiết của hiệu ứng: giảm xuống 0,2–0,25.
- Không kết hợp `chroma_key` với `lut` hay `transparent` trên cùng item.

## 3. Xe lướt qua (`video/transitions/vehicle-swipe`, có alpha)

```json
{"id": "car", "type": "video", "src": "asset:<id>", "start": 7.6, "duration": 1.2, "transparent": true}
```
Tên `_Left` / `_Right` = hướng chạy. Cắt cảnh đúng lúc thân xe che kín khung (xem thumbnail/khung giữa clip).
Kèm SFX drive-by whoosh. Hợp nội dung vui, đời thường.

## 4. Lớp phủ kéo dài

| Lớp phủ | Category / tìm | Cách đặt |
|---|---|---|
| Bụi/hạt phim | `video/overlays/dust` | `blend: screen`, `opacity` 0,4–0,7, phủ cả đoạn |
| Light leak phim (cam/xanh) | `video/overlays/light-leak` | `blend: screen`, phủ đoạn cảm xúc |
| Tàn lửa, mảnh vỡ nổ/xoáy (dọc, 5 màu; `flames` 4 màu) | `video/overlays/particles` | `blend: screen`, phủ lên cảnh hoặc đặt sau chữ. Đầu clip có chớp sáng: canh vào điểm nhấn, hoặc bỏ bằng `trim_start` ghi trong mô tả |
| Tuyết rơi | tìm `snow` (video gốc kho) | `blend: screen` |
| Chuyển động tối giản kiểu Dan Koe | `video/overlays/minimal-motion` | Nền cho câu trích dẫn; nền đen → có thể dùng làm nền chính |
| Nền động dọc: lưới, tổ ong, mạch điện (đen và trắng), sợi sáng, xước phim, mạng hạt | `video/backgrounds-motion` | Làm nền chính, để `blend` bình thường. Dài 5–10 giây và không có tuỳ chọn lặp: cảnh dài hơn thì đặt nhiều item nối tiếp, chọn chỗ nối ở điểm cắt |
| Ảnh khói/lửa/hạt/flare nền đen | `image/overlays/*`, `image/png-elements/smoke` có cờ `dark_bg` | `blend: screen` + `animation_in: fade` hoặc `zoom-in` |
| Texture giấy/grunge | `image/textures/*` | `blend: multiply` (giấy sáng) hoặc `overlay`, `opacity` 0,3–0,6 |

## Nguyên tắc

- Không dùng cùng một kiểu chuyển cảnh liên tục: xen kẽ cắt thẳng (hard cut) với chuyển cảnh có hiệu ứng;
  video ngắn chỉ nên 2–4 chuyển cảnh hiệu ứng.
- Chuyển cảnh phải hợp tông: video tài chính/giáo dục ưu tiên light wipe, cắt thẳng; vlog dùng light leak.
- Lớp phủ không được làm chữ khó đọc: giảm `opacity` hoặc tránh vùng chữ.
- Preview macro DaVinci trong kho (`not-asset`) chỉ để xem tham khảo; muốn hiệu ứng tương tự phải dựng bằng Remotion.
