// Cảnh chữ 3D bằng three.js cho template SceneText. Đơn vị thế giới là px của khung hình: mặt phẳng z = 0 trùng khít khung, z = 1 là chỗ đặt máy quay.
// Mỗi khung hình là trung bình của nhiều lần vẽ, mỗi lần một điểm trên ống kính và một thời điểm trong lúc màn trập mở: nét/nhoè theo độ sâu và nhoè
// chuyển động đều đúng hình học, không phải lớp mờ phủ lên.
import {parse, type Font} from 'opentype.js';
import * as THREE from 'three';

export type Vec = [number, number, number];
export type Word = {
	t: string;
	s?: number;
	at?: Vec;
	rot?: Vec;
	path?: Vec[];
	lean?: [number, number];
	size?: number;
	color?: string;
	light?: boolean;
	thick?: number;
	enter?: 'cut' | 'drift' | 'flash' | 'letters' | 'tumble';
	from?: Vec;
};
export type CameraKey = {t: number; x?: number; y?: number; z?: number; focus?: number};
export type SceneProps = {
	words: Word[];
	camera?: CameraKey[];
	fov?: number;
	lens?: number;
	shadow?: number;
	color?: string;
	part?: 'back' | 'front';
	person_z?: number;
};

const SAMPLES = 96; // ít hơn thì chữ nhoè rộng bị lợn cợn ở độ phân giải đầy đủ
const SEAM = 0.05; // hai phần trước/sau người chồng nhau một dải mỏng (theo z) để chỗ nối không hở
const SHUTTER = 0.5; // phần thời gian một khung mà màn trập mở
const TRACKING = -0.02;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));
const DRIFT_SEC = 0.32;
const LETTER_SEC = 0.042;
const TUMBLE_SEC = 0.3;
const DEG = Math.PI / 180;
const easeOut = (p: number) => 1 - (1 - Math.min(1, Math.max(0, p))) ** 3;
const hash = (n: number) => { const v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return (v - Math.floor(v)) * 2 - 1; }; // cố định, không ngẫu nhiên

THREE.ColorManagement.enabled = false; // màu ra đúng mã #rrggbb như phần còn lại của video

const loaded = new Map<string, Promise<Font>>();
export const loadFont = (url: string) => {
	const known = loaded.get(url) ?? fetch(url).then(async (r) => parse(await r.arrayBuffer()));
	loaded.set(url, known);
	return known;
};

type Flat = {shapes: THREE.Shape[]; x: number; width: number};

const inside = (p: THREE.Vector2, ring: THREE.Vector2[]) => {
	let hit = false;
	for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
		const [a, b] = [ring[i], ring[j]];
		if (a.y > p.y !== b.y > p.y && p.x < ((b.x - a.x) * (p.y - a.y)) / (b.y - a.y) + a.x) hit = !hit;
	}
	return hit;
};

/** Vòng nằm trong vòng khác và đi ngược chiều là lỗ; còn lại là nét. (ShapePath.toShapes của three làm mất dấu ở vài chữ như "Ó".) */
const toShapes = (rings: THREE.Vector2[][]): THREE.Shape[] => {
	const turn = rings.map((r) => Math.sign(THREE.ShapeUtils.area(r)));
	const size = rings.map((r) => Math.abs(THREE.ShapeUtils.area(r)));
	const parent = rings.map((r, i) => rings.reduce((best, o, j) => (j !== i && size[j] > size[i] && turn[j] !== turn[i] && inside(r[0], o) && (best < 0 || size[j] < size[best]) ? j : best), -1));
	const shapes = rings.map((r, i) => (parent[i] < 0 ? new THREE.Shape(r) : null));
	rings.forEach((r, i) => shapes[parent[i]]?.holes.push(new THREE.Path(r)));
	return shapes.filter((x) => x !== null);
};

