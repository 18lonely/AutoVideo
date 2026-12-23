// Chỉnh màu cơ bản: gộp mọi thanh chỉnh thành một ma trận 4x5 cho feColorMatrix, nên xem trước và render giống nhau.
import type {Grade} from './types';

const LUMA = [0.2126, 0.7152, 0.0722];

/** null = không chỉnh gì. Thứ tự: cân bằng trắng → sáng → tương phản → bão hoà. */
export const gradeMatrix = (g: Grade | null | undefined): number[] | null => {
	const {brightness = 0, contrast = 0, saturation = 0, temperature = 0, tint = 0} = g ?? {};
	if (!brightness && !contrast && !saturation && !temperature && !tint) return null;
	const white = [1 + 0.25 * temperature + 0.08 * tint, 1 - 0.16 * tint, 1 - 0.25 * temperature + 0.08 * tint];
	const keep = white.reduce((s, w, i) => s + w * LUMA[i], 0); // giữ nguyên độ sáng khi đổi ấm/lạnh
	const gain = 2 ** brightness * (1 + contrast);
	const lift = (1 - (1 + contrast)) / 2; // tương phản xoay quanh mức xám giữa
	const sat = 1 + saturation;
	const rows = [0, 1, 2].map((r) => [
		...[0, 1, 2].map((c) => (LUMA[c] * (1 - sat) + (r === c ? sat : 0)) * (white[c] / keep) * gain),
		0, lift,
	]);
	return [...rows.flat(), 0, 0, 0, 1, 0].map((n) => Math.round(n * 1e5) / 1e5 + 0);
};
