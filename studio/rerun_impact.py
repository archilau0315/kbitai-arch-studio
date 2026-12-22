"""重跑前的影响范围：说清会重新生成什么、你的东西保留多少，再让用户自己决定。

原则：用户手改与手改成果存放在覆盖区，重跑只重新生成 AI 原文件，不会静默冲掉用户版本。
"""

from . import board, board_output, rerun_snapshot, skills, tasks

BLOCK_HINT = "当前还有任务在跑或等您确认，请先确认或停止，再重跑单步"
BUSY = ("queued", "running", "awaiting_confirmation")


def impact(project_id: str, step_id: str) -> dict:
    """返回这一步重跑会动到什么、哪些用户内容会被保留。只读，不改任何东西。"""
    info = skills.skill_info(step_id)
    if not info:
        raise ValueError("没有这个步骤")
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    cards = board._load(root)
    outputs = board_output.list_outputs(project_id).get("items") or []
    current = tasks.active_task_for_project(project_id)
    edited = [c for c in cards if c.get("edited")]
    merged = [c for c in cards if c.get("merged_from")]
    pending = [c for c in cards if c.get("type") == "candidate" and not c.get("adopted_candidate")]
    adopted = [c for c in cards if c.get("adopted_candidate")]
    manual = [o for o in outputs if o.get("overridden")]
    backup = rerun_snapshot.plan(project_id, step_id)
    latest = (rerun_snapshot.list_snapshots(project_id, step_id) or [None])[0]
    return {
        "step": {"id": step_id, "name": str(info.get("name") or step_id)},
        "blocked": BLOCK_HINT if (current and current.get("status") in BUSY) else "",
        "counts": {
            "outputs": len(outputs),
            "outputs_manual": len(manual),
            "cards": len(cards),
            "cards_edited": len(edited),
            "cards_merged": len(merged),
            "candidates_pending": len(pending),
            "candidates_adopted": len(adopted),
        },
        "keep_names": [str(o.get("title") or "") for o in manual][:5],
        "card_names": [str(c.get("title") or c.get("text") or "")[:24] for c in edited][:5],
        "backup": {"will_backup": backup["count"], "names": backup["files"][:3], "latest": latest},
    }
