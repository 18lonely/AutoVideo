import React, {useLayoutEffect, useRef, useState} from 'react';
import {cancelRender, continueRender, delayRender, useCurrentFrame, useVideoConfig} from 'remotion';
import {fontUrl} from '../fontUrls';
import {TextScene, loadFont, type SceneProps} from '../text3d';
import type {TemplateProps} from './types';

// Cả câu là một cảnh 3D thật: mỗi từ đứng ở một độ sâu, mặt chữ bẻ theo đường cong trong không gian, một máy quay chung.
// Muốn chữ vòng từ trước ra sau người: hai item cùng props, một part "back" dưới bản matte, một part "front" ở trên.
type Props = SceneProps & {font_family: string; light_font?: string};

export const SceneText: React.FC<TemplateProps<Props>> = ({props}) => {
	const {width, height, fps} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const canvas = useRef<HTMLCanvasElement>(null);
	const [scene, setScene] = useState<TextScene | null>(null);
	const key = JSON.stringify(props);

	useLayoutEffect(() => {
		const handle = delayRender('Dựng cảnh chữ 3D');
		let made: TextScene | null = null;
		let gone = false;
		const heavy = loadFont(fontUrl(props.font_family));
		Promise.all([heavy, props.light_font ? loadFont(fontUrl(props.light_font)) : heavy])
			.then(([a, b]) => {
				if (gone || !canvas.current) return;
				made = new TextScene(canvas.current, props, a, b, width, height);
				made.draw(t, fps);
				setScene(made);
			})
			.then(() => continueRender(handle))
			.catch((err) => cancelRender(err));
		return () => {
			gone = true;
			made?.dispose();
			continueRender(handle);
		};
	}, [key, width, height]);

	useLayoutEffect(() => {
		scene?.draw(t, fps);
	}, [scene, t, fps]);

	return <canvas key={key} ref={canvas} width={width} height={height} style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}} />;
};
