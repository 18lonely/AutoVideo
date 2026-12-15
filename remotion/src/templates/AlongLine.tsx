import React from 'react';
import {useGsapTimeline} from '@remotion/gsap';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

type Point = [number, number];
type Keyframe = {t: number; from: Point; to: Point};

type Props = {
	text: string;
	path: Keyframe[];
	side?: 'above' | 'below';
	fill?: number;
	font_scale?: number;
	taper?: number;
	skew?: number;
	color?: string;
	stroke_width?: number;
	stroke_color?: string;
	font_family?: string;
	stagger?: number;
};

// Nội suy đường thẳng theo thời gian (giây trong item) giữa các keyframe — tính theo khung hình, không theo đồng hồ.
const lineAt = (path: Keyframe[], t: number): {from: Point; to: Point} => {
	const kfs = [...path].sort((a, b) => a.t - b.t);
	if (kfs.length === 1) return kfs[0];
	const times = kfs.map((k) => k.t);
	const at = (pick: (k: Keyframe) => number) =>
		interpolate(t, times, kfs.map(pick), {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	return {
		from: [at((k) => k.from[0]), at((k) => k.from[1])],
		to: [at((k) => k.to[0]), at((k) => k.to[1])],
	};
};

export const AlongLine: React.FC<TemplateProps<Props>> = ({props}) => {
	const {text, path, side = 'below', fill = 0.9, font_scale = 1.3, taper = 1, skew = -10, color = '#ffffff',
		stroke_width = 0, stroke_color = '#000000', font_family, stagger = 0.06} = props;
	const frame = useCurrentFrame();
	const {fps, width, height} = useVideoConfig();
	const {from, to} = lineAt(path, frame / fps);
	const x0 = from[0] * width;
	const y0 = from[1] * height;
	const dx = to[0] * width - x0;
	const dy = to[1] * height - y0;
	const length = Math.hypot(dx, dy);
	const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
	const chars = [...text];
	const n = Math.max(1, chars.length);
	const spacing = (length * fill) / n;
	const lead = (length * (1 - fill)) / 2;

	const scope = useGsapTimeline<HTMLDivElement>(
		({timeline, selector}) => {
			timeline.from(selector('[data-ch]'), {xPercent: -160, opacity: 0, duration: 0.45, ease: 'power3.out', stagger});
		},
		{dependencies: [text, stagger]},
	);

	return (
		<div ref={scope} style={{position: 'absolute', inset: 0}}>
			{chars.map((ch, i) => {
				const s = lead + spacing * (i + 0.5);
				const size = spacing * font_scale * interpolate(i, [0, Math.max(1, n - 1)], [1, taper]);
				const below = side === 'below';
				return (
					<div
						key={i}
						style={{
							position: 'absolute',
							left: x0 + (dx / length) * s,
							top: y0 + (dy / length) * s,
							transformOrigin: `50% ${below ? '0%' : '100%'}`,
							transform: `translate(-50%, ${below ? '0%' : '-100%'}) rotate(${angle}deg)`,
							fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
							fontWeight: 900,
							fontSize: size,
							lineHeight: 1,
							whiteSpace: 'pre',
						}}
					>
						<span
							data-ch
							style={{
								display: 'inline-block',
								color,
								transform: `skewX(${skew}deg)`,
								WebkitTextStroke: stroke_width ? `${stroke_width}px ${stroke_color}` : undefined,
								paintOrder: 'stroke fill',
							}}
						>
							{ch}
						</span>
					</div>
				);
			})}
		</div>
	);
};
