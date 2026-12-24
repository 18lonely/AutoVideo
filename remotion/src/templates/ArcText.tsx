import React, {useId} from 'react';
import {Easing, interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Từ khoá uốn quanh một vòng tròn (thường là đầu người), từng chữ cái xoay theo vòng, có thể to dần về cuối.
// Trình duyệt tự xếp chữ trên vòng (textPath) nên chữ rộng hẹp và dấu tiếng Việt vẫn đúng khoảng cách.
type Props = {
	text: string;
	x?: number;
	y?: number;
	radius?: number;
	angle?: number;
	taper?: number;
	enter?: 'letters' | 'cut' | 'roll';
	outline_color?: string;
	trail?: 'none' | 'line' | 'squares';
	trail_color?: string;
	color?: string;
	font_size?: number;
	font_family?: string;
};

const LETTER_SEC = 0.042;
const SETTLE_SEC = 0.2;
const CAP = 0.72; // chiều cao chữ hoa theo cỡ chữ
const TIGHT = -0.02;
const REACH = 3; // nửa vòng cung (radian): gần trọn vòng, chữ dài mấy cũng không bị cụt
const ROLL_SEC = 0.4;
const ROLL_DEG = 28;
const EXIT_SEC = 0.2; // chỉ kiểu roll: nhoè và mờ tại chỗ
const LINE_SEC = 0.55;
const SQUARES = 7;
const SQUARES_SEC = 0.9;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const ArcText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {text, x = 0.5, y = 0.35, radius = 0.32, angle = 0, taper = 1, enter = 'letters', color = '#ffffff', font_size = 200, font_family, outline_color, trail = 'none', trail_color = '#7C47E2'} = props;
	const {fps, width, height} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const id = `arc-${useId().replace(/[^\w-]/g, '')}`;

	const chars = Array.from(text.normalize('NFC'));
	const last = Math.max(1, chars.length - 1);
	const first = (2 * font_size) / (1 + taper); // cỡ trung bình luôn bằng font_size
	const letters = enter === 'letters';

	// Nửa dưới thì đi ngược chiều kim đồng hồ để chữ không lộn đầu; chân chữ lùi ra để chữ vẫn nằm ngoài vòng.
	const under = Math.abs(angle) > 90;
	const r = radius * width + (under ? font_size * CAP : 0);
	const rest = under ? TIGHT + (0.3 * CAP * font_size) / r : TIGHT; // nửa dưới đầu chữ chụm vào tâm nên phải giãn thêm
	const spacing = letters ? interpolate(t, [0, last * LETTER_SEC + SETTLE_SEC], [rest - 0.08, rest], {...clamp, easing: Easing.out(Easing.cubic)}) : rest;
	const spot = (off: number, dist: number) => {
		const a = (angle * Math.PI) / 180 + (under ? -off : off);
		return [x * width + dist * Math.sin(a), y * height - dist * Math.cos(a)];
	};
	const at = (off: number) => spot(off, r).join(' ');
	const to = `A ${r} ${r} 0 0 ${under ? 0 : 1}`;
	const line = (paint: React.SVGProps<SVGTextElement>) => (
		<text {...paint} textAnchor="middle" style={{fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif', fontWeight: font_family ? 400 : 900, whiteSpace: 'pre', letterSpacing: `${spacing}em`}}>
			<textPath href={`#${id}`} startOffset="50%">
				{chars.map((ch, i) => (
					<tspan key={i} fontSize={first * (1 + ((taper - 1) * i) / last)} opacity={letters && t < i * LETTER_SEC - 1e-3 ? 0 : 1}>{ch}</tspan>
				))}
			</textPath>
		</text>
	);
	// Lăn vào từ bên trái quanh tâm vòng như bánh xe, nhoè rồi nét
	const roll = enter === 'roll';
	const p = roll ? interpolate(t, [0, ROLL_SEC], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)}) : 1;
	const gone = roll ? interpolate(t, [durationInSeconds - EXIT_SEC, durationInSeconds], [0, 1], clamp) : 0;
	const soft = Math.max(1 - p, gone * 0.6) * font_size * 0.16;
	return (
		<svg viewBox={`0 0 ${width} ${height}`} style={{position: 'absolute', inset: 0, overflow: 'visible', filter: outline_color ? undefined : `drop-shadow(0 0 ${font_size * 0.03}px rgba(0,0,0,0.75))`}}>
			<path id={id} d={`M ${at(-REACH)} ${to} ${at(0)} ${to} ${at(REACH)}`} fill="none" />
			{trail === 'line' && <TrailLine spot={spot} radius={r + font_size * (under ? 0.45 : CAP + 0.35)} sweep={under ? 0 : 1} span={Math.min(1.4, (chars.length * 0.28 * font_size) / r + 0.25) /* ước nửa bề rộng chữ, dư ra hai đầu */} width={font_size * 0.12} color={trail_color} t={t} end={durationInSeconds} />}
			{trail === 'squares' && <TrailSquares spot={spot} radius={r + font_size * (under ? -0.2 : 0.4)} size={font_size * 0.3} color={trail_color} t={t} seed={text} />}
			<g transform={p < 1 ? `rotate(${(under ? 1 : -1) * (1 - p) * ROLL_DEG} ${x * width} ${y * height})` : undefined} opacity={(roll ? interpolate(t, [0, 0.15], [0.15, 1], clamp) : 1) * (1 - gone)} style={soft > 0.1 ? {filter: `blur(${soft}px)`} : undefined}>
				{outline_color && line({fill: 'none', stroke: outline_color, strokeWidth: font_size * 0.2, strokeLinejoin: 'round'}) /* vẽ hết viền trước để viền chữ sau không đè lên chữ trước */}
				{line({fill: color})}
			</g>
		</svg>
	);
};

