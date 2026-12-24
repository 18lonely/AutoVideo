// Đường dẫn file của từng họ font đã nạp, cho phần dựng 3D cần đọc nét chữ trực tiếp từ file.
const urls = new Map<string, string>();

export const rememberFont = (family: string, url: string) => urls.set(family, url);

/** family: giá trị font_family đã chuẩn bị, dạng `"va-1234abcd", "Segoe UI", ...` */
export const fontUrl = (family: string): string => {
	const url = urls.get(family.split(',')[0].replace(/"/g, '').trim());
	if (!url) throw new Error('SceneText cần font_file (asset:<id> hoặc đường dẫn)');
	return url;
};