/** Nét chữ thành đa giác, chia nhỏ cả đoạn thẳng để khi bẻ cong thì mép chữ cong theo. */
const flatten = (font: Font, text: string, size: number): {glyphs: Flat[]; width: number} => {
	const step = size * 0.05;
	let pen = 0;
	const glyphs: Flat[] = [];
	const list = Array.from(text.normalize('NFC')).map((c) => font.charToGlyph(c));
	list.forEach((g, i) => {
		const rings: THREE.Vector2[][] = [];
		let ring: THREE.Vector2[] = [];
		const v = (x: number, y: number) => new THREE.Vector2(x, -y);
		const line = (to: THREE.Vector2) => {
			const from = ring[ring.length - 1];
			const n = Math.max(1, Math.ceil(from.distanceTo(to) / step));
			for (let k = 1; k <= n; k++) ring.push(new THREE.Vector2().lerpVectors(from, to, k / n));
		};
		const curve = (c: THREE.Curve<THREE.Vector2>) => ring.push(...c.getPoints(8).slice(1));
		const close = () => {
			if (ring.length > 2) {
				if (ring[0].distanceTo(ring[ring.length - 1]) > 1e-3) line(ring[0].clone());
				ring.pop(); // điểm cuối trùng điểm đầu
				rings.push(ring);
			}
			ring = [];
		};
		for (const c of g.getPath(0, 0, size).commands) {
			const from = ring[ring.length - 1];
			if (c.type === 'M') { close(); ring = [v(c.x, c.y)]; }
			else if (c.type === 'L') line(v(c.x, c.y));
			else if (c.type === 'Q') curve(new THREE.QuadraticBezierCurve(from, v(c.x1, c.y1), v(c.x, c.y)));
			else if (c.type === 'C') curve(new THREE.CubicBezierCurve(from, v(c.x1, c.y1), v(c.x2, c.y2), v(c.x, c.y)));
			else close();
		}
		close();
		const width = ((g.advanceWidth ?? 0) / font.unitsPerEm) * size;
		glyphs.push({shapes: toShapes(rings), x: pen, width});
		pen += width + TRACKING * size + (list[i + 1] ? (font.getKerningValue(g, list[i + 1]) / font.unitsPerEm) * size : 0);
	});
	return {glyphs, width: pen - TRACKING * size};
};

type Place = (u: number, v: number, w: number) => THREE.Vector3;
type Letter = {pivot: THREE.Object3D; seed: number; mid: number};
type Built = {word: Word; group: THREE.Group; letters: Letter[]; ghosts: THREE.Object3D[]; shades: THREE.Object3D[]; size: number};

export class TextScene {
	private renderer: THREE.WebGLRenderer;
	private scene = new THREE.Scene();
	private camera = new THREE.PerspectiveCamera();
	private sample: THREE.WebGLRenderTarget;
	private sum: THREE.WebGLRenderTarget;
	private quad: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
	private flatScene = new THREE.Scene();
	private flatCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
	private words: Built[];
	private distance: number;
	private cut: THREE.Plane[] = [];
	private shadeCut: THREE.Plane[] = [];

