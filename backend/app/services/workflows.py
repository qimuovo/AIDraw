import json

from ..config import WORKFLOWS

MAX_REFERENCES = 10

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
    "LoadImage": ("image", None),
    "JoinImageWithAlpha": (),
    "TextEncodeQwenImage21": ("prompt", "negative_prompt", "resolution"),
    "GetImageSize": (),
    "ComfyMathExpression": ("expression",),
    "LoraLoaderModelOnly": ("lora_name", "strength_model"),
    "QwenImage21Cache": ("device", "dtype"),
    "ModelSamplingFlux": ("max_shift", "base_shift", "width", "height"),
}


def compile_canvas(filename):
    canvas = json.loads((WORKFLOWS / filename).read_text(encoding="utf-8-sig"))
    nodes = {node["id"]: node for node in canvas["nodes"]}
    graph = {}
    for node_id, node in nodes.items():
        inputs = {
            name: value
            for name, value in zip(
                WIDGETS[node["type"]], node.get("widgets_values") or [], strict=True
            )
            if name is not None
        }
        graph[str(node_id)] = {"class_type": node["type"], "inputs": inputs}
    for _, source, out_slot, target, in_slot, _ in canvas["links"]:
        port = nodes[target]["inputs"][in_slot]["name"]
        graph[str(target)]["inputs"][port] = [str(source), out_slot]
    return graph


def text_graph(prompt, seed, size, loras=()):
    graph = compile_canvas("WinPic-Krea2-Turbo.json")
    graph["4"]["inputs"]["text"] = prompt
    graph["6"]["inputs"].update(width=size[0], height=size[1])
    sampler = graph["7"]["inputs"]
    sampler["seed"] = seed
    next_id = max(map(int, graph)) + 1
    for item in loras:
        if not item.active:
            continue
        node = str(next_id)
        graph[node] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {
                "model": sampler["model"],
                "lora_name": item.name,
                "strength_model": item.weight,
            },
        }
        sampler["model"] = [node, 0]
        next_id += 1
    graph["9"]["inputs"]["filename_prefix"] = "AIDraw/WinPic_Krea2"
    return graph, "9"


def edit_graph(prompt, seed, size, references):
    graph = compile_canvas("Img2Img.json")
    if not 1 <= len(references) <= MAX_REFERENCES:
        raise ValueError(f"图生图需要 1 至 {MAX_REFERENCES} 张参考图（含姿势）。")
    graph["1"]["inputs"]["image"] = references[0]
    # Keep the sizing branch connected to image 1. Each additional slot needs its own mask.
    next_id = max(map(int, graph)) + 1
    for index, filename in enumerate(references[1:], 2):
        loader, rgba = str(next_id), str(next_id + 1)
        graph[loader] = {"class_type": "LoadImage", "inputs": {"image": filename}}
        graph[rgba] = {
            "class_type": "JoinImageWithAlpha",
            "inputs": {"image": [loader, 0], "alpha": [loader, 1]},
        }
        graph["5"]["inputs"][f"images.image_{index}"] = [rgba, 0]
        next_id += 2
    graph["5"]["inputs"]["prompt"] = prompt
    graph["14"]["inputs"]["seed"] = seed
    graph["16"]["inputs"]["filename_prefix"] = "AIDraw/Qwen_Omni_Img2Img"
    if size is not None:
        for node in ("9", "13"):
            graph[node]["inputs"].update(width=size[0], height=size[1])
    return graph, "16"
