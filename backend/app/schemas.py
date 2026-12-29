from pathlib import PureWindowsPath
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .pose import PRESETS


class Layer(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    filename: str = Field(min_length=1, max_length=512)
    weight: float = Field(default=1, ge=-100, le=100)
    triggers: str = ""
    enabled: bool = False
    description: str = ""
    position: int = 0

    @model_validator(mode="after")
    def relative(self):
        path = PureWindowsPath(self.filename)
        if path.anchor or ".." in path.parts or ":" in self.filename:
            raise ValueError("请输入模型相对文件名")
        return self


class Skeleton(BaseModel):
    name: str
    points: list[tuple[int, int]] = Field(min_length=18, max_length=18)

    @model_validator(mode="after")
    def valid(self):
        if self.name not in PRESETS or any(
            not (0 <= x <= 360 and 0 <= y <= 540) for x, y in self.points
        ):
            raise ValueError("姿势数据错误")
        return self


class Advanced(BaseModel):
    steps: int = Field(10, ge=1, le=150)
    cfg: float = Field(1, ge=0, le=30)
    sampler_name: str = "euler"
    scheduler: str = "simple"
    denoise: float = Field(1, gt=0, le=1)


class Job(BaseModel):
    kind: Literal["text", "edit"]
    keywords: str = Field(min_length=1, max_length=20000)
    mode: Literal["raw", "light", "expand", "rewrite"] = "raw"
    rewrite_request: str = ""
    size: tuple[int, int] | None = None
    seed: str = ""
    limit: int = Field(1, ge=0)
    references: list[int] = []
    pose: Skeleton | None = None
    loras: list[Layer] = []
    deck: dict[str, list[str]] = {}
    advanced: Advanced = Advanced()

    @model_validator(mode="after")
    def check(self):
        if (
            not self.keywords.strip()
            or self.mode == "rewrite"
            and not self.rewrite_request.strip()
        ):
            raise ValueError("请填写提示词和对应改写要求")
        if self.seed and (
            not self.seed.isdecimal() or len(self.seed) > 20 or int(self.seed) >= 2**64
        ):
            raise ValueError("种子超出范围")
        if self.size and not all(64 <= v <= 4096 for v in self.size):
            raise ValueError("尺寸超出范围")
        count = len(self.references) + bool(self.pose)
        if self.kind == "text" and (count or not self.size):
            raise ValueError("文生图请指定尺寸并清除参考图")
        if self.kind == "edit" and (not 1 <= count <= 10 or self.loras):
            raise ValueError("图生图需要 1 至 10 张参考图（含姿势）")
        if any(not words for words in self.deck.values()):
            raise ValueError("抽卡词库为空")
        return self
