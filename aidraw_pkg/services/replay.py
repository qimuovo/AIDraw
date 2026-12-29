from pathlib import Path

from ..config import OUTPUT
from ..pose import Pose
from ..storage.assets import resolve
from .generation import Generation
from .loras import decode


def restore(row, same_seed, locate):
    if not row:
        raise ValueError("请先选中一条历史记录。")
    names = row.get("reference_names") or []
    if not names and row.get("reference_name"):
        names = [row["reference_name"]]
    paths = tuple(resolve(key) for key in row.get("assets", ()))
    if names and not paths:
        # Older records kept only basenames. Let the user identify missing originals.
        paths = tuple(find_legacy(name, locate) for name in names)
    if len(names) != len(paths):
        raise ValueError("这条记录的参考图信息不完整。")
    pose_data = row.get("pose")
    pose = Pose(pose_data["name"], tuple(map(tuple, pose_data["points"]))) if pose_data else None
    dims = row.get("requested_size", (row.get("width"), row.get("height")))
    if dims is not None and (len(dims) != 2 or not all(isinstance(x, int) and x > 0 for x in dims)):
        raise ValueError("历史记录缺少有效尺寸。")
    if same_seed and not isinstance(row.get("seed"), int):
        raise ValueError("历史记录缺少种子。")
    return Generation(row.get("keywords") or row["prompt"], tuple(dims) if dims else None,
                      1, "raw", references=paths, pose=pose,
                      final_prompt=row["prompt"], seed=row.get("seed") if same_seed else None,
                      names=tuple(names), base_prompt=row.get("base_prompt"),
                      loras=decode(row.get("loras", ())) if not paths and not pose else ())


def find_legacy(name, locate):
    candidate = OUTPUT / Path(name).name
    if candidate.is_file():
        return candidate
    path = locate(name)
    if not path:
        raise ValueError("旧记录没有参考图副本，已取消操作。")
    return Path(path)
