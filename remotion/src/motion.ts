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

export type Pass = {type: Transition['type']; at: number; duration: number}; // at: giây trong item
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
		const {type = 'dissolve'} = b.transition;
		const duration = Math.min(b.transition.duration ?? 0.5, b.duration);
		plan.get(b)!.enter = {type, at: 0, duration};
		const pa = plan.get(a)!;
		pa.exit = {type, at: b.start - a.start, duration};
		pa.tail = Math.max(0, b.start + duration - a.start - a.duration);
	}
	const out = [...plan.values()];
	return any ? out.sort((x, y) => x.item.start - y.item.start) : out; // clip sau phải nằm trên clip trước
};

type Look = {opacity?: number; transform?: string; transformOrigin?: string; clipPath?: string};
const PUSH: Record<string, [number, number]> = {'push-left': [1, 0], 'push-right': [-1, 0], 'push-up': [0, 1], 'push-down': [0, -1]};
const smooth = (p: number) => p * p * (3 - 2 * p);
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

/** Hình dạng của clip ở giây `t` khi đang chuyển cảnh. */
export const transitionLook = ({enter, exit}: Pick<Planned, 'enter' | 'exit'>, t: number): Look => {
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
		if (exit.type === 'fade-black') return {opacity: Math.max(0, 1 - p * 2)};
		if (exit.type === 'zoom') return {transform: `scale(${1 + 0.6 * smooth(p)})`};
	}
	return {};
};
