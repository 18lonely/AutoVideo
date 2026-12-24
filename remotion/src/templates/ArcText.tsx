import React, {useId} from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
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
	enter?: 'letters' | 'cut';
	color?: string;
	font_size?: number;
	font_family?: string;
};

const LETTER_SEC = 0.042;
const SETTLE_SEC = 0.2;
const CAP = 0.72; // chiều cao chữ hoa theo cỡ chữ
const TIGHT = -0.02;
const REACH = 3; // nửa vòng cung (radian): gần trọn vòng, chữ dài mấy cũng không bị cụt
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const ArcText: React.FC<TemplateProps<Props>> = ({props}) => {
	const {text, x = 0.5, y = 0.35, radius = 0.32, angle = 0, taper = 1, enter = 'letters', color = '#ffffff', font_size = 200, font_family} = props;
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
	const at = (off: number) => {
		const a = (angle * Math.PI) / 180 + (under ? -off : off);
		return `${x * width + r * Math.sin(a)} ${y * height - r * Math.cos(a)}`;
	};
	const to = `A ${r} ${r} 0 0 ${under ? 0 : 1}`;
	return (
		<svg viewBox={`0 0 ${width} ${height}`} style={{position: 'absolute', inset: 0, overflow: 'visible', filter: `drop-shadow(0 0 ${font_size * 0.03}px rgba(0,0,0,0.75))`}}>
			<path id={id} d={`M ${at(-REACH)} ${to} ${at(0)} ${to} ${at(REACH)}`} fill="none" />
			<text fill={color} textAnchor="middle" style={{fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif', fontWeight: font_family ? 400 : 900, whiteSpace: 'pre', letterSpacing: `${spacing}em`}}>
				<textPath href={`#${id}`} startOffset="50%">
					{chars.map((ch, i) => (
						<tspan key={i} fontSize={first * (1 + ((taper - 1) * i) / last)} opacity={letters && t < i * LETTER_SEC - 1e-3 ? 0 : 1}>{ch}</tspan>
					))}
				</textPath>
			</text>
		</svg>
	);
};
