---
name: remotion-gsap
description: Làm chuyển động bằng GSAP trong video VideoAuto (Remotion): dùng template có sẵn (chữ động, số đếm, biểu đồ, vòng phần trăm, danh sách) qua item type=component, hoặc viết template GSAP mới chạy đúng theo khung hình. Dùng khi cần chữ động, số liệu, biểu đồ, danh sách các bước, motion graphics, lower third, hiệu ứng xuất hiện tuần tự, hoặc khi đọc các skill gsap-* để làm video.
---

# GSAP trong Remotion

Video được render **từng khung hình độc lập**: khung N phải luôn cho ra cùng một hình. Vì vậy GSAP không được chạy theo
đồng hồ thật; mọi animation đi qua hook `useGsapTimeline` của `@remotion/gsap`, hook này tự dừng timeline và tua đến đúng
khung hiện tại. Các skill chính thức `gsap-core`, `gsap-timeline`, `gsap-utils`, `gsap-performance` (viết cho web) dùng để
tra API; khi mâu thuẫn, **quy tắc trong file này thắng**.

## 1. Dùng template có sẵn (cách nên làm trước)

`uv run va templates` liệt kê template và props. Trong `timeline.json`:

```json
{"id": "hook", "type": "component", "component": "KineticTitle", "start": 0, "duration": 2.6,
 "box": {"x": 0.06, "y": 0.14, "w": 0.79, "h": 0.22},
 "props": {"text": "90% người bán\nmất khách ở câu đầu", "highlight": ["90%"], "style": "pop",
           "font_file": "asset:<id font có font_vi>"}}
```
- `box`, `opacity`, `blend`, `animation_in/out` của item vẫn áp lên toàn bộ template.
- `props` phải đúng khai báo trong `remotion/templates.json` (sai tên/thiếu prop bắt buộc → `va validate` báo lỗi).
- `font_file` nhận `asset:<id>`; chữ tiếng Việt chỉ dùng font có cờ `font_vi`.

