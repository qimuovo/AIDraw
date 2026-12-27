"""Content-addressed private input copies for reproducible jobs."""
import hashlib
import re
from pathlib import Path

from ..config import ROOT

PRIVATE = ROOT / ".aidraw"
ASSETS = PRIVATE / "assets"


def store(data):
    digest = hashlib.sha256(data).hexdigest()
    ASSETS.mkdir(parents=True, exist_ok=True)
    target = ASSETS / digest
    if not target.exists():
        temp = target.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(target)
    return target


def snapshot(paths):
    return tuple(store(p.read_bytes()) for p in paths)


def resolve(digest):
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("历史素材编号无效。")
    path = ASSETS / digest
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("复刻素材已被删除或修改，请检查 .aidraw/assets。")
    return path


def save_json(path: Path, data):
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)
