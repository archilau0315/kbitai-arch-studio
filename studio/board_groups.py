"""画布分组：把框选到的卡片归成一组。

分组本身也是一张卡片（`type: "group"`），只存位置、尺寸和成员 id；
卡片坐标仍然由原来的卡片自己保存，分组不改变卡片内容。
"""
from __future__ import annotations

import uuid

from . import board
from .store import now_text

GROUP_TYPE = "group"
LABEL_GROUP = "分组"
MAX_MEMBERS = 40


def _num(box: dict, key: str, default: float) -> float:
    try:
        return float(box.get(key, default))
    except Exception:
        return default


def _box(box: dict) -> tuple[float, float, float, float]:
    """分组框的位置与尺寸（前端按卡片实际像素量好后传上来）。"""
    x = max(0.0, min(8000.0, round(_num(box, "x", 80.0), 1)))
    y = max(0.0, min(8000.0, round(_num(box, "y", 80.0), 1)))
    w = max(220.0, min(4000.0, round(_num(box, "w", 600.0), 1)))
    h = max(150.0, min(4000.0, round(_num(box, "h", 400.0), 1)))
    return x, y, w, h


def _groups(cards: list[dict]) -> list[dict]:
    return [c for c in cards if c.get("type") == GROUP_TYPE]


def create_group(project_id: str, ids, title: str = "", box: dict | None = None) -> dict:
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    want = []
    for i in ids or []:
        s = str(i or "").strip()
        if s and s not in want:
            want.append(s)
    if len(want) < 2:
        raise ValueError("请先框选两张以上卡片，再建分组")
    if len(want) > MAX_MEMBERS:
        raise ValueError(f"一次最多把 {MAX_MEMBERS} 张卡片归到一组")
    with board._LOCK:
        cards = board._load(root)
        # 一张卡片只属于一个分组：先从旧分组里退出，避免重复归组
        for g in _groups(cards):
            g["members"] = [m for m in (g.get("members") or []) if m not in want]
        members = [c["id"] for c in cards if c.get("id") in want and c.get("type") != GROUP_TYPE]
        if len(members) < 2:
            raise ValueError("请先框选两张以上卡片，再建分组")
        x, y, w, h = _box(box or {})
        name = str(title or "").strip()[:40] or f"{LABEL_GROUP} {len(_groups(cards)) + 1}"
        group = {
            "id": "bg" + uuid.uuid4().hex[:8],
            "type": GROUP_TYPE,
            "label": LABEL_GROUP,
            "title": name,
            "members": members,
            "x": x, "y": y, "w": w, "h": h,
            "collapsed": False,
            "status": "open",
            "at": now_text(),
            "updated_at": now_text(),
        }
        cards.append(group)
        board._save(root, cards)
    return board._result(cards, group=group)


def _find(cards: list[dict], group_id: str) -> dict:
    for c in cards:
        if c.get("id") == group_id and c.get("type") == GROUP_TYPE:
            return c
    raise ValueError("分组不存在，可能已被删除")


def set_collapsed(project_id: str, group_id: str, collapsed: bool) -> dict:
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        g = _find(cards, group_id)
        g["collapsed"] = bool(collapsed)
        g["updated_at"] = now_text()
        board._save(root, cards)
    return board._result(cards, group=g)


def delete_group(project_id: str, group_id: str) -> dict:
    """只删分组框，组里的卡片原样保留。"""
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        _find(cards, group_id)
        cards = [c for c in cards if c.get("id") != group_id]
        board._save(root, cards)
    return board._result(cards)


def fit_group(project_id: str, group_id: str) -> dict:
    """按成员当前位置重算分组框，避免拖动成员后框和卡片错位。"""
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        g = _find(cards, group_id)
        boxes = [c for c in cards if c.get("id") in (g.get("members") or [])]
        if boxes:
            x0 = min(float(c.get("x", 0)) for c in boxes) - 18
            y0 = min(float(c.get("y", 0)) for c in boxes) - 52
            x1 = max(float(c.get("x", 0)) + float(c.get("w", 340) or 340) for c in boxes) + 18
            y1 = max(float(c.get("y", 0)) + 320 for c in boxes) + 18
            g["x"], g["y"], g["w"], g["h"] = _box({"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0})
        g["updated_at"] = now_text()
        board._save(root, cards)
    return board._result(cards, group=g)


def prune_members(cards: list[dict], card_id: str) -> list[dict]:
    """卡片被删后，把它从分组里摘掉；空分组一并清掉（供 board.delete_card 调用）。"""
    keep = []
    for c in cards:
        if c.get("type") != GROUP_TYPE:
            keep.append(c)
            continue
        members = [m for m in (c.get("members") or []) if m != card_id]
        if len(members) < 2:
            continue
        c["members"] = members
        keep.append(c)
    return keep
