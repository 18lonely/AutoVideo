import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Camera, CameraMove} from './types';

const REST = {zoom: 1, rx: 0, ry: 0, rz: 0, x: 0.5, y: 0.5};
type Pose = typeof REST;
const EASE = {out: Easing.out(Easing.exp), smooth: Easing.inOut(Easing.cubic), linear: (p: number) => p};
const rad = (deg: number) => (deg * Math.PI) / 180;

/** Tư thế máy quay ở giây t: mỗi mốc bắt đầu đi từ chỗ đang đứng tới tư thế mới trong `len` giây. */
export const poseAt = (moves: CameraMove[], t: number): Pose => {
	let pose: Pose = REST;
	for (let n = 0; n < moves.length && moves[n].t <= t + 1e-6; n++) {
		const {t: at, len = 0.45, ease = 'out', ...to} = moves[n];
		const now = Math.min(t, moves[n + 1]?.t ?? Infinity);
		const p = len <= 0 ? 1 : interpolate(now, [at, at + len], [0, 1], {extrapolateRight: 'clamp', easing: EASE[ease]});
		const from = pose;
		const goal = {...REST, ...to};
		pose = Object.fromEntries((Object.keys(REST) as (keyof Pose)[]).map((k) => [k, from[k] + (goal[k] - from[k]) * p])) as Pose;
	}
	return pose;
};

/** Phóng thêm bao nhiêu để khung nghiêng vẫn phủ kín màn hình: thử tới khi cả bốn góc màn hình nằm trong khung đã nghiêng. */
export const coverScale = (pose: Pose, w: number, h: number, depth: number): number => {
	const [a, b, c] = [rad(pose.rx), rad(pose.ry), rad(pose.rz)];
	for (let extra = 1; extra < 3; extra += 0.01) {
		const s = pose.zoom * extra;
		const quad = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => {
			const x0 = ((u * w) / 2 + (0.5 - pose.x) * w) * s;
			const y0 = ((v * h) / 2 + (0.5 - pose.y) * h) * s;
			const [x1, y1] = [x0 * Math.cos(c) - y0 * Math.sin(c), x0 * Math.sin(c) + y0 * Math.cos(c)];
			const [x2, z2] = [x1 * Math.cos(b), -x1 * Math.sin(b)];
			const [y3, z3] = [y1 * Math.cos(a) - z2 * Math.sin(a), y1 * Math.sin(a) + z2 * Math.cos(a)];
			const k = depth / (depth - z3);
			return [x2 * k, y3 * k];
		});
		const inside = [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]].every(([px, py]) =>
			quad.every(([qx, qy], n) => {
				const [rx, ry] = quad[(n + 1) % 4];
				return (rx - qx) * (py - qy) - (ry - qy) * (px - qx) >= 0;
			}));
		if (inside) return extra * 1.005;
	}
	return 3;
};

// Mỗi track tự nghiêng theo cùng một máy quay. Track trong `front` (chữ, icon) nghiêng theo nhưng không bị phóng, để luôn nằm gọn trong khung.
export const CameraLayer: React.FC<{camera: Camera; front: boolean; children: React.ReactNode}> = ({camera, front, children}) => {
	const {fps, width, height} = useVideoConfig();
	const pose = poseAt(camera.moves, useCurrentFrame() / fps);
	const depth = width * 1.3;
	const tilt = front ? 0.5 : 1; // chữ nghiêng nhẹ hơn cảnh: tạo chiều sâu và không tràn mép
	const scale = front ? 1 + (pose.zoom - 1) * 0.08 : pose.zoom * coverScale(pose, width, height, depth);
	const pan = front ? '' : ` translate(${(0.5 - pose.x) * 100}%, ${(0.5 - pose.y) * 100}%)`;
	return (
		<AbsoluteFill style={{transform: `perspective(${depth}px) rotateX(${pose.rx * tilt}deg) rotateY(${pose.ry * tilt}deg) rotateZ(${pose.rz * tilt}deg) scale(${scale})${pan}`}}>
			{children}
		</AbsoluteFill>
	);
};
