---
name: text-in-scene
description: Làm chữ hoà vào cảnh quay thật trong VideoAuto — chữ nằm sau chủ thể (xe, người, sản phẩm che bớt chữ), chữ chạy xiên theo đường nét trong cảnh (chân xe, mép bàn), gradient mờ dần về phía chủ thể, phân cấp cỡ chữ. Dùng khi có footage với chủ thể nổi bật và cần tiêu đề, con số, tên chủ thể trông "nằm trong cảnh" thay vì dán phẳng lên trên.
---

# Chữ hoà vào cảnh

Đây là phong cách người dùng đã dạy (xem `memory/rules/text-integrated-with-subject.md` — đọc trước khi làm).

## 1. Chữ nằm sau chủ thể

Thứ tự track (track sau đè track trước):

```json
{"id": "main",    "kind": "video",   "items": [{"id": "clip", "type": "video", "src": "asset:<clip>", "start": 0, "duration": 4}]},
{"id": "behind",  "kind": "text",    "items": [{"id": "big", "type": "text", "text": "1.000", "start": 0.2, "duration": 3.8,
    "box": {"x": 0.04, "y": 0.25, "w": 0.92, "h": 0.17},
    "mask_gradient": {"direction": "to bottom", "start": 0.55, "end": 1.0},
    "style": {"font_file": "asset:<font font_vi>", "font_size": 300}}]},
{"id": "subject", "kind": "overlay", "items": [{"id": "cut", "type": "video", "src": "asset:<clip>", "start": 0, "duration": 4,
    "volume": 0, "matte": {}}]}
```
- Item `matte` phải **cùng `src`, `start`, `duration`, `trim_start`, `playback_rate`, `lut`, `grade`, `keyframes`, `rotation`, `crop`** với clip gốc để
  khớp từng khung. Đặt `volume: 0` cho bản tách.
- `matte: {}` tự tìm vùng chủ thể; sót phần chủ thể thì chỉ định `"matte": {"box": {"x":..,"y":..,"w":..,"h":..}}`
  (đo bằng lưới, xem mục 3).
- Thời gian: ~1 giây/khung trên CPU (4 giây video ≈ 2–3 phút), có cache — chỉnh chữ rồi render lại không phải tách lại.
- Chỉ tách **chủ thể chính** (vật nổi bật nhất). Người/xe khác trong nền không được tách → chữ vẫn nằm trước chúng.
- Chủ thể là **người** đứng sau bàn/đồ vật: dùng `"matte": {"subject": "person"}` (model u2net_human_seg) để không tách
  lẫn đồ vật phía trước.
- **Làm người nổi bật (spotlight):** clip gốc → item `color` đen `opacity` ≈ 0.6 (làm tối nền) → chữ → bản tách có
  `"glow": {}`: viền gradient phát sáng bám dáng người, màu chạy vòng quanh viền (`colors`, `width`, `blur`, `speed`,
  `intensity`). Cạnh dưới chủ thể (chỗ bàn/mép khung che) tự bỏ viền. Kết thúc hiệu ứng bằng `animation_out: "fade"` trên
  cả lớp tối và bản tách.

## 2. Chữ chạy xiên theo đường nét

Template `AlongLine` (xem `va templates`): ký tự rải đều trên đoạn thẳng `from → to`, xoay theo góc đường, cỡ chữ tự co
giãn theo độ dài đường.

```json
{"id": "name", "type": "component", "component": "AlongLine", "start": 0.3, "duration": 3.7,
 "props": {"text": "SUPRA", "side": "below", "fill": 0.86, "font_scale": 1.25, "taper": 1.3,
           "font_file": "asset:<font>",
           "path": [{"t": 0, "from": [0.312, 0.472], "to": [1.0, 0.530]},
                    {"t": 1.7, "from": [0.317, 0.486], "to": [1.0, 0.528]},
                    {"t": 3.7, "from": [0.215, 0.535], "to": [1.0, 0.547]}]}}
```
- Không đặt `box` cho item này (toạ độ tính trên toàn khung).
- `t` trong `path` tính bằng giây **trong item** (0 = lúc item bắt đầu). Cảnh có camera di chuyển: đo ít nhất 3 mốc
  (đầu, giữa, cuối); camera đứng yên: 1 mốc là đủ.
- `side: "below"` = chữ nằm dưới đường (trên mặt đất, không che chủ thể); `"above"` = chữ đứng trên đường.
- `taper` > 1 khi đầu bên phải gần camera hơn (to dần), < 1 khi xa dần.

## 3. Đo vị trí trong cảnh

```
uv run va frames asset:<clip-id> --grid 0,2,4
```
Ra các ảnh có lưới 10% kèm nhãn 0.1…0.9. Mở ảnh, đọc toạ độ điểm đầu/cuối của đường nét (ví dụ mép trước cản xe và điểm
chân xe ở mép khung). Toạ độ là **thời gian trong clip nguồn**: nếu item có `trim_start` thì cộng thêm khi trích khung,
và trừ `start` của item khi ghi `t`.

## 4. Kiểm tra (bắt buộc trước khi báo xong)

Render preview, rồi `va frames <job> --every 0.5` và tự xem:
- Chữ sau chủ thể: ở **khung cuối** vẫn thấy khoảng nửa chữ; nửa trên rõ nét (không bị gradient làm nhạt); viền chủ thể
  cắt chữ gọn, không lem nền.
- Chữ xiên: nằm sát và song song với đường nét ở mọi mốc; không trôi lệch giữa các keyframe (lệch → thêm keyframe).
- Phân cấp: chữ chính to hơn hẳn chữ phụ; tối đa 2 màu chữ.
