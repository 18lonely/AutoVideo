import React from 'react';
import {useGsapTimeline} from '@remotion/gsap';
import {frameStyle, outline, type Look} from './shared';
import type {TemplateProps} from './types';

type Props = Look & {
	text: string;
	title?: string;
	marker?: 'number' | 'check' | 'cross' | 'dot';
	times?: number[];
	stagger?: number;
};

const SIGN = {check: '✓', cross: '✕', dot: '•'};

export const BulletList: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {text, title, marker = 'number', times = [], stagger = 0.5, accent_color = '#FFD60A', font_size = 56, stroke_width = 8} = props;
	const rows = text.split('\n').filter((r) => r.trim());
	const each = Math.min(stagger, (durationInSeconds * 0.6) / Math.max(1, rows.length));
	const at = rows.map((_, i) => times[i] ?? (title ? 0.3 : 0) + i * each);
	const scope = useGsapTimeline<HTMLDivElement>(
		({timeline, selector}) => {
			if (title) timeline.from(selector('[data-title]'), {y: 24, opacity: 0, duration: 0.35, ease: 'power3.out'}, 0);
			at.forEach((s, i) => {
				timeline.from(selector(`[data-row="${i}"]`), {xPercent: -8, opacity: 0, duration: 0.35, ease: 'power3.out'}, s);
				timeline.from(selector(`[data-mark="${i}"]`), {scale: 0, duration: 0.4, ease: 'back.out(2.2)'}, s + 0.05);
			});
		},
		{dependencies: [text, title, at.join()]},
	);
	return (
		<div ref={scope} style={{...frameStyle({...props, font_size}, 56), justifyContent: 'center', gap: '0.5em'}}>
			{title ? <div data-title style={{fontSize: '1.25em', fontWeight: 900, ...outline(stroke_width)}}>{title}</div> : null}
			{rows.map((r, i) => (
				<div key={i} data-row={i} style={{display: 'flex', alignItems: 'flex-start', gap: '0.45em'}}>
					<span data-mark={i} style={{flex: 'none', width: '1.3em', height: '1.3em', lineHeight: '1.3em', borderRadius: '50%', background: accent_color,
						color: '#1a1a1a', textAlign: 'center', fontWeight: 900}}>{marker === 'number' ? i + 1 : SIGN[marker]}</span>
					<span style={{paddingTop: '0.05em', ...outline(stroke_width)}}>{r}</span>
				</div>
			))}
		</div>
	);
};
