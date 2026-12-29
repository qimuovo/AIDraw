import hashlib
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from ..config import OUTPUT, UPLOAD
from ..database import gens, images, insert, now, refs, snapshots


def safe(path):
    p = Path(path).resolve()
    if not any(p.is_relative_to(root) for root in (OUTPUT, UPLOAD)) or not p.is_file():
        raise ValueError("图片文件不存在")
    return p


def register(c, path, source, name=None, time=None):
    p = safe(path)
    known = c.scalar(select(images.c.id).where(images.c.path == str(p)))
    if known:
        return known
    with Image.open(p) as im:
        w, h = im.size
        mime = Image.MIME.get(im.format, "image/png")
    with p.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return insert(
        c,
        images,
        path=str(p),
        filename=name or p.name,
        source=source,
        width=w,
        height=h,
        mime=mime,
        size=p.stat().st_size,
        sha256=digest,
        created_at=time or now(),
    )


def record(c, image_id, params, info, task_id=None, duration=None, names=()):
    gid = insert(
        c,
        gens,
        image_id=image_id,
        task_id=task_id,
        kind=params["kind"],
        parameters=params,
        keywords=info["keywords"],
        prompt=info["prompt"],
        base_prompt=info.get("base_prompt") or info["prompt"],
        seed=str(info["seed"]),
        prompt_id=info["prompt_id"],
        duration_ms=duration,
        created_at=info.get("time") or now(),
    )
    for i, r in enumerate(params.get("references", [])):
        insert(
            c,
            refs,
            generation_id=gid,
            image_id=r,
            position=i,
            name=names[i] if i < len(names) else "",
        )
    for i, l in enumerate(params.get("loras", [])):
        insert(c, snapshots, generation_id=gid, position=i, config=l)
    return gid
