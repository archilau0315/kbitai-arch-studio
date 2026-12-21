"""AI 员工对话记录：自动带入项目上下文，回复一律标为“AI 建议（待确认）”。"""
from __future__ import annotations

import threading
from pathlib import Path

from . import gateway, intents, models, projects, refcards, roles, sessions
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
CHAT_REL = "studio/chat.json"
MAX_HISTORY = 60


def _chat_path(project_dir: Path) -> Path:
    return project_dir / CHAT_REL


def _load(project_dir: Path) -> dict:
    data = read_json(_chat_path(project_dir), None)
    if not isinstance(data, dict):
        data = {"messages": []}
    data.setdefault("messages", [])
    return data


def load_messages(project_id: str) -> dict:
    root = projects.project_root(project_id)
    with _LOCK:
        data = _load(root)
    return {"messages": data.get("messages", [])}


def build_context(project_id: str) -> str:
    """从已生成的项目文件里提取精简摘要，避免把全部内容塞给模型。"""
    root = projects.project_root(project_id)
    detail = projects.get_project(project_id)
    lines = [f"项目名称：{detail.get('name', project_id)}"]
    analysis = read_json(root / "analysis" / "brief_analysis.json", None)
    if isinstance(analysis, dict):
        meta = analysis.get("meta") or {}
        ind = analysis.get("indicators") or {}
        if meta.get("project_name"):
            lines.append(f"项目名：{meta['project_name']}")
        for key, label, unit in (
            ("site_area_sqm", "用地面积", "㎡"),
            ("gfa_target_sqm", "计容建筑面积", "㎡"),
            ("far_max", "容积率上限", ""),
            ("coverage_max", "密度上限", ""),
            ("height_limit_m", "限高", "m"),
            ("green_min", "绿地率下限", ""),
        ):
            if ind.get(key) is not None:
                lines.append(f"{label}：{ind[key]}{(' ' + unit) if unit else ''}")
        oq = analysis.get("open_questions") or []
        if oq:
            parts = []
            for x in oq[:5]:
                q = x.get("question", "") if isinstance(x, dict) else str(x)
                if q:
                    parts.append(str(q)[:60])
            if parts:
                lines.append("待确认问题：" + "；".join(parts))
    strategy = read_json(root / "strategy" / "strategy.json", None)
    if isinstance(strategy, dict):
        vision = strategy.get("vision") or strategy.get("positioning")
        if vision:
            lines.append(f"当前设计愿景（待用户确认）：{str(vision)[:160]}")
    steps = detail.get("steps") or []
    done = [f"{s['name']}（{s['label']}）" for s in steps if s.get("has_output")]
    if done:
        lines.append("已有成果状态：" + "；".join(done))
    intent_line = intents.context_line(project_id)
    if intent_line:
        lines.append(intent_line)
    ref_line = refcards.context_line(project_id)
    if ref_line:
        lines.append(ref_line)
    from . import skillfactory

    skill_line = skillfactory.context_line()
    if skill_line:
        lines.append(skill_line)
    try:
        from . import board

        board_line = board.context_line(project_id)
        if board_line:
            lines.append(board_line)
    except Exception:
        pass
    lines.append(f"最终成果状态：{detail.get('final_label', 'AI 建议（待确认）')}")
    text = "\n".join(lines)
    return text[:2400]


def send_message(project_id: str, role_id: str, text: str) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("请先输入想对 AI 员工说的话")
    if len(text) > 4000:
        raise ValueError("单条消息请控制在 4000 字以内")
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    role = roles.get_role(role_id)
    candidates = models.secret_models_for_role("text")
    if not candidates:
        raise ValueError("尚未配置文本模型。请先到“模型设置”添加并测试连接，再来对话。")
    with _LOCK:
        data = _load(root)
        history = list(data.get("messages", []))
    context = build_context(project_id)
    system = roles.system_prompt(role["id"], context)
    api_messages = [{"role": "system", "content": system}]
    for m in history[-12:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            api_messages.append({"role": m["role"], "content": str(m["content"])[:3000]})
    api_messages.append({"role": "user", "content": text})
    out = gateway.chat_with_fallback("text", api_messages, candidates, max_tokens=2048)

    user_msg = {
        "id": "u" + now_text().replace("-", "").replace(":", "").replace(" ", "")[-12:] + "u",
        "role": "user", "content": text, "at": now_text(), "label": "用户输入",
    }
    ai_msg = {
        "id": "a" + now_text().replace("-", "").replace(":", "").replace(" ", "")[-12:] + "a",
        "role": "assistant", "content": out.get("content") or "（模型返回了空内容，请重试或换一个模型）",
        "at": now_text(), "label": "AI 建议（待确认）",
        "role_id": role["id"], "role_name": role["name"],
        "model_name": out.get("model_name") or out.get("model") or "",
    }
    with _LOCK:
        data = _load(root)
        msgs = list(data.get("messages", []))
        msgs.extend([user_msg, ai_msg])
        data["messages"] = msgs[-MAX_HISTORY:]
        data["updated_at"] = now_text()
        write_json(_chat_path(root), data)
        return {"messages": data["messages"], "reply": ai_msg, "context_used": context}