| Template | Dùng cho |
|---|---|
| `AlongLine` | Chữ chạy xiên theo đường nét trong cảnh (chân xe…), có keyframe bám camera — xem skill **text-in-scene** |
| `KineticTitle` | Hook, câu chốt: từng từ bật lên (`style`: pop / rise / blur), tô màu từ khoá, `line_scale` phân cấp cỡ chữ từng dòng (vd `[0.6, 1.75, 1.05]`: dòng dẫn nhỏ, cụm chính thật to) |
| `PhraseText` | Một cụm chữ vào/ra theo lời nói, bóng mềm, không viền. `enter`: cut / letters / words / blur / whip (trượt nhoè); `exit`: none / fade / slide / drop / whip (0,27–0,35 giây cuối item); `glow` = đèn neon. Xếp chồng câu dẫn nhỏ + từ khoá to = nhiều item, mỗi item một `box`, font, `start` — xem skill **typography-fonts** |
| `SloganText` | Khẩu hiệu quảng cáo 2 dòng: dòng chính chuyển màu có cạnh nổi, `shape`: flat / bend (chữ V, chủ thể ở giữa) / slant (cảnh có đường chéo), lao ngang vào có nhoè — xem skill **typography-fonts** |
| `StackText` | Người nói trước máy: cụm 3 tầng so le `lead` (mảnh) / `text` (đậm, chuyển màu ngang) / `tail` (hẹp), từng từ hiện theo `times`; `reveal: block` = khối sáng thành chữ, mỗi video một lần — xem skill **typography-fonts** |
| `MixText` | Người nói trước máy: một câu trộn ba giọng chữ (`lead` nhỏ, `key` rất đậm chuyển trắng → xanh, `soft` có chân nghiêng), mỗi phần một mốc giây, phần quan trọng nhất trong ô nền quét ra — xem `the-kinh-xanh.md` của skill **typography-fonts** |
| `StepTitle` | Đầu mục ý 1, 2, 3: số đổ màu từ nét viền, vạch dọc, câu dẫn và tên ý. Cùng một `box` cho mọi ý |
| `GlassCards` | 1–4 thẻ kính trắng xanh có icon nét, vào theo lời; `focus` làm mờ thẻ không nói tới; `rank` nhấc thẻ lên bục (chỉ dùng thứ hạng thật); `into` cho thẻ trượt vào thẻ khác |
| `BlurVeil` | Màn nhoè phủ mọi track nằm dưới. `light`/`dark` cho câu chốt; `none` + bản `matte` của người ở track trên = nền nhoè, người nét. Không đặt `box`, không dùng `animation_in/out` hay `opacity` của item (mất nhoè) |
| `PixelText` | Từ khoá rất to hiện từ khối vuông quét qua, tự vừa bề ngang `box`, một dòng. Dùng trên nền sáng — xem `khoi-vuong-tim.md` của skill **typography-fonts** |
| `GlowRing` | Vòng sáng méo nở từ sau đầu chủ thể rồi tan (0,75 giây), nhấn đúng lúc từ khoá hiện. Đặt trên chữ, dưới bản `matte`; không đặt `box` |
| `RiseStack` | Từng từ trồi từ dưới lên, xếp khít thành chồng: liệt kê 2–4 ý, hoặc chữ sau người — xem `muoi-kieu-chu.md` của skill **typography-fonts** |
| `SceneText` | Chữ 3D thật (three.js) nằm trong cảnh quay: mỗi từ một độ sâu, bẻ cong trong không gian, vòng trước/sau người, máy quay, nét nhoè, khối có bề dày. Không đặt `box` — cách đặt ở `chu-3d.md` của skill **typography-fonts** |
| `ArcText` | Bản phẳng, đơn giản hơn của `SceneText`. Từ khoá uốn quanh đầu người: `x`, `y` = giữa đầu, `radius`, `angle` (0 đỉnh, 180 dưới cằm), `taper` to dần. Không đặt `box`. Hợp với `animation_in: "flash"` — xem skill **typography-fonts** `enter: "roll"` + `outline_color` + `trail` = chữ cong lăn vào trên nền sáng, xem `khoi-vuong-tim.md` của skill đó |
| `DrawLine` | Nét bút tự vẽ qua các điểm, trang trí hai bên hoặc sau chủ thể. Không đặt `box` |
| `DotBurst` | Vành chấm phát sáng nở ra lúc vào cảnh, tối đa 3 lần mỗi video. Không đặt `box` |
| `GlowChart` | Bằng chứng bằng số trên footage: thẻ kính viền sáng, `marks` = thứ tự mốc hiện số, `focus` = mốc vàng. Chỉ dùng số thật; hậu tố ngắn |
| `LowerThird` | Tên người nói, nguồn, mốc thời gian; tự thu về 0,5 giây trước khi hết item |
| `WordCaption` | Phụ đề tô sáng từng từ theo nhịp nói (karaoke). Mỗi item một dòng ngắn, `words` = `[{t, s, e}]` tính theo giây trong item, lấy từ `transcript.json`/`voice.json`. `mode: "phrase"` + `highlight`: dòng đứng yên, chỉ cụm quan trọng đổi màu khi nói tới. `mode: "single"`: mỗi lúc một từ ở giữa box |
| `LyricText` | Cụm lời nhiều dòng: từng từ, từng chữ cái vào đúng lúc hát/nói (`enter`), cả cụm ra so le (`exit`). Mỗi dòng đổi riêng được `enter`, `by`, font (`alt`), màu. Item kéo dài thêm khoảng 0,1 giây sau câu để lúc ra không cắt mất từ cuối |
| `EmojiPop` | Emoji vector trang trí, nhún theo phách; `count` = đàn nhỏ bay lên. Dùng font emoji của máy nên máy khác có thể ra hình khác |
| `WaveText` | Lời bài hát uốn sóng: từ bật lên đúng lúc hát, sóng dội theo phách (`beat` = 60 / BPM, `beat_at` = giây có phách trong item). Mỗi câu một item, item sau nối ngay item trước. Cách lấy lời và mốc: skill **color-pop** |
| `CountUp` | Một con số lớn chạy lên: `value`, `prefix`/`suffix` ("$", "+", " triệu"), `title` chú thích |
| `ProgressRing` | Một tỉ lệ phần trăm: `percent`, `title`. Đặt trong `box` gần vuông |
| `BarChart` | So sánh 2–6 mục: `labels`, `values`, `highlight` tô nổi mục chính |
| `LineChart` | Xu hướng 3–12 mốc thời gian: `labels`, `values` |
| `SystemDiagram` | Cảnh sơ đồ 3D: khối chip có icon nét (tên trong `remotion/src/icons.ts`, không dùng emoji), dây, gói dữ liệu, nền bảng mạch (`pattern: circuit`), máy quay (`camera`), chữ lớn (`words`). Mỗi ý một item có `background`, đặt liền nhau trên track main rồi nối bằng `transition`; mốc giây theo lời đọc. Khối 250x230px: chừa trên y < 0.27 cho chữ lớn, dưới y > 0.84 cho phụ đề. Đặt cạnh `FlowBoard` trong một video thì thêm `palette: "status"` (cùng bốn màu trạng thái, bảng mạch mờ; `done` = xanh lá), `background` `#060808`, `board` `#080B0E` |
| `FlowBoard` | Giải thích quy trình, nguyên nhân, cách sửa bằng sơ đồ phẳng nét mảnh. Thẻ đứng yên cả cảnh, chỉ đổi `states`; trong thẻ có `meter` (tải, %), `grid` (sức chứa, số lượng), `tokens` (hàng đợi, chuỗi, thứ tự). Nhấn: `flights` (lệnh, đơn, tin nhắn gửi đi; thẻ đích đổi `states` đúng giây `t + len`), `pulses` (lúc giải quyết xong, 1–2 lần mỗi video), `crack` (dữ liệu lệch, hỏng hẳn, 1 lần), `underline` cho câu chốt. Màu theo nghĩa: `bad` hỏng, `warn` chờ/tạm, `info` dữ liệu, `ok` xong. Không đặt `box`; thẻ trong vùng an toàn, y từ 0.17 đến 0.70, hai thẻ cách nhau ít nhất 0.06; không kèm phụ đề chạy (đã có `note`). `SystemDiagram` khi cần 3D và máy quay |
| `KineticWord` | Một từ lớn diễn đúng nghĩa (`act`: tall, wide, balance, stretch, split, turn, slam; `fall` = rơi). Chọn `act` theo nghĩa của từ, không chọn ngẫu nhiên |
| `BulletList` | 2–5 bước/lợi ích/sai lầm: `text` mỗi dòng một ý, `marker` (number, check, cross, dot), `times` = giây từng dòng hiện |

