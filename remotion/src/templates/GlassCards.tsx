import React from 'react';
import {Easing} from 'remotion';
import {LINE_ICONS} from '../icons';
import {useExit} from './MixText';
import {useProgress} from './shared';
import type {TemplateProps} from './types';

// Hàng thẻ kính trắng xanh, mỗi thẻ vào đúng lúc nói tới. rank: thẻ nhấc lên, bục có số hạng mọc bên dưới.
// into: thẻ trượt ra sau thẻ khác rồi biến mất, thẻ nhận phồng nhẹ một nhịp (đưa vật này cho vật kia).
type Card = {icon: string; label: string; sub?: string; at?: number; rank?: number; rank_at?: number; into?: number; into_at?: number};
type Props = {
	cards: Card[];
	focus?: {t: number; card?: number}[];
	icon_color?: string;
	color?: string;
	font_size?: number;
	font_family?: string;
	sub_font?: string;
};

const STEP_EM = 2.5; // chiều cao bục hạng 1
const stepOf = (rank: number) => STEP_EM * ([1, 0.75, 0.55][rank - 1] ?? 0.55);
const GAP = 0.35;
const SLIDE_SEC = 0.38;
const SURFACE = 'linear-gradient(135deg, rgba(255,255,255,0.97) 25%, rgba(192,216,252,0.95))';

export const GlassCards: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {cards, focus = [], icon_color = '#183CA8', color = '#182460', font_size = 40, font_family, sub_font} = props;
	const p = useProgress();
	const opacity = useExit(durationInSeconds);
	const face = (family?: string, weight = 800): React.CSSProperties => ({fontFamily: family ?? '"Segoe UI", Arial, sans-serif', fontWeight: family ? 400 : weight});

	// Độ sáng của thẻ i: từ mốc focus trước chuyển dần sang mốc sau; mốc không ghi card thì mọi thẻ sáng lại
	const light = (i: number) => focus.reduce((now, f) => now + ((f.card === undefined || f.card === i + 1 ? 1 : 0.62) - now) * p(f.t, 0.25), 1);

	return (
		<div style={{width: '100%', height: '100%', display: 'flex', alignItems: 'flex-end', gap: `${GAP}em`, fontSize: font_size, color, opacity}}>
			{cards.map((c, i) => {
				const at = c.at ?? i * 0.15;
				const paths = LINE_ICONS[c.icon];
				if (!paths) throw new Error(`GlassCards: không có icon "${c.icon}" trong src/icons.ts`);
				const up = c.rank ? p(c.rank_at ?? at + 0.5, 0.35, Easing.out(Easing.back(1.3))) : 0;
				const rise = c.rank ? stepOf(c.rank) * up : 0;
				const size = p(at, 0.32, Easing.out(Easing.back(1.4)));
				const slide = c.into ? p(c.into_at ?? at + 0.8, SLIDE_SEC, Easing.inOut(Easing.cubic)) : 0;
				const gone = Math.max(0, (slide - 0.75) / 0.25); // chỉ mờ khi đã nằm sau thẻ nhận
				const swell = cards.reduce((sum, o) => sum + (o.into === i + 1 ? Math.sin(Math.PI * p((o.into_at ?? (o.at ?? 0) + 0.8) + SLIDE_SEC * 0.7, 0.3, Easing.linear)) : 0), 0);
				const receives = cards.some((o) => o.into === i + 1);
				const move = slide ? `translateX(calc((100% + ${GAP}em) * ${((c.into ?? 0) - 1 - i) * slide})) ` : '';
				return (
					<div key={i} style={{position: 'relative', zIndex: receives ? 1 : 0, flex: 1, minWidth: 0, opacity: p(at, 0.18) * light(i) * (1 - gone), transform: `${move}scale(${(0.8 + 0.2 * size) * (1 - 0.18 * slide) * (1 + 0.12 * Math.min(1, swell))})`}}>
						<div style={{
							display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', padding: '0.55em 0.3em 0.6em', borderRadius: '0.5em', background: SURFACE,
							boxShadow: '0 0.12em 0.5em rgba(10,24,72,0.28), inset 0 0 0 0.04em rgba(255,255,255,0.9)', transform: rise ? `translateY(${-rise}em)` : undefined,
						}}>
							<svg viewBox="0 0 24 24" width="1.9em" height="1.9em" fill="none" stroke={icon_color} strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
								{paths.map((d, k) => <path key={k} d={d} />)}
							</svg>
							<div style={{...face(font_family), lineHeight: 1.2, letterSpacing: '-0.03em', marginTop: '0.2em'}}>{c.label.normalize('NFC')}</div>
							{c.sub ? <div style={{...face(sub_font ?? font_family, 600), fontSize: '0.78em', lineHeight: 1.25, letterSpacing: '-0.02em', color: icon_color}}>{c.sub.normalize('NFC')}</div> : null}
						</div>
						{c.rank && rise > 0.05 ? (
							<div style={{
								position: 'absolute', left: 0, right: 0, bottom: 0, height: `${Math.max(0, rise - 0.12)}em`, overflow: 'hidden', borderRadius: '0.3em', background: 'rgba(238,243,252,0.9)',
								display: 'flex', alignItems: 'center', justifyContent: 'center',
							}}>
								<span style={{...face(font_family), color: icon_color, lineHeight: 1, fontSize: `${stepOf(c.rank) * 0.76}em`}}>{c.rank}</span>
							</div>
						) : null}
					</div>
				);
			})}
		</div>
	);
};
