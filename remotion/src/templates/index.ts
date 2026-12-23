// Sổ đăng ký template. Thêm template mới: tạo file .tsx trong thư mục này, đăng ký ở đây,
// và khai báo props trong remotion/templates.json (Python dùng file đó để kiểm tra timeline.json).
import type React from 'react';
import {AlongLine} from './AlongLine';
import {BarChart} from './BarChart';
import {BulletList} from './BulletList';
import {CountUp} from './CountUp';
import {KineticTitle} from './KineticTitle';
import {LineChart} from './LineChart';
import {LowerThird} from './LowerThird';
import {PhraseText} from './PhraseText';
import {ProgressRing} from './ProgressRing';
import {WordCaption} from './WordCaption';
import type {TemplateProps} from './types';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const TEMPLATES: Record<string, React.FC<TemplateProps<any>>> = {
	AlongLine,
	BarChart,
	BulletList,
	CountUp,
	KineticTitle,
	LineChart,
	LowerThird,
	PhraseText,
	ProgressRing,
	WordCaption,
};
