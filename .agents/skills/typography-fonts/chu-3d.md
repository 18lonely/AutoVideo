# Chữ trong không gian 3D (`SceneText`)

Mẫu three.js cho hồ sơ `chu-cong-quanh-nguoi`: cả câu là một cảnh 3D, mỗi từ một độ sâu, một máy quay chung. Dùng khi có footage và cần chữ "nằm trong cảnh".
Chỉ cần một từ cong phẳng, không cần chiều sâu thì `ArcText` gọn hơn.

## Đặt chữ

- `x`, `y` = chỗ **nhìn thấy** trên khung (đo bằng `va frames <file> --grid`), không đổi khi đổi độ sâu.
- `z` = độ sâu: 0 = mặt phẳng của người; dương = gần máy, to gấp `1/(1-z)` (0,3 → 1,4 lần; 0,5 → 2 lần); âm = xa, nhỏ đi.
- Từ nối: `at: [x, y, z]`, `light: true`, `size` 80–100, `rot: [0, ±28, 0]`. Mỗi từ một `z` khác nhau (-0,6 đến 0,2) thì máy quay dời mới thấy chiều sâu.
- Từ khoá: `path` 4–5 điểm chân chữ, trái sang phải, **bỏ `size`** để chữ vừa khít đường. Ba dáng đã dùng:

| Dáng | `path` | Trong clip thử |
|---|---|---|
| Vòng sau đầu | đỉnh cao hơn đầu một chút, `z` -0,45 ở giữa, 0,18 ở đầu trái, 0,05 ở đầu phải; **nửa phải thoải** (xem Dấu tiếng Việt) | "quảng cáo", "nhận hàng", "một đằng" |
| Lao về phía máy | từ trái giữa xuống phải dưới, `z` 0,02 → 0,6, thêm `lean: [0, 25]` | "một nẻo", "kiểm tra trước" |
| Khối rơi vào | như vòng sau đầu, thêm `thick: 0.17`, `enter: "tumble"` | "MÉO MÓ" |

- Chừa mép: điểm đầu và cuối của `path` trong khoảng x 0,18–0,82 với vòng sau đầu, vì chữ to ra ngoài đường.

## Mức chiều sâu

Người dùng chọn **mức mạnh** (2026-12-24), dùng làm mặc định cho hồ sơ này: các `z` ở trên, `fov` 75, `lens` 0,021, điểm nét chạy theo lời.
**Điểm nét chạy theo từ đang nói:** đổi `focus` trong `camera` tới `z` của từ đó, mỗi lần chuyển 0,2 giây. Từ đang nói luôn nét, từ đã nói mới nhoè. Không có bước này mà mở `lens`
to thì từ trắng ở xa mờ tới mức không đọc được. Hàm mẫu: `rack` trong `work/dung.py` của job 20261224-155558.

## Dấu tiếng Việt trên mặt cong

Chữ xoay theo chiều kim đồng hồ và bị ép ngang thì **dấu huyền trông thành dấu sắc** ("hàng" đọc ra "háng", "đằng" ra "đắng"), dấu sắc thì nằm ngang. Nửa phải của vòng chữ phải thoải:
hai điểm cuối của `path` dốc không quá khoảng 20 độ và `z` đổi ít. Lần nào cũng phóng to khung hình, đọc lại từng từ có dấu.

## Chữ vòng quanh người

Hai item cùng `props`, chỉ khác `part`: clip gốc → `part: "back"` → bản `matte` → `part: "front"`. Phần có `z` < 0 nằm sau người, `z` > 0 nằm trước.
Từ đặt ở ngực, bụng phải có `z` ≥ 0,02, không thì chui ra sau người.

```json
{"id": "cau1-back", "type": "component", "component": "SceneText", "start": 0, "duration": 1.51,
 "props": {"part": "back", "lens": 0.021, "fov": 75, "font_file": "<SF Pro Display Black>", "light_font": "<SF Pro Display Medium>",
  "words": [{"t": "Đấy,", "s": 0.1, "at": [0.28, 0.15, -0.6], "size": 96, "rot": [0, 32, 0], "from": [0.08, 0, 0.22], "light": true},
            {"t": "quảng cáo", "s": 0.71, "enter": "flash", "color": "#D00000",
             "path": [[0.225, 0.425, 0.18], [0.32, 0.34, -0.12], [0.46, 0.3, -0.42], [0.63, 0.305, -0.28], [0.79, 0.338, 0.05]]}],
  "camera": [{"t": 0, "z": -0.1, "focus": -0.4}, {"t": 0.6, "z": -0.02, "focus": -0.4}, {"t": 0.8, "z": 0, "focus": -0.05}]}}
```

## Vào, máy quay, ống kính

- `enter`: `drift` (trôi vào, mặc định, cho từ nối) · `flash` (chớp trắng hai lần, từ khoá mạnh nhất) · `letters` · `tumble` (từng khối xoay rơi vào) · `cut`. `s` = giây nói tới từ đó.
- `camera`: máy quay thật tiến hoặc lùi thì chữ phải đi theo. Đo bề rộng đầu người theo thời gian từ bản `matte`: phóng `S` lần so với lúc mốc thì `z` = 1 - 1/S. Ví dụ
  đủ cách đo: job 20261224-155558, `work/do_dau.py` và hàm `camera` trong `work/dung.py`. Máy quay thật đứng yên thì cho máy ảo tiến nhẹ (`z` -0,15 → 0) và lướt ngang (`x` 0,035 → 0).
- `lens` 0,021 = mức mạnh, 0,014 = vừa, 0 = nét hết.

## Font

Gần video mẫu nhất: SF Pro Display Black (từ khoá) và Medium (từ nối), đủ dấu, đã cài ở máy này:
`%LOCALAPPDATA%\Microsoft\Windows\Fonts\SF-Pro-Display-Black.otf` (ghi đường dẫn đầy đủ vào `font_file`). Máy khác không có thì dùng Roboto Black và Bold trong kho.

## Kiểm tra

`va frames <job> --at` lúc cuối mỗi câu và lúc máy tiến gần nhất: đủ dấu, không chạm mép, không che mặt; từ gần máy phải to và nhoè hơn từ xa.
