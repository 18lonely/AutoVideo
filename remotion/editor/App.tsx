import {Player, type PlayerRef} from '@remotion/player';
import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {TimelineComposition} from '../src/Timeline';
import type {TimelineData, TimelineItem} from '../src/types';
import {Canvas} from './Canvas';
import {HistoryPanel} from './HistoryPanel';
import {Icon} from './icons';
import {Inspector} from './Inspector';
import {agentName, countKinds} from './labels';
import {Library, STARTERS, type AddHow, type TextKind} from './Library';
import {
	ApiError, allItems, api, canSplit, clock, copyItems, endOf, insertMain, isMain, mainTrack, pasteItems, place, preview, removeItems, rippleDelete, rippleTrim,
	splitAt, type Access, type Clip, type JobRow, type Manifest, type MediaRow, type OpenJob, type Safe, type Sources, type Staged,
} from './model';
import {TimelineView} from './TimelineView';

type Doc = {id: string; rev: string; title: string; timeline: TimelineData; staged: Staged; sources: Sources; access: Access; safe: Safe | null};
type Save = {state: 'saved' | 'saving'} | {state: 'error'; message: string};
export type Commit = (next: TimelineData, key?: string) => void;
export type TrimMain = (id: string, mode: 'left' | 'right', delta: number) => void;

const useHash = () => {
	const [h, setH] = useState(() => decodeURIComponent(location.hash.slice(1)));
	useEffect(() => {
		const on = () => setH(decodeURIComponent(location.hash.slice(1)));
		addEventListener('hashchange', on);
		return () => removeEventListener('hashchange', on);
	}, []);
	return h;
};

const ThemeButton: React.FC = () => {
	const [theme, setTheme] = useState(document.documentElement.dataset.theme ?? 'dark');
	const next = theme === 'dark' ? 'light' : 'dark';
	return (
		<button className="icon" title={next === 'light' ? 'Chuyển sang nền sáng' : 'Chuyển sang nền tối'} onClick={() => {
			document.documentElement.dataset.theme = next;
			localStorage.setItem('va-theme', next);
			setTheme(next);
		}}>
			<Icon name={theme === 'dark' ? 'sun' : 'moon'} />
		</button>
	);
};

export const App: React.FC = () => {
	const id = useHash();
	return id ? <Editor key={id} id={id} /> : <Home />;
};

const Home: React.FC = () => {
	const [rows, setRows] = useState<JobRow[] | null>(null);
	const [error, setError] = useState('');
	useEffect(() => {
		document.title = 'Chọn video · VideoAuto';
		api<JobRow[]>('jobs').then(setRows, (e: Error) => setError(e.message));
	}, []);
	return (
		<main className="home">
			<header><h1>Bàn dựng</h1><ThemeButton /></header>
			{error && <p className="bad">{error}</p>}
			{rows?.length === 0 && <p>Chưa có video nào. Nhờ AI tạo video mới rồi mở lại trang này.</p>}
			<ul>
				{rows?.map((j) => (
					<li key={j.id}>
						<a href={j.has_timeline ? `#${encodeURIComponent(j.id)}` : undefined} aria-disabled={!j.has_timeline}>
							<strong>{j.title}</strong>
							<span>{j.pipeline}</span>
							<span>{j.has_timeline ? j.step : 'Chưa có timeline'}</span>
							<span>{j.holder ? `${agentName(j.holder)} đang giữ` : 'Không ai giữ'}</span>
						</a>
					</li>
				))}
			</ul>
		</main>
	);
};

