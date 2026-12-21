"""待我确认收件箱：把分散在四处的“等您拍板”事项聚合成一个只读视图，不改任何数据。"""
from __future__ import annotations

from . import board, knowledge, projects, skillfactory, tasks, templates


def _step_name(pid: str, step_id: str) -> str:
    if not step_id:
        return ""
    try:
        detail = projects.get_project(pid)
    except Exception:
        return step_id
    for s in detail.get("steps") or []:
        if s.get("id") == step_id:
            return str(s.get("name") or step_id)
    return step_id


def _confirms() -> list[dict]:
    """工作台里正在等您确认的步骤（跨项目）。"""
    items: list[dict] = []
    for p in projects.list_projects():
        pid = p["id"]
        task = tasks.active_task_for_project(pid) or {}
        if task.get("status") != "awaiting_confirmation":
            continue
        step_id = str(task.get("pending_step") or task.get("current_step") or "")
        items.append({
            "project_id": pid,
            "project_name": p.get("name") or pid,
            "step_id": step_id,
            "step_name": _step_name(pid, step_id),
            "at": task.get("updated_at") or "",
        })
    return items


def _cards_of(pid: str) -> list[dict]:
    try:
        return board.board_view(pid).get("cards") or []
    except Exception:
        return []


def _opinions() -> list[dict]:
    """画布上还没标为已解决的意见（跨项目），带上首张卡片便于点开就定位。"""
    items: list[dict] = []
    for p in projects.list_projects():
        pid = p["id"]
        rows = [c for c in _cards_of(pid) if c.get("type") == "opinion" and c.get("status") != "resolved"]
        if rows:
            items.append({
                "project_id": pid,
                "project_name": p.get("name") or pid,
                "count": len(rows),
                "card": str(rows[0].get("id") or ""),
                "text": str(rows[0].get("text") or "")[:40],
            })
    return items


def _replies() -> list[dict]:
    """画布上 AI 已回复、等您确认的建议（跨项目）。"""
    items: list[dict] = []
    for p in projects.list_projects():
        pid = p["id"]
        rows = [c for c in _cards_of(pid) if c.get("type") == "reply" and c.get("status") == "pending"]
        if rows:
            items.append({
                "project_id": pid,
                "project_name": p.get("name") or pid,
                "count": len(rows),
                "card": str(rows[0].get("id") or ""),
                "text": str(rows[0].get("text") or "")[:40],
            })
    return items


def _finals() -> list[dict]:
    """全部步骤已跑完、成果还没被您确认的项目（终审也是审核节点）。"""
    items: list[dict] = []
    for p in projects.list_projects():
        if p.get("final_confirmed"):
            continue
        task = tasks.active_task_for_project(p["id"]) or {}
        if task.get("status") != "done":
            continue
        items.append({
            "project_id": p["id"],
            "project_name": p.get("name") or p["id"],
            "at": task.get("updated_at") or "",
        })
    return items


def _count(state: dict, key: str) -> int:
    try:
        return len(state.get(key) or [])
    except Exception:
        return 0


def _drafts() -> dict:
    """知识库 / 模板 / 技能三类 AI 草稿（都还没入库或启用）。"""
    try:
        kb = _count(knowledge.get_state(), "drafts")
    except Exception:
        kb = 0
    try:
        tpl = _count(templates.get_state(), "drafts")
    except Exception:
        tpl = 0
    try:
        sf = _count(skillfactory.get_state(), "drafts")
    except Exception:
        sf = 0
    return {"kb": kb, "template": tpl, "skill": sf}


def snapshot() -> dict:
    confirms = _confirms()
    opinions = _opinions()
    replies = _replies()
    finals = _finals()
    drafts = _drafts()
    total = (
        len(confirms)
        + sum(o["count"] for o in opinions)
        + sum(r["count"] for r in replies)
        + len(finals)
        + drafts["kb"] + drafts["template"] + drafts["skill"]
    )
    return {
        "confirms": confirms,
        "opinions": opinions,
        "replies": replies,
        "finals": finals,
        "drafts": drafts,
        "total": total,
    }
