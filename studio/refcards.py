"""参考图 / 草图解读卡：AI 拆解为可编辑卡片，主创确认后才作为参考依据。"""
from __future__ import annotations

import base64
import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from . import chat, gateway, models, projects, vision
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
REFCARDS_REL = "studio/refcards.json"
LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"
LIST_KEYS = ("borrow", "avoid", "apply", "questions")


def _root(project_id: str) -> Path:
    return projects.project_root(project_id)


def _load(root: Path) -> list[dict]:
    data = read_json(root / REFCARDS_REL, None)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    return []


def _save(root: Path, items: list[dict]) -> None:
    write_json(root / REFCARDS_REL, {"items": items, "updated_at": now_text()})


def _lines(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip(" -•\t") for v in value if str(v).strip(" -•\t")]
    return [s.strip(" -•\t0123456789.、") for s in str(value).splitlines() if s.strip(" -•\t0123456789.、")]


def _public(card: dict) -> dict:
    out = dict(card)
    for k in LIST_KEYS:
        out[k] = out.get(k) or []
    out["seen"] = out.get("seen") or ""
    return out


def list_cards(project_id: str) -> list[dict]:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        return [_public(c) for c in _load(root)]


def _parse_card(raw: str) -> dict:
    text = (raw or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    data = None
    try:
        data = json.loads(text)
    except Exception:
        pass
    if data is None:
        i, j = text.find("{"), text.rfind("}")
        if i >= 0 and j > i:
            try:
                data = json.loads(text[i:j + 1])
            except Exception:
                data = None
    if not isinstance(data, dict):
        raise ValueError("AI 返回的内容不是可识别的解读卡格式，请重试或补充说明")
    seen = str(data.get("seen") or data.get("客观描述") or "").strip()[:1200]
    out = {"seen": seen}
    for k in LIST_KEYS:
        out[k] = _lines(data.get(k))[:8]
    if not seen and not any(out[k] for k in LIST_KEYS):
        raise ValueError("AI 没有整理出有效的解读内容，请换一张更清晰的图片或补充说明")
    return out


def _save_upload(project_id: str, root: Path, jpeg_bytes: bytes, filename: str) -> tuple[Path, str]:
    """把校验过的图片存进项目 studio/uploads，返回文件名与可访问地址。"""
    folder = root / vision.UPLOADS_REL
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = vision._safe_stem(filename)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    saved = folder / f"ref_{stamp}_{safe_name}.jpg"
    n = 2
    while saved.exists():
        saved = folder / f"ref_{stamp}_{safe_name}_{n}.jpg"
        n += 1
    saved.write_bytes(jpeg_bytes)
    return saved, f"/files/{quote(project_id)}/{vision.UPLOADS_REL}/{quote(saved.name)}"


def analyze_card(project_id: str, data_url: str, filename: str = "", kind: str = "参考图",
                 title: str = "", notes: str = "") -> dict:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    kind = kind if kind in ("参考图", "草图", "成果图") else "参考图"
    jpeg_bytes, _ = vision._decode_image(data_url)
    candidates = models.secret_models_for_role("vision")
    if not candidates:
        raise ValueError("尚未配置“看图理解”模型。请先到“模型设置”添加并测试连接。")
    saved, image_url = _save_upload(project_id, root, jpeg_bytes, filename)

    context = chat.build_context(project_id)
    system = (
        "你是建筑参考图/草图解读助手。请把这张图片拆解为可执行的“参考解读卡”。"
        "必须遵守给定项目上下文里的主创已确认约束（例如只借鉴材质、灯光、屋顶绿化，不沿用高层塔楼体量）。\n"
        "只输出 JSON 对象，不要 Markdown 代码块或解释文字，字段：\n"
        "seen（客观描述画面，不夸大）、borrow（可借鉴要点，字符串数组）、avoid（不要照搬或应避免的内容，字符串数组）、"
        "apply（结合本项目条件如何应用，字符串数组）、questions（需要主创确认的问题，字符串数组）。\n"
        "要求：忠于图片，不编造；若图片内容与项目限高、密度或主创约束冲突，必须放入 avoid 并说明；"
        "这些只是 AI 建议，最终由主创确认后才可作为参考依据，不要替主创拍板。\n"
        f"项目上下文：\n{context}"
    )
    user_text = f"图片文件：{saved.name}\n图片类型：{kind}"
    if title.strip():
        user_text += f"\n名称：{title.strip()}"
    if notes.strip():
        user_text += f"\n主创补充说明：{notes.strip()}"
    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    api_messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
        ]},
    ]
    out = gateway.chat_with_fallback("vision", api_messages, candidates, max_tokens=2048)
    parsed = _parse_card(out.get("content") or "")
    card = {
        "id": "rf" + uuid.uuid4().hex[:8],
        "title": (title or "").strip()[:80] or f"{kind}（{filename or saved.name}）",
        "kind": kind,
        "notes": (notes or "").strip()[:500],
        "image_url": image_url,
        **parsed,
        "status": "pending",
        "label": LABEL_PENDING,
        "edited": False,
        "model_name": out.get("model_name") or out.get("model") or "",
        "created_at": now_text(),
        "updated_at": now_text(),
    }
    with _LOCK:
        items = _load(root)
        items.append(card)
        _save(root, items[-30:])
    return {"items": [_public(c) for c in items]}


