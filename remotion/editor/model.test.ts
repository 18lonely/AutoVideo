// Chạy: node --test remotion/editor/model.test.ts (pytest cũng gọi file này)
import assert from 'node:assert/strict';
import {test} from 'node:test';
import type {TimelineData, TimelineItem} from '../src/types.ts';
import {allItems, clampDelta, preview, retext, rippleDelete, rippleTrim, splitAt} from './model.ts';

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
