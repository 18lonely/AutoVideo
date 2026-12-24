// Cảnh sơ đồ hệ thống 3D: khối là con chip có bề dày trên bảng mạch, dây nối, gói dữ liệu chạy, máy quay nghiêng/tiến/lùi, chữ lớn đè lên trên.
// Mọi mốc `at`, `out`, `t`, `start`, `end` tính theo giây trong item. Toạ độ 0..1 theo box của item.
import React from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import {Circuit} from '../Circuit';
import {LINE_ICONS} from '../icons';
import {Word, type WordProps} from './KineticWord';
import type {TemplateProps} from './types';

type State = 'ok' | 'hot' | 'warn' | 'off' | 'sleep' | 'dim' | 'done';
type Node = {
	id: string;
	x: number;
	y: number;
	kind?: 'card' | 'note' | 'panel' | 'icon';
	icon?: string;
	label?: string;
	sub?: string;
	color?: string;
	scale?: number;
	at?: number;
	out?: number;
	states?: {t: number; state: State}[];
	moves?: {t: number; x?: number; y?: number; scale?: number}[];
	flips?: {t: number; icon?: string; label?: string; sub?: string}[];
	rows?: {text: string; at?: number; strike?: number}[];
};
type Link = {from: string; to: string; at?: number; out?: number; bend?: number; dashed?: boolean; color?: string};
type Flow = {path: string[]; start: number; end: number; rate?: number; hop?: number; color?: string; label?: string; icon?: string};
type Camera = {t: number; len?: number; rx?: number; ry?: number; rz?: number; zoom?: number; x?: number; y?: number};
type Big = WordProps & {x: number; y: number; at: number; out: number};
type Props = {
	nodes: Node[]; links?: Link[]; flows?: Flow[]; camera?: Camera[]; words?: Big[];
	background?: string; board?: string; pattern?: 'circuit'; palette?: 'status'; font_family?: string; word_font?: string;
};

