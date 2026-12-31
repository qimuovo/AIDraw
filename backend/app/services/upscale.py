import os
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from ..config import OUTPUT
from ..database import engine, get, images
from ..storage.library import safe

DEFAULT_PYTHON = Path(
    r"E:\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI\.venv\Scripts\python.exe"
)
PYTHON = Path(
    os.getenv(
        "AIDRAW_UPSCALE_PYTHON",
        DEFAULT_PYTHON if DEFAULT_PYTHON.exists() else sys.executable,
    )
)
WEIGHTS = Path(
    os.getenv(
        "AIDRAW_UPSCALE_MODEL",
        r"E:\Comfy-Desktop\ComfyUI-Shared\models\upscale_models\RealESRGAN_x4plus.pth",
    )
)


class Target(BaseModel):
    long_edge: int = Field(gt=0, le=8192)


def dimensions(w, h, edge):
    if w * h > 16_777_216:
        raise ValueError("原图最多支持 1677 万像素")
    longest = max(w, h)
    if not longest < edge <= min(8192, longest * 4):
        raise ValueError("长边需大于原图，最多放大 4 倍且不超过 8192 像素")
    return [max(1, (side * edge + longest // 2) // longest) for side in (w, h)]


def parameters(image, target):
    w, h = dimensions(image.width, image.height, target.long_edge)
    if not WEIGHTS.is_file():
        raise ValueError("找不到 RealESRGAN_x4plus.pth，请检查 AIDRAW_UPSCALE_MODEL")
    if not PYTHON.is_file():
        raise ValueError("请检查 AIDRAW_UPSCALE_PYTHON")
    return {
        "kind": "upscale",
        "references": [image.id],
        "size": [w, h],
        "limit": 1,
        "keywords": f"高清放大 · 原图 #{image.id} → {w} × {h}",
    }


def upscale(params, stop, notify):
    started = time.monotonic()
    with engine.connect() as c:
        image = get(c, images, params["references"][0])
        source = safe(image.path)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT / f"HD_{image.id}_{uuid4().hex}.png"
    temp = output.with_suffix(".part")
    notify("正在加载 Real-ESRGAN x4plus")
    cmd = [
        PYTHON,
        "-I",
        "-X",
        "utf8",
        Path(__file__).with_name("super_resolution.py"),
        source,
        temp,
        WEIGHTS,
        *map(str, params["size"]),
    ]
    try:
        with subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            last, error = 0, ""
            try:
                for line in proc.stdout:
                    if stop.is_set():
                        return
                    line = line.strip()
                    if line.isdecimal():
                        progress = int(line)
                        if progress >= last + 5 or progress == 100:
                            notify(
                                f"高清放大 · {progress}%"
                                if progress < 100
                                else "正在保存高清图片"
                            )
                            last = progress
                    elif line:
                        error = line
                if stop.is_set():
                    return
                if proc.wait():
                    if "out of memory" in error.lower():
                        error = "显存不足，请释放显存后重试"
                    raise RuntimeError(
                        "高清放大失败 · " + (error or "请检查 GPU 和放大环境")
                    )
            finally:
                if proc.poll() is None:
                    proc.kill()
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    info = {
        "keywords": params["keywords"],
        "prompt": "",
        "seed": "",
        "prompt_id": output.stem,
    }
    return (
        output,
        params,
        info,
        [image.filename],
        int((time.monotonic() - started) * 1000),
    )
