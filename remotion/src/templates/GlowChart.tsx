import React from 'react';
import {Easing, interpolateColors, random} from 'remotion';
import {decimalsOf, formatNumber, growTime, useProgress} from './shared';
import type {TemplateProps} from './types';

// Thẻ kính tối viền phát sáng: đường tự vẽ kèm dải chấm quét, sau đó số của vài mốc bật lên, mốc quan trọng nhất màu vàng.
type Props = {
	labels: string[];
	values: number[];
	title?: string;
	marks?: number[];
	times?: number[];
	focus?: number;
	prefix?: string;
	suffix?: string;
	number_format?: 'vi' | 'en';
	grow?: number;
	accent_color?: string;
	panel_color?: string;
	focus_color?: string;
	font_size?: number;
	font_family?: string;
	title_font?: string;
};

const DARK = '#00151A';
const MAX_LABELS = 12;
const SCRAMBLE_SEC = 0.4;
const NOISE = 'abcdefghkmnprstuvxyz0123456789$%/';
const FALLBACK = '"Segoe UI", Arial, sans-serif';

/** Ký tự chạy ngẫu nhiên rồi khoá dần từ trái sang; k = 0 chưa có gì, 1 là chữ thật. */
const scramble = (s: string, k: number, tick: number) => {
	const chars = Array.from(s.normalize('NFC'));
	const locked = Math.floor(k * chars.length);
	return chars.slice(0, k <= 0 ? 0 : Math.min(chars.length, locked + 2))
		.map((c, i) => (i < locked || c === ' ' ? c : NOISE[Math.floor(random(`${s}-${i}-${tick}`) * NOISE.length)])).join('');
};

