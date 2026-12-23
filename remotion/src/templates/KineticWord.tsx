// Một từ lớn "diễn" đúng nghĩa của nó: DỌC kéo cao lên, NGANG kéo rộng ra, CÂN BẰNG đung đưa rồi đứng yên...
import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

export type Act = 'slam' | 'tall' | 'wide' | 'turn' | 'balance' | 'stretch' | 'split';
export type WordProps = {
	text: string;
	act?: Act;
	fall?: number; // giây (tính từ lúc chữ vào) các chữ cái rơi xuống
	font_size?: number;
	color?: string;
	depth_color?: string;
	align?: 'left' | 'center' | 'right';
	font_family?: string;
};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const back = Easing.out(Easing.back(1.7));

/** t: giây kể từ lúc chữ vào. dur: chữ ở lại bao lâu (0,25 giây cuối dùng để ra). */
export const Word: React.FC<WordProps & {t: number; dur: number}> = ({
	text, act = 'slam', fall, font_size = 220, color = '#F3F6EC', depth_color = '#07201B', align = 'left', font_family, t, dur,
}) => {
	const p = (at: number, len: number, easing: (n: number) => number = Easing.out(Easing.cubic)) => interpolate(t, [at, at + len], [0, 1], {...clamp, easing});
	const out = p(dur - 0.25, 0.25, Easing.in(Easing.cubic));
	const whole: string[] = [];
	let gap = 0;
	if (act === 'slam') whole.push(`scale(${interpolate(p(0, 0.22, Easing.in(Easing.quad)), [0, 1], [2.4, 1])}) rotate(${-3 * p(0.22, 0.2, back)}deg)`);
	if (act === 'tall') whole.push(`scale(1, ${interpolate(p(0, 0.7, back), [0, 1], [0.1, 1.5])})`);
	if (act === 'wide') whole.push(`scale(${interpolate(p(0, 0.7, back), [0, 1], [0.1, 1.5])}, 1)`);
	if (act === 'balance') whole.push(`rotate(${14 * Math.cos(t * 6) * Math.exp(-t * 1.6)}deg)`);
	if (act === 'stretch') whole.push(`scale(${1 + 0.28 * Math.sin(t * 2.6) * p(0, 0.5)}, ${1 - 0.14 * Math.sin(t * 2.6) * p(0, 0.5)})`);
	if (act === 'split') gap = 0.16 * p(0.35, 0.5, back);
	const layers = Math.max(4, Math.round(font_size / 18)); // bề dày của khối chữ
	const shadow = Array.from({length: layers}, (_, i) => `${i + 1}px ${i + 1}px 0 ${depth_color}`).join(',');
	const letters = act === 'turn' || act === 'split' || act === 'balance' || act === 'stretch';
	let n = 0;
	return (
		<div style={{
			fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif', fontWeight: font_family ? 400 : 900, fontSize: font_size, lineHeight: 1.08, color, textAlign: align,
			whiteSpace: 'nowrap', textShadow: shadow, opacity: 1 - out, transformOrigin: `${align === 'left' ? '0%' : align === 'right' ? '100%' : '50%'} ${act === 'tall' ? '100%' : '50%'}`,
			transform: `${whole.join(' ')} translateY(${out * -0.25}em)`,
		}}>
			{text.normalize('NFC').split('\n').map((line, li) => (
				<div key={li} style={{perspective: font_size * 4}}>
					{Array.from(line).map((ch, i) => {
						const k = n++;
						const enter = letters ? p(k * 0.035, 0.45, back) : 1;
						const parts: string[] = [];
						if (letters) parts.push(act === 'turn' ? `rotateY(${(1 - enter) * -100}deg)` : `translateY(${(1 - enter) * 0.7}em)`);
						let alpha = letters ? Math.min(1, enter * 2) : p(0, 0.08);
						if (fall !== undefined && t > fall) { // mỗi chữ cái rơi lệch nhịp, xoay mỗi hướng khác nhau
							const s = Math.max(0, t - fall - (k % 4) * 0.06);
							parts.push(`translateY(${s * s * 6}em) rotate(${(k % 2 ? 1 : -1) * s * (60 + (k % 3) * 45)}deg)`);
							alpha *= interpolate(s, [0.35, 0.7], [1, 0], clamp);
						}
						return <span key={i} style={{display: 'inline-block', whiteSpace: 'pre', marginRight: `${gap}em`, opacity: alpha, transform: parts.join(' ') || undefined}}>{ch}</span>;
					})}
				</div>
			))}
		</div>
	);
};

export const KineticWord: React.FC<TemplateProps<WordProps>> = ({props, durationInSeconds}) => {
	const {fps} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
			<Word {...props} t={t} dur={durationInSeconds} />
		</div>
	);
};
