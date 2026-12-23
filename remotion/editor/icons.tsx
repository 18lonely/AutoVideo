const P: Record<string, string> = {
	play: 'M7 4.5v15l12-7.5z', pause: 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z',
	undo: 'M9 7 4.5 11.5 9 16M5 11.5h9a5 5 0 0 1 0 10h-2', redo: 'm15 7 4.5 4.5L15 16M19 11.5h-9a5 5 0 0 0 0 10h2',
	start: 'M6 5v14M19 5 9 12l10 7z', trash: 'M5 7h14M10 7V4.5h4V7M7 7l1 13h8l1-13',
	sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4',
	moon: 'M19.5 14A8 8 0 0 1 10 4.5a8 8 0 1 0 9.5 9.5', eye: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5',
	eyeOff: 'M4 4l16 16M9.5 5.9A9 9 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-3 3.7M6 7.6A17 17 0 0 0 2.5 12S6 18.5 12 18.5a9 9 0 0 0 3.6-.8',
	sound: 'M4 9.5v5h3.5L12 18.5v-13L7.5 9.5zM15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11', mute: 'M4 9.5v5h3.5L12 18.5v-13L7.5 9.5zM16 9.5l5 5M21 9.5l-5 5',
	prev: 'M15 5l-7 7 7 7', next: 'M9 5l7 7-7 7', plus: 'M12 5v14M5 12h14', copy: 'M9 9h10v11H9zM15 9V4H5v11h4', paste: 'M8 5H5v15h14V5h-3M8 3.5h8v4H8zM8.5 12h7M8.5 16h5',
	split: 'M12 3v18M8.5 8 4.5 12l4 4M15.5 8l4 4-4 4', magnet: 'M5 4h4v8a3 3 0 0 0 6 0V4h4v8a7 7 0 0 1-14 0zM5 8h4M15 8h4',
	fit: 'M4 9V5h4M20 9V5h-4M4 15v4h4M20 15v4h-4', chevron: 'm7 10 5 5 5-5', close: 'M6 6l12 12M18 6 6 18', pen: 'M4 20l1-4.5L16 4.5 19.5 8 8.5 19z',
};
const SOLID = new Set(['play', 'pause']);
export const Icon: React.FC<{name: keyof typeof P & string; size?: number}> = ({name, size = 18}) => (
	<svg width={size} height={size} viewBox="0 0 24 24" fill={SOLID.has(name) ? 'currentColor' : 'none'} stroke="currentColor"
		strokeWidth={SOLID.has(name) ? 0 : 1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
		<path d={P[name]} />
	</svg>
);
