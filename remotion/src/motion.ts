// Mốc chuyển động và chuyển cảnh: hàm thuần, dùng chung cho render, xem trước và trình chỉnh sửa.
import type {Keyframe, TimelineItem, Transition} from './types';

export const KEY_BASE = {x: 0, y: 0, scale: 1, rotate: 0, opacity: 1, volume: 1};
export type KeyProp = keyof typeof KEY_BASE;
export type Pose = typeof KEY_BASE;

/** Giá trị của một thuộc tính ở giây `t` trong item. Trước mốc đầu và sau mốc cuối thì giữ nguyên giá trị mốc đó. */
export const sampleKey = (keys: Keyframe[] | null | undefined, prop: KeyProp, t: number): number => {
	const own = (keys ?? []).filter((k) => k[prop] != null).sort((a, b) => a.t - b.t);
	if (!own.length) return KEY_BASE[prop];
	const n = own.findIndex((k) => k.t > t);
	if (n === 0) return own[0][prop]!;
	if (n < 0) return own[own.length - 1][prop]!;
	const [a, b] = [own[n - 1], own[n]];
	const p = (t - a.t) / (b.t - a.t);
	return a[prop]! + (b[prop]! - a[prop]!) * (b.ease === 'linear' ? p : b.ease === 'out' ? 1 - (1 - p) ** 3 : p * p * (3 - 2 * p));
};
export const samplePose = (keys: Keyframe[] | null | undefined, t: number): Pose => ({
	x: sampleKey(keys, 'x', t), y: sampleKey(keys, 'y', t), scale: sampleKey(keys, 'scale', t),
	rotate: sampleKey(keys, 'rotate', t), opacity: sampleKey(keys, 'opacity', t), volume: sampleKey(keys, 'volume', t),
});

export type Pass = {type: Transition['type']; at: number; duration: number; x?: number; y?: number}; // at: giây trong item
/** enter: chuyển cảnh lúc vào. exit: chuyển cảnh của clip sau. tail: số giây hình phải chạy tiếp sau khi hết clip. */
export type Planned = {item: TimelineItem; enter?: Pass; exit?: Pass; tail: number};

const GAP = 0.05; // hở ít hơn mức này vẫn coi là liền nhau
const visual = (i: TimelineItem) => i.type === 'video' || i.type === 'image' || i.type === 'color' || i.type === 'component';

/** Clip liền trước trên cùng hàng, để chuyển cảnh từ nó sang. (Python có bản tương ứng: render.transition_tails) */
export const before = (items: TimelineItem[], b: TimelineItem): TimelineItem | undefined =>
	visual(b)
		? items.filter((a) => a !== b && visual(a) && a.start < b.start && a.start + a.duration >= b.start - GAP).sort((x, y) => y.start - x.start)[0]
		: undefined;

export const planTransitions = (items: TimelineItem[]): Planned[] => {
	const plan = new Map(items.map((item) => [item, {item, tail: 0} as Planned]));
	let any = false;
	for (const b of items) {
		const a = b.transition ? before(items, b) : undefined;
		if (!a || !b.transition) continue;
		any = true;
		const {type = 'dissolve', x, y} = b.transition;
		const duration = Math.min(b.transition.duration ?? 0.5, b.duration);
		plan.get(b)!.enter = {type, at: 0, duration, x, y};
		const pa = plan.get(a)!;
		pa.exit = {type, at: b.start - a.start, duration, x, y};
		pa.tail = Math.max(0, b.start + duration - a.start - a.duration);
	}
	const out = [...plan.values()];
	return any ? out.sort((x, y) => x.item.start - y.item.start) : out; // clip sau phải nằm trên clip trước
};

