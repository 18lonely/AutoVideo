import type {PlayerRef} from '@remotion/player';
import {memo, useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {before} from '../src/motion.ts';
import type {TimelineData, TimelineItem, Track} from '../src/types';
import type {Commit, TrimMain} from './App';
import {Icon} from './icons';
import {itemName, kindName, trackName} from './labels';
import {accepts, allItems, api, applyDrag, clampDelta, clock, endOf, isCaption, isMain, mainTrack, mapItems, moveToTrack, patchTrack, type DragMode, type Sources} from './model';

const HEAD = 148; // bề rộng cột tên hàng
const SNAP_PX = 7;
const STEPS = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300];

type Drag = {ids: Set<string>; mode: DragMode; delta: number; snap: number | null; track?: string};
type Props = {
	job: string;
	timeline: TimelineData;
	sources: Sources;
	selected: string[];
	onSelect: (ids: string[]) => void;
	editable: boolean;
	commit: Commit;
	player: PlayerRef | null;
	trimMain: TrimMain;
	onSplit: () => void;
	onCopy: () => void;
	onPaste: () => void;
	copied: number;
	ripple: boolean;
	onRipple: () => void;
};

const tone = (t: Track, i: TimelineItem) =>
	i.type === 'audio' ? 'audio' : i.type === 'text' || i.type === 'component' ? (isCaption(i) ? 'caption' : 'text') : t.kind === 'video' ? 'video' : 'overlay';

