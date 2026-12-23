// Cảnh sơ đồ hệ thống 3D: khối có bề dày trên mặt bàn, dây nối, gói dữ liệu chạy, máy quay nghiêng/tiến/lùi, chữ lớn đè lên trên.
// Mọi mốc `at`, `out`, `t`, `start`, `end` tính theo giây trong item. Toạ độ 0..1 theo box của item.
import React from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import {Word, type WordProps} from './KineticWord';
import type {TemplateProps} from './types';

type State = 'ok' | 'hot' | 'warn' | 'off' | 'sleep' | 'dim';
type Node = {
	id: string;
	x: number;
	y: number;
	kind?: 'card' | 'note' | 'panel' | 'emoji';
	emoji?: string;
	label?: string;
	sub?: string;
	color?: string;
	scale?: number;
	at?: number;
	out?: number;
	states?: {t: number; state: State}[];
	moves?: {t: number; x?: number; y?: number; scale?: number}[];
	flips?: {t: number; emoji?: string; label?: string; sub?: string}[];
	rows?: {text: string; at?: number; strike?: number}[];
};
type Link = {from: string; to: string; at?: number; out?: number; bend?: number; dashed?: boolean; color?: string};
type Flow = {path: string[]; start: number; end: number; rate?: number; hop?: number; color?: string; label?: string; emoji?: string};
type Camera = {t: number; len?: number; rx?: number; ry?: number; rz?: number; zoom?: number; x?: number; y?: number};
type Big = WordProps & {x: number; y: number; at: number; out: number};
type Props = {
	nodes: Node[]; links?: Link[]; flows?: Flow[]; camera?: Camera[]; words?: Big[];
	background?: string; board?: string; font_family?: string; word_font?: string;
};

const PAPER = '#F3F6EC';
const INK = '#0C2A24';
const EMOJI = '"Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji"';
const STATE: Record<State, {fill?: string; ink?: string; badge?: string}> = {
	ok: {},
	hot: {fill: '#E5322D', ink: '#FFFFFF', badge: '🔥'},
	warn: {badge: '⏳'},
	off: {fill: '#6F8079', ink: '#1D2B27', badge: '💀'},
	sleep: {fill: '#7F9A90', ink: '#1D2B27', badge: '💤'},
	dim: {fill: '#7F9A90', ink: '#1D2B27'},
};
const MOVE = 0.55;
const EDGE = 6; // số lớp tạo bề dày khối
const STEP = 6;

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const inOut = Easing.inOut(Easing.cubic);
const ramp = (t: number, at: number, len: number, easing: (n: number) => number = Easing.out(Easing.cubic)) =>
	interpolate(t, [at, at + len], [0, 1], {...clamp, easing});
// Hiện/ẩn bằng phóng to thu nhỏ, không dùng opacity: opacity < 1 làm khối 3D bị ép phẳng
const size = (t: number, at = -1, out = Infinity) => ramp(t, at, 0.45, Easing.out(Easing.back(1.8))) * (out === Infinity ? 1 : 1 - ramp(t, out, 0.22, Easing.in(Easing.cubic)));

const place = (n: Node, t: number) => {
	const p = {x: n.x, y: n.y, scale: n.scale ?? 1};
	for (const m of n.moves ?? []) {
		const k = ramp(t, m.t, MOVE, inOut);
		for (const key of ['x', 'y', 'scale'] as const) p[key] += ((m[key] ?? p[key]) - p[key]) * k;
	}
	return p;
};

const shoot = (camera: Camera[], t: number) => {
	const c = {rx: 0, ry: 0, rz: 0, zoom: 1, x: 0.5, y: 0.5};
	for (const m of camera) {
		const k = ramp(t, m.t, m.len ?? 0.9, inOut);
		for (const key of Object.keys(c) as (keyof typeof c)[]) c[key] += ((m[key] ?? c[key]) - c[key]) * k;
	}
	return c;
};

const look = (n: Node, t: number) => {
	const own = n.color ?? PAPER;
	let [fill, ink, state, since] = [own, INK, 'ok' as State, 0];
	for (const s of n.states ?? []) {
		if (t < s.t) break;
		const k = ramp(t, s.t, 0.2);
		fill = interpolateColors(k, [0, 1], [fill, STATE[s.state].fill ?? own]);
		ink = interpolateColors(k, [0, 1], [ink, STATE[s.state].ink ?? INK]);
		[state, since] = [s.state, s.t];
	}
	return {fill, ink, state, since};
};

const fly: React.CSSProperties = {transformStyle: 'preserve-3d'};

