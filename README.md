# VideoAuto

Agent tự động dựng video, chạy được với **Claude Code, Codex, Antigravity, DeepSeek Harness**.
Hướng dẫn cho agent nằm trong [AGENTS.md](AGENTS.md). File này dành cho người dùng.

## Cài đặt (một lần mỗi máy)

Cần: Windows, [uv](https://docs.astral.sh/uv/), Node.js ≥ 22, ffmpeg.

```powershell
uv sync
npm install --prefix remotion
uv run va doctor
uv run va agents sync
```

`va doctor` báo thiếu gì (công cụ, GPU, ổ đĩa). Kết quả lưu ở `config/machine.json`.

## Dùng với từng agent

Mở thư mục `E:\VideoAuto` bằng agent rồi nói, ví dụ: *"Làm video mới"* hoặc *"Tiếp tục job ..."*.

| Agent | Hướng dẫn | Skill | MCP (tuỳ chọn) |
|---|---|---|---|
| Claude Code | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/` (bản sao) | `.mcp.json` (Claude sẽ hỏi bạn cho phép server `videoauto`) |
| Codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` |
| Antigravity | `AGENTS.md` | `.agents/skills/` | `.agents/mcp_config.json` |
| DeepSeek Harness | `AGENTS.md` (cần kiểm chứng) | `.agents/skills/` (cần kiểm chứng) | thêm tay theo `config/agents/deepseek-harness-mcp.md` |

MCP chỉ là tiện ích: mọi chức năng đều có qua lệnh `uv run va ...`, nên agent nào chạy được lệnh shell là dùng được.

## Lệnh hay dùng

```powershell
uv run va job list
uv run va job status <job>
uv run va editor
uv run va studio <job>
uv run va agents check
uv run pytest
```

- `va job list`: xem các video.
- `va job status <job>`: xem từng bước và agent nào đã làm.
- `va editor`: trình chỉnh sửa tiếng Việt trên trình duyệt, có nền sáng và tối. Bấm "Chỉnh sửa" rồi kéo thả timeline, đổi
  chữ, màu, font, thời gian, âm lượng; thay đổi tự lưu vào `timeline.json`. Mục Lịch sử cho biết bạn hay AI đã sửa gì. Khi bạn
  đang sửa thì AI không ghi được; xong thì bấm "Trả lại cho AI". Lần đầu trên máy mới: `npm install --prefix remotion`.
  Phím S (nút "Tách đôi") tách clip ở vạch thời gian. Khi "Tự dồn" bật, cắt mép hoặc xoá clip ở hàng Video chính thì phía
  sau tự dồn lên, chữ và tiếng dời theo; chữ của đoạn bị bỏ cũng mất theo (Ctrl+Z để lấy lại).
  Mục "Thêm": thêm chữ, hình và tiếng từ kho hoặc file trên máy (được chép vào `jobs/<id>/media/`). Bấm vào khung hình để
  chọn, kéo để dời, kéo góc để phóng. Ctrl+C, Ctrl+V để chép và dán; kéo clip lên xuống để chuyển hàng.
  Trong "Thuộc tính": đặt mốc chuyển động (dời, phóng, xoay, mờ dần theo thời gian), xoay, lật, cắt mép, chuyển cảnh giữa hai clip,
  chỉnh màu (sáng, tương phản, bão hoà, ấm/lạnh).
- `va studio <job>`: mở Remotion Studio để xem timeline, không cần render. Để cửa sổ này mở, agent sửa gì thì
  Studio tự cập nhật và cửa sổ lệnh in ra thay đổi. Chỉnh trực tiếp trong Studio không được lưu.
- `va diff <job>`: timeline vừa đổi gì; `va diff <job> --list`: các bản đã lưu, agent nào sửa.
- `va agents check`: kiểm tra 4 agent đang dùng cùng bản hướng dẫn mới nhất.
- `pytest`: chạy kiểm thử.

## Giọng đọc AI

Dùng [VoiceStudio](https://github.com/debpalash/VoiceStudio), chạy trên máy, miễn phí. Bạn tự cài một lần:

1. Tải bộ cài Windows ở [trang phát hành](https://github.com/debpalash/VoiceStudio/releases/latest), cài rồi mở ứng dụng.
2. Trong Settings → Models, tải một engine. Máy có GPU AMD/Intel: thử "OmniVoice (GGUF)" chạy bằng Vulkan.
3. Tạo giọng của bạn trong ứng dụng (file mẫu 10–15 giây, phòng yên, kèm đúng lời đã đọc), hoặc dùng giọng có sẵn.

Khi làm video, để ứng dụng mở; agent sẽ đưa danh sách giọng cho bạn chọn. Có file tự thu thì đưa đường dẫn cho agent, không
cần VoiceStudio. Model OmniVoice có giấy phép phi thương mại (CC-BY-NC): chỉ dùng cho video cá nhân.

## Video vẽ tay

Cài một lần mỗi máy (tải khoảng 1 GB, để trong `tools/`, không đưa vào git):

```powershell
uv run va whiteboard install
```

Agent viết mô tả hình cho từng đoạn kịch bản. Bạn tạo ảnh bằng công cụ bất kỳ (ChatGPT, Gemini...), bỏ vào
`jobs/<id>/input/scenes/` với tên `s1.png`, `s2.png`..., agent lo phần còn lại. Dùng
[whiteboard-animation-vi](https://github.com/letuandat131/whiteboard-animation-vi); ảnh bàn tay của nó không có giấy phép phát hành lại,
nên chỉ dùng cho video cá nhân.

## Học phong cách từ video mẫu

Nói với agent: *"Học phong cách video này: <link hoặc đường dẫn file>"*, kèm điều bạn thích ở nó. Agent đo nhịp cắt, tốc độ nói,
màu, xem khung hình rồi viết hồ sơ vào `memory/styles/` để bạn duyệt. Khi làm video mới, bạn chọn hồ sơ muốn theo.
Đưa 2–3 video cùng phong cách thì hồ sơ chính xác hơn. Máy không nghe được nhạc hay SFX, nên bạn tả giúp phần đó.

## AI học từ chỗ bạn sửa

Bạn sửa trong `va editor` rồi bấm "Trả lại cho AI". Agent xem bạn đã đổi gì, đề xuất quy tắc và hỏi lại bạn; bạn đồng ý thì quy tắc
được ghi vào `memory/rules/` và áp dụng cho các video sau. `uv run va feedback` cho biết kiểu sửa nào lặp lại ở nhiều video.

## Chấm chất lượng

Để đo agent dựng có tốt lên hay không, đưa vài cặp video bạn đã dựng ưng ý:
`D:\VideoAssets\eval\<tên>\raw\` (footage gốc) và `D:\VideoAssets\eval\<tên>\final\` (một video bản dựng). Rồi nói *"Viết bài kiểm tra cho
<tên>"*. Từ đó, mỗi lần sửa skill, agent dựng lại từ footage gốc và máy so với bản của bạn: giữ câu nào, thứ tự, độ dài, nhịp cắt, màu.
Điểm chỉ cho biết giống bản của bạn đến đâu; đẹp hay không vẫn cần bạn xem.

- `uv run va eval report`: điểm qua các lần, tăng hay giảm.
- `uv run va eval process`: job nào có dấu hiệu agent tự duyệt hay bỏ qua QA.

## Kho tài nguyên

- Kho mới: `D:\VideoAssets` (xem `_HUONG_DAN.md` trong đó).
- Kho cũ: đường dẫn trong `config/settings.toml`.
- Agent chỉ đọc kho, không xoá, không di chuyển.
- Máy khác có đường dẫn khác thì tạo file `config/settings.local.toml` để ghi đè.
