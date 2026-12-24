import React, {useId} from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Một cụm chữ, một kiểu. Xếp chồng nhiều cụm (font, cỡ, màu, giờ hiện khác nhau) = nhiều item, mỗi item một box.
type Props = {
	text: string;
	enter?: 'cut' | 'letters' | 'words' | 'blur' | 'whip';
	exit?: 'none' | 'fade' | 'slide' | 'drop' | 'whip';
	color?: string;
	font_size?: number;
	font_family?: string;
	align?: 'left' | 'center' | 'right';
	shadow?: boolean;
	glow?: boolean;
	stagger?: number;
};

const ENTER = {cut: {step: 0, len: 0}, letters: {step: 0.035, len: 0.25}, words: {step: 0.13, len: 0.25}, blur: {step: 0, len: 0.45}, whip: {step: 0, len: 0.5}};
const EXIT_SEC = 0.35;
const WHIP_OUT_SEC = 0.27;
const WHIP_EM = 1.5; // quãng trượt ngang
const JUSTIFY = {left: 'flex-start', center: 'center', right: 'flex-end'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const PhraseText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {text, enter = 'words', exit = 'fade', color = '#ffffff', font_size = 80, font_family, align = 'center', shadow = true, glow = false, stagger} = props;
	const {fps, height} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const id = `drop-${useId().replace(/[^\w-]/g, '')}`;
	const {step, len} = ENTER[enter];
	const appear = (n: number) => len ? interpolate(t, [n * (stagger ?? step), n * (stagger ?? step) + len], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)}) : 1;
	const out = exit === 'none' ? 0 : interpolate(t, [durationInSeconds - (exit === 'whip' ? WHIP_OUT_SEC : EXIT_SEC), durationInSeconds], [0, 1], clamp);

	const whole: React.CSSProperties = {};
	if (enter === 'blur') {
		const p = appear(0);
		whole.opacity = p;
		whole.filter = p < 1 ? `blur(${(1 - p) * font_size * 0.2}px)` : undefined;
		whole.transform = `scale(${1.1 - 0.1 * p})`;
	}
	let smear = 0; // độ nhoè ngang theo tốc độ trượt
	if (enter === 'whip') {
		const left = 1 - appear(0);
		smear = left ** 0.67;
		whole.transform = left > 0 ? `translateX(${-left * WHIP_EM}em)` : undefined;
	}
	if (exit === 'whip' && out > 0) {
		smear = out ** 1.5;
		whole.transform = `translateX(${out ** 2.5 * WHIP_EM}em)`;
	} else if (out > 0) { // hiệu ứng ra thay hẳn hiệu ứng vào
		whole.opacity = exit === 'drop' ? interpolate(out, [0.6, 1], [1, 0], clamp) : 1 - out;
		whole.transform = exit === 'slide' ? `translateX(${out * out * 2}em)` : exit === 'drop' ? `translateY(${out * out * height * 0.5}px)` : undefined;
		whole.filter = exit === 'drop' ? `url(#${id})` : undefined;
	}

	if (smear > 0.01) whole.filter = `url(#${id})`;
	if (glow) whole.filter = `${whole.filter ?? ''} drop-shadow(0 0 0.05em ${color}) drop-shadow(0 0 0.22em ${color})`;
	const neon: React.CSSProperties = glow ? { // ruột sáng dần vào giữa; đệm để dấu tiếng Việt không bị cắt màu
		color: 'transparent', padding: '0.25em 0.04em', margin: '-0.25em -0.04em', WebkitBackgroundClip: 'text', backgroundClip: 'text',
		backgroundImage: `linear-gradient(100deg, ${color}, ${interpolateColors(0.22, [0, 1], [color, '#ffffff'])} 60%, ${color})`,
	} : {};

	let n = 0;
	const piece = (s: string, key: number) => {
		const p = enter === 'letters' || enter === 'words' ? appear(n++) : 1;
		return <span key={key} style={{display: 'inline-block', opacity: p, transform: p < 1 ? `translateY(${(1 - p) * 0.4}em)` : undefined, ...neon}}>{s}</span>;
	};
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
			{(exit === 'drop' || smear > 0.01) && (
				<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
					<filter id={id} x="-0.5" y="-1" width="2" height="3"><feGaussianBlur stdDeviation={smear > 0.01 ? `${smear * font_size * 0.3} 0` : `0 ${out * font_size * 0.25}`} /></filter>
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
					textShadow: shadow && !glow ? '0 0.03em 0.12em rgba(0,0,0,0.55)' : undefined,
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
