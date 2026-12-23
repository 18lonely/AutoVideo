import type {PlayerRef} from '@remotion/player';
import {useEffect, useRef, useState} from 'react';
import type {Box, TimelineData, TimelineItem} from '../src/types';
import {fallback} from './Inspector';
import {allItems, boxOf, canPlace, isCaption, mapItems, moveBox, scaleBox, setPath, type Manifest, type Safe} from './model';

type Props = {
	timeline: TimelineData; selected: string[]; onSelect: (ids: string[]) => void; player: PlayerRef | null; editable: boolean; safe: Safe | null; manifest: Manifest;
	everyCaption: boolean; // phụ đề: kéo một dòng thì mọi dòng theo
	onDraft: (t: TimelineData | null) => void; onDrop: (t: TimelineData) => void;
};

const inside = (b: Box, x: number, y: number) => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h;
const pct = (n: number) => `${n * 100}%`;

/** Lớp trong suốt trên khung hình: bấm để chọn, kéo để dời, kéo góc để phóng. */
export const Canvas: React.FC<Props> = ({timeline, selected, onSelect, player, editable, safe, manifest, everyCaption, onDraft, onDrop}) => {
	const root = useRef<HTMLDivElement>(null);
	const [now, setNow] = useState(0);
	const [playing, setPlaying] = useState(false);
	const [guide, setGuide] = useState<{x: boolean; y: boolean} | null>(null); // có = đang kéo
	useEffect(() => {
		if (!player) return;
		const seek = () => { if (!player.isPlaying()) setNow(player.getCurrentFrame() / timeline.fps); };
		const play = () => setPlaying(true);
		const pause = () => { setPlaying(false); setNow(player.getCurrentFrame() / timeline.fps); };
		seek();
		player.addEventListener('frameupdate', seek);
		player.addEventListener('play', play);
		player.addEventListener('pause', pause);
		return () => { player.removeEventListener('frameupdate', seek); player.removeEventListener('play', play); player.removeEventListener('pause', pause); };
	}, [player, timeline.fps]);

	const showing = timeline.tracks.filter((t) => !t.hidden).flatMap((t) => t.items)
		.filter((i) => canPlace(i) && i.start <= now + 0.001 && i.start + i.duration > now + 0.001);
	const chosen = selected.length === 1 ? showing.find((i) => i.id === selected[0]) : undefined;

	const change = (item: TimelineItem, box: Box, k = 1) => {
		const ids = new Set(isCaption(item) && everyCaption ? allItems(timeline).filter(isCaption).map((i) => i.id) : [item.id]);
		return mapItems(timeline, ids, (i) => {
			const next = setPath(i, 'box', box);
			if (k === 1 || (i.type !== 'text' && i.type !== 'component')) return next;
			const auto = i.type === 'text' ? Math.round(timeline.height * 0.045) : Number(fallback(manifest[i.component ?? '']?.props.font_size?.description) ?? NaN);
			const size = Number((i.type === 'text' ? i.style : i.props)?.font_size ?? auto);
			return Number.isFinite(size) ? setPath(next, i.type === 'text' ? 'style.font_size' : 'props.font_size', Math.max(8, Math.round(size * k))) : next;
		});
	};

	const grab = (e: React.PointerEvent, corner: boolean) => {
		if (e.button !== 0) return;
		e.stopPropagation();
		if (player?.isPlaying()) return player.pause();
		const r = root.current!.getBoundingClientRect();
		const at = (m: {clientX: number; clientY: number}) => [(m.clientX - r.left) / r.width, (m.clientY - r.top) / r.height] as const;
		const [x0, y0] = at(e);
		// mục nhỏ nhất dưới con trỏ, bằng nhau thì lớp trên: lớp phủ toàn khung không che mất chữ
		const hit = showing.filter((i) => inside(boxOf(i), x0, y0)).reduce<TimelineItem | undefined>((a, b) => (!a || boxOf(b).w * boxOf(b).h <= boxOf(a).w * boxOf(a).h ? b : a), undefined);
		const target = chosen && (corner || inside(boxOf(chosen), x0, y0)) ? chosen : hit;
		// hình phủ toàn khung phải được chọn trước mới kéo được, để không lỡ tay làm lệch video chính
		const movable = editable && target && (target === chosen || target.box);
		if (target !== chosen) onSelect(target ? [target.id] : []);
		const from = target && boxOf(target);
		let last: TimelineData | null = null;
		const move = (m: PointerEvent) => {
			if (!movable || !from || (!last && Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) < 4)) return;
			const [x, y] = at(m);
			if (corner) {
				const far = (px: number, py: number) => Math.hypot((px - from.x - from.w / 2) * r.width, (py - from.y - from.h / 2) * r.height);
				const box = scaleBox(from, far(x, y) / Math.max(1, far(x0, y0)));
				last = change(target, box, box.w / from.w);
				setGuide({x: false, y: false});
			} else {
				const n = moveBox(from, x - x0, y - y0);
				last = change(target, n.box);
				setGuide({x: n.snapX, y: n.snapY});
			}
			onDraft(last);
		};
		const stop = () => {
			removeEventListener('pointermove', move);
			removeEventListener('pointerup', up);
			removeEventListener('pointercancel', stop);
			removeEventListener('keydown', esc, true);
			setGuide(null);
			onDraft(null);
		};
		const up = () => {
			stop();
			if (last) onDrop(last);
			else if (!corner && hit && hit !== target) onSelect([hit.id]);
		};
		const esc = (k: KeyboardEvent) => { if (k.key === 'Escape') { k.stopPropagation(); stop(); } };
		addEventListener('pointermove', move);
		addEventListener('pointerup', up);
		addEventListener('pointercancel', stop);
		addEventListener('keydown', esc, true);
	};

	const box = chosen && boxOf(chosen);
	return (
		<div className="canvas" ref={root} onPointerDown={(e) => grab(e, false)}>
			{guide && safe && <div className="safe" style={{top: pct(safe.top), bottom: pct(safe.bottom), left: pct(safe.left), right: pct(safe.right)}}><span>Vùng an toàn</span></div>}
			{guide?.x && <div className="mid x" />}
			{guide?.y && <div className="mid y" />}
			{!playing && box && (
				<div className={`frame ${editable ? 'live' : ''}`} style={{left: pct(box.x), top: pct(box.y), width: pct(box.w), height: pct(box.h)}}>
					{editable && ['tl', 'tr', 'bl', 'br'].map((c) => <i key={c} className={c} onPointerDown={(e) => grab(e, true)} />)}
				</div>
			)}
		</div>
	);
};
