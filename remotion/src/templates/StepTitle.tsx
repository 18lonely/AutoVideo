import React from 'react';
import {MixRows, useExit, type MixLook} from './MixText';
import {useProgress} from './shared';
import type {TemplateProps} from './types';

// Đầu mục đánh số: số chỉ có nét viền rồi đổ màu từ trái sang, vạch dọc kéo xuống, bên phải là câu dẫn và tên ý.
type Props = MixLook & {number: string; title: string; lead?: string; times?: number[]; voice?: 'key' | 'soft'; font_size?: number};

export const StepTitle: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {number, title, lead, times = [], voice = 'soft', font_size = 88, font_family, color_from = '#FFFFFF', color_to = '#78B4FC'} = props;
	const p = useProgress();
	const opacity = useExit(durationInSeconds);
	const full = p(0.06, 0.24);
	const digit: React.CSSProperties = {fontFamily: font_family ?? '"Segoe UI", Arial, sans-serif', fontWeight: font_family ? 400 : 800, fontSize: '2.35em', lineHeight: 0.95, letterSpacing: '-0.04em', whiteSpace: 'nowrap'};
	const leadAt = times[0] ?? 0;
	const rows = [
		...(lead ? [{parts: [{t: lead, s: leadAt, v: 'lead' as const}]}] : []),
		{parts: [{t: title, s: times[1] ?? leadAt + 0.35, v: voice}]},
	];
	return (
		<div style={{width: '100%', height: '100%', display: 'flex', alignItems: 'center', columnGap: '0.24em', fontSize: font_size, opacity}}>
			<div style={{position: 'relative', ...digit, filter: 'drop-shadow(0 0.02em 0.04em rgba(0,0,0,0.4))'}}>
				{full < 1 ? <span style={{color: 'transparent', WebkitTextStroke: '0.012em #FFFFFF', opacity: p(0, 0.08)}}>{number}</span> : null}
				<span style={{
					...(full < 1 ? {position: 'absolute', inset: 0} : {}), clipPath: `inset(-10% ${(1 - full) * 100}% -10% -10%)`,
					color: 'transparent', WebkitBackgroundClip: 'text', backgroundClip: 'text', backgroundImage: `linear-gradient(120deg, ${color_from} 15%, ${color_to})`,
				}}>{number}</span>
			</div>
			<div style={{width: '0.035em', height: '1.75em', background: 'rgba(255,255,255,0.8)', transformOrigin: 'top', transform: `scaleY(${p(0.06, 0.28)})`}} />
			<MixRows rows={rows} look={props} align="left" />
		</div>
	);
};
