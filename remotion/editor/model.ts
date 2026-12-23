// Dữ liệu và các phép sửa timeline (hàm thuần, không đụng giao diện).
import {samplePose, type Pose} from '../src/motion.ts';
import type {Box, FontRef, Keyframe, TimelineData, TimelineItem, Track} from '../src/types';

export type Access = {
	editable: boolean;
	mine: boolean;
	timeline_done: boolean;
	holder: string | null;
	holder_seen: string | null;
	holder_active: boolean;
};
export type Sources = Record<string, {name: string; duration: number | null; audio?: boolean}>;
export type Staged = {timeline: TimelineData; fonts: FontRef[]};
export type OpenJob = {
	id: string;
	title: string;
	rev: string;
	timeline: TimelineData;
	staged: Staged;
	sources: Sources;
	access: Access;
	safe: Safe | null;
};
export type Safe = {top: number; bottom: number; left: number; right: number};
/** Một file trong kho hoặc của riêng video này. preset: thiết lập cần có để file hiện đúng (nền đen, phông xanh, trong suốt). */
export type MediaRow = {
	src: string; name: string; kind: 'video' | 'image' | 'audio' | 'lut'; duration?: number; width?: number; height?: number;
	thumb?: string; url?: string; preset: Partial<TimelineItem>; sticker?: boolean;
};
export type JobRow = {id: string; title: string; pipeline: string; step: string; holder: string | null; has_timeline: boolean};
export type HistoryRow = {version: number; at: string; agent: string; label: string; changes: string[]};
export type Word = {t: string; s: number; e: number};
export type Manifest = Record<string, {props: Record<string, {type: string; description?: string; required?: boolean}>}>;

export const MIN_SEC = 0.1;
const r3 = (n: number) => Math.round(n * 1000) / 1000;

export const isCaption = (i: TimelineItem) => i.type === 'component' && i.component === 'WordCaption';
export const words = (i: TimelineItem) => (i.props?.words ?? []) as Word[];
export const isMedia = (i: TimelineItem) => i.type === 'video' || i.type === 'audio';
export const allItems = (t: TimelineData) => t.tracks.flatMap((tr) => tr.items);
export const endOf = (t: TimelineData) => Math.max(0.1, ...allItems(t).map((i) => i.start + i.duration));

export const api = async <T,>(path: string, body?: unknown): Promise<T> => {
	const res = await fetch(
		`/api/${path}`,
		body === undefined ? undefined : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)},
	).catch(() => {
		throw new ApiError('Mất kết nối với máy chủ. Kiểm tra cửa sổ lệnh đang chạy "va editor".', 0);
	});
	const data = await res.json().catch(() => ({error: `Máy chủ lỗi (${res.status})`}));
	if (!res.ok) throw new ApiError(data.error ?? `Máy chủ lỗi (${res.status})`, res.status);
	return data as T;
};
export class ApiError extends Error {
	status: number;
	constructor(message: string, status: number) {
		super(message);
		this.status = status;
	}
}

export const mapItems = (t: TimelineData, ids: Set<string>, fn: (i: TimelineItem) => TimelineItem): TimelineData => ({
	...t,
	tracks: t.tracks.map((tr) =>
		tr.items.some((i) => ids.has(i.id)) ? {...tr, items: tr.items.map((i) => (ids.has(i.id) ? fn(i) : i))} : tr,
	),
});
export const removeItems = (t: TimelineData, ids: Set<string>): TimelineData => ({
	...t,
	tracks: t.tracks.map((tr) => ({...tr, items: tr.items.filter((i) => !ids.has(i.id))})),
});
export const patchTrack = (t: TimelineData, id: string, patch: Partial<Track>): TimelineData => ({
	...t,
	tracks: t.tracks.map((tr) => (tr.id === id ? {...tr, ...patch} : tr)),
});

/** Đặt giá trị theo đường dẫn "style.color"; undefined = về mặc định. */
export const setPath = (item: TimelineItem, path: string, value: unknown): TimelineItem => {
	const [head, ...rest] = path.split('.');
	const copy = {...item} as Record<string, unknown>;
	if (rest.length) {
		const inner = {...((copy[head] as Record<string, unknown>) ?? {})};
		if (value === undefined) delete inner[rest[0]];
		else inner[rest[0]] = value;
		copy[head] = inner;
	} else if (value === undefined) delete copy[head];
	else copy[head] = value;
	return copy as TimelineItem;
};

