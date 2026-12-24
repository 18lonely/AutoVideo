import React, {useId} from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Từng từ trồi từ dưới lên rồi xếp khít thành chồng; từ mới vào đẩy các từ trước nhích lên để cả chồng luôn ở giữa box.
type Row = {t: string; s: number; color?: string; scale?: number; alt?: boolean};
type Props = {
	words: Row[];
	color?: string;
	font_size?: number;
	leading?: number;
	align?: 'left' | 'center' | 'right';
	font_family?: string;
	alt_font?: string;
};

const RISE_SEC = 0.4;
const RISE_EM = 2; // quãng trồi lên, theo cỡ chữ của từ
const FALLBACK = '"Segoe UI", Arial, sans-serif';
const JUSTIFY = {left: 'flex-start', center: 'center', right: 'flex-end'}; // chữ rộng hơn box vẫn giữ đúng lề
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const RiseStack: React.FC<TemplateProps<Props>> = ({props}) => {
	const {words, color = '#ffffff', font_size = 110, leading = 0.9, align = 'center', font_family, alt_font} = props;
	const t = useCurrentFrame() / useVideoConfig().fps;
	const id = `rise-${useId().replace(/[^\w-]/g, '')}`;
	const rows = words.map((w) => {
		const size = font_size * (w.scale ?? 1);
		return {...w, size, tall: size * leading, p: interpolate(t, [w.s, w.s + RISE_SEC], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)})};
	});
	let top = -rows.reduce((sum, r) => sum + r.p * r.tall, 0) / 2;
	return (
		<div style={{position: 'relative', width: '100%', height: '100%'}}>
			{rows.map((r, n) => {
				const y = top + (1 - r.p) * RISE_EM * r.size;
				top += r.tall;
				if (t < r.s) return null;
				const family = r.alt ? alt_font ?? font_family : font_family;
				const moving = r.p < 0.99;
				return (
					<div
						key={n}
						style={{
							position: 'absolute', left: 0, right: 0, top: '50%', height: r.tall, lineHeight: `${r.tall}px`, display: 'flex', justifyContent: JUSTIFY[align], whiteSpace: 'pre',
							color: r.color ?? color, fontSize: r.size, fontFamily: family ?? FALLBACK, fontWeight: family ? 400 : 800,
							textShadow: '0 0.03em 0.1em rgba(0,0,0,0.3)',
							opacity: interpolate(t, [r.s, r.s + 0.07], [0.3, 1], clamp),
							transform: `translateY(${y}px)`, filter: moving ? `url(#${id}-${n})` : undefined,
						}}
					>
						{moving && (
							<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
								<filter id={`${id}-${n}`} x="-0.05" y="-1" width="1.1" height="3"><feGaussianBlur stdDeviation={`0 ${(1 - r.p) * r.size * 0.12}`} /></filter>
							</svg>
						)}
						<span style={{flexShrink: 0}}>{r.t.normalize('NFC')}</span>
					</div>
				);
			})}
		</div>
	);
};
