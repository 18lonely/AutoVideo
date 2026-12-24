import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Màn nhoè phủ mọi track nằm dưới nó. tone light/dark: thêm lớp màu và mảng xanh trôi chậm để đặt câu chốt lên trên;
// tone none: chỉ nhoè, đặt bản tách nền của người ở track trên thì thành nền nhoè, người nét.
type Props = {tone?: 'none' | 'light' | 'dark'; blur?: number; tint?: number; fade_in?: number; fade_out?: number};

const TINT = {none: '', light: '#E4E9F0', dark: '#101E4E'};
const BLOB = {none: '', light: '#78B4FC', dark: '#2A5BE0'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const BlurVeil: React.FC<TemplateProps<Props>> = ({props, durationInSeconds: d}) => {
	const {tone = 'none', blur = tone === 'none' ? 26 : 46, tint = 0.72, fade_in = 0.25, fade_out = 0.2} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const p = Math.min(fade_in ? interpolate(t, [0, fade_in], [0, 1], clamp) : 1, fade_out ? interpolate(t, [d - fade_out, d], [1, 0], clamp) : 1);
	const blob = (x: number, y: number, size: number) => `radial-gradient(circle at ${x}% ${y}%, ${BLOB[tone]}B0, ${BLOB[tone]}00 ${size}%)`;
	const filter = `blur(${p * blur}px)`;
	return (
		<>
			<div style={{position: 'absolute', inset: 0, backdropFilter: filter, WebkitBackdropFilter: filter}} />
			{tone !== 'none' ? (
				<>
					<div style={{position: 'absolute', inset: 0, background: TINT[tone], opacity: p * tint}} />
					<div style={{position: 'absolute', inset: 0, opacity: p * 0.7, backgroundImage: [blob(18 + 7 * Math.sin(t * 0.9), 27 + 3 * Math.cos(t * 0.7), 24), blob(84 + 5 * Math.cos(t * 0.8), 68 + 5 * Math.sin(t), 28)].join(',')}} />
				</>
			) : null}
		</>
	);
};
