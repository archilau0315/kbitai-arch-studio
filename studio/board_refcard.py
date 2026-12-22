"""画布参考图解读节点：上传草图/参考图，AI 拆成可编辑解读卡，确认后才带入 AI 对话。"""
from __future__ import annotations

import uuid

from . import board, refcards
from .store import now_text

NODE_LABEL = "参考解读"
NODE_LABEL_DONE = "参考解读（已确认）"
LABEL_PENDING = "AI 建议（待确认）"


def _summary(card: dict) -> str:
    """节点摘要：客观描述 + 可借鉴/不照搬各取前三条，够看清不用展开。"""
    parts = []
    if card.get("seen"):
        parts.append(str(card["seen"])[:180])
    if card.get("borrow"):
        parts.append("可借鉴：" + "、".join(card["borrow"][:3])[:120])
    if card.get("avoid"):
        parts.append("不照搬：" + "、".join(card["avoid"][:3])[:120])
    return "；".join(parts)[:400]


def _node_fields(card: dict) -> dict:
    """节点只保留展示与编辑必需字段，不复制图片文件。"""
    out = {
        "title": card.get("title", ""),
        "text": _summary(card),
        "image_url": card.get("image_url", ""),
        "notes": card.get("notes", ""),
        "status": card.get("status", "pending"),
        "label": NODE_LABEL_DONE if card.get("status") == "confirmed" else NODE_LABEL,
        "at": card.get("updated_at") or now_text(),
    }
    for key in ("seen", "borrow", "avoid", "apply", "questions"):
        out[key] = card.get(key) or []
    return out


def _sync_nodes(cards: list[dict], card: dict) -> bool:
    """把解读卡最新内容同步到画布节点；返回是否有节点被更新。"""
    changed = False
    for node in cards:
        if node.get("type") == "reference" and node.get("ref_kind") == "refcard" \
                and node.get("ref_id") == card.get("id"):
            node.update(_node_fields(card))
            node["updated_at"] = now_text()
            changed = True
    return changed


