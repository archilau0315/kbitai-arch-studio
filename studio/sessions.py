"""项目的工作室会话记录：保存确认状态、项目名称与最近任务。"""
from __future__ import annotations

import threading
from pathlib import Path

from .paths import BRIEF_REL, SESSION_REL
from .skills import (
    LABEL_CONFIRMED,
    LABEL_FAILED,
    LABEL_NOT_STARTED,
    LABEL_PENDING,
    LABEL_REJECTED,
    SKILLS,
    step_has_output,
)
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()


def session_path(project_dir: Path) -> Path:
    return project_dir / SESSION_REL


def default_session(project_id: str, name: str) -> dict:
    return {
        "project_id": project_id,
        "name": name,
        "created_at": now_text(),
        "updated_at": now_text(),
        "brief_file": BRIEF_REL,
        "confirmations": {},
        "final_confirmed": False,
        "final_confirmed_at": "",
        "last_task": None,
    }


def load_session(project_id: str, project_dir: Path, name: str = "") -> dict:
    with _LOCK:
        data = read_json(session_path(project_dir), None)
        if not isinstance(data, dict):
            data = default_session(project_id, name or project_id)
            write_json(session_path(project_dir), data)
        data.setdefault("confirmations", {})
        data.setdefault("final_confirmed", False)
        data.setdefault("last_task", None)
        if name and not data.get("name"):
            data["name"] = name
        return data


def save_session(project_dir: Path, session: dict) -> None:
    with _LOCK:
        session["updated_at"] = now_text()
        write_json(session_path(project_dir), session)


def label_for(status: str) -> str:
    return {
        "confirmed": LABEL_CONFIRMED,
        "rejected": LABEL_REJECTED,
        "failed": LABEL_FAILED,
        "pending": LABEL_PENDING,
        "running": LABEL_PENDING,
        "done": LABEL_PENDING,
        "cancelled": "已取消（未生效）",
        "not_started": LABEL_NOT_STARTED,
    }.get(status, LABEL_NOT_STARTED)


def set_step(project_dir: Path, session: dict, step_id: str, status: str, **extra) -> None:
    item = {"status": status, "label": label_for(status), "at": now_text()}
    item.update(extra)
    session.setdefault("confirmations", {})[step_id] = item
    save_session(project_dir, session)


def step_view(project_dir: Path, session: dict, step: dict) -> dict:
    """给界面用的单个步骤状态（含 AI 建议标签与是否有产出）。"""
    sid = step["id"]
    conf = (session.get("confirmations") or {}).get(sid) or {}
    has_output = step_has_output(project_dir, sid)
    status = conf.get("status")
    if not status:
        status = "pending" if has_output else "not_started"
        if sid == "check":
            status = "pending" if step_has_output(project_dir, "present") and step_has_output(project_dir, "canvas") else "not_started"
    if sid == "check":
        if session.get("final_confirmed") and status in ("pending", "confirmed", "done"):
            status = "confirmed"
    elif session.get("final_confirmed") and status in ("pending", "confirmed", "done") and has_output:
        status = "confirmed"
    label = LABEL_CONFIRMED if status == "confirmed" else label_for(status)
    return {
        "id": sid,
        "name": step["name"],
        "order": step["order"],
        "desc": step["desc"],
        "gate": bool(step.get("gate")),
        "status": status,
        "label": label,
        "has_output": has_output,
        "comment": conf.get("comment", ""),
        "at": conf.get("at", ""),
    }


def build_steps_view(project_dir: Path, session: dict) -> list[dict]:
    return [step_view(project_dir, session, s) for s in SKILLS]
