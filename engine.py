import json
import random
import secrets
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from history_store import append_record, prompt_context, prompt_key

ROOT = Path(__file__).resolve().parent
OLLAMA = "http://127.0.0.1:11434"
COMFY = "http://127.0.0.1:8188"
MODEL = "igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M"
OUTPUT = Path(r"E:\Comfy-Desktop\ComfyUI-Shared\output\AIDraw")
SCHEMA = {
    "type": "object",
    "properties": {"prompt": {"type": "string"}},
    "required": ["prompt"],
    "additionalProperties": False,
}
WIDGETS = {
    "UNETLoader": ("unet_name", "weight_dtype"),
    "CLIPLoader": ("clip_name", "type", "device"),
    "VAELoader": ("vae_name",),
    "CLIPTextEncode": ("text",),
    "ConditioningZeroOut": (),
    "EmptyLatentImage": ("width", "height", "batch_size"),
    "KSampler": ("seed", None, "steps", "cfg", "sampler_name", "scheduler", "denoise"),
    "VAEDecode": (),
    "SaveImage": ("filename_prefix",),
}
VARIATIONS = (
    "camera viewpoint and framing", "lighting direction and time of day",
    "composition and depth", "textures and small scene details",
    "color harmony and atmospheric perspective", "foreground and background arrangement",
)
OPENER = build_opener(ProxyHandler({}))


def request(host, path, payload=None, timeout=10, binary=False):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = Request(host + path, data, {"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=timeout) as response:
            return response.read() if binary else json.load(response)
    except HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(f"{host}{path} 返回 HTTP {error.code}：{detail[:450]}") from error
    except OSError as error:
        raise RuntimeError(f"无法访问 {host}{path}：{error}") from error


def graph(prompt_text, seed, resolution):
    canvas = json.loads((ROOT / "WinPic-Krea2-Turbo.json").read_text(encoding="utf-8-sig"))
    nodes = {node["id"]: node for node in canvas["nodes"]}
    result = {}
    for node_id, node in nodes.items():
        inputs = {
            name: value for name, value in zip(
                WIDGETS[node["type"]], node.get("widgets_values") or [], strict=True
            ) if name is not None
        }
        result[str(node_id)] = {"class_type": node["type"], "inputs": inputs}
    for _, source, out_slot, target, in_slot, _ in canvas["links"]:
        name = nodes[target]["inputs"][in_slot]["name"]
        result[str(target)]["inputs"][name] = [str(source), out_slot]
    result["4"]["inputs"]["text"] = prompt_text
    result["6"]["inputs"].update(width=resolution[0], height=resolution[1])
    result["7"]["inputs"]["seed"] = seed
    result["9"]["inputs"]["filename_prefix"] = "AIDraw/WinPic_Krea2"
    return result


MODE_NAMES = {"light": "轻微改写", "expand": "适度扩充", "rewrite": "按要求改写", "raw": "原样使用"}
MODE_RULES = {
    "light": "Make a light rewrite. Keep all original concepts and constraints. Vary phrasing and word order only. Do not add objects, styles, scenery or visual attributes. Keep it concise.",
    "expand": "Keep the original keywords as the dominant subject and style. Add at most two restrained supporting visual details, such as light or framing, only where the user has left them unspecified. Do not add new subjects or change the intent.",
    "rewrite": (
        "Treat keywords as the source prompt and rewrite_request as instructions to edit it. "
        "Apply all requested changes, removals and additions, even when they override the "
        "source prompt. Preserve details outside the requested changes. Use previous prompts "
        "only to avoid repeating earlier variants, not as a source of details. Return the "
        "result as a self-contained prompt that can be sent directly to the image model."
    ),
}


def new_prompt(keywords, recent, used, stop, mode, rewrite_request=""):
    for _ in range(5):
        if stop.is_set():
            return None
        context = {
            "keywords": keywords,
            "variation_focus": random.choice(VARIATIONS) if mode == "expand" else "wording",
            "previous_prompts": recent,
            "variation_id": secrets.token_hex(5),
        }
        if mode == "rewrite":
            context["rewrite_request"] = rewrite_request
        response = request(OLLAMA, "/api/chat", {
            "model": MODEL, "think": True, "stream": False,
            "keep_alive": 0, "format": SCHEMA,
            "options": {"temperature": 0.9, "num_ctx": 4096, "num_predict": 1536,
                        "seed": secrets.randbelow(2**31)},
            "messages": [
                {"role": "system", "content":
                 "Write exactly one image generation prompt. Return only a JSON object with one "
                 "string field called prompt. " + MODE_RULES[mode] +
                 " Keep quoted text verbatim unless the selected edit asks to change it. "
                 "Use previous_prompts to vary the result. Do not include analysis, labels or numbering."},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
        }, timeout=240)
        try:
            obj = json.loads(response["message"]["content"])
            text = obj["prompt"].strip()
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if set(obj) == {"prompt"} and text and prompt_key(text) not in used:
            return text
    raise RuntimeError("Gemma 连续 5 次返回重复或无效的提示词，已停止。")


def wait_for_image(job):
    deadline = time.monotonic() + 1800
    while time.monotonic() < deadline:
        item = request(COMFY, f"/history/{job}").get(job)
        if item is None:
            time.sleep(2)
            continue
        status = item["status"]
        if status["status_str"] != "success":
            for name, detail in status.get("messages", []):
                if name == "execution_error":
                    raise RuntimeError(f'{detail["node_type"]}：{detail["exception_message"]}')
            raise RuntimeError(f'ComfyUI 任务未成功：{status["status_str"]}')
        images = item.get("outputs", {}).get("9", {}).get("images", [])
        if not images:
            raise RuntimeError("ComfyUI 任务结束，但保存节点没有返回图片。")
        return images[0]
    raise RuntimeError(f"等待出图超过 30 分钟，请在 ComfyUI 查看任务 {job}。")


def generate(keywords, resolution, limit, stop, emit, mode, rewrite_request=""):
    if mode == "rewrite" and not rewrite_request.strip():
        raise ValueError("请填写改写要求。")
    if mode != "raw":
        ollama = request(OLLAMA, "/api/show", {"model": MODEL})
        if True not in ollama.get("thinking", {}).get("values", []):
            raise RuntimeError("本地 Gemma 没有报告支持思考模式。")
    request(COMFY, "/queue")
    recent, used = prompt_context(keywords) if mode != "raw" else (None, None)
    count = 0
    while not stop.is_set() and (limit == 0 or count < limit):
        if mode == "raw":
            text = keywords
        else:
            action = "正在按要求改写提示词" if mode == "rewrite" else "正在生成提示词"
            emit("status", f"第 {count + 1} 张 · Gemma {action}")
            text = new_prompt(keywords, list(recent), used, stop, mode, rewrite_request)
        if text is None or stop.is_set():
            break
        if mode != "raw":
            recent.append(text)
            used.add(prompt_key(text))
        emit("prompt", json.dumps({"prompt": text}, ensure_ascii=False))
        seed = secrets.randbits(53)
        job = request(COMFY, "/prompt", {"prompt": graph(text, seed, resolution)})["prompt_id"]
        emit("status", f"第 {count + 1} 张 · ComfyUI 已接收任务，等待出图")
        image = wait_for_image(job)
        count += 1
        record = {"prompt": text, "keywords": keywords, "seed": seed,
                  "width": resolution[0], "height": resolution[1],
                  "image": image, "prompt_id": job, "mode": mode, "time": datetime.now().isoformat()}
        if mode == "rewrite":
            record["rewrite_request"] = rewrite_request
        append_record(record)
        emit("image", (count, record))
    return count
