import React from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Cụm chữ 3 tầng so le: câu dẫn mảnh ở trên, từ chính đậm chuyển màu ngang ở giữa, phần đuôi hẹp ở dưới bên phải.
type Props = {
	text: string;
	lead?: string;
	tail?: string;
	times?: number[];
	stagger?: number;
	reveal?: 'tilt' | 'block';
	side_color?: string;
	mid_color?: string;
	lead_color?: string;
	tail_color?: string;
	font_size?: number;
	font_family?: string;
	lead_font?: string;
	tail_font?: string;
};

const TILT_SEC = 0.15;
const BLOCK_SEC = 0.08; // khối sáng đứng trước khi thành chữ
const LETTER_SEC = 0.25;
const LEAD = 0.57; // cỡ so với tầng chính
const TAIL = 0.84;
const FALLBACK = '"Segoe UI", Arial, sans-serif';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const wordsOf = (s?: string) => (s ?? '').normalize('NFC').split(/\s+/).filter(Boolean);

export const StackText: React.FC<TemplateProps<Props>> = ({props}) => {
	const {text, lead, tail, times = [], stagger = 0.2, reveal = 'tilt', side_color = '#3BCCE4', mid_color = '#9AFCF3',
		lead_color = '#ffffff', tail_color = '#ffffff', font_size = 100, font_family, lead_font, tail_font} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const rows = [wordsOf(lead), wordsOf(text), wordsOf(tail)];
	// giây hiện của từ thứ n, đếm liền từ tầng trên xuống; thiếu mốc thì cách từ trước `stagger` giây
	const starts: number[] = [];
	rows.flat().forEach((_, n) => starts.push(times[n] ?? (n ? starts[n - 1] + stagger : 0)));
	const ease = (at: number, len: number) => interpolate(t, [at, at + len], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});

	const tilted = (at: number, n: number): React.CSSProperties => {
		const p = ease(at, TILT_SEC);
		return {display: 'inline-block', opacity: t < at ? 0 : 1, transform: p < 1 ? `translateY(${(1 - p) * 0.14}em) rotate(${(1 - p) * (n % 2 ? -7 : 7)}deg)` : undefined};
	};

	// Màu chuyển ngang cả dòng: mỗi từ nhận đúng đoạn màu ở vị trí của nó
	const chars = rows[1].join(' ').length;
	const tone = (x: number) => interpolateColors(x, [0, 0.5, 1], [side_color, mid_color, side_color]);
	let passed = 0;
	const main = rows[1].map((w, i) => {
		const n = rows[0].length + i;
		const [a, b] = [passed / chars, (passed + w.length) / chars];
		passed += w.length + 1;
		const mid = a < 0.5 && b > 0.5 ? `, ${mid_color} ${((0.5 - a) / (b - a)) * 100}%` : '';
		const solid = reveal === 'block' && t >= starts[n] && t < starts[n] + BLOCK_SEC;
		return (
			<span key={i} style={{position: 'relative', ...(reveal === 'block' ? {display: 'inline-block', opacity: t < starts[n] ? 0 : 1} : tilted(starts[n], n))}}>
				<span style={{
					display: 'inline-block', padding: '0.25em 0.04em', margin: '-0.25em -0.04em', // chừa chỗ cho dấu tiếng Việt
					color: 'transparent', backgroundImage: `linear-gradient(to right, ${tone(a)}${mid}, ${tone(b)})`, WebkitBackgroundClip: 'text', backgroundClip: 'text', opacity: solid ? 0 : 1,
				}}>{w}</span>
				{solid ? <span style={{position: 'absolute', inset: '0.08em -0.04em', background: mid_color, boxShadow: `0 0 0.5em ${side_color}`}} /> : null}
			</span>
		);
	});

	const row: React.CSSProperties = {display: 'flex', columnGap: '0.26em', whiteSpace: 'pre', lineHeight: 1};
	const face = (family?: string, weight = 800): React.CSSProperties => ({fontFamily: family ?? FALLBACK, fontWeight: family ? 400 : weight});
	const shade = '0 0.03em 0.14em rgba(0,0,0,0.35)';
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: font_size}}>
			<div style={{display: 'flex', flexDirection: 'column'}}>
				{rows[0].length ? (
					<div style={{...row, ...face(lead_font, 400), fontSize: `${LEAD}em`, marginLeft: '1.1em', color: lead_color, textShadow: shade}}>
						{rows[0].map((w, n) => <span key={n} style={tilted(starts[n], n)}>{w}</span>)}
					</div>
				) : null}
				<div style={{...row, ...face(font_family), marginTop: '0.12em', filter: 'drop-shadow(0 0.03em 0.05em rgba(0,0,0,0.3))'}}>{main}</div>
				{rows[2].length ? (
					<div style={{...row, ...face(tail_font), fontSize: `${TAIL}em`, marginTop: '0.12em', marginRight: '0.5em', alignSelf: 'flex-end', color: tail_color, textShadow: shade}}>
						{rows[2].map((w, i) => {
							const at = starts[rows[0].length + rows[1].length + i];
							return (
								<span key={i} style={{display: 'inline-block'}}>
									{Array.from(w).map((c, k) => { // từng chữ cái hiện giãn rộng rồi co khít
										const from = at + k * 0.03;
										return <span key={k} style={{display: 'inline-block', opacity: ease(from, 0.1), transform: `translateX(${(1 - ease(from, LETTER_SEC)) * k * 0.22}em)`}}>{c}</span>;
									})}
								</span>
							);
						})}
					</div>
				) : null}
			</div>
		</div>
	);
};
