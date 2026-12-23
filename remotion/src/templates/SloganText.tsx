import React, {useId} from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Khẩu hiệu hai dòng: dòng chính chuyển màu có cạnh nổi, đặt trong phối cảnh 3D thật nên chữ to nhỏ đúng luật xa gần.
type Props = {
	text: string;
	sub?: string;
	shape?: 'flat' | 'bend' | 'slant';
	tilt?: number;
	horizon?: number;
	top_color?: string;
	bottom_color?: string;
	edge_color?: string;
	sub_color?: string;
	font_size?: number;
	sub_scale?: number;
	font_family?: string;
};

const ENTER_SEC = 0.25;
const SUB_DELAY = 0.1;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const SloganText: React.FC<TemplateProps<Props>> = ({props}) => {
	const {text, sub, shape = 'flat', tilt = 0.5, horizon = 1, top_color = '#FFB62E', bottom_color = '#F0640F', edge_color = '#7A2E05',
		sub_color = '#ffffff', font_size = 180, sub_scale = 0.5, font_family} = props;
	const {fps, width} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const id = `slogan-${useId().replace(/[^\w-]/g, '')}`;
	const left = (delay: number) => 1 - interpolate(t, [delay, delay + ENTER_SEC], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)}); // 1 = chưa vào, 0 = đứng yên
	const p = left(0);
	const q = left(SUB_DELAY);

	const depth = Math.round(font_size * 0.035); // độ dày cạnh nổi
	const edge = Array.from({length: depth}, (_, i) => `0 ${i + 1}px 0 ${edge_color}`).join(', ');
	const base: React.CSSProperties = {
		fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
		fontWeight: font_family ? 400 : 900,
		lineHeight: 1.4, // chừa chỗ cho dấu tiếng Việt, phần thừa không bị cắt màu
		whiteSpace: 'pre',
	};
	const main = (s: string) => (
		<div style={{...base, position: 'relative', fontSize: font_size}}>
			<div style={{color: edge_color, textShadow: `${edge}, 0 ${depth * 2}px ${depth * 3}px rgba(0,0,0,0.5)`}}>{s}</div>
			<div
				style={{
					position: 'absolute', inset: 0, color: 'transparent',
					backgroundImage: `linear-gradient(to bottom, ${top_color} 32%, ${bottom_color} 78%)`,
					WebkitBackgroundClip: 'text', backgroundClip: 'text',
				}}
			>
				{s}
			</div>
		</div>
	);
	const second = sub && (
		<div style={{...base, fontSize: font_size * sub_scale, lineHeight: 1.2, color: sub_color, textShadow: '0 0.03em 0.12em rgba(0,0,0,0.55)'}}>{sub.normalize('NFC')}</div>
	);

	const line = text.normalize('NFC').trim();
	const angle = shape === 'flat' ? 0 : tilt * 90;
	const words = line.split(/\s+/);
	const half = Math.ceil(words.length / 2);
	const halves = words.length > 1 ? [words.slice(0, half).join(' '), words.slice(half).join(' ')] : [line];
	const bend = shape === 'bend' && halves.length === 2;

	const blur = (axis: 'x' | 'y', amount: number) => (
		<filter id={`${id}-${axis}`} x="-0.5" y="-0.5" width="2" height="2">
			<feGaussianBlur stdDeviation={axis === 'x' ? `${amount} 0` : `0 ${amount}`} />
		</filter>
	);
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
			<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
				{blur('x', p * font_size * 0.35)}
				{blur('y', q * font_size * 0.15)}
			</svg>
			<div style={{display: 'flex', gap: bend ? font_size * 0.12 : 0, perspective: font_size * 4.5, perspectiveOrigin: `50% ${horizon * 100}%`}}>
				{bend ? halves.map((s, i) => (
					<div
						key={i}
						style={{
							transformOrigin: i ? '0% 50%' : '100% 50%', // hai nửa gập ở giữa
							transform: `translateX(${(i ? 1 : -1) * p * width}px) rotateY(${(i ? -1 : 1) * angle}deg)`,
							filter: p > 0 ? `url(#${id}-x)` : undefined,
						}}
					>
						{main(s)}
					</div>
				)) : (
					<div
						style={{
							display: 'flex', flexDirection: 'column', alignItems: 'center',
							transform: `translateX(${p * width}px) rotateY(${-angle}deg)`,
							filter: p > 0 ? `url(#${id}-x)` : undefined,
						}}
					>
						{main(line)}
						{second && <div style={{alignSelf: shape === 'slant' ? 'flex-end' : undefined, marginTop: -font_size * 0.14, transform: `translateX(${q * width}px)`}}>{second}</div>}
					</div>
				)}
			</div>
			{bend && second && (
				<div style={{marginTop: -font_size * 0.14, opacity: 1 - q, transform: `translateY(${q * font_size * 0.5}px)`, filter: q > 0 ? `url(#${id}-y)` : undefined}}>{second}</div>
			)}
		</div>
	);
};
