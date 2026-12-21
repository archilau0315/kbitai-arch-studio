"""选中成果的候选版本：复制一份可编辑草稿，并排放在原件右侧。

只动画布数据，不碰项目成果文件；采纳/丢弃都只是打标，原件内容永远不被覆盖。
比较是纯本地计算（不调模型）：把两张卡的类型、专业、状态、字数和行级差异算清。
"""
from __future__ import annotations

import threading
import uuid

from . import board

_LOCK = threading.RLock()
LABEL_DRAFT = "候选版本（待采纳）"
LABEL_ADOPTED = "已采纳的新版本"
LABEL_DROPPED = "已丢弃的候选"


def _find(cards: list[dict], card_id: str) -> dict:
    return next((c for c in cards if c.get("id") == card_id), None)


def add_candidate(project_id: str, card_id: str, text: str = "") -> dict:
    """复制原件内容生成候选草稿（可带初始文本），并排放在右侧，不覆盖原件。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        cards = board._load(root)
        src = _find(cards, card_id)
        if not src:
            raise ValueError("要改的卡片不存在，可能已被删除")
        if src.get("type") == "candidate":
            raise ValueError("候选卡直接编辑即可，不必再建候选")
        base = str(text or src.get("text") or src.get("title") or "").strip()
        if not base:
            raise ValueError("这张卡片没有可改的文字，请直接在画布上写要求")
        siblings = [c for c in cards if c.get("type") == "candidate" and c.get("parent_id") == card_id]
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "candidate",
            "parent_id": card_id,
            "text": base[:2500],
            "source_text": base[:2500],
            "x": board._clamp(float(src.get("x", 120)) + 360 * (len(siblings) + 1)),
            "y": board._clamp(float(src.get("y", 120))),
            "role_id": src.get("role_id") or "",
            "role_name": src.get("role_name") or "",
            "ref_rel": src.get("ref_rel") or "",
            "ref_title": src.get("ref_title") or "",
            "title": str(src.get("title") or "")[:80],
            "label": LABEL_DRAFT,
            "status": "draft",
            "at": board.now_text(),
            "updated_at": board.now_text(),
        }
        cards.append(card)
        board._save(root, cards)
    return board._result(cards, card=card)


def _mark(project_id: str, card_id: str, status: str) -> tuple[list[dict], dict]:
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        cards = board._load(root)
        card = _find(cards, card_id)
        if not card or card.get("type") != "candidate":
            raise ValueError("这不是候选卡")
        if status == "adopted" and card.get("status") == "dropped":
            raise ValueError("已丢弃的候选不能采纳")
        card["status"] = status
        card["label"] = LABEL_ADOPTED if status == "adopted" else LABEL_DROPPED
        card[f"{status}_at"] = board.now_text()
        card["updated_at"] = board.now_text()
        if status == "adopted":
            src = _find(cards, card.get("parent_id"))
            if src:
                src["superseded_by"] = card["id"]
                src["superseded_at"] = board.now_text()
        board._save(root, cards)
    return cards, card


def adopt(project_id: str, card_id: str) -> dict:
    """采纳候选：给候选和原件各打一个标记，原件文字保持原样（不覆盖正式成果）。"""
    cards, card = _mark(project_id, card_id, "adopted")
    return board._result(cards, card=card, note="原件内容保持原样，只标注“已出新版本”")


def drop(project_id: str, card_id: str) -> dict:
    cards, card = _mark(project_id, card_id, "dropped")
    return board._result(cards, card=card)


def apply_to_step(project_id: str, card_id: str, step_id: str) -> dict:
    """把已采纳的候选交给工作台的某个步骤：写成该步执行要求，不覆盖任何已生成文件。"""
    from . import projects

    step_id = str(step_id or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    step = next((s for s in (projects.get_project(project_id).get("steps") or [])
                 if s.get("id") == step_id), None)
    if not step:
        raise ValueError("请选择要交给的工作台步骤")
    if step.get("status") == "confirmed":
        raise ValueError("这一步已确认生效，如需修改请先在工作台重新执行该步骤")
    with _LOCK:
        cards = board._load(root)
        card = _find(cards, card_id)
        if not card or card.get("type") != "candidate":
            raise ValueError("这不是候选卡")
        if card.get("status") != "adopted":
            raise ValueError("请先采纳这一版候选，再交给工作台")
        if card.get("applied_step") == step_id:
            raise ValueError("这一版已经交给该步骤了")
        data = board._notes_load(root)
        board._notes_drop(data, card_id)
        data["notes"].setdefault(step_id, []).append({
            "card_id": card_id,
            "text": str(card.get("text") or "")[:1500],
            "ref_rel": str(card.get("ref_rel") or ""),
            "ref_title": str(card.get("ref_title") or ""),
            "from_candidate": True,
            "parent_id": str(card.get("parent_id") or ""),
            "at": board.now_text(),
        })
        board._notes_save(root, data)
        card["applied_step"] = step_id
        card["applied_step_name"] = step.get("name") or step_id
        card["applied_at"] = board.now_text()
        card["updated_at"] = board.now_text()
        board._save(root, cards)
        notes = data["notes"]
    return board._result(cards, card=card, step_notes=notes,
                         step={"id": step_id, "name": step.get("name") or step_id})


def _lines(card: dict) -> list[str]:
    text = str(card.get("text") or card.get("title") or "")
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def compare(project_id: str, ids) -> dict:
    """本地对比 2~3 张卡片：不调模型、不改数据，只算字段与行级差异。"""
    wanted = list(dict.fromkeys([str(i or "").strip() for i in (ids or []) if str(i or "").strip()]))
    if len(wanted) < 2:
        raise ValueError("请选择两张以上卡片再比较")
    wanted = wanted[:3]
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    picks = [_find(cards, i) for i in wanted]
    if any(p is None for p in picks):
        raise ValueError("有卡片已不存在，请重新选择")
    items = []
    for c in picks:
        text = str(c.get("text") or "")
        items.append({
            "id": c.get("id"), "type": c.get("type") or "", "label": c.get("label") or "",
            "title": str(c.get("title") or "")[:80], "status": c.get("status") or "",
            "role_name": c.get("role_name") or "", "ref_title": c.get("ref_title") or "",
            "parent_id": c.get("parent_id") or "", "chars": len(text),
            "at": c.get("at") or "",
        })
    la, lb = _lines(picks[0]), _lines(picks[1])
    only_a = [ln for ln in la if ln not in lb]
    only_b = [ln for ln in lb if ln not in la]
    return {
        "items": items,
        "diff": {
            "same": len([ln for ln in la if ln in lb]),
            "only_a": len(only_a), "only_b": len(only_b),
            "sample_a": only_a[0][:120] if only_a else "",
            "sample_b": only_b[0][:120] if only_b else "",
        },
    }