type Look = {opacity?: number; transform?: string; transformOrigin?: string; clipPath?: string};
const PUSH: Record<string, [number, number]> = {'push-left': [1, 0], 'push-right': [-1, 0], 'push-up': [0, 1], 'push-down': [0, -1]};
const smooth = (p: number) => p * p * (3 - 2 * p);
// Vào êm, giữa nhanh, ra êm: hợp với chuyển động lớn 0,7–1 giây
const sweep = (p: number) => (p < 0.5 ? 8 * p ** 4 : 1 - (2 - 2 * p) ** 4 / 2);
const STRIPS = 9;
/** Các dải đứng buông xuống lần lượt từ trái sang phải. */
const strips = (p: number) => {
	const drop = (i: number) => sweep(Math.max(0, Math.min(1, p * 1.7 - (i / (STRIPS - 1)) * 0.7))) * 100;
	const edge = Array.from({length: STRIPS}, (_, i) => `${(i / STRIPS) * 100}% ${drop(i)}%, ${((i + 1) / STRIPS) * 100}% ${drop(i)}%`);
	return `polygon(0% 0%, ${edge.join(', ')}, 100% 0%)`;
};
// Ba chuyển cảnh dưới đây viết lại theo Cinetic (VelocityCut, FrameCollapse, PixelStair), MIT, xem remotion/LICENSE.cinetic.
type Size = {width: number; height: number};
const mix = (p: number, a: number, b: number) => a + (b - a) * p;
const VELOCITY_CUT = 0.45; // cắt ở khung nhanh nhất
/** Dịch sang ngang `x` (phần khung), phóng vừa đủ để không hở mép. */
const drift = (x: number): Look => ({transform: `translateX(${x * 100}%) scale(${1 + 2 * Math.abs(x)})`});
const COLLAPSE_CUT = 0.92; // cắt sang cảnh mới trước khi hết hẳn, để làm tròn khung không hở một khung đen
const SIDES = [0.28, 0.47, 0.58, 0.66, 0.7, 0.74, 0.76, 0.79, 0.8]; // hai bên khép trước
const ENDS = [0, 0, 0.035, 0.19, 0.32, 0.39, 0.46, 0.49, 0.54]; // trên dưới khép sau hai nhịp
/** Cả khung thu lại thành ô vuông giữa nền; hình bên trong thu ít hơn nên vẫn đọc được. */
const collapse = (p: number, {width, height}: Size): Look => {
	const k = Math.min(1, p / COLLAPSE_CUT) * 30;
	const at = (keys: number[]) => (k < 8 ? mix(k % 1, keys[Math.floor(k)], keys[Math.floor(k) + 1]) : mix((k - 8) / 22, keys[8], 1));
	const side = 0.43 * Math.min(width, height);
	const [w, h] = [mix(at(SIDES), 1, side / width), mix(at(ENDS), 1, side / height)];
	const s = Math.max(w, h) ** 0.45;
	return {clipPath: `inset(${50 * (1 - h / s)}% ${50 * (1 - w / s)}%)`, transform: `scale(${s})`};
};
const noise = (n: number) => Math.abs(Math.sin(n * 12.9898) * 43758.5453) % 1;
const STAIR: [number, number][] = [[0, 0], [0.25, 0.12], [0.35, 0.42], [0.5, 0.68], [0.7, 0.88], [1, 1]]; // [thời gian, phần đã phủ]
/** Cảnh mới tràn từ góc trên trái bằng các ô vuông lớn, mép lởm chởm, nhảy 13 nấc. */
const stair = (p: number, {width, height}: Size) => {
	const t = (Math.floor(p * 13) + 1) / 13;
	const n = Math.max(1, STAIR.findIndex((s) => t <= s[0]));
	const [[t0, v0], [t1, v1]] = [STAIR[n - 1], STAIR[n]];
	const front = mix(mix((t - t0) / (t1 - t0), v0, v1), -0.17, 1.17);
	const c = Math.max(width, height) / 32;
	const [cols, rows] = [Math.ceil(width / c), Math.ceil(height / c)];
	let d = '';
	for (let j = 0; j < rows; j++) {
		for (let i = 0; i < cols; i++) {
			const v = (j / rows - i / cols) * 3; // vị trí dọc theo mép
			const rag = 0.11 * (0.65 * Math.sin(v * 4.1 + 8.5) + 0.35 * Math.sin(v * 9.7 + 15.5)) + 0.03 * (noise(i * 7.31 + j * 19.7) - 0.5);
			if ((i + 0.5) / cols / 2 + (j + 0.5) / rows / 2 + rag < front) d += `M${i * c} ${j * c}h${c + 0.5}v${c + 0.5}h${-c - 0.5}Z`;
		}
	}
	return d ? `path('${d}')` : 'inset(100%)';
};
const RAYS = 26;
/** Các vạch mảnh toả ra từ giữa khung ở tiến độ `p`, trả về đường SVG và độ mờ. */
export const rays = (p: number, {width, height}: Size) => {
	const unit = Math.min(width, height);
	const out = 1 - (1 - p) ** 2;
	const d = Array.from({length: RAYS}, (_, i) => {
		const angle = ((i + 0.7 * noise(i + 1)) / RAYS) * 2 * Math.PI;
		const from = 0.2 + 0.22 * noise(i * 3.7 + 2) + 0.42 * out;
		const to = from + (0.07 + 0.1 * noise(i * 5.3 + 3)) * Math.sin(Math.PI * p);
		const at = (r: number) => `${(width / 2 + Math.cos(angle) * r * unit).toFixed(1)} ${(height / 2 + Math.sin(angle) * r * unit).toFixed(1)}`;
		return `M${at(from)}L${at(to)}`;
	}).join('');
	return {d, opacity: 0.65 * Math.sin(Math.PI * p), width: unit / 360};
};
const spot = ({x = 0.5, y = 0.5}: Pass) => `${x * 100}% ${y * 100}%`;
const DEEP = 'perspective(2200px)';
// Xoay khối: hai mặt dính nhau ở một cạnh, cạnh đó luôn nằm sát màn hình nên không hở. k = 0 phẳng, 1 khuất hẳn.
const CUBE: Record<string, {out: (k: number) => Look; in: (k: number) => Look}> = {
	'cube-left': {
		out: (k) => ({transformOrigin: '100% 50%', transform: `translateX(${-k * 100}%) ${DEEP} rotateY(${-k * 90}deg)`}),
		in: (k) => ({transformOrigin: '0% 50%', transform: `translateX(${k * 100}%) ${DEEP} rotateY(${k * 90}deg)`}),
	},
	'cube-up': {
		out: (k) => ({transformOrigin: '50% 100%', transform: `translateY(${-k * 100}%) ${DEEP} rotateX(${k * 90}deg)`}),
		in: (k) => ({transformOrigin: '50% 0%', transform: `translateY(${k * 100}%) ${DEEP} rotateX(${-k * 90}deg)`}),
	},
};