export type DragMode = 'move' | 'left' | 'right';

/** Giới hạn độ dời (giây) để không item nào ra trước 0, ngắn quá, hoặc dài quá file gốc. */
export const clampDelta = (items: TimelineItem[], mode: DragMode, d: number, src: Sources, ripple = false): number => {
	let lo = -Infinity;
	let hi = Infinity;
	for (const i of items) {
		const rate = i.playback_rate ?? 1;
		if (mode === 'move') lo = Math.max(lo, -i.start);
		else if (mode === 'left') {
			lo = Math.max(lo, ripple ? -Infinity : -i.start, isMedia(i) ? -(i.trim_start ?? 0) / rate : -Infinity);
			hi = Math.min(hi, i.duration - MIN_SEC);
		} else {
			lo = Math.max(lo, MIN_SEC - i.duration);
			const full = isMedia(i) && i.src ? src[i.src]?.duration : null;
			if (full) hi = Math.min(hi, Math.max(0, (full - (i.trim_start ?? 0)) / rate - i.duration));
		}
	}
	return Math.max(lo, Math.min(hi, d));
};

export const applyDrag = (i: TimelineItem, mode: DragMode, d: number): TimelineItem => {
	if (mode === 'move') return {...i, start: r3(i.start + d)};
	if (mode === 'right') return {...i, duration: r3(i.duration + d)};
	const next: TimelineItem = {...i, start: r3(i.start + d), duration: r3(i.duration - d)};
	if (isMedia(i)) next.trim_start = Math.max(0, r3((i.trim_start ?? 0) + d * (i.playback_rate ?? 1)));
	// mốc tính từ đầu item: dời ngược lại để chuyển động và chữ vẫn khớp hình, giọng
	if (i.keyframes?.length) next.keyframes = i.keyframes.map((k) => ({...k, t: r3(k.t - d)}));
	if (isCaption(i)) next.props = {...i.props, words: words(i).map((w) => ({...w, s: r3(w.s - d), e: r3(w.e - d)}))};
	return next;
};

// ---- Tự dồn: cắt/nối thời gian ở hàng video chính thì mọi hàng khác dời theo, để chữ và tiếng vẫn khớp hình

const EPS = 0.002; // mốc trong file làm tròn đến 1/1000 giây
export const mainTrack = (t: TimelineData) => t.tracks.find((tr) => tr.kind === 'video');
export const isMain = (t: TimelineData, id: string) => Boolean(mainTrack(t)?.items.some((i) => i.id === id));
const shift = (i: TimelineItem, d: number) => applyDrag(i, 'move', d);

/** Bỏ khoảng thời gian [a, b) khỏi mọi hàng rồi dồn phần sau lên. Mục nằm trọn trong khoảng đó bị bỏ theo. */
export const removeTime = (t: TimelineData, a: number, b: number): {timeline: TimelineData; dropped: TimelineItem[]} => {
	const len = b - a;
	const last = endOf(t);
	const dropped: TimelineItem[] = [];
	const cut = (i: TimelineItem): TimelineItem | null => {
		const end = i.start + i.duration;
		if (end <= a + EPS) return i;
		if (i.start >= b - EPS) return shift(i, -len);
		if (i.start >= a - EPS && end <= b + EPS) return null;
		if (i.start < a - EPS && end > b + EPS) return applyDrag(i, 'right', -len); // trùm qua chỗ cắt, ví dụ nhạc nền
		if (i.start < a - EPS) return i.type === 'audio' ? i : applyDrag(i, 'right', a - end); // tiếng động được ngân hết
		if (i.type === 'audio' && (i.duck || end >= last - 0.05)) return shift(applyDrag(i, 'right', i.start - b), a - i.start); // nhạc nền: vẫn vào từ đầu bài
		return i.type === 'audio' ? shift(i, a - i.start) : shift(applyDrag(i, 'left', b - i.start), -len);
	};
	const timeline = {
		...t,
		tracks: t.tracks.map((tr) => ({
			...tr,
			items: tr.items.flatMap((i) => {
				const n = cut(i);
				if (n && n.duration >= Math.min(MIN_SEC, i.duration) - EPS) return [n];
				dropped.push(i);
				return [];
			}),
		})),
	};
	return {timeline, dropped};
};

