# Bộ kiểm thử chất lượng (evals)

| Kiểm tra gì | Bằng gì |
|---|---|
| Mã nguồn còn chạy đúng | `uv run pytest` |
| Video agent dựng giống bản người dùng dựng đến đâu | `va eval start <bài>` → agent làm như video thường → `va eval score <job>` |
| Sửa skill xong tốt lên hay kém đi | `va eval report` |
| Agent có làm đúng quy trình | `va eval process` |

- `cases/<tên>.json`: một bài gồm đường dẫn footage gốc (`raw`), bản người dùng đã dựng (`final`), nền tảng và brief. Viết theo skill `quality-eval`.
- `results.jsonl`: mỗi lần chấm một dòng (điểm, agent, phiên bản mã và skill). Do lệnh ghi, không sửa tay.

## Điểm

Mỗi mục 0–100, 100 = giống bản người dùng. Tổng là trung bình có trọng số.

| Mục | Trọng số | Đo gì |
|---|---|---|
| `words_kept` | 3 | Giữ và bỏ đúng những lời người dùng giữ và bỏ (không xét thứ tự) |
| `order` | 2 | Lời xếp đúng thứ tự như bản người dùng |
| `rhythm` | 2 | Số lần cắt mỗi phút |
| `duration`, `speech_rate`, `colour` | 1 | Độ dài, tốc độ nói, màu |

Video không có lời thì bỏ ba mục về lời. Điểm không đo: chữ, hiệu ứng, nhạc, độ hấp dẫn.