export const SystemDiagram: React.FC<TemplateProps<Props>> = ({props}) => {
	const {nodes, links = [], flows = [], camera = [], words = [], background, board, font_family = '"Segoe UI", Arial, sans-serif', word_font} = props;
	const {fps} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const byId = new Map(nodes.map((n) => [n.id, n]));
	const get = (id: string) => {
		const n = byId.get(id);
		if (!n) throw new Error(`SystemDiagram: không có khối "${id}" trong nodes`);
		return n;
	};
	const bendOf = (a: string, b: string) => {
		const l = links.find((k) => (k.from === a && k.to === b) || (k.from === b && k.to === a));
		return l?.bend ? (l.from === a ? l.bend : -l.bend) : 0;
	};
	// Điểm trên dây (cong nếu có bend), toạ độ 0..100
	const curve = (a: string, b: string, bend: number) => {
		const [p, q] = [place(get(a), t), place(get(b), t)];
		const c = {x: (p.x + q.x) / 2 - (q.y - p.y) * bend, y: (p.y + q.y) / 2 + (q.x - p.x) * bend};
		const at = (k: number) => ({
			x: 100 * ((1 - k) ** 2 * p.x + 2 * k * (1 - k) * c.x + k * k * q.x),
			y: 100 * ((1 - k) ** 2 * p.y + 2 * k * (1 - k) * c.y + k * k * q.y),
		});
		return {at, d: `M${p.x * 100} ${p.y * 100}Q${c.x * 100} ${c.y * 100} ${q.x * 100} ${q.y * 100}`};
	};

	// Gói trơn chui dưới khối; gói có nhãn bay trên khối để đọc được
	const packets = flows.flatMap((f, i) => {
		const {rate = 2, hop = 0.6, color = '#FF6B2C', label, emoji} = f;
		const out: React.ReactNode[] = [];
		const life = hop * (f.path.length - 1);
		for (let k = Math.max(0, Math.floor((t - life - f.start) * rate)); f.start + k / rate <= Math.min(t, f.end); k++) {
			const age = (t - f.start - k / rate) / hop;
			const leg = Math.floor(age);
			if (age < 0 || leg >= f.path.length - 1) continue;
			const [a, b] = [f.path[leg], f.path[leg + 1]];
			const p = curve(a, b, bendOf(a, b)).at(age - leg);
			out.push(
				<div key={`${i}-${k}`} style={{position: 'absolute', left: `${p.x}%`, top: `${p.y}%`, transform: `translate(-50%,-50%) translateZ(${label ? EDGE * STEP + 30 : 14}px)`,
					display: 'flex', alignItems: 'center', gap: 10, whiteSpace: 'nowrap', fontSize: 34, color: INK,
					...(label ? {background: color, padding: '4px 18px', borderRadius: 18} : emoji ? {} : {background: color, width: 24, height: 24, borderRadius: 12})}}>
					{emoji ? <span style={{fontFamily: EMOJI, fontSize: label ? 38 : 50, lineHeight: 1}}>{emoji}</span> : null}{label}
				</div>,
			);
		}
		return out;
	});

	const block = (n: Node) => {
		const s = size(t, n.at, n.out);
		if (s <= 0) return null;
		const p = place(n, t);
		const {fill, ink, state, since} = look(n, t);
		let face = {emoji: n.emoji, label: n.label, sub: n.sub};
		let turn = 0;
		for (const f of n.flips ?? []) { // lật thẻ: khuất cạnh ở giữa chừng thì đổi mặt
			const k = interpolate(t, [f.t, f.t + 0.5], [0, 1], {...clamp, easing: inOut});
			if (k > 0 && k < 1) turn = k < 0.5 ? k * 180 : k * 180 - 180;
			if (k >= 0.5) face = {emoji: f.emoji ?? face.emoji, label: f.label ?? face.label, sub: f.sub ?? face.sub};
		}
		const shake = state === 'hot' ? Math.sin(t * 50) * 5 : 0;
		const pos: React.CSSProperties = {
			position: 'absolute', left: `${p.x * 100}%`, top: `${p.y * 100}%`, ...fly,
			transform: `translate(-50%,-50%) translateX(${shake}px) scale3d(${[s, s, s].map((v) => v * p.scale).join(',')}) rotateY(${turn}deg)`,
		};
		if (n.kind === 'emoji') return <div key={n.id} style={{...pos, fontFamily: EMOJI, fontSize: 150, lineHeight: 1}}>{face.emoji}</div>;
		const note = n.kind === 'note';
		const panel = n.kind === 'panel';
		const radius = 18;
		const content = panel ? (
			<div style={{padding: '22px 34px', whiteSpace: 'nowrap'}}>
				<div style={{fontSize: 44, marginBottom: 6}}><span style={{fontFamily: EMOJI}}>{face.emoji}</span> {face.label}</div>
				{(n.rows ?? []).map((r, i) => {
					const cut = r.strike === undefined ? 0 : ramp(t, r.strike, 0.3);
					return (
						<div key={i} style={{position: 'relative', width: 'fit-content', fontSize: 36, lineHeight: 1.5, opacity: ramp(t, r.at ?? -1, 0.25) * (1 - cut * 0.45),
							transform: `translateX(${(1 - ramp(t, r.at ?? -1, 0.35)) * -40}px)`}}>
							{r.text}<span style={{position: 'absolute', left: 0, top: '50%', height: 6, width: `${cut * 100}%`, background: '#E5322D'}} />
						</div>
					);
				})}
			</div>
		) : note ? (
			<div style={{padding: '12px 28px', fontSize: 42, whiteSpace: 'pre', textAlign: 'center', lineHeight: 1.2}}>
				{face.emoji ? <span style={{fontFamily: EMOJI}}>{face.emoji} </span> : null}{face.label}
			</div>
		) : (
			<div style={{width: 250, height: 230, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
				<div style={{fontFamily: EMOJI, fontSize: 104, lineHeight: 1.12, filter: state === 'off' || state === 'sleep' ? 'grayscale(1)' : undefined}}>{face.emoji}</div>
				<div style={{fontSize: 40, lineHeight: 1.1, whiteSpace: 'nowrap'}}>{face.label}</div>
				{face.sub ? <div style={{fontSize: 30, lineHeight: 1.1, whiteSpace: 'nowrap'}}>{face.sub}</div> : null}
			</div>
		);
		const edges = note ? 2 : EDGE;
		const badge = STATE[state].badge;
		return (
			<div key={n.id} style={pos}>
				<div style={{position: 'absolute', inset: -6, borderRadius: radius + 8, background: 'rgba(0,0,0,0.35)', filter: 'blur(14px)', transform: 'translate(10px,16px)'}} />
				{Array.from({length: edges}, (_, k) => (
					<div key={k} style={{position: 'absolute', inset: 0, borderRadius: radius, background: interpolateColors(0.35, [0, 1], [fill, INK]), transform: `translateZ(${k * STEP}px)`}} />
				))}
				<div style={{borderRadius: radius, background: fill, color: ink, transform: `translateZ(${edges * STEP}px)`}}>{content}</div>
				{badge && !note && !panel ? (
					<div style={{position: 'absolute', right: -30, top: -42, fontFamily: EMOJI, fontSize: 84, lineHeight: 1,
						transform: `translateZ(${edges * STEP + 24}px) scale(${ramp(t, since, 0.35, Easing.out(Easing.back(2.5)))}) rotate(${Math.sin(t * 5) * 6}deg)`}}>{badge}</div>
				) : null}
			</div>
		);
	};

	const cam = shoot(camera, t);
	return (
		<div style={{position: 'absolute', inset: 0, overflow: 'hidden', background, fontFamily: font_family, perspective: 2200}}>
			<div style={{position: 'absolute', inset: 0, ...fly, transformOrigin: `${cam.x * 100}% ${cam.y * 100}%`,
				transform: `translate(${(0.5 - cam.x) * 100}%, ${(0.5 - cam.y) * 100}%) scale3d(${cam.zoom},${cam.zoom},${cam.zoom}) rotateX(${cam.rx}deg) rotateY(${cam.ry}deg) rotateZ(${cam.rz}deg)`}}>
				{board ? <div style={{position: 'absolute', inset: '-160%', background: board, transform: 'translateZ(-2px)'}} /> : null}
				<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', overflow: 'visible'}}>
					{links.map((l, i) => {
						const grow = Math.min(1, size(t, l.at, l.out), size(t, get(l.from).at, get(l.from).out), size(t, get(l.to).at, get(l.to).out));
						if (grow <= 0) return null;
						return <path key={i} d={curve(l.from, l.to, l.bend ?? 0).d} fill="none" stroke={l.color ?? '#8FB5A4'} strokeWidth={9} strokeLinecap="round"
							vectorEffect="non-scaling-stroke" strokeDasharray={l.dashed ? '4 20' : undefined} opacity={grow} />;
					})}
				</svg>
				{packets}
				{nodes.map(block)}
			</div>
			{words.map((w, i) => {
				if (t < w.at || t > w.out) return null;
				const {x, y, at, out, align = 'left'} = w;
				return (
					<div key={i} style={{position: 'absolute', left: `${x * 100}%`, top: `${y * 100}%`, transform: `translate(${align === 'left' ? 0 : align === 'center' ? -50 : -100}%, -50%)`}}>
						<Word {...w} font_family={word_font} t={t - at} dur={out - at} />
					</div>
				);
			})}
		</div>
	);
};
