import React, {useId} from 'react';
import {
	AbsoluteFill,
	Audio,
	Freeze,
	Img,
	OffthreadVideo,
	interpolate,
	spring,
	staticFile,
	useCurrentFrame,
	useVideoConfig,
} from 'remotion';
import {gradeMatrix} from './grade.ts';
import {rays, sampleKey, transitionLook, type Planned} from './motion.ts';
import {TEMPLATES} from './templates';
import type {TimelineItem} from './types';

const resolveSrc = (src: string) => (/^https?:\/\//.test(src) ? src : staticFile(src));

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// Số khung của riêng item, không tính phần hình chạy tiếp để chuyển cảnh.
const useOwnFrames = (item: TimelineItem) => {
	const {fps, durationInFrames} = useVideoConfig();
	return Math.min(durationInFrames, Math.max(1, Math.round((item.start + item.duration) * fps) - Math.round(item.start * fps)));
};

type Pass = Pick<Planned, 'enter' | 'exit'>;

const useAnimation = (item: TimelineItem, {enter, exit}: Pass): React.CSSProperties => {
	const frame = useCurrentFrame();
	const {fps, width, height} = useVideoConfig();
	const durationInFrames = useOwnFrames(item);
	const k = Math.max(1, Math.min(Math.round(0.35 * fps), Math.floor(durationInFrames / 2)));
	const inP = interpolate(frame, [0, k], [0, 1], clamp);
	const outP = interpolate(frame, [durationInFrames - k, durationInFrames], [1, 0], clamp);
	let opacity = item.opacity ?? 1;
	let ty = 0;
	let scale = 1;
	switch (enter ? 'none' : item.animation_in ?? 'none') { // có chuyển cảnh thì thay cho hiệu ứng vào/ra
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
	switch (exit ? 'none' : item.animation_out ?? 'none') {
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
	const key = (p: Parameters<typeof sampleKey>[1]) => sampleKey(item.keyframes, p, frame / fps);
	const turn = (item.rotation ?? 0) + key('rotate');
	return {
		opacity: opacity * key('opacity'),
		transform: `translate(${key('x') * width}px, ${key('y') * height + ty}px)${turn ? ` rotate(${turn}deg)` : ''} scale(${scale * key('scale')})`,
	};
};

// Bóng trắng nhoè chớp hai lần, lệch hai phía ngược nhau, mỗi lần 1/24 giây; chính item vẫn đứng yên. Chữ: bóng đè lên trên. Người, vật đã tách nền: bóng ở sau.
const FlashFilter: React.FC<{id: string; step: number; media: boolean}> = ({id, step, media}) => {
	const {width} = useVideoConfig();
	const d = (step ? -1 : 1) * width * (media ? 0.06 : 0.022);
	const ghost = <feMergeNode in="ghost" />;
	return (
		<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
			<filter id={id} colorInterpolationFilters="sRGB" x="-0.5" y="-0.5" width="2" height="2">
				<feFlood floodColor="#fff" />
				<feComposite in2="SourceAlpha" operator="in" />
				<feOffset dx={d} dy={media ? 0 : -d * 0.6} />
				<feGaussianBlur stdDeviation={`${Math.abs(d) * 0.35} ${Math.abs(d) * 0.12}`} result="ghost" />
				<feMerge>{media && ghost}<feMergeNode in="SourceGraphic" />{!media && ghost}</feMerge>
			</filter>
		</svg>
	);
};

// Lớp ngoài cùng chỉ dùng khi có chuyển cảnh; bình thường không bọc để blend vẫn hoà với các track dưới.
const Frame: React.FC<{item: TimelineItem; pass: Pass; children: React.ReactNode}> = ({item, pass, children}) => {
	const frame = useCurrentFrame();
	const {fps, width, height} = useVideoConfig();
	const inner = <Placed item={item} pass={pass}>{children}</Placed>;
	if (!pass.enter && !pass.exit) return inner;
	const t = frame / fps;
	const moving = <AbsoluteFill style={transitionLook(pass, t, {width, height})}>{inner}</AbsoluteFill>;
	if (pass.enter?.type !== 'rays' || t >= pass.enter.duration) return moving;
	const lines = rays(t / pass.enter.duration, {width, height});
	return (
		<>
			{moving}
			<svg width={width} height={height} style={{position: 'absolute', inset: 0}}><path d={lines.d} stroke="#AEB8C4" strokeWidth={lines.width} strokeLinecap="round" opacity={lines.opacity} /></svg>
		</>
	);
};

const Placed: React.FC<{item: TimelineItem; pass: Pass; children: React.ReactNode}> = ({item, pass, children}) => {
	const anim = useAnimation(item, pass);
	const {width, height, fps} = useVideoConfig();
	const id = `flash-${useId().replace(/[^\w-]/g, '')}`;
	const step = Math.floor(useCurrentFrame() / Math.max(1, Math.round(fps / 24)));
	const flash = item.animation_in === 'flash' && !pass.enter && (step === 0 || step === 2);
	const inner = <>{flash && <FlashFilter id={id} step={step} media={item.type === 'video' || item.type === 'image'} />}{children}</>;
	if (flash) anim.filter = `url(#${id})`;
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
				{inner}
			</div>
		);
	}
	return <AbsoluteFill style={{mixBlendMode: blend, ...anim}}>{inner}</AbsoluteFill>;
};

// Chỉnh màu trên chính hình của item, không ảnh hưởng lớp khác.
const Graded: React.FC<{item: TimelineItem; children: (filter: string | undefined) => React.ReactNode}> = ({item, children}) => {
	const id = `grade-${useId().replace(/[^\w-]/g, '')}`;
	const matrix = gradeMatrix(item.grade);
	return (
		<>
			{matrix && (
				<svg width={0} height={0} style={{position: 'absolute'}} aria-hidden>
					<filter id={id} colorInterpolationFilters="sRGB" x="0" y="0" width="1" height="1"><feColorMatrix type="matrix" values={matrix.join(' ')} /></filter>
				</svg>
			)}
			{children(matrix ? `url(#${id})` : undefined)}
		</>
	);
};

// Cắt mép và lật hình. Cắt mép: phần giữ lại được coi như cả hình rồi mới lấp khung.
const Media: React.FC<{item: TimelineItem; children: (style: React.CSSProperties) => React.ReactNode}> = ({item, children}) => {
	const {width, height} = useVideoConfig();
	const flip = item.flip_h || item.flip_v ? `scale(${item.flip_h ? -1 : 1}, ${item.flip_v ? -1 : 1})` : undefined;
	const c = item.crop;
	const src = item.source;
	if (!c || !src) return <>{children({width: '100%', height: '100%', objectFit: item.fit ?? 'cover', transform: flip})}</>;
	const [W, H] = [(item.box?.w ?? 1) * width, (item.box?.h ?? 1) * height];
	const [cw, ch] = [src.width * c.w, src.height * c.h];
	const k = item.fit === 'contain' ? Math.min(W / cw, H / ch) : Math.max(W / cw, H / ch);
	const [vw, vh] = [Math.min(W, cw * k), Math.min(H, ch * k)];
	return (
		<div style={{position: 'absolute', left: (W - vw) / 2, top: (H - vh) / 2, width: vw, height: vh, overflow: 'hidden', transform: flip}}>
			{children({
				position: 'absolute', maxWidth: 'none', width: src.width * k, height: src.height * k,
				left: (vw - cw * k) / 2 - c.x * src.width * k, top: (vh - ch * k) / 2 - c.y * src.height * k,
			})}
		</div>
	);
};

// Hết hình trong file mà chuyển cảnh chưa xong thì đứng ở khung cuối.
const Hold: React.FC<{item: TimelineItem; tail: number; children: React.ReactNode}> = ({item, tail, children}) => {
	const {fps} = useVideoConfig();
	if (!tail || !item.source?.duration) return <>{children}</>;
	const last = Math.max(0, Math.floor(((item.source.duration - (item.trim_start ?? 0)) / (item.playback_rate ?? 1)) * fps) - 2);
	return <Freeze frame={last} active={(f) => f > last}>{children}</Freeze>;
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

// Âm lượng theo thời gian: fade đầu/cuối, mốc âm lượng và nhạc tự nhỏ khi có giọng. Phần chạy tiếp để chuyển cảnh thì im.
const volumeProp = (item: TimelineItem, base: number, fps: number, total: number, tail: number) => {
	const fadeIn = (item.fade_in ?? 0) * fps;
	const fadeOut = (item.fade_out ?? 0) * fps;
	const points = item.volume_points ?? [];
	const keyed = item.keyframes?.some((k) => k.volume != null);
	if (!base || (!fadeIn && !fadeOut && !points.length && !keyed && !tail)) return base;
	return (f: number) => {
		if (tail && f >= total) return 0;
		let v = base;
		if (fadeIn) v *= interpolate(f, [0, fadeIn], [0, 1], clamp);
		if (fadeOut) v *= interpolate(f, [total - fadeOut, total], [1, 0], clamp);
		if (points.length) v *= interpolate(f / fps, points.map((p) => p[0]), points.map((p) => p[1]), clamp);
		if (keyed) v *= sampleKey(item.keyframes, 'volume', f / fps);
		return v;
	};
};

export const ItemView: React.FC<Omit<Planned, 'item'> & {item: TimelineItem; trackMuted: boolean}> = ({item, trackMuted, enter, exit, tail}) => {
	const {fps} = useVideoConfig();
	const own = useOwnFrames(item);
	const pass = {enter, exit};
	const trimBefore = Math.round((item.trim_start ?? 0) * fps);
	const base = trackMuted ? 0 : item.volume ?? 1;
	const volume = volumeProp(item, base, fps, own, tail);
	switch (item.type) {
		case 'color':
			return (
				<Frame item={item} pass={pass}>
					<AbsoluteFill style={{backgroundColor: s(item, 'color') as string}} />
				</Frame>
			);
		case 'image':
			return (
				<Frame item={item} pass={pass}>
					<Graded item={item}>{(filter) => <Media item={item}>{(style) => <Img src={resolveSrc(item.src!)} style={{...style, filter}} />}</Media>}</Graded>
				</Frame>
			);
		case 'video':
			return (
				<Frame item={item} pass={pass}>
					<Graded item={item}>{(filter) => <Media item={item}>
						{(style) => (
							<Hold item={item} tail={tail}>
								<OffthreadVideo
									src={resolveSrc(item.src!)}
									trimBefore={trimBefore || undefined}
									playbackRate={item.playback_rate ?? 1}
									volume={volume}
									muted={base === 0}
									transparent={item.transparent ?? false}
									style={{...style, filter}}
								/>
							</Hold>
						)}
					</Media>}</Graded>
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
				<Frame item={item} pass={pass}>
					<TextItem item={item} />
				</Frame>
			);
		case 'component': {
			const Template = TEMPLATES[item.component ?? ''];
			if (!Template) throw new Error(`Không có template "${item.component}" trong src/templates`);
			return (
				<Frame item={item} pass={pass}>
					<Template props={item.props ?? {}} durationInSeconds={item.duration} />
				</Frame>
			);
		}
	}
};