export const TimelineView: React.FC<Props> = ({job, timeline, sources, selected, onSelect, editable, commit, player, trimMain, onSplit, onCopy, onPaste, copied, ripple, onRipple}) => {
	const scroller = useRef<HTMLDivElement>(null);
	const head = useRef<HTMLDivElement>(null);
	const flag = useRef<HTMLSpanElement>(null);
	const [width, setWidth] = useState(0);
	const [zoom, setZoom] = useState(1); // 1 = vừa khung
	const [drag, setDrag] = useState<Drag | null>(null);
	const end = endOf(timeline);
	const pps = Math.max(1, (width - HEAD - 40) / end) * zoom;
	const live = useRef({pps, fps: timeline.fps});
	live.current = {pps, fps: timeline.fps};

	useEffect(() => {
		const el = scroller.current!;
		const ro = new ResizeObserver(() => setWidth(el.clientWidth));
		ro.observe(el);
		const wheel = (e: WheelEvent) => {
			if (!e.ctrlKey) return;
			e.preventDefault();
			setZoom((z) => Math.min(60, Math.max(1, z * (e.deltaY < 0 ? 1.2 : 1 / 1.2))));
		};
		el.addEventListener('wheel', wheel, {passive: false});
		return () => { ro.disconnect(); el.removeEventListener('wheel', wheel); };
	}, []);

	// Vạch thời gian chạy theo trình phát, không vẽ lại cả timeline
	const place = (follow: boolean) => {
		if (!player || !head.current) return;
		const t = player.getCurrentFrame() / live.current.fps;
		const x = HEAD + t * live.current.pps;
		head.current.style.transform = `translateX(${x}px)`;
		flag.current!.textContent = clock(t);
		const el = scroller.current!;
		if (follow && (x < el.scrollLeft + HEAD || x > el.scrollLeft + el.clientWidth - 30)) el.scrollLeft = x - HEAD - 60;
		head.current.style.visibility = x < el.scrollLeft + HEAD ? 'hidden' : 'visible'; // không đè lên cột tên hàng
	};
	useEffect(() => {
		if (!player) return;
		const on = () => place(player.isPlaying());
		player.addEventListener('frameupdate', on);
		return () => player.removeEventListener('frameupdate', on);
	}, [player]);
	useEffect(() => place(true), [pps, player]);

	const timeAt = (clientX: number) => {
		const el = scroller.current!;
		return (clientX - el.getBoundingClientRect().left + el.scrollLeft - HEAD) / pps;
	};
	const scrub = (e: React.PointerEvent) => {
		if (e.button !== 0) return;
		const seek = (x: number) => player?.seekTo(Math.round(Math.min(end, Math.max(0, timeAt(x))) * timeline.fps));
		player?.pause();
		seek(e.clientX);
		const move = (m: PointerEvent) => seek(m.clientX);
		const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); };
		addEventListener('pointermove', move);
		addEventListener('pointerup', up);
	};

	const grabNow = (e: React.PointerEvent, item: TimelineItem, mode: DragMode) => {
		if (e.button !== 0) return;
		e.stopPropagation();
		const multi = e.shiftKey || e.ctrlKey || e.metaKey;
		const has = selected.includes(item.id);
		const ids = multi ? (has ? selected.filter((s) => s !== item.id) : [...selected, item.id]) : has ? selected : [item.id];
		if (ids !== selected) onSelect(ids);
		if (!editable || multi) return;
		const set = new Set(mode === 'move' ? ids : [item.id]);
		const items = allItems(timeline).filter((i) => set.has(i.id));
		const marks = [0, (player?.getCurrentFrame() ?? 0) / timeline.fps, ...allItems(timeline).filter((i) => !set.has(i.id)).flatMap((i) => [i.start, i.start + i.duration])];
		const edges = mode === 'move' ? [item.start, item.start + item.duration] : [mode === 'left' ? item.start : item.start + item.duration];
		const from = e.clientX;
		const pull = ripple && mode !== 'move' && isMain(timeline, item.id);
		const home = timeline.tracks.find((t) => t.items.some((i) => i.id === item.id))!;
		const together = items.every((i) => home.items.includes(i)); // nhiều hàng cùng lúc thì chỉ dời theo thời gian
		// hàng đang nằm dưới con trỏ, nếu nhận được mọi mục đang kéo
		const rowAt = (m: PointerEvent) => {
			if (mode !== 'move' || !together) return undefined;
			const id = document.elementFromPoint(m.clientX, m.clientY)?.closest<HTMLElement>('[data-track]')?.dataset.track;
			const to = timeline.tracks.find((t) => t.id === id);
			return to && to !== home && items.every((i) => accepts(timeline, to, i)) ? to.id : undefined;
		};
		let current: Drag | null = null;
		const move = (m: PointerEvent) => {
			if (!current && Math.hypot(m.clientX - from, m.clientY - e.clientY) < 4) return;
			let delta = (m.clientX - from) / pps;
			let snap: number | null = null;
			if (!m.altKey) {
				let best = SNAP_PX / pps;
				const base = delta;
				for (const edge of edges) for (const k of marks) {
					const off = k - (edge + base);
					if (Math.abs(off) < best) { best = Math.abs(off); delta = base + off; snap = k; }
				}
			}
			const ok = clampDelta(items, mode, delta, sources, pull);
			current = {ids: set, mode, delta: ok, snap: ok === delta ? snap : null, track: rowAt(m)};
			setDrag(current);
		};
		const stop = () => {
			removeEventListener('pointermove', move);
			removeEventListener('pointerup', up);
			removeEventListener('keydown', esc, true);
			setDrag(null);
		};
		const up = () => {
			stop();
			if (current && Math.abs(current.delta) > 0.0005 && pull) trimMain(item.id, mode as 'left' | 'right', current.delta);
			else if (current && (current.track || Math.abs(current.delta) > 0.0005)) {
				const next = mapItems(timeline, set, (i) => applyDrag(i, mode, current!.delta));
				commit(current.track ? moveToTrack(next, set, current.track) : next);
			}
			else if (!current && has && selected.length > 1) onSelect([item.id]);
		};
		const esc = (k: KeyboardEvent) => { if (k.key === 'Escape') { k.stopPropagation(); stop(); } };
		addEventListener('pointermove', move);
		addEventListener('pointerup', up);
		addEventListener('keydown', esc, true);
	};

	// hàm ổn định để Clip không vẽ lại khi không đổi, nhưng luôn chạy bản mới nhất
	const grabRef = useRef(grabNow);
	grabRef.current = grabNow;
	const grab = useCallback((e: React.PointerEvent, i: TimelineItem, m: DragMode) => grabRef.current(e, i, m), []);

	// Lớp trên cùng của hình nằm trên cùng, âm thanh ở dưới
	const rows = useMemo(() => [...timeline.tracks.filter((t) => t.kind !== 'audio').reverse(), ...timeline.tracks.filter((t) => t.kind === 'audio')], [timeline.tracks]);
	const step = STEPS.find((s) => s * pps >= 64) ?? 600;
	const ticks = Array.from({length: Math.floor((end + 40 / pps) / step) + 1}, (_, n) => n * step);
	const chosen = new Set(selected);

	return (
		<section className="timeline">
			<div className="bar">
				<button className="tool" disabled={!editable} onClick={onSplit} title="Tách đôi clip ở vạch thời gian (phím S)"><Icon name="split" size={15} /> Tách đôi</button>
				<button className="tool" disabled={!editable} aria-pressed={ripple} onClick={onRipple}
					title="Cắt mép hoặc xoá clip ở hàng Video chính thì phía sau tự dồn lên, chữ và tiếng dời theo"><Icon name="magnet" size={15} /> Tự dồn: {ripple ? 'bật' : 'tắt'}</button>
				<button className="tool" disabled={!selected.length} onClick={onCopy} title="Sao chép mục đang chọn (Ctrl+C)"><Icon name="copy" size={15} /> Chép</button>
				<button className="tool" disabled={!editable || !copied} onClick={onPaste} title="Dán ở vạch thời gian (Ctrl+V)"><Icon name="paste" size={15} /> Dán</button>
				<span className="hint">{editable ? 'Kéo để dời hoặc chuyển hàng, kéo hai mép để cắt. Giữ Shift để chọn nhiều, Alt để không hút dính.' : 'Bấm “Chỉnh sửa” để kéo thả và đổi thuộc tính.'}</span>
				<div className="grow" />
				<button className="icon" title="Vừa khung" onClick={() => setZoom(1)}><Icon name="fit" size={16} /></button>
				<input type="range" min={0} max={1} step={0.01} aria-label="Phóng to timeline" title="Phóng to (Ctrl + lăn chuột)"
					value={Math.log(zoom) / Math.log(60)} onChange={(e) => setZoom(60 ** +e.target.value)} />
			</div>
			<div className="scroll" ref={scroller} onScroll={() => place(false)}>
				<div className="sheet" style={{width: HEAD + end * pps + 40}}>
					<div className="ruler" onPointerDown={scrub}>
						<div className="corner" onPointerDown={(e) => e.stopPropagation()} />
						{ticks.map((t) => <span key={t} style={{left: HEAD + t * pps}}>{step < 1 ? t.toFixed(2).replace(/0$/, '') + 's' : `${Math.floor(t / 60)}:${String(Math.round(t % 60)).padStart(2, '0')}`}</span>)}
					</div>
					{rows.map((t) => {
						const sound = t.kind === 'audio' || t.items.some((i) => i.type === 'video' && (i.volume ?? 1) > 0);
						const off = t.hidden || (t.kind === 'audio' && t.muted);
						return (
							<div key={t.id} data-track={t.id} className={`row ${t.kind} ${off ? 'off' : ''} ${drag?.track === t.id ? 'target' : ''}`} onPointerDown={(e) => { if (e.target === e.currentTarget) onSelect([]); }}>
								<div className="name" title={t.id}>
									<span>{trackName(t.id)}</span>
									{sound && <button className="icon" disabled={!editable} title={t.muted ? 'Bật tiếng hàng này' : 'Tắt tiếng hàng này'} aria-pressed={!!t.muted}
										onClick={() => commit(patchTrack(timeline, t.id, {muted: !t.muted}))}><Icon name={t.muted ? 'mute' : 'sound'} size={14} /></button>}
									{t.kind !== 'audio' && <button className="icon" disabled={!editable} title={t.hidden ? 'Hiện hàng này' : 'Ẩn hàng này'} aria-pressed={!!t.hidden}
										onClick={() => commit(patchTrack(timeline, t.id, {hidden: !t.hidden}))}><Icon name={t.hidden ? 'eyeOff' : 'eye'} size={14} /></button>}
									{!t.items.length && t !== mainTrack(timeline) && <button className="icon" disabled={!editable} title="Xoá hàng trống này"
										onClick={() => commit({...timeline, tracks: timeline.tracks.filter((x) => x.id !== t.id)})}><Icon name="trash" size={14} /></button>}
								</div>
								{t.items.map((raw) => {
									const i = drag?.ids.has(raw.id) ? applyDrag(raw, drag.mode, drag.delta) : raw;
									return <Clip key={raw.id} item={raw} start={i.start} duration={i.duration} pps={pps} tone={tone(t, raw)} name={itemName(raw, sources)}
										chosen={chosen.has(raw.id)} dragging={drag?.ids.has(raw.id) ?? false} editable={editable} job={job} grab={grab}
										enter={raw.transition && before(t.items, raw) ? Math.min(raw.transition.duration ?? 0.5, raw.duration) : 0}
										sound={Boolean(raw.src && sources[raw.src]?.audio && (raw.volume ?? 1) > 0)} />;
								})}
							</div>
						);
					})}
					{drag?.snap != null && <div className="snap" style={{left: HEAD + drag.snap * pps}} />}
					<div className="playhead" ref={head}><span ref={flag} onPointerDown={scrub}>0:00.00</span></div>
				</div>
			</div>
		</section>
	);
};

