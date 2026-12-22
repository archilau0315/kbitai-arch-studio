"""任务编排：把 9 个小步骤串起来，在关键步骤前停下来等用户确认。"""
from __future__ import annotations

import os
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Any

from . import board_links, projects, rerun_snapshot, sessions, skills, step_run
from .paths import ARCH_SCRIPT, WORKSPACE_ROOT
from .store import now_text

_LOCK = threading.RLock()
_TASKS: dict[str, dict] = {}
_CANCEL: dict[str, threading.Event] = {}
_PROCS: dict[str, subprocess.Popen] = {}
_MAX_EVENTS = 800


def _log_file(project_dir: Path, task_id: str) -> Path:
    d = project_dir / "studio" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{task_id}.log"


def _append(task: dict, text: str, level: str = "info") -> None:
    line = (text or "").rstrip()
    if not line:
        return
    with _LOCK:
        if task["id"] not in _TASKS:
            return
        task["events"].append({"t": now_text(), "level": level, "text": line})
        if len(task["events"]) > _MAX_EVENTS:
            task["events"] = task["events"][-_MAX_EVENTS:]
        task["updated_at"] = now_text()
    try:
        lf = _log_file(Path(task["folder"]), task["id"])
        with lf.open("a", encoding="utf-8") as f:
            f.write(f"[{now_text()}] {line}\n")
    except Exception:
        pass


def _public(task: dict) -> dict:
    out = {k: v for k, v in task.items() if not k.startswith("_") and k != "folder"}
    out["event_count"] = len(out.get("events", []))
    return out


def get_task(task_id: str) -> dict | None:
    with _LOCK:
        task = _TASKS.get(task_id)
        return _public(task) if task else None


def active_task_for_project(project_id: str) -> dict | None:
    with _LOCK:
        for task in _TASKS.values():
            if task["project_id"] == project_id and task["status"] in (
                "queued", "running", "awaiting_confirmation",
            ):
                return _public(task)
        # 返回最近一个任务
        mine = [t for t in _TASKS.values() if t["project_id"] == project_id]
        if mine:
            mine.sort(key=lambda t: t.get("created_at", ""), reverse=True)
            return _public(mine[0])
    return None


def start_task(project_id: str, payload: dict | None = None) -> dict:
    payload = payload or {}
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    detail = projects.get_project(project_id)
    requested = payload.get("steps") or [s["id"] for s in skills.SKILLS]
    valid_ids = [s["id"] for s in skills.SKILLS]
    steps = [sid for sid in valid_ids if sid in requested]
    if not steps:
        raise ValueError("没有可执行步骤")
    brief = root / detail.get("brief_file", "inputs/brief.md")
    if "parse" in steps and not brief.exists() and not (root / "analysis" / "brief_analysis.json").exists():
        raise ValueError("请先提供任务书，再开始任务书解读")
    if "parse" in steps and not brief.exists() and (root / "analysis" / "brief_analysis.json").exists():
        steps = [s for s in steps if s != "parse"]
    if not steps:
        raise ValueError("已有任务书解析结果，可直接从策略步骤开始")

    task_id = "t" + uuid.uuid4().hex[:10]
    task = {
        "id": task_id,
        "project_id": project_id,
        "folder": str(root),
        "status": "queued",
        "steps": steps,
        "step_index": 0,
        "current_step": "",
        "pending_step": "",
        "workers": int(payload.get("workers") or 3),
        "created_at": now_text(),
        "updated_at": now_text(),
        "events": [],
        "error": "",
        "step_results": [],
    }
    with _LOCK:
        _TASKS[task_id] = task
        _CANCEL[task_id] = threading.Event()
    sess = sessions.load_session(project_id, root, detail["name"])
    for sid in steps:
        sess.get("confirmations", {}).pop(sid, None)
    sess["final_confirmed"] = False
    sessions.save_session(root, sess)
    _append(task, f"任务已创建：{' → '.join(skills.skill_info(s)['name'] for s in steps)}")
    threading.Thread(target=_advance, args=(task_id,), daemon=True).start()
    return _public(task)