/** Cắt/kéo dài mép một clip chính rồi dồn hoặc đẩy mọi thứ phía sau. */
export const rippleTrim = (t: TimelineData, id: string, mode: 'left' | 'right', d: number, src: Sources) => {
	const clip = allItems(t).find((i) => i.id === id)!;
	const end = clip.start + clip.duration;
	if (mode === 'right' && d < 0) return removeTime(t, r3(end + d), end);
	if (mode === 'left' && d > 0) return removeTime(t, clip.start, r3(clip.start + d));
	const len = Math.abs(d);
	const at = mode === 'right' ? end : clip.start;
	const last = endOf(t);
	const grow = (i: TimelineItem): TimelineItem => {
		if (i.id === id) return mode === 'right' ? applyDrag(i, 'right', len) : shift(applyDrag(i, 'left', -len), len);
		if (i.start >= at - EPS) return shift(i, len);
		// thứ phủ đến hết video (nhạc nền) thì dài thêm, trong mức file gốc cho phép
		if (i.start + i.duration > at + EPS && i.start + i.duration >= last - 0.05) return applyDrag(i, 'right', clampDelta([i], 'right', len, src));
		return i;
	};
	return {timeline: {...t, tracks: t.tracks.map((tr) => ({...tr, items: tr.items.map(grow)}))}, dropped: [] as TimelineItem[]};
};

/** Xoá các mục; clip chính thì bỏ luôn khoảng thời gian của nó. */
export const rippleDelete = (t: TimelineData, ids: Set<string>) => {
	const clips = (mainTrack(t)?.items ?? []).filter((i) => ids.has(i.id)).sort((x, y) => y.start - x.start);
	let timeline = t;
	const dropped: TimelineItem[] = [];
	for (const c of clips) {
		const r = removeTime(timeline, c.start, c.start + c.duration);
		timeline = r.timeline;
		dropped.push(...r.dropped);
	}
	return {timeline: removeItems(timeline, ids), dropped: dropped.filter((i) => !ids.has(i.id))};
};

/** Tách đôi các mục đang nằm dưới vạch thời gian. Trả về id các nửa sau; rỗng = không có gì để tách. */
export const splitAt = (t: TimelineData, ids: Set<string>, at: number): {timeline: TimelineData; created: string[]} => {
	const used = new Set(allItems(t).map((i) => i.id));
	const created: string[] = [];
	const halves = (i: TimelineItem): TimelineItem[] => {
		const end = i.start + i.duration;
		if (!ids.has(i.id) || at - i.start < MIN_SEC || end - at < MIN_SEC || !canSplit(i)) return [i];
		let a = applyDrag(i, 'right', at - end);
		let b = applyDrag(i, 'left', at - i.start);
		if (isCaption(i)) {
			const cut = at - i.start;
			const first = words(i).filter((w) => (w.s + w.e) / 2 < cut);
			const rest = words(b).slice(first.length).map((w) => ({...w, s: Math.max(0, w.s)}));
			if (!first.length || !rest.length) return [i];
			a = {...a, props: {...a.props, words: first.map((w) => ({...w, e: Math.min(w.e, r3(cut))}))}};
			b = {...b, props: {...b.props, words: rest}};
		}
		let n = 2;
		while (used.has(`${i.id}_${n}`)) n++;
		const id = `${i.id}_${n}`;
		used.add(id);
		created.push(id);
		// chỗ tách phải liền mạch: chỉ giữ hiệu ứng vào ở nửa đầu, hiệu ứng ra ở nửa sau
		const {animation_out: _o, fade_out: _f, ...left} = a;
		const {animation_in: _i, fade_in: _g, transition: _t, ...right} = b;
		return [left, {...right, id}];
	};
	return {timeline: {...t, tracks: t.tracks.map((tr) => ({...tr, items: tr.items.flatMap(halves)}))}, created};
};
// ---- Thêm, dán, chuyển hàng

const overlaps = (a: TimelineItem, b: TimelineItem) => a.start < b.start + b.duration - EPS && b.start < a.start + a.duration - EPS;
const free = (tr: Track, item: TimelineItem) => !tr.items.some((i) => overlaps(i, item));
const fresh = (used: Set<string>, base: string) => {
	const stem = base.replace(/_\d+$/, '');
	let n = 2;
	let id = used.has(base) ? '' : base;
	while (!id) id = used.has(`${stem}_${n}`) ? (n++, '') : `${stem}_${n}`;
	used.add(id);
	return id;
};

