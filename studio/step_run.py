"""步骤运行对账：运行前记下画布交办的要求，运行后算出产出到底变了什么。

只记录事实，不评判好坏；不覆盖任何成果文件，也不改 V1 命令行的调用方式。
"""
from __future__ import annotations

import threading
from pathlib import Path

from . import board, board_links, projects
from .skills import SKILL_MAP
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
RUNS_REL = "studio/step_runs.json"
REQ_REL = "studio/step_requirements"


def _path(root: Path) -> Path:
    return root / RUNS_REL


def _load(root: Path) -> dict:
    data = read_json(_path(root), None)
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("steps"), dict):
        data["steps"] = {}
    return data


def _save(root: Path, data: dict) -> None:
    data["updated_at"] = now_text()
    write_json(_path(root), data)


def _outputs(root: Path, step_id: str) -> dict:
    """按该步骤登记的输出路径（支持通配）取“文件大小 + 修改时间”快照。"""
    out: dict[str, list] = {}
    for pattern in SKILL_MAP.get(step_id, {}).get("outputs", []):
        try:
            files = list(root.glob(pattern))
        except (OSError, ValueError):
            continue
        for file in files:
            try:
                if not file.is_file():
                    continue
                st = file.stat()
            except OSError:
                continue
            if st.st_size <= 0:
                continue
            out[file.relative_to(root).as_posix()] = [st.st_size, int(st.st_mtime)]
    return out


def _diff(before: dict, after: dict) -> tuple[list[dict], list[dict]]:
    changed = []
    for rel, meta in after.items():
        old = before.get(rel)
        if old is None:
            changed.append({"path": rel, "kind": "added"})
        elif old != meta:
            changed.append({"path": rel, "kind": "updated"})
    removed = [{"path": rel, "kind": "removed"} for rel in before if rel not in after]
    return changed, removed


def _requirements(project_id: str, step_id: str) -> list[dict]:
    """取出这一步当前挂着的画布意见（对账用快照，之后被清除也不影响）。"""
    try:
        items = board.step_notes(project_id).get(step_id) or []
    except (ValueError, OSError):
        return []
    return [
        {
            "card_id": str(n.get("card_id") or ""),
            "text": str(n.get("text") or "")[:300],
            "ref_title": str(n.get("ref_title") or ""),
        }
        for n in items
    ]


def _write_requirements(root: Path, step_id: str, step_name: str, items: list[dict], task_id: str) -> str:
    """把这次要带上执行的要求清单落成一份可读文件，运行前后都能核对。"""
    folder = root / REQ_REL
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{step_id}.md"
    lines = [
        f"# 本次执行要求 · {step_name}",
        "",
        f"- 时间：{now_text()}",
        f"- 任务：{task_id or '手动执行'}",
        f"- 条数：{len(items)}",
        "",
    ]
    if items:
        for idx, item in enumerate(items, 1):
            ref = f"（关联：{item['ref_title']}）" if item.get("ref_title") else ""
            lines.append(f"{idx}. {item['text']}{ref}")
    else:
        lines.append("（本次没有画布交办的要求）")
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return file.relative_to(root).as_posix()


def public(record: dict) -> dict:
    return {k: v for k, v in (record or {}).items() if k != "baseline"}


