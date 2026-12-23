// Chạy: node --test remotion/editor/model.test.ts (pytest cũng gọi file này)
import assert from 'node:assert/strict';
import {test} from 'node:test';
import type {TimelineData, TimelineItem} from '../src/types.ts';
import {
	accepts, allItems, dataText, parseData, boxOf, clampDelta, dropKey, keyAt, copyItems, insertMain, moveBox, moveToTrack, pasteItems, place, preview, putKey, retext, rippleDelete, rippleTrim, scaleBox,
	setSpeed, shownBox, splitAt,
} from './model.ts';
import {gradeMatrix} from '../src/grade.ts';
import {planTransitions, sampleKey, transitionLook} from '../src/motion.ts';

const src = {a: {name: 'a.mp4', duration: 12}, m: {name: 'm.mp3', duration: 40}};
const cap = (id: string, start: number, duration: number): TimelineItem => ({
	id, type: 'component', component: 'WordCaption', start, duration, props: {words: [{t: 'một', s: 0, e: duration / 2}, {t: 'hai', s: duration / 2, e: duration}]},
});
const make = (): TimelineData => ({
	version: 1, width: 1080, height: 1920, fps: 30,
	tracks: [
		{id: 'main', kind: 'video', items: [
			{id: 'c1', type: 'video', src: 'a', start: 0, duration: 10, trim_start: 1, fade_in: 1, fade_out: 1},
			{id: 'c2', type: 'video', src: 'a', start: 10, duration: 5, trim_start: 2},
			{id: 'c3', type: 'video', src: 'a', start: 15, duration: 5},
		]},
		{id: 'over', kind: 'overlay', items: [{id: 'copy', type: 'video', src: 'a', start: 0, duration: 6, trim_start: 1, volume: 0}]},
		{id: 'subs', kind: 'text', items: [cap('s1', 0, 2), cap('s2', 2, 2), cap('s3', 8, 2), cap('s4', 10, 2), cap('s5', 15, 2)]},
		{id: 'sfx', kind: 'audio', items: [{id: 'x1', type: 'audio', src: 'a', start: 7.5, duration: 1}, {id: 'x2', type: 'audio', src: 'a', start: 16, duration: 1}]},
		{id: 'music', kind: 'audio', items: [{id: 'm', type: 'audio', src: 'm', start: 0, duration: 20, duck: {level: 0.3, fade: 0.4}}]},
	],
});
const at = (t: TimelineData, id: string) => {
	const i = allItems(t).find((x) => x.id === id);
	return i && [i.start, i.duration, i.trim_start ?? 0];
};
const starts = (t: TimelineData, ...ids: string[]) => ids.map((i) => at(t, i)?.[0]);

test('cắt mép phải: phía sau dồn lên, phụ đề của phần bị cắt mất theo, nhạc ngắn lại', () => {
	const {timeline: t, dropped} = rippleTrim(make(), 'c1', 'right', -2, src);
	assert.deepEqual(at(t, 'c1'), [0, 8, 1]);
	assert.deepEqual(starts(t, 'c2', 'c3', 's4', 's5', 'x2'), [8, 13, 8, 13, 14]);
	assert.deepEqual(dropped.map((i) => i.id), ['s3']);
	assert.deepEqual(at(t, 'x1'), [7.5, 1, 0]); // tiếng động ngân qua chỗ cắt
	assert.deepEqual(at(t, 'm'), [0, 18, 0]);
});

test('cắt mép trái: clip vẫn bắt đầu ở chỗ cũ, bản tách chủ thể vẫn khớp hình', () => {
	const {timeline: t, dropped} = rippleTrim(make(), 'c1', 'left', 3, src);
	assert.deepEqual(at(t, 'c1'), [0, 7, 4]);
	assert.deepEqual(at(t, 'copy'), [0, 3, 4]);
	assert.deepEqual(dropped.map((i) => i.id), ['s1']);
	const s2 = allItems(t).find((i) => i.id === 's2')!;
	assert.deepEqual([s2.start, s2.duration, (s2.props!.words as {s: number}[])[1].s], [0, 1, 0]); // từ "hai" vẫn đúng lúc nói
	assert.deepEqual(starts(t, 'c2', 's4', 'x2'), [7, 7, 13]);
});

