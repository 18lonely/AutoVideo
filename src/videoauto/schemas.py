"""Schema cho mọi file agent tạo ra. Đây là "hợp đồng" giúp 4 agent cho ra cùng một định dạng.

`va schema export` xuất các schema này ra thư mục schemas/ dạng JSON Schema để agent đọc.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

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
    notes: str = ""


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


class Matte(_Base):
    """Chỉ giữ chủ thể chính (xe, người...) của video/ảnh, phần còn lại trong suốt — dùng cho chữ nằm sau chủ thể."""
    box: Box | None = Field(default=None, description="Vùng chứa chủ thể (tỉ lệ khung). Bỏ trống = tự tìm")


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
    opacity: float = Field(default=1, ge=0, le=1)
    fit: Literal["cover", "contain"] = "cover"
    box: Box | None = Field(default=None, description="Không có = phủ toàn khung")
    blend: Literal["normal", "screen", "multiply", "overlay", "lighten", "plus-lighter"] = "normal"
    transparent: bool = Field(default=False, description="Video có kênh alpha (ví dụ MOV ProRes 4444)")
    animation_in: Animation = "none"
    animation_out: Animation = "none"
    lut: str | None = Field(default=None, description="LUT .cube cho video/ảnh: đường dẫn hoặc asset:<id>")
    lut_strength: float = Field(default=1, ge=0, le=1, description="Độ mạnh LUT (0..1)")
    chroma_key: ChromaKey | None = Field(default=None, description="Tách phông xanh cho video/ảnh (asset cờ greenscreen)")
    matte: Matte | None = Field(default=None, description="Chỉ giữ chủ thể của video/ảnh (chữ nằm sau chủ thể)")
    mask_gradient: MaskGradient | None = Field(default=None, description="Mờ dần item theo hướng (mọi loại hình)")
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
        if self.mask_gradient and self.type == "audio":
            raise ValueError(f"item {self.id}: mask_gradient không dùng cho audio")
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
        elif self.component or self.props:
            raise ValueError(f"item {self.id}: component/props chỉ dùng cho type=component")
        return self


class Track(_Base):
    id: str
    kind: Literal["video", "overlay", "text", "audio"]
    items: list[TimelineItem] = []
    muted: bool = False
    hidden: bool = False


class Timeline(_Base):
    version: Literal[1] = 1
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0, le=60)
    background: str = "#000000"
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


# ---------------------------------------------------------------- registry

SCHEMAS: dict[str, type[BaseModel]] = {
    "platform": PlatformChoice,
    "brief": Brief,
    "script": Script,
    "script_review": ScriptReview,
    "timeline": Timeline,
    "qa": QAReport,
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
    try:
        return SCHEMAS[name].model_validate(data)
    except ValidationError as e:
        lines = [f"{path.name} sai schema '{name}' ({schema_path(name).relative_to(ROOT)}):"]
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
