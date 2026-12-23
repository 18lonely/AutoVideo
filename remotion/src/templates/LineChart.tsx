import React from 'react';
import {Easing} from 'remotion';
import {decimalsOf, formatNumber, frameStyle, growTime, outline, useProgress, type Look} from './shared';
import type {TemplateProps} from './types';

type Props = Look & {
	labels: string[];
	values: number[];
	title?: string;
	prefix?: string;
	suffix?: string;
	line_width?: number;
	grow?: number;
	number_format?: 'vi' | 'en';
};

const MAX_LABELS = 6;

export const LineChart: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {labels, values, title, prefix = '', suffix = '', line_width = 10, grow, number_format, accent_color = '#FFD60A', font_size = 40, stroke_width = 0} = props;
	const p = useProgress();
	// Trục luôn gồm số 0 để độ dốc không bị phóng đại
	const low = Math.min(0, ...values);
	const span = Math.max(0, ...values) - low || 1;
	const last = values.length - 1;
	const pts = values.map((v, i) => ({x: last ? (100 * i) / last : 50, y: 100 - (100 * (v - low)) / span}));
	const at = p(0.2, growTime(grow, durationInSeconds, 1.6), Easing.inOut(Easing.quad)) * last;
	const i = Math.min(last, Math.floor(at + 1e-6));
	const next = pts[Math.min(last, i + 1)];
	const tip = {x: pts[i].x + (next.x - pts[i].x) * (at - i), y: pts[i].y + (next.y - pts[i].y) * (at - i)};
	const line = [...pts.slice(0, i + 1), tip].map((q) => `${q.x},${q.y}`).join(' ');
	const decimals = Math.max(...values.map(decimalsOf));
	const step = Math.ceil(labels.length / MAX_LABELS);
	// Nhãn đầu/cuối và số ở đầu nét không tràn ra ngoài khung
	const shift = (x: number) => `translateX(${-x}%)`;
	return (
		<div style={{...frameStyle({...props, font_size}, 40), opacity: p(0, 0.25)}}>
			{title ? <div style={{fontSize: '1.3em', fontWeight: 900, ...outline(stroke_width)}}>{title}</div> : null}
			<div style={{position: 'relative', flex: 1, minHeight: 0, marginTop: '2.2em', borderBottom: '3px solid rgba(128,128,128,0.6)'}}>
				<svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', overflow: 'visible'}}>
					<polygon points={`${pts[0].x},100 ${line} ${tip.x},100`} fill={accent_color} opacity={0.18} />
					<polyline points={line} fill="none" stroke={accent_color} strokeWidth={line_width} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
				</svg>
				<div style={{position: 'absolute', left: `${tip.x}%`, top: `${tip.y}%`, width: line_width * 2.6, height: line_width * 2.6, borderRadius: '50%',
					background: accent_color, transform: 'translate(-50%, -50%)'}} />
				{/* Chỉ hiện số thật của mốc đã đi qua, không bịa số ở giữa hai mốc */}
				<div style={{position: 'absolute', left: `${tip.x}%`, top: `${tip.y}%`, fontSize: '1.25em', whiteSpace: 'nowrap', color: accent_color,
					transform: `${shift(tip.x)} translateY(-1.5em)`, ...outline(stroke_width)}}>{prefix}{formatNumber(values[i], decimals, number_format)}{suffix}</div>
			</div>
			<div style={{position: 'relative', height: '1.5em', marginTop: '0.3em', fontSize: '0.8em'}}>
				{labels.map((name, k) => ((last - k) % step ? null : (
					<span key={k} style={{position: 'absolute', left: `${pts[k].x}%`, transform: shift(pts[k].x), whiteSpace: 'nowrap', ...outline(stroke_width)}}>{name}</span>
				)))}
			</div>
		</div>
	);
};