test('kéo dài mép: đẩy phía sau, không quá file gốc', () => {
	const c2 = make().tracks[0].items[1];
	assert.equal(clampDelta([c2], 'right', 99, src, true), 5);
	assert.equal(clampDelta([c2], 'left', -99, src, true), -2);
	const right = rippleTrim(make(), 'c2', 'right', 5, src).timeline;
	assert.deepEqual([at(right, 'c2'), at(right, 'm')], [[10, 10, 2], [0, 25, 0]]);
	assert.deepEqual(starts(right, 'c3', 's4', 's5', 'x2'), [20, 10, 20, 21]);
	const left = rippleTrim(make(), 'c2', 'left', -2, src).timeline;
	assert.deepEqual(at(left, 'c2'), [10, 7, 0]);
	assert.deepEqual(starts(left, 'c1', 's3', 's4', 'c3'), [0, 8, 12, 17]);
});

test('xoá clip chính: bỏ cả khoảng thời gian, mục khác được chọn cũng bị xoá', () => {
	const {timeline: t, dropped} = rippleDelete(make(), new Set(['c1', 'c2', 'x2']));
	assert.deepEqual(allItems(t).map((i) => i.id), ['c3', 's5', 'm']);
	assert.deepEqual([at(t, 'c3'), at(t, 's5'), at(t, 'm')], [[0, 5, 0], [0, 2, 0], [0, 5, 0]]);
	assert.deepEqual(dropped.map((i) => i.id).sort(), ['copy', 's1', 's2', 's3', 's4', 'x1']);
});

test('tách đôi: hai nửa liền mạch, hình tiếp đúng chỗ, ghép lại bằng bản cũ', () => {
	const {timeline: t, created} = splitAt(make(), new Set(['c1', 's2']), 3);
	assert.deepEqual(created, ['c1_2', 's2_2']);
	assert.deepEqual([at(t, 'c1'), at(t, 'c1_2')], [[0, 3, 1], [3, 7, 4]]);
	const [a, b] = t.tracks[0].items;
	assert.deepEqual([a.fade_in, a.fade_out, b.fade_in, b.fade_out], [1, undefined, undefined, 1]);
	const text = (id: string) => (allItems(t).find((i) => i.id === id)!.props!.words as {t: string}[]).map((w) => w.t);
	assert.deepEqual([text('s2'), text('s2_2')], [['một'], ['hai']]);
	assert.deepEqual(splitAt(t, new Set(['c1_2']), 5).created, ['c1_2_2']);
	assert.deepEqual(splitAt(make(), new Set(['c1']), 0.02).created, []); // quá sát mép
});

test('sửa chữ phụ đề giữ mốc từ khi số từ không đổi', () => {
	const w = [{t: 'chọn bộ', s: 0, e: 1}, {t: 'quà', s: 1, e: 2}];
	assert.deepEqual(retext(w, 'trọn bộ quà'), [{t: 'trọn bộ', s: 0, e: 1}, {t: 'quà', s: 1, e: 2}]);
	assert.deepEqual(retext(w, 'một hai ba bốn').map((x) => x.s), [0, 0.5, 1, 1.5]);
});

test('xem trước dùng file máy chủ đã chuẩn bị nhưng theo thời gian đang sửa', () => {
	const staged = make();
	staged.tracks[0].items[0] = {...staged.tracks[0].items[0], src: 'media/a.mp4', trim_start: 1};
	const p = preview(rippleTrim(make(), 'c1', 'right', -2, src).timeline, staged);
	assert.deepEqual([p.tracks[0].items[0].src, p.tracks[0].items[0].duration, p.tracks[0].items[0].trim_start], ['media/a.mp4', 8, 1]);
	// nửa vừa tách và chỗ vừa cắt đầu hiện ngay
	const half = preview(splitAt(make(), new Set(['c1']), 4).timeline, staged).tracks[0].items[1];
	assert.deepEqual([half.id, half.src?.startsWith('media/') || half.src === 'a', half.start, half.trim_start], ['c1_2', true, 4, 5]);
	// clip có tách nền: file chuẩn bị đã cắt sẵn, giữ mốc của máy chủ
	const keyed = make();
	keyed.tracks[1].items[0].matte = {};
	const ready = make();
	ready.tracks[1].items[0] = {...ready.tracks[1].items[0], src: 'media/tach.webm', trim_start: 0};
	assert.equal(preview(keyed, ready).tracks[1].items[0].trim_start, 0);
});

const track = (t: TimelineData, id: string) => t.tracks.find((tr) => tr.items.some((i) => i.id === id))?.id;
const item = (id: string, type: TimelineItem['type'], start: number, duration: number): TimelineItem => ({id, type, start, duration, ...(type === 'text' ? {text: 'x'} : {src: 'a'})});

