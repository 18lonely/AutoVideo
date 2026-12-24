import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Lời bài hát uốn sóng: từng từ bật lên đúng lúc hát tới, cả câu lượn sóng chạy ngang, mỗi phách sóng dội mạnh rồi lắng.
type Word = {t: string; s: number};
type Props = {
	words: Word[];
	beat: number;
	beat_at?: number;
	color?: string;
	active_color?: string;
	font_size?: number;
	font_family?: string;
	stroke_width?: number;
	amplitude?: number;
};

const POP_SEC = 0.2;
const LETTERS = 9; // số chữ cái trên một bước sóng
const REST = 0.55; // phần sóng còn lại giữa hai phách
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const WaveText: React.FC<TemplateProps<Props>> = ({props}) => {
	const {words, beat, beat_at = 0, color = '#ffffff', active_color = '#FFD60A', font_size = 100, font_family, stroke_width = 10, amplitude = 0.22} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const beats = (t - beat_at) / beat;
	const kick = REST + (1 - REST) * Math.exp(-4 * (beats - Math.floor(beats)));
	const active = words.filter((w) => t >= w.s - 1e-3).length - 1;

	// Vẽ hai lớp giống hệt nhau: viền ở dưới, ruột ở trên, để viền chữ sau không đè lên ruột chữ trước.
	const layer = (outline: boolean) => {
		let n = 0;
		return (
			<div style={{position: 'absolute', inset: 0, display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignContent: 'center', columnGap: '0.3em', rowGap: '0.17em'}}>
				{words.map((w, wi) => (
					<span key={wi} style={{whiteSpace: 'nowrap', opacity: wi <= active ? 1 : 0, color: outline ? '#000' : wi === active ? active_color : color}}>
						{Array.from(w.t.normalize('NFC')).map((ch, ci) => {
							const angle = 2 * Math.PI * (n++ / LETTERS - beats / 2);
							const at = w.s + ci * 0.015;
							const p = interpolate(t, [at, at + POP_SEC], [0, 1], {...clamp, easing: Easing.out(Easing.back(2.2))});
							const y = -Math.sin(angle) * amplitude * kick + (1 - p) * 0.7;
							return (
								<span
									key={ci}
									style={{
										display: 'inline-block',
										transform: `translateY(${y}em) rotate(${-Math.cos(angle) * kick * amplitude * 60}deg) scale(${0.5 + 0.5 * p})`,
										WebkitTextStroke: outline && stroke_width ? `${stroke_width}px #000` : undefined,
									}}
								>
									{ch}
								</span>
							);
						})}
					</span>
				))}
			</div>
		);
	};
	return (
		<div
			style={{
				position: 'relative', width: '100%', height: '100%', fontSize: font_size, lineHeight: 1.15, fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
				fontWeight: font_family ? 400 : 800, filter: 'drop-shadow(0 0.04em 0.08em rgba(0,0,0,0.5))',
			}}
		>
			{stroke_width > 0 && layer(true)}
			{layer(false)}
		</div>
	);
};
