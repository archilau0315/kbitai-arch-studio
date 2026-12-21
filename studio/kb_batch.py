"""知识草稿批量确认：逐条复用单条确认逻辑，单条失败不影响其余，最后汇总结果。"""

from . import knowledge


def _pick(ids) -> list[str]:
    picked: list[str] = []
    for raw in ids or []:
        key = str(raw or "").strip()
        if key and key not in picked:
            picked.append(key)
    return picked


def confirm_batch(ids, folder_id: str = "") -> dict:
    picked = _pick(ids)
    if not picked:
        raise ValueError("请先勾选要确认的草稿")
    done, failed = 0, []
    for key in picked:
        try:
            knowledge.confirm_draft(key, {"folder_id": folder_id} if folder_id else None)
            done += 1
        except Exception as exc:  # 单条失败不阻断其余条目
            failed.append({"id": key, "error": str(exc)})
    return {"confirmed": done, "failed": failed, **knowledge.get_state()}


def discard_batch(ids) -> dict:
    picked = _pick(ids)
    if not picked:
        raise ValueError("请先勾选要删除的草稿")
    done = 0
    for key in picked:
        try:
            knowledge.discard_draft(key)
            done += 1
        except Exception:
            continue
    return {"discarded": done, **knowledge.get_state()}
