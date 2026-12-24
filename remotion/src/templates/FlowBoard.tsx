// Sơ đồ phẳng nét mảnh: thẻ đứng yên một chỗ, chỉ đổi màu, chữ và nội dung theo lời nói. Trong thẻ có thanh đo, lưới ô, dãy ký tự.
// Mọi mốc `at`, `out`, `t`, `end` tính theo giây trong item. Toạ độ 0..1 theo cả khung hình, nên item KHÔNG đặt box.
import React from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import {LINE_ICONS} from '../icons';
import type {TemplateProps} from './types';

type Tone = 'plain' | 'info' | 'warn' | 'bad' | 'ok';
type Meter = {kind: 'meter'; label?: string; points: {t: number; value: number}[]; suffix?: string; warn?: number; bad?: number};
type Grid = {kind: 'grid'; cols: number; rows: number; label?: string; fill?: {t: number; end: number; count: number; tone?: Tone}; cells?: {t: number; i: number; text?: string; tone?: Tone}[]};
type Tokens = {kind: 'tokens'; text: string; ops?: {t: number; op: 'insert' | 'delete'; i: number; text?: string; tone?: Tone}[]};
type Face = {tone?: Tone; title?: string; status?: string; footer?: string};
type Card = Face & {id: string; x: number; y: number; w: number; h: number; icon?: string; at?: number; out?: number; crack?: number; body?: (Meter | Grid | Tokens)[]; states?: (Face & {t: number})[]};
type Link = {from: string; to: string; at?: number; out?: number; tone?: Tone; states?: {t: number; tone: Tone}[]; dashed?: boolean; flow?: boolean; label?: string; shift?: number};
type Beat = {t: number; title?: string; note?: string; tone?: Tone; focus?: string[]; underline?: boolean};
type Flight = {t: number; from: string; to: string; text: string; tone?: Tone; len?: number; shift?: number};
type Pulse = {t: number; card: string; from?: string; tone?: Tone};
type Props = {cards: Card[]; links?: Link[]; beats?: Beat[]; flights?: Flight[]; pulses?: Pulse[]; background?: string; title_y?: number; note_y?: number; font_family?: string};

const TONE: Record<Tone, string> = {plain: '#C6D0DA', info: '#45B8D2', warn: '#F0B638', bad: '#F0687C', ok: '#48CB8E'};
const FILL = '#0D1218';
const INNER = '#151B23';
const TEXT = '#FEFEFE';
const HOLD = 0.8; // ký tự bị xoá còn nằm lại bấy nhiêu giây cho người xem kịp thấy

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const inOut = Easing.inOut(Easing.cubic);
const ramp = (t: number, at: number, len: number, easing: (n: number) => number = Easing.out(Easing.cubic)) => (at === Infinity ? 0 : interpolate(t, [at, at + len], [0, 1], {...clamp, easing}));
const tint = (color: string, k: number) => interpolateColors(k, [0, 1], [FILL, color]);
const START = -9; // có sẵn từ khung đầu

const toneAt = (base: Tone, states: {t: number; tone?: Tone}[], t: number) =>
	states.reduce((c, s) => (s.tone && t >= s.t ? interpolateColors(ramp(t, s.t, 0.15), [0, 1], [c, TONE[s.tone]]) : c), interpolateColors(0, [0, 1], [TONE[base], TEXT]));
const faceAt = (card: Card, t: number): Face => (card.states ?? []).reduce<Face>((f, s) => (t >= s.t ? {...f, ...s} : f), card);

/** Chữ có *từ khoá* tô màu. `line` (0..1): nét bút gạch dưới từ khoá đã kéo tới đâu. */
const Marked: React.FC<{text: string; color: string; line?: number}> = ({text, color, line = 0}) => (
	<>{text.split(/\*([^*]+)\*/).map((part, i) => (i % 2 ? (
		<span key={i} style={{color, position: 'relative', display: 'inline-block'}}>
			{part}
			{line > 0 ? (
				<svg viewBox="0 0 100 10" preserveAspectRatio="none" style={{position: 'absolute', left: '-3%', width: '106%', bottom: '-0.2em', height: '0.26em', clipPath: `inset(-50% ${(1 - line) * 100}% -50% 0)`}}>
					<path d="M0 6.5C22 1.5 62 0.5 100 3.5C70 3 30 4.5 0 6.5Z" fill={color} stroke={color} strokeWidth={0.8} strokeLinejoin="round" />
				</svg>
			) : null}
		</span>
	) : <span key={i}>{part}</span>))}</>
);