const Editor: React.FC<{id: string}> = ({id}) => {
	const [doc, setDoc] = useState<Doc | null>(null);
	const [error, setError] = useState('');
	const [save, setSave] = useState<Save>({state: 'saved'});
	const [prep, setPrep] = useState<{busy: boolean; error?: string}>({busy: false}); // chuẩn bị file: tách chủ thể, bộ màu, lọc ồn
	const [selected, setSelected] = useState<string[]>([]);
	const [tab, setTab] = useState<'props' | 'add' | 'history'>('props');
	const [notice, setNotice] = useState('');
	const [manifest, setManifest] = useState<Manifest>({});
	const [stacks, setStacks] = useState<{undo: TimelineData[]; redo: TimelineData[]}>({undo: [], redo: []});
	const [player, setPlayer] = useState<PlayerRef | null>(null);
	const [asking, setAsking] = useState(false);
	const [draft, setDraft] = useState<TimelineData | null>(null); // đang kéo trên khung hình, chưa ghi
	const [everyCaption, setEveryCaption] = useState(true);
	const [ripple, setRipple] = useState(localStorage.getItem('va-ripple') !== 'off');

	const rev = useRef('');
	const latest = useRef<TimelineData | null>(null); // bản mới nhất trên màn hình
	const dirty = useRef(false);
	const saving = useRef(false);
	const epoch = useRef(0); // tăng mỗi lần lưu: bỏ kết quả hỏi thăm đã cũ
	const timer = useRef(0);
	const lastKey = useRef<{key?: string; at: number}>({at: 0});

	const prepping = useRef(false);
	const prepAgain = useRef(false);
	const prepare = useCallback(async () => {
		prepAgain.current = true;
		if (prepping.current) return;
		prepping.current = true;
		const slow = setTimeout(() => setPrep({busy: true}), 1500);
		let error: string | undefined;
		while (prepAgain.current) {
			prepAgain.current = false;
			try {
				const staged = await api<Staged>(`jobs/${encodeURIComponent(id)}/staged`);
				error = undefined;
				setDoc((d) => d && {...d, staged});
			} catch (e) {
				error = (e as Error).message;
			}
		}
		clearTimeout(slow);
		prepping.current = false;
		setPrep({busy: false, error});
	}, [id]);

	const load = useCallback(async () => {
		const j = await api<OpenJob>(`jobs/${encodeURIComponent(id)}`);
		window.remotion_staticBase = `/media/${encodeURIComponent(id)}`;
		rev.current = j.rev;
		latest.current = j.timeline;
		dirty.current = false;
		epoch.current++;
		setDoc(j);
		setStacks({undo: [], redo: []});
		setSave({state: 'saved'});
		setError('');
		document.title = `${j.title} · VideoAuto`;
		void prepare();
	}, [id, prepare]);

	useEffect(() => {
		load().catch((e: Error) => setError(e.message));
		api<Manifest>('templates').then(setManifest, () => undefined);
	}, [load]);

	const flush = useCallback(async () => {
		if (saving.current || !dirty.current || !latest.current) return;
		saving.current = true;
		epoch.current++;
		const sent = latest.current;
		dirty.current = false;
		setSave({state: 'saving'});
		try {
			const r = await api<{rev: string; sources: Sources}>(`jobs/${encodeURIComponent(id)}/save`, {base: rev.current, timeline: sent});
			rev.current = r.rev;
			setDoc((d) => d && {...d, rev: r.rev, sources: {...d.sources, ...r.sources}});
			setSave({state: 'saved'});
			void prepare();
		} catch (e) {
			if (e instanceof ApiError && e.status === 409) {
				setNotice(e.message);
				await load().catch((x: Error) => setError(x.message));
			} else {
				dirty.current = true;
				setSave({state: 'error', message: (e as Error).message});
			}
			return;
		} finally {
			saving.current = false;
			epoch.current++;
		}
		if (dirty.current) void flush();
	}, [id, load, prepare]);

	const show = useCallback((next: TimelineData) => {
		latest.current = next;
		dirty.current = true;
		setDoc((d) => d && {...d, timeline: next});
		clearTimeout(timer.current);
		timer.current = window.setTimeout(() => void flush(), 250);
	}, [flush]);

	// key: gõ liên tiếp vào cùng một ô thì gộp thành một bước hoàn tác
	const commit = useCallback<Commit>((next, key) => {
		const prev = latest.current!;
		const now = Date.now();
		const merge = key !== undefined && lastKey.current.key === key && now - lastKey.current.at < 1000;
		lastKey.current = {key, at: now};
		setStacks((s) => ({undo: merge ? s.undo : [...s.undo.slice(-99), prev], redo: []}));
		show(next);
	}, [show]);

	const step = useCallback((dir: 'undo' | 'redo') => {
		const from = stacks[dir];
		if (!from.length || !doc?.access.editable) return;
		const other = dir === 'undo' ? 'redo' : 'undo';
		const now = latest.current!;
		lastKey.current = {at: 0};
		setStacks({...stacks, [dir]: from.slice(0, -1), [other]: [...stacks[other], now]});
		show(from[from.length - 1]);
	}, [stacks, show, doc?.access.editable]);

	// AI sửa ở nơi khác thì tự nạp lại
	useEffect(() => {
		if (!doc) return;
		const t = setInterval(async () => {
			const at = epoch.current;
			const r = await api<{rev: string; access: Access}>(`jobs/${encodeURIComponent(id)}/rev`).catch(() => null);
			if (!r || at !== epoch.current || saving.current) return;
			setDoc((d) => (d && JSON.stringify(d.access) !== JSON.stringify(r.access) ? {...d, access: r.access} : d));
			if (r.rev !== rev.current && !dirty.current) {
				await load().then(() => setNotice('AI vừa sửa timeline. Xem chi tiết ở mục Lịch sử.'), (e: Error) => setNotice(e.message));
			}
		}, 1000);
		return () => clearInterval(t);
	}, [doc === null, id, load]);

	useEffect(() => {
		const warn = (e: BeforeUnloadEvent) => dirty.current && e.preventDefault();
		addEventListener('beforeunload', warn);
		return () => removeEventListener('beforeunload', warn);
	}, []);

	useEffect(() => {
		if (!notice) return;
		const t = setTimeout(() => setNotice(''), 7000);
		return () => clearTimeout(t);
	}, [notice]);

	// Font tự nạp ở đây: thành phần render chỉ nạp font có sẵn lúc mở
	const fontKey = doc?.staged.fonts.map((f) => f.src).join('|') ?? '';
	useEffect(() => {
		for (const f of doc?.staged.fonts ?? []) {
			if ([...document.fonts].some((x) => x.family.replace(/"/g, '') === f.family)) continue;
			const face = new FontFace(f.family, `url("/media/${encodeURIComponent(id)}/${f.src}")`);
			document.fonts.add(face);
			face.load().catch(() => setNotice(`Không nạp được font ${f.src}`));
		}
	}, [fontKey, id]);

	const inputProps = useMemo(() => (doc ? {timeline: preview(draft ?? doc.timeline, doc.staged.timeline), fonts: []} : null), [doc?.timeline, doc?.staged, draft]);
	const editable = doc?.access.editable ?? false;

	const sources = useRef<Sources>({});
	sources.current = doc?.sources ?? {};
	const tell = (dropped: TimelineItem[]) => dropped.length && setNotice(`Đã bỏ theo đoạn bị cắt: ${countKinds(dropped)}. Ctrl+Z để lấy lại.`);

	const remove = useCallback(() => {
		if (!editable || !selected.length || !latest.current) return;
		const ids = new Set(selected);
		if (ripple) {
			const r = rippleDelete(latest.current, ids);
			commit(r.timeline);
			tell(r.dropped);
		} else commit(removeItems(latest.current, ids));
		setSelected([]);
	}, [editable, selected, commit, ripple]);

	const trimMain = useCallback<TrimMain>((clip, mode, delta) => {
		const r = rippleTrim(latest.current!, clip, mode, delta, sources.current);
		commit(r.timeline);
		tell(r.dropped);
	}, [commit]);

	const split = useCallback(() => {
		const t = latest.current;
		if (!editable || !t || !player) return;
		const at = player.getCurrentFrame() / t.fps;
		const under = (i: TimelineItem) => i.start < at && i.start + i.duration > at;
		// mục đang chọn nằm dưới vạch, không có thì clip chính
		const picked = allItems(t).filter((i) => selected.includes(i.id) && under(i));
		const items = picked.length ? picked : (mainTrack(t)?.items ?? []).filter(under);
		const r = splitAt(t, new Set(items.map((i) => i.id)), at);
		if (!r.created.length) {
			return setNotice(items.length && !items.some(canSplit) ? 'Chữ động không tách đôi được vì nó sẽ chạy hiệu ứng lại từ đầu.'
				: 'Không tách được ở đây. Đưa vạch thời gian vào giữa clip, cách mép ít nhất 0,1 giây.');
		}
		commit(r.timeline);
		setSelected(r.created);
	}, [editable, player, selected, commit]);

	const clipboard = useRef<Clip[]>([]);
	const [copied, setCopied] = useState(0);
	const copy = useCallback(() => {
		if (!latest.current || !selected.length) return;
		clipboard.current = copyItems(latest.current, new Set(selected));
		setCopied(clipboard.current.length);
	}, [selected]);
	const paste = useCallback(() => {
		const t = latest.current;
		if (!editable || !t || !player || !clipboard.current.length) return;
		const r = pasteItems(t, clipboard.current, player.getCurrentFrame() / t.fps, ripple, sources.current);
		commit(r.timeline);
		setSelected(r.created);
	}, [editable, player, ripple, commit]);

	/** Chỗ đặt mục mới: ở vạch thời gian, không làm video dài thêm trừ khi vạch đã ở gần cuối. */
	const slot = (t: TimelineData, want: number) => {
		const end = endOf(t);
		const start = Math.min(player ? player.getCurrentFrame() / t.fps : 0, end);
		if (end - start < 0.2) return {start: end, duration: want};
		return {start, duration: end - start >= 1 ? Math.min(want, end - start) : want};
	};
	const addMedia = (m: MediaRow, how: AddHow) => {
		const t = latest.current;
		if (!editable || !t) return;
		const type = m.kind as 'video' | 'image' | 'audio';
		const long = m.duration ?? 3; // ảnh: 3 giây
		const base = {type, src: m.src, ...m.preset};
		let r: {timeline: TimelineData; id: string};
		if (how === 'main') r = insertMain(t, {...base, id: 'clip', start: 0, duration: long}, player ? player.getCurrentFrame() / t.fps : 0, sources.current);
		else if (how === 'music') r = place(t, {...base, id: 'music', start: 0, duration: Math.min(long, endOf(t)), volume: 0.2, duck: {level: 0.35, fade: 0.4}}, 'audio', 'music');
		else if (how === 'audio') r = place(t, {...base, id: 'audio', ...slot(t, long)}, 'audio', 'sfx');
		else {
			const item: TimelineItem = {...base, id: type === 'image' ? 'image' : 'overlay', ...slot(t, long)};
			if (m.sticker && m.width && m.height) { // hình nền trong suốt: vừa phải ở giữa khung, rồi kéo góc để phóng
				const tall = ((0.5 * t.width) / t.height) * (m.height / m.width);
				const k = Math.min(1, 0.5 / tall);
				item.box = {x: 0.5 - 0.25 * k, y: 0.5 - (tall * k) / 2, w: 0.5 * k, h: tall * k};
				item.fit = 'contain';
			}
			r = place(t, item, 'overlay', 'overlay');
		}
		commit(r.timeline);
		setSelected([r.id]);
	};
	const addText = (kind: TextKind) => {
		const t = latest.current;
		if (!editable || !t) return;
		const {left, right} = doc?.safe ?? {left: 0.05, right: 0.05};
		const at = {id: kind === 'text' ? 'text' : 'title', ...slot(t, 3)};
		const {y, h, props} = kind === 'text' ? {y: 0.4, h: 0.2, props: {}} : STARTERS[kind];
		const box = {x: left, y, w: Math.round((1 - left - right) * 1000) / 1000, h};
		const r = place(t, kind === 'text'
			? {...at, type: 'text', text: 'Chữ mới', box, style: {font_size: Math.round(t.height * 0.045), stroke_width: 8}}
			: {...at, type: 'component', component: kind, box, props: structuredClone(props) as Record<string, unknown>}, 'text', kind === 'text' ? 'text' : 'titles');
		commit(r.timeline);
		setSelected([r.id]);
		setTab('props'); // để gõ chữ ngay
		if (kind !== 'text') player?.seekTo(Math.round((at.start + Math.min(kind in {KineticTitle: 1, LowerThird: 1} ? 1 : 2.2, at.duration * 0.8)) * t.fps)); // khung đầu của chữ động còn trống
	};

	useEffect(() => {
		const on = (e: KeyboardEvent) => {
			const el = e.target as HTMLElement;
			if (el.closest('input:not([type=range]):not([type=checkbox]), textarea, select, dialog')) return;
			const ctrl = e.ctrlKey || e.metaKey;
			const k = e.key.toLowerCase();
			if (ctrl && k === 'z') step(e.shiftKey ? 'redo' : 'undo');
			else if (ctrl && k === 'y') step('redo');
			else if (ctrl && k === 'c' && selected.length && !String(getSelection())) copy();
			else if (ctrl && k === 'v' && clipboard.current.length) paste();
			else if (ctrl) return;
			else if (k === ' ' && !el.closest('button')) player?.toggle();
			else if (k === 's') split();
			else if (k === 'delete' || k === 'backspace') remove();
			else if (k === 'escape') setSelected([]);
			else if ((k === 'arrowleft' || k === 'arrowright') && !el.closest('input')) {
				player?.pause();
				player?.seekTo(Math.max(0, player.getCurrentFrame() + (k === 'arrowleft' ? -1 : 1) * (e.shiftKey ? 10 : 1)));
			} else return;
			e.preventDefault();
		};
		addEventListener('keydown', on);
		return () => removeEventListener('keydown', on);
	}, [player, remove, split, step, copy, paste, selected]);

	const take = async (force: boolean) => {
		setAsking(false);
		try {
			const access = await api<Access>(`jobs/${encodeURIComponent(id)}/take`, {force});
			setDoc((d) => d && {...d, access});
		} catch (e) {
			setNotice((e as Error).message);
		}
	};
	const release = async () => {
		await flush();
		if (dirty.current) return setNotice('Còn thay đổi chưa lưu được, chưa trả lại cho AI.');
		const access = await api<Access>(`jobs/${encodeURIComponent(id)}/release`, {}).catch((e: Error) => void setNotice(e.message));
		if (access) setDoc((d) => d && {...d, access});
	};

	if (!doc || !inputProps) {
		return <main className="home"><header><h1>{error ? 'Chưa mở được video' : 'Đang mở video…'}</h1><ThemeButton /></header>
			{error && <><p className="bad pre">{error}</p><p><a href="#">Chọn video khác</a></p></>}</main>;
	}
	const {timeline, access} = doc;
	const problem = save.state === 'error' ? save.message : prep.error && `Đã lưu nhưng chưa chuẩn bị được file để xem và render. Sửa hoặc hoàn tác mục bị lỗi:\n${prep.error}`;
	const frames = Math.max(1, Math.round(endOf(timeline) * timeline.fps));

	return (
		<div className="desk">
			<header className="top">
				<a className="home-link" href="#" title="Chọn video khác"><Icon name="chevron" size={16} /></a>
				<h1 title={doc.id}>{doc.title}</h1>
				<span className={`save ${save.state}`} role="status" title={save.state === 'error' ? save.message : undefined}>
					{!editable ? 'Chỉ xem' : save.state === 'saved' && prep.busy ? 'Đã lưu. Đang chuẩn bị hình…' : save.state === 'saved' ? 'Đã lưu' : save.state === 'saving' ? 'Đang lưu…' : 'Chưa lưu được'}
				</span>
				<div className="grow" />
				<button className="icon" title="Hoàn tác (Ctrl+Z)" disabled={!editable || !stacks.undo.length} onClick={() => step('undo')}><Icon name="undo" /></button>
				<button className="icon" title="Làm lại (Ctrl+Y)" disabled={!editable || !stacks.redo.length} onClick={() => step('redo')}><Icon name="redo" /></button>
				<ThemeButton />
				{editable
					? <button onClick={release} title="Nhả quyền sửa để AI làm tiếp">Trả lại cho AI</button>
					: <button className="primary" onClick={() => (access.holder || access.timeline_done ? setAsking(true) : void take(false))}><Icon name="pen" size={15} /> Chỉnh sửa</button>}
			</header>

			{(problem || notice) && (
				<div className={`notice ${problem ? 'bad' : ''}`} role="alert">
					<span className="pre">{problem || notice}</span>
					{!problem && <button className="icon" title="Đóng" onClick={() => setNotice('')}><Icon name="close" size={14} /></button>}
				</div>
			)}

			<section className="stage">
				<div className="screen" style={{aspectRatio: `${timeline.width} / ${timeline.height}`}}>
					<Player ref={setPlayer} component={TimelineComposition} inputProps={inputProps} durationInFrames={frames} fps={timeline.fps}
						compositionWidth={timeline.width} compositionHeight={timeline.height} style={{width: '100%', height: '100%'}}
						numberOfSharedAudioTags={8} spaceKeyToPlayOrPause={false} acknowledgeRemotionLicense
						errorFallback={({error: e}) => <div className="crash">Không vẽ được khung hình này: {e.message}</div>} />
					<Canvas timeline={draft ?? timeline} selected={selected} onSelect={(s) => { setSelected(s); if (s.length) setTab('props'); }} player={player} editable={editable}
						safe={doc.safe} manifest={manifest} everyCaption={everyCaption} onDraft={setDraft} onDrop={commit} />
				</div>
				<Transport player={player} fps={timeline.fps} total={frames / timeline.fps} />
			</section>

			<aside className="side">
				<nav role="tablist">
					<button role="tab" aria-selected={tab === 'props'} onClick={() => setTab('props')}>Thuộc tính</button>
					<button role="tab" aria-selected={tab === 'add'} onClick={() => setTab('add')}>Thêm</button>
					<button role="tab" aria-selected={tab === 'history'} onClick={() => setTab('history')}>Lịch sử</button>
				</nav>
				<div className="panel">
					{tab === 'props'
						? <Inspector timeline={timeline} sources={doc.sources} selected={selected} manifest={manifest} editable={editable} commit={commit} onDelete={remove}
							everyCaption={everyCaption} onEveryCaption={setEveryCaption} player={player}
							trimMain={ripple ? (i) => isMain(timeline, i) ? trimMain : null : () => null} />
						: tab === 'add' ? <Library job={id} editable={editable} onMedia={addMedia} onText={addText} />
						: <HistoryPanel job={id} stamp={doc.rev} onPick={(i) => { setSelected([i]); }} />}
				</div>
			</aside>

			<TimelineView job={id} timeline={timeline} sources={doc.sources} selected={selected} onSelect={(s) => { setSelected(s); setTab('props'); }}
				editable={editable} commit={commit} player={player} trimMain={trimMain} onSplit={split} ripple={ripple}
				onCopy={copy} onPaste={paste} copied={copied}
				onRipple={() => { localStorage.setItem('va-ripple', ripple ? 'off' : 'on'); setRipple(!ripple); }} />

			{asking && <AskTake access={access} onYes={() => void take(Boolean(access.holder))} onNo={() => setAsking(false)} />}
		</div>
	);
};

const AskTake: React.FC<{access: Access; onYes: () => void; onNo: () => void}> = ({access, onYes, onNo}) => (
	<dialog ref={(d) => { if (d && !d.open) { d.showModal(); d.querySelector<HTMLElement>('.primary')?.focus(); } }} onCancel={onNo}>
		<h2>Chuyển sang chỉnh sửa?</h2>
		{access.holder && (
			<p>
				{agentName(access.holder)} đang giữ video này, hoạt động lần cuối lúc {new Date(access.holder_seen!).toLocaleString('vi-VN')}.{' '}
				{access.holder_active ? 'Có thể AI đang làm dở. Nếu tiếp tục, AI sẽ không ghi được cho đến khi bạn trả lại.' : 'AI đã ngừng hoạt động.'}
			</p>
		)}
		{access.timeline_done && <p>Bước dựng timeline đã xong. Sửa tiếp thì các bước sau, như xem trước và kiểm tra, phải làm lại.</p>}
		<footer><button onClick={onNo}>Chỉ xem</button><button className="primary" onClick={onYes}>Chỉnh sửa</button></footer>
	</dialog>
);

const Transport: React.FC<{player: PlayerRef | null; fps: number; total: number}> = ({player, fps, total}) => {
	const [playing, setPlaying] = useState(false);
	const [volume, setVolume] = useState(1);
	const now = useRef<HTMLSpanElement>(null);
	useEffect(() => {
		if (!player) return;
		const on = () => { if (now.current) now.current.textContent = clock(player.getCurrentFrame() / fps); };
		const play = () => setPlaying(true);
		const pause = () => setPlaying(false);
		on();
		player.addEventListener('frameupdate', on);
		player.addEventListener('play', play);
		player.addEventListener('pause', pause);
		return () => {
			player.removeEventListener('frameupdate', on);
			player.removeEventListener('play', play);
			player.removeEventListener('pause', pause);
		};
	}, [player, fps]);
	return (
		<div className="transport">
			<button className="icon" title="Về đầu" onClick={() => player?.seekTo(0)}><Icon name="start" /></button>
			<button className="play" title={playing ? 'Tạm dừng (phím cách)' : 'Phát (phím cách)'} onClick={(e) => player?.toggle(e)}><Icon name={playing ? 'pause' : 'play'} size={20} /></button>
			<span className="time"><span ref={now}>0:00.00</span> / {clock(total)}</span>
			<label className="vol" title="Âm lượng nghe thử, không đổi video"><Icon name="sound" size={16} />
				<input type="range" min={0} max={1} step={0.05} value={volume} aria-label="Âm lượng nghe thử" onChange={(e) => { setVolume(+e.target.value); player?.setVolume(+e.target.value); }} />
			</label>
		</div>
	);
};
