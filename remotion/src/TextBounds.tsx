// Dùng cho QA: mỗi khung hình là một mục chữ đứng riêng trên nền trong suốt, để đo chữ thật sự chiếm chỗ nào.
import React from 'react';
import {Freeze, Sequence, useCurrentFrame, useVideoConfig, type CalculateMetadataFunction} from 'remotion';
import {ItemView} from './Items';
import {timelineDuration, useFonts} from './Timeline';
import type {TimelineProps} from './types';

export type TextBoundsProps = TimelineProps & {probes?: {id: string; at: number}[]}; // at: giây trên timeline

// Freeze không vượt được độ dài composition, nên phải dài ít nhất bằng timeline; bên gọi chỉ render số khung cần đo.
export const calculateTextBounds: CalculateMetadataFunction<TextBoundsProps> = ({props: {timeline: t, probes}}) => ({
	width: t.width, height: t.height, fps: t.fps, durationInFrames: Math.max(1, probes?.length ?? 1, Math.ceil(timelineDuration(t) * t.fps)),
});

export const TextBounds: React.FC<TextBoundsProps> = ({timeline, fonts, probes = []}) => {
	useFonts(fonts ?? []);
	const {fps} = useVideoConfig();
	const probe = probes[useCurrentFrame()];
	const item = timeline.tracks.flatMap((t) => t.items).find((i) => i.id === probe?.id);
	if (!item) return null;
	return (
		<Freeze key={item.id} frame={Math.round(probe.at * fps)}>
			<Sequence from={Math.round(item.start * fps)} durationInFrames={Math.max(1, Math.round((item.start + item.duration) * fps) - Math.round(item.start * fps))}>
				<ItemView item={{...item, opacity: 1, blend: 'normal'}} trackMuted tail={0} />
			</Sequence>
		</Freeze>
	);
};
