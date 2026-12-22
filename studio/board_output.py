"""画布成果节点：把项目已有成果挂成只读节点，打开即看原始文件。"""
from __future__ import annotations

import uuid

from . import board, overrides, projects
from .store import now_text

OUTPUT_LABEL = "成果节点"
KIND_LABEL = {"html": "网页", "pptx": "汇报文件", "md": "文字成果", "img": "图片"}


def _history_count(project_id: str, key: str, editable: bool) -> int:
    """文字成果才统计历史版本；读取失败按 0 处理，不影响列出成果。"""
    if not editable:
        return 0
    try:
        return len(overrides.list_history(project_id, key))
    except (ValueError, OSError):
        return 0


def list_outputs(project_id: str) -> dict:
    """列出当前项目已经存在的成果，只读摘要，不读文件正文。"""
    if not board._root(project_id).exists():
        raise ValueError("项目不存在")
    items = []
    for d in projects.deliverables(project_id):
        kind = str(d.get("kind") or "")
        label = KIND_LABEL.get(kind, "成果")
        editable = bool(d.get("editable"))
        overridden = bool(d.get("overridden"))
        tail = "已确认（用户）" if overridden else "只读，画布不修改原文件"
        items.append({
            "id": d.get("key", ""),
            "title": d.get("label", ""),
            "summary": f"{label} · {tail}",
            "category": label,
            "kind": kind,
            "url": d.get("url", ""),
            "editable": editable,
            "overridden": overridden,
            "history_count": _history_count(project_id, str(d.get("key") or ""), editable),
        })
    return {"items": items}


def add_output_card(project_id: str, key: str, x=None, y=None) -> dict:
    """同一份成果在画布上只保留一个只读节点，重复添加直接复用。"""
    key = str(key or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    item = next((i for i in list_outputs(project_id)["items"] if i["id"] == key), None)
    if not item:
        raise ValueError("成果不存在，请先在工作台生成后再试")
    with board._LOCK:
        cards = board._load(root)
        exist = next((c for c in cards if c.get("type") == "reference"
                      and c.get("ref_kind") == "output" and c.get("ref_id") == key), None)
        if exist:
            return board._result(cards, card=exist, existed=True)
        if x is None:
            x = 120
        if y is None:
            bottoms = [float(c.get("y", 0)) + 280 for c in cards]
            y = (max(bottoms) + 60) if cards else 120
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "reference",
            "ref_kind": "output",
            "ref_id": key,
            "title": item["title"],
            "text": item["summary"],
            "url": item["url"],
            "file_kind": item["kind"],
            "editable": item["editable"],
            "label": OUTPUT_LABEL,
            "status": "done",
            "x": board._clamp(x), "y": board._clamp(y),
            "at": now_text(),
            "updated_at": now_text(),
        }
        cards.append(card)
        board._save(root, cards)
    return board._result(cards, card=card, existed=False)
