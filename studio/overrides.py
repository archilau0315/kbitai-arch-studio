"""文字成果的人工修改/覆盖：用户修改版单独保存，优先展示；AI 重跑不会静默覆盖。"""
from __future__ import annotations

import re
import threading
from datetime import datetime
from pathlib import Path

from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
OVERRIDES_REL = "studio/overrides"
HISTORY_REL = "studio/overrides_history"
HISTORY_NAME_RE = re.compile(r"^[0-9a-zA-Z\-]+$")
MAX_HISTORY = 10
META_REL = "studio/overrides.json"
LABEL_CONFIRMED = "已确认（用户）"

# 可编辑的文字成果：key -> (标题, 原始相对路径)
SOURCES = {
    "brief_md": ("任务书解读", "analysis/brief_analysis.md"),
    "strategy_md": ("设计策略说明", "strategy/strategy.md"),
    "discussion_md": ("主创讨论纪要", "workshop/discussion.md"),
    "comparison_md": ("方案比选说明", "comparison/comparison.md"),
    "summary_A": ("方案 A 说明", "directions/A/summary.md"),
    "summary_B": ("方案 B 说明", "directions/B/summary.md"),
    "summary_C": ("方案 C 说明", "directions/C/summary.md"),
}


def _root(project_id: str) -> Path:
    from . import projects

    return projects.project_root(project_id)


def _override_path(root: Path, key: str) -> Path:
    return root / OVERRIDES_REL / f"{key}.md"


def _history_dir(root: Path, key: str) -> Path:
    return root / HISTORY_REL / key


def _push_history(root: Path, key: str, text: str) -> str:
    """把即将被替换的旧版本存入历史目录，最多保留 MAX_HISTORY 份。"""
    text = (text or "").strip()
    if not text:
        return ""
    folder = _history_dir(root, key)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = folder / f"{stamp}.md"
    n = 2
    while target.exists():
        target = folder / f"{stamp}-{n}.md"
        n += 1
    target.write_text(text + "\n", encoding="utf-8")
    olds = sorted(folder.glob("*.md"))
    for old in olds[:-MAX_HISTORY]:
        try:
            old.unlink()
        except Exception:
            pass
    return target.stem


def list_history(project_id: str, key: str) -> list[dict]:
    if key not in SOURCES:
        raise ValueError("这个成果不支持在线编辑")
    root = _root(project_id)
    folder = _history_dir(root, key)
    if not folder.exists():
        return []
    items = []
    for path in folder.glob("*.md"):
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append({
            "name": path.stem,
            "chars": stat.st_size,
            "at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "url": f"/files/{project_id}/{HISTORY_REL}/{key}/{path.name}",
        })
    items.sort(key=lambda x: x["name"], reverse=True)
    return items


def read_history(project_id: str, key: str, name: str) -> str:
    if key not in SOURCES:
        raise ValueError("这个成果不支持在线编辑")
    if not HISTORY_NAME_RE.match(name or ""):
        raise ValueError("版本号不正确")
    path = _history_dir(_root(project_id), key) / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError("这一版本已不在历史里")
    return path.read_text(encoding="utf-8", errors="replace")


def restore_history(project_id: str, key: str, name: str) -> dict:
    """把历史版本恢复为当前用户版本（当前版本会先进入历史，可再换回）。"""
    content = read_history(project_id, key, name)
    return save_override(project_id, key, content, note=f"从历史版本 {name} 恢复")


def _load_meta(root: Path) -> dict:
    data = read_json(root / META_REL, None)
    if not isinstance(data, dict):
        data = {"items": {}}
    data.setdefault("items", {})
    return data


def _save_meta(root: Path, meta: dict) -> None:
    meta["updated_at"] = now_text()
    write_json(root / META_REL, meta)


def _item(project_id: str, key: str, meta: dict | None = None, root: Path | None = None) -> dict:
    root = root or _root(project_id)
    title, rel = SOURCES[key]
    meta = meta if meta is not None else _load_meta(root).get("items", {})
    ov_path = _override_path(root, key)
    src_path = root / rel
    rec = meta.get(key) or {}
    has_override = ov_path.exists() and ov_path.stat().st_size > 0
    url = f"/files/{project_id}/{OVERRIDES_REL}/{key}.md" if has_override else f"/files/{project_id}/{rel}"
    return {
        "key": key,
        "title": title,
        "source_rel": rel,
        "has_original": src_path.exists() and src_path.stat().st_size > 0,
        "has_override": has_override,
        "override_at": rec.get("updated_at", "") if has_override else "",
        "override_note": rec.get("note", "") if has_override else "",
        "url": url,
        "original_url": f"/files/{project_id}/{rel}",
        "label": LABEL_CONFIRMED if has_override else "AI 建议（待确认）",
    }


def meta_map(project_id: str) -> dict:
    root = _root(project_id)
    with _LOCK:
        meta = _load_meta(root).get("items", {})
        return {key: _item(project_id, key, meta, root) for key in SOURCES}


def list_items(project_id: str) -> list[dict]:
    root = _root(project_id)
    with _LOCK:
        meta = _load_meta(root).get("items", {})
        out = []
        for key in SOURCES:
            it = _item(project_id, key, meta, root)
            if it["has_original"] or it["has_override"]:
                out.append(it)
    return out


def get_item(project_id: str, key: str) -> dict:
    if key not in SOURCES:
        raise ValueError("这个成果不支持在线编辑")
    root = _root(project_id)
    with _LOCK:
        it = _item(project_id, key, None, root)
        if not it["has_original"] and not it["has_override"]:
            raise FileNotFoundError("成果文件还没有生成")
        path = _override_path(root, key) if it["has_override"] else (root / SOURCES[key][1])
        content = path.read_text(encoding="utf-8", errors="replace")
    return {**it, "content": content}


def save_override(project_id: str, key: str, content: str, note: str = "") -> dict:
    if key not in SOURCES:
        raise ValueError("这个成果不支持在线编辑")
    content = (content or "").replace("\r\n", "\n").strip()
    if not content:
        raise ValueError("修改后的内容不能为空")
    if len(content) > 200000:
        raise ValueError("内容太长，请控制在 20 万字符以内")
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        src = root / SOURCES[key][1]
        ov = _override_path(root, key)
        if not src.exists() and not ov.exists():
            raise FileNotFoundError("成果文件还没有生成")
        if ov.exists() and ov.stat().st_size > 0:
            _push_history(root, key, ov.read_text(encoding="utf-8", errors="replace"))
        ov.parent.mkdir(parents=True, exist_ok=True)
        ov.write_text(content + "\n", encoding="utf-8")
        meta = _load_meta(root)
        meta["items"][key] = {
            "updated_at": now_text(),
            "label": LABEL_CONFIRMED,
            "chars": len(content),
            "note": (note or "").strip()[:200],
        }
        _save_meta(root, meta)
        item = _item(project_id, key, meta["items"], root)
    return {**item, "content": content}


def revert_override(project_id: str, key: str) -> dict:
    if key not in SOURCES:
        raise ValueError("这个成果不支持在线编辑")
    root = _root(project_id)
    with _LOCK:
        ov = _override_path(root, key)
        if ov.exists():
            if ov.stat().st_size > 0:
                _push_history(root, key, ov.read_text(encoding="utf-8", errors="replace"))
            ov.unlink()
        meta = _load_meta(root)
        meta["items"].pop(key, None)
        _save_meta(root, meta)
        item = _item(project_id, key, meta["items"], root)
    return item
