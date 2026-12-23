import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Vành chấm tròn phát sáng nở từ một điểm ra khỏi khung. Đặt đúng lúc vào cảnh, không có box để phủ cả khung.
type Props = {color?: string; x?: number; y?: number; gap?: number; spread?: number};

export const DotBurst: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {fps, width, height} = useVideoConfig();
	const {color = '#35F0DC', x = 0.5, y = 0.5, gap = Math.round(width * 0.027), spread = 1.2} = props;
	const t = useCurrentFrame() / fps;
	const p = interpolate(t, [0, Math.min(spread, durationInSeconds)], [0, 1], {extrapolateRight: 'clamp', easing: Easing.out(Easing.quad)});
	const band = Math.min(width, height) * 0.3; // bề dày vành
	const far = Math.hypot(Math.max(x, 1 - x) * width, Math.max(y, 1 - y) * height); // góc xa nhất
	const r = Math.min(width, height) * 0.12 + p * (far + band); // mép ngoài; cuối cùng ra hẳn khỏi khung
	const inner = Math.max(0, r - band);
	const at = `${x * 100}% ${y * 100}%`;
	if (p >= 1) return null;
	const ring = (soft: string, full: string) =>
		`radial-gradient(circle at ${at}, transparent ${inner}px, ${soft} ${inner + (r - inner) * 0.35}px, ${full} ${inner + (r - inner) * 0.65}px, transparent ${r}px)`;
	const mask = ring('rgba(0,0,0,0.6)', '#000');
	const dot = gap * 0.27;
	return (
		<div style={{position: 'absolute', inset: 0, overflow: 'hidden'}}>
			<div style={{position: 'absolute', inset: 0, opacity: 0.4, background: ring(color, color), filter: `blur(${gap}px)`}} />
			<div style={{
				position: 'absolute', inset: 0, maskImage: mask, WebkitMaskImage: mask,
				backgroundImage: `radial-gradient(circle, ${color} ${dot}px, transparent ${dot + 1.5}px)`, backgroundSize: `${gap}px ${gap}px`, backgroundPosition: 'center',
			}} />
		</div>
	);
};