test('thêm mục: dùng hàng còn chỗ, hết chỗ thì tạo hàng mới đúng lớp', () => {
	const sfx = place(make(), item('x1', 'audio', 3, 1), 'audio', 'sfx');
	assert.deepEqual([sfx.id, track(sfx.timeline, sfx.id)], ['x1_2', 'sfx']);
	// trùng giờ với tiếng đang có: hàng mới, không chui vào hàng nhạc nền
	const busy = place(make(), item('x', 'audio', 7.6, 1), 'audio', 'sfx');
	assert.equal(track(busy.timeline, 'x'), 'sfx_2');
	// lớp phủ nằm trên video, dưới chữ; chữ mới không vào hàng phụ đề và nằm trên cùng
	assert.deepEqual(place(make(), item('o', 'image', 1, 2), 'overlay', 'overlay').timeline.tracks.map((t) => t.id), ['main', 'over', 'overlay', 'subs', 'sfx', 'music']);
	assert.deepEqual(place(make(), item('w', 'text', 5, 2), 'text', 'text').timeline.tracks.map((t) => t.id), ['main', 'over', 'subs', 'text', 'sfx', 'music']);
});

test('chèn vào video chính: ở chỗ nối gần nhất, phía sau bị đẩy, nhạc dài thêm', () => {
	const {timeline: t, id} = insertMain(make(), item('new', 'video', 0, 3), 9, src);
	assert.deepEqual(t.tracks[0].items.map((i) => i.id), ['c1', id, 'c2', 'c3']);
	assert.deepEqual(starts(t, id, 'c2', 'c3', 's3', 's4', 'x2'), [10, 13, 18, 8, 13, 19]);
	assert.deepEqual(at(t, 'm'), [0, 23, 0]);
	const first = insertMain(make(), item('new', 'video', 0, 3), 0.4, src).timeline;
	assert.deepEqual([at(first, 'new'), at(first, 'c1'), at(first, 's1'), at(first, 'm')], [[0, 3, 0], [3, 10, 1], [3, 2, 0], [0, 23, 0]]);
	const end = insertMain(make(), item('new', 'video', 0, 3), 30, src).timeline;
	assert.deepEqual([at(end, 'new'), at(end, 'c3')], [[20, 3, 0], [15, 5, 0]]);
});

test('sao chép và dán: giữ khoảng cách, id mới, clip chính chèn vào hàng chính khi tự dồn', () => {
	const t = make();
	const r = pasteItems(t, copyItems(t, new Set(['x1', 's3'])), 12, true, src);
	assert.deepEqual(starts(r.timeline, ...r.created).sort(), [12, 12.5]);
	assert.equal(new Set(allItems(r.timeline).map((i) => i.id)).size, allItems(t).length + 2);
	const main = pasteItems(t, copyItems(t, new Set(['c2'])), 15, true, src);
	assert.deepEqual(main.timeline.tracks[0].items.map((i) => i.start), [0, 10, 15, 20]);
	const over = pasteItems(t, copyItems(t, new Set(['c2'])), 7, false, src);
	assert.equal(track(over.timeline, over.created[0]), 'over');
	assert.deepEqual(starts(over.timeline, 'c1', 'c2', 'c3'), [0, 10, 15]);
});

test('chuyển hàng: tiếng chỉ vào hàng tiếng, chữ không vào video chính', () => {
	const t = make();
	const [main, over, subs, sfx, music] = t.tracks;
	assert.deepEqual([main, over, subs, sfx, music].map((tr) => accepts(t, tr, sfx.items[0])), [false, false, false, true, true]);
	assert.deepEqual([main, over, subs, sfx].map((tr) => accepts(t, tr, subs.items[0])), [false, true, true, false]);
	const moved = moveToTrack(t, new Set(['copy']), 'subs');
	assert.deepEqual([track(moved, 'copy'), at(moved, 'copy'), moved.tracks[1].items.length], ['subs', [0, 6, 1], 0]);
});

