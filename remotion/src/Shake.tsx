import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Shake} from './types';

const FADE_SEC = 0.14; // mỗi cú giật lắng xuống còn khoảng 1/3 sau chừng này giây
const TURN_DEG = 0.9;

// Giật cả khung hình theo nhạc: mỗi cú trống khung dời, nghiêng, uốn thành sóng ngang rồi lắng nhanh.
// Khung được phóng nhẹ cùng lúc để mép không bao giờ hở nền.
export const ShakeFrame: React.FC<{shake: Shake; background: string; children: React.ReactNode}> = ({shake, background, children}) => {
	const {fps, width, height} = useVideoConfig();
	const frame = useCurrentFrame();
	const {hits, move = 0.018, wave = 0.022} = shake;
	const n = hits.filter((h) => Math.round(h[0] * fps) <= frame).length - 1; // cú gần nhất đã xảy ra
	const since = n < 0 ? 0 : (frame - Math.round(hits[n][0] * fps)) / fps;
	const power = n < 0 ? 0 : hits[n][1] * Math.exp(-since / FADE_SEC);
	const inner = <AbsoluteFill style={{backgroundColor: background}}>{children}</AbsoluteFill>;
	if (power < 0.02) return <AbsoluteFill>{inner}</AbsoluteFill>;

	const side = n % 2 ? -1 : 1; // cú sau giật ngược phía cú trước
	const swing = side * power * Math.cos(2 * Math.PI * 9 * since);
	const cover = 2 * move + 3 * wave + 2 * Math.sin((TURN_DEG * Math.PI) / 180) * (height / width);
	const transform = `translate(${swing * move * width}px, ${-swing * move * 0.6 * width}px) rotate(${swing * TURN_DEG}deg) scale(${1 + power * cover})`;
	return (
		<AbsoluteFill style={{transform}}>
			<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
				<filter id="shake-wave" x="0" y="0" width="1" height="1" colorInterpolationFilters="sRGB">
					<feTurbulence type="fractalNoise" baseFrequency={`0 ${7 / height}`} numOctaves={1} seed={n + 1} />
					<feColorMatrix values="1 0 0 0 0  0 0 0 0 0.5  0 0 0 0 0  0 0 0 0 1" result="wave" />
					<feDisplacementMap in="SourceGraphic" in2="wave" scale={(swing * wave * width) / 0.2} xChannelSelector="R" yChannelSelector="G" />
				</filter>
			</svg>
			<AbsoluteFill style={{filter: wave ? 'url(#shake-wave)' : undefined}}>{inner}</AbsoluteFill>
		</AbsoluteFill>
	);
};
