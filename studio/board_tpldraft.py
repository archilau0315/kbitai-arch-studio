"""画布模板草案节点：上传图纸/展板参考图拆出版式草案，确认后进模板库。"""
from __future__ import annotations

import uuid

from . import board, templates
from .store import now_text

NODE_LABEL = "模板草案"
NODE_LABEL_DONE = "模板草案（已确认）"
LABEL_PENDING = "AI 建议（待确认）"
PALETTE_NAMES = {"bg": "背景", "ink": "文字", "accent": "强调", "panel": "卡片"}


def _archetype_label(key: str) -> str:
    return templates.ARCHETYPES.get(key, key or "")


def _summary(draft: dict) -> str:
    """节点摘要：主图位置 + 画布密度 + 前两条版式规则，足够判断，不必展开。"""
    parts = []
    if draft.get("archetype"):
        parts.append("主图区：" + _archetype_label(str(draft["archetype"])))
    if draft.get("kind"):
        parts.append(str(draft["kind"]))
    rules = draft.get("rules") or []
    if rules:
        parts.append("规则：" + "、".join(rules[:2])[:140])
    return "；".join(parts)[:320]


def _node_fields(draft: dict) -> dict:
    return {
        "title": draft.get("name", ""),
        "text": _summary(draft),
        "archetype": _archetype_label(str(draft.get("archetype") or "")),
        "palette": draft.get("palette") or {},
        "rules": draft.get("rules") or [],
        "reuse_notes": draft.get("reuse_notes") or [],
        "status": "pending",
        "label": NODE_LABEL,
        "at": draft.get("updated_at") or now_text(),
    }


def _sync_nodes(cards: list[dict], tid: str, confirmed: bool) -> bool:
    changed = False
    for node in cards:
        if node.get("type") == "reference" and node.get("ref_kind") == "tpldraft" and node.get("ref_id") == tid:
            node["status"] = "confirmed" if confirmed else "pending"
            node["label"] = NODE_LABEL_DONE if confirmed else NODE_LABEL
            node["updated_at"] = now_text()
            changed = True
    return changed


def list_tpldrafts(project_id: str) -> dict:
    """列出待确认的模板草案，标明是否已在画布上；已确认的草案不再出现在这里。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    on_board = {c.get("ref_id") for c in cards
                if c.get("type") == "reference" and c.get("ref_kind") == "tpldraft"}
    items = []
    for d in templates.get_state().get("drafts") or []:
        items.append({
            "id": d.get("id", ""),
            "title": d.get("name", ""),
            "summary": _summary(d) or "草案内容为空，请重试或在模板页编辑",
            "category": d.get("kind") or "图纸版式",
            "status": d.get("status", "pending"),
            "label": d.get("label", LABEL_PENDING),
            "in_board": d.get("id") in on_board,
        })
    return {"items": items}


def attach(project_id: str, tid: str, x=None, y=None) -> dict:
    """把已有模板草案挂成待确认节点；同一份草案只保留一个节点。"""
    tid = str(tid or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    draft = next((d for d in templates.get_state().get("drafts") or [] if d.get("id") == tid), None)
    if not draft:
        raise ValueError("模板草案不存在，可能已确认或已放弃，请刷新资产面板")
    with board._LOCK:
        cards = board._load(root)
        exist = next((c for c in cards if c.get("type") == "reference"
                      and c.get("ref_kind") == "tpldraft" and c.get("ref_id") == tid), None)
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
            "ref_kind": "tpldraft",
            "ref_id": tid,
            "x": board._clamp(x), "y": board._clamp(y),
            "updated_at": now_text(),
            **_node_fields(draft),
        }
        cards.append(node)
        board._save(root, cards)
    return board._result(cards, card=node, existed=False)


def analyze_and_attach(project_id: str, image_data: str, filename: str = "", name: str = "",
                       x=None, y=None) -> dict:
    """上传参考图→拆出模板草案→直接挂成待确认节点；没有看图模型时报错不建节点。"""
    data = templates.analyze_template(image_data, filename, name)
    drafts = data.get("drafts") or []
    if not drafts:
        raise ValueError("模板草案生成失败，请重试")
    draft = drafts[-1]
    result = attach(project_id, str(draft.get("id") or ""), x, y)
    return {**result, "draft": draft}


MAX_BATCH = 4


def analyze_batch(project_id: str, images: list, name: str = "") -> dict:
    """一次上传多张参考图：逐张拆草案并排挂成待确认节点，单张失败不影响其它张。"""
    if not isinstance(images, list) or not images:
        raise ValueError("请选择至少一张图片")
    if len(images) > MAX_BATCH:
        raise ValueError(f"一次最多 {MAX_BATCH} 张，请分批上传")
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    bottoms = [float(c.get("y", 0)) + 300 for c in cards]
    x0 = 120.0
    y0 = (max(bottoms) + 60) if cards else 120.0
    items, errors = [], []
    for i, raw in enumerate(images):
        raw = raw or {}
        image_data = str(raw.get("image_data") or "")
        filename = str(raw.get("filename") or "")
        draft_name = f"{name} {i + 1}" if name else ""
        try:
            data = templates.analyze_template(image_data, filename, draft_name)
        except ValueError as exc:
            errors.append({"filename": filename or f"第 {i + 1} 张", "error": str(exc)})
            continue
        drafts = data.get("drafts") or []
        if not drafts:
            errors.append({"filename": filename or f"第 {i + 1} 张", "error": "模板草案生成失败"})
            continue
        draft = drafts[-1]
        result = attach(project_id, str(draft.get("id") or ""), x0 + i * 360, y0)
        node = result.get("card") or {}
        items.append({"filename": filename, "draft_id": draft.get("id", ""),
                      "node_id": node.get("id", ""), "title": node.get("title", "")})
    if not items:
        raise ValueError(errors[0]["error"] if errors else "模板草案生成失败，请重试")
    with board._LOCK:
        cards = board._load(root)
    return {**board._result(cards), "items": items, "errors": errors,
            "ok_count": len(items), "fail_count": len(errors)}


def confirm_tpldraft(project_id: str, tid: str) -> dict:
    """确认草案：写入模板库，同时把画布节点标为已确认。"""
    tid = str(tid or "").strip()
    if not tid:
        raise ValueError("模板草案编号不能为空")
    data = templates.confirm_draft(tid, {})
    node_tpl = data.get("template") or {}
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        changed = _sync_nodes(cards, tid, True)
        if changed:
            board._save(root, cards)
    result = board._result(cards, template=node_tpl)
    result["card"] = next((c for c in cards if c.get("type") == "reference"
                           and c.get("ref_kind") == "tpldraft" and c.get("ref_id") == tid), None)
    return result


def discard_tpldraft(project_id: str, tid: str) -> dict:
    """放弃草案：草案与对应画布节点一并移除，已确认的模板不受影响。"""
    tid = str(tid or "").strip()
    if not tid:
        raise ValueError("模板草案编号不能为空")
    templates.discard_draft(tid)
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        left = [c for c in cards if not (c.get("type") == "reference"
                                         and c.get("ref_kind") == "tpldraft" and c.get("ref_id") == tid)]
        if len(left) != len(cards):
            board._save(root, left)
    return board._result(left)
