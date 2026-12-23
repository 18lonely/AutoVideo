import {useCallback, useEffect, useRef, useState} from 'react';
import {Icon} from './icons';
import {ApiError, api, clock, type MediaRow} from './model';

export type AddHow = 'main' | 'over' | 'audio' | 'music';
// Mẫu thêm được từ giao diện, kèm nội dung mẫu và chỗ đặt (y, h theo tỉ lệ khung) để người dùng sửa lại.
export const STARTERS = {
	KineticTitle: {name: 'Tiêu đề động', y: 0.4, h: 0.2, props: {text: 'Tiêu đề mới'}},
	PhraseText: {name: 'Cụm chữ', y: 0.65, h: 0.08, props: {text: 'Từ khoá', shadow: true}},
	SloganText: {name: 'Khẩu hiệu', y: 0.1, h: 0.2, props: {text: 'KHẨU HIỆU', sub: 'DÒNG PHỤ', shape: 'bend'}},
	StackText: {name: 'Chữ 3 tầng', y: 0.52, h: 0.16, props: {lead: 'câu dẫn', text: 'TỪ CHÍNH', tail: 'PHẦN ĐUÔI'}},
	LowerThird: {name: 'Thanh tên', y: 0.6, h: 0.12, props: {title: 'Tên', subtitle: 'Giới thiệu'}},
	CountUp: {name: 'Số đếm', y: 0.35, h: 0.25, props: {value: 100, suffix: '+', title: 'Chú thích'}},
	ProgressRing: {name: 'Vòng phần trăm', y: 0.3, h: 0.35, props: {percent: 75, title: 'Chú thích'}},
	BarChart: {name: 'Biểu đồ thanh', y: 0.28, h: 0.4, props: {title: 'Tiêu đề', labels: ['Mục A', 'Mục B', 'Mục C'], values: [30, 60, 90], panel_color: 'rgba(0,0,0,0.6)'}},
	LineChart: {name: 'Biểu đồ đường', y: 0.28, h: 0.4, props: {title: 'Tiêu đề', labels: ['Tháng 1', 'Tháng 2', 'Tháng 3', 'Tháng 4'], values: [10, 25, 40, 80], panel_color: 'rgba(0,0,0,0.6)'}},
	GlowChart: {name: 'Biểu đồ phát sáng', y: 0.5, h: 0.28, props: {title: 'Tiêu đề', labels: ['T1', 'T2', 'T3', 'T4'], values: [10, 25, 40, 80], marks: [2, 4]}},
	BulletList: {name: 'Danh sách', y: 0.28, h: 0.4, props: {text: 'Ý thứ nhất\nÝ thứ hai\nÝ thứ ba'}},
};
export type TextKind = 'text' | keyof typeof STARTERS;
type Props = {job: string; editable: boolean; onMedia: (m: MediaRow, how: AddHow) => void; onText: (k: TextKind) => void};

const PAGE = 60;
const TABS = [['own', 'Của video này'], ['video', 'Video'], ['image', 'Ảnh'], ['audio', 'Âm thanh']] as const;
type Tab = (typeof TABS)[number][0];
const MUSIC_SEC = 10; // ngắn hơn thì là tiếng động, không gợi ý làm nhạc nền

