// Sổ đăng ký template. Thêm template mới: tạo file .tsx trong thư mục này, đăng ký ở đây,
// và khai báo props trong remotion/templates.json (Python dùng file đó để kiểm tra timeline.json).
import type React from 'react';
import {AlongLine} from './AlongLine';
import {ArcText} from './ArcText';
import {BarChart} from './BarChart';
import {BulletList} from './BulletList';
import {CountUp} from './CountUp';
import {DotBurst} from './DotBurst';
import {DrawLine} from './DrawLine';
import {EmojiPop} from './EmojiPop';
import {FlowBoard} from './FlowBoard';
import {GlowChart} from './GlowChart';
import {KineticTitle} from './KineticTitle';
import {KineticWord} from './KineticWord';
import {LineChart} from './LineChart';
import {LowerThird} from './LowerThird';
import {PhraseText} from './PhraseText';
import {LyricText} from './LyricText';
import {ProgressRing} from './ProgressRing';
import {RiseStack} from './RiseStack';
import {SceneText} from './SceneText';
import {SloganText} from './SloganText';
import {StackText} from './StackText';
import {SystemDiagram} from './SystemDiagram';
import {WaveText} from './WaveText';
import {WordCaption} from './WordCaption';
import {MixText} from './MixText';
import {StepTitle} from './StepTitle';
import {GlassCards} from './GlassCards';
import {BlurVeil} from './BlurVeil';
import {PixelText} from './PixelText';
import {GlowRing} from './GlowRing';
import type {TemplateProps} from './types';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const TEMPLATES: Record<string, React.FC<TemplateProps<any>>> = {
	AlongLine,
	ArcText,
	BarChart,
	BulletList,
	CountUp,
	DotBurst,
	DrawLine,
	EmojiPop,
	FlowBoard,
	GlowChart,
	KineticTitle,
	KineticWord,
	LineChart,
	LowerThird,
	PhraseText,
	LyricText,
	ProgressRing,
	RiseStack,
	SceneText,
	SloganText,
	StackText,
	SystemDiagram,
	WaveText,
	WordCaption,
	MixText,
	StepTitle,
	GlassCards,
	BlurVeil,
	PixelText,
	GlowRing,
};
