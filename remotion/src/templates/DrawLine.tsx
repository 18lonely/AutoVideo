import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Một nét bút tự vẽ qua các điểm đã cho. Toạ độ tính trên toàn khung nên item không có box.
type Point = [number, number];
type Props = {points: Point[]; color?: string; width?: number; draw?: number};

const FADE_SEC = 0.35;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Đường cong mềm đi qua mọi điểm (Catmull-Rom đổi sang Bézier). */
const curve = (p: Point[]) => {
	const at = (n: number) => p[Math.max(0, Math.min(p.length - 1, n))];
	return p.slice(1).reduce((d, end, n) => {
		const [a, b, c] = [at(n - 1), at(n), at(n + 2)];
		return `${d} C ${b[0] + (end[0] - a[0]) / 6} ${b[1] + (end[1] - a[1]) / 6} ${end[0] - (c[0] - b[0]) / 6} ${end[1] - (c[1] - b[1]) / 6} ${end[0]} ${end[1]}`;
	}, `M ${p[0][0]} ${p[0][1]}`);
};

export const DrawLine: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {fps, width, height} = useVideoConfig();
	const {points, color = '#DA33E3', width: thick = width * 0.034, draw = 0.45} = props;
	const t = useCurrentFrame() / fps;
	const p = interpolate(t, [0, draw], [0, 1], {...clamp, easing: Easing.inOut(Easing.quad)});
	return (
		<svg
			width={width} height={height}
			style={{position: 'absolute', inset: 0, opacity: interpolate(t, [durationInSeconds - FADE_SEC, durationInSeconds], [1, 0], clamp), filter: `drop-shadow(0 ${thick * 0.12}px ${thick * 0.2}px rgba(0,0,0,0.25))`}}
		>
			{p > 0 && <path d={curve(points.map(([x, y]) => [x * width, y * height]))} fill="none" stroke={color} strokeWidth={thick} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1 2" strokeDashoffset={1 - p} />}
		</svg>
	);
};
