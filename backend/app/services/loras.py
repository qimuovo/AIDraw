import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Lora:
    name: str
    weight: float = 1.0
    enabled: bool = True
    triggers: str = ""

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("LoRA 文件名为空。")
        if not math.isfinite(self.weight) or not -100 <= self.weight <= 100:
            raise ValueError(f"{self.name} 的权重应在 -100 至 100 之间。")
        if not isinstance(self.enabled, bool) or not isinstance(self.triggers, str):
            raise ValueError("LoRA 配置格式错误。")

    @property
    def active(self):
        return self.enabled and self.weight != 0


def with_triggers(text, stack):
    extra = []
    seen = set()
    for item in stack:
        if not item.active:
            continue
        for word in re.split(r"[,，、\n]", item.triggers):
            word = word.strip()
            if not word or word.casefold() in seen:
                continue
            seen.add(word.casefold())
            if not re.search(
                r"(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])",
                text,
                re.IGNORECASE,
            ):
                extra.append(word)
    return ", ".join([*extra, text]) if extra else text