	constructor(private canvas: HTMLCanvasElement, private props: SceneProps, heavy: Font, light: Font, private width: number, private height: number) {
		this.renderer = new THREE.WebGLRenderer({canvas, alpha: true, antialias: false, preserveDrawingBuffer: true, premultipliedAlpha: true});
		this.renderer.setPixelRatio(1);
		this.renderer.setSize(width, height, false);
		this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
		this.renderer.autoClear = false;
		this.renderer.setClearColor(0x000000, 0);
		this.sample = new THREE.WebGLRenderTarget(width, height, {stencilBuffer: true});
		this.sum = new THREE.WebGLRenderTarget(width, height, {type: THREE.HalfFloatType, depthBuffer: false});
		this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
			uniforms: {map: {value: null}, gain: {value: 1}}, depthTest: false, depthWrite: false, transparent: true,
			blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor,
			vertexShader: 'varying vec2 k; void main() { k = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
			fragmentShader: 'uniform sampler2D map; uniform float gain; varying vec2 k; void main() { gl_FragColor = texture2D(map, k) * gain; }',
		}));
		this.flatScene.add(this.quad);
		this.distance = height / 2 / Math.tan(((props.fov ?? 55) * DEG) / 2);
		if (props.part) {
			const plane = (z: number, side: 1 | -1) => [new THREE.Plane(new THREE.Vector3(0, 0, side), -side * z * this.distance)];
			const z = props.person_z ?? 0;
			this.renderer.localClippingEnabled = true;
			this.cut = props.part === 'front' ? plane(z, 1) : plane(z + SEAM, -1);
			this.shadeCut = props.part === 'front' ? plane(z + SEAM, 1) : this.cut; // bóng của nửa trước không phủ lên nửa sau của cùng một từ
		}
		this.words = props.words.map((w, i) => this.build(w, w.light ? light : heavy, i));
	}

	/** x, y là chỗ nhìn thấy trên khung (lúc máy quay chưa dời), z là độ sâu: đổi độ sâu không làm chữ chạy khỏi chỗ đã đo. */
	private point = ([x, y, z = 0]: Vec) => {
		const k = this.closeness(z);
		return new THREE.Vector3((x - 0.5) * this.width * k, (0.5 - y) * this.height * k, z * this.distance);
	};

	private closeness = (z: number) => 1 - z; // chữ ở độ sâu z trông to gấp 1 / (1 - z)

	/** Đưa điểm (dọc chữ, cao, dày) lên mặt cong trong không gian. */
	private surface(word: Word, width: number): Place {
		if (!word.path) {
			const [rx, ry, rz] = word.rot ?? [0, 0, 0];
			const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx * DEG, ry * DEG, rz * DEG)).setPosition(this.point(word.at ?? [0.5, 0.5, 0]));
			return (u, v, w) => new THREE.Vector3(u - width / 2, v, w).applyMatrix4(m);
		}
		const {length, at} = this.track(word.path);
		const [lean0, lean1] = word.lean ?? [0, 0];
		return (u, v, w) => {
			const s = (length - width) / 2 + u;
			const {p, up, along} = at(s);
			const a = (lean0 + (lean1 - lean0) * Math.min(1, Math.max(0, s / length))) * DEG;
			const out = new THREE.Vector3().crossVectors(along, up).normalize();
			const back = new THREE.Vector3(0, 0, 1);
			return p.addScaledVector(up, v * Math.cos(a)).addScaledVector(back, -v * Math.sin(a)).addScaledVector(out, w);
		};
	}

	/** Đường trong không gian, đi theo độ dài thật. Hướng đứng của chữ vuông góc với đường nhìn thấy trên khung, nên lao gần máy quay cũng không bị lật. */
	private track(path: Vec[]) {
		const N = 400;
		const seen = new THREE.CatmullRomCurve3(path.map(([x, y, z = 0]) => new THREE.Vector3((x - 0.5) * this.width, (0.5 - y) * this.height, z * this.distance)), false, 'centripetal').getPoints(N);
		const world = seen.map((p) => { const k = this.closeness(p.z / this.distance); return new THREE.Vector3(p.x * k, p.y * k, p.z); });
		const run = [0];
		for (let i = 1; i <= N; i++) run.push(run[i - 1] + world[i].distanceTo(world[i - 1]));
		const at = (s: number) => {
			let i = run.findIndex((r) => r > s);
			i = i < 0 ? N : Math.max(1, i);
			const k = (s - run[i - 1]) / (run[i] - run[i - 1]); // ngoài hai đầu thì đi thẳng tiếp
			const [lo, hi] = [Math.max(0, i - 4), Math.min(N, i + 4)];
			const flat = new THREE.Vector3().subVectors(seen[hi], seen[lo]);
			return {
				p: new THREE.Vector3().lerpVectors(world[i - 1], world[i], k),
				up: new THREE.Vector3(-flat.y, flat.x, 0).normalize(),
				along: new THREE.Vector3().subVectors(world[hi], world[lo]).normalize(),
			};
		};
		return {length: run[N], at};
	}

	private build(word: Word, font: Font, order: number): Built {
		let size = (word.size ?? 100) * (word.path ? 1 : this.closeness(word.at?.[2] ?? 0)); // cỡ chữ cũng là cỡ nhìn thấy
		if (word.path && !word.size) { // không ghi cỡ thì chữ vừa khít đường
			size = (100 * this.track(word.path).length) / flatten(font, word.t, 100).width;
		}
		const {glyphs, width} = flatten(font, word.t, size);
		const place = this.surface(word, width);
		const color = new THREE.Color(word.color ?? this.props.color ?? '#ffffff');
		const thick = (word.thick ?? 0) * size;
		const mark = {stencilWrite: true, stencilRef: order + 1, stencilZPass: THREE.ReplaceStencilOp, clippingPlanes: this.cut}; // bóng của một từ không phủ lên chính từ đó
		const face = new THREE.MeshBasicMaterial({color, side: THREE.DoubleSide, ...mark});
		const edge = new THREE.MeshBasicMaterial({color: color.clone().multiplyScalar(0.55), side: THREE.DoubleSide, ...mark});
		const white = new THREE.MeshBasicMaterial({color: 0xffffff, side: THREE.DoubleSide, transparent: true, opacity: 0.85, depthWrite: false, clippingPlanes: this.cut});
		const dark = new THREE.MeshBasicMaterial({color: 0x000000, side: THREE.DoubleSide, transparent: true, opacity: this.props.shadow ?? 0.6, depthWrite: false,
			stencilWrite: true, stencilRef: order + 1, stencilFunc: THREE.NotEqualStencilFunc, clippingPlanes: this.shadeCut});
		const group = new THREE.Group();
		const built: Built = {word, group, letters: [], ghosts: [], shades: [], size};
		glyphs.forEach((g, i) => {
			if (!g.shapes.length) return;
			const geometry = thick
				? new THREE.ExtrudeGeometry(g.shapes, {depth: thick, bevelEnabled: false, curveSegments: 1})
				: new THREE.ShapeGeometry(g.shapes, 1);
			const pos = geometry.getAttribute('position');
			const centre = place(g.x + g.width / 2, size * 0.35, 0);
			for (let k = 0; k < pos.count; k++) {
				const p = place(g.x + pos.getX(k), pos.getY(k), pos.getZ(k)).sub(centre);
				pos.setXYZ(k, p.x, p.y, p.z);
			}
			geometry.computeBoundingSphere();
			const pivot = new THREE.Object3D();
			pivot.position.copy(centre);
			const shade = new THREE.Mesh(geometry, dark);
			shade.renderOrder = 1;
			pivot.add(new THREE.Mesh(geometry, thick ? [face, edge] : face), shade);
			built.shades.push(shade);
			if (word.enter === 'flash') {
				const ghost = new THREE.Mesh(geometry, white);
				ghost.renderOrder = 2;
				pivot.add(ghost);
				built.ghosts.push(ghost);
			}
			group.add(pivot);
			built.letters.push({pivot, seed: order * 31 + i, mid: i});
			pivot.userData.home = centre;
		});
		this.scene.add(group);
		return built;
	}

	private cameraAt(t: number) {
		const keys = this.props.camera?.length ? this.props.camera : [{t: 0}];
		const at = (name: 'x' | 'y' | 'z' | 'focus') => {
			const n = keys.findIndex((k) => k.t > t);
			if (n === 0) return keys[0][name] ?? 0;
			if (n < 0) return keys[keys.length - 1][name] ?? 0;
			const [a, b] = [keys[n - 1], keys[n]];
			return (a[name] ?? 0) + (((b[name] ?? 0) - (a[name] ?? 0)) * (t - a.t)) / (b.t - a.t);
		};
		return {x: at('x') * this.width, y: -at('y') * this.height, z: this.distance * (1 - at('z')), focus: at('focus') * this.distance};
	}

	/** Dời máy quay một chút trên ống kính nhưng giữ nguyên mặt phẳng lấy nét: vật ngoài mặt phẳng đó tự nhoè đúng theo khoảng cách. */
	private aim(t: number, lx: number, ly: number, soft: [number, number]) {
		const c = this.cameraAt(t);
		const far = c.z - c.focus;
		const near = this.width * 0.02;
		const half = (this.height / 2 / this.distance) * far;
		const wide = (half * this.width) / this.height;
		const k = near / far;
		const px = far / this.distance; // lệch chưa tới một điểm ảnh mỗi lần vẽ: mép chữ mịn
		const [ax, ay] = [soft[0] * px, soft[1] * px];
		this.camera.position.set(c.x + lx, c.y + ly, c.z);
		this.camera.updateMatrixWorld();
		this.camera.projectionMatrix.makePerspective((-wide - lx + ax) * k, (wide - lx + ax) * k, (half - ly + ay) * k, (-half - ly + ay) * k, near, this.width * 40);
		this.camera.projectionMatrixInverse.copy(this.camera.projectionMatrix).invert();
	}

	private pose(t: number, spread: number, disc: [number, number], fps: number) {
		for (const {word, group, letters, ghosts, shades, size} of this.words) {
			const age = t - (word.s ?? 0);
			group.visible = age >= -0.5 / fps;
			if (!group.visible) continue;
			const enter = word.enter ?? 'drift';
			const left = enter === 'drift' ? 1 - easeOut(age / DRIFT_SEC) : 0;
			const [dx, dy, dz] = word.from ?? [0.07, 0, 0];
			group.position.set(dx * left * this.width, -dy * left * this.height, dz * left * this.distance);
			for (const {pivot, seed, mid} of letters) {
				const own = age - mid * LETTER_SEC;
				const home = pivot.userData.home as THREE.Vector3;
				pivot.visible = enter !== 'letters' && enter !== 'tumble' ? true : own >= -0.5 / fps;
				if (enter === 'tumble') {
					const r = 1 - easeOut(own / TUMBLE_SEC);
					pivot.rotation.set(hash(seed) * 2.4 * r, hash(seed + 5) * 2.4 * r, hash(seed + 9) * 1.6 * r);
					pivot.position.copy(home).add(new THREE.Vector3(hash(seed + 2) * r * size, (1 + hash(seed + 3)) * r * size, r * size * 2));
				}
			}
			for (const s of shades) s.position.set(disc[0] * size * 0.09, disc[1] * size * 0.09 - size * 0.02, -size * 0.03);
			const beat = Math.floor((age + 0.25 / fps) / (Math.max(1, Math.round(fps / 24)) / fps)); // hai lần chớp, cách nhau một nhịp
			for (const g of ghosts) {
				g.visible = beat === 0 || beat === 2;
				const d = (beat ? -1 : 1) * size * (0.1 + 0.22 * spread);
				g.position.set(d, d * 0.45, size * 0.02);
			}
		}
	}

	private pass(target: THREE.WebGLRenderTarget | null, map: THREE.Texture, gain: number) {
		this.quad.material.uniforms.map.value = map;
		this.quad.material.uniforms.gain.value = gain;
		this.renderer.setRenderTarget(target);
		this.renderer.render(this.flatScene, this.flatCamera);
	}

	draw(t: number, fps: number) {
		const lens = (this.props.lens ?? 0.02) * this.width;
		this.renderer.setRenderTarget(this.sum);
		this.renderer.clear();
		for (let i = 0; i < SAMPLES; i++) {
			const f = (i + 0.5) / SAMPLES;
			const r = Math.sqrt(f);
			const disc: [number, number] = [r * Math.cos(i * GOLDEN), r * Math.sin(i * GOLDEN)];
			const spread = ((i * 11) % SAMPLES) / SAMPLES; // thứ tự thời gian xáo khỏi thứ tự trên ống kính
			const now = Math.max(0, t + ((spread - 0.5) * SHUTTER) / fps);
			this.pose(now, spread, [disc[1], disc[0]], fps);
			this.aim(now, disc[0] * lens, disc[1] * lens, [((i * 7) % SAMPLES) / SAMPLES - 0.5, f - 0.5]);
			this.renderer.setRenderTarget(this.sample);
			this.renderer.clear();
			this.renderer.render(this.scene, this.camera);
			this.pass(this.sum, this.sample.texture, 1 / SAMPLES);
		}
		this.renderer.setRenderTarget(null);
		this.renderer.clear();
		this.pass(null, this.sum.texture, 1);
	}

	dispose() {
		this.scene.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
		this.sample.dispose();
		this.sum.dispose();
		this.renderer.dispose();
		this.renderer.forceContextLoss();
	}
}
