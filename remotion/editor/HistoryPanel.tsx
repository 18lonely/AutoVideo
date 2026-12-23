import {useEffect, useState} from 'react';
import {agentName, readChange} from './labels';
import {api, type HistoryRow} from './model';

const SIGN: Record<string, string> = {'+': 'Thêm', '-': 'Xoá', '~': 'Sửa'};

export const HistoryPanel: React.FC<{job: string; stamp: unknown; onPick: (id: string) => void}> = ({job, stamp, onPick}) => {
	const [rows, setRows] = useState<HistoryRow[] | null>(null);
	useEffect(() => {
		if (!stamp) return;
		let live = true;
		api<HistoryRow[]>(`jobs/${encodeURIComponent(job)}/history`).then((r) => live && setRows(r), () => undefined);
		return () => { live = false; };
	}, [job, stamp]);
	if (!rows) return <p className="hint">Đang đọc lịch sử…</p>;
	if (!rows.length) return <p className="hint">Chưa có lần sửa nào được ghi lại. Từ giờ, mỗi lần bạn hoặc AI sửa timeline sẽ hiện ở đây.</p>;
	return (
		<ol className="history">
			{rows.map((r) => (
				<li key={r.version} className={r.agent === 'human-editor' ? 'me' : ''}>
					<header><strong>{agentName(r.agent)}</strong><time>{new Date(r.at).toLocaleString('vi-VN', {hour: '2-digit', minute: '2-digit', second: '2-digit', day: '2-digit', month: '2-digit'})}</time></header>
					{r.changes.map((line, n) => {
						const c = readChange(line);
						return (
							<div key={n} className="change">
								{c.id && <button className="link" onClick={() => onPick(c.id)} title="Chọn mục này trên timeline">{SIGN[c.sign]} {c.id}</button>}
								{c.parts.map((p, k) => <p key={k}>{p}</p>)}
							</div>
						);
					})}
				</li>
			))}
		</ol>
	);
};
