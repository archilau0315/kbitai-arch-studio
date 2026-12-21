"""技能生成：用户描述新技能 → AI 生成技能草案（AI 建议，可编辑）→ 用户确认后加入自定义技能列表。"""
from __future__ import annotations

import json
import re
import threading
import uuid

from . import gateway, models
from .paths import SETTINGS_DIR, WORKSPACE_ROOT
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
DRAFTS_FILE = SETTINGS_DIR / "skill_drafts.json"
CUSTOM_FILE = WORKSPACE_ROOT / "custom_skills" / "custom_skills.json"
LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"
MAX_IDEA = 2000
LIST_FIELDS = ("inputs", "steps", "outputs", "rules", "boundaries")


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip(" -•\t") for v in value if str(v).strip(" -•\t")]
    return [s.strip(" -•\t0123456789.、") for s in str(value).splitlines() if s.strip(" -•\t0123456789.、")]


def _load_list(path, key: str) -> list[dict]:
    data = read_json(path, None)
    if isinstance(data, dict) and isinstance(data.get(key), list):
        return data[key]
    return []


def _save_list(path, key: str, items: list[dict]) -> None:
    write_json(path, {key: items, "updated_at": now_text()})


def _public(skill: dict) -> dict:
    out = dict(skill)
    for k in LIST_FIELDS:
        out[k] = out.get(k) or []
    return out


def enabled_skills() -> list[dict]:
    """已确认且启用的自定义技能：对话与方案讨论时提供给 AI 员工参考。"""
    return [s for s in _load_list(CUSTOM_FILE, "skills") if s.get("enabled", True)]


def context_line() -> str:
    items = enabled_skills()
    if not items:
        return ""
    parts = []
    for skill in items[:6]:
        steps = "、".join(_as_list(skill.get("steps"))[:5])
        parts.append(f"{skill.get('name') or '未命名技能'}" + (f"（步骤：{steps}）" if steps else ""))
    return "用户已启用的自定义技能（可主动建议按它执行）：" + "；".join(parts)


def get_state() -> dict:
    with _LOCK:
        drafts = [_public(d) for d in _load_list(DRAFTS_FILE, "drafts")]
        custom = [_public(s) for s in _load_list(CUSTOM_FILE, "skills")]
    return {"drafts": drafts, "custom": custom}


def _parse_skill(raw: str) -> dict:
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
        raise ValueError("AI 返回的内容不是可识别的技能草案格式，请换一种说法重试")
    name = str(data.get("name") or "").strip()[:60]
    purpose = str(data.get("purpose") or "").strip()[:600]
    if not name or not purpose:
        raise ValueError("AI 生成的技能草案缺少名称或用途，请重试")
    out = {
        "name": name,
        "purpose": purpose,
        "when_to_use": str(data.get("when_to_use") or "").strip()[:300],
    }
    for k in LIST_FIELDS:
        out[k] = _as_list(data.get(k))[:16]
    return out


def generate_draft(idea: str) -> dict:
    idea = (idea or "").strip()
    if len(idea) < 8:
        raise ValueError("请用至少 8 个字描述您想要的新技能，例如：帮我检查无障碍设计要点并输出清单")
    if len(idea) > MAX_IDEA:
        raise ValueError(f"描述请控制在 {MAX_IDEA} 字以内")
    candidates = models.secret_models_for_role("text")
    if not candidates:
        raise ValueError("尚未配置文本模型，请先到“模型设置”添加并测试连接")
    system = (
        "你是建筑工作室的技能设计助手。请把主创的想法整理成一张可复用的“技能草案”，只输出 JSON 对象，不要 Markdown 代码块或解释。\n"
        "字段：name（简短技能名）、purpose（解决什么问题）、when_to_use（什么时候用）、"
        "inputs（需要用户提供什么，字符串数组）、steps（执行步骤，字符串数组，3~6 步）、"
        "outputs（交付物，字符串数组）、rules（必须遵守的规则，字符串数组）、"
        "boundaries（不能替用户做什么、需用户确认的事项，字符串数组）。\n"
        "要求：中文、具体可执行、不夸大；必须体现“AI 只做辅助、关键结论需用户确认”；不编造不存在的自动执行能力。"
    )
    out = gateway.chat_with_fallback(
        "text",
        [{"role": "system", "content": system}, {"role": "user", "content": idea}],
        candidates, max_tokens=4096,
    )
    parsed = _parse_skill(out.get("content") or "")
    draft = {
        "id": "sf" + uuid.uuid4().hex[:8],
        **parsed,
        "label": LABEL_PENDING,
        "edited": False,
        "model_name": out.get("model_name") or out.get("model") or "",
        "created_at": now_text(),
        "updated_at": now_text(),
    }
    with _LOCK:
        drafts = _load_list(DRAFTS_FILE, "drafts")
        drafts.append(draft)
        _save_list(DRAFTS_FILE, "drafts", drafts[-30:])
    return get_state()


