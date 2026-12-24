import React from 'react';
import {Easing, interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Một cụm lời gồm nhiều dòng. Mỗi từ (hoặc mỗi chữ cái, mỗi dòng) vào đúng lúc hát, cả cụm ra so le: vào và ra đều có chuyển động.
type Enter = 'rise' | 'flip' | 'swing' | 'pop' | 'slam' | 'drop' | 'slide';
type Exit = 'none' | 'fly' | 'flip' | 'shrink' | 'burst' | 'whip' | 'fall' | 'zoom' | 'dissolve';
type Row = {words: {t: string; s: number}[]; alt?: boolean; color?: string; scale?: number; x?: number; glow?: boolean; enter?: Enter; by?: 'letter' | 'word' | 'row'};
type Props = {
	rows: Row[];
	enter?: Enter;
	by?: 'letter' | 'word' | 'row';
	exit?: Exit;
	enter_len?: number;
	exit_len?: number;
	color?: string;
	font_size?: number;
	leading?: number;
	align?: 'left' | 'center' | 'right';
	font_family?: string;
	alt_font?: string;
};
type Look = {x?: number; y?: number; rx?: number; ry?: number; rz?: number; scale?: number; blur?: number; opacity?: number};

const LETTER_STEP = 0.028;
const FALLBACK = '"Segoe UI", Arial, sans-serif';
const JUSTIFY = {left: 'flex-start', center: 'center', right: 'flex-end'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const back = Easing.out(Easing.back(1.9));
const cubic = Easing.out(Easing.cubic);

/** p: 0 = chưa vào, 1 = đã đứng yên. Đơn vị dài là em. */
const enterLook = (kind: Enter, p: number, seed: string): Look => {
	const [c, b] = [cubic(p), back(p)];
	const opacity = interpolate(p, [0, 0.35], [0, 1], clamp);
	switch (kind) {
		case 'rise': return {y: (1 - c) * 1.1, blur: (1 - c) * 0.12, opacity};
		case 'flip': return {rx: (1 - b) * -100, y: (1 - c) * 0.35, opacity};
		case 'swing': return {ry: (1 - b) * 105, x: (1 - c) * -0.3, opacity};
		case 'pop': return {scale: b, rz: (1 - b) * (random(seed) > 0.5 ? 18 : -18), opacity};
		case 'slam': return {scale: 1 + (1 - Easing.out(Easing.exp)(p)) * 1.8, blur: (1 - c) * 0.16, opacity};
		case 'drop': return {y: (1 - b) * -1.3, rz: (1 - b) * (random(seed) - 0.5) * 40, opacity};
		case 'slide': return {x: (1 - c) * -1.6, blur: (1 - c) * 0.1, opacity};
	}
};

/** q: 0 = đang đứng yên, 1 = đã biến mất. spot: vị trí trong dòng, -1 (trái) đến 1 (phải). */
const exitLook = (kind: Exit, q: number, spot: number, seed: string): Look => {
	const e = q * q;
	const r = random(seed) - 0.5;
	const opacity = 1 - interpolate(q, [0.45, 1], [0, 1], clamp);
	switch (kind) {
		case 'fly': return {y: -1.5 * e, rz: r * 60 * e, opacity};
		case 'flip': return {rx: 100 * e, y: -0.3 * e, opacity};
		case 'shrink': return {scale: 1 - Easing.in(Easing.back(1.8))(q), rz: r * 40 * e};
		case 'burst': return {x: spot * 2.4 * e, y: (r * 3.2 - 0.4) * e, rz: r * 200 * e, scale: 1 + 0.35 * e, opacity};
		case 'whip': return {x: 2.6 * e, blur: 0.14 * q, opacity};
		case 'fall': return {y: 1.7 * e, rz: r * 70 * e, opacity};
		case 'zoom': return {scale: 1 + 1.5 * e, x: spot * 1.2 * e, blur: 0.12 * q, opacity};
		case 'dissolve': return {y: -0.45 * q, x: 0.25 * r * q, blur: 0.16 * q, opacity: 1 - q};
		case 'none': return {};
	}
};

const style = (a: Look, b: Look): React.CSSProperties => {
	const add = (k: 'x' | 'y' | 'rx' | 'ry' | 'rz' | 'blur') => (a[k] ?? 0) + (b[k] ?? 0);
	const [rx, ry] = [add('rx'), add('ry')];
	const blur = add('blur');
	return {
		display: 'inline-block',
		opacity: (a.opacity ?? 1) * (b.opacity ?? 1),
		transform: `${rx || ry ? 'perspective(6em) ' : ''}translate(${add('x')}em, ${add('y')}em) rotateX(${rx}deg) rotateY(${ry}deg) rotate(${add('rz')}deg) scale(${Math.max(0, (a.scale ?? 1) * (b.scale ?? 1))})`,
		filter: blur > 0.004 ? `blur(${blur}em)` : undefined,
	};
};

export const LyricText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {rows, enter = 'rise', by = 'word', exit = 'fly', enter_len = 0.3, exit_len = 0.3, color = '#ffffff', font_size = 140, leading = 1.06, align = 'center', font_family, alt_font} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const leave = durationInSeconds - exit_len;
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
			{rows.map((row, ri) => {
				const family = row.alt ? alt_font ?? font_family : font_family;
				const unit = row.by ?? by;
				const tint = row.color ?? color;
				const fill = row.glow ? `color-mix(in srgb, ${tint} 72%, white)` : tint; // ruột đèn neon sáng hơn quầng
				const total = Math.max(1, row.words.reduce((sum, w) => sum + Array.from(w.t).length, 0) - 1);
				let count = 0;
				return (
					<div
						key={ri}
						style={{
							display: 'flex', justifyContent: JUSTIFY[align], columnGap: '0.26em', whiteSpace: 'pre', color: fill, fontSize: font_size * (row.scale ?? 1), lineHeight: leading,
							fontFamily: family ?? FALLBACK, fontWeight: family ? 400 : 800, transform: row.x ? `translateX(${row.x}em)` : undefined,
							filter: row.glow ? `drop-shadow(0 0 0.05em ${tint}) drop-shadow(0 0 0.22em ${tint})` : 'drop-shadow(0 0.03em 0.09em rgba(0,0,0,0.5))',
						}}
					>
						{row.words.map((w, wi) => {
							const at = unit === 'row' ? row.words[0].s : w.s;
							const chars = Array.from(w.t.normalize('NFC'));
							const pieces = unit === 'letter' && !row.alt ? chars : [w.t.normalize('NFC')]; // font viết tay nối nét: không tách chữ cái
							return (
								<span key={wi} style={{display: 'inline-block'}}>
									{pieces.map((ch, ci) => {
										const spot = ((count + (pieces.length > 1 ? 0 : (chars.length - 1) / 2)) / total) * 2 - 1;
										count += pieces.length > 1 ? 1 : chars.length;
										const seed = `${ri}-${wi}-${ci}-${ch}`;
										const begin = at + ci * LETTER_STEP;
										const p = interpolate(t, [begin, begin + enter_len], [0, 1], clamp);
										const lag = exit_len * 0.4 * ((spot + 1) / 2);
										const q = exit === 'none' ? 0 : interpolate(t, [leave + lag, leave + lag + exit_len * 0.6], [0, 1], clamp);
										return <span key={ci} style={style(enterLook(row.enter ?? enter, p, seed), exitLook(exit, q, spot, seed))}>{ch}</span>;
									})}
								</span>
							);
						})}
					</div>
				);
			})}
		</div>
	);
};