def begin(project_id: str, step_id: str, task_id: str = "") -> dict:
    """运行前：记下要求清单快照与产出基线。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    step = SKILL_MAP.get(step_id) or {}
    items = _requirements(project_id, step_id)
    req_rel = _write_requirements(root, step_id, step.get("name") or step_id, items, task_id)
    record = {
        "step_id": step_id,
        "step_name": step.get("name") or step_id,
        "task_id": task_id,
        "status": "running",
        "started_at": now_text(),
        "finished_at": "",
        "requirement_count": len(items),
        "requirements": items,
        "requirements_file": req_rel,
        "baseline": _outputs(root, step_id),
        "changed": [],
        "removed": [],
        "added": 0,
        "updated": 0,
    }
    with _LOCK:
        data = _load(root)
        data["steps"][step_id] = record
        _save(root, data)
    return public(record)


def finish(project_id: str, step_id: str, status: str = "done") -> dict:
    """运行后：按登记的输出算清楚这次新增/更新了哪些文件。"""
    root = projects.project_root(project_id)
    if not root.exists():
        return {}
    with _LOCK:
        data = _load(root)
        record = data["steps"].get(step_id) or {}
        if not record:
            return {}
        changed, removed = _diff(record.get("baseline") or {}, _outputs(root, step_id))
        record["changed"] = changed
        record["removed"] = removed
        record["added"] = len([c for c in changed if c["kind"] == "added"])
        record["updated"] = len([c for c in changed if c["kind"] == "updated"])
        record["status"] = status
        record["finished_at"] = now_text()
        record.pop("baseline", None)
        data["steps"][step_id] = record
        _save(root, data)
    return public(record)


def stale(project_id: str) -> dict:
    """哪些步骤的成果已经落后上游：上游最近一次成功完成晚于本步，就标“待更新”。

    只读推导，不写任何文件，也不会自动触发重跑；没跑过的步骤不标（那是“还没做”，不是“过期”）。
    返回 {步骤号: {"since": 本步完成时间, "reasons": [上游步骤名, ...]}}。
    """
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        records = _load(root).get("steps", {})
    done_at = {sid: str(rec.get("finished_at") or "") for sid, rec in records.items()
               if rec.get("status") == "done" and rec.get("finished_at")}
    if not done_at:
        return {}
    data = board_links.graph(project_id)
    titles = {n["ref"]: n["title"] for n in data["nodes"]}
    order = {n["ref"]: n["order"] for n in data["nodes"]}
    upstream: dict[str, list[str]] = {}
    for link in data["links"]:
        upstream.setdefault(link["to"], []).append(link["from"])
    out = {}
    for sid, finished in done_at.items():
        # 反向沿连线找全部上游，任何一个比本步新，本步就算过期
        seen, stack = set(), list(upstream.get(f"step:{sid}", []))
        reasons = []
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            up = cur[5:] if cur.startswith("step:") else cur
            if done_at.get(up, "") > finished:
                reasons.append(up)
            stack.extend(upstream.get(cur, []))
        if reasons:
            reasons.sort(key=lambda s: order.get(s, 99))
            out[sid] = {"since": finished, "reasons": [titles.get(s, s) for s in reasons]}
    return out


def summaries(project_id: str) -> dict:
    """工作台读取：每个步骤最近一次运行的“要求 + 产出变化”。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        steps = _load(root).get("steps", {})
    return {sid: public(rec) for sid, rec in steps.items()}


def _summary_lines(record: dict) -> list[str]:
    req = record.get("requirement_count") or 0
    added, updated = record.get("added") or 0, record.get("updated") or 0
    lines = [f"本次要求 {req} 条；产出新增 {added} 个、更新 {updated} 个文件。"]
    if record.get("finished_at"):
        lines.append(f"运行：{record.get('started_at', '')} → {record['finished_at']}")
    if record.get("requirements"):
        lines.append("要求：")
        lines += [f"- {r.get('text')}" for r in record["requirements"][:5]]
    changed = record.get("changed") or []
    if changed:
        lines.append("产出变化：")
        lines += [f"- {c.get('path')}（{'新增' if c.get('kind') == 'added' else '更新'}）" for c in changed[:8]]
    else:
        lines.append("产出文件未见变化。")
    return lines


def push_to_canvas(project_id: str, step_id: str) -> dict:
    """把该步最近一次运行的对账摘要贴到画布上（只加一张记录卡，不动任何成果）。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        record = _load(root).get("steps", {}).get(step_id) or {}
    if not record:
        raise ValueError("这一步还没跑过，没有对账内容可放上画布")
    text = "\n".join(_summary_lines(record))
    result = board.add_run_card(project_id, record.get("step_name") or step_id, text)
    return result
