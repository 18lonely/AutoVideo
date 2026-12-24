// Mặt bảng mạch: bó đường mạch bẻ góc 45 độ, lỗ hàn hai đầu, tín hiệu sáng chạy dọc mạch. Lặp theo ô nên phủ được mặt bàn rộng.
import React, {useId} from 'react';
import {random} from 'remotion';

const TILE = 1200;
const LINES = 3; // số đường trong một bó
const GAP = 24;

const bundles = Array.from({length: 9}, (_, b) => {
	const r = (k: string) => random(`mach-${b}-${k}`);
	const y = 50 + b * 130;
	const x = 40 + Math.round(r('x') * 10) * 40;
	const [a, c] = [160 + Math.round(r('a') * 5) * 40, 160 + Math.round(r('c') * 5) * 40];
	const down = r('d') > 0.5;
	return Array.from({length: LINES}, (_, i) => {
		const lane = i * GAP;
		const top = down ? y : y + 72;
		// lệch chỗ bẻ góc theo làn để các đường trong bó song song và cách đều
		const bend = x + a + (down ? -1 : 1) * lane * 0.414;
		const end = bend + 72 + c - lane;
		return {d: `M${x + lane} ${top + lane}H${bend}l72 ${down ? 72 : -72}H${end}`, from: [x + lane, top + lane], to: [end, top + lane + (down ? 72 : -72)]};
	});
});

export const Circuit: React.FC<{t: number; line: string; signal: string}> = ({t, line, signal}) => {
	const id = `mach-${useId().replace(/[^\w-]/g, '')}`;
	return (
		<svg width="100%" height="100%" style={{position: 'absolute', inset: 0}} aria-hidden>
			<defs>
				<pattern id={id} width={TILE} height={TILE} patternUnits="userSpaceOnUse">
					{bundles.flat().map(({d, from, to}, i) => (
						<g key={i} fill="none" stroke={line} strokeWidth={4}>
							<path d={d} />
							{[from, to].map(([cx, cy], k) => <circle key={k} cx={cx} cy={cy} r={8} fill={k ? line : 'none'} />)}
						</g>
					))}
					{bundles.map((lines, b) => {
						const speed = 0.16 + random(`nhanh-${b}`) * 0.1;
						const at = (t * speed + random(`lech-${b}`)) % 1;
						return <path key={b} d={lines[b % LINES].d} pathLength={1} fill="none" stroke={signal} strokeWidth={5} strokeLinecap="round"
							strokeDasharray="0.09 2" strokeDashoffset={-(at * 1.4 - 0.2)} />;
					})}
				</pattern>
			</defs>
			<rect width="100%" height="100%" fill={`url(#${id})`} />
		</svg>
	);
};
