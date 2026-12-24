import type {TimelineItem} from '../src/types';
import {isCaption, words, type Sources} from './model';

// Tên tiếng Việt cho mọi trường hiện trên giao diện và trong lịch sử sửa.
export const FIELD: Record<string, string> = {
	start: 'Bắt đầu', duration: 'Thời lượng', trim_start: 'Cắt đầu file', playback_rate: 'Tốc độ', text: 'Nội dung',
	title: 'Dòng chính', subtitle: 'Dòng phụ', volume: 'Âm lượng', opacity: 'Độ rõ', fit: 'Cách lấp khung', src: 'File',
	fade_in: 'Tiếng to dần', fade_out: 'Tiếng nhỏ dần', denoise: 'Lọc ồn', duck: 'Tự nhỏ khi có giọng', level: 'Mức khi có giọng',
	fade: 'Thời gian chuyển', animation_in: 'Lúc hiện', animation_out: 'Lúc ẩn', lut: 'Bộ màu', lut_strength: 'Độ mạnh màu',
	blend: 'Hoà trộn', box: 'Vị trí', x: 'Ngang', y: 'Dọc', w: 'Rộng', h: 'Cao', matte: 'Tách chủ thể', chroma_key: 'Tách phông',
	mask_gradient: 'Mờ dần theo hướng', transparent: 'Nền trong suốt', component: 'Mẫu chữ', style: 'Kiểu',
	font_size: 'Cỡ chữ', color: 'Màu chữ', font_file: 'Font', font_family: 'Họ font', font_weight: 'Độ đậm',
	stroke_color: 'Màu viền', stroke_width: 'Độ dày viền', background: 'Nền chữ', align: 'Căn chữ', position: 'Chỗ đặt',
	rotation: 'Xoay', rotate: 'Xoay', scale: 'Phóng', flip_h: 'Lật ngang', flip_v: 'Lật dọc', crop: 'Cắt mép', keyframes: 'Mốc chuyển động', transition: 'Chuyển cảnh',
	type: 'Kiểu', ease: 'Cách chạy',
	grade: 'Chỉnh màu', brightness: 'Sáng', contrast: 'Tương phản', saturation: 'Bão hoà', temperature: 'Ấm – lạnh', tint: 'Hồng – xanh lá',
	highlight: 'Phần cần tô màu', highlight_color: 'Màu từ khoá', stagger: 'Giãn cách lần lượt', line_scale: 'Cỡ từng dòng',
	active_color: 'Màu từ đang nói', active_scale: 'Phóng từ đang nói', uppercase: 'Viết hoa hết', words: 'Chữ',
	accent_color: 'Màu nhấn', side: 'Phía của đường', fill: 'Độ phủ đường', font_scale: 'Chiều cao chữ',
	value: 'Số cuối', from: 'Số bắt đầu', prefix: 'Chữ trước số', suffix: 'Chữ sau số', decimals: 'Số chữ số thập phân', grow: 'Số giây chạy số',
	number_format: 'Cách viết số', panel_color: 'Màu tấm nền', percent: 'Phần trăm', track_color: 'Màu vòng nền', thickness: 'Độ dày vòng',
	labels: 'Tên mục', values: 'Số liệu', bar_color: 'Màu thanh thường', line_width: 'Độ dày nét', marker: 'Dấu đầu dòng', times: 'Giây hiện từng dòng',
	enter: 'Kiểu vào', exit: 'Kiểu ra', shadow: 'Bóng đổ', mode: 'Cách tô màu',
	sub: 'Dòng phụ', shape: 'Dáng chữ', tilt: 'Độ gập', horizon: 'Tầm mắt', top_color: 'Màu trên', bottom_color: 'Màu dưới', edge_color: 'Màu cạnh nổi',
	sub_color: 'Màu dòng phụ', sub_scale: 'Cỡ dòng phụ',
	lead: 'Câu dẫn', tail: 'Phần đuôi', reveal: 'Cách từ chính hiện', side_color: 'Màu hai đầu', mid_color: 'Màu giữa', lead_color: 'Màu câu dẫn', tail_color: 'Màu phần đuôi',
	lead_font: 'Font câu dẫn', tail_font: 'Font phần đuôi', word_font: 'Font chữ lớn', title_font: 'Font tiêu đề', gap: 'Khoảng cách chấm', spread: 'Số giây nở ra',
	marks: 'Mốc hiện số (thứ tự)', focus: 'Mốc chính (thứ tự)', focus_color: 'Màu mốc chính',
	number: 'Số thứ tự', tone: 'Tông', voice: 'Kiểu tên ý', soft_font: 'Font chữ mềm', sub_font: 'Font dòng nhỏ', color_from: 'Màu bên trái', color_to: 'Màu bên phải',
	box_color: 'Màu ô nền', icon_color: 'Màu icon', blur: 'Độ nhoè',
	taper: 'To dần về cuối', radius: 'Bán kính', angle: 'Vị trí trên vòng (độ)', skew: 'Độ nghiêng', track: 'Hàng', width: 'Rộng khung', height: 'Cao khung', fps: 'Khung/giây',
};