type Spot = (off: number, dist: number) => number[];

/** Nét cong song song với chữ: vẽ từ trái sang phải, trước khi hết thì xoá cũng từ trái. */
const TrailLine: React.FC<{spot: Spot; radius: number; sweep: 0 | 1; span: number; width: number; color: string; t: number; end: number}> = ({spot, radius, sweep, span, width, color, t, end}) => {
	const ease = {...clamp, easing: Easing.inOut(Easing.quad)};
	const [a, b] = [interpolate(t, [end - 0.3, end], [-1, 1], ease), interpolate(t, [0.06, 0.06 + LINE_SEC], [-1, 1], ease)].map((v) => v * span);
	if (b - a < 0.01) return null;
	return <path d={`M ${spot(a, radius).join(' ')} A ${radius} ${radius} 0 0 ${sweep} ${spot(b, radius).join(' ')}`} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" />;
};

/** Ô vuông nhỏ chạy trước chữ theo cùng vòng, lên phía bên phải rồi tan. */
const TrailSquares: React.FC<{spot: Spot; radius: number; size: number; color: string; t: number; seed: string}> = ({spot, radius, size, color, t, seed}) => (
	<>
		{Array.from({length: SQUARES}, (_, i) => {
			const own = (k: string) => random(`${seed}|${k}|${i}`);
			const p = (t - i * 0.04) / SQUARES_SEC;
			if (p <= 0 || p >= 1) return null;
			const [cx, cy] = spot(interpolate(p, [0, 1], [-1.35, 2], {easing: Easing.out(Easing.quad)}) - own('lệch') * 0.25, radius + (own('xa') - 0.3) * size * 5);
			const s = size * (0.6 + 0.5 * own('cỡ'));
			return <rect key={i} x={cx - s / 2} y={cy - s / 2} width={s} height={s} rx={s * 0.12} fill={color} opacity={(0.5 + 0.5 * own('đậm')) * interpolate(p, [0, 0.12, 0.75, 1], [0, 1, 1, 0])} style={{filter: `blur(${s * 0.06}px)`}} />;
		})}
	</>
);
