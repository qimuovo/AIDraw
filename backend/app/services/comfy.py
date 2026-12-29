import io
import time
import uuid

from PIL import Image, ImageOps

from ..config import COMFY
from .http_client import request


def upload_reference(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        return upload_image(image)


def upload_image(image):
    png = io.BytesIO()
    image.convert(
        "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
    ).save(png, "PNG")
    boundary = uuid.uuid4().hex
    basename = f"aidraw-reference-{boundary}.png"
    header = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="type"\r\n\r\ntemp\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{basename}"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    uploaded = request(
        COMFY,
        "/upload/image",
        timeout=60,
        multipart=(
            header + png.getvalue() + f"\r\n--{boundary}--\r\n".encode(),
            f"multipart/form-data; boundary={boundary}",
        ),
    )
    relative = "/".join(filter(None, (uploaded["subfolder"], uploaded["name"])))
    return f"{relative} [{uploaded['type']}]"


def wait_for_image(job, output_node):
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
                    raise RuntimeError(
                        f"{detail['node_type']}：{detail['exception_message']}"
                    )
            raise RuntimeError(f"ComfyUI 任务未成功：{status['status_str']}")
        images = item.get("outputs", {}).get(output_node, {}).get("images", [])
        if not images:
            raise RuntimeError("ComfyUI 任务结束，但保存节点没有返回图片。")
        return images[0]
    raise RuntimeError(f"等待出图超过 30 分钟，请在 ComfyUI 查看任务 {job}。")