Số liệu trên màn hình:
- Chỉ dùng số có trong kịch bản hoặc người dùng đưa. **Không bịa số** cho đủ biểu đồ; thiếu thì hỏi.
- Một ý một hình: một con số thì `CountUp`/`ProgressRing`, đừng vẽ biểu đồ.
- Trên footage thì thêm `panel_color: "rgba(0,0,0,0.6)"` để đọc được. Nền trắng (video vẽ tay) thì `color: "#1a1a1a"`, `stroke_width: 0`.
- Có giọng đọc: `start` của item trùng lúc đọc tới số đó; `times` của `BulletList` = mốc từng ý trong `voice.json`/`transcript.json` trừ `start`.
- Số chạy tối đa 60% thời lượng item, nên để item dài ít nhất 2,5 giây cho người xem kịp đọc.
- Tiếng Việt viết 1.000.000 và 2,5. Video tiếng Anh đặt `number_format: "en"`.

Chỉ viết template mới khi template có sẵn thật sự không làm được (nguyên tắc **Đơn giản trước** trong AGENTS.md).

## 2. Viết template mới

Các bước, mỗi bước có cách kiểm tra:

1. Tạo `remotion/src/templates/<Ten>.tsx`, nhận `TemplateProps<Props>` (`props`, `durationInSeconds`).
2. Đăng ký trong `remotion/src/templates/index.ts` và khai báo props trong `remotion/templates.json` (tên prop snake_case,
   đánh dấu `required`). → Kiểm tra: `uv run pytest tests/test_templates.py` (test đối chiếu sổ đăng ký với manifest).
3. → Kiểm tra kiểu: `npm --prefix remotion run typecheck`.
4. Dùng thử trong một job, render preview, trích khung hình `va frames <job> --every 0.2` và xem: khung đầu đúng trạng thái
   bắt đầu, giữa là trạng thái hiển thị đầy đủ, cuối đúng trạng thái kết thúc.
5. Ghi vào `memory/skill-changelog.md` và cập nhật bảng template ở mục 1.

Khung mẫu:

```tsx
import React from 'react';
import {useGsapTimeline} from '@remotion/gsap';
import type {TemplateProps} from './types';

type Props = {title: string; color?: string};

export const MyTemplate: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
  const {title, color = '#fff'} = props;
  const scope = useGsapTimeline<HTMLDivElement>(({timeline, selector}) => {
    timeline
      .from(selector('[data-title]'), {y: 40, opacity: 0, duration: 0.5, ease: 'power3.out'})
      .to(selector('[data-title]'), {opacity: 0, duration: 0.3}, Math.max(0.8, durationInSeconds - 0.3));
  }, {dependencies: [title, durationInSeconds]});
  return <div ref={scope} style={{width: '100%', height: '100%'}}><h1 data-title style={{color}}>{title}</h1></div>;
};
```

## 3. Quy tắc bắt buộc (hook sẽ báo lỗi nếu vi phạm)

