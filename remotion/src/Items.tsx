import React from 'react';
import {
	AbsoluteFill,
	Audio,
	Img,
	OffthreadVideo,
	interpolate,
	spring,
	staticFile,
	useCurrentFrame,
	useVideoConfig,
} from 'remotion';
import {TEMPLATES} from './templates';
import type {TimelineItem} from './types';

const resolveSrc = (src: string) => (/^https?:\/\//.test(src) ? src : staticFile(src));

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const useAnimation = (item: TimelineItem): React.CSSProperties => {
	const frame = useCurrentFrame();
	const {fps, durationInFrames} = useVideoConfig();
	const k = Math.max(1, Math.min(Math.round(0.35 * fps), Math.floor(durationInFrames / 2)));
	const inP = interpolate(frame, [0, k], [0, 1], clamp);
	const outP = interpolate(frame, [durationInFrames - k, durationInFrames], [1, 0], clamp);
	let opacity = item.opacity ?? 1;
	let ty = 0;
	let scale = 1;
	switch (item.animation_in ?? 'none') {
		case 'fade':
			opacity *= inP;
			break;
		case 'slide-up':
			opacity *= inP;
			ty += (1 - inP) * 80;
			break;
		case 'pop':
			scale *= spring({frame, fps, config: {damping: 12, stiffness: 180}});
			break;
		case 'zoom-in':
			scale *= interpolate(frame, [0, durationInFrames], [1, 1.12], clamp);
			break;
	}
	switch (item.animation_out ?? 'none') {
		case 'fade':
			opacity *= outP;
			break;
		case 'slide-up':
			opacity *= outP;
			ty -= (1 - outP) * 80;
			break;
		case 'pop':
			scale *= outP;
			break;
	}
	return {opacity, transform: `translateY(${ty}px) scale(${scale})`};
};

const Frame: React.FC<{item: TimelineItem; children: React.ReactNode}> = ({item, children}) => {
	const anim = useAnimation(item);
	const {width, height} = useVideoConfig();
	const blend = item.blend && item.blend !== 'normal' ? item.blend : undefined;
	const g = item.mask_gradient;
	const mask = g
		? `linear-gradient(${g.direction}, #000 ${g.start * 100}%, transparent ${g.end * 100}%)`
		: undefined;
	anim.maskImage = mask;
	anim.WebkitMaskImage = mask;
	if (item.box) {
		return (
			<div
				style={{
					position: 'absolute',
					left: item.box.x * width,
					top: item.box.y * height,
					width: item.box.w * width,
					height: item.box.h * height,
					mixBlendMode: blend,
					...anim,
				}}
			>
				{children}
			</div>
		);
	}
	return <AbsoluteFill style={{mixBlendMode: blend, ...anim}}>{children}</AbsoluteFill>;
};

const s = (item: TimelineItem, key: string) => item.style?.[key] as never;

const TextItem: React.FC<{item: TimelineItem}> = ({item}) => {
	const {height} = useVideoConfig();
	const position = (s(item, 'position') as string) ?? 'center';
	const strokeW = (s(item, 'stroke_width') as number) ?? 0;
	return (
		<div
			style={{
				width: '100%',
				height: '100%',
				display: 'flex',
				flexDirection: 'column',
				justifyContent: position === 'top' ? 'flex-start' : position === 'bottom' ? 'flex-end' : 'center',
				alignItems: 'center',
				padding: item.box ? 0 : `${height * 0.12}px 6%`,
				boxSizing: 'border-box',
			}}
		>
			<div
				style={{
					fontFamily: (s(item, 'font_family') as string) ?? '"Segoe UI", Arial, sans-serif',
					fontSize: (s(item, 'font_size') as number) ?? Math.round(height * 0.045),
					fontWeight: (s(item, 'font_weight') as number | string) ?? 800,
					color: (s(item, 'color') as string) ?? '#ffffff',
					textAlign: ((s(item, 'align') as string) ?? 'center') as React.CSSProperties['textAlign'],
					lineHeight: 1.2,
					whiteSpace: 'pre-wrap',
					background: (s(item, 'background') as string) ?? undefined,
					padding: s(item, 'background') ? '0.2em 0.45em' : undefined,
					borderRadius: s(item, 'background') ? '0.25em' : undefined,
					WebkitTextStroke: strokeW ? `${strokeW}px ${(s(item, 'stroke_color') as string) ?? '#000'}` : undefined,
					paintOrder: 'stroke fill',
				}}
			>
				{item.text}
			</div>
		</div>
	);
};

// Âm lượng theo thời gian: fade đầu/cuối và nhạc tự nhỏ khi có giọng.
const volumeProp = (item: TimelineItem, base: number, fps: number, total: number) => {
	const fadeIn = (item.fade_in ?? 0) * fps;
	const fadeOut = (item.fade_out ?? 0) * fps;
	const points = item.volume_points ?? [];
	if (!base || (!fadeIn && !fadeOut && !points.length)) return base;
	return (f: number) => {
		let v = base;
		if (fadeIn) v *= interpolate(f, [0, fadeIn], [0, 1], clamp);
		if (fadeOut) v *= interpolate(f, [total - fadeOut, total], [1, 0], clamp);
		if (points.length) v *= interpolate(f / fps, points.map((p) => p[0]), points.map((p) => p[1]), clamp);
		return v;
	};
};

export const ItemView: React.FC<{item: TimelineItem; trackMuted: boolean}> = ({item, trackMuted}) => {
	const {fps, durationInFrames} = useVideoConfig();
	const trimBefore = Math.round((item.trim_start ?? 0) * fps);
	const base = trackMuted ? 0 : item.volume ?? 1;
	const volume = volumeProp(item, base, fps, durationInFrames);
	switch (item.type) {
		case 'color':
			return (
				<Frame item={item}>
					<AbsoluteFill style={{backgroundColor: s(item, 'color') as string}} />
				</Frame>
			);
		case 'image':
			return (
				<Frame item={item}>
					<Img src={resolveSrc(item.src!)} style={{width: '100%', height: '100%', objectFit: item.fit ?? 'cover'}} />
				</Frame>
			);
		case 'video':
			return (
				<Frame item={item}>
					<OffthreadVideo
						src={resolveSrc(item.src!)}
						trimBefore={trimBefore || undefined}
						playbackRate={item.playback_rate ?? 1}
						volume={volume}
						muted={base === 0}
						transparent={item.transparent ?? false}
						style={{width: '100%', height: '100%', objectFit: item.fit ?? 'cover'}}
					/>
				</Frame>
			);
		case 'audio':
			return (
				<Audio
					src={resolveSrc(item.src!)}
					trimBefore={trimBefore || undefined}
					playbackRate={item.playback_rate ?? 1}
					volume={volume}
				/>
			);
		case 'text':
			return (
				<Frame item={item}>
					<TextItem item={item} />
				</Frame>
			);
		case 'component': {
			const Template = TEMPLATES[item.component ?? ''];
			if (!Template) throw new Error(`Không có template "${item.component}" trong src/templates`);
			return (
				<Frame item={item}>
					<Template props={item.props ?? {}} durationInSeconds={item.duration} />
				</Frame>
			);
		}
	}
};