// Clip vừa tách/cắt chưa lưu xong thì máy chủ chưa có ảnh: thử lại vài lần
const Thumb: React.FC<{url: string}> = ({url}) => {
	const [n, setN] = useState(0);
	const [failed, setFailed] = useState(false);
	useEffect(() => {
		if (!failed || n >= 4) return;
		const t = setTimeout(() => { setFailed(false); setN(n + 1); }, 1500);
		return () => clearTimeout(t);
	}, [failed, n]);
	return failed ? null : <img src={`${url}&n=${n}`} alt="" draggable={false} onError={() => setFailed(true)} />;
};

// Sóng âm: tải một lần cho mỗi file nguồn, mọi clip cắt từ file đó dùng chung
type WaveData = {rate: number; peaks: number[]};
const waves = new Map<string, Promise<WaveData>>();
const Wave: React.FC<{job: string; item: TimelineItem; trim: number; duration: number; width: number}> = ({job, item, trim, duration, width}) => {
	const canvas = useRef<HTMLCanvasElement>(null);
	const [data, setData] = useState<WaveData | null>(null);
	const [n, setN] = useState(0);
	const key = `${job}|${item.src}`;
	useEffect(() => {
		let live = true;
		let retry = 0;
		if (!waves.has(key)) waves.set(key, api<WaveData>(`jobs/${encodeURIComponent(job)}/wave/${encodeURIComponent(item.id)}`));
		waves.get(key)!.then((d) => live && setData(d), () => {
			waves.delete(key);
			if (live && n < 4) retry = window.setTimeout(() => setN(n + 1), 1500); // clip vừa thêm chưa lưu xong
		});
		return () => { live = false; clearTimeout(retry); };
	}, [key, n]);
	const w = Math.min(6000, Math.round(width));
	const rate = item.playback_rate ?? 1;
	const volume = item.volume ?? 1;
	useEffect(() => {
		const el = canvas.current;
		const g = el?.getContext('2d');
		if (!el || !g || !data) return;
		const h = 40;
		el.width = w;
		el.height = h;
		g.fillStyle = getComputedStyle(el).color;
		const per = (duration * rate * data.rate) / w; // số cột nguồn trên mỗi điểm ảnh
		for (let x = 0; x < w; x++) {
			const a = Math.floor(trim * data.rate + x * per);
			let peak = 0;
			for (let k = a; k < Math.max(a + 1, a + per); k++) peak = Math.max(peak, data.peaks[k] ?? 0);
			const tall = Math.min(1, (peak / 100) * volume) * h;
			g.fillRect(x, h - tall, 1, tall);
		}
	}, [data, w, trim, duration, rate, volume]);
	return <canvas ref={canvas} aria-hidden />;
};