const CHIP = '#17304F';
const INK = '#06121F';
const TEXT = '#EAF4FF';
const ACCENT = '#5FD4FF';
const PIN = '#5E7FA6';
const STATE: Record<State, {fill?: string; ink?: string; badge?: string}> = {
	ok: {},
	hot: {fill: '#D92B45', ink: '#FFFFFF', badge: 'flame'},
	warn: {badge: 'wait'},
	off: {fill: '#1B2430', ink: '#66758A', badge: 'dead'},
	sleep: {fill: '#122238', ink: '#54708F', badge: 'sleep'},
	dim: {fill: '#122238', ink: '#54708F'},
	done: {fill: '#1F6B4C', ink: '#FFFFFF', badge: 'check'},
};
// palette 'status': cùng bốn màu trạng thái với FlowBoard, khối trung tính, bảng mạch mờ hẳn, để hai mẫu đứng cạnh nhau trong một video
type Look = {chip: string; accent: string; wire: string; circuit: number; state: typeof STATE};
const CLASSIC: Look = {chip: CHIP, accent: ACCENT, wire: '#3E86C4', circuit: 0.22, state: STATE};
const STATUS: Look = {
	chip: '#141B24', accent: '#45B8D2', wire: '#2F7F92', circuit: 0.07,
	state: {
		...STATE,
		hot: {fill: '#A83A4B', ink: '#FFFFFF', badge: 'flame'},
		warn: {fill: '#7A5C1C', ink: '#FFFFFF', badge: 'wait'},
		off: {fill: '#101419', ink: '#66758A', badge: 'dead'},
		sleep: {fill: '#0D1218', ink: '#4C5866', badge: 'sleep'},
		dim: {fill: '#0D1218', ink: '#4C5866'},
	},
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

const look = (n: Node, t: number, style: Look) => {
	const own = n.color ?? (n.kind === 'note' ? style.accent : style.chip);
	const plain = n.kind === 'note' ? INK : TEXT;
	let [fill, ink, state, since] = [own, plain, 'ok' as State, n.at ?? -1];
	for (const s of n.states ?? []) {
		if (t < s.t) break;
		const k = ramp(t, s.t, 0.2);
		fill = interpolateColors(k, [0, 1], [fill, style.state[s.state].fill ?? own]);
		ink = interpolateColors(k, [0, 1], [ink, style.state[s.state].ink ?? plain]);
		[state, since] = [s.state, s.t];
	}
	return {fill, ink, state, since};
};

// Icon nét, tự vẽ dần từ giây `at`
const Line: React.FC<{name?: string; px: number; t: number; at?: number; color?: string; width?: number}> = ({name, px, t, at = -1, color = 'currentColor', width = 1.6}) => {
	if (!name) return null;
	const paths = LINE_ICONS[name];
	if (!paths) throw new Error(`SystemDiagram: không có icon "${name}". Có: ${Object.keys(LINE_ICONS).join(', ')}`);
	return (
		<svg viewBox="0 0 24 24" width={px} height={px} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" style={{display: 'block', flex: 'none'}}>
			{paths.map((d, i) => {
				const k = ramp(t, at + 0.1 + i * 0.07, 0.5, inOut);
				return k <= 0 ? null : <path key={i} d={d} {...(k < 1 ? {pathLength: 1, strokeDasharray: `${k} 2`} : {})} />;
			})}
		</svg>
	);
};

const fly: React.CSSProperties = {transformStyle: 'preserve-3d'};

export const SystemDiagram: React.FC<TemplateProps<Props>> = ({props}) => {
	const {nodes, links = [], flows = [], camera = [], words = [], background, board, pattern, palette, font_family = '"Segoe UI", Arial, sans-serif', word_font} = props;
	const {fps} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const style = palette === 'status' ? STATUS : CLASSIC;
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
		const {rate = 2, hop = 0.6, color = style.accent, label, icon} = f;
		const out: React.ReactNode[] = [];
		const life = hop * (f.path.length - 1);
		for (let k = Math.max(0, Math.floor((t - life - f.start) * rate)); f.start + k / rate <= Math.min(t, f.end); k++) {
			const age = (t - f.start - k / rate) / hop;
			const leg = Math.floor(age);
			if (age < 0 || leg >= f.path.length - 1) continue;
			const [a, b] = [f.path[leg], f.path[leg + 1]];
			const wire = curve(a, b, bendOf(a, b));
			const p = wire.at(age - leg);
			if (!label && !icon) { // đuôi sáng ngắn, cho thấy hướng chạy
				const tail = [1, 2, 3, 4].map((n) => wire.at(Math.max(0, age - leg - n * 0.045)));
				tail.forEach((q, n) => out.push(<div key={`${i}-${k}-${n}`} style={{position: 'absolute', left: `${q.x}%`, top: `${q.y}%`, width: 20 - n * 4, height: 20 - n * 4,
					borderRadius: 10, background: color, opacity: 0.5 - n * 0.11, transform: 'translate(-50%,-50%) translateZ(12px)'}} />));
			}
			out.push(
				<div key={`${i}-${k}`} style={{position: 'absolute', left: `${p.x}%`, top: `${p.y}%`, transform: `translate(-50%,-50%) translateZ(${label ? EDGE * STEP + 30 : 14}px)`,
					display: 'flex', alignItems: 'center', gap: 10, whiteSpace: 'nowrap', fontSize: 34, color: INK,
					...(label ? {background: color, padding: '4px 18px', borderRadius: 18} : icon ? {color} : {background: color, width: 24, height: 24, borderRadius: 12})}}>
					<Line name={icon} px={label ? 38 : 46} t={99} width={2} />{label}
				</div>,
			);
		}
		return out;
	});

	const block = (n: Node) => {
		const s = size(t, n.at, n.out);
		if (s <= 0) return null;
		const p = place(n, t);
		const {fill, ink, state, since} = look(n, t, style);
		let face = {icon: n.icon, label: n.label, sub: n.sub};
		let turn = 0;
		for (const f of n.flips ?? []) { // lật thẻ: khuất cạnh ở giữa chừng thì đổi mặt
			const k = interpolate(t, [f.t, f.t + 0.5], [0, 1], {...clamp, easing: inOut});
			if (k > 0 && k < 1) turn = k < 0.5 ? k * 180 : k * 180 - 180;
			if (k >= 0.5) face = {icon: f.icon ?? face.icon, label: f.label ?? face.label, sub: f.sub ?? face.sub};
		}
		const shake = state === 'hot' ? Math.sin(t * 50) * 5 : 0;
		const pos: React.CSSProperties = {
			position: 'absolute', left: `${p.x * 100}%`, top: `${p.y * 100}%`, ...fly,
			transform: `translate(-50%,-50%) translateX(${shake}px) scale3d(${[s, s, s].map((v) => v * p.scale).join(',')}) rotateY(${turn}deg)`,
		};
		if (n.kind === 'icon') return <div key={n.id} style={{...pos, color: n.color ?? style.accent}}><Line name={face.icon} px={170} t={t} at={since} /></div>;
		const note = n.kind === 'note';
		const panel = n.kind === 'panel';
		const radius = 18;
		const content = panel ? (
			<div style={{padding: '22px 34px', whiteSpace: 'nowrap'}}>
				<div style={{fontSize: 44, marginBottom: 6, display: 'flex', alignItems: 'center', gap: 16}}><Line name={face.icon} px={52} t={t} at={n.at} color={style.accent} /> {face.label}</div>
				{(n.rows ?? []).map((r, i) => {
					const cut = r.strike === undefined ? 0 : ramp(t, r.strike, 0.3);
					return (
						<div key={i} style={{position: 'relative', width: 'fit-content', fontSize: 36, lineHeight: 1.5, opacity: ramp(t, r.at ?? -1, 0.25) * (1 - cut * 0.45),
							transform: `translateX(${(1 - ramp(t, r.at ?? -1, 0.35)) * -40}px)`}}>
							{r.text}<span style={{position: 'absolute', left: 0, top: '50%', height: 6, width: `${cut * 100}%`, background: '#FF4D5E'}} />
						</div>
					);
				})}
			</div>
		) : note ? (
			<div style={{padding: '12px 28px', fontSize: 42, whiteSpace: 'pre', lineHeight: 1.2, display: 'flex', alignItems: 'center', gap: 14}}>
				<Line name={face.icon} px={48} t={t} at={n.at} width={2} />{face.label}
			</div>
		) : (
			<div style={{width: 250, height: 230, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
				<div style={{marginBottom: 12}}><Line name={face.icon} px={104} t={t} at={n.at} color={state === 'ok' || (state === 'warn' && !palette) ? style.accent : ink} /></div>
				<div style={{fontSize: Math.min(40, 440 / (face.label ?? '').length), lineHeight: 1.1, whiteSpace: 'nowrap'}}>{face.label}</div>
				{face.sub ? <div style={{fontSize: 30, lineHeight: 1.1, whiteSpace: 'nowrap'}}>{face.sub}</div> : null}
			</div>
		);
		const edges = note ? 2 : EDGE;
		const badge = style.state[state].badge;
		return (
			<div key={n.id} style={pos}>
				{note || panel ? null : [-1, 1].flatMap((side) => [0.24, 0.5, 0.76].map((y) => ( // chân chip
					<div key={`${side}${y}`} style={{position: 'absolute', [side < 0 ? 'left' : 'right']: -20, top: `calc(${y * 100}% - 10px)`, width: 30, height: 20, borderRadius: 4, background: PIN, transform: 'translateZ(8px)'}} />
				)))}
				<div style={{position: 'absolute', inset: -6, borderRadius: radius + 8, background: 'rgba(0,0,0,0.35)', filter: 'blur(14px)', transform: 'translate(10px,16px)'}} />
				{Array.from({length: edges}, (_, k) => (
					<div key={k} style={{position: 'absolute', inset: 0, borderRadius: radius, background: interpolateColors(0.45, [0, 1], [fill, INK]), transform: `translateZ(${k * STEP}px)`}} />
				))}
				<div style={{borderRadius: radius, background: fill, color: ink, boxShadow: note ? undefined : `inset 0 0 0 3px ${interpolateColors(0.35, [0, 1], [fill, TEXT])}`, transform: `translateZ(${edges * STEP}px)`}}>{content}</div>
				{badge && !note && !panel ? (
					<div style={{position: 'absolute', right: -34, top: -38, width: 78, height: 78, borderRadius: 39, background: INK, color: state === 'hot' || state === 'off' ? '#FF6B7A' : TEXT, display: 'flex', alignItems: 'center', justifyContent: 'center',
						transform: `translateZ(${edges * STEP + 24}px) scale(${ramp(t, since, 0.35, Easing.out(Easing.back(2.5)))})`}}><Line name={badge} px={50} t={t} at={since} width={2} /></div>
				) : null}
			</div>
		);
	};

	const cam = shoot(camera, t);
	// mặt bàn phủ quá vùng có khối để máy quay nghiêng, lùi vẫn không hở
	const span = (key: 'x' | 'y') => [Math.min(0, ...nodes.map((n) => n[key])) - 0.9, Math.max(1, ...nodes.map((n) => n[key])) + 0.9];
	const [[x0, x1], [y0, y1]] = [span('x'), span('y')];
	return (
		<div style={{position: 'absolute', inset: 0, overflow: 'hidden', background, fontFamily: font_family, perspective: 2200}}>
			<div style={{position: 'absolute', inset: 0, ...fly, transformOrigin: `${cam.x * 100}% ${cam.y * 100}%`,
				transform: `translate(${(0.5 - cam.x) * 100}%, ${(0.5 - cam.y) * 100}%) scale3d(${cam.zoom},${cam.zoom},${cam.zoom}) rotateX(${cam.rx}deg) rotateY(${cam.ry}deg) rotateZ(${cam.rz}deg)`}}>
				{board ? (
					<div style={{position: 'absolute', left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%`, background: board, transform: 'translateZ(-2px)'}}>
						{pattern === 'circuit' ? <Circuit t={t} line={interpolateColors(style.circuit, [0, 1], [board, style.accent])} signal={interpolateColors(style.circuit * 3.4, [0, 1], [board, style.accent])} /> : null}
					</div>
				) : null}
				<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', overflow: 'visible'}}>
					{links.map((l, i) => {
						const grow = Math.min(1, size(t, l.at, l.out), size(t, get(l.from).at, get(l.from).out), size(t, get(l.to).at, get(l.to).out));
						if (grow <= 0) return null;
						return <path key={i} d={curve(l.from, l.to, l.bend ?? 0).d} fill="none" stroke={l.color ?? style.wire} strokeWidth={9} strokeLinecap="round"
							vectorEffect="non-scaling-stroke" strokeDasharray={l.dashed ? '4 20' : undefined} opacity={grow} />;
					})}
				</svg>
				{packets}
				{nodes.map(block)}
			</div>
			{pattern ? <div style={{position: 'absolute', inset: 0, background: 'radial-gradient(ellipse at 50% 48%, transparent 45%, rgba(4,9,18,0.62) 100%)'}} /> : null}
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
