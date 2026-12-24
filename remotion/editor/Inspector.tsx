import type {PlayerRef} from '@remotion/player';
import {useEffect, useId, useState} from 'react';
import {before} from '../src/motion.ts';
import type {Crop, Keyframe, TimelineData, TimelineItem} from '../src/types';
import type {Commit, TrimMain} from './App';
import {Icon} from './icons';
import {ANIM, BLEND, FIELD, OPTIONS, TRANSITIONS, itemName, kindName, trackName} from './labels';
import {dataText, parseData} from './model';
import {
	accepts, addTrack, allItems, api, applyDrag, canKey, clampDelta, clock, dropKey, isCaption, isMedia, keyAt, mapItems, moveToTrack, putKey, retext, setPath, setSpeed, words, type Manifest, type MediaRow,
	type Sources,
} from './model';
import {useNow} from './useNow';

type Props = {
	timeline: TimelineData; sources: Sources; selected: string[]; manifest: Manifest; editable: boolean; commit: Commit; onDelete: () => void;
	trimMain: (id: string) => TrimMain | null; // có = clip chính đang bật tự dồn
	everyCaption: boolean; onEveryCaption: (v: boolean) => void;
	player: PlayerRef | null;
};
type Put = (path: string, value: unknown) => void;

const Row: React.FC<{label: string; title?: string; children: (id: string) => React.ReactNode}> = ({label, title, children}) => {
	const id = useId();
	return <div className="field"><label htmlFor={id} title={title}>{label}</label>{children(id)}</div>;
};

const Num: React.FC<{label: string; value: number | undefined; hint?: string; min?: number; max?: number; step?: number; unit?: string; title?: string; slider?: boolean; late?: boolean; onChange: (v: number | undefined) => void}> = ({
	label, value, hint, min, max, step = 1, unit, title, slider, late, onChange}) => {
	const [text, setText] = useState(value?.toString() ?? '');
	const [focus, setFocus] = useState(false);
	useEffect(() => { if (!focus) setText(value === undefined ? '' : String(+value.toFixed(3))); }, [value, focus]);
	const put = (s: string, now = !late) => {
		setText(s);
		if (!now) return; // late: chờ Enter hoặc rời ô, vì gõ dở "1" của "10" đã cắt mất đoạn sau
		if (s.trim() === '') return hint !== undefined ? onChange(undefined) : undefined;
		const n = Number(s.replace(',', '.'));
		if (Number.isFinite(n) && (min === undefined || n >= min) && (max === undefined || n <= max)) onChange(n);
	};
	return (
		<Row label={label} title={title}>{(id) => (
			<span className="num">
				{slider && <input type="range" min={min} max={max} step={step} aria-label={label} value={value ?? Number(hint) ?? 0} onChange={(e) => onChange(+e.target.value)} />}
				<input id={id} inputMode="decimal" value={text} placeholder={hint} onFocus={() => setFocus(true)} onBlur={() => { setFocus(false); if (late && Number(text.replace(',', '.')) !== +(value ?? NaN).toFixed(3)) put(text, true); }} onChange={(e) => put(e.target.value)}
					onKeyDown={(e) => {
						if (e.key === 'Enter') return e.currentTarget.blur();
						if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
						e.preventDefault();
						put(String(+((value ?? (Number(hint) || 0)) + (e.key === 'ArrowUp' ? step : -step)).toFixed(3)));
					}} />
				{unit && <small>{unit}</small>}
			</span>
		)}</Row>
	);
};

const Color: React.FC<{label: string; value?: string; hint?: string; onChange: (v: string | undefined) => void}> = ({label, value, hint, onChange}) => {
	const shown = value ?? hint;
	const hex = /^#[0-9a-f]{6}$/i.test(shown ?? '') ? shown! : '#000000';
	return (
		<Row label={label}>{(id) => (
			<span className="color">
				<input type="color" id={id} value={hex} onChange={(e) => onChange(e.target.value)} style={shown ? undefined : {opacity: 0.35}} />
				<input value={value ?? ''} placeholder={hint ?? 'không có'} aria-label={`${label}, mã màu`} onChange={(e) => onChange(e.target.value.trim() || undefined)} />
			</span>
		)}</Row>
	);
};

