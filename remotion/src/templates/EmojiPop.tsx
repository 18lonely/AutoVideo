import React from 'react';
import {Easing, interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Emoji vector (font màu có sẵn của máy) làm hình dán: vào nảy, đung đưa theo phách, ra có chuyển động. `count` > 1: một đàn nhỏ bay lên.
type Props = {
	icon: string;
	enter?: 'pop' | 'drop' | 'spin' | 'fly';
	exit?: 'shrink' | 'fly' | 'fall' | 'spin';
	idle?: 'wiggle' | 'pulse' | 'float' | 'none';
	beat?: number;
	beat_at?: number;
	tilt?: number;
	count?: number;
	outline?: number;
};

const IN_SEC = 0.32;
const OUT_SEC = 0.24;
const FONT = '"Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const EmojiPop: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {icon, enter = 'pop', exit = 'shrink', idle = 'wiggle', beat = 0.5, beat_at = 0, tilt = 0, count = 1, outline = 0.035} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const ring = outline ? [0, 1, 2, 3].map((n) => `drop-shadow(${(Math.cos((n * Math.PI) / 2) * outline).toFixed(4)}em ${(Math.sin((n * Math.PI) / 2) * outline).toFixed(4)}em 0 #fff)`) : [];
	const face = (size: string, style: React.CSSProperties, key?: number) => (
		<div key={key} style={{position: 'absolute', fontFamily: FONT, lineHeight: 1, fontSize: size, ...style}}>{icon}</div>
	);
	if (count > 1) {
		return (
			<div style={{position: 'relative', width: '100%', height: '100%', containerType: 'size'}}>
				{Array.from({length: count}, (_, n) => {
					const r = (k: string) => random(`${icon}-${n}-${k}`);
					const life = Math.min(durationInSeconds, 0.8 + r('life') * 0.3);
					const p = (t - (n / count) * (durationInSeconds - life)) / life;
					if (p <= 0 || p >= 1) return null;
					return face(`${14 + r('size') * 12}cqmin`, {
						left: `${4 + ((n * 0.618) % 1) * 80}%`, top: `${85 - p * 85}%`, opacity: interpolate(p, [0, 0.15, 0.7, 1], [0, 1, 1, 0]),
						transform: `translateX(${Math.sin(p * 6 + r('w') * 6) * 0.35}em) rotate(${(r('turn') - 0.5) * 50}deg) scale(${interpolate(p, [0, 0.2], [0.3, 1], clamp)})`,
					}, n);
				})}
			</div>
		);
	}
	const p = interpolate(t, [0, IN_SEC], [0, 1], clamp);
	const b = Easing.out(Easing.back(2.4))(p);
	const q = interpolate(t, [durationInSeconds - OUT_SEC, durationInSeconds], [0, 1], clamp);
	const e = q * q;
	const beats = (t - beat_at) / beat;
	const kick = Math.exp(-5 * (beats - Math.floor(beats))); // dội mạnh đúng phách rồi lắng
	const side = Math.floor(beats) % 2 ? 1 : -1;
	const x = (enter === 'fly' ? (1 - b) * -1.6 : 0) + (exit === 'fly' ? 1.4 * e : 0);
	const y = (enter === 'drop' ? (1 - b) * -1.8 : 0) + (idle === 'float' ? Math.sin(t * 4) * 0.06 : 0) + (exit === 'fly' ? -1.4 * e : exit === 'fall' ? 1.8 * e : 0);
	const turn = tilt + (enter === 'spin' ? (1 - b) * -200 : 0) + (idle === 'wiggle' ? side * kick * 13 : 0) + (exit === 'spin' ? 200 * e : 0);
	const scale = (enter === 'pop' || enter === 'spin' ? b : 1) * (idle === 'pulse' ? 1 + 0.2 * kick : 1) * (exit === 'shrink' || exit === 'spin' ? 1 - Easing.in(Easing.back(1.8))(q) : 1);
	return (
		<div style={{position: 'relative', width: '100%', height: '100%', containerType: 'size'}}>
			{face('78cqmin', {
				left: '50%', top: '50%',
				opacity: interpolate(p, [0, 0.3], [0, 1], clamp) * (1 - interpolate(q, [0.6, 1], [0, 1], clamp)),
				transform: `translate(-50%, -50%) translate(${x}em, ${y}em) rotate(${turn}deg) scale(${Math.max(0, scale)})`,
				filter: [...ring, 'drop-shadow(0 0.04em 0.06em rgba(0,0,0,0.45))'].join(' '),
			})}
		</div>
	);
};