test('đổi tốc độ: chữ vẫn khớp lời, phía sau dồn lên, bản tách chủ thể chạy cùng', () => {
	const t = setSpeed(make(), 'c1', 2, true, src);
	assert.deepEqual(at(t, 'c1'), [0, 5, 1]);
	assert.deepEqual([at(t, 'copy'), allItems(t).find((i) => i.id === 'copy')!.playback_rate], [[0, 3, 1], 2]);
	assert.deepEqual([at(t, 's2'), at(t, 's3')], [[1, 1, 0], [4, 1, 0]]);
	assert.deepEqual((allItems(t).find((i) => i.id === 's2')!.props!.words as {s: number}[])[1].s, 0.5);
	assert.deepEqual(starts(t, 'c2', 's4', 'x1', 'x2'), [5, 5, 3.75, 11]);
	assert.deepEqual(at(t, 'm'), [0, 15, 0]);
	// chữ đang hiện tới hết clip thì vẫn dừng đúng cuối clip
	const titled = place(make(), item('w', 'text', 16, 4), 'text', 'text').timeline;
	assert.deepEqual(at(setSpeed(titled, 'c3', 2, true, src), 'w'), [15.5, 2, 0]);
	const back = setSpeed(t, 'c1', 1, true, src);
	assert.deepEqual([at(back, 'c1'), at(back, 's2'), at(back, 'c3'), at(back, 'm')], [[0, 10, 1], [2, 2, 0], [15, 5, 0], [0, 20, 0]]);
	assert.deepEqual(at(setSpeed(make(), 'c1', 2, false, src), 'c2'), [10, 5, 2]);
});

test('kéo và phóng trên khung hình', () => {
	assert.deepEqual(boxOf(item('w', 'text', 0, 1)), {x: 0.06, y: 0.12, w: 0.88, h: 0.76});
	const b = {x: 0.1, y: 0.1, w: 0.4, h: 0.2};
	const {dx, dy, ...moved} = moveBox(b, 0.195, 0.1);
	assert.deepEqual(moved, {box: {x: 0.3, y: 0.2, w: 0.4, h: 0.2}, snapX: true, snapY: false});
	assert.deepEqual([dx.toFixed(3), dy.toFixed(3)], ['0.200', '0.100']);
	assert.deepEqual(scaleBox(b, 2), {x: -0.1, y: 0, w: 0.8, h: 0.4});
	assert.ok(scaleBox(b, 99).w <= 3 && scaleBox(b, 0).h > 0);
});

test('chữ mới thêm hiện ngay, không chờ máy chủ', () => {
	const {timeline, id} = place(make(), {...item('w', 'text', 5, 2), style: {font_file: 'asset:1'}}, 'text', 'text');
	const shown = allItems(preview(timeline, make())).find((i) => i.id === id);
	assert.deepEqual([shown?.text, shown?.style], ['x', {}]);
});

test('mốc: chạy dần giữa hai mốc, giữ nguyên ngoài hai đầu', () => {
	const keys = [{t: 1, x: 0}, {t: 3, x: 1, ease: 'linear' as const}, {t: 5, x: 0}];
	assert.deepEqual([0, 1, 1.5, 3, 4, 9].map((t) => sampleKey(keys, 'x', t)), [0, 0, 0.25, 1, 0.5, 0]);
	assert.equal(sampleKey(keys, 'scale', 2), 1); // không mốc nào đổi cỡ
	const out = [{t: 0, scale: 1}, {t: 1, scale: 2, ease: 'out' as const}]; // nhanh trước, hãm sau
	assert.deepEqual([0, 0.5, 1].map((t) => sampleKey(out, 'scale', t)), [1, 1.875, 2]);
});

test('đặt, sửa, bỏ mốc: các mốc khác không đổi theo', () => {
	const v = {...item('v', 'image', 0, 4), keyframes: [{t: 0, scale: 1}, {t: 2, scale: 2}]};
	const moved = putKey(v, 2.01, 30, {x: 0.3}); // trúng mốc 2 giây
	assert.deepEqual(moved.keyframes!.map((k) => [k.t, k.x, k.scale]), [[0, 0, 1], [2, 0.3, 2]]);
	const more = putKey(moved, 1, 30);
	assert.deepEqual(more.keyframes!.map((k) => [k.t, k.x, k.scale]), [[0, 0, 1], [1, 0.15, 1.5], [2, 0.3, 2]]);
	assert.deepEqual(shownBox(more, 2), {x: -0.2, y: -0.5, w: 2, h: 2, rotate: 0});
	assert.equal(dropKey(more, keyAt(more, 1, 30)!).keyframes!.length, 2);
	assert.equal('keyframes' in dropKey({...v, keyframes: [{t: 0, x: 1}]}, {t: 0}), false);
	assert.deepEqual(putKey(item('a', 'audio', 0, 4), 1, 30, {volume: 0.5}).keyframes, [{volume: 0.5, ease: 'smooth', t: 1}]);
});

