import React, {useId, useLayoutEffect, useRef, useState} from 'react';
import {Easing, continueRender, delayRender, interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import {fontUrl} from '../fontUrls';
import type {TemplateProps} from './types';

// Từ khoá hiện từ khối vuông: một cửa sổ khối vuông chạy từ trái sang phải, chữ thật mọc lên phía sau nó.
type Props = {
	text: string;
	font_size?: number;
	reveal?: number;
	align?: 'left' | 'center' | 'right';
	color_from?: string;
	color_to?: string;
	font_family?: string;
};
type Letter = {c: string; x: number; w: number};
type Layout = {size: number; cell: number; letters: Letter[]; left: number; width: number; top: number; bottom: number; dx: number; baseline: number; on: Set<number>; cols: number; boxW: number; boxH: number};

const TRACK = -0.04;
const LETTER_SEC = 0.27;
const EXIT_SEC = 0.2;
const LEVELS = [0.35, 0.65, 1];
const SHOTS = 30; // các ô đổi chỗ 30 lần mỗi giây, không phụ thuộc fps của video
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const fontOf = (family: string | undefined, px: number) => `${family ? 400 : 800} ${px}px ${family ?? '"Segoe UI", Arial, sans-serif'}`;

/** Vị trí từng chữ cái và các ô vuông nhỏ mà chữ chiếm chỗ. */
const measure = (text: string, family: string | undefined, W: number, H: number, frame: number, wanted: number | undefined, align: Props['align']): Layout => {
	const ctx = document.createElement('canvas').getContext('2d', {willReadFrequently: true})!;
	const setup = (px: number) => {
		ctx.font = fontOf(family, px);
		ctx.letterSpacing = `${TRACK * px}px`;
	};
	setup(200);
	const probe = ctx.measureText(text);
	const ink = (probe.actualBoundingBoxLeft + probe.actualBoundingBoxRight) / 200;
	const tall = (probe.actualBoundingBoxAscent + probe.actualBoundingBoxDescent) / 200;
	const size = wanted ?? Math.min(W / ink, H / tall);
	setup(size);
	const all = ctx.measureText(text);
	const chars = Array.from(text);
	const letters = chars.map((c, i) => {
		const w = ctx.measureText(c).width;
		return {c, w, x: ctx.measureText(chars.slice(0, i + 1).join('')).width - w};
	});
	const [left, width, top, bottom] = [-all.actualBoundingBoxLeft, all.actualBoundingBoxLeft + all.actualBoundingBoxRight, -all.actualBoundingBoxAscent, all.actualBoundingBoxDescent];
	const cell = Math.min(frame * 0.039, size * 0.2) / 2;
	const cols = Math.ceil(width / cell);
	const rows = Math.ceil((bottom - top) / cell);
	const K = 6; // điểm ảnh mỗi ô khi đo
	ctx.canvas.width = cols * K;
	ctx.canvas.height = rows * K;
	setup(size);
	ctx.setTransform(K / cell, 0, 0, K / cell, (-left * K) / cell, (-top * K) / cell);
	ctx.fillText(text, 0, 0);
	const {data} = ctx.getImageData(0, 0, cols * K, rows * K);
	const on = new Set<number>();
	for (let j = 0; j < rows; j++) {
		for (let i = 0; i < cols; i++) {
			let sum = 0;
			for (let y = 0; y < K; y++) for (let x = 0; x < K; x++) sum += data[((j * K + y) * cols * K + i * K + x) * 4 + 3];
			if (sum > 0.45 * 255 * K * K) on.add(j * cols + i);
		}
	}
	const dx = (align === 'left' ? 0 : align === 'right' ? W - width : (W - width) / 2) - left;
	return {size, cell, letters, left, width, top, bottom, dx, baseline: (H - (bottom - top)) / 2 - top, on, cols, boxW: W, boxH: H};
};

export const PixelText: React.FC<TemplateProps<Props>> = ({props, durationInSeconds}) => {
	const {font_size, reveal = 0.42, align = 'center', color_from = '#2E009C', color_to = '#9961F4', font_family} = props;
	const text = props.text.normalize('NFC').replace(/\s+/g, ' ').trim();
	const {fps, width: frameW} = useVideoConfig();
	const t = useCurrentFrame() / fps;
	const id = `px-${useId().replace(/[^\w-]/g, '')}`;
	const box = useRef<HTMLDivElement>(null);
	const [look, setLook] = useState<Layout | null>(null);
	useLayoutEffect(() => {
		const handle = delayRender('Đo chữ khối vuông');
		let live = true;
		const run = async () => {
			if (font_family) { // đo khi font chưa nạp thì sai chỗ, nên tự nạp trước
				const face = new FontFace(font_family.split(',')[0].replace(/"/g, '').trim(), `url("${fontUrl(font_family)}")`);
				document.fonts.add(await face.load());
			}
			if (live && box.current) setLook(measure(text, font_family, box.current.offsetWidth, box.current.offsetHeight, frameW, font_size, align));
		};
		run().catch((err) => console.error(err)).finally(() => continueRender(handle));
		return () => {
			live = false;
			continueRender(handle);
		};
	}, [text, font_family, font_size, align, frameW]);

	const out = interpolate(t, [durationInSeconds - EXIT_SEC, durationInSeconds], [0, 1], clamp);
	return (
		<div ref={box} style={{position: 'relative', width: '100%', height: '100%', opacity: 1 - out, filter: out > 0 && look ? `blur(${out * look.size * 0.05}px)` : undefined}}>
			{look && (
				<svg width={look.boxW} height={look.boxH} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
					<defs>
						<linearGradient id={id} gradientUnits="userSpaceOnUse" x1={look.left} x2={look.left + look.width} y1={0} y2={0}>
							<stop offset="0" stopColor={color_from} />
							<stop offset="1" stopColor={color_to} />
						</linearGradient>
					</defs>
					<g transform={`translate(${look.dx} ${look.baseline})`}>
						<Letters look={look} t={t} reveal={reveal} fill={`url(#${id})`} family={font_family} />
						<Blocks look={look} t={t} reveal={reveal} fill={`url(#${id})`} light={color_to} seed={text} />
					</g>
				</svg>
			)}
		</div>
	);
};

/** Cửa sổ khối vuông ở giây t: [mép sau, mép trước], tính từ mép trái chữ. */
const windowAt = ({size, width}: Layout, t: number, reveal: number) => {
	const w = Math.min(Math.max(0.7 * size, 0.2 * width), 0.4 * width);
	const tail = -0.15 * w + ((width + 0.15 * w) * t) / reveal;
	return {tail, front: tail + w, w, speed: (width + 0.15 * w) / reveal};
};

const Letters: React.FC<{look: Layout; t: number; reveal: number; fill: string; family?: string}> = ({look, t, reveal, fill, family}) => {
	const {speed, w: win} = windowAt(look, 0, reveal);
	return (
		<>
			{look.letters.map(({c, x, w}, n) => {
				const s = t - (x - look.left + 0.35 * w + 0.15 * win) / speed;
				if (s < 0 || c === ' ') return null;
				const p = interpolate(s, [0, LETTER_SEC], [0, 1], {...clamp, easing: Easing.out(Easing.quad)});
				// nghiêng trái, lố nhẹ sang phải rồi đứng thẳng
				const turn = s > 0.65 ? 0 : -15 * Math.exp(-4.8 * s) * Math.cos(7.85 * s) * interpolate(s, [0.45, 0.65], [1, 0], clamp);
				const at = `${x + w * 0.35} 0`;
				return (
					<text
						key={n} fill={fill} opacity={interpolate(s, [0, LETTER_SEC * 0.8], [0.25, 1], clamp)}
						transform={`translate(0 ${(1 - p) * look.size * 0.1}) translate(${at}) rotate(${turn}) scale(${0.42 + 0.58 * p}) translate(${-(x + w * 0.35)} 0)`}
						x={x} y={0} style={{font: fontOf(family, look.size), filter: p < 1 ? `blur(${(1 - p) * look.size * 0.03}px)` : undefined}}
					>{c}</text>
				);
			})}
		</>
	);
};

const Blocks: React.FC<{look: Layout; t: number; reveal: number; fill: string; light: string; seed: string}> = ({look, t, reveal, fill, light, seed}) => {
	const {cell, cols, on, left, top, bottom, size} = look;
	const {tail, front, w} = windowAt(look, t, reveal);
	const big = cell * 2;
	if (tail > look.width + 0.35 * size) return null; // ô lẻ bay quá chữ một đoạn rồi hết
	const shot = Math.floor(t * SHOTS + 1e-6);
	const roll = (what: string, i: number, j: number) => random(`${seed}|${what}|${shot}|${i}|${j}`);
	const paths = LEVELS.map(() => '');
	for (const n of on) {
		const [i, j] = [n % cols, Math.floor(n / cols)];
		const [a, b] = [Math.max(i * cell, tail), Math.min((i + 1) * cell, front)];
		if (b <= a) continue;
		const [ci, cj] = [Math.floor(i / 2), Math.floor(j / 2)];
		const q = ((ci + 0.5) * big - tail) / w; // 0 mép sau, 1 mép trước
		let level = 2;
		if (q < 0.45) {
			const r = roll('tan', ci, cj);
			if (r > 0.35 + q * 1.4) continue;
			level = r < 0.25 + q ? 2 : r < 0.3 + q * 1.2 ? 1 : 0;
		}
		paths[level] += `M${left + a} ${top + j * cell}h${b - a + 0.4}v${cell + 0.4}h${a - b - 0.4}Z`;
	}
	const loose: React.ReactNode[] = [];
	const rows = Math.ceil((bottom - top) / big);
	for (let i = Math.floor(tail / big) - 1; i * big < front + big; i++) {
		for (let j = 0; j <= rows; j++) {
			if (i * big < -big || roll('lẻ', i, j) > 0.11) continue;
			const fade = interpolate(tail, [look.width, look.width + 0.35 * size], [1, 0], clamp);
			loose.push(<rect key={`${i}|${j}`} x={left + i * big} y={top + j * big} width={big} height={big} rx={big * 0.12} fill={light} opacity={(0.35 + 0.5 * roll('đậm', i, j)) * fade} />);
		}
	}
	return <>{paths.map((d, k) => d && <path key={k} d={d} fill={fill} opacity={LEVELS[k]} />)}{loose}</>;
};
