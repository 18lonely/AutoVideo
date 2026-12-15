import React from 'react';
import {useGsapTimeline} from '@remotion/gsap';
import type {TemplateProps} from './types';

type Props = {
	title: string;
	subtitle?: string;
	accent_color?: string;
	color?: string;
	font_family?: string;
	font_size?: number;
};

export const LowerThird: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {title, subtitle, accent_color = '#E63946', color = '#ffffff', font_family, font_size = 56} = props;
	// Thu về 0,5 giây trước khi hết item (nếu item đủ dài).
	const outAt = Math.max(1.2, durationInSeconds - 0.5);
	const scope = useGsapTimeline<HTMLDivElement>(
		({timeline, selector}) => {
			timeline
				.from(selector('[data-bar]'), {scaleX: 0, transformOrigin: 'left center', duration: 0.4, ease: 'power3.out'})
				.from(selector('[data-title]'), {xPercent: -12, opacity: 0, duration: 0.35, ease: 'power2.out'}, '-=0.1')
				.from(selector('[data-sub]'), {y: 16, opacity: 0, duration: 0.3, ease: 'power2.out'}, '-=0.15')
				.to(selector('[data-box]'), {xPercent: -110, opacity: 0, duration: 0.4, ease: 'power2.in'}, outAt);
		},
		{dependencies: [title, subtitle, outAt]},
	);
	return (
		<div ref={scope} style={{width: '100%', height: '100%', display: 'flex', alignItems: 'center'}}>
			<div data-box style={{display: 'flex', alignItems: 'stretch', gap: 18}}>
				<div data-bar style={{width: 14, borderRadius: 4, background: accent_color}} />
				<div style={{fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif', color}}>
					<div data-title style={{fontSize: font_size, fontWeight: 800, lineHeight: 1.1,
						textShadow: '0 3px 12px rgba(0,0,0,0.6)'}}>{title}</div>
					{subtitle ? (
						<div data-sub style={{fontSize: Math.round(font_size * 0.55), fontWeight: 500, opacity: 0.9,
							marginTop: 6, textShadow: '0 2px 8px rgba(0,0,0,0.6)'}}>{subtitle}</div>
					) : null}
				</div>
			</div>
		</div>
	);
};
