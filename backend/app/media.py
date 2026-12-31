import io
import uuid

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from sqlalchemy import func, or_, select

from . import worker
from .services.upscale import Target, parameters
from .config import THUMB, UPLOAD
from .database import engine, gens, get, images, refs, tasks
from .storage.library import register, safe

router = APIRouter()


def image(c, id):
    row = get(c, images, id)
    if not row:
        raise HTTPException(404, "图片不存在")
    return row


@router.get("/history")
def history(
    page: int = 1,
    q: str = "",
    kind: str = "",
    favorite: bool = False,
    old: bool = False,
):
    stmt = select(
        images.c.id,
        images.c.filename,
        images.c.width,
        images.c.height,
        images.c.created_at,
        images.c.favorite,
        images.c.source,
        gens.c.kind,
        gens.c.keywords,
    ).outerjoin(gens)
    if kind == "uploaded":
        stmt = stmt.where(images.c.source == "uploaded")
    else:
        stmt = stmt.where(images.c.source != "uploaded")
        if kind:
            stmt = stmt.where(gens.c.kind == kind)
    if favorite:
        stmt = stmt.where(images.c.favorite)
    if q:
        stmt = stmt.where(
            or_(
                gens.c.prompt.contains(q),
                gens.c.keywords.contains(q),
                images.c.filename.contains(q),
            )
        )
    with engine.connect() as c:
        total = c.scalar(select(func.count()).select_from(stmt.subquery()))
        order = images.c.created_at
        rows = c.execute(
            stmt.order_by(order if old else order.desc(), images.c.id.desc())
            .limit(36)
            .offset(max(0, page - 1) * 36)
        )
        return dict(total=total, items=[dict(r) for r in rows.mappings()])


@router.get("/history/{id}")
def detail(id: int):
    with engine.connect() as c:
        data = dict(image(c, id))
        data.pop("path")
        g = c.execute(gens.select().where(gens.c.image_id == id)).mappings().first()
        if g:
            params = g.parameters
            params["references"] = list(
                c.scalars(
                    select(refs.c.image_id)
                    .where(refs.c.generation_id == g.id)
                    .order_by(refs.c.position)
                )
            )
            if g.kind == "upscale":
                data["upscale"] = dict(
                    source_id=params["references"][0], duration_ms=g.duration_ms
                )
            else:
                data["generation"] = dict(g, parameters=params)
        return data


@router.post("/images/{id}/upscale")
def enlarge(id: int, target: Target):
    with engine.connect() as c:
        params = parameters(image(c, id), target)
    return {"id": worker.enqueue(params)}


@router.post("/uploads")
def upload(file: UploadFile):
    buf = file.file.read(32 * 1024**2 + 1)
    if len(buf) > 32 * 1024**2:
        raise HTTPException(413, "上传文件限 32 MB")
    p = UPLOAD / (uuid.uuid4().hex + ".png")
    try:
        with Image.open(io.BytesIO(buf)) as im:
            if im.width * im.height > 36000000:
                raise ValueError()
            ImageOps.exif_transpose(im).convert("RGBA").save(p)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "无法读取图片或像素过大")
    with engine.begin() as c:
        key = register(c, p, "uploaded", file.filename)
    worker.changed()
    return {"id": key}


@router.get("/images/{id}")
def serve(id: int, thumb: bool = False, download: bool = False):
    with engine.connect() as c:
        r = image(c, id)
    path = safe(r.path)
    if thumb:
        target = THUMB / f"{id}.webp"
        if not target.exists():
            with Image.open(path) as im:
                im.thumbnail((540, 540))
                tmp = THUMB / (uuid.uuid4().hex + ".webp")
                im.save(tmp, quality=84)
                tmp.replace(target)
        return FileResponse(target, headers={"Cache-Control": "private,max-age=3600"})
    return FileResponse(
        path, media_type=r.mime, filename=path.name if download else None
    )


@router.post("/images/{id}/favorite")
def star(id: int):
    with engine.begin() as c:
        r = image(c, id)
        c.execute(
            images.update().where(images.c.id == id).values(favorite=not r.favorite)
        )
    worker.changed()
    return not r.favorite


@router.delete("/images/{id}")
def remove(id: int):
    with worker.lock, engine.begin() as c:
        r = image(c, id)
        for p in c.scalars(
            select(tasks.c.parameters).where(
                tasks.c.status.in_(["queued", "running", "stopping"])
            )
        ):
            if id in p["references"]:
                raise HTTPException(409, "有任务正在使用这张图")
        c.execute(images.delete().where(images.c.id == id))
        (THUMB / f"{id}.webp").unlink(missing_ok=True)
        try:
            path = safe(r.path)
        except ValueError:
            path = None
        if path:
            path.unlink()
    worker.changed()
    return True
