from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    MetaData,
    Table,
    create_engine,
    event,
)
from sqlalchemy import Column as C
from sqlalchemy import Integer as I
from sqlalchemy import Text as T

from .config import DATA

engine = create_engine(
    "sqlite:///" + (DATA / "aidraw.db").as_posix(), connect_args={"timeout": 20}
)


@event.listens_for(engine, "connect")
def setup(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")


meta = MetaData()


def now():
    return datetime.now().isoformat()


def table(name, *cols):
    return Table(
        name,
        meta,
        C("id", I, primary_key=True),
        *cols,
        C("created_at", T, default=now),
        sqlite_autoincrement=True,
    )


images = table(
    "images",
    C("path", T, unique=True),
    C("filename", T),
    C("source", T, index=True),
    C("width", I),
    C("height", I),
    C("size", I),
    C("mime", T),
    C("sha256", T, index=True),
    C("favorite", Boolean, default=False),
)
tasks = table(
    "generation_tasks",
    C("parameters", JSON),
    C("status", T, index=True),
    C("completed", I, default=0),
    C("failed", I, default=0),
    C("message", T, default=""),
    C("started_at", T),
    C("finished_at", T),
)
gens = table(
    "generations",
    C("image_id", ForeignKey("images.id", ondelete="CASCADE"), unique=True),
    C("task_id", ForeignKey("generation_tasks.id", ondelete="SET NULL")),
    C("kind", T, index=True),
    C("prompt", T),
    C("keywords", T),
    C("base_prompt", T),
    C("seed", T),
    C("parameters", JSON),
    C("prompt_id", T, unique=True),
    C("duration_ms", I),
)
refs = table(
    "generation_references",
    C("generation_id", ForeignKey("generations.id", ondelete="CASCADE"), index=True),
    C("image_id", ForeignKey("images.id", ondelete="SET NULL"), index=True),
    C("position", I),
    C("name", T),
)
loras = table(
    "loras",
    C("name", T),
    C("filename", T, unique=True),
    C("weight", Float),
    C("enabled", Boolean),
    C("triggers", T),
    C("description", T),
    C("position", I),
)
snapshots = table(
    "generation_loras",
    C("generation_id", ForeignKey("generations.id", ondelete="CASCADE"), index=True),
    C("position", I),
    C("config", JSON),
)
templates = table("prompt_templates", C("name", T, unique=True), C("body", T))
categories = table("random_categories", C("name", T, unique=True), C("mode", T))
options = table(
    "random_options",
    C(
        "category_id",
        ForeignKey("random_categories.id", ondelete="CASCADE"),
        index=True,
    ),
    C("word", T),
)
poses = table("poses", C("name", T, unique=True), C("pose", JSON))
settings = table("settings", C("name", T, unique=True), C("value", JSON))


def insert(c, t, **values):
    return c.execute(t.insert().values(**values)).inserted_primary_key[0]


def get(c, t, id):
    return c.execute(t.select().where(t.c.id == id)).mappings().first()
