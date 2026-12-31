import io
from threading import Event
from uuid import uuid4

import pytest
from PIL import Image
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    import os

    root = tmp_path_factory.mktemp("test")
    os.environ["AIDRAW_DATA"] = str(root / "db")
    os.environ["AIDRAW_OUTPUT"] = str(root / "out")
    from app import migrate

    migrate.ROOT = root
    from app.main import app

    with TestClient(app, base_url="http://testserver/api/v1/") as c:
        yield c
    from app.database import engine

    engine.dispose()


def test_catalog(client):
    data = client.get("library").json()
    assert len(data["loras"]) == 4
    assert len(data["presets"]) == 6
    for kind, record in [
        (
            "loras",
            dict(name="test", filename="new.safetensors", weight=0.5, triggers="blue"),
        ),
        ("categories", dict(name="test", words=["blue", "pink"])),
        ("templates", dict(name="test", body="{name}")),
    ]:
        id = client.put("library/" + kind + "/0", json=record).json()["id"]
        url = f"library/{kind}/{id}"
        assert client.put(url, json=dict(record, name="updated")).is_success
        assert client.delete(url).is_success
        assert not any(row["id"] == id for row in client.get("library").json()[kind])


def test_upload_delete(client):
    from app.config import UPLOAD, THUMB

    buf = io.BytesIO()
    Image.new("RGB", (120, 130), "red").save(buf, "PNG")
    id = client.post("uploads", files={"file": ("test.png", buf.getvalue())}).json()[
        "id"
    ]
    url = "images/" + str(id)
    assert client.get(url + "?thumb=true").is_success
    assert client.post(url + "/favorite").json()
    assert client.delete(url).is_success
    assert client.get(url).status_code == 404
    assert not list(UPLOAD.iterdir()) and not list(THUMB.iterdir())


def test_queue(client, monkeypatch):
    from app import worker
    from app.config import OUTPUT

    entered, go = Event(), Event()
    order = []

    def fake(job, index, stop, notify, cache):
        entered.set()
        go.wait(3)
        order.append(job.keywords)
        p = OUTPUT / (uuid4().hex + ".png")
        p.parent.mkdir(exist_ok=True)
        Image.new("RGB", (128, 128), "blue").save(p)
        return (
            p,
            job.model_dump(mode="json"),
            dict(
                keywords=job.keywords, prompt="blue", seed=2**64 - 1, prompt_id=p.stem
            ),
            [],
            1,
        )

    monkeypatch.setattr(worker, "render", fake)
    job = dict(kind="text", size=[128, 128], keywords="one", limit=2)
    client.post("tasks", json=job).raise_for_status()
    assert entered.wait(3)
    client.post("tasks", json=dict(job, keywords="two", limit=1)).raise_for_status()
    id = client.post("tasks", json=job).json()["id"]
    client.post(f"tasks/{id}/cancel").raise_for_status()
    go.set()
    worker.pending.join()
    assert order == ["one", "two", "one"]
    data = client.get("history").json()
    assert data["total"] == 3
    id = data["items"][0]["id"]
    assert client.get(f"history/{id}").json()["generation"]["seed"] == str(2**64 - 1)
    assert client.delete(f"images/{id}").is_success
    assert len(list(OUTPUT.iterdir())) == 2


def test_invalid(client):
    assert (
        client.post("tasks", json=dict(kind="edit", keywords="blue")).status_code == 422
    )
    assert (
        client.put(
            "library/loras/0", json=dict(name="bad", filename="../a")
        ).status_code
        == 422
    )


def test_graph(client):
    from app.services.workflows import text_graph, edit_graph
    from app.services.loras import Lora, with_triggers

    layers = [
        Lora("a", 0.4, True, "blue"),
        Lora("b", 0),
        Lora("c", 1, True, "blue, green"),
    ]
    assert with_triggers("blue", layers) == "green, blue"
    graph, _ = text_graph("test", 1, (512, 512), layers)
    assert graph["7"]["inputs"]["model"] == ["11", 0]
    assert graph["11"]["inputs"]["model"] == ["10", 0]
    assert edit_graph("test", 1, None, ["a", "b"])[0]["5"]["inputs"][
        "images.image_2"
    ] == ["18", 0]


def test_upscale(client, monkeypatch):
    from pathlib import Path
    from app.services import upscale
    from app import worker
    from app.config import OUTPUT

    assert upscale.dimensions(1440, 2560, 3840) == [2160, 3840]
    with pytest.raises(ValueError):
        upscale.dimensions(100, 100, 401)
    buf = io.BytesIO()
    Image.new("RGB", (120, 80), "blue").save(buf, "PNG")
    original = client.post(
        "uploads", files={"file": ("test.png", buf.getvalue())}
    ).json()["id"]
    url = f"images/{original}"
    monkeypatch.setattr(upscale, "WEIGHTS", Path(__file__))
    monkeypatch.setattr(upscale, "PYTHON", upscale.WEIGHTS)

    def fake(params, stop, notify):
        path = OUTPUT / (uuid4().hex + ".png")
        path.parent.mkdir(exist_ok=True)
        Image.new("RGB", params["size"]).save(path)
        return (
            path,
            params,
            dict(keywords=params["keywords"], prompt="", seed="", prompt_id=path.stem),
            [],
            1,
        )

    monkeypatch.setattr(worker, "upscale", fake)
    assert client.post(url + "/upscale", json={"long_edge": 100}).status_code == 422
    task = client.post(url + "/upscale", json={"long_edge": 240}).json()["id"]
    worker.pending.join()
    row = next(r for r in client.get("tasks").json() if r["id"] == task)
    assert row["status"] == "done"
    item = client.get("history?kind=upscale").json()["items"][0]
    assert item["id"] == row["result_id"] and item["height"] == 160
    detail = "history/" + str(item["id"])
    assert client.get(detail).json()["upscale"]["source_id"] == original
    assert client.get(url).content
    client.delete(url).raise_for_status()
    assert client.get(detail).json()["upscale"]["source_id"] is None
    assert client.get("images/" + str(item["id"])).is_success