test('cắt, tách, đổi tốc độ: chuyển động vẫn đúng chỗ trên hình', () => {
	const t = make();
	t.tracks[0].items[0].keyframes = [{t: 0, scale: 1}, {t: 8, scale: 3}];
	t.tracks[0].items[1].transition = {type: 'zoom', duration: 0.5};
	const {timeline, created} = splitAt(t, new Set(['c1', 'c2']), 3);
	const [a, b] = ['c1', created[0]].map((id) => allItems(timeline).find((i) => i.id === id)!);
	for (const s of [0, 1, 4]) assert.equal(sampleKey(b.keyframes, 'scale', s), sampleKey(t.tracks[0].items[0].keyframes, 'scale', s + 3));
	assert.equal(sampleKey(a.keyframes, 'scale', 2), sampleKey(t.tracks[0].items[0].keyframes, 'scale', 2));
	const c2 = splitAt(t, new Set(['c2']), 12);
	const half = allItems(c2.timeline).find((i) => i.id === c2.created[0])!;
	assert.equal(half.transition, undefined); // chỉ nửa đầu còn chuyển cảnh
	assert.deepEqual(allItems(setSpeed(t, 'c1', 2, true, src))[0].keyframes!.map((k) => k.t), [0, 4]);
});

test('chuyển cảnh: clip trước chạy tiếp đúng phần thiếu, không có clip liền trước thì bỏ qua', () => {
	const [a, b, c] = make().tracks[0].items;
	const plan = planTransitions([{...c, start: 16, transition: {type: 'wipe', duration: 1}}, {...b, transition: {type: 'push-left', duration: 0.6}}, a]);
	assert.deepEqual(plan.map((p) => [p.item.id, p.tail > 0, Boolean(p.enter), Boolean(p.exit)]), [['c1', true, false, true], ['c2', false, true, false], ['c3', false, false, false]]);
	assert.ok(Math.abs(plan[0].tail - 0.6) < 1e-9);
	assert.deepEqual(transitionLook(plan[1], 0), {transform: 'translate(100%, 0%)'});
	assert.deepEqual(transitionLook(plan[1], 0.6), {});
	assert.deepEqual(transitionLook(plan[0], 5), {});
	assert.deepEqual(transitionLook(plan[0], 10.6), {transform: 'translate(-100%, 0%)'});
	// không có chuyển cảnh thì giữ nguyên thứ tự lớp
	assert.deepEqual(planTransitions([b, a]).map((p) => p.item.id), ['c2', 'c1']);
});

test('chỉnh màu: xám giữ sáng khi đổi ấm lạnh, tương phản quanh xám giữa, bão hoà -1 là đen trắng', () => {
	const use = (g: Parameters<typeof gradeMatrix>[0], rgb: number[]) => {
		const m = gradeMatrix(g)!;
		return [0, 1, 2].map((r) => m[r * 5] * rgb[0] + m[r * 5 + 1] * rgb[1] + m[r * 5 + 2] * rgb[2] + m[r * 5 + 4]);
	};
	const near = (a: number[], b: number[]) => a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) < 0.001, `${a} != ${b}`));
	assert.equal(gradeMatrix({brightness: 0}), null);
	near(use({brightness: 1}, [0.2, 0.3, 0.4]), [0.4, 0.6, 0.8]);
	near(use({contrast: 0.5}, [0.5, 0.7, 0.3]), [0.5, 0.8, 0.2]);
	const [r, g, b] = use({saturation: -1}, [1, 0, 0]);
	near([r, g, b], [0.2126, 0.2126, 0.2126]);
	const warm = use({temperature: 1}, [0.5, 0.5, 0.5]);
	assert.ok(warm[0] > 0.55 && warm[2] < 0.42);
	assert.ok(Math.abs(warm[0] * 0.2126 + warm[1] * 0.7152 + warm[2] * 0.0722 - 0.5) < 0.001);
});

test('số liệu biểu đồ: gõ kiểu Việt, dòng dở dang thì chưa lưu', () => {
	const d = {labels: ['Tháng 1: đầu', 'Giá'], values: [1.125, 1500000]};
	assert.equal(dataText(d.labels, d.values), 'Tháng 1: đầu: 1,125\nGiá: 1500000');
	assert.deepEqual(parseData(dataText(d.labels, d.values)), d);
	assert.deepEqual(parseData('A: 1.500\n\nB: 2,5\nC: 12.5\nD: 1.234.567,8'), {labels: ['A', 'B', 'C', 'D'], values: [1500, 2.5, 12.5, 1234567.8]});
	for (const bad of ['A: 1\nB', 'A:', 'A: 1,2,3', '']) assert.equal(parseData(bad), null);
});
