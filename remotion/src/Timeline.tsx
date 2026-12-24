import React, {useEffect, useState} from 'react';
import {
	AbsoluteFill,
	Sequence,
	cancelRender,
	continueRender,
	delayRender,
	staticFile,
	type CalculateMetadataFunction,
} from 'remotion';
import {CameraLayer} from './Camera';
import {rememberFont} from './fontUrls';
import {ItemView} from './Items';
import {ShakeFrame} from './Shake';
import {planTransitions} from './motion.ts';
import type {FontRef, TimelineData, TimelineProps} from './types';

export const timelineDuration = (t: TimelineData): number =>
	Math.max(0.1, ...t.tracks.flatMap((tr) => tr.items.map((i) => i.start + i.duration)));

export const calculateTimelineMetadata: CalculateMetadataFunction<TimelineProps> = ({props}) => {
	const t = props.timeline;
	return {
		width: t.width,
		height: t.height,
		fps: t.fps,
		durationInFrames: Math.max(1, Math.round(timelineDuration(t) * t.fps)),
	};
};

// Nạp font riêng (style.font_file) trước khi render khung đầu tiên.
export const useFonts = (fonts: FontRef[]) => {
	fonts.forEach((f) => rememberFont(f.family, staticFile(f.src)));
	const [handle] = useState(() => (fonts.length ? delayRender('Nạp font') : null));
	useEffect(() => {
		if (handle === null) return;
		Promise.all(
			fonts.map(async (f) => {
				const face = new FontFace(f.family, `url("${staticFile(f.src)}")`);
				await face.load();
				document.fonts.add(face);
			}),
		)
			.then(() => continueRender(handle))
			.catch((err) => cancelRender(err));
	}, [fonts, handle]);
};

// Track sau nằm đè lên track trước.
export const TimelineComposition: React.FC<TimelineProps> = ({timeline, fonts}) => {
	useFonts(fonts ?? []);
	const fps = timeline.fps;
	const background = timeline.background ?? '#000000';
	const layers = (
		<>
			{timeline.tracks
				.filter((track) => !track.hidden)
				.map((track) => {
					const items = planTransitions(track.items).map(({item, enter, exit, tail}) => (
						<Sequence
							key={item.id}
							name={`${track.id} / ${item.id}`}
							from={Math.round(item.start * fps)}
							// tính từ mốc cuối: làm tròn riêng từng độ dài sẽ hở một khung đen giữa hai clip liền nhau
							durationInFrames={Math.max(1, Math.round((item.start + item.duration + tail) * fps) - Math.round(item.start * fps))}
						>
							<ItemView item={item} trackMuted={Boolean(track.muted)} enter={enter} exit={exit} tail={tail} />
						</Sequence>
					));
					return timeline.camera
						? <CameraLayer key={track.id} camera={timeline.camera} front={(timeline.camera.front ?? []).includes(track.id)}>{items}</CameraLayer>
						: <AbsoluteFill key={track.id}>{items}</AbsoluteFill>;
				})}
		</>
	);
	return (
		<AbsoluteFill style={{backgroundColor: background}}>
			{timeline.shake ? <ShakeFrame shake={timeline.shake} background={background}>{layers}</ShakeFrame> : layers}
		</AbsoluteFill>
	);
};
