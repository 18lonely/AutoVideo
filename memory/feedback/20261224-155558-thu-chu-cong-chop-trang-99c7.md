# Phản hồi: Thử chữ cong chớp trắng

- **2026-12-24, người dùng:** bản đầu "hơi sai so với video gốc, chưa có chiều sâu, đang chỉ diễn giải 2D", yêu cầu dùng three.js cho chuẩn xác nhất so với video gốc.
- **Đã sửa:** thay `ArcText` phẳng bằng `SceneText` (three.js), so từng khung với video gốc trước khi dựng clip.
- **Bài học:** học hiệu ứng từ video mẫu thì phải nhận ra chữ phẳng hay chữ trong không gian (chữ cái méo theo phối cảnh, nhoè không đều trong một từ, chữ gần trôi nhanh
  hơn chữ xa), và đặt bản dựng **cạnh khung gốc** để so trước khi đưa người dùng xem.
- **2026-12-24, người dùng (sau bản 3D đầu):** "mạnh hơn nữa": tăng độ sâu, phối cảnh, độ nhoè.
- **Đã sửa:** `z` từ -0,6 đến 0,62, `fov` 75, `lens` 0,021, điểm nét chạy theo từ đang nói, máy quay ảo tiến và lướt ngang ở câu máy thật đứng yên.
- **Bài học:** tăng phối cảnh làm dấu huyền trông thành dấu sắc; phải thoải nửa phải của vòng chữ và đọc lại từng từ trên khung phóng to.