export const ANIM: [string, string][] = [
	['none', 'Không'], ['fade', 'Mờ dần'], ['slide-up', 'Trượt lên'], ['pop', 'Bật nảy'], ['zoom-in', 'Phóng chậm'], ['flash', 'Chớp bóng trắng'],
];

export const TRANSITIONS: [string, string][] = [
	['', 'Cắt thẳng'], ['dissolve', 'Hoà tan'], ['fade-black', 'Qua màn đen'], ['push-left', 'Đẩy sang trái'], ['push-right', 'Đẩy sang phải'],
	['push-up', 'Đẩy lên'], ['push-down', 'Đẩy xuống'], ['wipe', 'Quét ngang'], ['zoom', 'Phóng qua'], ['close', 'Khép vào giữa'],
	['cube-left', 'Xoay khối sang trái (3D)'], ['cube-up', 'Xoay khối lên (3D)'], ['flip', 'Lật mặt sau (3D)'], ['circle', 'Vòng tròn mở ra'],
	['portal', 'Lao vào một điểm'], ['strips', 'Dải so le'], ['glide-up', 'Lướt lên phủ'],
	['velocity', 'Tăng tốc rồi hãm'], ['collapse', 'Thu khung thành ô nhỏ'], ['pixels', 'Ô vuông tràn vào'], ['rays', 'Vạch toả từ giữa'],
];

export const BLEND: [string, string][] = [
	['normal', 'Bình thường'], ['screen', 'Bỏ nền đen'], ['multiply', 'Bỏ nền trắng'], ['overlay', 'Phủ tương phản'], ['lighten', 'Lấy phần sáng'], ['plus-lighter', 'Cộng sáng'],
];

export const OPTIONS: Record<string, [string, string][]> = {
	'KineticTitle.style': [['pop', 'Bật nảy'], ['rise', 'Trồi lên'], ['blur', 'Nhoè rồi rõ']],
	'PhraseText.enter': [['cut', 'Bật thẳng'], ['letters', 'Từng chữ cái'], ['words', 'Từng từ'], ['blur', 'Nhoè rồi rõ'], ['whip', 'Trượt nhoè từ trái']],
	'PhraseText.exit': [['none', 'Không'], ['fade', 'Mờ dần'], ['slide', 'Trượt ngang'], ['drop', 'Rơi xuống'], ['whip', 'Trượt nhoè sang phải']],
	'PhraseText.align': [['left', 'Trái'], ['center', 'Giữa'], ['right', 'Phải']],
	'SloganText.shape': [['flat', 'Thẳng'], ['bend', 'Bẻ chữ V'], ['slant', 'Nghiêng một chiều']],
	'WordCaption.mode': [['karaoke', 'Tô từng từ'], ['phrase', 'Chỉ tô cụm chính'], ['single', 'Từng từ một']],
	'BulletList.marker': [['number', 'Số thứ tự'], ['check', 'Dấu ✓'], ['cross', 'Dấu ✕'], ['dot', 'Dấu chấm']],
	...Object.fromEntries(['CountUp', 'ProgressRing', 'BarChart', 'LineChart', 'GlowChart'].map((c) => [`${c}.number_format`, [['vi', '1.000.000 và 2,5'], ['en', '1,000,000 và 2.5']]])),
	'StackText.reveal': [['tilt', 'Nghiêng rồi thẳng'], ['block', 'Khối sáng thành chữ']],
	'RiseStack.align': [['left', 'Trái'], ['center', 'Giữa'], ['right', 'Phải']],
	'ArcText.enter': [['letters', 'Từng chữ cái'], ['cut', 'Bật thẳng'], ['roll', 'Lăn vào từ trái']],
	'ArcText.trail': [['none', 'Không'], ['line', 'Nét cong'], ['squares', 'Ô vuông bay']],
	'PixelText.align': [['left', 'Trái'], ['center', 'Giữa'], ['right', 'Phải']],
	'MixText.tone': [['light', 'Chữ trắng (nền tối)'], ['dark', 'Chữ xanh đen (nền sáng)']],
	'MixText.align': [['center', 'Giữa'], ['left', 'Trái']],
	'StepTitle.voice': [['soft', 'Có chân, nghiêng'], ['key', 'Rất đậm']],
	'BlurVeil.tone': [['none', 'Chỉ nhoè'], ['light', 'Sáng'], ['dark', 'Xanh đêm']],
	'AlongLine.side': [['below', 'Dưới đường'], ['above', 'Trên đường']],
};

