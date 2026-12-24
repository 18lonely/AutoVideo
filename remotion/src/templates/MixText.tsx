import React from 'react';
import {Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig} from 'remotion';
import type {TemplateProps} from './types';

// Một câu trộn ba giọng chữ: dẫn (nhỏ, trắng), nhấn (rất đậm, chuyển màu trái sang phải), mềm (có chân, nghiêng).
// Mỗi phần một mốc giây; phần quan trọng nhất có thể nằm trong ô nền quét ra từ trái.
export type Part = {t: string; s?: number; v?: 'lead' | 'key' | 'soft'; box?: 'blue' | 'white'; roll?: boolean};
export type Row = {parts: Part[]; x?: number; scale?: number};
export type MixLook = {
	tone?: 'light' | 'dark';
	font_family?: string;
	lead_font?: string;
	soft_font?: string;
	color_from?: string;
	color_to?: string;
	box_color?: string;
};
type Props = MixLook & {rows: Row[]; align?: 'left' | 'center'; font_size?: number};

const FALLBACK = '"Segoe UI", Arial, sans-serif';
const SIZE = {lead: 0.62, key: 1, soft: 1.12};
const LETTER_SEC = 0.22;
const PART_SEC = 0.2; // chữ cái cuối của một phần bắt đầu muộn nhất sau chừng này
const BOX_SEC = 0.2;
const ROLL_SEC = 0.5;
const LINE = 1.15;
const EDGE = 'linear-gradient(to bottom, transparent 0.08em, #000 0.25em, #000 calc(100% - 0.13em), transparent calc(100% - 0.02em))'; // số lăn mờ dần ở mép dòng
export const EXIT_SEC = 0.18;
const NAVY = '#182460';
const PAD = '0.3em'; // đệm quanh từng chữ cái: dấu tiếng Việt và nét nghiêng không bị cắt màu
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// Một chữ số lăn dọc từ 0 tới d: số cũ trôi lên, số mới từ dưới lên. Bản ẩn giữ đúng bề rộng và chân chữ.
const RollDigit: React.FC<{d: number; p: number; style: React.CSSProperties}> = ({d, p, style}) => (
	<span style={{position: 'relative', display: 'inline-block', padding: '0 0.1em', margin: '0 -0.1em', maskImage: EDGE, WebkitMaskImage: EDGE}}>
		<span style={{visibility: 'hidden'}}>{d}</span>
		{Array.from({length: d + 1}, (_, k) => k).filter((k) => Math.abs(k - d * p) < 1).map((k) => (
			<span key={k} style={{...style, position: 'absolute', left: 0, right: 0, top: 0, textAlign: 'center', transform: `translateY(${(k - d * p) * LINE}em)`}}>{k}</span>
		))}
	</span>
);

const PartView: React.FC<{part: Part; look: MixLook}> = ({part, look}) => {
	const t = useCurrentFrame() / useVideoConfig().fps;
	const {v = 'lead', box, s = 0} = part;
	const dark = look.tone === 'dark';
	const [from, to] = box === 'blue' ? ['#FFFFFF', '#FFFFFF']
		: box === 'white' ? [NAVY, NAVY]
			: v === 'lead' ? (dark ? [NAVY, NAVY] : ['#FFFFFF', '#FFFFFF'])
				: [look.color_from ?? (dark ? '#2460FC' : '#FFFFFF'), look.color_to ?? (dark ? '#4884F0' : '#78B4FC')];
	const family = {lead: look.lead_font ?? look.font_family, key: look.font_family, soft: look.soft_font ?? look.font_family}[v];
	const words = part.t.normalize('NFC').split(/\s+/).filter(Boolean);
	const total = words.join('').length;
	const step = Math.min(0.03, PART_SEC / Math.max(1, total - 1));
	const p = (at: number, len: number) => interpolate(t, [at, at + len], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
	const tone = (n: number) => interpolateColors(n / total, [0, 1], [from, to]);
	let n = 0;
	return (
		<span style={{
			position: 'relative', display: 'inline-flex', columnGap: '0.24em', whiteSpace: 'nowrap', fontSize: `${SIZE[v]}em`, lineHeight: LINE,
			fontFamily: family ?? FALLBACK, fontWeight: family ? 400 : v === 'lead' ? 600 : 800, fontStyle: v === 'soft' && !look.soft_font ? 'italic' : undefined,
			letterSpacing: v === 'soft' ? undefined : '-0.05em', ...(box ? {padding: '0.06em 0.22em 0.1em'} : {}),
		}}>
			{box ? <span style={{
				position: 'absolute', inset: 0, borderRadius: '0.16em', transformOrigin: 'left', transform: `scaleX(${p(s, BOX_SEC)})`,
				background: box === 'blue' ? look.box_color ?? '#3C60C0' : 'linear-gradient(105deg, #FFFFFF 30%, #C0D8FC)',
			}} /> : null}
			{words.map((w, i) => (
				<span key={i} style={{position: 'relative', whiteSpace: 'nowrap'}}>
					{Array.from(w).map((c, k) => {
						const from_sec = s + (box ? 0.05 : 0) + n * step;
						const at = p(from_sec, LETTER_SEC);
						const [a, b] = [tone(n), tone(++n)];
						const soften: React.CSSProperties = {opacity: at, ...(at < 1 ? {transform: `translateY(${(1 - at) * 0.22}em)`, filter: `blur(${(1 - at) * 0.1}em)`} : {})};
						if (part.roll && /\d/.test(c)) return (
							<span key={k} style={{display: 'inline-block', ...soften}}>
								<RollDigit d={Number(c)} p={p(from_sec + 0.08, ROLL_SEC + k * 0.1)} style={{color: 'transparent', WebkitBackgroundClip: 'text', backgroundClip: 'text', backgroundImage: `linear-gradient(to right, ${a}, ${b})`}} />
							</span>
						);
						return <span key={k} style={{
							display: 'inline-block', padding: PAD, margin: `-${PAD}`, color: 'transparent', WebkitBackgroundClip: 'text', backgroundClip: 'text',
							backgroundImage: `linear-gradient(to right, ${a} ${PAD}, ${b} calc(100% - ${PAD}))`, ...soften,
						}}>{c}</span>;
					})}
				</span>
			))}
		</span>
	);
};

export const MixRows: React.FC<{rows: Row[]; look: MixLook; align?: 'left' | 'center'}> = ({rows, look, align = 'center'}) => (
	<div style={{display: 'flex', flexDirection: 'column', alignItems: align === 'left' ? 'flex-start' : 'center', rowGap: '0.1em',
		filter: look.tone === 'dark' ? undefined : 'drop-shadow(0 0.03em 0.07em rgba(0,0,0,0.5))'}}>
		{rows.map((r, i) => (
			<div key={i} style={{display: 'flex', alignItems: 'baseline', columnGap: '0.2em', fontSize: `${r.scale ?? 1}em`, transform: r.x ? `translateX(${r.x}em)` : undefined}}>
				{r.parts.map((part, k) => <PartView key={k} part={part} look={look} />)}
			</div>
		))}
	</div>
);

export const useExit = (durationInSeconds: number) => {
	const t = useCurrentFrame() / useVideoConfig().fps;
	return interpolate(t, [durationInSeconds - EXIT_SEC, durationInSeconds], [1, 0], clamp);
};

export const MixText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {rows, align = 'center', font_size = 88} = props;
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: align === 'left' ? 'flex-start' : 'center',
			fontSize: font_size, opacity: useExit(durationInSeconds)}}>
			<MixRows rows={rows} look={props} align={align} />
		</div>
	);
};
