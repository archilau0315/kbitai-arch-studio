"""讨论纪要：AI 生成草稿（AI 建议）→ 用户可编辑 → 用户确认后才写入项目正式文件。"""
from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

from . import chat, gateway, models, projects
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
DRAFT_REL = "studio/minutes_draft.json"
DECISIONS_REL = "studio/decisions"
LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"


def _draft_path(root: Path) -> Path:
    return root / DRAFT_REL


def _load_draft(root: Path) -> dict | None:
    data = read_json(_draft_path(root), None)
    if isinstance(data, dict) and isinstance(data.get("draft"), dict):
        d = data["draft"]
        if d.get("content"):
            return d
    return None


def _save_draft(root: Path, draft: dict | None) -> None:
    write_json(_draft_path(root), {"draft": draft, "updated_at": now_text()})


def _confirmed_list(project_id: str, root: Path) -> list[dict]:
    folder = root / DECISIONS_REL
    if not folder.exists():
        return []
    items = []
    for p in sorted(folder.glob("minutes_*.md"), key=lambda x: x.name, reverse=True):
        items.append({
            "name": p.name,
            "title": "主创讨论纪要",
            "at": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "url": f"/files/{project_id}/{DECISIONS_REL}/{p.name}",
            "label": LABEL_CONFIRMED,
        })
    return items


def get_state(project_id: str) -> dict:
    root = projects.project_root(project_id)
    with _LOCK:
        draft = _load_draft(root)
        confirmed = _confirmed_list(project_id, root)
    return {"draft": draft, "confirmed": confirmed, "label_pending": LABEL_PENDING, "label_confirmed": LABEL_CONFIRMED}


def generate_draft(project_id: str) -> dict:
    """读取当前项目对话，让文本模型整理成纪要草稿；只存草稿，不写入正式成果。"""
    root = projects.project_root(project_id)
    msgs = chat.load_messages(project_id).get("messages", [])
    if not msgs:
        raise ValueError("还没有对话内容，请先在右侧和 AI 员工讨论几句，再整理纪要。")
    candidates = models.secret_models_for_role("text")
    if not candidates:
        raise ValueError("尚未配置文本模型，请先到“模型设置”添加可用模型。")
    context = chat.build_context(project_id)
    talk = []
    for m in msgs[-30:]:
        who = "主创（用户）" if m.get("role") == "user" else (m.get("role_name") or "AI 员工")
        talk.append(f"{who}：{str(m.get('content') or '')[:1500]}")
    system = (
        "你是 KbitAI Studio 的会议纪要整理助手，只负责把主创设计师与 AI 员工的讨论整理成简洁纪要，供主创确认。\n"
        "必须遵守：\n"
        "1. 只是 AI 建议，不能替用户做决定；不要编造讨论中未出现的内容。\n"
        "2. 用中文输出，使用以下结构：\n"
        "一、讨论议题\n二、各方建议要点\n三、分歧、风险与待核实事项\n四、需要主创拍板的事项\n五、下一步建议\n"
        "3. 末尾单独一行写：以上为 AI 建议，需主创确认后生效。\n"
    )
    user_prompt = (
        (f"项目背景：\n{context}\n\n" if context else "")
        + "以下是讨论记录：\n" + "\n".join(talk)
    )
    out = gateway.chat_with_fallback(
        "text",
        [{"role": "system", "content": system}, {"role": "user", "content": user_prompt}],
        candidates, max_tokens=4096,
    )
    content = (out.get("content") or "").strip()
    if not content:
        raise ValueError("模型没有返回纪要内容，请重试或切换备用模型。")
    draft = {
        "id": "d" + datetime.now().strftime("%Y%m%d%H%M%S"),
        "content": content,
        "label": LABEL_PENDING,
        "edited": False,
        "model_name": out.get("model_name") or out.get("model") or "",
        "created_at": now_text(),
        "updated_at": now_text(),
    }
    with _LOCK:
        _save_draft(root, draft)
    return get_state(project_id)


def save_draft(project_id: str, content: str) -> dict:
    """保存用户手动修改后的草稿；仍保持“AI 建议（待确认）”状态。"""
    content = (content or "").strip()
    if not content:
        raise ValueError("纪要不为空，请先填写内容")
    root = projects.project_root(project_id)
    with _LOCK:
        draft = _load_draft(root) or {
            "id": "d" + datetime.now().strftime("%Y%m%d%H%M%S"),
            "model_name": "", "created_at": now_text(),
        }
        draft.update({
            "content": content, "label": LABEL_PENDING, "edited": True, "updated_at": now_text(),
        })
        _save_draft(root, draft)
    return get_state(project_id)


def confirm_draft(project_id: str, content: str = "") -> dict:
    """用户确认后才写入项目正式文件（studio/decisions/minutes_*.md）。"""
    root = projects.project_root(project_id)
    detail = projects.get_project(project_id)
    with _LOCK:
        draft = _load_draft(root)
        final_text = (content or (draft or {}).get("content") or "").strip()
        if not final_text:
            raise ValueError("还没有纪要内容，请先生成或填写纪要草稿")
        folder = root / DECISIONS_REL
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = folder / f"minutes_{stamp}.md"
        n = 2
        while target.exists():
            target = folder / f"minutes_{stamp}-{n}.md"
            n += 1
        md = (
            "# 主创讨论纪要\n\n"
            f"- 项目：{detail.get('name', project_id)}\n"
            f"- 确认状态：{LABEL_CONFIRMED}\n"
            f"- 确认时间：{now_text()}\n"
            "- 说明：内容由 AI 员工根据讨论整理（AI 建议），经主创确认后写入项目正式文件。\n\n"
            "---\n\n" + final_text + "\n"
        )
        target.write_text(md, encoding="utf-8")
        _save_draft(root, None)
    return get_state(project_id)
