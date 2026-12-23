# Bộ nhớ học hỏi của VideoAuto

Dùng chung cho mọi agent. Agent đọc trước khi viết kịch bản và dựng timeline.

| Thư mục / file | Nội dung |
|---|---|
| `styles/<ten-phong-cach>.md` | Hồ sơ phong cách học từ video mẫu / link: nhịp cắt, kiểu chữ, mật độ SFX, màu, cấu trúc |
| `rules/*.md` | Quy tắc rút ra từ các lần người dùng sửa (mỗi file một quy tắc, có lý do và ví dụ) |
| `feedback/<job-id>.md` | Ghi chép phản hồi của người dùng cho từng job |
| `skill-changelog.md` | Nhật ký mọi lần agent tự sửa skill: ngày, agent, skill, lý do |

Quy tắc ghi:
- Mỗi quy tắc một file, có dòng **Lý do** và **Áp dụng khi**.
- Không ghi trùng: sửa file cũ nếu đã có quy tắc tương tự.
- Quy tắc mâu thuẫn với yêu cầu mới của người dùng: hỏi lại người dùng, không tự quyết.

Hồ sơ phong cách viết theo skill `style-learning` từ số đo của `va style measure`.
Quy tắc và phản hồi viết theo skill `learn-from-edits` từ `va feedback`; quy tắc mới phải được người dùng đồng ý.
