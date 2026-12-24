"""Schema cho mọi file agent tạo ra. Đây là "hợp đồng" giúp 4 agent cho ra cùng một định dạng.

`va schema export` xuất các schema này ra thư mục schemas/ dạng JSON Schema để agent đọc.
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .config import ROOT, platforms_config
from .util import VAError, read_json, write_json_atomic


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- platform / brief

class PlatformChoice(_Base):
    platform_id: str = Field(description="Khoá trong config/platforms.yaml, ví dụ tiktok")
    language: Literal["vi", "en"]
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0, le=60)
    aspect: str
    target_duration_sec: float | None = Field(default=None, gt=0)
    approved_by_user: bool = Field(description="Người dùng đã tự chọn (true), không phải agent tự chọn")

    @field_validator("platform_id")
    @classmethod
    def _known_platform(cls, v: str) -> str:
        known = platforms_config()["platforms"]
        if v not in known:
            raise ValueError(f"platform_id '{v}' không có trong config/platforms.yaml ({', '.join(known)})")
        return v

    @model_validator(mode="after")
    def _match_preset(self) -> "PlatformChoice":
        p = platforms_config()["platforms"][self.platform_id]
        if (self.width, self.height) != (p["width"], p["height"]):
            raise ValueError(
                f"Kích thước {self.width}x{self.height} khác preset {p['width']}x{p['height']} của {self.platform_id}"
            )
        if not self.approved_by_user:
            raise ValueError("approved_by_user phải là true: nền tảng phải do người dùng chọn")
        return self


Goal = Literal["views", "followers", "engagement", "leads", "sales", "brand"]
Style = Literal["education", "storytelling", "entertainment", "commentary", "tutorial", "ads"]


class Brief(_Base):
    topic: str = Field(min_length=1)
    audience: str
    goal: Goal
    style: Style
    duration_target_sec: float = Field(gt=0)
    unique_angle: str = ""
    avoid: list[str] = []
    inputs: list[str] = Field(default=[], description="Đường dẫn tuyệt đối tới footage/kịch bản/audio người dùng đưa")
    keyterms: list[str] = Field(default=[], description="Tên riêng/thuật ngữ trong lời nói (thương hiệu, sản phẩm) "
                                "để chép lời đúng chính tả")
    style_profile: str | None = Field(default=None, description="Hồ sơ phong cách người dùng chọn (tên trong `va style list`)")
    notes: str = ""

    @field_validator("style_profile")
    @classmethod
    def _known_style(cls, v: str | None) -> str | None:
        from .style import profiles
        if v is not None and v not in profiles():
            raise ValueError(f"không có hồ sơ '{v}' trong memory/styles. Có: {', '.join(profiles()) or '(chưa có)'}")
        return v


# ---------------------------------------------------------------- script

class ScriptSegment(_Base):
    id: str
    role: Literal["hook", "curiosity", "value", "pattern_interrupt", "benefit", "payoff", "cta"]
    text: str = Field(description="Lời thoại/thuyết minh")
    emotion: str = "neutral"
    visual: str = Field(default="", description="Gợi ý hình ảnh/B-roll/minh hoạ")
    on_screen_text: str = Field(default="", description="Chữ trên màn hình, không lặp nguyên lời thoại")
    est_duration_sec: float | None = Field(default=None, gt=0)


class Script(_Base):
    title: str
    language: Literal["vi", "en"]
    hook: str = Field(description="Câu/hành động mở đầu 1-3 giây đầu")
    segments: list[ScriptSegment] = Field(min_length=1)
    payoff: str = Field(description="Phần thưởng cuối, phải trả lời đúng hook")
    cta: str

    @model_validator(mode="after")
    def _first_is_hook(self) -> "Script":
        if self.segments[0].role != "hook":
            raise ValueError("Segment đầu tiên phải có role = hook")
        ids = [s.id for s in self.segments]
        if len(ids) != len(set(ids)):
            raise ValueError("id của segment bị trùng")
        return self


REVIEW_CRITERIA = [
    "hook", "core_idea", "retention_structure", "outline", "visuals", "on_screen_text",
    "pattern_interrupts", "emotion", "payoff", "cta", "retention_risk", "virality",
]


class CriterionScore(_Base):
    score: int = Field(ge=1, le=10)
    comment: str


class ScriptReview(_Base):
    criteria: dict[str, CriterionScore]
    total: float = Field(ge=1, le=10, description="Trung bình 12 tiêu chí")
    verdict: Literal["pass", "revise"]
    fixes: list[str] = []

    @model_validator(mode="after")
    def _all_criteria(self) -> "ScriptReview":
        missing = [c for c in REVIEW_CRITERIA if c not in self.criteria]
        extra = [c for c in self.criteria if c not in REVIEW_CRITERIA]
        if missing or extra:
            raise ValueError(f"Thiếu tiêu chí: {missing}; tiêu chí lạ: {extra}")
        avg = sum(c.score for c in self.criteria.values()) / len(REVIEW_CRITERIA)
        if abs(avg - self.total) > 0.05:
            raise ValueError(f"total phải bằng trung bình các điểm ({avg:.2f})")
        if self.verdict == "pass" and (self.total < 7 or self.criteria["hook"].score < 7):
            raise ValueError("verdict pass yêu cầu total >= 7 và điểm hook >= 7")
        return self


# ---------------------------------------------------------------- timeline

Animation = Literal["none", "fade", "slide-up", "pop", "zoom-in"]
AnimationIn = Literal["none", "fade", "slide-up", "pop", "zoom-in", "flash"]


class Box(_Base):
    """Vị trí theo tỉ lệ khung hình (0..1)."""
    x: float = Field(ge=-1, le=2)
    y: float = Field(ge=-1, le=2)
    w: float = Field(gt=0, le=3)
    h: float = Field(gt=0, le=3)


class ChromaKey(_Base):
    """Tách phông màu (mặc định xanh lá) thành trong suốt."""
    color: str = Field(default="#00ff00", pattern=r"^#[0-9a-fA-F]{6}$")
    similarity: float = Field(default=0.3, gt=0, le=1, description="Độ rộng dải màu bị tách (0.1 hẹp – 0.5 rộng)")
    blend: float = Field(default=0.1, ge=0, le=1, description="Độ mềm viền")


class MatteGlow(_Base):
    """Viền gradient phát sáng bám theo dáng chủ thể, màu chạy vòng quanh viền theo thời gian."""
    colors: list[str] = Field(default=["#FFD60A", "#FF4D8D", "#8B5CFF", "#22D3EE"], min_length=2,
                              description="Các màu gradient (hex), trải vòng quanh chủ thể")
    width: float = Field(default=6, gt=0, le=40, description="Độ dày viền (px ở độ phân giải đầu ra)")
    blur: float = Field(default=22, ge=0, le=80, description="Độ toả sáng (px)")
    speed: float = Field(default=0.35, ge=0, le=3, description="Tốc độ màu chạy quanh viền (vòng/giây)")
    intensity: float = Field(default=1, gt=0, le=1.5)

    @field_validator("colors")
    @classmethod
    def _hex_colors(cls, v: list[str]) -> list[str]:
        import re as _re
        bad = [c for c in v if not _re.fullmatch(r"#[0-9a-fA-F]{6}", c)]
        if bad:
            raise ValueError(f"màu phải dạng #RRGGBB: {bad}")
        return v


UnitFloat = Annotated[float, Field(ge=0, le=1)]


class MatteArea(_Base):
    """Một vùng bất kỳ trong ảnh, chọn bằng cách chấm điểm lên nó (như chấm cọ "tách nền tuỳ chỉnh")."""
    points: list[tuple[UnitFloat, UnitFloat]] = Field(min_length=1, description="Điểm [x, y] nằm trên vùng cần giữ (0..1 của ảnh)")
    exclude: list[tuple[UnitFloat, UnitFloat]] = Field(default=[], description="Điểm nằm trên phần bị lẫn vào, cần bỏ ra")


class Matte(_Base):
    """Chỉ giữ chủ thể chính (xe, người...) của video/ảnh, phần còn lại trong suốt — dùng cho chữ nằm sau chủ thể."""
    box: Box | None = Field(default=None, description="Vùng chứa chủ thể (tỉ lệ khung). Bỏ trống = tự tìm")
    subject: Literal["auto", "person"] = Field(default="auto", description="person: chỉ tách người (u2net_human_seg), "
                                               "không lẫn đồ vật đặt trước người")
    glow: MatteGlow | None = Field(default=None, description="Viền gradient phát sáng bám theo chủ thể")
    areas: list[MatteArea] = Field(default=[], description="Chỉ cho ảnh: giữ đúng các vùng này thay vì chủ thể chính "
                                   "(giữ màu cục bộ theo nhịp nhạc)")

    @model_validator(mode="after")
    def _areas_alone(self) -> "Matte":
        if self.areas and (self.box or self.glow or self.subject != "auto"):
            raise ValueError("matte.areas không dùng chung với box, subject, glow")
        return self


class MaskGradient(_Base):
    """Làm item mờ dần theo một hướng: rõ hoàn toàn đến `start`, trong suốt từ `end` (tỉ lệ 0..1 của item)."""
    direction: Literal["to bottom", "to top", "to left", "to right"] = "to bottom"
    start: float = Field(default=0.4, ge=0, le=1)
    end: float = Field(default=1.0, ge=0, le=1)

    @model_validator(mode="after")
    def _order(self) -> "MaskGradient":
        if self.end <= self.start:
            raise ValueError("mask_gradient: end phải lớn hơn start")
        return self


def templates_manifest() -> dict[str, Any]:
    """Template GSAP/Remotion có sẵn (remotion/templates.json): tên → mô tả + props."""
    p = ROOT / "remotion" / "templates.json"
    return read_json(p) if p.exists() else {}


class Duck(_Base):
    """Nhạc tự nhỏ khi có giọng nói (của video hoặc file audio khác trên timeline), tự to lại khi hết giọng."""
    level: float = Field(default=0.35, gt=0, lt=1, description="Còn lại bao nhiêu phần âm lượng khi có giọng")
    fade: float = Field(default=0.4, ge=0.05, le=2, description="Số giây để nhỏ xuống / to lên")


class Keyframe(_Base):
    """Một mốc chuyển động. Giá trị cộng/nhân thêm vào vị trí gốc của item; giữa hai mốc thì chạy dần.
    Chỉ ghi thuộc tính cần đổi."""
    t: float = Field(description="Giây tính từ đầu item (âm = mốc nằm ở phần đã cắt bỏ)")
    x: float | None = Field(default=None, ge=-3, le=3, description="Dời ngang thêm, tỉ lệ khung (0.1 = 10% sang phải)")
    y: float | None = Field(default=None, ge=-3, le=3, description="Dời dọc thêm, tỉ lệ khung")
    scale: float | None = Field(default=None, gt=0, le=10, description="Phóng (1 = cỡ gốc)")
    rotate: float | None = Field(default=None, ge=-3600, le=3600, description="Xoay thêm (độ)")
    opacity: float | None = Field(default=None, ge=0, le=1, description="Nhân với opacity của item")
    volume: float | None = Field(default=None, ge=0, le=4, description="Nhân với volume của item (video/audio)")
    ease: Literal["smooth", "linear", "out"] = Field(default="smooth", description="Cách chạy từ mốc trước tới mốc này "
                                                    "(out = nhanh lúc đầu rồi hãm lại)")


class Crop(_Base):
    """Phần hình nguồn được giữ lại (tỉ lệ 0..1 của file nguồn), sau đó mới lấp khung theo `fit`."""
    x: float = Field(default=0, ge=0, lt=1)
    y: float = Field(default=0, ge=0, lt=1)
    w: float = Field(default=1, gt=0, le=1)
    h: float = Field(default=1, gt=0, le=1)

    @model_validator(mode="after")
    def _inside(self) -> "Crop":
        if self.x + self.w > 1.0001 or self.y + self.h > 1.0001:
            raise ValueError("crop: x + w và y + h không được quá 1")
        return self


class Grade(_Base):
    """Chỉnh màu cơ bản, áp sau LUT. Mọi thanh từ -1 đến 1, 0 = giữ nguyên."""
    brightness: float = Field(default=0, ge=-1, le=1, description="Sáng: 1 = sáng gấp đôi, -1 = còn một nửa")
    contrast: float = Field(default=0, ge=-1, le=1, description="Tương phản")
    saturation: float = Field(default=0, ge=-1, le=1, description="Bão hoà: -1 = đen trắng")
    temperature: float = Field(default=0, ge=-1, le=1, description="Cân bằng trắng: dương = ấm (vàng), âm = lạnh (xanh)")
    tint: float = Field(default=0, ge=-1, le=1, description="Cân bằng trắng: dương = hồng, âm = xanh lá")


class Transition(_Base):
    """Chuyển cảnh từ clip liền trước trên cùng track sang item này, bắt đầu đúng điểm cắt. Không đổi thời gian của
    clip nào: hình clip trước chạy tiếp (tắt tiếng), hết file thì đứng ở khung cuối."""
    type: Literal["dissolve", "fade-black", "push-left", "push-right", "push-up", "push-down", "wipe", "zoom",
                  "close", "cube-left", "cube-up", "flip", "circle", "portal",
                  "strips", "glide-up", "velocity", "collapse", "pixels", "rays"] = "dissolve"
    duration: float = Field(default=0.5, ge=0.1, le=3)
    x: float = Field(default=0.5, ge=0, le=1, description="portal: điểm lao vào, 0..1 theo khung")
    y: float = Field(default=0.5, ge=0, le=1)


class TimelineItem(_Base):
    id: str
    type: Literal["video", "image", "audio", "text", "color", "component"]
    component: str | None = Field(default=None, description="Tên template (type=component), xem `va templates`")
    props: dict[str, Any] = Field(default={}, description="Props của template (type=component)")
    start: float = Field(ge=0, description="Giây bắt đầu trên timeline")
    duration: float = Field(gt=0, description="Số giây hiển thị")
    src: str | None = Field(default=None, description="Đường dẫn tuyệt đối, hoặc tương đối so với thư mục job, hoặc URL")
    trim_start: float = Field(default=0, ge=0, description="Bỏ qua bao nhiêu giây đầu của file nguồn")
    playback_rate: float = Field(default=1, gt=0, le=16)
    text: str | None = None
    volume: float = Field(default=1, ge=0, le=4)
    fade_in: float = Field(default=0, ge=0, description="Số giây tiếng to dần ở đầu item (video/audio)")
    fade_out: float = Field(default=0, ge=0, description="Số giây tiếng nhỏ dần ở cuối item (video/audio)")
    duck: Duck | None = Field(default=None, description="Cho nhạc nền (type=audio): {} = tự nhỏ khi có giọng nói")
    denoise: float | None = Field(default=None, ge=3, le=30, description="Lọc ồn nền cho video/audio có giọng, "
                                  "số dB muốn giảm (12 vừa, 20 mạnh)")
    opacity: float = Field(default=1, ge=0, le=1)
    fit: Literal["cover", "contain"] = "cover"
    box: Box | None = Field(default=None, description="Không có = phủ toàn khung")
    blend: Literal["normal", "screen", "multiply", "overlay", "lighten", "plus-lighter"] = "normal"
    transparent: bool = Field(default=False, description="Video có kênh alpha (ví dụ MOV ProRes 4444)")
    animation_in: AnimationIn = Field(default="none", description="flash = bóng trắng chớp hai lần quanh chữ hoặc chủ thể đã tách nền")
    animation_out: Animation = "none"
    lut: str | None = Field(default=None, description="LUT .cube cho video/ảnh: đường dẫn hoặc asset:<id>")
    lut_strength: float = Field(default=1, ge=0, le=1, description="Độ mạnh LUT (0..1)")
    grade: Grade | None = Field(default=None, description="Chỉnh sáng, tương phản, bão hoà, ấm/lạnh cho video/ảnh")
    chroma_key: ChromaKey | None = Field(default=None, description="Tách phông xanh cho video/ảnh (asset cờ greenscreen)")
    matte: Matte | None = Field(default=None, description="Chỉ giữ chủ thể của video/ảnh (chữ nằm sau chủ thể)")
    mask_gradient: MaskGradient | None = Field(default=None, description="Mờ dần item theo hướng (mọi loại hình)")
    rotation: float = Field(default=0, ge=-360, le=360, description="Xoay (độ, theo chiều kim đồng hồ)")
    flip_h: bool = Field(default=False, description="Lật trái–phải (video/ảnh)")
    flip_v: bool = Field(default=False, description="Lật trên–dưới (video/ảnh)")
    crop: Crop | None = Field(default=None, description="Cắt bớt mép hình nguồn (video/ảnh)")
    keyframes: list[Keyframe] = Field(default=[], description="Mốc chuyển động: dời, phóng, xoay, mờ, âm lượng theo giờ")
    transition: Transition | None = Field(default=None, description="Chuyển cảnh từ clip liền trước cùng track (video/image/color)")
    style: dict[str, Any] = Field(default={}, description="Text: font_size, color, font_family, font_file "
                                  "(đường dẫn .ttf/.otf hoặc asset:<id>), font_weight, stroke_color, stroke_width, "
                                  "background, align, position(top|center|bottom). Color: color")
    meta: dict[str, Any] = Field(default={}, description="asset_id, lý do chọn... (dùng cho học hỏi)")

    @model_validator(mode="after")
    def _required_fields(self) -> "TimelineItem":
        if self.type in ("video", "image", "audio") and not self.src:
            raise ValueError(f"item {self.id}: type {self.type} cần src")
        if self.type == "text" and not self.text:
            raise ValueError(f"item {self.id}: type text cần text")
        if self.type == "color" and "color" not in self.style:
            raise ValueError(f"item {self.id}: type color cần style.color")
        if self.lut and self.type not in ("video", "image"):
            raise ValueError(f"item {self.id}: lut chỉ dùng cho video/image")
        if self.lut and self.transparent:
            raise ValueError(f"item {self.id}: không áp LUT cho video có alpha (transparent)")
        if self.chroma_key and (self.type not in ("video", "image") or self.lut or self.transparent):
            raise ValueError(f"item {self.id}: chroma_key chỉ cho video/image, không kèm lut/transparent")
        if self.matte and (self.type not in ("video", "image") or self.chroma_key or self.transparent):
            raise ValueError(f"item {self.id}: matte chỉ cho video/image, không kèm chroma_key/transparent")
        if self.matte and self.matte.areas and self.type != "image":
            raise ValueError(f"item {self.id}: matte.areas chỉ dùng cho image")
        if self.animation_in == "flash" and (self.type == "color" or self.type == "video" and not (self.matte or self.transparent or self.chroma_key)):
            raise ValueError(f"item {self.id}: flash cần chữ hoặc hình có nền trong suốt (matte, transparent, chroma_key)")
        if self.mask_gradient and self.type == "audio":
            raise ValueError(f"item {self.id}: mask_gradient không dùng cho audio")
        if (self.fade_in or self.fade_out or self.denoise) and self.type not in ("video", "audio"):
            raise ValueError(f"item {self.id}: fade_in/fade_out/denoise chỉ dùng cho video/audio")
        if (self.crop or self.flip_h or self.flip_v) and self.type not in ("video", "image"):
            raise ValueError(f"item {self.id}: crop/flip_h/flip_v chỉ dùng cho video/image")
        if self.grade and self.type not in ("video", "image"):
            raise ValueError(f"item {self.id}: grade chỉ dùng cho video/image")
        if self.rotation and self.type == "audio":
            raise ValueError(f"item {self.id}: rotation không dùng cho audio")
        if self.transition and self.type not in ("video", "image", "color", "component"):
            raise ValueError(f"item {self.id}: transition chỉ dùng cho video/image/color/component")
        if len({k.t for k in self.keyframes}) != len(self.keyframes):
            raise ValueError(f"item {self.id}: hai keyframe trùng giây t")
        if self.duck and self.type != "audio":
            raise ValueError(f"item {self.id}: duck chỉ dùng cho audio (nhạc nền)")
        if "font_file" in self.style and self.type != "text":
            raise ValueError(f"item {self.id}: style.font_file chỉ dùng cho text")
        if self.type == "component":
            manifest = templates_manifest()
            spec = manifest.get(self.component or "")
            if not spec:
                raise ValueError(f"item {self.id}: template '{self.component}' không có. Có: {', '.join(manifest)}")
            allowed = spec.get("props", {})
            unknown = [k for k in self.props if k not in allowed]
            missing = [k for k, v in allowed.items() if v.get("required") and k not in self.props]
            if unknown or missing:
                raise ValueError(f"item {self.id}: props sai cho {self.component} — thiếu {missing}, lạ {unknown}")
            self._check_numbers(allowed)
        elif self.component or self.props:
            raise ValueError(f"item {self.id}: component/props chỉ dùng cho type=component")
        return self

    def _check_numbers(self, allowed: dict[str, Any]) -> None:
        """Số liệu sai kiểu vẫn render được nhưng ra hình sai, nên chặn từ đây."""
        def number(v: Any) -> bool:
            return isinstance(v, (int, float)) and not isinstance(v, bool)

        for k, v in self.props.items():
            kind = allowed[k].get("type")
            if kind == "number" and v is not None and not number(v):
                raise ValueError(f"item {self.id}: {k} phải là số")
            if kind == "number[]" and not (isinstance(v, list) and all(number(x) for x in v)):
                raise ValueError(f"item {self.id}: {k} phải là danh sách số, ví dụ [10, 25.5]")
        if "values" in allowed:
            labels, values = self.props["labels"], self.props["values"]
            if not isinstance(labels, list) or not values or len(labels) != len(values):
                raise ValueError(f"item {self.id}: labels và values phải có cùng số lượng, ít nhất 1")
            if self.component == "BarChart" and min(values) < 0:
                raise ValueError(f"item {self.id}: BarChart chỉ nhận số không âm")
        if self.component == "ProgressRing" and not 0 <= self.props["percent"] <= 100:
            raise ValueError(f"item {self.id}: percent phải từ 0 đến 100")


class Track(_Base):
    id: str
    kind: Literal["video", "overlay", "text", "audio"]
    items: list[TimelineItem] = []
    muted: bool = False
    hidden: bool = False


class Shake(_Base):
    """Giật cả khung hình theo nhạc: mỗi cú khung dời, nghiêng, uốn sóng ngang rồi lắng trong khoảng 0,3 giây."""
    hits: list[tuple[Annotated[float, Field(ge=0)], Annotated[float, Field(gt=0, le=1)]]] = Field(
        min_length=1, description="[giây trên timeline, lực 0..1] của từng cú, theo thứ tự thời gian (lấy từ `va beats`)")
    move: float = Field(default=0.018, ge=0, le=0.1, description="Khung dời xa nhất, theo bề rộng khung")
    wave: float = Field(default=0.022, ge=0, le=0.1, description="Độ uốn sóng ngang, theo bề rộng khung; 0 = chỉ rung")

    @field_validator("hits")
    @classmethod
    def _in_order(cls, v: list[tuple[float, float]]) -> list[tuple[float, float]]:
        if any(b[0] <= a[0] for a, b in zip(v, v[1:])):
            raise ValueError("hits phải tăng dần theo thời gian")
        return v


class CameraMove(_Base):
    """Từ giây `t`, máy quay đi từ tư thế đang có tới tư thế này trong `len` giây. Trường bỏ trống = về tư thế thẳng."""
    t: float = Field(ge=0)
    len: float = Field(default=0.45, ge=0, le=20, description="0 = nhảy thẳng tới (dùng ở chỗ cắt hình)")
    ease: Literal["out", "smooth", "linear"] = Field(default="out", description="out = giật nhanh rồi hãm; linear = trôi đều")
    zoom: float = Field(default=1, ge=1, le=3)
    rx: float = Field(default=0, ge=-20, le=20, description="Ngửa/cúi (độ)")
    ry: float = Field(default=0, ge=-25, le=25, description="Nghiêng 3D trái/phải (độ)")
    rz: float = Field(default=0, ge=-15, le=15, description="Xoay khung (độ)")
    x: float = Field(default=0.5, ge=0, le=1, description="Điểm nhìn ngang 0..1")
    y: float = Field(default=0.5, ge=0, le=1, description="Điểm nhìn dọc 0..1")


class Camera(_Base):
    """Máy quay 3D cho cả khung. Khung tự phóng thêm vừa đủ để không hở mép."""
    moves: list[CameraMove] = Field(min_length=1)
    front: list[str] = Field(default=[], description="id các track chữ, icon: nghiêng theo nhưng không bị phóng to ra khỏi khung")

    @field_validator("moves")
    @classmethod
    def _in_order(cls, v: list[CameraMove]) -> list[CameraMove]:
        if any(b.t < a.t for a, b in zip(v, v[1:])):
            raise ValueError("moves phải tăng dần theo thời gian")
        return v


class Timeline(_Base):
    version: Literal[1] = 1
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0, le=60)
    background: str = "#000000"
    shake: Shake | None = Field(default=None, description="Giật khung hình theo nhạc")
    camera: Camera | None = Field(default=None, description="Máy quay: zoom, nghiêng 3D")
    tracks: list[Track] = Field(min_length=1, description="Track sau nằm đè lên track trước")
    meta: dict[str, Any] = {}

    @model_validator(mode="after")
    def _unique_ids(self) -> "Timeline":
        seen: set[str] = set()
        for t in self.tracks:
            for it in t.items:
                if it.id in seen:
                    raise ValueError(f"id item bị trùng: {it.id}")
                seen.add(it.id)
        if not seen:
            raise ValueError("Timeline chưa có item nào")
        return self

    def duration(self) -> float:
        return max(it.start + it.duration for t in self.tracks for it in t.items)


# ---------------------------------------------------------------- transcript / edit_plan (pipeline footage)

class Word(_Base):
    text: str
    start: float = Field(ge=0, description="Giây trong file nguồn")
    end: float = Field(ge=0)
    speaker: str | None = None


class Utterance(_Base):
    """Một câu/đoạn nói liền mạch (tách khi ngắt lặng dài hoặc hết câu)."""
    id: str
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str
    word_start: int = Field(ge=0, description="Chỉ số từ đầu tiên trong words")
    word_end: int = Field(ge=0, description="Chỉ số sau từ cuối cùng (không gồm)")


class Gap(_Base):
    """Khoảng không có lời nói (đầu file, giữa hai từ, cuối file) dài từ ngưỡng trở lên."""
    start: float = Field(ge=0)
    end: float = Field(ge=0)


class RepeatGroup(_Base):
    """Hai utterance có lời giống nhau (trong một file hoặc giữa hai file): có thể là hai take của cùng một lời.
    Chỉ là gợi ý: agent đọc text để quyết định."""
    utterance_ids: list[str] = Field(min_length=2)
    similarity: float = Field(ge=0, le=1)
    phrase: str = Field(default="", description="Cụm từ chung dài nhất")


class SourceTranscript(_Base):
    id: str = Field(description="s1, s2... (tiền tố của id utterance, ví dụ s2.u3)")
    source: str = Field(description="Đường dẫn file gốc (như trong ingest.json)")
    provider: Literal["elevenlabs", "whisper"]
    model: str
    language: str
    duration: float | None = None
    words: list[Word]
    events: list[Word] = Field(default=[], description="Âm thanh không phải lời: (cười), (vỗ tay)...")
    utterances: list[Utterance]
    gaps: list[Gap]


class Transcript(_Base):
    version: Literal[1] = 1
    gap_threshold_sec: float = Field(gt=0)
    split_pause_sec: float = Field(gt=0, description="Ngắt nghỉ dài từ mức này thì tách câu")
    keyterms: list[str] = []
    sources: list[SourceTranscript] = Field(min_length=1)
    repeats: list[RepeatGroup] = []


class EditClip(_Base):
    """Một đoạn giữ lại từ file nguồn. Thứ tự trong danh sách = thứ tự trên video."""
    id: str
    src: str = Field(description="Đường dẫn file nguồn (như trong transcript.json/ingest.json)")
    source_in: float = Field(ge=0, description="Giây bắt đầu trong file nguồn")
    source_out: float = Field(gt=0, description="Giây kết thúc trong file nguồn")
    utterance_ids: list[str] = Field(default=[], description="Utterance trong transcript mà đoạn này giữ lại")
    reason: str = ""

    @model_validator(mode="after")
    def _order(self) -> "EditClip":
        if self.source_out <= self.source_in:
            raise ValueError(f"clip {self.id}: source_out phải lớn hơn source_in")
        return self

    @property
    def length(self) -> float:
        return self.source_out - self.source_in


class BRoll(_Base):
    """Hình phủ lên trên một clip (giọng của clip vẫn chạy)."""
    id: str
    clip_id: str = Field(description="Clip mà B-roll phủ lên")
    offset: float = Field(ge=0, description="Giây tính từ đầu clip")
    duration: float = Field(gt=0)
    src: str | None = Field(default=None, description="asset:<id> hoặc đường dẫn; trống = chưa chọn, ghi query")
    query: str = Field(default="", description="Mô tả hình cần tìm (va assets search)")
    reason: str = ""


class EditPlan(_Base):
    version: Literal[1] = 1
    clips: list[EditClip] = Field(min_length=1)
    broll: list[BRoll] = []
    notes: str = ""

    @model_validator(mode="after")
    def _refs(self) -> "EditPlan":
        ids = [c.id for c in self.clips] + [b.id for b in self.broll]
        if len(ids) != len(set(ids)):
            raise ValueError("id của clip/broll bị trùng")
        lengths = {c.id: c.length for c in self.clips}
        for b in self.broll:
            if b.clip_id not in lengths:
                raise ValueError(f"broll {b.id}: clip_id '{b.clip_id}' không có trong clips")
            if b.offset + b.duration > lengths[b.clip_id] + 0.01:
                raise ValueError(f"broll {b.id}: vượt quá độ dài clip {b.clip_id} ({lengths[b.clip_id]:.2f}s)")
            if not b.src and not b.query:
                raise ValueError(f"broll {b.id}: cần src hoặc query")
        return self

    def duration(self) -> float:
        return sum(c.length for c in self.clips)


# ---------------------------------------------------------------- voice (pipeline motion, whiteboard)

class VoiceSegment(_Base):
    id: str = Field(description="id của segment trong script.json")
    text: str
    start: float = Field(ge=0, description="Giây trong audio/voice.wav")
    end: float = Field(ge=0)
    match: float = Field(ge=0, le=1, description="Tỉ lệ từ mà máy nghe lại đúng như kịch bản; thấp = nên nghe kiểm tra")
    heard: str = Field(default="", description="Lời máy nghe được")
    seed: int | None = Field(default=None, description="Có khi đã đọc lại bằng --redo")


class Voice(_Base):
    """Do `va voice` sinh ra, không viết tay."""
    version: Literal[1] = 1
    source: Literal["voicestudio", "file"]
    voice: str | None = None
    engine: str | None = None
    speed: float = 1.0
    pause_sec: float = Field(default=0, ge=0, description="Khoảng nghỉ giữa hai segment")
    audio: str
    duration: float = Field(gt=0)
    segments: list[VoiceSegment] = Field(min_length=1)


# ---------------------------------------------------------------- scenes / whiteboard (pipeline whiteboard)

class Scene(_Base):
    segment_id: str
    image: str = Field(min_length=1, description="Đường dẫn ảnh, tương đối so với thư mục job")
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class Scenes(_Base):
    """Do `va scenes` sinh ra từ ảnh trong input/scenes/."""
    version: Literal[1] = 1
    scenes: list[Scene] = Field(min_length=1)


class WhiteboardClip(_Base):
    segment_id: str
    src: str = Field(description="Clip vẽ tay, tương đối so với thư mục job")
    start: float = Field(ge=0)
    duration: float = Field(gt=0)


class Whiteboard(_Base):
    """Do `va whiteboard draw` sinh ra."""
    version: Literal[1] = 1
    duration: float = Field(gt=0)
    clips: list[WhiteboardClip] = Field(min_length=1)


# ---------------------------------------------------------------- qa

class QACheck(_Base):
    name: str
    passed: bool
    severity: Literal["error", "warning", "info"] = "error"
    detail: str = ""


class QAReport(_Base):
    video: str
    checks: list[QACheck]
    passed: bool


# ---------------------------------------------------------------- bài kiểm tra chất lượng (evals/cases/<tên>.json)

class EvalCase(_Base):
    raw: str = Field(min_length=1, description="Thư mục hoặc file footage gốc")
    final: str = Field(min_length=1, description="Bản người dùng đã dựng: file video, hoặc thư mục chỉ có một video")
    platform: PlatformChoice
    brief: Brief = Field(description="Brief người dùng đã duyệt; inputs để trống, tự lấy từ raw")
    notes: str = ""


# ---------------------------------------------------------------- registry

SCHEMAS: dict[str, type[BaseModel]] = {
    "platform": PlatformChoice,
    "brief": Brief,
    "script": Script,
    "script_review": ScriptReview,
    "timeline": Timeline,
    "transcript": Transcript,
    "edit_plan": EditPlan,
    "voice": Voice,
    "scenes": Scenes,
    "whiteboard": Whiteboard,
    "qa": QAReport,
    "eval_case": EvalCase,
}


def schema_path(name: str) -> Path:
    return ROOT / "schemas" / f"{name}.schema.json"


def validate_file(name: str, path: Path) -> BaseModel:
    if name not in SCHEMAS:
        raise VAError(f"Schema lạ: {name}. Có: {', '.join(SCHEMAS)}")
    if not path.exists():
        raise VAError(f"Thiếu file {path}")
    try:
        data = read_json(path)
    except ValueError as e:
        raise VAError(f"{path.name} không phải JSON hợp lệ: {e}") from e
    return validate_data(name, data, path.name)


def validate_data(name: str, data: Any, label: str) -> BaseModel:
    try:
        return SCHEMAS[name].model_validate(data)
    except ValidationError as e:
        lines = [f"{label} sai schema '{name}' ({schema_path(name).relative_to(ROOT)}):"]
        for err in e.errors():
            loc = ".".join(str(x) for x in err["loc"]) or "(gốc)"
            lines.append(f"  - {loc}: {err['msg']}")
        raise VAError("\n".join(lines)) from e


def export_schemas() -> list[Path]:
    out = []
    for name, model in SCHEMAS.items():
        p = schema_path(name)
        write_json_atomic(p, model.model_json_schema())
        out.append(p)
    return out
