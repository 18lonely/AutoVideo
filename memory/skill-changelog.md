# Nhật ký thay đổi skill

| Ngày | Agent | Skill | Thay đổi | Lý do |
|---|---|---|---|---|
| 2026-12-15 | claude | (tất cả) | Tạo bộ skill lõi giai đoạn 0 | Khởi tạo dự án |
| 2026-12-15 | claude | asset-library, sfx-sound-design, transitions-overlays, graphic-elements, color-lut, typography-fonts | Tạo mới sau khi quét và xem toàn bộ kho (11.045 asset, 117 nhãn thư mục) | Giai đoạn 1: catalog tài nguyên |
| 2026-12-15 | claude | timeline-authoring | Thêm asset:id, lut, chroma_key, font_file, quy tắc peak_time | Hỗ trợ catalog khi render |
| 2026-12-15 | claude | gsap-core, gsap-timeline, gsap-utils, gsap-performance | Nhập nguyên bản từ github.com/greensock/gsap-skills commit aed9cfd (MIT) — không sửa. Cập nhật: clone repo, chép lại 4 thư mục skills/ + LICENSE | Người dùng yêu cầu thêm skill GSAP |
| 2026-12-15 | claude | remotion-gsap (mới), timeline-authoring | Template GSAP qua item type=component (KineticTitle, LowerThird) và quy tắc GSAP theo khung hình. Kiểm chứng: tests/test_templates.py render thật, khung đầu/giữa/cuối khác nhau | GSAP phải chạy theo khung hình của Remotion |
| 2026-12-15 | claude | text-in-scene (mới), remotion-gsap, timeline-authoring | Người dùng dạy: chữ chạy xiên theo chân xe, chữ nằm sau xe + gradient, phân cấp cỡ chữ. Thêm matte, mask_gradient, AlongLine, `va frames --grid`, quy tắc `memory/rules/text-integrated-with-subject.md`. Kiểm chứng: tests/test_scene_text.py (chủ thể che chữ thật khi render) + tự xem khung hình demo | Học từ phản hồi của người dùng |
| 2026-12-15 | claude | AGENTS.md | Thêm mục "Cách làm việc (tư duy Karpathy)", yêu cầu ghi cách kiểm chứng khi tự sửa skill | Người dùng yêu cầu áp dụng karpathy-guidelines |
