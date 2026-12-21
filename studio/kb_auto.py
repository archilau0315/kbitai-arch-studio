"""导入资料自动入库：可直接用的卡片直接进知识库（标 AI 建议待确认），其余留草稿。"""
from __future__ import annotations

from . import kbdedupe, knowledge

AUTO_SOURCE_TYPE = "AI 自动入库，待确认"
MIN_SUMMARY = 24
MIN_TITLE = 4


def intake(text: str, source_name: str = "", folder_id: str = "", drafts_only: bool = False) -> dict:
    """一次导入的总入口：只有“自动入库”才做重复判断，谨慎模式允许对同一份资料再出草稿。"""
    body = (text or "").strip()
    text_hash = kbdedupe.text_hash(body) if body else ""
    if text_hash and not drafts_only:
        dup = kbdedupe.find(text_hash)
        if dup:
            return {"auto_added": [], "auto_kept": 0, "duplicate": True,
                    "message": kbdedupe.message(dup), **knowledge.get_state()}
    before = new_draft_ids()
    state = knowledge.extract_drafts(body, source_name, folder_id)
    if drafts_only:
        return {"auto_added": [], "auto_kept": 0, **state}
    out = auto_intake(state, before)
    if text_hash and out.get("auto_added"):
        kbdedupe.mark(text_hash, source_name, len(out["auto_added"]))
    return out


def _auto_ok(draft: dict) -> bool:
    """置信度低、摘要或标题太短的卡片不自动入库，留作草稿让用户细看。"""
    if str(draft.get("confidence") or "").strip().lower() == "low":
        return False
    summary = str(draft.get("summary") or "").strip()
    title = str(draft.get("title") or "").strip()
    return len(summary) >= MIN_SUMMARY and len(title) >= MIN_TITLE


def auto_intake(state: dict, before: set[str]) -> dict:
    """把本次新生成、且够完整的草稿直接确认入库，返回新增条目与保留草稿数。"""
    added: list[str] = []
    kept = 0
    for draft in state.get("drafts") or []:
        key = str(draft.get("id") or "")
        if not key or key in before:
            continue
        if not _auto_ok(draft):
            kept += 1
            continue
        try:
            res = knowledge.confirm_draft(key, None, AUTO_SOURCE_TYPE)
            entry_id = str((res.get("entry") or {}).get("id") or "")
            if entry_id:
                added.append(entry_id)
            else:
                kept += 1
        except Exception:
            kept += 1
    # 重复导入等提示要带回去，否则前端看不到“不再重复入库”的说明
    extra = {k: v for k, v in state.items() if k in ("duplicate", "message")}
    return {**knowledge.get_state(), **extra, "auto_added": added, "auto_kept": kept}


def revoke(ids) -> dict:
    """撤销本次自动入库：删掉这批条目，草稿不恢复（导入内容仍在来源资料里）。"""
    picked = [str(i).strip() for i in (ids or []) if str(i or "").strip()]
    if not picked:
        raise ValueError("没有可撤回的知识，请刷新页面后重试")
    done = 0
    for entry_id in dict.fromkeys(picked):
        try:
            knowledge.delete_entry(entry_id)
            done += 1
        except Exception:
            continue
    return {"revoked": done, **knowledge.get_state()}


def new_draft_ids() -> set[str]:
    """导入前先取草稿 id 快照，用于分辨本次新增的草稿。"""
    return {str(d.get("id") or "") for d in (knowledge.get_state().get("drafts") or [])}
