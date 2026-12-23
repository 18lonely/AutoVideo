import React from 'react';
import {decimalsOf, formatNumber, frameStyle, growTime, outline, useProgress, type Look} from './shared';
import type {TemplateProps} from './types';

type Props = Look & {
	labels: string[];
	values: number[];
	title?: string;
	highlight?: string[];
	prefix?: string;
	suffix?: string;
	bar_color?: string;
	stagger?: number;
	grow?: number;
	number_format?: 'vi' | 'en';
};

// Thanh ngang, nhãn nằm trên thanh: khung dọc vẫn đủ chỗ cho nhãn tiếng Việt dài.
export const BarChart: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {labels, values, title, highlight = [], prefix = '', suffix = '', bar_color = '#8D99AE', stagger = 0.15, grow, number_format,
		accent_color = '#FFD60A', font_size = 44, stroke_width = 0} = props;
	const p = useProgress();
	const top = Math.max(...values, 0) || 1;
	const decimals = Math.max(...values.map(decimalsOf));
	const each = Math.min(stagger, (durationInSeconds * 0.4) / labels.length);
	const len = growTime(grow, durationInSeconds, 0.8);
	return (
		<div style={{...frameStyle({...props, font_size}, 44), gap: '0.5em', justifyContent: 'center'}}>
			{title ? <div style={{fontSize: '1.3em', fontWeight: 900, opacity: p(0, 0.3), ...outline(stroke_width)}}>{title}</div> : null}
			{labels.map((name, i) => {
				const at = 0.15 + i * each;
				const k = p(at, len);
				const on = !highlight.length || highlight.includes(name);
				return (
					<div key={i} style={{opacity: p(at, 0.2)}}>
						<div style={{display: 'flex', justifyContent: 'space-between', gap: '0.6em', ...outline(stroke_width)}}>
							<span>{name}</span>
							<span style={{color: on ? accent_color : undefined, whiteSpace: 'nowrap'}}>{prefix}{formatNumber(values[i] * k, decimals, number_format)}{suffix}</span>
						</div>
						<div style={{height: '0.62em', marginTop: '0.12em', borderRadius: '0.31em', background: 'rgba(128,128,128,0.28)', overflow: 'hidden'}}>
							<div style={{width: `${(100 * values[i] * k) / top}%`, height: '100%', borderRadius: '0.31em', background: on ? accent_color : bar_color}} />
						</div>
					</div>
				);
			})}
		</div>
	);
};
