from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from .database import categories, engine, get, insert, loras, options, poses, templates
from .pose import BONES, COLORS, PRESETS
from .schemas import Layer, Skeleton
from .worker import changed

router = APIRouter()
tables = {
    "templates": templates,
    "loras": loras,
    "categories": categories,
    "poses": poses,
}


class Entry(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    body: str = ""
    mode: str = "关闭"
    words: list[str] = []
    pose: Skeleton | None = None


@router.get("/library")
def library():
    data = dict(presets=PRESETS, bones=BONES, colors=COLORS)
    with engine.connect() as c:
        for k, t in tables.items():
            data[k] = [
                dict(r)
                for r in c.execute(
                    t.select().order_by(
                        t.c.position if k == "loras" else t.c.id, t.c.id
                    )
                ).mappings()
            ]
        for row in data["categories"]:
            row["words"] = list(
                c.scalars(
                    select(options.c.word)
                    .where(options.c.category_id == row["id"])
                    .order_by(options.c.id)
                )
            )
    return data


@router.put("/library/{kind}/{id}")
def save(kind: str, id: int, body: dict):
    if kind not in tables:
        raise HTTPException(404)
    t = tables[kind]
    if kind == "loras":
        values = Layer.model_validate(body).model_dump()
    else:
        e = Entry.model_validate(body)
        values = {"name": e.name}
        if kind == "templates" and e.body.strip():
            values["body"] = e.body
        elif kind == "poses" and e.pose:
            values["pose"] = e.pose.model_dump()
        elif kind == "categories" and e.words:
            values["mode"] = e.mode
        else:
            raise ValueError("内容不能为空")
    with engine.begin() as c:
        if id:
            if not get(c, t, id):
                raise HTTPException(404)
            c.execute(t.update().where(t.c.id == id).values(**values))
        else:
            id = insert(c, t, **values)
        if kind == "categories":
            c.execute(options.delete().where(options.c.category_id == id))
            for word in dict.fromkeys(e.words):
                insert(c, options, category_id=id, word=word)
    changed()
    return {"id": id}


@router.delete("/library/{kind}/{id}")
def remove(kind: str, id: int):
    if kind not in tables:
        raise HTTPException(404)
    t = tables[kind]
    with engine.begin() as c:
        c.execute(t.delete().where(t.c.id == id))
    changed()
    return True
