"""项目管理：列出、新建、读取详情与成果链接。"""
from __future__ import annotations

import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from . import sessions
from .paths import (
    ARCH_SCRIPT,
    BRIEF_REL,
    PROJECTS_DIR,
    SAMPLE_BRIEF,
    SKILL_ROOT,
)
from .skills import LABEL_CONFIRMED, LABEL_PENDING
from .store import now_text, read_json, safe_slug, write_json


def project_root(project_id: str) -> Path:
    pid = (project_id or "").strip()
    if not pid or "/" in pid or "\\" in pid or ".." in pid:
        raise ValueError("项目编号不合法")
    root = (PROJECTS_DIR / pid).resolve()
    if root.parent != PROJECTS_DIR.resolve():
        raise ValueError("项目路径不合法")
    return root


def _detect_name(project_dir: Path, fallback: str) -> str:
    sess = read_json(sessions.session_path(project_dir), None)
    if isinstance(sess, dict) and sess.get("name"):
        return sess["name"]
    analysis = read_json(project_dir / "analysis" / "brief_analysis.json", None)
    if isinstance(analysis, dict):
        nm = (analysis.get("meta") or {}).get("project_name")
        if nm:
            return nm
    return fallback


def _has_project_content(root: Path) -> bool:
    return any((root / n).exists() for n in ("state.json", "analysis", "studio"))