export const Library: React.FC<Props> = ({job, editable, onMedia, onText}) => {
	const [tab, setTab] = useState<Tab>('own');
	const [q, setQ] = useState('');
	const [limit, setLimit] = useState(PAGE);
	const [rows, setRows] = useState<MediaRow[] | null>(null);
	const [error, setError] = useState('');
	const [failed, setFailed] = useState(''); // lỗi chép file, giữ lại khi danh sách nạp xong
	const [busy, setBusy] = useState('');
	const [playing, setPlaying] = useState('');
	const audio = useRef<HTMLAudioElement | null>(null);
	const picker = useRef<HTMLInputElement>(null);
	const asked = useRef(0);

	const stop = () => { audio.current?.pause(); audio.current = null; setPlaying(''); };
	useEffect(() => stop, []);

	const load = useCallback(() => {
		const n = ++asked.current;
		const path = tab === 'own' ? `jobs/${encodeURIComponent(job)}/media` : `library?kind=${tab}&limit=${limit}&q=${encodeURIComponent(q)}`;
		return api<MediaRow[]>(path).then((r) => { if (n === asked.current) { setRows(r); setError(''); } }, (e: Error) => { if (n === asked.current) setError(e.message); });
	}, [job, tab, limit, q]);
	useEffect(() => {
		const t = setTimeout(load, q ? 200 : 0);
		return () => clearTimeout(t);
	}, [load, q]);

	const pick = (t: Tab) => { stop(); setFailed(''); setTab(t); setRows(null); setLimit(PAGE); setQ(''); };
	const listen = (m: MediaRow) => {
		const same = playing === m.src;
		stop();
		if (same || !m.url) return;
		const a = new Audio(m.url);
		a.onended = stop;
		a.play().catch(() => { stop(); setError(`Trình duyệt không phát được ${m.name}`); });
		audio.current = a;
		setPlaying(m.src);
	};
	const upload = async (files: File[]) => {
		setFailed('');
		for (const [n, f] of files.entries()) {
			setBusy(`Đang chép ${f.name}${files.length > 1 ? ` (${n + 1}/${files.length})` : ''}…`);
			try {
				const res = await fetch(`/api/jobs/${encodeURIComponent(job)}/upload?name=${encodeURIComponent(f.name)}`, {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: f});
				if (!res.ok) throw new ApiError((await res.json().catch(() => ({}))).error ?? `Máy chủ lỗi (${res.status})`, res.status);
			} catch (e) {
				setFailed(`Không thêm được ${f.name}: ${(e as Error).message}`);
				break;
			}
		}
		setBusy('');
		void load();
	};

	const shown = (rows ?? []).filter((m) => tab !== 'own' || !q || m.name.toLowerCase().includes(q.toLowerCase()));
	return (
		<div className="library">
			<div className="group"><h3>Thêm chữ và số liệu</h3>
				<div className="choices">
					<button disabled={!editable} onClick={() => onText('text')}>Chữ thường</button>
					{(Object.keys(STARTERS) as (keyof typeof STARTERS)[]).map((k) => <button key={k} disabled={!editable} onClick={() => onText(k)}>{STARTERS[k].name}</button>)}
				</div>
			</div>
			<div className="group"><h3>Thêm hình và tiếng</h3>
				<div className="choices" role="tablist">
					{TABS.map(([k, n]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => pick(k)}>{n}</button>)}
				</div>
				<input placeholder={tab === 'own' ? 'Lọc theo tên' : 'Tìm trong kho, ví dụ: whoosh, mũi tên'} aria-label="Tìm" value={q} onChange={(e) => { setQ(e.target.value); setLimit(PAGE); }} />
				{tab === 'own' && <>
					<button disabled={!editable || !!busy} onClick={() => picker.current?.click()}><Icon name="plus" size={15} /> Thêm file từ máy</button>
					<input ref={picker} type="file" hidden multiple accept="video/*,image/*,audio/*,.mkv" onChange={(e) => { const f = [...(e.target.files ?? [])]; e.target.value = ''; void upload(f); }} />
				</>}
				{busy && <p className="hint" role="status">{busy}</p>}
				{(failed || error) && <p className="bad pre" role="alert">{failed || error}</p>}
				{!rows && !error && <p className="hint">Đang tìm…</p>}
				{rows && !shown.length && <p className="hint">{tab === 'own' && !q ? 'Video này chưa có file riêng. Bấm “Thêm file từ máy”.' : 'Không có file nào khớp.'}</p>}
				<ul className="media">
					{shown.map((m) => (
						<li key={m.src} className={m.kind}>
							{m.url
								? <button className="icon" title={playing === m.src ? 'Dừng' : 'Nghe thử'} onClick={() => listen(m)}><Icon name={playing === m.src ? 'pause' : 'play'} size={16} /></button>
								: m.thumb && <img loading="lazy" alt="" src={m.thumb} />}
							<span title={m.name}>{m.name}{m.duration ? <small>{clock(m.duration)}</small> : null}</span>
							<div>
								{m.kind === 'audio'
									? <>
										<button disabled={!editable} title="Đặt ở vạch thời gian" onClick={() => onMedia(m, 'audio')}>Thêm</button>
										{(m.duration ?? 0) >= MUSIC_SEC && <button disabled={!editable} title="Chạy từ đầu video, âm lượng nhỏ, tự nhỏ thêm khi có giọng" onClick={() => onMedia(m, 'music')}>Nhạc nền</button>}
									</>
									: <>
										<button disabled={!editable} title="Phủ lên video, ở vạch thời gian" onClick={() => onMedia(m, 'over')}>Phủ lên</button>
										{!Object.keys(m.preset).length && !m.sticker && <button disabled={!editable} title="Chèn vào hàng Video chính ở chỗ nối gần vạch thời gian nhất, phía sau bị đẩy ra" onClick={() => onMedia(m, 'main')}>Chèn</button>}
									</>}
							</div>
						</li>
					))}
				</ul>
				{tab !== 'own' && rows && rows.length >= limit && limit < 600 && <button onClick={() => setLimit(limit + PAGE)}>Xem thêm</button>}
			</div>
		</div>
	);
};