export const GlowChart: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {labels, values, title, marks = [values.length], times = [], prefix = '', suffix = '', number_format, grow, accent_color = '#35F0DC', panel_color = '#1D4E55',
		focus_color = '#FFC21A', font_size = 30, font_family, title_font} = props;
	const focus = props.focus ?? marks[marks.length - 1];
	const p = useProgress();
	const linear = (at: number, len: number) => p(at, len, Easing.linear);
	const drawn = growTime(grow, durationInSeconds, 1.2);
	// Trục luôn gồm số 0 để độ dốc không bị phóng đại
	const low = Math.min(0, ...values);
	const span = Math.max(0, ...values) - low || 1;
	const last = values.length - 1;
	const pts = values.map((v, i) => ({x: last ? (100 * i) / last : 50, y: 100 - (100 * (v - low)) / span}));
	const at = p(0.15, drawn, Easing.inOut(Easing.quad)) * last;
	const i = Math.min(last, Math.floor(at + 1e-6));
	const next = pts[Math.min(last, i + 1)];
	const tip = {x: pts[i].x + (next.x - pts[i].x) * (at - i), y: pts[i].y + (next.y - pts[i].y) * (at - i)};
	const line = [...pts.slice(0, i + 1), tip].map((q) => `${q.x},${q.y}`).join(' ');
	const decimals = Math.max(...values.map(decimalsOf));
	const step = Math.ceil(labels.length / MAX_LABELS);
	const enter = p(0, 0.3, Easing.out(Easing.back(1.6)));
	const sweep = 1 - p(0.15 + drawn, 0.4); // dải chấm tắt khi đường vẽ xong
	const edge = interpolateColors(0.35, [0, 1], [accent_color, '#ffffff']);
	const tick = Math.floor(linear(0, 60) * 60 * 15); // đổi ký tự 15 lần mỗi giây

	return (
		<div style={{
			position: 'relative', width: '100%', height: '100%', boxSizing: 'border-box', display: 'flex', flexDirection: 'column', padding: '1.4em 1.6em 1em',
			fontFamily: font_family ?? FALLBACK, fontWeight: font_family ? 400 : 700, fontSize: font_size, lineHeight: 1.2, color: '#ffffff', fontVariantNumeric: 'tabular-nums',
			borderRadius: '1.5em', background: `linear-gradient(to bottom left, ${DARK} 25%, ${panel_color})`,
			boxShadow: `inset 0 0 0 2px ${accent_color}, inset 0 0 1em ${accent_color}55, 0 0 0.8em ${accent_color}, 0 0 2.6em ${accent_color}99`,
			opacity: linear(0, 0.08), transform: enter === 1 ? undefined : `perspective(1500px) rotate(${(1 - enter) * 7}deg) rotateY(${(1 - enter) * -18}deg) scale(${0.92 + 0.08 * enter})`,
		}}>
			<div style={{position: 'absolute', inset: 0, borderRadius: '1.5em', opacity: 0.1, backgroundImage: `radial-gradient(circle, ${accent_color} 1.5px, transparent 2.5px)`, backgroundSize: '12px 12px'}} />
			{sweep > 0 ? (
				<div style={{
					position: 'absolute', inset: 4, borderRadius: '1.4em', opacity: sweep * linear(0.1, 0.15),
					backgroundImage: `radial-gradient(circle, ${accent_color} 5px, transparent 6.5px)`, backgroundSize: '26px 26px',
					maskImage: `linear-gradient(100deg, transparent ${tip.x - 14}%, #000 ${tip.x + 4}%, transparent ${tip.x + 26}%)`,
					WebkitMaskImage: `linear-gradient(100deg, transparent ${tip.x - 14}%, #000 ${tip.x + 4}%, transparent ${tip.x + 26}%)`,
				}} />
			) : null}
			<div style={{position: 'relative', height: '1.2em', fontSize: '2.1em', fontFamily: title_font ?? 'inherit', whiteSpace: 'pre', textShadow: '0 0 0.4em rgba(255,255,255,0.35)'}}>
				{title ? scramble(title, linear(0.05, SCRAMBLE_SEC + 0.1), tick) : null}
			</div>
			<div style={{position: 'relative', flex: 1, minHeight: 0, margin: '3em 1.6em 0', borderBottom: '2px solid rgba(255,255,255,0.75)'}}>
				<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', overflow: 'visible'}}>
					<polygon points={`${pts[0].x},100 ${line} ${tip.x},100`} fill={accent_color} opacity={0.12} />
					<polyline points={line} fill="none" stroke={edge} strokeWidth={4} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
				</svg>
				{marks.map((m, n) => {
					const q = pts[m - 1];
					if (!q) throw new Error(`GlowChart: marks có mốc ${m}, biểu đồ chỉ có ${values.length} mốc`);
					const start = times[n] ?? 0.15 + drawn + n * 0.35;
					const k = linear(start, SCRAMBLE_SEC);
					if (k <= 0) return null;
					const hot = m === focus;
					const tone = hot ? focus_color : accent_color;
					const ping = p(start + 0.15, 0.6); // vòng tròn loang quanh mốc chính
					return (
						<div key={n} style={{position: 'absolute', left: `${q.x}%`, top: `${q.y}%`}}>
							{hot ? <div style={{position: 'absolute', width: '7em', height: '7em', left: '-3.5em', top: `-${3.5 + 1.75}em`, borderRadius: '50%', background: `${focus_color}66`,
								boxShadow: `inset 0 0 0 2px ${focus_color}`, opacity: 1 - ping * 0.75, transform: `scale(${0.2 + ping * 0.8})`}} /> : null}
							<div style={{position: 'absolute', width: '0.55em', height: '0.55em', borderRadius: '50%', background: tone, boxShadow: `0 0 0.7em ${tone}`, transform: `translate(-50%, -50%) scale(${p(start, 0.2, Easing.out(Easing.back(2)))})`}} />
							{/* nhãn dịch vào trong theo vị trí để không tràn khỏi thẻ */}
							<div style={{
								position: 'absolute', left: 0, bottom: '0.7em', whiteSpace: 'pre', fontSize: hot ? '1.7em' : '1.15em', transform: `translateX(${-(hot ? 20 + q.x * 0.6 : 50)}%)`,
								textShadow: `0 0 0.5em rgba(255,255,255,${0.9 - 0.6 * k})`,
								...(hot ? {padding: '0.12em 0.45em', borderRadius: '0.25em', background: `linear-gradient(to right, #2E2104, ${interpolateColors(0.5, [0, 1], ['#2E2104', focus_color])})`, boxShadow: `0 0 1em ${focus_color}88`} : {}),
							}}>{scramble(`${prefix}${formatNumber(values[m - 1], decimals, number_format)}${suffix}`, k, tick)}</div>
						</div>
					);
				})}
			</div>
			<div style={{position: 'relative', height: '1.3em', margin: '0.5em 1.6em 0', fontSize: '0.85em'}}>
				{labels.map((name, k) => ((last - k) % step ? null : (
					<span key={k} style={{position: 'absolute', left: `${pts[k].x}%`, transform: 'translateX(-50%)', whiteSpace: 'nowrap', opacity: last ? linear(0.15 + (drawn * k) / last - 0.1, 0.15) : 1}}>{name}</span>
				)))}
			</div>
		</div>
	);
};
