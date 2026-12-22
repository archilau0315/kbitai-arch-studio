"""画布技能节点：手动触发既有单步任务，保留原确认门与运行对账。"""
from __future__ import annotations

from . import board, skills, tasks
from .store import now_text


def _source_card(cards: list[dict], card_id: str) -> dict:
    source = next((c for c in cards if c.get("id") == card_id
                   and c.get("type") == "reference" and c.get("ref_kind") == "skill"), None)
    if not source:
        raise ValueError("技能节点不存在，请刷新后重试")
    return source


def run_skill(project_id: str, card_id: str) -> dict:
    """只启动当前技能；任务状态与步骤成果仍由原任务系统统一管理。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
        source = _source_card(cards, card_id)
        step_id = str(source.get("ref_id") or "")
        info = next((s for s in skills.list_skills() if s.get("id") == step_id), None)
        if not info:
            raise ValueError("没有可运行的技能，请刷新资产面板后重试")
        if not info.get("available"):
            raise ValueError("技能引擎不可用，请先在环境自检中修复")
        task = tasks.start_step(project_id, step_id, {})
        source["label"] = "技能节点"
        source["run_count"] = int(source.get("run_count") or 0) + 1
        source["last_task_id"] = task["id"]
        source["last_run_at"] = now_text()
        source["updated_at"] = source["last_run_at"]
        board._save(root, cards)
    return board._result(cards, card=source, task=task)
