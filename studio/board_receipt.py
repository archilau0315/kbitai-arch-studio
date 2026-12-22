"""AI 先回执再执行：意见卡先拿到“理解什么 / 准备改什么 / 影响什么 / 不动什么”，用户确认后才执行。"""
from __future__ import annotations

import json
import re

from . import board, board_region, chat, gateway, models
from .store import now_text

FIELDS = (
    ("understand", "我理解您的要求"),
    ("plan", "我准备改什么"),
    ("impact", "会影响什么"),
    ("keep", "不会动什么"),
)
LABEL_PENDING = "回执待确认"


def _fallback(card: dict) -> dict:
    """没配模型或模型没按格式回答时，用卡片本身的信息给一份可靠回执，流程不断。"""
    text = str(card.get("text") or "").strip()[:120] or "（未填写意见内容）"
    region = board_region.region_phrase(card.get("region") or {}).strip("（）")
    ref = str(card.get("ref_title") or "")
    return {
        "understand": f"您要求：{text}" + (f"（图上的{region}）" if region else ""),
        "plan": "按您的原意给出具体改法，只写在画布上供您确认，不直接改任何成果文件。",
        "impact": f"涉及《{ref}》这张图与这条意见卡" if ref else "只涉及这条意见卡对应的内容",
        "keep": "不动已确认成果、不改其它卡片、不推进工作台步骤。",
    }


def _parse(text: str) -> dict | None:
    """从模型回复里取出回执 JSON；字段不齐就当没给，交给兜底。"""
    body = re.sub(r"^```[a-zA-Z]*|```$", "", str(text or "").strip(), flags=re.M).strip()
    start, end = body.find("{"), body.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(body[start:end + 1])
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict):
        return None
    out = {key: str(data.get(key) or "").strip() for key, _ in FIELDS}
    return out if all(out.values()) else None


def _target(project_id: str, card_id: str) -> dict:
    cards = board.list_cards(project_id)
    target = next((c for c in cards if c.get("id") == card_id), None)
    if not target:
        raise ValueError("意见卡不存在，可能已被删除")
    if target.get("type") != "opinion":
        raise ValueError("只有用户意见卡可以先看回执")
    return target


def make_receipt(project_id: str, card_id: str) -> dict:
    """先只回执、不动手：把回执写到意见卡上，状态为待确认。"""
    target = _target(project_id, card_id)
    fields, model_name = None, ""
    candidates = models.secret_models_for_role("text")
    if candidates:
        blocks = [b for b in (board_region.region_brief(target),) if b]
        user_text = "\n\n".join(blocks + [f"主创在画布上提出的意见：{target.get('text', '')}"])
        messages = [
            {"role": "system", "content": (
                "你正在协作画布上给主创一份执行前回执，先不动手。请只输出 JSON："
                '{"understand": "我理解您的要求", "plan": "我准备改什么", '
                '"impact": "会影响什么", "keep": "不会动什么"}，每项一句话、中文、各不超过 80 字。'
                "必须写明不改任何正式成果文件、不替主创拍板。\n"
                f"项目上下文：\n{chat.build_context(project_id)}"
            )},
            {"role": "user", "content": user_text},
        ]
        try:
            out = gateway.chat_with_fallback("text", messages, candidates, max_tokens=600)
            fields = _parse(out.get("content") or "")
            model_name = str(out.get("model_name") or out.get("model") or "")
        except Exception:  # noqa: BLE001
            fields = None
    source = "ai" if fields else "offline"
    fields = fields or _fallback(target)
    receipt = {key: str(fields.get(key) or "")[:400] for key, _ in FIELDS}
    receipt.update({
        "status": "pending",
        "label": LABEL_PENDING,
        "source": source,
        "model_name": model_name,
        "at": now_text(),
    })
    return board.set_receipt(project_id, card_id, receipt)


def confirm_receipt(project_id: str, card_id: str, fields=None) -> dict:
    """确认回执（可先改文字）：确认后才允许 AI 执行。"""
    target = _target(project_id, card_id)
    rc = dict(target.get("receipt") or {})
    if not rc:
        raise ValueError("这条意见还没有 AI 回执，请先请 AI 回执")
    if rc.get("status") != "pending":
        raise ValueError("这条回执已经确认过了")
    edited = False
    if isinstance(fields, dict):
        for key, _ in FIELDS:
            val = str(fields.get(key) or "").strip()[:400]
            if val and val != rc.get(key):
                rc[key] = val
                edited = True
    rc["status"] = "confirmed"
    rc["label"] = "回执已确认"
    rc["confirmed_at"] = now_text()
    if edited:
        rc["edited"] = True
    return board.set_receipt(project_id, card_id, rc)