def start_step(project_id: str, step_id: str, payload: dict | None = None) -> dict:
    """只重跑某一步：自动带上该步当前的画布要求，跑完回到“待确认”。"""
    payload = payload or {}
    if not skills.skill_info(step_id):
        raise ValueError("没有这个步骤")
    current = active_task_for_project(project_id)
    if current and current.get("status") in ("queued", "running", "awaiting_confirmation"):
        raise ValueError("当前还有任务在跑或等您确认，请先确认或停止，再重跑单步")
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    if step_id == "parse":
        detail = projects.get_project(project_id)
        if not (root / detail.get("brief_file", "inputs/brief.md")).exists():
            raise ValueError("这一步需要任务书文件，当前项目没有，无法重跑")
    snap = rerun_snapshot.capture(project_id, step_id)  # 必须在起跑前复制，否则可能抄到新产物
    task = start_task(project_id, {"steps": [step_id], "workers": payload.get("workers")})
    task["snapshot"] = snap
    with _LOCK:
        record = _TASKS.get(task["id"])
    if record:
        _append(record, f"单步重跑：{skills.skill_info(step_id).get('name', step_id)}。跑完会回到“待确认”，画布意见会一并带上。")
        if snap:
            _append(record, f"重跑前已先把这一步现有 {snap['count']} 个成果文件备份一份，随时可还原。")
    return task


def start_downstream(project_id: str, step_id: str, payload: dict | None = None) -> dict:
    """下游范围执行：从某一步开始，把它和依赖它的下游一起跑，确认点照常停下。"""
    payload = payload or {}
    steps = board_links.downstream(project_id, step_id)
    current = active_task_for_project(project_id)
    if current and current.get("status") in ("queued", "running", "awaiting_confirmation"):
        raise ValueError("当前还有任务在跑或等您确认，请先确认或停止，再执行下游范围")
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    if "parse" in steps:
        detail = projects.get_project(project_id)
        if not (root / detail.get("brief_file", "inputs/brief.md")).exists():
            raise ValueError("这一步需要任务书文件，当前项目没有，无法执行")
    snaps = rerun_snapshot.capture_many(project_id, steps)  # 起跑前逐个备份，避免抄到新产物
    task = start_task(project_id, {"steps": steps, "workers": payload.get("workers")})
    task["snapshots"] = snaps
    with _LOCK:
        record = _TASKS.get(task["id"])
    if record:
        names = " → ".join(skills.skill_info(s)["name"] for s in steps)
        _append(record, f"下游范围执行：共 {len(steps)} 步（{names}）。每到一个确认点会停下来等您确认，不会擅自跳过。")
        if snaps:
            total = sum(s["count"] for s in snaps)
            _append(record, f"执行前已把这些步骤现有 {total} 个成果文件备份一份，随时可还原。")
    return task


def _finish_run(task: dict, project_id: str, sid: str, status: str) -> None:
    """收尾对账：把这一步“本次要求几条、产出变了什么”写进运行记录与日志。"""
    try:
        rec = step_run.finish(project_id, sid, status)
    except Exception as exc:  # noqa: BLE001
        _append(task, f"产出核对失败（不影响执行）：{exc}", "warn")
        return
    if not rec:
        return
    req = rec.get("requirement_count") or 0
    added, updated = rec.get("added") or 0, rec.get("updated") or 0
    if status != "done":
        _append(task, f"本步未成功完成，产出未计入对账（本次要求 {req} 条）。", "warn")
    elif added or updated:
        _append(task, f"对账：本次要求 {req} 条；产出新增 {added} 个文件、更新 {updated} 个文件。", "success")
    else:
        _append(task, f"对账：本次要求 {req} 条；产出文件未见变化，如与预期不符可补充意见后重跑本步。", "warn")


def _finish_step_state(root: Path, project_id: str, name: str, step_id: str, status: str, **extra) -> None:
    sess = sessions.load_session(project_id, root, name)
    if step_id == "check":
        # 交付检查本身不单独作为需要确认的成果；沿用前序成果状态
        sessions.save_session(root, sess)
        return
    sessions.set_step(root, sess, step_id, status, **extra)