const Pick: React.FC<{label: string; value: string; options: [string, string][]; onChange: (v: string) => void}> = ({label, value, options, onChange}) => (
	<Row label={label}>{(id) => <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select>}</Row>
);
const Check: React.FC<{label: string; value: boolean; onChange: (v: boolean) => void}> = ({label, value, onChange}) => (
	<label className="check"><input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} />{label}</label>
);
const Text: React.FC<{label: string; value: string; title?: string; long?: boolean; onChange: (v: string) => void}> = ({label, value, title, long, onChange}) => {
	const [text, setText] = useState(value);
	const [focus, setFocus] = useState(false);
	useEffect(() => { if (!focus) setText(value); }, [value, focus]);
	const common = {value: text, onFocus: () => setFocus(true), onBlur: () => setFocus(false), onChange: (e: {target: {value: string}}) => { setText(e.target.value); onChange(e.target.value); }};
	return <div className="field tall"><label title={title}>{label}{long ? <textarea rows={3} {...common} /> : <input {...common} />}</label></div>;
};

type FontRow = {src: string; id: string; name: string; thumb: boolean};
const Font: React.FC<{label?: string; value?: string; sources: Sources; onChange: (v: string | undefined) => void}> = ({label = 'Font', value, sources, onChange}) => {
	const [open, setOpen] = useState(false);
	const [q, setQ] = useState('');
	const [rows, setRows] = useState<FontRow[] | null>(null);
	const [error, setError] = useState('');
	useEffect(() => {
		if (!open) return;
		let live = true;
		const t = setTimeout(() => api<FontRow[]>(`fonts?q=${encodeURIComponent(q)}`).then((r) => live && setRows(r), (e: Error) => live && setError(e.message)), 200);
		return () => { live = false; clearTimeout(t); };
	}, [open, q]);
	return (
		<div className="font">
			<Row label={label}>{(id) => <button id={id} aria-expanded={open} onClick={() => setOpen(!open)}><span>{value ? (sources[value]?.name ?? value).replace(/\.\w+$/, '') : 'Mặc định'}</span><Icon name="chevron" size={14} /></button>}</Row>
			{open && (
				<div className="fonts">
					<input autoFocus placeholder="Tìm font có đủ dấu tiếng Việt" aria-label="Tìm font" value={q} onChange={(e) => setQ(e.target.value)} />
					{error && <p className="bad">{error}</p>}
					{rows?.length === 0 && <p className="hint">Không có font nào khớp.</p>}
					<ul>
						{value && <li><button onClick={() => onChange(undefined)}>Mặc định</button></li>}
						{rows?.map((f) => <li key={f.id}><button aria-pressed={f.src === value} onClick={() => onChange(f.src)}>{f.thumb && <img loading="lazy" alt="" src={`/api/fonts/${f.id}/thumb`} />}<span>{f.name}</span></button></li>)}
					</ul>
				</div>
			)}
		</div>
	);
};

