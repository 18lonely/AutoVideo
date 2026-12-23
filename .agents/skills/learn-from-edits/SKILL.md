---
name: learn-from-edits
description: Rút quy tắc dựng video từ chỗ người dùng tự sửa trong va editor hoặc từ lời góp ý, ghi vào memory/feedback và memory/rules để video sau không lặp lại lỗi. Dùng khi `va next` trả về trường learn, người dùng bấm "Trả lại cho AI", hoặc nói "lần sau đừng...", "nhớ là...", "tôi sửa lại rồi đó".
---

# Học từ chỗ người dùng sửa

Chỗ sửa cho biết **người dùng đổi gì**, không cho biết **vì sao**. Không suy ra lý do rồi ghi thành quy tắc.

## Làm

1. `uv run va feedback <job>`: mỗi dòng là một kiểu sửa (loại item | thuộc tính | trước → sau | mấy mục).
   `uv run va feedback`: kiểu sửa nào lặp lại ở nhiều video.
2. Đọc `memory/rules/` để biết quy tắc đã có. Chỗ sửa trái với quy tắc cũ thì hỏi người dùng, không tự chọn.
3. Phân loại từng kiểu sửa:

   | Loại | Ví dụ | Làm gì |
   |---|---|---|
   | Sở thích dùng lại được | mọi phụ đề 64 → 80; xoá hết SFX whoosh | Đề xuất quy tắc |
   | Sửa lỗi của AI | chữ nghe nhầm, che mặt, lệch nhịp | Tên riêng → nhắc `brief.keyterms`; lỗi do thiếu hướng dẫn → đề xuất quy tắc |
   | Riêng video này | đổi câu chữ, chọn cảnh khác | Chỉ ghi vào phản hồi |

4. Hỏi người dùng **một lần**, tối đa 3 đề xuất, mỗi đề xuất một câu kèm bằng chứng và phạm vi. Ví dụ: "Bạn tăng cỡ phụ đề 64 → 80
   ở cả 83 dòng. Từ nay video dọc luôn dùng 80, hay chỉ video này?" Kiểu sửa lặp lại ở nhiều video thì hỏi trước.
5. Ghi `memory/feedback/<job>.md`: đã sửa gì, người dùng trả lời gì, quy tắc nào rút ra, và chép nguyên dòng `mark` của lệnh vào file
   (`Đã đọc đến: ...`). Người dùng không muốn thành quy tắc thì vẫn ghi file này, để không hỏi lại.
6. Người dùng đồng ý thì ghi `memory/rules/<tên-ngắn>.md`. Đã có quy tắc tương tự thì sửa file đó, không tạo file mới.

Lời góp ý trực tiếp ("lần sau chữ to hơn") cũng ghi như bước 5–6; họ đã nói rõ thì không hỏi lại.

## Mẫu quy tắc

```markdown
# <Quy tắc trong một câu>

**Nguồn:** người dùng đồng ý ngày <ngày> (job `<job>`: <chỗ sửa>)
**Lý do:** <lời người dùng, hoặc "người dùng chưa nói">
**Áp dụng khi:** <loại video, nền tảng, loại item>. **Không áp dụng khi:** <nếu có>

<Thiết lập cụ thể: khoá timeline và giá trị>
```

- Phạm vi đúng bằng điều người dùng đồng ý, không mở rộng.
- Phải làm theo được: "phụ đề video dọc `font_size` 80", không phải "phụ đề to, dễ đọc".
- Sửa timeline tiếp sau đó thì giữ nguyên mọi chỗ người dùng đã sửa.
