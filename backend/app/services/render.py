import secrets
import time

from ..config import COMFY, OUTPUT
from ..database import engine, get, images
from ..pose import Pose
from ..storage.history import prompt_context
from ..storage.library import safe
from .comfy import upload_image, upload_reference, wait_for_image
from .creative import combine, draw
from .http_client import request
from .loras import Lora, with_triggers
from .ollama import ensure_thinking, new_prompt
from .workflows import edit_graph, text_graph


def render(job, index, stop, notify, cache):
    start = time.monotonic()
    deck = list(job.deck.items())
    picks = draw(deck, cache.get("picks", ()))
    cache["picks"] = picks
    prompt = combine(job.keywords, deck, picks)
    if job.mode != "raw":
        notify("Gemma 正在改写提示词")
        ensure_thinking()
        recent, used = prompt_context(job.keywords)
        prompt = new_prompt(
            prompt,
            list(recent),
            used,
            stop,
            job.mode,
            job.rewrite_request,
            reference_count=len(job.references),
        )
    if not prompt or stop.is_set():
        return
    base = prompt
    seed = int(job.seed) if job.seed and index == 0 else secrets.randbits(53)
    names = []
    if job.kind == "edit":
        with engine.connect() as c:
            rows = [get(c, images, k) for k in job.references]
            names = [r["filename"] for r in rows]
            paths = [safe(r["path"]) for r in rows]
        if "uploaded" not in cache:
            notify("正在准备参考图")
            uploaded = [upload_reference(p) for p in paths]
            if job.pose:
                uploaded.append(
                    upload_image(Pose(job.pose.name, tuple(job.pose.points)).render())
                )
            cache["uploaded"] = uploaded
        if job.pose:
            prompt += "\n" + Pose(job.pose.name, tuple(job.pose.points)).instruction(
                len(paths) + 1
            )
        graph, node = edit_graph(prompt, seed, job.size, cache["uploaded"])
    else:
        stack = [Lora(l.filename, l.weight, l.enabled, l.triggers) for l in job.loras]
        prompt = with_triggers(prompt, stack)
        graph, node = text_graph(prompt, seed, job.size, stack)
    graph["14" if job.kind == "edit" else "7"]["inputs"].update(
        job.advanced.model_dump()
    )
    graph[node]["inputs"]["filename_prefix"] += "_" + secrets.token_hex(4)
    if stop.is_set():
        return
    notify("正在提交 ComfyUI", prompt)
    pid = request(COMFY, "/prompt", {"prompt": graph})["prompt_id"]
    notify(f"第 {index + 1} 张 · ComfyUI 生成中", prompt)
    im = wait_for_image(pid, node)
    path = OUTPUT.parent / im.get("subfolder", "") / im["filename"]
    params = job.model_dump(mode="json")
    params.update(
        cards=dict(zip(job.deck, picks)),
        model="WinPic 1.6" if job.kind == "text" else "Qwen Omni",
    )
    info = dict(
        keywords=job.keywords, prompt=prompt, base_prompt=base, seed=seed, prompt_id=pid
    )
    return path, params, info, names, int((time.monotonic() - start) * 1000)
