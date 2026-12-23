// Dữ liệu và các phép sửa timeline (hàm thuần, không đụng giao diện).
import type {FontRef, TimelineData, TimelineItem, Track} from '../src/types';

export type Access = {
	editable: boolean;
	mine: boolean;
	timeline_done: boolean;
	holder: string | null;
	holder_seen: string | null;
	holder_active: boolean;
};
export type Sources = Record<string, {name: string; duration: number | null}>;
export type Staged = {timeline: TimelineData; fonts: FontRef[]};
export type OpenJob = {
	id: string;
	title: string;
	rev: string;
	timeline: TimelineData;
	staged: Staged;
	sources: Sources;
	access: Access;
};
export type JobRow = {id: string; title: string; pipeline: string; step: string; holder: string | null; has_timeline: boolean};
export type HistoryRow = {version: number; at: string; agent: string; label: string; changes: string[]};
export type Word = {t: string; s: number; e: number};
export type Manifest = Record<string, {props: Record<string, {type: string; description?: string}>}>;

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
	// mốc từ tính từ đầu item: dời ngược lại để chữ vẫn khớp giọng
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
		const {animation_in: _i, fade_in: _g, ...right} = b;
		return [left, {...right, id}];
	};
	return {timeline: {...t, tracks: t.tracks.map((tr) => ({...tr, items: tr.items.flatMap(halves)}))}, created};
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

// Các trường xem trước được ngay; trường khác (LUT, tách nền, lọc ồn, font) phải chờ máy chủ chuẩn bị file.
const LIVE = ['start', 'duration', 'text', 'volume', 'opacity', 'box', 'fit', 'blend', 'animation_in', 'animation_out',
	'fade_in', 'fade_out', 'mask_gradient'] as const;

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
				const s = ready.get(i.id) ?? (i.src && plain(i) ? twins.get(file(i)) : isCaption(i) ? i : undefined);
				if (!s) return [];
				const out = {...s, id: i.id} as Record<string, unknown>;
				if (isMedia(i) && plain(i)) out.trim_start = i.trim_start ?? 0;
				for (const k of LIVE) {
					if (i[k] === undefined) delete out[k];
					else out[k] = i[k];
				}
				for (const k of ['style', 'props'] as const) {
					const {font_file: _, ...rest} = (i[k] ?? {}) as Record<string, unknown>;
					const family = (s[k] as Record<string, unknown> | undefined)?.font_family;
					out[k] = family ? {...rest, font_family: family} : rest;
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
