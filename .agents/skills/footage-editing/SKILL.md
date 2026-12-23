---
name: footage-editing
description: Lập kế hoạch cắt ghép footage quay thật cho VideoAuto (bước edit_plan của pipeline footage) từ transcript.json — chọn take tốt nhất, bỏ khoảng lặng và câu vấp, đặt chỗ chèn B-roll, ghi edit_plan.json. Dùng khi có footage người nói, cần cắt "dead air", bỏ câu nói lại, hoặc người dùng bảo "cắt gọn", "bỏ chỗ nói vấp".
---

# Lập edit_plan.json

Schema: `schemas/edit_plan.schema.json`. Kiểm tra: `uv run va validate edit_plan jobs/<job>/edit_plan.json`.
Đơn vị: **giây trong file nguồn** (`source_in`, `source_out`), không phải giây trên video thành phẩm.

## Đọc trước

- `uv run va transcript <job>`: transcript rút gọn, mỗi câu một dòng. Cần mốc từng từ để cắt sát thì xem riêng câu đó:
  `uv run va transcript <job> --words s2.u3,s2.u4`. Không đọc cả `transcript.json` (rất dài). Mỗi nguồn trong `sources`
  có `id` (s1, s2...) và:
  - `words`: từng từ kèm `start`/`end`, đã được kéo về đúng chỗ có giọng theo VAD.
  - `utterances`: câu kèm `id` dạng `s2.u3` (nguồn s2, câu 3), `start`, `end`, `text`.
  - `gaps`: khoảng không có lời, dài từ `gap_threshold_sec` trở lên.
  - `events`: tiếng cười, vỗ tay... (chỉ ElevenLabs có).
  Ở cấp trên cùng, `repeats` là các cặp câu có thể là take của cùng một lời. Cặp có thể nằm trong một file (nói lại
  ngay) hoặc ở hai file khác nhau (quay lại cả câu thành file mới). `phrase` là cụm chung dài nhất. Đây chỉ là gợi ý:
  đọc `text` để quyết định.
- `brief.json`: mục tiêu, thời lượng. Đọc thêm `script.json` nếu có kịch bản.
- `memory/rules/`.

## Quy trình

1. **Bỏ lời của ekip.** Tiếng đếm "1, 2, 3", "nói tiếp", "nói chút đi", "diễn lại"... là hiệu lệnh, không phải lời
   thoại. Không giữ những câu này.
2. **Chọn take.** Mỗi lời chỉ giữ một take. Trong một file, mặc định giữ **take sau**, vì người nói thường nói lại cho
   đến khi đúng. Giữa các file, chọn take đủ ý nhất, nói trôi nhất, khớp kịch bản nhất. Ghi lý do vào `reason`. Câu bị
   bỏ dở rồi nói lại (nói vấp) thì bỏ phần vấp.
3. **Bỏ lặng.** Không giữ đoạn nằm trong `gaps`. Cắt ở ranh giới từ, chừa đệm để không mất âm đầu/cuối:
   - `source_in` = `start` của từ đầu trừ 0,08–0,15 giây.
   - `source_out` = `end` của từ cuối cộng 0,15–0,25 giây.
   - Không cắt vào giữa một từ.
4. **Gộp clip.** Các câu liền nhau và cách nhau ngắn hơn ngưỡng lặng thì gộp vào một clip, để giọng không bị giật.
   Mỗi clip ghi `utterance_ids` là các câu nó giữ lại.
5. **Giữ thứ tự kể chuyện.** Thứ tự trong `clips` là thứ tự trên video. Có kịch bản thì theo kịch bản. Hook phải nằm
   trong 1–3 giây đầu: được đưa câu mạnh nhất lên đầu, ghi rõ lý do vào `reason`.
6. **B-roll.** Chỉ chèn ở chỗ lời nói nhắc đến thứ cần minh hoạ, hoặc để che vết cắt nhảy hình (jump cut) khi hai
   clip liền nhau quay cùng góc. Mỗi B-roll dài 1,5–4 giây và nằm trọn trong clip nó phủ. Có asset hợp thì ghi
   `src: "asset:<id>"` (tìm bằng `uv run va assets search`). Chưa có thì ghi `query` mô tả hình cần tìm.
7. **Đối chiếu thời lượng.** Tổng độ dài các clip phải gần `brief.duration_target_sec`. Dài quá thì bỏ câu ít giá trị
   nhất, không tăng tốc giọng.

## Ví dụ

```json
{
  "version": 1,
  "clips": [
    {"id": "c1", "src": "D:/Quay/a001.mp4", "source_in": 12.38, "source_out": 15.9,
     "utterance_ids": ["s1.u7"], "reason": "Hook: câu mạnh nhất, take cuối của s1.u5–s1.u7"},
    {"id": "c2", "src": "D:/Quay/a001.mp4", "source_in": 1.02, "source_out": 6.45,
     "utterance_ids": ["s1.u1", "s1.u2"], "reason": "Giới thiệu, bỏ lặng 0–0,9s"}
  ],
  "broll": [
    {"id": "b1", "clip_id": "c2", "offset": 2.0, "duration": 2.5, "query": "cận cảnh bàn phím đang gõ",
     "reason": "Lời nói nhắc 'viết code', che jump cut"}
  ],
  "notes": "Bỏ s1.u3 (nói vấp), s1.u4 (lạc đề)."
}
```

## Sai lầm hay gặp

- Lấy giây trên video thành phẩm điền vào `source_in`. Phải là giây trong file nguồn, lấy từ `words`/`utterances`.
- Cắt sát mép từ, không chừa đệm, nên mất phụ âm đầu hoặc hơi cuối câu.
- Giữ cả hai take của một câu.
- Chèn B-roll ở mọi chỗ. Mỗi B-roll phải có lý do.
- Transcript nghe nhầm tên riêng hoặc con số thì báo người dùng, không tự đoán lời. Tên riêng sai nhiều thì nhờ người
  dùng cho đúng chính tả, ghi vào `brief.keyterms`, rồi chạy lại `va transcribe`.

## Bước sau

Ở bước `timeline` (skill `timeline-authoring`), mỗi clip thành một item video nối tiếp nhau trên track `main`:
- `trim_start` = `source_in`.
- `duration` = `source_out - source_in`.
- `start` = tổng độ dài các clip đứng trước.

B-roll đặt ở track `fx`, `start` = `start` của clip nó phủ + `offset`, `volume` = 0.

Phụ đề tô sáng theo nhịp nói: **không viết tay**, chạy sau khi các clip đã nằm trên timeline:
```
uv run va captions <job> font_file=asset:<id> font_size=66 --fix "sợp sệt=xộc xệch" --agent <id>
```
- Đọc `text` trong kết quả để tìm chỗ nghe nhầm, sửa bằng `--fix "sai=đúng"` (được nhớ cho các lần sau).
- Cắt/dời clip xong thì chạy lại: phụ đề khớp mốc mới, giữ kiểu chữ cũ. Chỗ sửa tay từng dòng sẽ mất; `text_changes`
  liệt kê chữ nào khác bản cũ, chỗ nào cần giữ thì thêm `--fix`.

Cụm quan trọng (thương hiệu, con số, lợi ích chính, CTA) hiện riêng bằng
`KineticTitle` ở vùng trên đầu người nói, kèm một SFX đúng lúc chữ xuất hiện. Liệt kê các chỗ đã sửa
nghe nhầm cho người dùng duyệt.