def list_refcards(project_id: str) -> dict:
    """列出项目全部解读卡，并标明是否已在画布上。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    on_board = {c.get("ref_id") for c in cards
                if c.get("type") == "reference" and c.get("ref_kind") == "refcard"}
    items = []
    for c in refcards.list_cards(project_id):
        items.append({
            "id": c.get("id", ""),
            "title": c.get("title", ""),
            "summary": _summary(c) or "还没有解读内容，可在画布上手动填写",
            "category": "已确认" if c.get("status") == "confirmed" else (c.get("kind") or "参考图"),
            "status": c.get("status", "pending"),
            "label": c.get("label", LABEL_PENDING),
            "image_url": c.get("image_url", ""),
            "in_board": c.get("id") in on_board,
        })
    return {"items": items}


def attach(project_id: str, ref_id: str, x=None, y=None) -> dict:
    """把已有解读卡挂成画布节点；同一张卡只保留一个节点。"""
    ref_id = str(ref_id or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    card = next((c for c in refcards.list_cards(project_id) if c.get("id") == ref_id), None)
    if not card:
        raise ValueError("解读卡不存在，请刷新资产面板后重试")
    with board._LOCK:
        cards = board._load(root)
        exist = next((c for c in cards if c.get("type") == "reference"
                      and c.get("ref_kind") == "refcard" and c.get("ref_id") == ref_id), None)
        if exist:
            return board._result(cards, card=exist, existed=True)
        if x is None:
            x = 120
        if y is None:
            bottoms = [float(c.get("y", 0)) + 280 for c in cards]
            y = (max(bottoms) + 60) if cards else 120
        node = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "reference",
            "ref_kind": "refcard",
            "ref_id": ref_id,
            "x": board._clamp(x), "y": board._clamp(y),
            "updated_at": now_text(),
            **_node_fields(card),
        }
        cards.append(node)
        board._save(root, cards)
    return board._result(cards, card=node, existed=False)


def analyze_and_attach(project_id: str, image_data: str, filename: str = "", kind: str = "参考图",
                       title: str = "", notes: str = "", x=None, y=None, manual: bool = False) -> dict:
    """上传图片→生成解读卡→挂成待确认节点；无看图模型时退回空白卡手动填写。"""
    fallback = False
    if manual:
        data = refcards.create_manual(project_id, image_data, filename, kind, title, notes)
        fallback = True
    else:
        try:
            data = refcards.analyze_card(project_id, image_data, filename, kind, title, notes)
        except ValueError as exc:
            if "尚未配置" not in str(exc):
                raise
            data = refcards.create_manual(project_id, image_data, filename, kind, title, notes)
            fallback = True
    items = data.get("items") or []
    if not items:
        raise ValueError("解读卡生成失败，请重试")
    refcard = items[-1]
    result = attach(project_id, str(refcard.get("id") or ""), x, y)
    return {**result, "refcard": refcard, "fallback": fallback}


def _update_both(project_id: str, ref_id: str, payload: dict, confirm: bool) -> dict:
    ref_id = str(ref_id or "").strip()
    if not ref_id:
        raise ValueError("解读卡编号不能为空")
    data = refcards.confirm_card(project_id, ref_id, payload) if confirm \
        else refcards.update_card(project_id, ref_id, payload)
    card = next((c for c in (data.get("items") or []) if c.get("id") == ref_id), None)
    if not card:
        raise ValueError("解读卡不存在，可能已经被删除")
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        if _sync_nodes(cards, card):
            board._save(root, cards)
    result = board._result(cards, refcard=card)
    node = next((c for c in cards if c.get("type") == "reference"
                 and c.get("ref_kind") == "refcard" and c.get("ref_id") == ref_id), None)
    result["card"] = node
    return result


def update_refcard(project_id: str, ref_id: str, payload: dict) -> dict:
    """画布上改解读内容：写回同一张解读卡，节点与资产面板随之一致。"""
    return _update_both(project_id, ref_id, dict(payload or {}), False)


def confirm_refcard(project_id: str, ref_id: str, payload: dict | None = None) -> dict:
    """画布上确认解读：标为已确认（用户），此后自动带入 AI 上下文。"""
    return _update_both(project_id, ref_id, dict(payload or {}), True)


MAX_BATCH = 6


def _row_start(cards: list[dict]) -> tuple[float, float]:
    """批量节点从既有卡片下方起排，横向并排，避免叠在一起。"""
    bottoms = [float(c.get("y", 0)) + 300 for c in cards]
    return 120.0, (max(bottoms) + 60) if cards else 120.0


def analyze_batch(project_id: str, images: list, kind: str = "参考图", notes: str = "") -> dict:
    """一次上传多张图片：逐张解读并排挂成待确认节点，单张失败不影响其它张。"""
    if not isinstance(images, list) or not images:
        raise ValueError("请选择至少一张图片")
    if len(images) > MAX_BATCH:
        raise ValueError(f"一次最多 {MAX_BATCH} 张，请分批上传")
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    x0, y0 = _row_start(cards)
    items, errors = [], []
    for i, raw in enumerate(images):
        raw = raw or {}
        data_url = str(raw.get("image_data") or "")
        filename = str(raw.get("filename") or "")
        title = str(raw.get("title") or "")
        try:
            data = refcards.analyze_card(project_id, data_url, filename, kind, title, notes)
            fallback = False
        except ValueError as exc:
            if "尚未配置" not in str(exc):
                errors.append({"filename": filename or f"第 {i + 1} 张", "error": str(exc)})
                continue
            data = refcards.create_manual(project_id, data_url, filename, kind, title, notes)
            fallback = True
        refcard = (data.get("items") or [])[-1]
        result = attach(project_id, str(refcard.get("id") or ""), x0 + i * 360, y0)
        node = result.get("card") or {}
        items.append({
            "filename": filename, "refcard_id": refcard.get("id", ""),
            "node_id": node.get("id", ""), "fallback": fallback,
        })
    if not items:
        raise ValueError(errors[0]["error"] if errors else "解读卡生成失败，请重试")
    with board._LOCK:
        cards = board._load(root)
    return {**board._result(cards), "items": items, "errors": errors,
            "ok_count": len(items), "fail_count": len(errors)}

