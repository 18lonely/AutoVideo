# Biến ý trừu tượng thành hình

Dùng khi viết `visual` cho video giải thích dựng bằng `FlowBoard` (props: `uv run va templates`). Học từ 3 video mẫu, xem `memory/styles/so-do-net-manh.md`.

## Chọn hình

Với mỗi câu, hỏi: **cái gì đang tăng, giảm, đầy, kẹt, đổi chỗ hay mất?** Vẽ đúng cái đó. Không trả lời được thì câu còn mơ hồ: viết lại câu trước.

| Ý trong lời nói | Hình | `FlowBoard` |
|---|---|---|
| Quá tải, kiệt sức, sắp hết | Thanh đầy dần, đổi xanh → vàng → đỏ | `meter`, `points` |
| Hết chỗ, đông nghịt, số lượng có hạn | Lưới ô bị lấp kín, có số đếm | `grid` + `fill`, `label` |
| Giải toả, trả bớt | Các ô trống lại lần lượt | `grid`, `cells` `tone: plain` |
| Xếp hàng, tới trước làm trước | Dãy chữ: bỏ đầu, thêm cuối | `tokens`, `delete` i 0 + `insert` cuối |
| Chèn, xoá, sai thứ tự | Dãy chữ, các ô dịch chỗ | `tokens` |
| Gửi đơn, đặt lệnh, nhắn tin | Thẻ nhỏ bay từ người gửi tới người nhận | `flights` |
| Dòng chảy đều (khách vào, tiền ra) | Dây có chấm chạy | `links` |
| Bị chặn, mất liên lạc | Dây đứt nét đỏ, không có chấm | `links` `dashed`, `flow: false`, `tone: bad` |
| Hai bên lệch nhau, đổ vỡ | Thẻ nứt đôi, mỗi nửa một kết quả | `crack` + `grid` 2 cột |
| Giải quyết xong | Mọi thẻ sang xanh lá cùng lúc, sóng tròn | `states` `ok` + `pulses` |
| Bình thường rồi hỏng | Cùng thẻ, cùng chỗ, chỉ đổi màu và số | `states` |
| Nguyên nhân nằm ở đây | Các thẻ khác mờ đi | `beats[].focus` |
| Thêm một bước ở giữa | Thẻ mới tự vẽ vào khoảng trống giữa hai thẻ | `cards[].at` |
| So hai lựa chọn | Hai thẻ cạnh nhau, thẻ đang nói sáng | 2 `cards` + `focus` |

Ngoài sơ đồ: một con số lớn → `CountUp`; xu hướng → `LineChart`; so nhiều mục → `BarChart`; danh sách ✓ ✕ → `BulletList`.

## Viết `visual` thế nào

- Chọn **một ví dụ** ngay từ hook (1–2 người có tên, một món đồ hay dữ liệu nhỏ), dùng tới hết video. Đổi ví dụ là người xem phải học lại.
- Ghi: thẻ nào, đang ra sao, đổi thành gì, đổi ở từ nào. Không ghi "hình minh hoạ quá tải".
- Mỗi câu một thay đổi. Hai thay đổi thì tách câu.
- `on_screen_text` là câu chốt 4–7 từ, bọc từ khoá bằng dấu sao: `Đơn đến trước, *làm trước*`.
- Số phải là số thật người dùng đưa; nếu chỉ là ví dụ thì lời đọc phải nói "ví dụ".

```json
{"id": "s3", "role": "value", "text": "Hai người cùng bấm mua, mà kho chỉ còn một cái áo.",
 "visual": "FlowBoard: thẻ An, thẻ Bình ở trên, thẻ Kho áo ở dưới. Từ 'bấm mua': hai thẻ MUA bay xuống kho. Từ 'một cái áo': kho sang đỏ, nứt đôi",
 "on_screen_text": "Một áo, *bán hai lần*", "emotion": "serious", "est_duration_sec": 4.5}
```
