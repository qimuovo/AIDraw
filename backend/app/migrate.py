"""One-time legacy import. Never re-import hard-deleted records on restart."""

import json
import re
import shutil
from pathlib import Path

from sqlalchemy import select

from .config import DATA, OUTPUT, ROOT, UPLOAD
from .database import categories, engine, insert, loras, options, settings, templates
from .services.creative import EXAMPLES, OPTIONS
from .storage.library import record, register

FILES = {
    "Chinese_Beauty_KR2_onetrainer.safetensors": "Chinese Beauty",
    "krea2-hairp-krea-2-base-epoch-10.safetensors": "Krea2 HairP",
    "OEDBD_KR2_e14_onetrainer.safetensors": "OEDBD",
    "yxtslit_krea2_v4_s2000.safetensors": "YXTSLIT",
}


def legacy(name, default):
    path = ROOT / ".aidraw" / f"{name}.json"
    return (
        json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default
    )


def seed(c):
    saved = legacy("loras", [])
    known = {l["name"]: l for l in saved if l["name"] in FILES}
    for i, f in enumerate(dict.fromkeys([*known, *FILES])):
        l = known.get(f, {})
        insert(
            c,
            loras,
            name=FILES[f],
            filename=f,
            weight=l.get("weight", 1),
            enabled=l.get("enabled", False),
            triggers=l.get("triggers", ""),
            description="",
            position=i,
        )
    for name, body in legacy("templates", EXAMPLES).items():
        insert(c, templates, name=name, body=body)
    deck = legacy("deck", {})
    for name, default in OPTIONS.items():
        mode, words = deck.get(name, ("关闭", default))
        k = insert(c, categories, name=name, mode=mode)
        for word in re.split("[、，,]", words):
            if word.strip():
                insert(c, options, category_id=k, word=word.strip())


def reference(c, name, key):
    if key and re.fullmatch("[a-f0-9]{64}", key):
        old = ROOT / ".aidraw/assets" / key
        if old.is_file():
            target = UPLOAD / (key + ".png")
            shutil.copyfile(old, target)
            return register(c, target, "uploaded", name)
    path = OUTPUT / Path(name).name
    return register(c, path, "generated") if path.is_file() else None


def import_row(c, r):
    im = r["image"]
    path = OUTPUT.parent / im.get("subfolder", "") / im["filename"]
    key = register(c, path, "generated", time=r["time"])
    names = r.get("reference_names") or (
        [r["reference_name"]] if r.get("reference_name") else []
    )
    assets = r.get("assets", [])
    ids = [
        reference(c, n, assets[i] if i < len(assets) else "")
        for i, n in enumerate(names)
    ]
    layers = [
        dict(l, filename=l["name"], name=FILES.get(l["name"], l["name"]))
        for l in r.get("loras", [])
    ]
    edit = bool(ids or r.get("pose"))
    params = dict(
        kind="edit" if edit else "text",
        keywords=r["keywords"],
        mode=r.get("mode", "raw"),
        rewrite_request=r.get("rewrite_request", ""),
        size=r.get("requested_size", [r["width"], r["height"]]),
        references=ids,
        pose=r.get("pose"),
        loras=layers,
        cards=r.get("cards", {}),
        model="Qwen Omni" if edit else "WinPic 1.6",
    )
    record(c, key, params, r, names=names)
    return ids.count(None)


def migrate():
    report = dict(imported=0, missing_refs=0, skipped=[])
    with engine.begin() as c:
        if c.scalar(select(settings.c.id).where(settings.c.name == "legacy_import")):
            return
        seed(c)
        history = ROOT / "history.jsonl"
        if history.exists():
            for i, line in enumerate(
                history.read_text(encoding="utf-8-sig").splitlines(), 1
            ):
                try:
                    with c.begin_nested():
                        report["missing_refs"] += import_row(c, json.loads(line))
                    report["imported"] += 1
                except Exception as e:
                    report["skipped"].append([i, type(e).__name__])
            for path in OUTPUT.rglob("*.png"):
                try:
                    register(c, path, "imported")
                except (OSError, ValueError):
                    pass
        insert(c, settings, name="legacy_import", value=report)
    (DATA / "migration.json").write_text(json.dumps(report), encoding="utf8")
    print(report)