const TRACK: Record<string, string> = {
	main: 'Video chính', fx: 'Hiệu ứng', text: 'Chữ', subs: 'Phụ đề', titles: 'Chữ nhấn', voice: 'Giọng đọc', sfx: 'Âm thanh nhấn',
	music: 'Nhạc nền', overlay: 'Lớp phủ', bg: 'Nền', intro_title: 'Chữ mở đầu', intro_dim: 'Lớp tối mở đầu', intro_subject: 'Người mở đầu',
};
export const trackName = (id: string) => {
	const m = /^(.+)_(\d+)$/.exec(id); // hàng thêm từ giao diện: "text_2"
	return TRACK[id] ?? (m && TRACK[m[1]] ? `${TRACK[m[1]]} ${m[2]}` : id);
};

export const KIND: Record<string, string> = {video: 'Video', image: 'Ảnh', audio: 'Âm thanh', text: 'Chữ', color: 'Màu nền', component: 'Chữ động'};

const TEMPLATE: Record<string, string> = {
	LowerThird: 'Thanh tên', PhraseText: 'Cụm chữ', SloganText: 'Khẩu hiệu', AlongLine: 'Chữ theo đường', CountUp: 'Số đếm', ProgressRing: 'Vòng phần trăm', BarChart: 'Biểu đồ thanh',
	LineChart: 'Biểu đồ đường', BulletList: 'Danh sách', StackText: 'Chữ 3 tầng', DotBurst: 'Vòng chấm nổ', GlowChart: 'Biểu đồ phát sáng',
	RiseStack: 'Chữ xếp chồng', ArcText: 'Chữ uốn cong', SceneText: 'Chữ trong không gian', WaveText: 'Chữ sóng', LyricText: 'Cụm lời', EmojiPop: 'Emoji', DrawLine: 'Nét vẽ tay',
	MixText: 'Câu trộn kiểu chữ', StepTitle: 'Đầu mục số', GlassCards: 'Thẻ kính', BlurVeil: 'Màn nhoè', PixelText: 'Chữ khối vuông', GlowRing: 'Vòng sáng',
};
export const kindName = (i: TimelineItem) => (isCaption(i) ? 'Phụ đề' : TEMPLATE[i.component ?? ''] ?? KIND[i.type]);

export const itemName = (i: TimelineItem, src: Sources): string => {
	if (isCaption(i) || i.component === 'WaveText' || i.component === 'SceneText') return words(i).map((w) => w.t).join(' ');
	const t = i.text ?? (i.props?.text as string) ?? (i.props?.title as string);
	if (t) return t.replace(/\n/g, ' ');
	if (i.src) return (src[i.src]?.name ?? i.src.split(/[\\/]/).pop() ?? i.src).replace(/\.\w+$/, '');
	return KIND[i.type];
};

/** "3 phụ đề, 1 video" */
export const countKinds = (items: TimelineItem[]) => {
	const n = new Map<string, number>();
	for (const i of items) n.set(kindName(i).toLowerCase(), (n.get(kindName(i).toLowerCase()) ?? 0) + 1);
	return [...n].map(([k, c]) => `${c} ${k}`).join(', ');
};

export const agentName = (id: string | null) => {
	if (!id || id === '?') return 'Không rõ';
	if (id === 'human-editor') return 'Bạn';
	const [kind, ...rest] = id.split('-');
	const name = {claude: 'Claude', codex: 'Codex', antigravity: 'Antigravity', deepseek: 'DeepSeek', human: 'Người dùng'}[kind] ?? kind;
	return `${name} (${rest.join('-')})`;
};

const VALUE: Record<string, string> = {'(mặc định)': 'mặc định', true: 'có', false: 'không', none: 'không', fade: 'mờ dần', 'slide-up': 'trượt lên', pop: 'bật nảy', 'zoom-in': 'phóng chậm', flash: 'chớp bóng trắng', '{}': 'bật'};

/** "~ hook: start 0.15 → 0; props.color ..." → {sign, id, parts} bằng tiếng Việt. */
export const readChange = (line: string) => {
	const m = /^([~+-]) ([^:|]+?)(?::| \|) ?(.*)$/s.exec(line);
	if (!m) return {sign: '', id: '', parts: [line]};
	const [, sign, id, rest] = m;
	if (sign !== '~') return {sign, id: id.trim(), parts: [rest]};
	const parts = rest.split('; ').map((p) => {
		const c = /^(\S+) (.*) → (.*)$/s.exec(p);
		if (!c) return p;
		const key = c[1].split('.');
		const name = FIELD[key[key.length - 1]] ?? c[1];
		return `${name}: ${VALUE[c[2]] ?? c[2]} → ${VALUE[c[3]] ?? c[3]}`;
	});
	return {sign, id: id.trim(), parts};
};
