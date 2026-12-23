import React from 'react';
import {decimalsOf, formatNumber, frameStyle, growTime, outline, useProgress, type Look} from './shared';
import type {TemplateProps} from './types';

type Props = Look & {
	percent: number;
	title?: string;
	track_color?: string;
	thickness?: number;
	grow?: number;
	number_format?: 'vi' | 'en';
};

export const ProgressRing: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {percent, title, track_color = 'rgba(255,255,255,0.25)', thickness = 12, grow, number_format, accent_color = '#FFD60A',
		font_size = 130, stroke_width = 0} = props;
	const p = useProgress();
	const v = Math.min(100, Math.max(0, percent)) * p(0.1, growTime(grow, durationInSeconds, 1.2));
	const r = 50 - thickness / 2;
	const round = 2 * Math.PI * r;
	return (
		<div style={{...frameStyle({...props, font_size}, 130), alignItems: 'center', opacity: p(0, 0.25)}}>
			<div style={{position: 'relative', flex: 1, minHeight: 0, width: '100%'}}>
				<svg viewBox="0 0 100 100" style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
					<circle cx={50} cy={50} r={r} fill="none" stroke={track_color} strokeWidth={thickness} />
					{v > 0 ? <circle cx={50} cy={50} r={r} fill="none" stroke={accent_color} strokeWidth={thickness} strokeLinecap={v < 99 ? 'round' : 'butt'}
						strokeDasharray={`${(round * v) / 100} ${round}`} transform="rotate(-90 50 50)" /> : null}
				</svg>
				<div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', ...outline(stroke_width)}}>
					{formatNumber(v, decimalsOf(percent), number_format)}%
				</div>
			</div>
			{title ? <div style={{fontSize: '0.42em', marginTop: '0.4em', textAlign: 'center', ...outline(stroke_width)}}>{title}</div> : null}
		</div>
	);
};