// "Cỡ chữ px, mặc định 90" → "90"
export const fallback = (d?: string) => /mặc định (#[0-9a-f]{6}|-?[\d.]+)/i.exec(d ?? '')?.[1];

export const Inspector: React.FC<Props> = ({timeline, sources, selected, manifest, editable, commit, onDelete, trimMain, everyCaption, onEveryCaption, player}) => {
	const items = allItems(timeline).filter((i) => selected.includes(i.id));
	if (!items.length) {
		return <div className="empty"><p>Chọn một mục trên timeline để xem và đổi chữ, màu, font, thời gian, âm lượng.</p>
			<dl><dt>Phím cách</dt><dd>Phát / dừng</dd><dt>← →</dt><dd>Lùi / tiến 1 khung, giữ Shift là 10</dd><dt>S</dt><dd>Tách đôi clip ở vạch thời gian</dd><dt>Ctrl+C, Ctrl+V</dt><dd>Sao chép, dán ở vạch thời gian</dd><dt>Ctrl+Z</dt><dd>Hoàn tác</dd><dt>Delete</dt><dd>Xoá mục đang chọn</dd></dl></div>;
	}
	if (items.length > 1) {
		return <div className="group"><h2>Đang chọn {items.length} mục</h2><p className="hint">Kéo để dời cả nhóm. Chọn một mục để đổi thuộc tính.</p>
			<button className="danger" disabled={!editable} onClick={onDelete}><Icon name="trash" size={15} /> Xoá {items.length} mục</button></div>;
	}
	const item = items[0];
	const caption = isCaption(item);
	const captions = new Set(allItems(timeline).filter(isCaption).map((i) => i.id));
	const only = new Set([item.id]);
	const put = (ids: Set<string>, fn: (i: TimelineItem) => TimelineItem, key: string) => commit(mapItems(timeline, ids, fn), `${item.id}:${key}`);
	const set: Put = (path, value) => put(only, (i) => setPath(i, path, value), path);
	const look: Put = (path, value) => put(caption && everyCaption ? captions : only, (i) => setPath(i, path, value), path); // kiểu chữ: áp cho mọi phụ đề nếu bật
	const pull = trimMain(item.id);
	const resize = (v: number | undefined) => {
		if (v === undefined) return;
		if (!pull) return put(only, (i) => applyDrag(i, 'right', clampDelta([i], 'right', v - i.duration, sources)), 'duration');
		const d = clampDelta([item], 'right', v - item.duration, sources, true);
		if (Math.abs(d) > 0.0005) pull(item.id, 'right', d);
	};

	const home = timeline.tracks.find((t) => t.items.includes(item))!;
	const toTrack = (id: string) => {
		if (id) return commit(moveToTrack(timeline, only, id));
		const kind = item.type === 'audio' ? 'audio' : item.type === 'text' || item.type === 'component' ? 'text' : 'overlay';
		const r = addTrack(timeline, kind, kind === 'audio' ? 'sfx' : kind);
		commit(moveToTrack(r.timeline, only, r.id));
	};

	return (
		<fieldset disabled={!editable} key={item.id}>
			<div className="group">
				<h2><small>{kindName(item)}</small>{itemName(item, sources)}</h2>
				<Num label="Bắt đầu" value={item.start} min={0} step={0.1} unit="giây" onChange={(v) => v !== undefined && set('start', v)} />
				<Num label="Thời lượng" value={item.duration} min={0.1} step={0.1} unit="giây" late={Boolean(pull)} onChange={resize} />
				<p className="hint">Từ {clock(item.start)} đến {clock(item.start + item.duration)}</p>
				{isMedia(item) && <Num label="Tốc độ" title="Nhanh hơn thì clip ngắn lại, phần hình được dùng giữ nguyên" value={item.playback_rate ?? 1} min={0.25} max={4} step={0.25} unit="lần" late
					onChange={(v) => v && v !== (item.playback_rate ?? 1) && commit(setSpeed(timeline, item.id, v, Boolean(pull), sources))} />}
				<Pick label="Hàng" value={home.id} options={[...timeline.tracks.filter((t) => t === home || accepts(timeline, t, item)).map((t): [string, string] => [t.id, trackName(t.id)]), ['', 'Hàng mới']]} onChange={toTrack} />
			</div>
			{(item.type === 'text' || item.type === 'component') && <Words item={item} manifest={manifest} sources={sources} set={set} look={look}
				caption={caption && <Check label={`Áp kiểu chữ cho cả ${captions.size} phụ đề`} value={everyCaption} onChange={onEveryCaption} />}
				dataTo={(d) => put(only, (i) => setPath(setPath(i, 'props.labels', d.labels), 'props.values', d.values), 'data')}
				retextTo={(t) => t.trim() && put(only, (i) => setPath(i, 'props.words', retext(words(i), t)), 'words')} />}
			{item.type === 'color' && <div className="group"><h3>Màu</h3><Color label="Màu nền" value={item.style?.color as string} onChange={(v) => v && set('style.color', v)} /></div>}
			{isMedia(item) && <Sound item={item} set={set} />}
			{(item.type === 'video' || item.type === 'image' || item.type === 'color' || item.type === 'component') && (before(home.items, item) || item.transition) && <Cut item={item} linked={Boolean(before(home.items, item))} set={set} />}
			{canKey(item) && <Keys item={item} fps={timeline.fps} player={player} change={(fn, key) => put(only, fn, key)} />}
			{item.type !== 'audio' && <Picture item={item} set={set} look={look} />}
			{(item.type === 'video' || item.type === 'image') && <Colors item={item} set={set} />}
			{(item.type === 'video' || item.type === 'image') && <Effects item={item} sources={sources} set={set} />}
			<div className="group"><button className="danger" onClick={onDelete}><Icon name="trash" size={15} /> Xoá mục này</button></div>
		</fieldset>
	);
};

const Words: React.FC<{item: TimelineItem; manifest: Manifest; sources: Sources; set: Put; look: Put; caption: React.ReactNode; retextTo: (t: string) => void;
	dataTo: (d: {labels: string[]; values: number[]}) => void}> = ({item, manifest, sources, set, look, caption, retextTo, dataTo}) => {
	if (item.type === 'text') {
		const st = item.style ?? {};
		return (
			<div className="group"><h3>Chữ</h3>
				<Text label="Nội dung" long value={item.text ?? ''} onChange={(v) => set('text', v)} />
				<Font value={st.font_file as string} sources={sources} onChange={(v) => set('style.font_file', v)} />
				<Num label="Cỡ chữ" value={st.font_size as number} hint="tự động" min={8} max={600} step={2} onChange={(v) => set('style.font_size', v)} />
				<Color label="Màu chữ" value={st.color as string} hint="#ffffff" onChange={(v) => set('style.color', v)} />
				<Num label="Độ dày viền" value={st.stroke_width as number} hint="0" min={0} max={60} onChange={(v) => set('style.stroke_width', v)} />
				<Color label="Màu viền" value={st.stroke_color as string} hint="#000000" onChange={(v) => set('style.stroke_color', v)} />
				<Color label="Nền chữ" value={st.background as string} onChange={(v) => set('style.background', v)} />
				<Pick label="Căn chữ" value={(st.align as string) ?? 'center'} options={[['left', 'Trái'], ['center', 'Giữa'], ['right', 'Phải']]} onChange={(v) => set('style.align', v)} />
				<Pick label="Chỗ đặt" value={(st.position as string) ?? 'center'} options={[['top', 'Trên'], ['center', 'Giữa'], ['bottom', 'Dưới']]} onChange={(v) => set('style.position', v)} />
			</div>
		);
	}
	const props = item.props ?? {};
	return (
		<div className="group"><h3>Chữ</h3>
			{isCaption(item) && <Text label="Nội dung" long value={words(item).map((w) => w.t).join(' ')} onChange={retextTo} />}
			{caption}
			{Object.entries(manifest[item.component ?? '']?.props ?? {}).map(([k, spec]) => {
				const path = `props.${k}`;
				const label = k === 'style' ? 'Kiểu xuất hiện' : FIELD[k] ?? k;
				const options = OPTIONS[`${item.component}.${k}`];
				const v = props[k];
				if (k === 'labels') return <Text key={k} label="Số liệu (mỗi dòng: Tên: số)" title="Ví dụ: Tháng 1: 1.500 hoặc Giá: 2,5" long
					value={dataText((v as string[]) ?? [], (props.values as number[]) ?? [])} onChange={(x) => { const d = parseData(x); if (d) dataTo(d); }} />;
				if (k === 'values') return null; // sửa chung với tên ở ô trên
				if (k === 'font_file' || k.endsWith('_font')) return <Font key={k} label={label} value={v as string} sources={sources} onChange={(x) => look(path, x)} />;
				if (options) return <Pick key={k} label={label} value={(v as string) ?? options[0][0]} options={options} onChange={(x) => look(path, x)} />;
				if (k.endsWith('color')) return <Color key={k} label={label} value={v as string} hint={fallback(spec.description)} onChange={(x) => look(path, x)} />;
				if (spec.type === 'number') return <Num key={k} label={label} title={spec.description} value={v as number} hint={fallback(spec.description) ?? 'tự động'} step={/scale|stagger|fill|taper|spread|^[xy]$/.test(k) ? 0.05 : 1} onChange={(x) => look(path, x)} />;
				if (spec.type === 'boolean') return <Check key={k} label={label} value={Boolean(v)} onChange={(x) => look(path, x)} />;
				if (spec.type === 'string') return <Text key={k} label={label} title={spec.description} long={k === 'text'} value={(v as string) ?? ''} onChange={(x) => set(path, x || (spec.required ? x : undefined))} />;
				if (spec.type === 'string[]') return <Text key={k} label={`${label} (cách nhau dấu phẩy)`} value={((v as string[]) ?? []).join(', ')} onChange={(x) => { const l = x.split(',').map((s) => s.trim()).filter(Boolean); set(path, l.length ? l : undefined); }} />;
				if (spec.type === 'number[]') return <Text key={k} label={`${label} (cách nhau dấu phẩy)`} title={spec.description} value={((v as number[]) ?? []).join(', ')} onChange={(x) => {
					const l = x.split(',').map((s) => s.trim()).filter(Boolean).map(Number);
					if (l.every(Number.isFinite)) set(path, l.length ? l : undefined);
				}} />;
				return null; // đường chạy chữ, mốc từng từ: sửa qua AI
			})}
		</div>
	);
};

const Sound: React.FC<{item: TimelineItem; set: Put}> = ({item, set}) => {
	const noise = item.denoise ?? 0;
	const noises: [string, string][] = [['0', 'Tắt'], ['12', 'Vừa'], ['20', 'Mạnh']];
	if (!noises.some(([v]) => +v === noise)) noises.push([String(noise), `${noise} dB`]);
	return (
		<div className="group"><h3>Âm thanh</h3>
			<Num label="Âm lượng" slider value={(item.volume ?? 1) * 100} min={0} max={400} step={5} unit="%" onChange={(v) => v !== undefined && set('volume', Math.round(v) / 100)} />
			<Num label="To dần đầu" value={item.fade_in ?? 0} min={0} step={0.1} unit="giây" onChange={(v) => v !== undefined && set('fade_in', v || undefined)} />
			<Num label="Nhỏ dần cuối" value={item.fade_out ?? 0} min={0} step={0.1} unit="giây" onChange={(v) => v !== undefined && set('fade_out', v || undefined)} />
			<Pick label="Lọc ồn nền" value={String(noise)} options={noises} onChange={(v) => set('denoise', +v || undefined)} />
			{item.type === 'audio' && <Check label="Nhạc nền: tự nhỏ khi có giọng" value={Boolean(item.duck)} onChange={(v) => set('duck', v ? {} : undefined)} />}
			{item.duck && <Num label="Mức khi có giọng" slider value={(item.duck.level ?? 0.35) * 100} min={5} max={95} step={5} unit="%" onChange={(v) => v !== undefined && set('duck.level', v / 100)} />}
		</div>
	);
};

const Picture: React.FC<{item: TimelineItem; set: Put; look: Put}> = ({item, set, look}) => {
	const box = item.box;
	const file = item.type === 'video' || item.type === 'image';
	const c = item.crop ?? {x: 0, y: 0, w: 1, h: 1};
	const edges = {left: c.x, right: 1 - c.x - c.w, top: c.y, bottom: 1 - c.y - c.h};
	const trim = (side: keyof typeof edges, v: number) => {
		const other = {left: 'right', right: 'left', top: 'bottom', bottom: 'top'}[side] as keyof typeof edges;
		const e = {...edges, [side]: Math.min(v, 0.95 - edges[other])}; // luôn chừa lại ít nhất 5%
		const r = (n: number) => Math.round(n * 1000) / 1000;
		const next: Crop = {x: r(Math.max(0, e.left)), y: r(Math.max(0, e.top)), w: r(1 - Math.max(0, e.left) - Math.max(0, e.right)), h: r(1 - Math.max(0, e.top) - Math.max(0, e.bottom))};
		set('crop', next.w === 1 && next.h === 1 ? undefined : next);
	};
	return (
		<div className="group"><h3>Hình</h3>
			<Pick label="Lúc hiện" value={item.animation_in ?? 'none'} options={ANIM} onChange={(v) => set('animation_in', v)} />
			<Pick label="Lúc ẩn" value={item.animation_out ?? 'none'} options={ANIM.filter(([v]) => v !== 'zoom-in' && v !== 'flash')} onChange={(v) => set('animation_out', v)} />
			<Num label="Độ rõ" slider value={(item.opacity ?? 1) * 100} min={0} max={100} step={5} unit="%" onChange={(v) => v !== undefined && set('opacity', v / 100)} />
			{(item.type === 'video' || item.type === 'image') && <Pick label="Lấp khung" value={item.fit ?? 'cover'} options={[['cover', 'Lấp đầy, cắt phần thừa'], ['contain', 'Vừa khung, thấy hết hình']]} onChange={(v) => set('fit', v)} />}
			<Pick label="Hoà trộn" value={item.blend ?? 'normal'} options={BLEND} onChange={(v) => set('blend', v === 'normal' ? undefined : v)} />
			<Num label="Xoay" slider value={item.rotation ?? 0} min={-180} max={180} step={1} unit="độ" onChange={(v) => v !== undefined && look('rotation', v || undefined)} />
			{file && <>
				<Check label="Lật trái – phải" value={Boolean(item.flip_h)} onChange={(v) => set('flip_h', v || undefined)} />
				<Check label="Lật trên – dưới" value={Boolean(item.flip_v)} onChange={(v) => set('flip_v', v || undefined)} />
				{([['left', 'Cắt mép trái'], ['right', 'Cắt mép phải'], ['top', 'Cắt mép trên'], ['bottom', 'Cắt mép dưới']] as const).map(([k, n]) => (
					<Num key={k} label={n} slider value={Math.round(edges[k] * 1000) / 10} min={0} max={95} step={1} unit="%" onChange={(v) => v !== undefined && trim(k, v / 100)} />
				))}
			</>}
			<Check label="Đặt vị trí riêng (tắt: phủ toàn khung)" value={Boolean(box)} onChange={(v) => look('box', v ? {x: 0.1, y: 0.4, w: 0.8, h: 0.2} : undefined)} />
			{box && (['x', 'y', 'w', 'h'] as const).map((k) => (
				<Num key={k} label={{x: 'Cách trái', y: 'Cách trên', w: 'Rộng', h: 'Cao'}[k]} slider value={box[k] * 100} min={k === 'w' || k === 'h' ? 1 : -100} max={k === 'w' || k === 'h' ? 300 : 200}
					step={1} unit="%" onChange={(v) => v !== undefined && look(`box.${k}`, Math.round(v * 10) / 1000)} />
			))}
		</div>
	);
};

const GRADE = ['brightness', 'contrast', 'saturation', 'temperature', 'tint'] as const;
const Colors: React.FC<{item: TimelineItem; set: Put}> = ({item, set}) => (
	<div className="group"><h3>Chỉnh màu</h3>
		{GRADE.map((k) => <Num key={k} label={FIELD[k]} slider value={(item.grade?.[k] ?? 0) * 100} min={-100} max={100} step={1} onChange={(v) => v !== undefined && set(`grade.${k}`, v ? v / 100 : undefined)} />)}
		{GRADE.some((k) => item.grade?.[k]) && <button onClick={() => set('grade', undefined)}>Về màu gốc</button>}
	</div>
);

let luts: Promise<MediaRow[]> | null = null; // bộ màu trong kho, tải một lần
// Máy chủ phải tạo file riêng cho các hiệu ứng này. Tách phông không đi kèm tách chủ thể hay bộ màu; video trong suốt sẵn thì không dùng được cái nào.
const Effects: React.FC<{item: TimelineItem; sources: Sources; set: Put}> = ({item, sources, set}) => {
	const [rows, setRows] = useState<MediaRow[]>([]);
	const [error, setError] = useState('');
	useEffect(() => {
		let live = true;
		luts ??= api<MediaRow[]>('library?kind=lut&limit=600');
		luts.then((r) => live && setRows(r), (e: Error) => { luts = null; if (live) setError(e.message); });
		return () => { live = false; };
	}, []);
	if (item.transparent) return null;
	const key = item.chroma_key;
	const areas = Boolean(item.matte?.areas?.length);
	const options: [string, string][] = [['', 'Không'], ...rows.map((r): [string, string] => [r.src, r.name])];
	if (item.lut && !rows.some((r) => r.src === item.lut)) options.push([item.lut, sources[item.lut]?.name ?? item.lut]);
	return (
		<div className="group"><h3>Bộ màu và tách nền</h3>
			{!key && <>
				<Pick label="Bộ màu" value={item.lut ?? ''} options={options} onChange={(v) => set('lut', v || undefined)} />
				{error && <p className="bad">Không tải được bộ màu: {error}</p>}
				{item.lut && <Num label="Độ mạnh màu" slider value={(item.lut_strength ?? 1) * 100} min={0} max={100} step={5} unit="%" onChange={(v) => v !== undefined && set('lut_strength', v / 100)} />}
				<Pick label="Tách nền" value={item.matte ? (areas ? 'areas' : item.matte.subject ?? 'auto') : ''} options={[['', 'Tắt'], ['auto', 'Giữ chủ thể chính'], ['person', 'Chỉ giữ người'], ...(areas ? [['areas', 'Giữ vùng đã chọn'] as [string, string]] : [])]}
					onChange={(v) => v !== 'areas' && set('matte', v ? {...item.matte, areas: undefined, subject: v} : undefined)} />
				{item.matte && <p className="hint">Tách nền mất vài phút{item.type === 'video' ? ' và clip này sẽ không còn tiếng' : ''}.</p>}
			</>}
			{!item.lut && !item.matte && <Check label="Tách phông màu (phông xanh)" value={Boolean(key)} onChange={(v) => set('chroma_key', v ? {color: '#00ff00', similarity: 0.3, blend: 0.1} : undefined)} />}
			{key && <>
				<Color label="Màu phông" value={key.color} hint="#00ff00" onChange={(v) => v && /^#[0-9a-f]{6}$/i.test(v) && set('chroma_key.color', v)} />
				<Num label="Độ rộng màu" title="Còn sót viền phông thì tăng, mất chi tiết thì giảm" slider value={(key.similarity ?? 0.3) * 100} min={1} max={100} step={1} unit="%" onChange={(v) => v !== undefined && set('chroma_key.similarity', v / 100)} />
				<Num label="Độ mềm viền" slider value={(key.blend ?? 0.1) * 100} min={0} max={100} step={1} unit="%" onChange={(v) => v !== undefined && set('chroma_key.blend', v / 100)} />
			</>}
		</div>
	);
};

const Cut: React.FC<{item: TimelineItem; linked: boolean; set: Put}> = ({item, linked, set}) => {
	const t = item.transition;
	return (
		<div className="group"><h3>Chuyển cảnh vào clip này</h3>
			<Pick label="Kiểu" value={t?.type ?? (t ? 'dissolve' : '')} options={TRANSITIONS} onChange={(v) => set('transition', v ? {type: v, duration: t?.duration ?? 0.5} : undefined)} />
			{t && <Num label="Thời lượng" slider value={t.duration ?? 0.5} min={0.1} max={3} step={0.1} unit="giây" onChange={(v) => v !== undefined && set('transition.duration', v)} />}
			{t && !linked && <p className="hint">Chưa có tác dụng vì không có clip nào liền ngay trước trên cùng hàng.</p>}
		</div>
	);
};

// Mốc chuyển động: hai mốc khác nhau thì hình chạy dần từ mốc này sang mốc kia
const Keys: React.FC<{item: TimelineItem; fps: number; player: PlayerRef | null; change: (fn: (i: TimelineItem) => TimelineItem, key: string) => void}> = ({item, fps, player, change}) => {
	const {now} = useNow(player, fps);
	const t = now - item.start;
	const inside = t >= -0.001 && t <= item.duration + 0.001;
	const keys = (item.keyframes ?? []).filter((k) => k.t >= -0.001 && k.t <= item.duration + 0.001);
	const here = inside ? keyAt(item, t, fps) : undefined;
	const gap = 0.6 / fps;
	const prev = keys.filter((k) => k.t < t - gap).pop();
	const next = keys.find((k) => k.t > t + gap);
	const go = (k?: Keyframe) => { if (k) { player?.pause(); player?.seekTo(Math.round((item.start + k.t) * fps)); } };
	const put = (patch: Partial<Keyframe>) => change((i) => putKey(i, t, fps, patch), `key:${here?.t}:${Object.keys(patch)[0]}`);
	const num = (label: string, k: 'x' | 'y' | 'scale' | 'rotate' | 'opacity' | 'volume', base: number, min: number, max: number, step: number, unit: string, by = 100) => (
		<Num key={k} label={label} slider value={(here?.[k] ?? base) * by} min={min} max={max} step={step} unit={unit} onChange={(v) => v !== undefined && put({[k]: v / by})} />
	);
	return (
		<div className="group"><h3>{item.type === 'audio' ? 'Âm lượng theo thời gian' : 'Chuyển động'}</h3>
			<div className="choices">
				<button title="Mốc trước" aria-label="Mốc trước" disabled={!prev} onClick={() => go(prev)}><Icon name="prev" size={14} /></button>
				{here
					? <button onClick={() => change((i) => dropKey(i, here), 'keys')}>Bỏ mốc này</button>
					: <button disabled={!inside} onClick={() => change((i) => putKey(i, t, fps), 'keys')}>Đặt mốc ở vạch</button>}
				<button title="Mốc sau" aria-label="Mốc sau" disabled={!next} onClick={() => go(next)}><Icon name="next" size={14} /></button>
			</div>
			{!here && <p className="hint">{!inside ? 'Đưa vạch thời gian vào trong mục này để đặt mốc.' : keys.length ? `Có ${keys.length} mốc. ${item.type === 'audio' ? 'Bấm mũi tên để tới từng mốc.' : 'Kéo hoặc phóng trên hình sẽ đặt mốc mới ở vạch.'}` : 'Đặt ít nhất hai mốc ở hai thời điểm rồi đổi giá trị từng mốc.'}</p>}
			{here && item.type !== 'audio' && <>
				{num('Dời ngang', 'x', 0, -100, 100, 1, '%')}
				{num('Dời dọc', 'y', 0, -100, 100, 1, '%')}
				{num('Phóng', 'scale', 1, 5, 400, 5, '%')}
				{num('Xoay thêm', 'rotate', 0, -360, 360, 1, 'độ', 1)}
				{num('Độ rõ', 'opacity', 1, 0, 100, 5, '%')}
			</>}
			{here && isMedia(item) && num('Âm lượng', 'volume', 1, 0, 400, 5, '%')}
			{here && prev && <Pick label="Chạy tới mốc" value={here.ease ?? 'smooth'} options={[['smooth', 'Êm hai đầu'], ['linear', 'Đều'], ['out', 'Nhanh rồi hãm']]} onChange={(v) => put({ease: v as Keyframe['ease']})} />}
		</div>
	);
};
