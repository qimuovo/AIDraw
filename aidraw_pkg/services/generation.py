import json
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..config import COMFY
from ..storage.history import append_record, prompt_context, prompt_key
from .comfy import upload_reference, wait_for_image
from .http_client import request
from .ollama import ensure_thinking, new_prompt
from .workflows import edit_graph, text_graph


@dataclass(frozen=True)
class Generation:
    keywords: str
    size: tuple[int, int] | None
    limit: int
    mode: str
    rewrite_request: str = ""
    reference: Path | None = None


def generate(job, stop, emit):
    if job.mode == "rewrite" and not job.rewrite_request.strip():
        raise ValueError("请填写改写要求。")
    if job.reference is None and job.size is None:
        raise ValueError("文生图需要指定尺寸。")
    if job.reference is not None:
        emit("status", "正在把参考图发送到本机 ComfyUI")
        reference = upload_reference(job.reference)
    else:
        reference = None
    if job.mode != "raw":
        ensure_thinking()
        recent, used = prompt_context(job.keywords)
    request(COMFY, "/queue")

    count = 0
    while not stop.is_set() and (job.limit == 0 or count < job.limit):
        if job.mode == "raw":
            text = job.keywords
        else:
            emit("status", f"第 {count + 1} 张 · Gemma 正在处理提示词")
            text = new_prompt(job.keywords, list(recent), used, stop, job.mode,
                              job.rewrite_request, editing=reference is not None)
        if text is None or stop.is_set():
            break
        if job.mode != "raw":
            recent.append(text)
            used.add(prompt_key(text))
        emit("prompt", json.dumps({"prompt": text}, ensure_ascii=False))
        seed = secrets.randbits(53)
        if reference is None:
            graph, output_node = text_graph(text, seed, job.size)
        else:
            graph, output_node = edit_graph(text, seed, job.size, reference)
        prompt_id = request(COMFY, "/prompt", {"prompt": graph})["prompt_id"]
        emit("status", f"第 {count + 1} 张 · ComfyUI 已接收任务，等待出图")
        image = wait_for_image(prompt_id, output_node)
        count += 1
        fallback = job.size or ("—", "—")
        metadata = image.get("metadata") or {}
        record = {
            "prompt": text, "keywords": job.keywords, "seed": seed,
            "width": metadata.get("width", fallback[0]), "height": metadata.get("height", fallback[1]),
            "image": image, "prompt_id": prompt_id, "mode": job.mode, "time": datetime.now().isoformat(),
        }
        if reference is not None:
            record["reference_name"] = job.reference.name
        if job.mode == "rewrite":
            record["rewrite_request"] = job.rewrite_request
        append_record(record)
        emit("image", (count, record))
    return count
