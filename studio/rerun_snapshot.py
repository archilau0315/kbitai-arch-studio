"""重跑前的成果快照：动手重跑之前，先把这一步现有的成果文件整份复制一份，随时能还原。

原则：
- 只备份这一步会重新生成的文件（取自技能声明的 outputs），不碰用户覆盖区；
- 每次最多留 5 份，旧的自动清理，不占地方；
- 还原就是把这些文件按原路径覆盖回去，不需要重新跑模型。
"""
from __future__ import annotations

import json
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path

from . import projects, skills
from .store import now_text

_LOCK = threading.RLock()
SNAP_REL = "studio/rerun_snapshots"
META_NAME = "meta.json"
FILES_DIR = "files"
MAX_PER_STEP = 5
SNAP_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-zA-Z_\-]+$")


def _root(project_id: str) -> Path:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    return root


def _patterns(step_id: str) -> list[str]:
    info = skills.skill_info(step_id)
    if not info:
        raise ValueError("没有这个步骤")
    return [str(p) for p in (info.get("outputs") or [])]


def _files(root: Path, step_id: str) -> list[str]:
    """这一步当前真实存在的成果文件（相对项目根目录）。"""
    out: list[str] = []
    for pat in _patterns(step_id):
        for path in root.glob(pat):
            if path.is_file():
                out.append(path.relative_to(root).as_posix())
    return sorted(set(out))


def plan(project_id: str, step_id: str) -> dict:
    """只读：看重跑前会备份哪几个文件，不动任何东西。"""
    root = _root(project_id)
    files = _files(root, step_id)
    return {"step_id": step_id, "count": len(files), "files": files[:8]}


def _meta_of(folder: Path) -> dict:
    path = folder / META_NAME
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


def _brief(folder: Path) -> dict:
    meta = _meta_of(folder)
    files = meta.get("files") or []
    return {
        "id": folder.name,
        "step_id": meta.get("step_id", ""),
        "step_name": meta.get("step_name", ""),
        "created_at": meta.get("created_at", ""),
        "count": len(files),
        "size": int(meta.get("size") or 0),
        "names": [str(f.get("rel") or "") for f in files][:5],
    }


def list_snapshots(project_id: str, step_id: str = "") -> list[dict]:
    folder = _root(project_id) / SNAP_REL
    if not folder.exists():
        return []
    items = []
    for path in folder.iterdir():
        if not path.is_dir() or not SNAP_RE.match(path.name):
            continue
        info = _brief(path)
        if step_id and info["step_id"] != step_id:
            continue
        items.append(info)
    items.sort(key=lambda x: x["id"], reverse=True)
    return items


def _prune(folder: Path, step_id: str) -> None:
    # 同一秒内多次备份会带 -2、-3 后缀，所以按“-步骤名 或 -步骤名-序号”来认
    tail = re.compile(r"-" + re.escape(step_id) + r"(-\d+)?$")
    keep = [p for p in folder.iterdir() if p.is_dir() and tail.search(p.name)]
    keep.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for old in keep[MAX_PER_STEP:]:
        shutil.rmtree(old, ignore_errors=True)


def capture(project_id: str, step_id: str) -> dict | None:
    """重跑前调用：把这一步现有成果复制成一份快照；没有成果可备份时返回 None。"""
    root = _root(project_id)
    files = _files(root, step_id)
    if not files:
        return None
    folder = root / SNAP_REL
    with _LOCK:
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = folder / f"{stamp}-{step_id}"
        n = 2
        while target.exists():
            target = folder / f"{stamp}-{step_id}-{n}"
            n += 1
        (target / FILES_DIR).mkdir(parents=True, exist_ok=True)
        saved = []
        total = 0
        for rel in files:
            src = root / rel
            dst = target / FILES_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            size = dst.stat().st_size
            total += size
            saved.append({"rel": rel, "size": size})
        info = skills.skill_info(step_id) or {}
        (target / META_NAME).write_text(json.dumps({
            "step_id": step_id,
            "step_name": str(info.get("name") or step_id),
            "created_at": now_text(),
            "size": total,
            "files": saved,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        _prune(folder, step_id)
        return _brief(target)


def capture_many(project_id: str, step_ids: list[str]) -> list[dict]:
    """多步一起重跑时，逐个备份有成果的步骤。"""
    out = []
    for sid in step_ids:
        try:
            info = capture(project_id, sid)
        except Exception:  # noqa: BLE001
            continue
        if info:
            out.append(info)
    return out


def restore(project_id: str, snap_id: str) -> dict:
    """把某份快照按原路径覆盖回去（只动快照里记录的文件）。"""
    snap_id = (snap_id or "").strip()
    if not SNAP_RE.match(snap_id):
        raise ValueError("快照编号不正确")
    root = _root(project_id)
    folder = root / SNAP_REL / snap_id
    if not folder.exists():
        raise FileNotFoundError("快照不存在，可能已被清理")
    meta = _meta_of(folder)
    restored = 0
    with _LOCK:
        for item in meta.get("files") or []:
            rel = str(item.get("rel") or "")
            src = folder / FILES_DIR / rel
            if not rel or not src.exists():
                continue
            dst = (root / rel).resolve()
            try:
                dst.relative_to(root.resolve())
            except ValueError:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored += 1
    return {
        "id": snap_id,
        "step_id": meta.get("step_id", ""),
        "step_name": meta.get("step_name", ""),
        "created_at": meta.get("created_at", ""),
        "restored": restored,
        "at": now_text(),
    }