/** Hàng nào nhận được mục nào: tiếng ở hàng tiếng, chữ không vào hàng video chính. */
export const accepts = (t: TimelineData, tr: Track, i: TimelineItem) =>
	(tr.kind === 'audio') === (i.type === 'audio') && !(tr === mainTrack(t) && (i.type === 'text' || i.type === 'component'));

/** Thêm một hàng trống. Lớp phủ nằm dưới chữ, chữ nằm trên cùng. */
export const addTrack = (t: TimelineData, kind: Track['kind'], base: string): {timeline: TimelineData; id: string} => {
	const id = fresh(new Set(t.tracks.map((tr) => tr.id)), base);
	const at = t.tracks.findIndex((tr) => tr.kind === 'audio' || (kind === 'overlay' && tr.kind === 'text'));
	const pos = kind === 'audio' || at < 0 ? t.tracks.length : at;
	return {timeline: {...t, tracks: [...t.tracks.slice(0, pos), {id, kind, items: []}, ...t.tracks.slice(pos)]}, id};
};

/** Chuyển mục sang hàng khác, giữ nguyên thời gian. */
export const moveToTrack = (t: TimelineData, ids: Set<string>, track: string): TimelineData => {
	const moving = allItems(t).filter((i) => ids.has(i.id));
	return {...t, tracks: t.tracks.map((tr) => {
		if (tr.id === track) return {...tr, items: [...tr.items.filter((i) => !ids.has(i.id)), ...moving]};
		return tr.items.some((i) => ids.has(i.id)) ? {...tr, items: tr.items.filter((i) => !ids.has(i.id))} : tr;
	})};
};

/** Đặt mục mới vào hàng `prefer` nếu còn chỗ trống, không thì hàng cùng loại, không nữa thì tạo hàng mới. */
export const place = (t: TimelineData, item: TimelineItem, kind: Track['kind'], prefer: string): {timeline: TimelineData; id: string} => {
	const id = fresh(new Set(allItems(t).map((i) => i.id)), item.id);
	const next = {...item, id, start: r3(Math.max(0, item.start)), duration: r3(item.duration)};
	const ok = (tr: Track) => accepts(t, tr, next) && free(tr, next) && !tr.hidden && !tr.muted;
	const same = (tr: Track) => tr.kind === kind && tr !== mainTrack(t) && !tr.items.some(isCaption) && !tr.items.some((i) => i.duck);
	let track = t.tracks.find((tr) => tr.id === prefer && ok(tr))?.id ?? t.tracks.find((tr) => same(tr) && ok(tr))?.id;
	let timeline = t;
	if (!track) ({timeline, id: track} = addTrack(t, kind, prefer));
	return {timeline: {...timeline, tracks: timeline.tracks.map((tr) => (tr.id === track ? {...tr, items: [...tr.items, next]} : tr))}, id};
};

/** Chèn clip vào hàng video chính, ở chỗ nối gần `at` nhất, rồi đẩy mọi thứ phía sau ra. */
export const insertMain = (t: TimelineData, item: TimelineItem, at: number, src: Sources): {timeline: TimelineData; id: string} => {
	const main = mainTrack(t);
	if (!main) return place(t, {...item, start: 0}, 'video', 'main');
	const cuts = [...new Set([0, ...main.items.flatMap((i) => [i.start, i.start + i.duration])])]
		.filter((c) => !main.items.some((i) => i.start < c - EPS && i.start + i.duration > c + EPS));
	const cut = cuts.reduce((a, b) => (Math.abs(b - at) < Math.abs(a - at) ? b : a));
	const mainEnd = Math.max(0, ...main.items.map((i) => i.start + i.duration));
	const last = allItems(t).length ? endOf(t) : 0;
	const id = fresh(new Set(allItems(t).map((i) => i.id)), item.id);
	const next = {...item, id, start: r3(cut), duration: r3(item.duration)};
	const push = (i: TimelineItem): TimelineItem => {
		if (cut < mainEnd - EPS && i.start >= cut - EPS && !i.duck) return shift(i, next.duration);
		const end = i.start + i.duration;
		if (i.type === 'audio' && end >= last - 0.05 && (i.duck ? end > cut - EPS : end > cut + EPS)) return applyDrag(i, 'right', clampDelta([i], 'right', next.duration, src));
		return i;
	};
	return {id, timeline: {...t, tracks: t.tracks.map((tr) => {
		const items = tr.items.map(push);
		return {...tr, items: tr === main ? [...items, next].sort((a, b) => a.start - b.start) : items};
	})}};
};

