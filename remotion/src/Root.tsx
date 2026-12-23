import React from 'react';
import {Composition} from 'remotion';
import {TextBounds, calculateTextBounds} from './TextBounds';
import {TimelineComposition, calculateTimelineMetadata} from './Timeline';
import type {TimelineProps} from './types';

// Timeline mặc định chỉ để mở Studio khi không truyền --props. Video thật luôn lấy từ jobs/<id>/work/props.json.
const defaultProps: TimelineProps = {
	timeline: {
		version: 1,
		width: 1080,
		height: 1920,
		fps: 30,
		background: '#101418',
		tracks: [
			{
				id: 'text',
				kind: 'text',
				items: [
					{
						id: 'hello',
						type: 'text',
						start: 0,
						duration: 3,
						text: 'VideoAuto\nChạy `va studio <job>` để mở một job',
						animation_in: 'pop',
						animation_out: 'fade',
					},
				],
			},
		],
	},
};

export const RemotionRoot: React.FC = () => (
	<>
	<Composition
		id="Timeline"
		component={TimelineComposition}
		defaultProps={defaultProps}
		calculateMetadata={calculateTimelineMetadata}
		width={1080}
		height={1920}
		fps={30}
		durationInFrames={90}
	/>
	<Composition id="TextBounds" component={TextBounds} defaultProps={defaultProps} calculateMetadata={calculateTextBounds} width={1080} height={1920} fps={30} durationInFrames={1} />
	</>
);