// Đường nứt dọc giữa thẻ, theo % bề ngang và bề cao
const CRACK = [[52, -4], [47, 14], [54, 31], [46, 50], [53, 68], [47, 85], [51, 104]];

const MeterBlock: React.FC<{b: Meter; t: number; u: number}> = ({b, t, u}) => {
	const {points, warn = 50, bad = 80} = b;
	const value = points.length > 1 ? interpolate(t, points.map((p) => p.t), points.map((p) => p.value), {...clamp, easing: inOut}) : points[0].value;
	const color = TONE[value >= bad ? 'bad' : value >= warn ? 'warn' : 'ok'];
	return (
		<div style={{display: 'flex', alignItems: 'center', gap: 22 * u, fontSize: 38 * u}}>
			{b.label ? <span>{b.label}</span> : null}
			<div style={{flex: 1, height: 34 * u, borderRadius: 10 * u, border: `${3 * u}px solid ${color}`, padding: 4 * u}}>
				<div style={{height: '100%', borderRadius: 4 * u, background: color, width: `${Math.max(0, Math.min(100, value))}%`}} />
			</div>
			<span style={{color, width: 120 * u, textAlign: 'right', fontVariantNumeric: 'tabular-nums'}}>{Math.round(value)}{b.suffix ?? '%'}</span>
		</div>
	);
};

const GridBlock: React.FC<{b: Grid; t: number; u: number}> = ({b, t, u}) => {
	const {cols, rows, fill, cells = []} = b;
	const total = cols * rows;
	const cell = Array.from({length: total}, (_, i) => {
		// lấp dần, ô sau nhanh hơn ô trước
		const at = fill && i < fill.count ? fill.t + (fill.end - fill.t) * ((i + 1) / fill.count) ** 0.6 : Infinity;
		let now = t >= at ? {t: at, text: undefined as string | undefined, tone: fill?.tone ?? 'info'} : undefined;
		for (const c of cells) if (c.i === i && t >= c.t && (!now || c.t >= now.t)) now = {t: c.t, text: c.text, tone: c.tone ?? 'info'};
		return now;
	});
	const used = cell.filter((c) => c && c.tone !== 'plain').length;
	return (
		<div style={{display: 'flex', flexDirection: 'column', gap: 14 * u, flex: 1, minHeight: 0}}>
			{b.label ? <div style={{fontSize: 36 * u, display: 'flex', justifyContent: 'space-between'}}><span>{b.label}</span><span style={{fontVariantNumeric: 'tabular-nums'}}>{used}/{total}</span></div> : null}
			<div style={{flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: `repeat(${cols}, 1fr)`, gridTemplateRows: `repeat(${rows}, 1fr)`, gap: 10 * u}}>
				{cell.map((c, i) => {
					const on = c && c.tone !== 'plain';
					const color = TONE[c?.tone ?? 'plain'];
					return (
						<div key={i} style={{borderRadius: 10 * u, border: `${2.5 * u}px ${on ? 'solid' : 'dashed'} ${on ? color : tint(TONE.plain, 0.35)}`, background: on ? tint(color, 0.3) : INNER,
							boxShadow: c && t < c.t + 0.25 ? `0 0 0 ${8 * u * (1 - ramp(t, c.t, 0.25))}px ${color}` : undefined, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: (cols > 3 ? 34 : 44) * u, color: on ? TEXT : TONE.plain}}>{c?.text}</div>
					);
				})}
			</div>
		</div>
	);
};