export type Clip = {track: string; kind: Track['kind']; main: boolean; item: TimelineItem};
export const copyItems = (t: TimelineData, ids: Set<string>): Clip[] =>
	t.tracks.flatMap((tr) => tr.items.filter((i) => ids.has(i.id)).map((item) => ({track: tr.id, kind: tr.kind, main: tr === mainTrack(t), item})));

/** Dán ở vạch thời gian, giữ khoảng cách giữa các mục. Một clip chính khi đang bật tự dồn thì chèn vào hàng chính. */
export const pasteItems = (t: TimelineData, clips: Clip[], at: number, ripple: boolean, src: Sources): {timeline: TimelineData; created: string[]} => {
	if (clips.length === 1 && clips[0].main && ripple) {
		const r = insertMain(t, clips[0].item, at, src);
		return {timeline: r.timeline, created: [r.id]};
	}
	const from = Math.min(...clips.map((c) => c.item.start));
	const created: string[] = [];
	let timeline = t;
	for (const c of clips) {
		const kind = c.main ? 'overlay' : c.kind;
		const r = place(timeline, {...c.item, start: at + c.item.start - from}, kind, c.track);
		timeline = r.timeline;
		created.push(r.id);
	}
	return {timeline, created};
};

/** Đổi tốc độ, giữ nguyên phần hình được dùng. Clip chính khi tự dồn: chữ và tiếng trong clip dời theo đúng lúc nói. */
export const setSpeed = (t: TimelineData, id: string, rate: number, ripple: boolean, src: Sources): TimelineData => {
	const clip = allItems(t).find((i) => i.id === id)!;
	const f = (clip.playback_rate ?? 1) / rate;
	const keys = (i: TimelineItem): TimelineItem => (i.keyframes?.length ? {...i, keyframes: i.keyframes.map((k) => ({...k, t: r3(k.t * f)}))} : i);
	const speed = (i: TimelineItem) => ({...keys(i), playback_rate: rate === 1 ? undefined : rate, duration: r3(i.duration * f)});
	if (!ripple || !isMain(t, id)) return mapItems(t, new Set([id]), speed);
	const a = clip.start;
	const b = a + clip.duration;
	const delta = r3(clip.duration * f) - clip.duration;
	const last = endOf(t);
	const origin = (i: TimelineItem) => i.start - (i.trim_start ?? 0) / (i.playback_rate ?? 1);
	const fit = (i: TimelineItem): TimelineItem => {
		if (i.id === id) return speed(i);
		if (i.start >= b - EPS) return shift(i, delta);
		const end = i.start + i.duration;
		if (i.start < a - EPS || i.duck) return i.duck && end >= last - 0.05 ? applyDrag(i, 'right', clampDelta([i], 'right', delta, src)) : i;
		const moved = shift(i, (i.start - a) * (f - 1));
		// bản sao của chính clip này (chủ thể đã tách nằm trên chữ) phải chạy cùng tốc độ
		if (i.type === 'video' && i.src === clip.src && (i.playback_rate ?? 1) === (clip.playback_rate ?? 1) && Math.abs(origin(i) - origin(clip)) < 0.02) return speed(moved);
		if (isCaption(i)) return {...moved, duration: r3(i.duration * f), props: {...i.props, words: words(i).map((w) => ({...w, s: r3(w.s * f), e: r3(w.e * f)}))}};
		// hình và chữ hiện trong đúng đoạn cũ của clip; tiếng động giữ nguyên độ dài
		return i.type === 'audio' ? moved : applyDrag(keys(moved), 'right', clampDelta([moved], 'right', i.duration * (f - 1), src));
	};
	return {...t, tracks: t.tracks.map((tr) => ({...tr, items: tr.items.map(fit)}))};
};

// ---- Vị trí trên khung hình

