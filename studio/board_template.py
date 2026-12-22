"""画布模板节点：把真实模板排版记录映射为可确认、可删除的图片结果卡。"""
from __future__ import annotations

import uuid
from pathlib import Path

from . import board, board_groups, templates
from .store import now_text

LABEL_PENDING = "模板排版（待确认）"
LABEL_CONFIRMED = "模板排版（已确认）"


def _source_card(cards: list[dict], card_id: str) -> dict:
    source = next((c for c in cards if c.get("id") == card_id
                   and c.get("type") == "reference" and c.get("ref_kind") == "template"), None)
    if not source:
        raise ValueError("模板节点不存在，请刷新后重试")
    return source


def _apply_record(card: dict, item: dict) -> None:
    confirmed = item.get("status") == "confirmed"
    card["status"] = item.get("status") or "pending"
    card["label"] = LABEL_CONFIRMED if confirmed else LABEL_PENDING
    card["title"] = str(item.get("title") or card.get("title") or "模板排版")[:80]
    card["template_name"] = str(item.get("template_name") or "")
    card["source_rel"] = str(item.get("source_rel") or card.get("source_rel") or "")
    card["output_rel"] = str(item.get("output_rel") or "")
    card["image_url"] = str(item.get("image_url") or "")
    if item.get("confirmed_at"):
        card["confirmed_at"] = item["confirmed_at"]
    card["updated_at"] = now_text()


def run_template(project_id: str, card_id: str, source_rel: str,
                 title: str = "", subtitle: str = "", notes="") -> dict:
    """手动运行一次模板节点；只新增待确认排版图，不调用模型、不改原图。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    source_rel = str(source_rel or "").strip()
    if not source_rel:
        raise ValueError("请选择一张项目图片")
    with board._LOCK:
        cards = board._load(root)
        source = _source_card(cards, card_id)
        run_count = int(source.get("run_count") or 0)
        applied = templates.apply_template(
            project_id, str(source.get("ref_id") or ""), source_rel, title, subtitle, notes)
        item = applied["item"]
        source_image = next((c for c in cards if c.get("type") == "image"
                             and not c.get("template_app_id") and c.get("source_rel") == source_rel), None)
        ref_ids = [source["id"]]
        if source_image:
            ref_ids.append(source_image["id"])
        col, row = run_count % 3, run_count // 3
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "image",
            "template_app_id": item["id"],
            "template_id": str(source.get("ref_id") or ""),
            "template_card_id": source["id"],
            "ref_ids": ref_ids,
            "source_rel": source_rel,
            "source_title": Path(source_rel).stem[:80],
            "output_rel": item["output_rel"],
            "image_url": item["image_url"],
            "title": str(item.get("title") or "模板排版")[:80],
            "w": board.IMG_W,
            "h": board._image_height(root, item["output_rel"]),
            "x": board._clamp(float(source.get("x", 0)) + 360 + col * 460),
            "y": board._clamp(float(source.get("y", 0)) + row * 360),
            "label": LABEL_PENDING,
            "status": "pending",
            "at": now_text(),
            "updated_at": now_text(),
        }
        cards.append(card)
        source["run_count"] = run_count + 1
        source["last_run_at"] = card["at"]
        source["updated_at"] = card["at"]
        board._save(root, cards)
    return board._result(cards, card=card, item=item, items=applied["items"])


def confirm_result(project_id: str, card_id: str) -> dict:
    """确认画布结果时同步同一条 template-apps 记录。"""
    root = board._root(project_id)
    with board._LOCK:
        cards = board._load(root)
        target = next((c for c in cards if c.get("id") == card_id and c.get("template_app_id")), None)
        if not target:
            raise ValueError("模板排版结果不存在，请刷新后重试")
        applied = templates.confirm_app(project_id, target["template_app_id"])
        _apply_record(target, applied["item"])
        board._save(root, cards)
    return board._result(cards, card=target, item=applied["item"], items=applied["items"])


def reconcile(project_id: str, cards: list[dict]) -> list[dict]:
    """与工作台的确认/删除对账；只处理由画布模板节点生成的结果卡。"""
    if not any(c.get("template_app_id") for c in cards):
        return cards
    apps = {str(x.get("id") or ""): x for x in templates.list_apps(project_id)}
    kept, removed, changed = [], [], False
    for card in cards:
        app_id = str(card.get("template_app_id") or "")
        if not app_id:
            kept.append(card)
            continue
        item = apps.get(app_id)
        if not item:
            removed.append(str(card.get("id") or ""))
            changed = True
            continue
        keys = ("status", "label", "title", "template_name", "source_rel", "output_rel", "image_url", "confirmed_at")
        before = {k: card.get(k) for k in keys}
        updated_at = card.get("updated_at")
        _apply_record(card, item)
        same = all(card.get(k) == before[k] for k in keys)
        if same:
            card["updated_at"] = updated_at
        changed = changed or not same
        kept.append(card)
    for card_id in removed:
        kept = board_groups.prune_members(kept, card_id)
    if changed:
        board._save(board._root(project_id), kept)
    return kept
