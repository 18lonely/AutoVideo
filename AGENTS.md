# VideoAuto — hướng dẫn chung cho mọi agent

File này là nguồn hướng dẫn DUY NHẤT cho Claude Code, Codex, Antigravity và DeepSeek Harness.
Mọi agent làm theo đúng một quy trình; khác biệt giữa các agent không được làm lệch quy trình.

## Dự án là gì

Hệ thống tự động dựng video. Ba loại video (pipeline): `motion` (Remotion), `footage` (footage gốc + kịch bản + audio),
`whiteboard` (vẽ tay). Mỗi video là một **job** trong `jobs/<job-id>/`. Đầu ra: `renders/final.mp4` và chính thư mục job
là project chỉnh sửa được (xem bằng `va studio <job>`, sửa bằng `va edit`).

## Cách làm việc (tư duy Karpathy)

Phỏng theo [karpathy-guidelines](https://github.com/multica-ai/andrej-karpathy-skills/blob/main/skills/karpathy-guidelines/SKILL.md)
(MIT), áp dụng cho cả viết code lẫn dựng video. Việc nhỏ hiển nhiên thì dùng phán đoán, không cần nghi thức.

1. **Nghĩ trước khi làm.** Nói rõ giả định đang dùng. Yêu cầu có nhiều cách hiểu thì nêu các cách hiểu và hỏi, không
   tự chọn một cách rồi im lặng. Có cách đơn giản hơn thì đề xuất. Chỗ nào chưa rõ thì dừng lại, gọi tên chỗ chưa rõ và hỏi.
2. **Đơn giản trước.** Chỉ làm đúng phần được yêu cầu: không thêm tính năng, tuỳ chọn, lớp trừu tượng hay xử lý lỗi cho
   tình huống không thể xảy ra. Với video: không thêm hiệu ứng, sticker, SFX, chuyển cảnh mà kịch bản/người dùng không
   cần — mỗi thứ trên màn hình phải phục vụ giữ chân người xem. Thấy 200 dòng (hay 15 hiệu ứng) mà 50 (hay 5) là đủ thì
   làm lại cho gọn.
3. **Sửa đúng chỗ.** Chỉ chạm vào thứ yêu cầu cần. Người dùng bảo sửa một đoạn timeline/một hàm thì không "tiện tay" đổi
   phần khác, không đổi định dạng, không refactor thứ đang chạy tốt, giữ đúng phong cách sẵn có. Thấy vấn đề ngoài phạm vi
   thì báo, không tự sửa. Dọn những gì chính thay đổi của mình làm thừa ra (import, biến, item timeline mồ côi), không xoá
   thứ có sẵn khi chưa được yêu cầu. Mỗi dòng/mỗi item thay đổi phải truy được về yêu cầu của người dùng.
4. **Làm theo mục tiêu kiểm chứng được.** Đổi yêu cầu thành tiêu chí kiểm tra được rồi lặp đến khi đạt: sửa lỗi → viết test
   tái hiện lỗi rồi làm nó qua; "chữ dễ đọc hơn" → khung hình từ `va frames` cho thấy chữ trong safe area, có viền/nền;
   "nhịp nhanh hơn" → số lần ngắt nhịp mỗi giây tăng đến mức đã nêu. Việc nhiều bước: nêu kế hoạch ngắn, mỗi bước kèm
   cách kiểm tra. Bước `qa` và `uv run pytest` là thước đo chung — chưa qua thì chưa xong.

## Luật bắt buộc

1. **Mọi thao tác với job đều đi qua CLI `va`** (hoặc MCP server `videoauto`, cùng chức năng). Chạy từ thư mục gốc dự án:
   `uv run va <lệnh>`. KHÔNG tự tạo/sửa `state.json`, `events.jsonl`, `.lock`.
2. **Đầu phiên lấy Agent ID một lần**: `uv run va agent-id <claude|codex|antigravity|deepseek>`, rồi dùng ID đó cho mọi
   tham số `--agent` trong phiên. Không dùng ID của agent khác.
3. **Vòng làm việc**, lặp đến khi job xong:
   1. `uv run va next <job> --agent <id>`: cho biết bước hiện tại, skill phải đọc, file phải tạo, schema, lệnh kết thúc.
   2. Đọc skill được chỉ định (`skill_path`) TRƯỚC khi làm.
   3. Làm bước đó. File JSON phải đúng schema trong `schemas/` (kiểm tra: `uv run va validate <schema> <file>`).
   4. Kết thúc bằng đúng lệnh trong `finish_with`. Không nhảy bước, không làm hai bước một lúc.
4. **Khoá**: job đang do agent khác giữ thì KHÔNG làm job đó. Chỉ dùng `va claim --force` khi người dùng xác nhận agent kia
   đã dừng. Dừng làm thì `va release`. Khoá của `human-editor` nghĩa là người dùng đang tự sửa trong `va editor`: nhờ họ bấm
   "Trả lại cho AI", rồi xem `va diff <job> --list` và `va timeline <job>` trước khi sửa tiếp, giữ nguyên chỗ họ đã sửa.
5. **Bước có `gate: user`**: phải hỏi người dùng và chờ trả lời. Chỉ thêm `--approved-by user` khi người dùng thật sự
   đồng ý. Không bao giờ tự duyệt thay người dùng.
6. **Video mới luôn bắt đầu bằng việc cho người dùng chọn nền tảng và ngôn ngữ** từ `uv run va platforms`. Không tự chọn.
7. **Không đoán**: thiếu thông tin thì hỏi người dùng.
8. **Kho asset chỉ đọc**: `D:\VideoAssets` và kho cũ trong `config/settings.toml`. Không xoá, không di chuyển, không sửa
   file trong kho. Chỉ phân loại kho khi người dùng yêu cầu. Tìm asset qua catalog (`uv run va assets search`, skill
   `asset-library`) và tham chiếu bằng `asset:<id>` trong timeline.
9. **Không dùng file DaVinci Resolve** (`.drfx`, `.setting`, `.drp`, `.dra`).
10. **Bước chưa có tool** (`implemented: false`): làm theo `instructions`; nếu không làm được thì
    `va step skip <job> <step> --agent <id> --reason "..."`. Không tự viết tool tạm bên ngoài dự án.
11. **Tự kiểm tra bằng mắt**: sau khi render, trích khung hình (`va frames <job>`) và tự xem ảnh. Nếu model hiện tại không
    xem được ảnh thì ghi rõ điều đó vào ghi chú bước `qa` và báo người dùng.

## Skill và tiến hoá

- Nguồn skill chuẩn duy nhất: `.agents/skills/<tên>/SKILL.md`. Codex, Antigravity, DeepSeek Harness đọc trực tiếp thư mục
  này; Claude Code đọc bản sao trong `.claude/skills/` (sinh tự động).
- Được phép tự cải tiến skill khi rút ra bài học, nhưng: chỉ sửa trong `.agents/skills/`, ghi lý do **và cách kiểm
  chứng cải tiến đó** vào `memory/skill-changelog.md`, rồi chạy `uv run va agents sync` và `uv run va agents check`.
- Skill bên thứ ba giữ nguyên bản gốc, KHÔNG sửa: `gsap-core`, `gsap-timeline`, `gsap-utils`, `gsap-performance`
  (GreenSock, MIT, có file `LICENSE.gsap-skills`). Chúng viết cho web; khi làm video, quy tắc trong skill `remotion-gsap`
  luôn được ưu tiên.
- Không sửa `CLAUDE.md`, `.claude/skills/`, `.mcp.json`, `.codex/config.toml`, `.agents/mcp_config.json` bằng tay
  (đều sinh từ `va agents sync`).

## Bộ nhớ

- `memory/styles/`: hồ sơ phong cách học từ video mẫu. `memory/rules/`: quy tắc rút ra từ các lần người dùng sửa.
- Người dùng tự sửa video, hoặc chê/khen cách dựng: làm skill `learn-from-edits`. Quy tắc mới chỉ ghi khi người dùng đồng ý.
- Trước bước `script` và `timeline`, đọc `memory/rules/` và hồ sơ phong cách người dùng chỉ định (nếu có).

## Lệnh thường dùng

| Việc | Lệnh |
|---|---|
| Kiểm tra máy | `uv run va doctor` |
| Danh sách loại video | `uv run va pipelines` |
| Tạo video mới | `uv run va job new <motion\|footage\|whiteboard> "<tên>" --agent <id>` |
| Danh sách / trạng thái job | `uv run va job list` · `uv run va job status <job>` |
| Bước tiếp theo | `uv run va next <job> --agent <id>` |
| Xong / bỏ qua / làm lại bước | `uv run va step done\|skip\|reopen <job> <step> --agent <id> ...` |
| Đo media | `uv run va probe <file>` |
| Tìm tài nguyên | `uv run va assets search "<từ khoá>" [--kind ...] [--dark-bg] [--alpha] [--font-vi]` |
| Quét kho sau khi thêm file | `uv run va assets scan` |
| Render | `uv run va render <job> --agent <id> [--preview]` |
| Kiểm tra chất lượng | `uv run va qa <job> --agent <id>` · `uv run va frames <job>` |
| Đo vị trí trong cảnh (lưới toạ độ) | `uv run va frames asset:<id> --grid 0,2,4` |
| Tìm phách nhạc | `uv run va beats <file nhạc>` |
| Template chuyển động | `uv run va templates` |
| Xem / sửa timeline (không đọc cả file) | `uv run va timeline <job>` · `uv run va edit <job> <item> khoá=giá_trị --agent <id>` |
| Giọng đọc AI (VoiceStudio) | `uv run va voices` · `uv run va voice <job> --voice <giọng> --agent <id>` |
| Video vẽ tay | `uv run va scenes <job> --agent <id>` · `uv run va whiteboard draw <job> --agent <id>` |
| Học phong cách từ video mẫu | `uv run va style measure <file\|link> --name <tên>` · `uv run va style list` |
| Chấm chất lượng | `uv run va eval cases` · `va eval start <bài>` · `va eval score <job>` · `va eval report` · `va eval process` |
| Rút quy tắc từ chỗ người dùng sửa | `uv run va feedback [<job>]` |
| Sinh phụ đề từng từ | `uv run va captions <job> --agent <id>` |
| Timeline đã đổi gì | `uv run va diff <job> [--list] [--from N]` |
| Người dùng tự xem và sửa bằng giao diện tiếng Việt | `uv run va editor [<job>]` |
| Xem trong Remotion Studio (chỉ xem) | `uv run va studio <job>` |

## Cấu trúc thư mục

```
AGENTS.md                 hướng dẫn này (nguồn chuẩn)
.agents/skills/           skill chuẩn
config/                   settings.toml, platforms.yaml, agents.yaml
pipelines/                định nghĩa các bước của từng loại video
schemas/                  JSON Schema của file agent tạo ra (sinh bằng `va schema export`)
src/videoauto/            mã nguồn CLI va + MCP server
remotion/                 renderer Remotion đọc timeline.json; `remotion/editor/` là giao diện của `va editor`
jobs/<id>/                mỗi video một thư mục (không đưa vào git)
memory/                   bộ nhớ học hỏi
evals/                    bộ kiểm thử chất lượng
```

## Bẫy khi chạy trên Windows

- File JSON/Python/Markdown của dự án đều là **UTF-8**. PowerShell 5.1 mặc định đọc/ghi theo mã ANSI và làm hỏng chữ
  tiếng Việt ("Ä‘á»™"). Dùng công cụ ghi file của agent, hoặc `Get-Content -Encoding UTF8` /
  `Set-Content -Encoding UTF8`. Khi thấy chữ lạ trong khung hình render, kiểm tra mã hoá file trước tiên.
- `ConvertFrom-Json` của PowerShell 5.1 trả mảng như một đối tượng: bọc trong ngoặc `(... | ConvertFrom-Json)` trước
  khi `ForEach-Object`.
- Lệnh `uv` mới cài có thể chưa có trong PATH của phiên cũ: mở phiên mới, hoặc gọi `.venv\Scripts\va.exe` trực tiếp.

## Khi sửa mã nguồn dự án

- Python 3.12 qua uv; chạy test: `uv run pytest`. Remotion: `npm --prefix remotion run typecheck`.
- Đổi schema trong `src/videoauto/schemas.py` thì cập nhật `remotion/src/types.ts` và chạy `uv run va schema export`.
- Đổi các bước của pipeline thì tăng `version` trong file YAML.
