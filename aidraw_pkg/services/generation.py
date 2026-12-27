import json
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..config import COMFY
from ..pose import Pose
from ..storage.history import append_record, prompt_context, prompt_key
from .comfy import upload_image, upload_reference, wait_for_image
from .http_client import request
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


def generate(job, stop, emit):
    if job.mode == "rewrite" and not job.rewrite_request.strip():
        raise ValueError("请填写改写要求。")
    if len(job.references) + bool(job.pose) > MAX_REFERENCES:
        raise ValueError("参考图过多，请移除一张图片或关闭姿势。")
    references = []
    for index, path in enumerate(job.references, 1):
        if stop.is_set():
            return 0
        emit("status", f"正在上传参考图 {index} / {len(job.references)}")
        references.append(upload_reference(path))
    if job.pose:
        references.append(upload_image(job.pose.render()))
    if not references and job.size is None:
        raise ValueError("文生图需要指定尺寸。")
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
                              job.rewrite_request, reference_count=len(job.references))
        if text is None or stop.is_set():
            break
        if job.mode != "raw":
            recent.append(text)
            used.add(prompt_key(text))
        base_prompt = text
        if job.pose:
            text += "\n" + job.pose.instruction(len(references))
        emit("prompt", json.dumps({"prompt": text}, ensure_ascii=False))
        seed = secrets.randbits(53)
        if not references:
            graph, output_node = text_graph(text, seed, job.size)
        else:
            graph, output_node = edit_graph(text, seed, job.size, references)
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
        if job.references:
            record["reference_names"] = [path.name for path in job.references]
        if job.pose:
            record["base_prompt"] = base_prompt
            record["pose"] = {"name": job.pose.name, "points": job.pose.points}
        if job.mode == "rewrite":
            record["rewrite_request"] = job.rewrite_request
        append_record(record)
        emit("image", (count, record))
    return count