type Token = {id: number; ch: string; born: number; dead: number; tone: Tone};
const TokenBlock: React.FC<{b: Tokens; t: number; u: number; width: number}> = ({b, t, u, width}) => {
	const tokens: Token[] = [...b.text].map((ch, id) => ({id, ch, born: START, dead: Infinity, tone: 'plain'}));
	const line = tokens.map((k) => k.id); // thứ tự đứng, kể cả ký tự đã xoá
	const changes: {t: number; id: number; dead?: boolean}[] = [];
	for (const o of [...(b.ops ?? [])].sort((p, q) => p.t - q.t)) {
		const alive = line.filter((id) => tokens[id].dead === Infinity);
		if (o.i < 0 || o.i > alive.length - (o.op === 'delete' ? 1 : 0)) throw new Error(`FlowBoard: ops ở giây ${o.t} trỏ tới vị trí ${o.i}, dãy chỉ có ${alive.length} ký tự`);
		if (o.op === 'delete') {
			tokens[alive[o.i]].dead = o.t;
			changes.push({t: o.t + HOLD, id: alive[o.i], dead: true});
		} else {
			const id = tokens.length;
			tokens.push({id, ch: o.text ?? '?', born: o.t, dead: Infinity, tone: o.tone ?? 'ok'});
			line.splice(o.i < alive.length ? line.indexOf(alive[o.i]) : line.length, 0, id);
			changes.push({t: o.t, id});
		}
	}
	// Chỗ đứng của từng ký tự sau mỗi lần chèn hoặc dồn lại
	const shown = new Set(tokens.filter((k) => k.born === START).map((k) => k.id));
	const orders = [{t: START, order: line.filter((id) => shown.has(id))}];
	for (const c of changes.sort((p, q) => p.t - q.t)) {
		if (c.dead) shown.delete(c.id);
		else shown.add(c.id);
		orders.push({t: c.t, order: line.filter((id) => shown.has(id))});
	}
	const cell = Math.min(104 * u, width / Math.max(...orders.map((o) => o.order.length)));
	const slide = (of: (order: number[]) => number) => orders.reduce((v, o) => {
		const to = of(o.order);
		return to < 0 ? v : Number.isNaN(v) ? to : v + (to - v) * ramp(t, o.t, 0.4, inOut);
	}, NaN);
	const count = slide((o) => o.length);
	const now = orders.filter((o) => t >= o.t).at(-1)!.order;
	return (
		<div style={{position: 'relative', height: cell * 1.12, width}}>
			{tokens.map((k) => {
				if (t < k.born) return null;
				const cut = ramp(t, k.dead, 0.3);
				const gone = ramp(t, k.dead + HOLD - 0.3, 0.3);
				if (gone >= 1) return null;
				const show = ramp(t, k.born, 0.35);
				const color = TONE[k.dead <= t ? 'bad' : k.tone];
				const px = cell - 10 * u;
				return (
					<div key={k.id} style={{position: 'absolute', left: width / 2 + (slide((o) => o.indexOf(k.id)) - count / 2) * cell + 5 * u, top: 0, width: px, height: '100%', boxSizing: 'border-box', borderRadius: 12 * u,
						border: `${2.5 * u}px solid ${k.tone === 'plain' && k.dead > t ? tint(color, 0.55) : color}`, background: color === TONE.plain ? INNER : tint(color, 0.3),
						opacity: show * (1 - gone), transform: `translateY(${gone * 14 * u}px) scale(${1.18 - 0.18 * show})`, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', lineHeight: 1.05}}>
						<span style={{fontSize: 26 * u, color: TONE.plain}}>{now.indexOf(k.id)}</span>
						<span style={{fontSize: Math.min(52 * u, px * 0.6)}}>{k.ch}</span>
						{cut > 0 ? (
							<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
								{['M12 12L88 88', 'M88 12L12 88'].map((d) => <path key={d} d={d} pathLength={1} strokeDasharray={`${cut} 2`} stroke={TONE.bad} strokeWidth={4} fill="none" />)}
							</svg>
						) : null}
					</div>
				);
			})}
		</div>
	);
};

type P = {x: number; y: number};
const mid = (a: P, b: P, k: number): P => ({x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k});
/** Phần đầu (0..k) của đường cong bậc 3; điểm cuối là điểm ở k. */
const head = ([a, b, c, d]: P[], k: number) => {
	const [ab, bc, cd] = [mid(a, b, k), mid(b, c, k), mid(c, d, k)];
	const [abc, bcd] = [mid(ab, bc, k), mid(bc, cd, k)];
	return [a, ab, abc, mid(abc, bcd, k)];
};

export const FlowBoard: React.FC<TemplateProps<Props>> = ({props}) => {
	const {cards, links = [], beats = [], flights = [], pulses = [], background, title_y = 0.125, note_y = 0.745, font_family = '"Segoe UI", Arial, sans-serif'} = props;
	const {fps, width: W, height: H} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const u = Math.min(W, H) / 1080;
	const byId = new Map(cards.map((c) => [c.id, c]));
	const get = (id: string) => {
		const c = byId.get(id);
		if (!c) throw new Error(`FlowBoard: không có thẻ "${id}" trong cards`);
		return c;
	};
	beats.forEach((b) => b.focus?.forEach(get));

	// Thẻ không được nhắc tới thì mờ đi
	const light = (ids: string[]) => beats.reduce((v, b) => v + ((b.focus?.length && !ids.every((id) => b.focus!.includes(id)) ? 0.35 : 1) - v) * ramp(t, b.t, 0.3), 1);

	// Đường nối cạnh gần nhất của hai thẻ; chồng nhau theo chiều nào thì đường thẳng ở giữa phần chồng
	const route = (from: string, to: string, shift = 0) => {
		const [a, b] = [get(from), get(to)];
		const vertical = a.y + a.h <= b.y || b.y + b.h <= a.y;
		const [pos, len, cross, size] = vertical ? (['y', 'h', 'x', 'w'] as const) : (['x', 'w', 'y', 'h'] as const);
		const dir = a[pos] < b[pos] ? 1 : -1;
		const [lo, hi] = [Math.max(a[cross], b[cross]), Math.min(a[cross] + a[size], b[cross] + b[size])];
		const lane = (c: Card) => (hi > lo ? (lo + hi) / 2 : c[cross] + c[size] / 2) + shift;
		const start = {[pos]: dir > 0 ? a[pos] + a[len] : a[pos], [cross]: lane(a)} as P;
		const end = {[pos]: dir > 0 ? b[pos] : b[pos] + b[len], [cross]: lane(b)} as P;
		const [p, q] = [start, end].map(({x, y}) => ({x: x * W, y: y * H}));
		q[pos] -= dir * 5 * u;
		const half = (q[pos] - p[pos]) / 2;
		return {vertical, length: Math.hypot(q.x - p.x, q.y - p.y), full: [p, {...p, [pos]: p[pos] + half}, {...q, [pos]: q[pos] - half}, q]};
	};

	const wire = (l: Link, i: number) => {
		const [a, b] = [get(l.from), get(l.to)];
		const at = l.at ?? Math.max(a.at === undefined ? START : a.at + 0.5, b.at === undefined ? START : b.at + 0.5);
		const out = l.out ?? Math.min(a.out ?? Infinity, b.out ?? Infinity);
		const grow = ramp(t, at, 0.3) * (1 - ramp(t, out, 0.3));
		if (grow <= 0) return null;
		const {vertical, length: L, full} = route(l.from, l.to, l.shift);
		const now = head(full, grow);
		const tip = now[3];
		const back = head(full, Math.max(0, grow - 0.04))[3];
		const angle = (Math.atan2(tip.y - back.y, tip.x - back.x) * 180) / Math.PI;
		const color = toneAt(l.tone ?? 'info', l.states ?? [], t);
		const dots: React.ReactNode[] = [];
		if (l.flow !== false && grow >= 1) { // chấm chỉ chạy khi dây đã mọc xong
			const [speed, gap] = [190 * u, 74 * u];
			const run = (Math.min(t, out) - Math.max(0, at + 0.3)) * speed + (at === START ? L : 0);
			for (let n = Math.ceil(Math.max(0, (run - L) / gap)); n * gap <= run; n++) {
				const c = head(full, (run - n * gap) / L)[3];
				dots.push(<circle key={n} cx={c.x} cy={c.y} r={8 * u} fill={color} />);
			}
		}
		const centre = head(full, 0.5)[3];
		return {
			line: (
				<g key={i} opacity={light([l.from, l.to])}>
					<path d={`M${now[0].x} ${now[0].y}C${now.slice(1).map((c) => `${c.x} ${c.y}`).join(' ')}`} fill="none" stroke={color} strokeWidth={4 * u} strokeLinecap="round" strokeDasharray={l.dashed ? `${12 * u} ${12 * u}` : undefined} />
					{dots}
					<path d={`M${-18 * u} ${-12 * u}L0 0L${-18 * u} ${12 * u}`} transform={`translate(${tip.x} ${tip.y}) rotate(${angle})`} fill="none" stroke={color} strokeWidth={4 * u} strokeLinecap="round" strokeLinejoin="round" />
				</g>
			),
			label: l.label ? ( // dây ngắn thì nhãn nằm cạnh dây, không che dây
				<div key={i} style={{position: 'absolute', left: centre.x, top: centre.y, transform: L > 170 * u ? 'translate(-50%,-50%)' : vertical ? `translate(${28 * u}px,-50%)` : `translate(-50%,calc(-100% - ${24 * u}px))`,
					opacity: Math.min(ramp(t, at + 0.25, 0.2), 1 - ramp(t, out, 0.15)), background: background ?? FILL, borderRadius: 30 * u}}>
					<div style={{opacity: light([l.from, l.to]), fontSize: 34 * u, lineHeight: 1.2, whiteSpace: 'nowrap', color, border: `${3 * u}px solid ${color}`, borderRadius: 30 * u, padding: `${5 * u}px ${20 * u}px`}}>{l.label}</div>
				</div>
			) : null,
		};
	};

	const block = (c: Card) => {
		const at = c.at ?? START;
		const gone = c.out === undefined ? 0 : ramp(t, c.out, 0.25);
		if (t < at || gone >= 1) return null;
		const draw = ramp(t, at, 0.9, Easing.out(Easing.poly(4)));
		const show = ramp(t, at + 0.3, 0.25);
		const color = toneAt(c.tone ?? 'plain', c.states ?? [], t);
		const face = faceAt(c, t);
		const icon = c.icon ? LINE_ICONS[c.icon] : undefined;
		if (c.icon && !icon) throw new Error(`FlowBoard: không có icon "${c.icon}". Có: ${Object.keys(LINE_ICONS).join(', ')}`);
		const pad = 28 * u;
		const sheet = (
			<>
				<div style={{position: 'absolute', inset: 0, borderRadius: 22 * u, background: FILL, opacity: show}} />
				<svg width="100%" height="100%" style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
					<rect width="100%" height="100%" rx={22 * u} pathLength={1} strokeDasharray={draw < 1 ? `${draw} 2` : undefined} fill="none" stroke={color} strokeWidth={4 * u} />
				</svg>
				<div style={{position: 'absolute', inset: 0, boxSizing: 'border-box', padding: `${18 * u}px ${pad}px ${20 * u}px`, opacity: show, display: 'flex', flexDirection: 'column', gap: 16 * u, whiteSpace: 'nowrap'}}>
					<div style={{display: 'flex', alignItems: 'center', gap: 16 * u, fontSize: 42 * u, lineHeight: 1.25}}>
						{icon ? (
							<svg viewBox="0 0 24 24" width={48 * u} height={48 * u} fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" style={{flex: 'none'}}>{icon.map((d, i) => <path key={i} d={d} />)}</svg>
						) : null}
						<span>{face.title}</span>
						<span style={{marginLeft: 'auto', fontSize: 36 * u, color}}>{face.status}</span>
					</div>
					<div style={{flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 16 * u}}>
						{(c.body ?? []).map((b, i) => {
							if (b.kind === 'meter') return <MeterBlock key={i} b={b} t={t} u={u} />;
							if (b.kind === 'grid') return <GridBlock key={i} b={b} t={t} u={u} />;
							if (b.kind === 'tokens') return <TokenBlock key={i} b={b} t={t} u={u} width={c.w * W - 2 * pad} />;
							throw new Error(`FlowBoard: thẻ "${c.id}" có body.kind lạ. Dùng: meter, grid, tokens`);
						})}
					</div>
					{face.footer ? <div style={{fontSize: 36 * u, lineHeight: 1.2, textAlign: 'center', color}}>{face.footer}</div> : null}
				</div>
			</>
		);
		const frame: React.CSSProperties = {position: 'absolute', left: c.x * W, top: c.y * H, width: c.w * W, height: c.h * H, opacity: (1 - gone) * light([c.id])};
		const torn = c.crack === undefined ? 0 : ramp(t, c.crack, 0.25, Easing.linear);
		if (torn <= 0) return <div key={c.id} style={frame}>{sheet}</div>;
		// Vết nứt chạy từ trên xuống, xong thì hai nửa tách ra và nghiêng ngược nhau
		const apart = ramp(t, c.crack! + 0.25, 0.5, Easing.out(Easing.back(1.6)));
		const edge = CRACK.map(([x, y]) => `${x}% ${y}%`).join(', ');
		return (
			<div key={c.id} style={frame}>
				{[-1, 1].map((side) => (
					<div key={side} style={{position: 'absolute', inset: 0, transformOrigin: side < 0 ? '25% 100%' : '75% 100%', transform: `translateX(${side * 12 * u * apart}px) rotate(${side * 1.8 * apart}deg)`}}>
						<div style={{position: 'absolute', inset: 0, clipPath: `polygon(${side < 0 ? '-2% -4%' : '102% -4%'}, ${edge}, ${side < 0 ? '-2% 104%' : '102% 104%'})`}}>{sheet}</div>
						<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', clipPath: `inset(0 0 ${(1 - torn) * 100}% 0)`}}>
							<polyline points={CRACK.map((p) => p.join(',')).join(' ')} fill="none" stroke={color} strokeWidth={4 * u} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
						</svg>
					</div>
				))}
			</div>
		);
	};

	// Thẻ lệnh bay dọc theo dây, từ cạnh thẻ này tới cạnh thẻ kia rồi tan vào đó
	const flight = (f: Flight, i: number) => {
		const len = f.len ?? 1.1;
		const {full, length} = route(f.from, f.to, f.shift);
		if (t < f.t || t >= f.t + len) return null;
		const near = Math.min(0.35, (44 * u) / length); // chừa hai đầu để không che chữ trong thẻ
		const p = head(full, near + (1 - 2 * near) * ramp(t, f.t + 0.15, len - 0.3, Easing.bezier(0.5, 0, 0.15, 1)))[3];
		const [show, melt] = [ramp(t, f.t, 0.15), ramp(t, f.t + len - 0.18, 0.18, Easing.in(Easing.quad))];
		const color = TONE[f.tone ?? 'info'];
		return (
			<div key={i} style={{position: 'absolute', left: p.x, top: p.y, transform: `translate(-50%,-50%) scale(${(0.7 + 0.3 * show) * (1 - 0.35 * melt)})`, opacity: show * (1 - melt), whiteSpace: 'nowrap',
				fontSize: 40 * u, lineHeight: 1.2, padding: `${12 * u}px ${26 * u}px`, borderRadius: 14 * u, border: `${4 * u}px solid ${color}`, background: tint(color, 0.28)}}>{f.text}</div>
		);
	};

	// Sóng tròn nở ra ở khoảnh khắc chốt: chỗ dây từ `from` chạm thẻ, không có `from` thì giữa thẻ
	const pulse = (p: Pulse, i: number) => {
		const time = ramp(t, p.t, 1.1, Easing.linear);
		const k = 1 - (1 - time) ** 2;
		if (time <= 0 || time >= 1) return null;
		const c = get(p.card);
		const {x, y} = p.from ? route(p.from, p.card).full[3] : {x: (c.x + c.w / 2) * W, y: (c.y + c.h / 2) * H};
		return (
			<g key={i} transform={`translate(${x} ${y})`} fill="none" stroke={TONE[p.tone ?? 'ok']} strokeLinecap="round" opacity={1 - time ** 2}>
				<circle r={(20 + 230 * k) * u} strokeWidth={5 * u} />
				{Array.from({length: 12}, (_, n) => <path key={n} d={`M${(30 + 70 * k) * u} 0H${(30 + 70 * k + 34 * (1 - k)) * u}`} transform={`rotate(${n * 30 + 15})`} strokeWidth={5 * u} />)}
			</g>
		);
	};

	const wires = links.map(wire);
	// Tiêu đề và câu chốt căn giữa theo các thẻ, không theo khung
	const [left, right] = [Math.min(...cards.map((c) => c.x)) * W, Math.max(...cards.map((c) => c.x + c.w)) * W];
	const line = (key: 'title' | 'note', y: number, size: number) => {
		const b = beats.filter((k) => t >= k.t && k[key] !== undefined).at(-1);
		if (!b) return null;
		return (
			<div style={{position: 'absolute', left, width: right - left, top: y * H, transform: 'translateY(-50%)', textAlign: 'center', textWrap: 'balance', fontSize: size * u, lineHeight: 1.2}}>
				<Marked text={b[key]!} color={TONE[b.tone ?? 'info']} line={key === 'note' && b.underline ? ramp(t, b.t + 0.2, 0.3) : 0} />
			</div>
		);
	};
	const cellPx = 80 * u;
	const rule = 'rgba(255,255,255,0.028)';
	return (
		<div style={{position: 'absolute', inset: 0, overflow: 'hidden', background, color: TEXT, fontFamily: font_family}}>
			{background ? <div style={{position: 'absolute', inset: 0, backgroundImage: `linear-gradient(${rule} 2px, transparent 2px), linear-gradient(90deg, ${rule} 2px, transparent 2px)`, backgroundSize: `${cellPx}px ${cellPx}px`}} /> : null}
			{cards.map(block)}
			<svg width={W} height={H} style={{position: 'absolute', inset: 0}}>{wires.map((w) => w?.line)}</svg>
			{wires.map((w) => w?.label)}
			{flights.map(flight)}
			<svg width={W} height={H} style={{position: 'absolute', inset: 0}}>{pulses.map(pulse)}</svg>
			{line('title', title_y, 62)}
			{line('note', note_y, 50)}
		</div>
	);
};
