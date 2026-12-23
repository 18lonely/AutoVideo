// Dùng chung cho các mẫu số liệu (CountUp, ProgressRing, BarChart, LineChart, BulletList).
import type {CSSProperties} from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

export type Look = {
	color?: string;
	accent_color?: string;
	font_size?: number;
	font_family?: string;
	stroke_width?: number;
	panel_color?: string;
};

/** Hàm cho biết tiến độ 0..1 của một đoạn chuyển động bắt đầu ở giây `at`, dài `len` giây. */
export const useProgress = () => {
	const t = useCurrentFrame() / useVideoConfig().fps;
	return (at: number, len: number, easing = Easing.out(Easing.cubic)) =>
		interpolate(t, [at, at + Math.max(0.01, len)], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing});
};

/** Chạy số xong trong nửa đầu item, để người xem kịp đọc kết quả. */
export const growTime = (grow: number | undefined, duration: number, fallback: number) => Math.min(grow ?? fallback, duration * 0.6);

export const decimalsOf = (v: number) => Math.min(3, (String(v).split('.')[1] ?? '').length);

export const formatNumber = (v: number, decimals: number, format: 'vi' | 'en' = 'vi') =>
	v.toLocaleString(format === 'en' ? 'en-US' : 'vi-VN', {minimumFractionDigits: decimals, maximumFractionDigits: decimals});

export const outline = (px: number): CSSProperties => (px ? {WebkitTextStroke: `${px}px #000`, paintOrder: 'stroke fill'} : {});

export const frameStyle = ({color = '#ffffff', font_family, font_size, panel_color}: Look, size: number): CSSProperties => ({
	width: '100%',
	height: '100%',
	boxSizing: 'border-box',
	display: 'flex',
	flexDirection: 'column',
	color,
	fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
	fontSize: font_size ?? size,
	fontWeight: 800,
	lineHeight: 1.2,
	fontVariantNumeric: 'tabular-nums', // số chạy không làm chữ rung ngang
	...(panel_color ? {background: panel_color, borderRadius: '0.6em', padding: '0.7em 0.8em'} : {}),
});