/** Khung đang chiếm trên hình. Chữ thường không đặt vị trí riêng thì nằm trong lề có sẵn. */
export const boxOf = (i: TimelineItem): Box => i.box ?? (i.type === 'text' ? {x: 0.06, y: 0.12, w: 0.88, h: 0.76} : {x: 0, y: 0, w: 1, h: 1});
/** Chữ theo đường có toạ độ tính trên toàn khung nên không kéo được. */
export const canPlace = (i: TimelineItem) => i.type !== 'audio' && i.component !== 'AlongLine';
const within = (n: number, lo: number, hi: number) => Math.round(Math.max(lo, Math.min(hi, n)) * 10000) / 10000;

/** dx, dy trả về: độ dời thật sau khi hút vào giữa. */
export const moveBox = (b: Box, dx: number, dy: number): {box: Box; dx: number; dy: number; snapX: boolean; snapY: boolean} => {
	const snap = (pos: number, size: number) => Math.abs(pos + size / 2 - 0.5) < 0.012;
	const [x, y] = [b.x + dx, b.y + dy];
	const [snapX, snapY] = [snap(x, b.w), snap(y, b.h)];
	const to = {x: snapX ? 0.5 - b.w / 2 : x, y: snapY ? 0.5 - b.h / 2 : y};
	return {box: {...b, x: within(to.x, -1, 2), y: within(to.y, -1, 2)}, dx: to.x - b.x, dy: to.y - b.y, snapX, snapY};
};
/** Phóng quanh tâm, giữ tỉ lệ. */
export const scaleBox = (b: Box, k: number): Box => {
	const f = Math.max(0.02 / Math.min(b.w, b.h), Math.min(3 / Math.max(b.w, b.h), k));
	return {x: within(b.x + (b.w * (1 - f)) / 2, -1, 2), y: within(b.y + (b.h * (1 - f)) / 2, -1, 2), w: within(b.w * f, 0.001, 3), h: within(b.h * f, 0.001, 3)};
};

// ---- Mốc chuyển động

/** Khung đang thấy trên hình ở giây `t` trong mục, đã tính mốc chuyển động. */
export const shownBox = (i: TimelineItem, t: number): Box & {rotate: number} => {
	const b = boxOf(i);
	const p = samplePose(i.keyframes, t);
	return {x: b.x + p.x + (b.w * (1 - p.scale)) / 2, y: b.y + p.y + (b.h * (1 - p.scale)) / 2, w: b.w * p.scale, h: b.h * p.scale, rotate: (i.rotation ?? 0) + p.rotate};
};
/** Phụ đề sinh hàng loạt nên không đặt mốc riêng. */
export const canKey = (i: TimelineItem) => !isCaption(i);
export const keyAt = (i: TimelineItem, t: number, fps: number): Keyframe | undefined => i.keyframes?.find((k) => Math.abs(k.t - t) < 0.6 / fps);

/** Đặt mốc ở giây `t` (có sẵn thì sửa). Mốc ghi đủ mọi thuộc tính để dễ hiểu khi sửa: đổi một mốc không kéo theo mốc khác. */
export const putKey = (i: TimelineItem, t: number, fps: number, patch: Partial<Keyframe> = {}): TimelineItem => {
	const full = (k: number): Pose => {
		const {volume, ...picture} = samplePose(i.keyframes, k);
		return (i.type === 'audio' ? {volume} : i.type === 'video' ? {...picture, volume} : picture) as Pose;
	};
	const round = (k: Keyframe) => Object.fromEntries(Object.entries(k).map(([n, v]) => [n, typeof v === 'number' ? Math.round(v * 10000) / 10000 : v])) as Keyframe;
	const here = keyAt(i, t, fps);
	const rest = (i.keyframes ?? []).filter((k) => k !== here).map((k) => round({...full(k.t), t: k.t, ease: k.ease ?? 'smooth'}));
	const key = round({...full(here?.t ?? t), ease: here?.ease ?? 'smooth', ...patch, t: here?.t ?? r3(t)});
	return {...i, keyframes: [...rest, key].sort((a, b) => a.t - b.t)};
};
export const dropKey = (i: TimelineItem, key: Keyframe): TimelineItem => {
	const {keyframes, ...rest} = i;
	const left = (keyframes ?? []).filter((k) => k.t !== key.t);
	return left.length ? {...rest, keyframes: left} : rest;
};

/** Chữ động chạy lại từ đầu ở mỗi mục, tách ra sẽ hiện hai lần. */
export const canSplit = (i: TimelineItem) => i.type !== 'component' || isCaption(i);