/** Hình dạng của clip ở giây `t` khi đang chuyển cảnh. `size` là cỡ khung (px). */
export const transitionLook = ({enter, exit}: Pick<Planned, 'enter' | 'exit'>, t: number, size: Size = {width: 1080, height: 1920}): Look => {
	const progress = (p: Pass) => Math.max(0, Math.min(1, (t - p.at) / p.duration));
	if (enter && t < enter.duration) {
		const p = progress(enter);
		const push = PUSH[enter.type];
		if (push) return {transform: `translate(${push[0] * (1 - smooth(p)) * 100}%, ${push[1] * (1 - smooth(p)) * 100}%)`};
		if (enter.type === 'wipe') return {clipPath: `inset(0 ${(1 - smooth(p)) * 100}% 0 0)`};
		if (enter.type === 'close') { // khép từ mép trên và mép dưới vào giữa: chừa một khe hẹp dần cho thấy clip trước
			const [a, b] = [smooth(p) * 50, 100 - smooth(p) * 50];
			return {clipPath: `polygon(evenodd, 0% 0%, 100% 0%, 100% 100%, 0% 100%, 0% 0%, 0% ${a}%, 100% ${a}%, 100% ${b}%, 0% ${b}%, 0% ${a}%)`};
		}
		if (CUBE[enter.type]) return CUBE[enter.type].in(1 - smooth(p));
		if (enter.type === 'flip') return p < 0.5 ? {opacity: 0} : {transform: `${DEEP} rotateY(${-180 * (1 - smooth(p))}deg)`};
		if (enter.type === 'strips') return {clipPath: strips(p), transform: `translateY(${(1 - sweep(p)) * -6}%)`};
		if (enter.type === 'glide-up') return {transform: `translateY(${(1 - sweep(p)) * 100}%)`};
		if (enter.type === 'velocity') return p < VELOCITY_CUT ? {opacity: 0} : drift(0.08 * (1 - (p - VELOCITY_CUT) / (1 - VELOCITY_CUT)) ** 4);
		if (enter.type === 'collapse') return p < COLLAPSE_CUT ? {opacity: 0} : {};
		if (enter.type === 'rays') return {opacity: smooth(Math.max(0, (p - 0.45) / 0.55)), transform: `scale(${1.05 - 0.05 * sweep(p)})`};
		if (enter.type === 'pixels') return {clipPath: stair(p, size)};
		if (enter.type === 'portal') { // cảnh mới mở ra từ điểm (x, y) khi cảnh cũ đã lao tới gần
			const k = sweep(Math.max(0, (p - 0.25) / 0.75));
			return {clipPath: `circle(${k * 125}% at ${spot(enter)})`, transformOrigin: spot(enter), transform: `scale(${0.55 + 0.45 * k})`};
		}
		if (enter.type === 'circle') return {clipPath: `circle(${smooth(p) * 72}% at 50% 50%)`};
		if (enter.type === 'fade-black') return {opacity: Math.max(0, p * 2 - 1)};
		if (enter.type === 'zoom') return {opacity: smooth(p), transform: `scale(${1.4 - 0.4 * smooth(p)})`};
		return {opacity: p};
	}
	if (exit && t >= exit.at) {
		const p = progress(exit);
		const push = PUSH[exit.type];
		if (push) return {transform: `translate(${-push[0] * smooth(p) * 100}%, ${-push[1] * smooth(p) * 100}%)`};
		if (CUBE[exit.type]) return CUBE[exit.type].out(smooth(p));
		if (exit.type === 'flip') return p < 0.5 ? {transform: `${DEEP} rotateY(${180 * smooth(p)}deg)`} : {opacity: 0};
		if (exit.type === 'strips') return {transform: `translateY(${sweep(p) * 10}%)`};
		if (exit.type === 'glide-up') return {transform: `translateY(${sweep(p) * -30}%) scale(${1 - 0.08 * sweep(p)})`, opacity: 1 - 0.6 * sweep(p)};
		if (exit.type === 'velocity') return drift(-0.1 * (2 ** (5 * Math.min(1, p / VELOCITY_CUT)) - 1) / 31);
		if (exit.type === 'rays') return {opacity: 1 - smooth(Math.min(1, p / 0.55)), transform: `scale(${1 + 0.06 * smooth(Math.min(1, p / 0.55))})`};
		if (exit.type === 'collapse') return collapse(p, size);
		if (exit.type === 'portal') return {transformOrigin: spot(exit), transform: `scale(${1 + 5 * sweep(p)})`};
		if (exit.type === 'fade-black') return {opacity: Math.max(0, 1 - p * 2)};
		if (exit.type === 'zoom') return {transform: `scale(${1 + 0.6 * smooth(p)})`};
	}
	return {};
};
