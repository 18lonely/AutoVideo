import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Phụ đề tô sáng từng từ theo nhịp nói (karaoke). Mốc từ lấy từ transcript.json, tính theo giây trong item.
// Dùng useCurrentFrame thay vì GSAP: mỗi khung chỉ cần biết từ nào đang được nói.
type Word = {t: string; s: number; e: number};
type Props = {
	words: Word[];
	color?: string;
	active_color?: string;
	active_scale?: number;
	font_size?: number;
	font_family?: string;
	stroke_width?: number;
	uppercase?: boolean;
	mode?: 'karaoke' | 'phrase' | 'single';
	highlight?: string[];
	shadow?: boolean;
};

const clean = (s: string) => s.toLowerCase().replace(/[.,!?;:"'“”()]/g, '').trim();

/** Giây mỗi từ đổi màu: cả cụm trong `highlight` đổi cùng lúc với từ đầu của cụm. Từ ngoài cụm: Infinity. */
const phraseTimes = (words: Word[], highlight: string[]) => {
	const at = words.map(() => Infinity);
	const text = words.map((w) => clean(w.t));
	for (const h of highlight.map(clean).filter(Boolean)) {
		for (let i = 0; i < words.length; i++) {
			for (let j = i; j < words.length; j++) {
				if (text.slice(i, j + 1).join(' ') === h) at.fill(words[i].s, i, j + 1);
			}
		}
	}
	return at;
};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const WordCaption: React.FC<TemplateProps<Props>> = ({props}) => {
	const {words, color = '#ffffff', active_color = '#FFD60A', active_scale = 1.15, font_size = 64, font_family,
		stroke_width = 10, uppercase = false, mode = 'karaoke', highlight = [], shadow = false} = props;
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const t = frame / fps;
	const enter = spring({frame, fps, config: {damping: 14, stiffness: 220}, durationInFrames: Math.round(0.25 * fps)});
	const single = mode === 'single'; // mỗi lúc một từ, bật thẳng ở cùng một chỗ
	const phrase = mode === 'phrase' || single ? phraseTimes(words, highlight) : null; // dòng đứng yên, chỉ đổi màu cụm quan trọng
	// Từ đang nói: từ cuối cùng đã bắt đầu (giữ sáng cả lúc ngắt hơi giữa hai từ)
	let active = -1;
	words.forEach((w, i) => {
		if (t >= w.s) active = i;
	});
	return (
		<div
			style={{
				width: '100%',
				height: '100%',
				display: 'flex',
				flexWrap: 'wrap',
				justifyContent: 'center',
				alignContent: 'center',
				columnGap: '0.38em',
				rowGap: '0.05em',
				fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
				fontSize: font_size,
				fontWeight: 800,
				lineHeight: 1.15,
				textAlign: 'center',
				transform: phrase ? undefined : `scale(${interpolate(enter, [0, 1], [0.82, 1])})`,
				opacity: phrase ? 1 : interpolate(enter, [0, 1], [0, 1], clamp),
				textShadow: shadow ? '0 0.03em 0.12em rgba(0,0,0,0.55)' : undefined,
			}}
		>
			{words.map((w, i) => {
				if (single && i !== active) return null;
				const on = phrase ? t >= phrase[i] : i === active;
				const pop = on && !phrase ? spring({frame: frame - Math.round(w.s * fps), fps, config: {damping: 10, stiffness: 260}}) : 0;
				return (
					<span
						key={i}
						style={{
							display: 'inline-block',
							color: on ? active_color : color,
							transform: `scale(${on ? interpolate(pop, [0, 1], [1, active_scale]) : 1})`,
							WebkitTextStroke: stroke_width ? `${stroke_width}px #000` : undefined,
							paintOrder: 'stroke fill',
							textTransform: uppercase ? 'uppercase' : undefined,
						}}
					>
						{w.t}
					</span>
				);
			})}
		</div>
	);
};
