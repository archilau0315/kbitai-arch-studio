"""主创已确认约束：用户随时补充/删除，AI 对话与后续决策必须遵守。"""
from __future__ import annotations

import threading
import uuid
from pathlib import Path

from . import projects
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
INTENTS_REL = "studio/intents.json"
LABEL_CONFIRMED = "已确认（用户）"
MAX_ITEMS = 50
MAX_TEXT = 600


def _path(root: Path) -> Path:
    return root / INTENTS_REL


def _load(root: Path) -> dict:
    data = read_json(_path(root), None)
    if not isinstance(data, dict):
        data = {"items": []}
    data.setdefault("items", [])
    return data


def list_intents(project_id: str) -> list[dict]:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        return list(_load(root).get("items", []))


def add_intent(project_id: str, text: str) -> list[dict]:
    text = (text or "").strip()
    if not text:
        raise ValueError("请先写下您的约束或修改意见")
    if len(text) > MAX_TEXT:
        raise ValueError(f"单条约束请控制在 {MAX_TEXT} 字以内")
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        data = _load(root)
        items = list(data.get("items", []))
        if len(items) >= MAX_ITEMS:
            raise ValueError("约束条数已达上限，请先删除一些不再需要的约束")
        items.append({
            "id": "i" + uuid.uuid4().hex[:8],
            "text": text,
            "label": LABEL_CONFIRMED,
            "at": now_text(),
        })
        data["items"] = items
        data["updated_at"] = now_text()
        write_json(_path(root), data)
        return items


def delete_intent(project_id: str, intent_id: str) -> list[dict]:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        data = _load(root)
        items = [x for x in data.get("items", []) if x.get("id") != intent_id]
        data["items"] = items
        data["updated_at"] = now_text()
        write_json(_path(root), data)
        return items


def context_line(project_id: str) -> str:
    """把主创约束压缩成一行，供 AI 上下文使用。"""
    try:
        items = list_intents(project_id)
    except Exception:
        return ""
    if not items:
        return ""
    joined = "；".join(str(x.get("text") or "")[:200] for x in items[-12:])
    return "主创已确认的约束（必须遵守，不得违背）：" + joined