def create_manual(project_id: str, data_url: str, filename: str = "", kind: str = "参考图",
                  title: str = "", notes: str = "") -> dict:
    """无视觉模型时兜底：只存图片并生成空白解读卡，由主创手动填写，流程不断。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    kind = kind if kind in ("参考图", "草图", "成果图") else "参考图"
    jpeg_bytes, _ = vision._decode_image(data_url)
    saved, image_url = _save_upload(project_id, root, jpeg_bytes, filename)
    card = {
        "id": "rf" + uuid.uuid4().hex[:8],
        "title": (title or "").strip()[:80] or f"{kind}（{filename or saved.name}）",
        "kind": kind,
        "notes": (notes or "").strip()[:500],
        "image_url": image_url,
        "seen": "",
        "borrow": [], "avoid": [], "apply": [], "questions": [],
        "status": "pending",
        "label": LABEL_PENDING,
        "edited": True,
        "model_name": "",
        "manual": True,
        "created_at": now_text(),
        "updated_at": now_text(),
    }
    with _LOCK:
        items = _load(root)
        items.append(card)
        _save(root, items[-30:])
    return {"items": [_public(c) for c in items]}


def update_card(project_id: str, card_id: str, payload: dict) -> dict:
    root = _root(project_id)
    payload = dict(payload or {})
    with _LOCK:
        items = _load(root)
        target = next((c for c in items if c.get("id") == card_id), None)
        if not target:
            raise ValueError("解读卡不存在，可能已经被删除")
        if payload.get("title") is not None and str(payload.get("title")).strip():
            target["title"] = str(payload["title"]).strip()[:80]
        if payload.get("notes") is not None:
            target["notes"] = str(payload["notes"]).strip()[:500]
        if payload.get("seen") is not None:
            target["seen"] = str(payload["seen"]).strip()[:1200]
        for k in LIST_KEYS:
            if payload.get(k) is not None:
                target[k] = _lines(payload[k])[:8]
        target["edited"] = True
        target["updated_at"] = now_text()
        _save(root, items)
    return {"items": [_public(c) for c in items]}


def confirm_card(project_id: str, card_id: str, payload: dict | None = None) -> dict:
    root = _root(project_id)
    payload = dict(payload or {})
    with _LOCK:
        items = _load(root)
        target = next((c for c in items if c.get("id") == card_id), None)
        if not target:
            raise ValueError("解读卡不存在，可能已经被删除")
        if payload.get("title") is not None and str(payload.get("title")).strip():
            target["title"] = str(payload["title"]).strip()[:80]
        if payload.get("notes") is not None:
            target["notes"] = str(payload["notes"]).strip()[:500]
        if payload.get("seen") is not None:
            target["seen"] = str(payload["seen"]).strip()[:1200]
        for k in LIST_KEYS:
            if payload.get(k) is not None:
                target[k] = _lines(payload[k])[:8]
        target["status"] = "confirmed"
        target["label"] = LABEL_CONFIRMED
        target["confirmed_at"] = now_text()
        target["updated_at"] = now_text()
        _save(root, items)
    return {"items": [_public(c) for c in items]}


def delete_card(project_id: str, card_id: str) -> dict:
    root = _root(project_id)
    with _LOCK:
        items = [c for c in _load(root) if c.get("id") != card_id]
        _save(root, items)
    return {"items": [_public(c) for c in items]}


def context_line(project_id: str) -> str:
    try:
        cards = [c for c in list_cards(project_id) if c.get("status") == "confirmed"]
    except Exception:
        return ""
    if not cards:
        return ""
    parts = []
    for c in cards[-5:]:
        segs = [str(c.get("title") or "参考解读卡")]
        if c.get("borrow"):
            segs.append("可借鉴：" + "、".join(c["borrow"][:3])[:120])
        if c.get("avoid"):
            segs.append("不照搬：" + "、".join(c["avoid"][:3])[:120])
        if c.get("apply"):
            segs.append("应用：" + "、".join(c["apply"][:2])[:120])
        parts.append("；".join(segs))
    return "主创已确认的参考解读（必须遵守）：" + " || ".join(parts)
