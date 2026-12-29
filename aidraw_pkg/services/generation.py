import json
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..config import COMFY
from ..pose import Pose
from ..storage.assets import snapshot
from ..storage.history import append_record, prompt_context, prompt_key
from .comfy import upload_image, upload_reference, wait_for_image
from .creative import combine, draw
from .http_client import request
from .loras import Lora, encode, verify, with_triggers
from .ollama import ensure_thinking, new_prompt
from .workflows import MAX_REFERENCES, edit_graph, text_graph


@dataclass(frozen=True)
class Generation:
    keywords: str
    size: tuple[int, int] | None
    limit: int
    mode: str
    rewrite_request: str = ""
    references: tuple[Path, ...] = ()
    pose: Pose | None = None
    deck: tuple = ()
    final_prompt: str | None = None
    seed: int | None = None
    names: tuple = ()
    base_prompt: str | None = None
    loras: tuple[Lora, ...] = ()


def prepare(job, stop, emit):
    if len(job.references) + bool(job.pose) > MAX_REFERENCES:
        raise ValueError("参考图过多，请移除一张图片或关闭姿势。")
    if job.loras and (job.references or job.pose):
        raise ValueError("文生图 LoRA 不适用于图生图。")
    verify(job.loras)
    assets = snapshot(job.references)
    references = []
    metadata = {"requested_size": job.size}
    if job.loras:
        metadata["loras"] = encode(job.loras)
    if assets:
        metadata["assets"] = [path.name for path in assets]
        metadata["reference_names"] = list(job.names or [path.name for path in job.references])
    for index, path in enumerate(assets, 1):
        if stop.is_set():
            break
        emit("status", f"正在上传参考图 {index} / {len(assets)}")
        references.append(upload_reference(path))
    if job.pose:
        references.append(upload_image(job.pose.render()))
        metadata["pose"] = {"name": job.pose.name, "points": job.pose.points}
    if job.final_prompt is not None:
        metadata["replay"] = "一键复刻" if job.seed is not None else "再来一张"
    if job.mode == "rewrite":
        metadata["rewrite_request"] = job.rewrite_request
    return references, metadata


def prompts(job, stop, emit):
    if job.final_prompt is not None:
        yield job.final_prompt, job.base_prompt, ()
        return
    if job.mode != "raw":
        ensure_thinking()
        recent, used = prompt_context(job.keywords)
    picks = ()
    count = 0
    while not stop.is_set() and (job.limit == 0 or count < job.limit):
        count += 1
        picks = draw(job.deck, picks)
        text = combine(job.keywords, job.deck, picks)
        if job.mode != "raw":
            emit("status", f"第 {count} 张 · Gemma 正在处理提示词")
            text = new_prompt(text, list(recent), used, stop, job.mode,
                              job.rewrite_request, reference_count=len(job.references))
            if text is None:
                return
            recent.append(text)
            used.add(prompt_key(text))
        base = text
        text = with_triggers(base, job.loras)
        if job.pose:
            text += "\n" + job.pose.instruction(len(job.references) + 1)
        yield text, base, picks


def generate(job, stop, emit):
    if job.mode == "rewrite" and not job.rewrite_request.strip():
        raise ValueError("请填写改写要求。")
    if not job.references and not job.pose and job.size is None:
        raise ValueError("文生图需要指定尺寸。")
    request(COMFY, "/queue")
    references, details = prepare(job, stop, emit)
    count = 0
    for text, base, picks in prompts(job, stop, emit):
        if stop.is_set():
            break
        emit("prompt", json.dumps({"prompt": text}, ensure_ascii=False))
        seed = job.seed if count == 0 and job.seed is not None else secrets.randbits(53)
        if references:
            graph, output_node = edit_graph(text, seed, job.size, references)
        else:
            graph, output_node = text_graph(text, seed, job.size, job.loras)
        if job.seed is not None:
            # A distinct save node input prevents ComfyUI reusing a cached filename.
            graph[output_node]["inputs"]["filename_prefix"] += "_replay_" + secrets.token_hex(4)
        prompt_id = request(COMFY, "/prompt", {"prompt": graph})["prompt_id"]
        emit("status", f"第 {count + 1} 张 · ComfyUI 已接收任务，等待出图")
        image = wait_for_image(prompt_id, output_node)
        count += 1
        fallback = job.size or ("—", "—")
        metadata = image.get("metadata") or {}
        record = {
            **details, "prompt": text, "keywords": job.keywords, "seed": seed,
            "width": metadata.get("width", fallback[0]), "height": metadata.get("height", fallback[1]),
            "image": image, "prompt_id": prompt_id, "mode": job.mode, "time": datetime.now().isoformat(),
        }
        if (job.pose or job.loras) and base:
            record["base_prompt"] = base
        if picks:
            record["cards"] = dict(zip((k for k, _ in job.deck), picks))
        append_record(record)
        emit("image", (count, record))
    return count
