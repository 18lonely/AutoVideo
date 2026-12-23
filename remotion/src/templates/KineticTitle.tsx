import React from 'react';
import {useGsapTimeline} from '@remotion/gsap';
import type {TemplateProps} from './types';

type Props = {
	text: string;
	highlight?: string[];
	color?: string;
	highlight_color?: string;
	font_size?: number;
	font_family?: string;
	stroke_width?: number;
	stagger?: number;
	style?: 'pop' | 'rise' | 'blur';
	line_scale?: number[];
};

const FROM: Record<NonNullable<Props['style']>, gsap.TweenVars> = {
	pop: {scale: 0.3, opacity: 0, ease: 'back.out(2.2)'},
	rise: {yPercent: 110, opacity: 0, ease: 'power3.out'},
	blur: {opacity: 0, filter: 'blur(14px)', ease: 'power2.out'},
};

const clean = (w: string) => w.toLowerCase().replace(/[.,!?;:"'“”()]/g, '');

export const KineticTitle: React.FC<TemplateProps<Props>> = ({props}) => {
	const {text, highlight = [], color = '#ffffff', highlight_color = '#FFD60A', font_size = 90, font_family,
		stroke_width = 8, stagger = 0.08, style = 'pop', line_scale = []} = props;
	const marks = highlight.map(clean);
	const scope = useGsapTimeline<HTMLDivElement>(
		({timeline, selector}) => {
			timeline.from(selector('[data-word]'), {...FROM[style], duration: 0.45, stagger});
		},
		{dependencies: [text, stagger, style]},
	);
	return (
		<div
			ref={scope}
			style={{
				width: '100%',
				height: '100%',
				display: 'flex',
				flexDirection: 'column',
				justifyContent: 'center',
				alignItems: 'center',
				fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif',
				fontSize: font_size,
				fontWeight: 900,
				lineHeight: 1.15,
				textAlign: 'center',
			}}
		>
			{text.split('\n').map((line, li) => (
				<div key={li} style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: '0.28em',
					fontSize: font_size * (line_scale[li] ?? 1)}}>
					{line.split(/\s+/).filter(Boolean).map((w, wi) => (
						<span
							key={wi}
							data-word
							style={{
								display: 'inline-block',
								color: marks.includes(clean(w)) ? highlight_color : color,
								WebkitTextStroke: stroke_width ? `${stroke_width * Math.max(0.6, line_scale[li] ?? 1)}px #000` : undefined,
								paintOrder: 'stroke fill',
							}}
						>
							{w}
						</span>
					))}
				</div>
			))}
		</div>
	);
};
