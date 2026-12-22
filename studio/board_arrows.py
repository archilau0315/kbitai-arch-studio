"""画布箭头：把两张卡片以“指向”关系连起来，只表达关系，不改任何卡片内容。"""
from __future__ import annotations

import threading
import uuid
from pathlib import Path

from . import projects
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
ARROWS_REL = "studio/board_arrows.json"
MAX_ARROWS = 60


def _root(project_id: str) -> Path:
    return projects.project_root(project_id)


def _load(root: Path) -> list[dict]:
    data = read_json(root / ARROWS_REL, None)
    items = data.get("arrows") if isinstance(data, dict) else None
    return items if isinstance(items, list) else []


def _save(root: Path, arrows: list[dict]) -> None:
    write_json(root / ARROWS_REL, {"arrows": arrows, "updated_at": now_text()})


def list_arrows(project_id: str) -> list[dict]:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        return _load(root)


def replace_arrows(project_id: str, arrows: list[dict]) -> None:
    """整份替换箭头（撤销/重做用），不校验内容。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        _save(root, [a for a in arrows if isinstance(a, dict)])


def add_arrow(project_id: str, from_id: str, to_id: str, label: str = "") -> dict:
    """从一张卡指向另一张卡；同一对端点只保留一条，重复添加复用原箭头。"""
    from . import board  # 延迟导入，避免与画布模块循环引用

    from_id = str(from_id or "").strip()
    to_id = str(to_id or "").strip()
    if not from_id or not to_id:
        raise ValueError("请选择箭头的起点与终点卡片")
    if from_id == to_id:
        raise ValueError("箭头不能指向自己")
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    ids = {str(c.get("id") or "") for c in board.list_cards(project_id)}
    if from_id not in ids or to_id not in ids:
        raise ValueError("箭头两端的卡片不存在，请刷新后重试")
    with _LOCK:
        arrows = _load(root)
        same = next((a for a in arrows if a.get("from_id") == from_id and a.get("to_id") == to_id), None)
        if same:
            return {"arrows": arrows, "arrow": same, "existed": True}
        if len(arrows) >= MAX_ARROWS:
            raise ValueError(f"最多保留 {MAX_ARROWS} 条箭头，请先删掉一些再连")
        arrow = {
            "id": "ar" + uuid.uuid4().hex[:8],
            "from_id": from_id, "to_id": to_id,
            "label": str(label or "").strip()[:40],
            "at": now_text(),
        }
        arrows.append(arrow)
        _save(root, arrows)
    return {"arrows": arrows, "arrow": arrow, "existed": False}


def delete_arrow(project_id: str, arrow_id: str) -> dict:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    arrow_id = str(arrow_id or "").strip()
    with _LOCK:
        arrows = _load(root)
        if not any(a.get("id") == arrow_id for a in arrows):
            raise ValueError("这条箭头不存在，可能已被删除")
        arrows = [a for a in arrows if a.get("id") != arrow_id]
        _save(root, arrows)
    return {"arrows": arrows}


def drop_for_card(project_id: str, card_id: str) -> None:
    """卡片被删时，接到它身上的箭头一并清掉，避免留下悬空箭头。"""
    root = _root(project_id)
    if not root.exists() or not card_id:
        return
    with _LOCK:
        arrows = _load(root)
        kept = [a for a in arrows if card_id not in (a.get("from_id"), a.get("to_id"))]
        if len(kept) != len(arrows):
            _save(root, kept)