def _advance(task_id: str) -> None:
    with _LOCK:
        task = _TASKS.get(task_id)
        cancel = _CANCEL.get(task_id)
    if not task or not cancel:
        return
    root = Path(task["folder"])
    project_id = task["project_id"]
    detail = projects.get_project(project_id)
    name = detail["name"]
    brief = root / detail.get("brief_file", "inputs/brief.md")
    while True:
        if cancel.is_set():
            with _LOCK:
                task["status"] = "cancelled"
                task["updated_at"] = now_text()
            _append(task, "任务已被用户取消。", "warn")
            return
        idx = task["step_index"]
        if idx >= len(task["steps"]):
            with _LOCK:
                task["status"] = "done"
                task["current_step"] = ""
                task["pending_step"] = ""
                task["updated_at"] = now_text()
            _append(task, "全部步骤执行完成。当前全部成果仍为“AI 建议（待确认）”，请您核对后点“确认项目成果”才正式生效。", "success")
            sess = sessions.load_session(project_id, root, name)
            sess["last_task"] = {
                "id": task_id, "status": "done", "at": now_text(),
                "steps": list(task["steps"]),
            }
            sessions.save_session(root, sess)
            return
        sid = task["steps"][idx]
        info = skills.skill_info(sid)
        with _LOCK:
            task["status"] = "running"
            task["current_step"] = sid
            task["updated_at"] = now_text()
        _append(task, f"[{idx + 1}/{len(task['steps'])}] 开始：{info.get('name', sid)}（AI 正在执行，结果待您确认）")
        try:
            run_rec = step_run.begin(project_id, sid, task_id)
            req = run_rec.get("requirement_count") or 0
            if req:
                _append(task, f"已带上画布交办的要求 {req} 条（清单：{run_rec.get('requirements_file')}）。")
            else:
                _append(task, "本次没有画布交办的要求，按任务书与已有成果执行。")
        except Exception as exc:  # noqa: BLE001
            _append(task, f"要求清单记录失败（不影响执行）：{exc}", "warn")

        cmd = skills.build_command(root, sid, name, brief if brief.exists() else None, workers=task.get("workers", 3))
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        try:
            proc = subprocess.Popen(
                cmd, cwd=str(WORKSPACE_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
            )
        except Exception as exc:  # noqa: BLE001
            _append(task, f"启动步骤失败：{exc}", "error")
            with _LOCK:
                task["status"] = "failed"
                task["error"] = str(exc)
            _finish_step_state(root, project_id, name, sid, "failed", error=str(exc), task_id=task_id)
            _finish_run(task, project_id, sid, "failed")
            return
        with _LOCK:
            _PROCS[task_id] = proc
        last_lines: list[str] = []
        try:
            if proc.stdout:
                for line in iter(proc.stdout.readline, ""):
                    text = line.strip()
                    if text:
                        last_lines.append(text)
                        if len(last_lines) > 20:
                            last_lines.pop(0)
                        _append(task, text)
                    if cancel.is_set():
                        proc.terminate()
                        break
            rc = proc.wait()
        except Exception as exc:  # noqa: BLE001
            try:
                proc.terminate()
            except Exception:
                pass
            rc = 1
            last_lines.append(str(exc))
        finally:
            with _LOCK:
                _PROCS.pop(task_id, None)
        if cancel.is_set():
            with _LOCK:
                task["status"] = "cancelled"
            _append(task, "步骤已取消，本步结果未生效。", "warn")
            _finish_step_state(root, project_id, name, sid, "cancelled", task_id=task_id)
            _finish_run(task, project_id, sid, "cancelled")
            return
        if rc != 0:
            err = last_lines[-1] if last_lines else f"命令退出码 {rc}"
            with _LOCK:
                task["status"] = "failed"
                task["error"] = err
                task["updated_at"] = now_text()
            _append(task, f"步骤失败：{info.get('name', sid)}（{err}）", "error")
            _finish_step_state(root, project_id, name, sid, "failed", error=err, task_id=task_id)
            _finish_run(task, project_id, sid, "failed")
            return

        # 步骤成功
        with _LOCK:
            task["step_results"].append({"step": sid, "status": "done", "at": now_text()})
        _finish_step_state(root, project_id, name, sid, "pending", task_id=task_id)
        _finish_run(task, project_id, sid, "done")
        if info.get("gate"):
            with _LOCK:
                task["status"] = "awaiting_confirmation"
                task["pending_step"] = sid
                task["updated_at"] = now_text()
            _append(task, f"本步完成：{info.get('name', sid)}。结果属于“AI 建议（待确认）”，已暂停，等待您确认后继续。", "success")
            return
        _append(task, f"本步完成：{info.get('name', sid)}（AI 建议，待最终确认）", "success")
        with _LOCK:
            task["step_index"] = idx + 1


def approve_task(task_id: str, comment: str = "") -> dict:
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            raise ValueError("任务不存在")
        if task["status"] != "awaiting_confirmation" or not task.get("pending_step"):
            raise ValueError("当前任务不在等待确认状态")
        sid = task["pending_step"]
        pending_idx = task["steps"].index(sid)
        task["pending_step"] = ""
        task["step_index"] = pending_idx + 1
        task["status"] = "running"
        task["updated_at"] = now_text()
        _CANCEL[task_id] = threading.Event()
    root = Path(task["folder"])
    sess = sessions.load_session(task["project_id"], root, "")
    sessions.set_step(root, sess, sid, "confirmed", comment=comment or "", task_id=task_id, confirmed_by="用户")
    status = "已确认（用户）"
    if comment:
        status += f"；您的意见：{comment}"
    _append(task, f"您已确认 {skills.skill_info(sid).get('name', sid)}：{status}。继续下一步。", "success")
    try:
        from . import board

        closed = board.close_step_notes(task["project_id"], sid, f"工作台已确认：{skills.skill_info(sid).get('name', sid)}")
    except Exception:
        closed = {}
    if (closed or {}).get("closed"):
        _append(task, f"已把画布上 {closed['closed']} 条相关意见同步标为“已解决”。", "success")
    threading.Thread(target=_advance, args=(task_id,), daemon=True).start()
    return get_task(task_id) or _public(task)


def reject_task(task_id: str, comment: str = "") -> dict:
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            raise ValueError("任务不存在")
        if task["status"] != "awaiting_confirmation" or not task.get("pending_step"):
            raise ValueError("当前任务不在等待确认状态")
        sid = task["pending_step"]
        task["pending_step"] = ""
        task["status"] = "rejected"
        task["error"] = comment or "用户否决"
        task["updated_at"] = now_text()
    root = Path(task["folder"])
    sess = sessions.load_session(task["project_id"], root, "")
    sessions.set_step(root, sess, sid, "rejected", comment=comment or "", task_id=task_id, rejected_by="用户")
    _append(task, f"您已否决 {skills.skill_info(sid).get('name', sid)}" + (f"：{comment}" if comment else "。") + " 任务已停止，您可以调整要求后重新开始。", "warn")
    return get_task(task_id) or _public(task)


def cancel_task(task_id: str) -> dict:
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            raise ValueError("任务不存在")
        ev = _CANCEL.get(task_id)
        if ev:
            ev.set()
        proc = _PROCS.get(task_id)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        if task["status"] in ("queued", "awaiting_confirmation", "running"):
            task["status"] = "cancelled"
            task["updated_at"] = now_text()
    _append(task, "用户已停止任务。", "warn")
    return get_task(task_id) or _public(task)


def resume_task(task_id: str) -> dict:
    """失败或停止后接着跑：从断点那一步开始补跑剩余步骤，已完成的步骤不重跑。"""
    with _LOCK:
        task = _TASKS.get(task_id)
        if not task:
            raise ValueError("任务不存在")
        if task.get("status") not in ("failed", "cancelled"):
            raise ValueError("只有失败或已停止的任务才能接着跑；等确认时请直接确认或否决")
        remaining = list(task.get("steps") or [])[int(task.get("step_index") or 0):]
        project_id = task["project_id"]
        workers = task.get("workers")
    if not remaining:
        raise ValueError("这次任务已经没有剩余步骤了")
    current = active_task_for_project(project_id)
    if current and current.get("status") in ("queued", "running", "awaiting_confirmation"):
        raise ValueError("当前还有任务在跑或等您确认，请先确认或停止，再接着跑")
    new_task = start_task(project_id, {"steps": remaining, "workers": workers})
    with _LOCK:
        record = _TASKS.get(new_task["id"])
    if record:
        _append(record, f"接着上次往下跑：从 {skills.skill_info(remaining[0])['name']} 开始，共 {len(remaining)} 步"
                        f"（上次任务 {task_id}，已完成的步骤不重跑）。")
    return new_task


def purge_project(project_id: str) -> int:
    """删除项目前清理：停止并移除该项目的全部任务记录，返回清理条数。"""
    with _LOCK:
        ids = [tid for tid, t in _TASKS.items() if t.get("project_id") == project_id]
    for tid in ids:
        try:
            cancel_task(tid)
        except Exception:
            pass
    with _LOCK:
        for tid in ids:
            _TASKS.pop(tid, None)
            _CANCEL.pop(tid, None)
            _PROCS.pop(tid, None)
    return len(ids)
