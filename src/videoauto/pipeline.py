"""Định nghĩa pipeline (pipelines/*.yaml): danh sách bước cố định mà mọi agent phải đi theo đúng thứ tự."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import ROOT, load_yaml
from .util import VAError


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str
    title: str
    instructions: str
    skill: str | None = None
    produces: list[str] = []
    schema_name: str | None = Field(default=None, alias="schema")
    gate: Literal["none", "user"] = "none"
    implemented: bool = True
    optional: bool = False
    command: str | None = None


class Pipeline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    version: int
    description: str = ""
    steps: list[Step] = Field(min_length=1)

    def step(self, step_id: str) -> Step:
        for s in self.steps:
            if s.id == step_id:
                return s
        raise VAError(f"Pipeline {self.id} không có bước '{step_id}'. Các bước: {', '.join(s.id for s in self.steps)}")

    def index(self, step_id: str) -> int:
        return [s.id for s in self.steps].index(self.step(step_id).id)


def list_pipelines() -> list[str]:
    return sorted(p.stem for p in (ROOT / "pipelines").glob("*.yaml"))


def load_pipeline(pipeline_id: str) -> Pipeline:
    path = ROOT / "pipelines" / f"{pipeline_id}.yaml"
    if not path.exists():
        raise VAError(f"Không có pipeline '{pipeline_id}'. Có: {', '.join(list_pipelines())}")
    try:
        pipe = Pipeline.model_validate(load_yaml(path))
    except ValidationError as e:
        raise VAError(f"pipelines/{pipeline_id}.yaml sai định dạng:\n{e}") from e
    ids = [s.id for s in pipe.steps]
    if len(ids) != len(set(ids)):
        raise VAError(f"pipelines/{pipeline_id}.yaml có id bước bị trùng")
    return pipe
