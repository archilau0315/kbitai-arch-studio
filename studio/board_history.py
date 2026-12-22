"""画布操作历史：每次改动前留一份快照（卡片 + 箭头），可撤销/重做，最多 30 步。"""
from __future__ import annotations

import threading

from . import board, board_arrows, projects
from .store import now_text, read_json, write_json

HISTORY_REL = "studio/board_history.json"
MAX_STEPS = 30
_LOCK = threading.RLock()

# 路径关键词 → 人话标签（按顺序匹配，越具体越靠前）
RULES = (
    ("/zoom", "局部放大"),
    ("/redraw", "局部重绘"),
    ("/receipt/confirm", "确认回执"),
    ("/receipt", "AI 回执"),
    ("/ask", "请 AI 回应"),
    ("/intent", "加为主创约束"),
    ("/undispatch", "撤回交办"),
    ("/dispatch", "交给工作台"),
    ("/confirm", "确认采用"),
    ("/resolve", "标记已解决"),
    ("/move", "移动卡片"),
    ("/arrow", "画布箭头"),
    ("/group", "方案分区"),
    ("/layout", "一键整理"),
    ("/images", "铺图片上画布"),
    ("/templates", "挂模板卡"),
    ("/refcards", "挂解读卡"),
    ("/cards", "增删或修改卡片"),
)


def label_of(method: str, path: str) -> str:
    """把“哪个接口被调用”翻成人能看的一步操作名。"""
    text = "/" + str(path or "").strip("/")
    for key, label in RULES:
        if key in text:
            return label
    return "画布改动"


def _root(project_id: str):
    return projects.project_root(project_id)


def _load(root) -> dict:
    data = read_json(root / HISTORY_REL, None)
    if isinstance(data, dict) and isinstance(data.get("undo"), list):
        return {"undo": data["undo"], "redo": data.get("redo") or []}
    return {"undo": [], "redo": []}


def _save(root, data: dict) -> None:
    write_json(root / HISTORY_REL, {"undo": data["undo"][-MAX_STEPS:], "redo": data["redo"][-MAX_STEPS:],
                                    "updated_at": now_text()})


def snapshot(project_id: str) -> dict:
    """当前画布快照：撤销时用它整份还原。"""
    return {"cards": board.list_cards(project_id), "arrows": board_arrows.list_arrows(project_id)}


def record(project_id: str, label: str, snap: dict) -> None:
    """改动成功后记一步；新改动会清掉“重做”分支。"""
    root = _root(project_id)
    if not root.exists() or not isinstance(snap, dict):
        return
    with _LOCK:
        data = _load(root)
        data["undo"].append({"label": label or "画布改动", "at": now_text(),
                             "cards": snap.get("cards") or [], "arrows": snap.get("arrows") or []})
        data["redo"] = []
        _save(root, data)


def state(project_id: str) -> dict:
    """给界面看的历史状态：能否撤销/重做 + 最近几步。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        data = _load(root)
    items = [{"label": s.get("label", ""), "at": s.get("at", "")} for s in reversed(data["undo"])][:12]
    return {"can_undo": bool(data["undo"]), "can_redo": bool(data["redo"]),
            "undo_label": (data["undo"][-1] or {}).get("label", "") if data["undo"] else "",
            "redo_label": (data["redo"][-1] or {}).get("label", "") if data["redo"] else "",
            "items": items}


def _restore(project_id: str, step: dict) -> dict:
    board.replace_cards(project_id, step.get("cards") or [])
    board_arrows.replace_arrows(project_id, step.get("arrows") or [])
    data = board.board_view(project_id)
    data["history"] = state(project_id)
    return data


def undo(project_id: str) -> dict:
    """退回到上一次改动之前；当前状态压进“重做”。"""
    root = _root(project_id)
    with _LOCK:
        data = _load(root)
        if not data["undo"]:
            raise ValueError("没有可撤销的操作了")
        step = data["undo"].pop()
        now = snapshot(project_id)
        data["redo"].append({"label": step.get("label", ""), "at": now_text(),
                             "cards": now["cards"], "arrows": now["arrows"]})
        _save(root, data)
    out = _restore(project_id, step)
    out["history"]["undone"] = step.get("label", "")
    return out


def redo(project_id: str) -> dict:
    """把刚撤销的那一步再做一次。"""
    root = _root(project_id)
    with _LOCK:
        data = _load(root)
        if not data["redo"]:
            raise ValueError("没有可重做的操作了")
        step = data["redo"].pop()
        now = snapshot(project_id)
        data["undo"].append({"label": step.get("label", ""), "at": now_text(),
                             "cards": now["cards"], "arrows": now["arrows"]})
        _save(root, data)
    out = _restore(project_id, step)
    out["history"]["redone"] = step.get("label", "")
    return out
