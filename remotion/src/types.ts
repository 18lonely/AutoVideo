// Phải khớp với src/videoauto/schemas.py (Timeline). Python kiểm tra schema trước khi render.

export type Animation = 'none' | 'fade' | 'slide-up' | 'pop' | 'zoom-in';
export type AnimationIn = Animation | 'flash';

export type Box = {x: number; y: number; w: number; h: number};

export type Keyframe = {
	t: number; x?: number | null; y?: number | null; scale?: number | null; rotate?: number | null; opacity?: number | null; volume?: number | null;
	ease?: 'smooth' | 'linear' | 'out';
};
export type Crop = {x: number; y: number; w: number; h: number};
export type Grade = {brightness?: number; contrast?: number; saturation?: number; temperature?: number; tint?: number}; // -1..1
export type Transition = {type: 'dissolve' | 'fade-black' | 'push-left' | 'push-right' | 'push-up' | 'push-down' | 'wipe' | 'zoom' | 'close' | 'cube-left' | 'cube-up' | 'flip' | 'circle' | 'portal' | 'strips' | 'glide-up' | 'velocity' | 'collapse' | 'pixels' | 'rays'; duration: number; x?: number; y?: number};

export type TimelineItem = {
	id: string;
	type: 'video' | 'image' | 'audio' | 'text' | 'color' | 'component';
	component?: string | null; // tên template trong src/templates (GSAP)
	props?: Record<string, unknown>;
	start: number;
	duration: number;
	src?: string | null;
	trim_start?: number;
	playback_rate?: number;
	text?: string | null;
	volume?: number;
	fade_in?: number; // giây, chỉ cho tiếng
	fade_out?: number;
	duck?: {level: number; fade: number} | null; // stage đổi thành volume_points
	volume_points?: [number, number][]; // [giây trong item, hệ số âm lượng], do stage tính
	denoise?: number | null; // đã xử lý khi stage
	opacity?: number;
	fit?: 'cover' | 'contain';
	box?: Box | null;
	blend?: 'normal' | 'screen' | 'multiply' | 'overlay' | 'lighten' | 'plus-lighter';
	transparent?: boolean;
	animation_in?: AnimationIn;
	animation_out?: Animation;
	lut?: string | null; // đã được áp bằng ffmpeg khi stage; Remotion bỏ qua
	lut_strength?: number;
	grade?: Grade | null;
	chroma_key?: {color: string; similarity: number; blend: number} | null; // đã xử lý khi stage
	matte?: {box?: Box | null; subject?: 'auto' | 'person'; glow?: Record<string, unknown> | null; areas?: {points: number[][]; exclude?: number[][]}[]} | null; // đã xử lý khi stage
	mask_gradient?: {direction: 'to bottom' | 'to top' | 'to left' | 'to right'; start: number; end: number} | null;
	rotation?: number;
	flip_h?: boolean;
	flip_v?: boolean;
	crop?: Crop | null;
	keyframes?: Keyframe[];
	transition?: Transition | null;
	source?: {width: number; height: number; duration: number | null}; // thông số file đã chuẩn bị, do stage đo
	style?: Record<string, unknown>;
	meta?: Record<string, unknown>;
};

export type Track = {
	id: string;
	kind: 'video' | 'overlay' | 'text' | 'audio';
	items: TimelineItem[];
	muted?: boolean;
	hidden?: boolean;
};

export type Shake = {hits: [number, number][]; move?: number; wave?: number};

export type CameraMove = {t: number; len?: number; ease?: 'out' | 'smooth' | 'linear'; zoom?: number; rx?: number; ry?: number; rz?: number; x?: number; y?: number};
export type Camera = {moves: CameraMove[]; front?: string[]};

export type TimelineData = {
	version: 1;
	width: number;
	height: number;
	fps: number;
	background?: string;
	shake?: Shake | null;
	camera?: Camera | null;
	tracks: Track[];
	meta?: Record<string, unknown>;
};

export type FontRef = {family: string; src: string};

export type TimelineProps = {timeline: TimelineData; fonts?: FontRef[]};
