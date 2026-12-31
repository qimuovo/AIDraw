import asyncio
import io
import socket
from contextlib import asynccontextmanager

import qrcode
from alembic import command
from alembic.config import Config
from fastapi import APIRouter, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from . import catalog, media, worker
from .config import COMFY, OLLAMA, ROOT
from .database import engine, tasks, gens
from .migrate import migrate
from .schemas import Job
from .services.http_client import request


def address():
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip.startswith(("192.168.", "10.")):
                return "http://" + ip + ":8000"
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            return "http://" + s.getsockname()[0] + ":8000"
    except OSError:
        return "http://localhost:8000"


@asynccontextmanager
async def lifespan(app):
    cfg = Config(str(ROOT / "backend/alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
    command.upgrade(cfg, "head")
    migrate()
    worker.start()
    print("AIDraw  http://localhost:8000   " + address(), flush=True)
    yield


app = FastAPI(lifespan=lifespan)
api = APIRouter(prefix="/api/v1")
api.include_router(media.router)
api.include_router(catalog.router)


@app.exception_handler(ValueError)
def invalid(req, err):
    return JSONResponse({"detail": str(err)[:240]}, 422)


@app.exception_handler(IntegrityError)
def duplicate(req, err):
    return JSONResponse({"detail": "名称或文件名重复"}, 409)


@app.middleware("http")
async def origin(req: Request, call_next):
    if (
        req.method not in ("GET", "HEAD")
        and req.headers.get("sec-fetch-site") == "cross-site"
    ):
        return Response(status_code=403)
    return await call_next(req)


@api.get("/tasks")
def listing():
    with engine.connect() as c:
        return [
            dict(
                id=r.id,
                status=r.status,
                result_id=r.result_id,
                upscale_source=r.parameters["references"][0]
                if r.parameters["kind"] == "upscale"
                else None,
                keywords=r.parameters["keywords"],
                limit=r.parameters["limit"],
                completed=r.completed,
                message=r.message,
                prompt=worker.live.get(r.id, ""),
                created_at=r.created_at,
            )
            for r in c.execute(
                tasks.select()
                .outerjoin(
                    gens, (gens.c.task_id == tasks.c.id) & (gens.c.kind == "upscale")
                )
                .add_columns(gens.c.image_id.label("result_id"))
                .order_by(
                    tasks.c.finished_at.is_not(None),
                    tasks.c.status == "queued",
                    tasks.c.id.desc(),
                )
                .limit(200)
            ).mappings()
        ]


@api.post("/tasks")
def submit(job: Job):
    return {"id": worker.enqueue(job.model_dump(mode="json"))}


@api.post("/tasks/{id}/{action}")
def action(id: int, action: str):
    return worker.action(id, action)


@api.get("/status")
def status():
    def check(host, path):
        try:
            request(host, path, timeout=1)
            return True
        except Exception:
            return False

    return dict(
        comfy=check(COMFY, "/queue"),
        ollama=check(OLLAMA, "/api/tags"),
        address=address(),
    )


@api.get("/qr")
def qr():
    buf = io.BytesIO()
    qrcode.make(address()).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@api.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    try:
        last = -1
        while True:
            if last != worker.revision:
                last = worker.revision
                await socket.send_json({"revision": last})
            try:
                await asyncio.wait_for(socket.receive_text(), timeout=0.5)
            except TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        pass


app.include_router(api)
dist = ROOT / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True))
