"""WinPic adapters, local inventory and prompt composition."""
import json
import math
import re
from dataclasses import asdict, dataclass

from ..config import COMFY, OUTPUT
from ..storage.assets import PRIVATE
from .http_client import request

SETTINGS = PRIVATE / "loras.json"
DIRECTORY = OUTPUT.parents[1] / "models" / "loras"
# This is the bundled Qwen edit accelerator, never part of the WinPic chain.
EDIT_ADAPTER = "chatrlabs-omni-turbo-8step-fp32.safetensors"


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


def encode(stack):
    return [asdict(item) for item in stack]


def decode(data):
    stack = tuple(Lora(**item) for item in data)
    if len({item.name.casefold() for item in stack}) != len(stack):
        raise ValueError("LoRA 列表中有重复文件。")
    return stack


def saved_stack():
    if SETTINGS.exists():
        return decode(json.loads(SETTINGS.read_text(encoding="utf8")))
    return ()


def eligible(names):
    return sorted({name for name in names if name.replace("\\", "/").split("/")[-1].casefold()
                   != EDIT_ADAPTER}, key=str.casefold)


def scan():
    try:
        node = request(COMFY, "/object_info/LoraLoaderModelOnly", timeout=3)
        options = node["LoraLoaderModelOnly"]["input"]["required"]["lora_name"]
        names = options[0] if isinstance(options[0], list) else options[1]["options"]
        return eligible(names), True
    except (RuntimeError, LookupError, TypeError, ValueError):
        extensions = {".safetensors", ".ckpt", ".pt", ".pth", ".bin", ".sft"}
        names = (str(p.relative_to(DIRECTORY)) for p in DIRECTORY.rglob("*")
                 if p.is_file() and p.suffix.lower() in extensions)
        return eligible(names), False


def verify(stack):
    if not any(item.active for item in stack):
        return
    names, online = scan()
    if not online:
        raise ValueError("无法读取 ComfyUI 的 LoRA 列表，请检查本地服务。")
    missing = [item.name for item in stack if item.active and item.name not in names]
    if missing:
        raise ValueError("ComfyUI 未找到可用的文生图 LoRA，请刷新或禁用 · " + "、".join(missing))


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
            if not re.search(r"(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])", text, re.I):
                extra.append(word)
    return ", ".join([*extra, text]) if extra else text
