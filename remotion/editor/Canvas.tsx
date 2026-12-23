import type {PlayerRef} from '@remotion/player';
import {useRef, useState} from 'react';
import {samplePose} from '../src/motion.ts';
import type {Box, TimelineData, TimelineItem} from '../src/types';
import {fallback} from './Inspector';
import {allItems, boxOf, canKey, canPlace, isCaption, mapItems, moveBox, putKey, scaleBox, setPath, shownBox, type Manifest, type Safe} from './model';
import {useNow} from './useNow';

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
	const {now, playing} = useNow(player, timeline.fps);
	const [guide, setGuide] = useState<{x: boolean; y: boolean} | null>(null); // có = đang kéo

	const showingAt = (t: number) => timeline.tracks.filter((t) => !t.hidden).flatMap((t) => t.items)
		.filter((i) => canPlace(i) && i.start <= t + 0.001 && i.start + i.duration > t + 0.001);
	const chosenAt = (t: number) => (selected.length === 1 ? showingAt(t).find((i) => i.id === selected[0]) : undefined);
	const chosen = chosenAt(now);

	const seen = (i: TimelineItem, at = now) => shownBox(i, at - i.start);
	const keyed = (i: TimelineItem) => Boolean(i.keyframes?.length) && canKey(i);
	/** Mục đã có mốc: kéo hay phóng là đặt mốc ngay tại vạch thời gian, không dời cả đường chạy. */
	const changeKey = (item: TimelineItem, at: number, dx: number, dy: number, k: number) => {
		const p = samplePose(item.keyframes, at - item.start);
		const patch = {x: Math.max(-3, Math.min(3, p.x + dx)), y: Math.max(-3, Math.min(3, p.y + dy)), scale: Math.max(0.05, Math.min(10, p.scale * k))};
		return mapItems(timeline, new Set([item.id]), (i) => putKey(i, at - i.start, timeline.fps, patch));
	};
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
		const time = player ? player.getCurrentFrame() / timeline.fps : now; // vạch vừa dời xong thì `now` có thể chưa kịp đổi
		const r = root.current!.getBoundingClientRect();
		const at = (m: {clientX: number; clientY: number}) => [(m.clientX - r.left) / r.width, (m.clientY - r.top) / r.height] as const;
		const [x0, y0] = at(e);
		const chosen = chosenAt(time);
		// mục nhỏ nhất dưới con trỏ, bằng nhau thì lớp trên: lớp phủ toàn khung không che mất chữ
		const hit = showingAt(time).filter((i) => inside(seen(i, time), x0, y0)).reduce<TimelineItem | undefined>((a, b) => (!a || seen(b, time).w * seen(b, time).h <= seen(a, time).w * seen(a, time).h ? b : a), undefined);
		const target = chosen && (corner || inside(seen(chosen, time), x0, y0)) ? chosen : hit;
		// hình phủ toàn khung phải được chọn trước mới kéo được, để không lỡ tay làm lệch video chính
		const movable = editable && target && (target === chosen || target.box);
		if (target !== chosen) onSelect(target ? [target.id] : []);
		const from = target && seen(target, time);
		const base = target && boxOf(target);
		let last: TimelineData | null = null;
		const move = (m: PointerEvent) => {
			if (!movable || !from || !base || (!last && Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) < 4)) return;
			const [x, y] = at(m);
			if (corner) {
				const far = (px: number, py: number) => Math.hypot((px - from.x - from.w / 2) * r.width, (py - from.y - from.h / 2) * r.height);
				const k = far(x, y) / Math.max(1, far(x0, y0));
				const box = scaleBox(base, k);
				last = keyed(target) ? changeKey(target, time, 0, 0, k) : change(target, box, box.w / base.w);
				setGuide({x: false, y: false});
			} else {
				const n = moveBox(from, x - x0, y - y0);
				last = keyed(target) ? changeKey(target, time, n.dx, n.dy, 1) : change(target, n.box);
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

	const box = chosen && seen(chosen);
	return (
		<div className="canvas" ref={root} onPointerDown={(e) => grab(e, false)}
			onMouseDown={(e) => { e.preventDefault(); (document.activeElement as HTMLElement | null)?.blur(); }} onDragStart={(e) => e.preventDefault()}>
			{guide && safe && <div className="safe" style={{top: pct(safe.top), bottom: pct(safe.bottom), left: pct(safe.left), right: pct(safe.right)}}><span>Vùng an toàn</span></div>}
			{guide?.x && <div className="mid x" />}
			{guide?.y && <div className="mid y" />}
			{!playing && box && (
				<div className={`frame ${editable ? 'live' : ''}`} style={{left: pct(box.x), top: pct(box.y), width: pct(box.w), height: pct(box.h), transform: box.rotate ? `rotate(${box.rotate}deg)` : undefined}}>
					{editable && ['tl', 'tr', 'bl', 'br'].map((c) => <i key={c} className={c} onPointerDown={(e) => grab(e, true)} />)}
				</div>
			)}
		</div>
	);
};