/** Sửa chữ phụ đề. Cùng số từ thì giữ mốc từng từ, khác số từ thì chia đều lại trong khoảng đang nói. */
export const retext = (old: Word[], text: string): Word[] => {
	const parts = text.split(/\s+/).filter(Boolean);
	const same = old.flatMap((w) => w.t.split(/\s+/)).length === parts.length;
	if (same) {
		let n = 0;
		return old.map((w) => ({...w, t: parts.slice(n, (n += w.t.split(/\s+/).length)).join(' ')}));
	}
	const from = old[0]?.s ?? 0;
	const step = ((old[old.length - 1]?.e ?? 1) - from) / parts.length;
	return parts.map((t, i) => ({t, s: r3(from + i * step), e: r3(from + (i + 1) * step)}));
};

// ---- số liệu của biểu đồ: mỗi dòng "Tên: số", viết số kiểu Việt (1.000.000 và 2,5)

export const dataText = (labels: string[], values: number[]) => labels.map((l, i) => `${l}: ${String(values[i] ?? 0).replace('.', ',')}`).join('\n');

/** null = có dòng chưa gõ xong hoặc số sai, chưa nên lưu. */
export const parseData = (text: string): {labels: string[]; values: number[]} | null => {
	const labels: string[] = [];
	const values: number[] = [];
	for (const row of text.split('\n').filter((r) => r.trim())) {
		const m = /^(.*\S)\s*:\s*(-?[\d.,]+)\s*$/.exec(row);
		if (!m) return null;
		const vi = /^-?\d{1,3}(\.\d{3})+(,\d+)?$/.test(m[2]) ? m[2].replace(/\./g, '') : m[2]; // dấu chấm ngăn hàng nghìn
		const v = Number(vi.replace(',', '.'));
		if (!Number.isFinite(v)) return null;
		labels.push(m[1].trim());
		values.push(v);
	}
	return labels.length ? {labels, values} : null;
};

// Các trường xem trước được ngay; trường khác (LUT, tách nền, lọc ồn, font) phải chờ máy chủ chuẩn bị file.
const LIVE = ['start', 'duration', 'text', 'volume', 'opacity', 'box', 'fit', 'blend', 'animation_in', 'animation_out',
	'fade_in', 'fade_out', 'mask_gradient', 'rotation', 'flip_h', 'flip_v', 'crop', 'keyframes', 'transition', 'grade'] as const;

/** Ghép bản đang sửa với bản máy chủ đã chuẩn bị để hình xem trước đổi ngay, không chờ lưu. */
export const preview = (raw: TimelineData, staged: TimelineData): TimelineData => {
	const ready = new Map(allItems(staged).map((i) => [i.id, i]));
	// clip thường: file đã chuẩn bị là cả file gốc, nên cắt/tách xem được ngay mà không chờ máy chủ
	const plain = (i: TimelineItem) => !i.lut && !i.chroma_key && !i.matte;
	const file = (i: TimelineItem) => `${i.src}|${i.denoise ?? ''}`;
	const twins = new Map(allItems(raw).filter((i) => i.src && plain(i) && ready.has(i.id)).map((i) => [file(i), ready.get(i.id)!]));
	return {
		...raw,
		tracks: raw.tracks.map((tr) => ({
			...tr,
			items: tr.items.flatMap((i) => {
				const s = ready.get(i.id) ?? (!i.src ? i : plain(i) ? twins.get(file(i)) : undefined); // chữ mới thêm hiện ngay
				if (!s) return [];
				const out = {...s, id: i.id} as Record<string, unknown>;
				if (isMedia(i) && plain(i)) Object.assign(out, {trim_start: i.trim_start ?? 0, playback_rate: i.playback_rate ?? 1});
				for (const k of LIVE) {
					if (i[k] === undefined) delete out[k];
					else out[k] = i[k];
				}
				for (const k of ['style', 'props'] as const) {
					const {font_file: _, ...rest} = (i[k] ?? {}) as Record<string, unknown>;
					const ready = Object.entries((s[k] ?? {}) as Record<string, unknown>).filter(([key]) => key === 'font_family' || key.endsWith('_font')); // font đã nạp
					out[k] = {...rest, ...Object.fromEntries(ready)};
				}
				return [out as TimelineItem];
			}),
		})),
	};
};

export const clock = (sec: number) => {
	const s = Math.max(0, sec);
	return `${Math.floor(s / 60)}:${(s % 60).toFixed(2).padStart(5, '0')}`;
};
