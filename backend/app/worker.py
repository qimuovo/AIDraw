import queue
import threading

from fastapi import HTTPException

from .database import engine, get, images, insert, now, tasks
from .schemas import Job
from .services.render import render
from .services.upscale import upscale
from .storage.library import record, register

lock = threading.RLock()
pending = queue.Queue()
stops = {}
live = {}
revision = 0


def changed():
    global revision
    revision += 1


def update(id, **fields):
    with engine.begin() as c:
        c.execute(tasks.update().where(tasks.c.id == id).values(**fields))
    changed()


def validate(c, params):
    for k in params["references"]:
        if not get(c, images, k):
            raise HTTPException(409, "参考图已删除")


def enqueue(p):
    with lock:
        with engine.begin() as c:
            validate(c, p)
            id = insert(c, tasks, parameters=p, status="queued")
        stops[id] = threading.Event()
        pending.put(id)
        changed()
        return id


def action(id, op):
    with lock, engine.connect() as c:
        row = get(c, tasks, id)
        if not row:
            raise HTTPException(404, "任务不存在")
        if op == "cancel" and id in stops:
            stops[id].set()
            if row.status == "queued":
                stops.pop(id)
                update(id, status="cancelled", finished_at=now())
            else:
                update(id, status="stopping", message="当前请求完成后停止")
        elif op == "resume" and row.status in ("failed", "interrupted", "cancelled"):
            validate(c, row.parameters)
            update(id, status="queued", finished_at=None, message="")
            stops[id] = threading.Event()
            pending.put(id)
        else:
            raise HTTPException(409, "任务状态已改变")
        return {"id": id}


def run():
    cache = {}
    while True:
        id = pending.get()
        try:
            with lock, engine.connect() as c:
                row = get(c, tasks, id)
                if id not in stops or row.status != "queued":
                    cache.pop(id, None)
                    continue
                stop = stops[id]
                update(
                    id,
                    status="running",
                    started_at=row.started_at or now(),
                    message="准备中",
                )
            params = row.parameters
            hd = params["kind"] == "upscale"

            def notify(message, prompt="", id=id, stop=stop):
                live[id] = prompt
                if not stop.is_set():
                    update(id, message=message)

            result = (
                upscale(params, stop, notify)
                if hd
                else render(
                    Job.model_validate(params),
                    row.completed,
                    stop,
                    notify,
                    cache.setdefault(id, {}),
                )
            )
            with lock:
                count = row.completed
                if result:
                    path, params, info, names, elapsed = result
                    with engine.begin() as c:
                        key = register(c, path, "upscaled" if hd else "generated")
                        record(c, key, params, info, id, elapsed, names)
                        count += 1
                        c.execute(
                            tasks.update()
                            .where(tasks.c.id == id)
                            .values(completed=count)
                        )
                if params["limit"] and count >= params["limit"]:
                    state = "done"
                elif stop.is_set():
                    state = "cancelled"
                else:
                    state = "queued"
                update(
                    id,
                    status=state,
                    message="",
                    finished_at=None if state == "queued" else now(),
                )
                if state == "queued":
                    pending.put(id)
                else:
                    stops.pop(id, None)
        except Exception as e:
            with lock:
                stops.pop(id, None)
                update(
                    id,
                    status="failed",
                    failed=tasks.c.failed + 1,
                    message=str(e)[:420],
                    finished_at=now(),
                )
        finally:
            if id not in stops:
                cache.pop(id, None)
                live.pop(id, None)
            pending.task_done()


def start():
    with engine.begin() as c:
        c.execute(
            tasks.update()
            .where(tasks.c.status.in_(["queued", "running", "stopping"]))
            .values(status="interrupted", finished_at=now())
        )
    threading.Thread(target=run, daemon=True).start()
