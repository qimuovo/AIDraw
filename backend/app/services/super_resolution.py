"""Standalone GPU process. No ComfyUI server or custom nodes required."""

import sys
from math import ceil
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader


@torch.inference_mode()
def enhance(source, target, weights, size):
    if not torch.cuda.is_available():
        raise RuntimeError("未检测到 CUDA，请检查放大环境的 PyTorch")
    state = torch.load(weights, map_location="cpu", weights_only=True)
    model = ModelLoader().load_from_state_dict(state).eval().cuda()
    if model.scale != 4:
        raise ValueError("请使用 RealESRGAN_x4plus.pth")
    if model.supports_half:
        model.half()
    with Image.open(source) as im:
        rgb = im.convert("RGB")
        alpha = im.convert("RGBA").getchannel("A") if im.has_transparency_data else None

    w, h = rgb.size
    canvas = Image.new("RGB", (w * 4, h * 4))
    # Discard padded margins to avoid seams. Assemble on CPU before resampling.
    tile, pad = 320, 32
    total = ceil(w / tile) * ceil(h / tile)
    done = 0
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            left, top = max(0, x - pad), max(0, y - pad)
            right, bottom = min(w, x + tile), min(h, y + tile)
            box = left, top, min(w, right + pad), min(h, bottom + pad)
            patch = torch.from_numpy(np.array(rgb.crop(box))).permute(2, 0, 1)[None]
            patch = patch.to(device="cuda", dtype=model.dtype).div_(255)
            out = model(patch)[
                0,
                :,
                4 * (y - top) : 4 * (bottom - top),
                4 * (x - left) : 4 * (right - left),
            ]
            data = (
                out.clamp(0, 1).mul_(255).round_().byte().permute(1, 2, 0).cpu().numpy()
            )
            canvas.paste(Image.fromarray(data), (4 * x, 4 * y))
            done += 1
            print(done * 100 // total, flush=True)
    result = (
        canvas if canvas.size == size else canvas.resize(size, Image.Resampling.LANCZOS)
    )
    if alpha is not None and alpha.getextrema()[0] < 255:
        result.putalpha(alpha.resize(size, Image.Resampling.LANCZOS))
    result.save(target, format="PNG", compress_level=3)


if __name__ == "__main__":
    source, target, weights, width, height = sys.argv[1:]
    enhance(Path(source), Path(target), weights, (int(width), int(height)))
