import json
import random
import secrets

from ..config import MODEL, OLLAMA
from ..storage.history import prompt_key
from .http_client import request

SCHEMA = {
    "type": "object",
    "properties": {"prompt": {"type": "string"}},
    "required": ["prompt"],
    "additionalProperties": False,
}
VARIATIONS = (
    "camera viewpoint and framing",
    "lighting direction and time of day",
    "composition and depth",
    "textures and small scene details",
    "color harmony and atmospheric perspective",
    "foreground and background arrangement",
)


MODE_NAMES = {
    "light": "轻微改写",
    "expand": "适度扩充",
    "rewrite": "按要求改写",
    "raw": "原样使用",
}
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


def new_prompt(
    keywords, recent, used, stop, mode, rewrite_request="", *, reference_count=0
):
    for _ in range(5):
        if stop.is_set():
            return None
        context = {
            "keywords": keywords,
            "variation_focus": random.choice(VARIATIONS)
            if mode == "expand"
            else "wording",
            "previous_prompts": recent,
            "variation_id": secrets.token_hex(5),
        }
        if reference_count:
            context["reference_count"] = reference_count
        if mode == "rewrite":
            context["rewrite_request"] = rewrite_request
        task = (
            "Write an image editing instruction for the supplied images. Preserve all image numbers and roles exactly. "
            "State the changes and preserve unmentioned elements of the reference. "
            if reference_count
            else "Write a standalone text-to-image prompt. "
        )
        response = request(
            OLLAMA,
            "/api/chat",
            {
                "model": MODEL,
                "think": True,
                "stream": False,
                "keep_alive": 0,
                "format": SCHEMA,
                "options": {
                    "temperature": 0.9,
                    "num_ctx": 4096,
                    "num_predict": 1536,
                    "seed": secrets.randbelow(2**31),
                },
                "messages": [
                    {
                        "role": "system",
                        "content": "Write exactly one image generation prompt. Return only a JSON object with one "
                        "string field called prompt. "
                        + task
                        + MODE_RULES[mode]
                        + " Keep quoted text verbatim unless the selected edit asks to change it. "
                        "Use previous_prompts to vary the result. Do not include analysis, labels or numbering.",
                    },
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False),
                    },
                ],
            },
            timeout=240,
        )
        try:
            obj = json.loads(response["message"]["content"])
            text = obj["prompt"].strip()
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if set(obj) == {"prompt"} and text and prompt_key(text) not in used:
            return text
    raise RuntimeError("Gemma 连续 5 次返回重复或无效的提示词，已停止。")


def ensure_thinking():
    model = request(OLLAMA, "/api/show", {"model": MODEL})
    if True not in model.get("thinking", {}).get("values", []):
        raise RuntimeError("本地 Gemma 没有报告支持思考模式。")