type ClipProps = {
	item: TimelineItem; start: number; duration: number; pps: number; tone: string; name: string; chosen: boolean; dragging: boolean;
	editable: boolean; job: string; sound: boolean; enter: number; grab: (e: React.PointerEvent, i: TimelineItem, m: DragMode) => void;
};
const Clip = memo<ClipProps>(({item, start, duration, pps, tone: color, name, chosen, dragging, editable, job, sound, enter, grab}) => {
	const w = duration * pps;
	const picture = (item.type === 'video' || item.type === 'image') && color === 'video' && w > 40;
	return (
		<div className={`clip ${color} ${chosen ? 'chosen' : ''} ${dragging ? 'dragging' : ''}`} style={{left: HEAD + start * pps, width: Math.max(2, w - 1)}}
			title={`${kindName(item)}: ${name}\n${clock(start)} – ${clock(start + duration)}`} onPointerDown={(e) => grab(e, item, 'move')}>
			{picture && <Thumb key={item.trim_start ?? 0} url={`/api/jobs/${encodeURIComponent(job)}/thumb/${encodeURIComponent(item.id)}?t=${item.trim_start ?? 0}`} />}
			{sound && w > 6 && <Wave job={job} item={item} width={w} duration={duration}
				trim={(item.trim_start ?? 0) + (duration === item.duration ? 0 : start - item.start) * (item.playback_rate ?? 1)} />}
			{enter > 0 && <b className="enter" style={{width: Math.max(8, enter * pps)}} />}
			{item.keyframes?.map((k) => ({...k, t: k.t - (duration === item.duration ? 0 : start - item.start)})).filter((k) => k.t >= 0 && k.t <= duration).map((k) => <b key={k.t} className="key" style={{left: k.t * pps}} />)}
			{w > 22 && <span>{name}</span>}
			{dragging && <em>{clock(start)} · {duration.toFixed(2)}s</em>}
			{editable && w > 14 && <><i className="l" onPointerDown={(e) => grab(e, item, 'left')} /><i className="r" onPointerDown={(e) => grab(e, item, 'right')} /></>}
		</div>
	);
});