def list_projects() -> list[dict]:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(PROJECTS_DIR.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_dir() or p.name.startswith("."):
            continue
        if not _has_project_content(p):
            continue
        name = _detect_name(p, p.name)
        sess = sessions.load_session(p.name, p, name)
        steps = sessions.build_steps_view(p, sess)
        done = sum(1 for s in steps if s["has_output"])
        brief_file = p / sess.get("brief_file", BRIEF_REL)
        updated = sess.get("updated_at") or ""
        items.append({
            "id": p.name,
            "name": name,
            "updated_at": updated,
            "has_brief": brief_file.exists(),
            "steps_with_output": done,
            "total_steps": len(steps),
            "final_confirmed": bool(sess.get("final_confirmed")),
            "final_label": LABEL_CONFIRMED if sess.get("final_confirmed") else LABEL_PENDING,
        })
    # 最近更新的排前面
    items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    return items


def _new_project_id(name: str, folder: str) -> str:
    """生成可读且不撞名的项目目录名；撞名时自动追加 -2 / -3，而不是报错。"""
    base = safe_slug(folder, "") if folder else safe_slug(name, "")
    if not folder:
        # 中文名经 slug 常只剩 "1"、"a" 这类碎片：太短就回退为时间戳目录，可读也不易撞。
        if not base or not all(ord(c) < 128 for c in base) or len(base) < 4:
            base = "proj-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    if not base:
        base = "project"
    pid = base
    n = 2
    while n <= 99:
        root = PROJECTS_DIR / pid
        if not root.exists() or not any(root.iterdir()):
            return pid
        pid = f"{base}-{n}"
        n += 1
    raise ValueError("同名项目太多，请换个名称")


def create_project(payload: dict) -> dict:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("请填写项目名称")
    brief_text = str(payload.get("brief_text") or "")
    use_sample = bool(payload.get("use_sample"))
    folder = str(payload.get("folder") or "").strip()
    if use_sample:
        if not SAMPLE_BRIEF.exists():
            raise ValueError("未找到示例任务书")
        brief_text = SAMPLE_BRIEF.read_text(encoding="utf-8")
    if not brief_text.strip():
        raise ValueError("请粘贴任务书内容，或使用示例任务书")
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    pid = _new_project_id(name, folder)
    root = project_root(pid)
    root.mkdir(parents=True, exist_ok=True)
    (root / "inputs").mkdir(exist_ok=True)
    (root / BRIEF_REL).write_text(brief_text, encoding="utf-8")
    # 调用 V1 init 建标准子目录与 state.json
    subprocess.run(
        [__import__("sys").executable, str(ARCH_SCRIPT), "init", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    sess = sessions.load_session(pid, root, name)
    sess["name"] = name
    sess["brief_file"] = BRIEF_REL
    sessions.save_session(root, sess)
    return get_project(pid)


def get_project(project_id: str) -> dict:
    root = project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    name = _detect_name(root, project_id)
    sess = sessions.load_session(project_id, root, name)
    steps = sessions.build_steps_view(root, sess)
    brief_file = root / sess.get("brief_file", BRIEF_REL)
    return {
        "id": project_id,
        "name": sess.get("name") or name,
        "folder": str(root),
        "created_at": sess.get("created_at", ""),
        "updated_at": sess.get("updated_at", ""),
        "has_brief": brief_file.exists(),
        "brief_file": sess.get("brief_file", BRIEF_REL),
        "steps": steps,
        "final_confirmed": bool(sess.get("final_confirmed")),
        "final_confirmed_at": sess.get("final_confirmed_at", ""),
        "final_label": LABEL_CONFIRMED if sess.get("final_confirmed") else LABEL_PENDING,
        "deliverables": deliverables(project_id),
        "last_task": sess.get("last_task"),
    }


def deliverables(project_id: str) -> list[dict]:
    root = project_root(project_id)
    candidates = [
        ("report_html", "HTML 成果页", "presentation/report.html", "html"),
        ("report_pptx", "汇报 PPTX", "presentation/design_report.pptx", "pptx"),
        ("canvas", "无限画布", "canvas/index.html", "html"),
        ("comparison_md", "方案比选说明", "comparison/comparison.md", "md"),
        ("comparison_chart", "比选图表", "comparison/comparison_chart.png", "img"),
        ("discussion_md", "主创讨论纪要", "workshop/discussion.md", "md"),
        ("strategy_md", "设计策略说明", "strategy/strategy.md", "md"),
        ("brief_md", "任务书解读", "analysis/brief_analysis.md", "md"),
    ]
    from . import overrides

    ov_meta = overrides.meta_map(project_id)
    out = []
    for key, label, rel, kind in candidates:
        p = root / rel
        if p.exists() and p.stat().st_size > 0:
            ov = ov_meta.get(key) or {}
            item = {
                "key": key, "label": label, "url": f"/files/{project_id}/{rel}", "kind": kind,
                "editable": key in overrides.SOURCES, "overridden": bool(ov.get("has_override")),
            }
            if item["overridden"]:
                item["url"] = ov["url"]
            out.append(item)
    return out


def delete_project(project_id: str) -> dict:
    """删除整个项目：先停掉该项目在跑的任务，再移除项目目录（不可恢复）。"""
    root = project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在，可能已经被删除")
    name = _detect_name(root, project_id)
    from . import tasks as tasks_mod  # 避免与 tasks 循环导入

    stopped = tasks_mod.purge_project(project_id)
    try:
        shutil.rmtree(root)
    except OSError as exc:
        raise ValueError(f"删除失败，可能有文件正被占用：{exc}") from exc
    return {
        "deleted": True,
        "id": project_id,
        "name": name,
        "stopped_tasks": stopped,
        "projects": list_projects(),
    }


def confirm_final(project_id: str) -> dict:
    root = project_root(project_id)
    name = _detect_name(root, project_id)
    sess = sessions.load_session(project_id, root, name)
    sess["final_confirmed"] = True
    sess["final_confirmed_at"] = now_text()
    sessions.save_session(root, sess)
    return get_project(project_id)


def sample_brief_text() -> str:
    if not SAMPLE_BRIEF.exists():
        return ""
    return SAMPLE_BRIEF.read_text(encoding="utf-8")


def sample_brief_path() -> Path | None:
    return SAMPLE_BRIEF if SAMPLE_BRIEF.exists() else None


def skill_root() -> Path:
    return SKILL_ROOT