def update_draft(draft_id: str, payload: dict) -> dict:
    payload = dict(payload or {})
    with _LOCK:
        drafts = _load_list(DRAFTS_FILE, "drafts")
        target = next((d for d in drafts if d.get("id") == draft_id), None)
        if not target:
            raise ValueError("技能草案不存在，可能已经确认或删除")
        if payload.get("name") is not None and str(payload["name"]).strip():
            target["name"] = str(payload["name"]).strip()[:60]
        if payload.get("purpose") is not None and str(payload["purpose"]).strip():
            target["purpose"] = str(payload["purpose"]).strip()[:600]
        if payload.get("when_to_use") is not None:
            target["when_to_use"] = str(payload["when_to_use"]).strip()[:300]
        for k in LIST_FIELDS:
            if payload.get(k) is not None:
                target[k] = _as_list(payload[k])[:16]
        target["edited"] = True
        target["updated_at"] = now_text()
        _save_list(DRAFTS_FILE, "drafts", drafts)
    return get_state()


def discard_draft(draft_id: str) -> dict:
    with _LOCK:
        drafts = [d for d in _load_list(DRAFTS_FILE, "drafts") if d.get("id") != draft_id]
        _save_list(DRAFTS_FILE, "drafts", drafts)
    return get_state()


def confirm_draft(draft_id: str, payload: dict | None = None) -> dict:
    payload = dict(payload or {})
    with _LOCK:
        drafts = _load_list(DRAFTS_FILE, "drafts")
        target = next((d for d in drafts if d.get("id") == draft_id), None)
        if not target:
            raise ValueError("技能草案不存在，可能已经确认或删除")
        merged = {**target, **{k: v for k, v in payload.items() if v is not None}}
        if not str(merged.get("name") or "").strip() or not str(merged.get("purpose") or "").strip():
            raise ValueError("技能名称和用途不能为空")
        custom = _load_list(CUSTOM_FILE, "skills")
        skill = {
            "id": "sk" + uuid.uuid4().hex[:8],
            "name": str(merged["name"]).strip()[:60],
            "purpose": str(merged["purpose"]).strip()[:600],
            "when_to_use": str(merged.get("when_to_use") or "").strip()[:300],
            **{k: _as_list(merged.get(k))[:16] for k in LIST_FIELDS},
            "label": LABEL_CONFIRMED,
            "enabled": True,
            "note": "自定义技能已入库；自动执行将在技能接入工作流后启用。",
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        custom.append(skill)
        _save_list(CUSTOM_FILE, "skills", custom)
        drafts = [d for d in drafts if d.get("id") != draft_id]
        _save_list(DRAFTS_FILE, "drafts", drafts)
    return {"skill": _public(skill), **get_state()}


def delete_custom(skill_id: str) -> dict:
    with _LOCK:
        custom = [s for s in _load_list(CUSTOM_FILE, "skills") if s.get("id") != skill_id]
        _save_list(CUSTOM_FILE, "skills", custom)
    return get_state()
