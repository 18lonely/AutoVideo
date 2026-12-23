import React from 'react';
import {Easing} from 'remotion';
import {decimalsOf, formatNumber, frameStyle, growTime, outline, useProgress, type Look} from './shared';
import type {TemplateProps} from './types';

type Props = Look & {
	value: number;
	from?: number;
	prefix?: string;
	suffix?: string;
	title?: string;
	decimals?: number;
	grow?: number;
	number_format?: 'vi' | 'en';
};

export const CountUp: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {value, from = 0, prefix = '', suffix = '', title, decimals = decimalsOf(value), grow, number_format, accent_color = '#FFD60A',
		font_size = 180, stroke_width = 10} = props;
	const p = useProgress();
	const len = growTime(grow, durationInSeconds, 1.2);
	const enter = p(0, 0.25);
	const landed = p(len, 0.12) - p(len + 0.12, 0.2); // nảy nhẹ lúc dừng số
	const show = (v: number) => `${prefix}${formatNumber(v, decimals, number_format)}${suffix}`;
	return (
		<div style={{...frameStyle({...props, font_size}, 180), justifyContent: 'center', alignItems: 'center', textAlign: 'center'}}>
			<div style={{color: accent_color, fontWeight: 900, lineHeight: 1.05, whiteSpace: 'nowrap', opacity: enter,
				transform: `scale(${0.8 + 0.2 * enter + 0.08 * landed})`, ...outline(stroke_width)}}>
				{show(from + (value - from) * p(0, len, Easing.out(Easing.quad)))}
			</div>
			{title ? <div style={{fontSize: '0.34em', marginTop: '0.25em', opacity: p(0.15, 0.3), ...outline(stroke_width * 0.6)}}>{title}</div> : null}
		</div>
	);
};