- **Không điều khiển phát:** không `play()`, `resume()`, `restart()`, `reverse()`, `seek()`, `time()`, `progress()`,
  `paused(false)`, `tweenTo()`. Remotion giữ đồng hồ.
- **Không callback:** không `onStart`, `onUpdate`, `onComplete`, `timeline.call()`, `eventCallback()`, `then()`.
- **Builder đồng bộ:** không async/Promise trong builder. Cần dữ liệu thì nạp trước (`delayRender`, `calculateMetadata`).
- **Chỉ tween phần tử DOM/SVG**, tìm qua `selector('[data-...]')` (phần tử mount muộn trong `<Sequence>` vẫn được bắt).
  Muốn đổi **con số** (đếm số, phần trăm) thì dùng `useCurrentFrame()` + `interpolate()` của Remotion, không tween object.
- **Không ngẫu nhiên không seed:** không `"random(...)"`, `stagger: {from: 'random'}`, `repeatRefresh`, `Math.random()`,
  `Date.now()`. Cần ngẫu nhiên thì dùng `random('seed')` của Remotion.
- **Mọi tween gắn vào `timeline` được cấp.** Không `gsap.to()` đứng riêng, không `gsap.delayedCall()`; chỉ `gsap.set()`
  thời lượng 0 cho trạng thái tĩnh là được phép.
- **Không để React và GSAP cùng sửa một thuộc tính style** của cùng phần tử.
- **Plugin chưa được hỗ trợ** trong `@remotion/gsap` (SplitText, MorphSVG, ScrollTrigger, Draggable…): tách chữ thành
  từng `<span data-word>` bằng tay như `KineticTitle`.

## 4. Nhịp chuyển động

Mốc khởi đầu khi viết template mới hoặc đặt `keyframes`. Hồ sơ phong cách và lời người dùng thắng bảng này. Không sửa template có sẵn chỉ để khớp bảng.

| Việc | Thời lượng | Ease |
|---|---|---|
| Vào | 0,3–0,5 giây | `power3.out`, `expo.out` |
| Ra | ngắn hơn lúc vào 40–50% | `power3.in` |
| Dời chỗ trong khung, máy quay | 0,5–1 giây | `power2.inOut` |
| Thanh tiến độ, quay đều | theo nội dung | `none` |
| Bật nảy (icon, sticker, một từ khoá) | 0,4–0,5 giây | `back.out(1.4)` đến `back.out(2.2)` |

- **Vào so le:** phần tử sau bắt đầu khi phần tử trước đi được 30–50%. Chữ cái cách 1 khung, từ 0,06–0,12 giây, ô hoặc thẻ 0,1–0,2 giây; dòng phải đọc từng ý thì từ 0,5 giây.
  Có giọng đọc thì mốc theo lời thắng.
- **Nảy chỉ dùng cho vị trí, cỡ, góc xoay.** Màu, độ mờ, nhoè thì không. Nội dung nghiêm túc: không nảy.
- **Chữ chính vào xong thì đứng yên** để đọc: không phập phồng, không trôi. Cảnh còn dài thì để nền hoặc phần tử kế tiếp chuyển động.
- **Một chuyển động chính mỗi lúc.** Phần phụ (sóng, bóng, vạch) đi sau 0,05–0,2 giây và nhỏ hơn hẳn; không phục vụ ý nào thì bỏ.
- Không cho mọi phần tử vào cùng một kiểu, cùng một lúc: trông như mẫu làm sẵn.

Kiểm tra: `va frames <job> --at` các giây quanh lúc vào và ra, cách nhau 0,1 giây: chữ chính đứng yên sau khi vào, lúc ra ngắn hơn lúc vào.

## 5. Lấy gì từ skill GSAP chính thức

- **Dùng được:** `to/from/fromTo/set`, easing (`power2.out`, `back.out(1.7)`, `elastic`…), `stagger` (số hoặc
  `{each, from: 'start'|'center'|'end'}`), position parameter (`'<'`, `'-=0.2'`, nhãn), nested timeline, keyframes,
  `repeat`/`yoyo`, `gsap.utils` thuần tính toán (`clamp`, `mapRange`, `interpolate`, `snap`, `wrap`, `distribute` không
  random).
- **Bỏ qua:** ScrollTrigger, ScrollSmoother, Draggable, Observer, `useGSAP`/`gsap.context` của skill React (đã có
  `useGsapTimeline` thay thế), mọi phần điều khiển phát/callback, `gsap.utils.random`.
- **Hiệu năng:** animate `transform`/`opacity`/`filter` thay vì `width`/`height`/`top`/`left`; mỗi khung hình timeline được
  dựng lại từ đầu nên tránh template có hàng trăm tween.
