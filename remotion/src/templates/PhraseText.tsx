import React, {useId} from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Một cụm chữ, một kiểu. Xếp chồng nhiều cụm (font, cỡ, màu, giờ hiện khác nhau) = nhiều item, mỗi item một box.
type Props = {
	text: string;
	enter?: 'cut' | 'letters' | 'words' | 'blur';
	exit?: 'none' | 'fade' | 'slide' | 'drop';
	color?: string;
	font_size?: number;
	font_family?: string;
	align?: 'left' | 'center' | 'right';
	shadow?: boolean;
	stagger?: number;
};

const ENTER = {cut: {step: 0, len: 0}, letters: {step: 0.035, len: 0.25}, words: {step: 0.13, len: 0.25}, blur: {step: 0, len: 0.45}};
const EXIT_SEC = 0.35;
const JUSTIFY = {left: 'flex-start', center: 'center', right: 'flex-end'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const PhraseText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {text, enter = 'words', exit = 'fade', color = '#ffffff', font_size = 80, font_family, align = 'center', shadow = true, stagger} = props;
	const {fps, height} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const id = `drop-${useId().replace(/[^\w-]/g, '')}`;
	const {step, len} = ENTER[enter];
	const appear = (n: number) => len ? interpolate(t, [n * (stagger ?? step), n * (stagger ?? step) + len], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)}) : 1;
	const out = exit === 'none' ? 0 : interpolate(t, [durationInSeconds - EXIT_SEC, durationInSeconds], [0, 1], clamp);

	const whole: React.CSSProperties = {};
	if (enter === 'blur') {
		const p = appear(0);
		whole.opacity = p;
		whole.filter = p < 1 ? `blur(${(1 - p) * font_size * 0.2}px)` : undefined;
		whole.transform = `scale(${1.1 - 0.1 * p})`;
	}
	if (out > 0) { // hiệu ứng ra thay hẳn hiệu ứng vào
		whole.opacity = exit === 'drop' ? interpolate(out, [0.6, 1], [1, 0], clamp) : 1 - out;
		whole.transform = exit === 'slide' ? `translateX(${out * out * 2}em)` : exit === 'drop' ? `translateY(${out * out * height * 0.5}px)` : undefined;
		whole.filter = exit === 'drop' ? `url(#${id})` : undefined;
	}

	let n = 0;
	const piece = (s: string, key: number) => {
		const p = enter === 'letters' || enter === 'words' ? appear(n++) : 1;
		return <span key={key} style={{display: 'inline-block', opacity: p, transform: p < 1 ? `translateY(${(1 - p) * 0.4}em)` : undefined}}>{s}</span>;
	};
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
			{exit === 'drop' && (
				<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
					<filter id={id} x="-0.05" y="-1" width="1.1" height="3"><feGaussianBlur stdDeviation={`0 ${out * font_size * 0.25}`} /></filter>
				</svg>
			)}
			<div
				style={{
					color,
					fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
					fontSize: font_size,
					fontWeight: font_family ? 400 : 800, // file font đã có sẵn độ đậm; đòi đậm hơn thì trình duyệt tự tô béo giả
					lineHeight: 1.15,
					textAlign: align,
					textShadow: shadow ? '0 0.03em 0.12em rgba(0,0,0,0.55)' : undefined,
					...whole,
				}}
			>
				{text.normalize('NFC').split('\n').map((line, li) => (
					<div key={li} style={{display: 'flex', flexWrap: 'wrap', justifyContent: JUSTIFY[align], columnGap: '0.28em'}}>
						{line.split(/\s+/).filter(Boolean).map((w, wi) =>
							enter === 'letters' ? <span key={wi} style={{whiteSpace: 'nowrap'}}>{Array.from(w).map(piece)}</span> : piece(w, wi),
						)}
					</div>
				))}
			</div>
		</div>
	);
};
