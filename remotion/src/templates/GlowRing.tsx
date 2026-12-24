import React from 'react';
import {interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Vòng sáng méo như giọt nước nở từ một điểm (thường là đầu chủ thể) rồi tan. Đặt trên chữ, dưới bản đã tách nền. Item không có box.
type Props = {x?: number; y?: number; size?: number; color?: string; line_color?: string; seed?: number};

const HOLD = 0.35;
const LIFE = 0.75;
const LAG = 0.1; // nét mảnh đi sau vòng dày
const POINTS = 240;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const GlowRing: React.FC<TemplateProps<Props>> = ({props}) => {
	const {x = 0.5, y = 0.4, size = 0.46, color = '#A77BFF', line_color = '#692AD8', seed = 1} = props;
	const {fps, width, height} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	if (t >= LIFE) return null;
	const grown = (at: number) => 1 - Math.exp(-7 * Math.max(0, at));
	const blob = (at: number, shape: string, calm = 1) => {
		const g = grown(at);
		const wild = calm * (1 - 0.65 * g); // càng nở càng tròn
		const waves = [[2, 0.14], [3, 0.11], [5, 0.03]].map(([k, a]) => [k, a * wild, random(`vòng|${seed}|${shape}|${k}`) * 2 * Math.PI]);
		const d = Array.from({length: POINTS}, (_, n) => {
			const a = (n / POINTS) * 2 * Math.PI;
			const r = size * width * g * (1 + waves.reduce((sum, [k, amp, phase]) => sum + amp * Math.cos(k * a + phase + t), 0));
			return `${(x * width + r * Math.sin(a)).toFixed(1)} ${(y * height - r * Math.cos(a)).toFixed(1)}`;
		});
		return `M${d.join('L')}Z`;
	};
	const fade = interpolate(t, [HOLD, LIFE], [1, 0], clamp);
	return (
		<svg width={width} height={height} style={{position: 'absolute', inset: 0}}>
			<path d={blob(t + 0.035, 'dày')} fill="none" stroke={color} strokeWidth={width * 0.07} opacity={fade * interpolate(t, [0, 0.1], [0.4, 1], clamp)} style={{filter: `blur(${width * 0.016}px)`}} />
			{t > LAG && <path d={blob((t - LAG) * 0.9, 'mảnh', 0.6)} fill="none" stroke={line_color} strokeWidth={width * 0.005} opacity={0.9 * fade * interpolate(t, [LAG, LAG + 0.12], [0.2, 1], clamp)} />}
		</svg>
	);
};
