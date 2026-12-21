"""画布流程节点：把工作台的 9 个步骤与已出成果投影成只读节点。

只读投影的硬约束：本模块**只读文件、不写任何项目文件**，
节点 id 用 `step:<步骤编号>` / `out:<成果编号>`，前端据此打开检查器。
"""
from __future__ import annotations

from pathlib import Path

from . import projects, skills

# 成果编号 → 出自哪一步（检查器里说明“这份成果是哪一步做出来的”）
DELIVERABLE_STEP = {
    "brief_md": "parse",
    "strategy_md": "strategy",
    "discussion_md": "workshop",
    "comparison_md": "design",
    "comparison_chart": "design",
    "report_html": "present",
    "report_pptx": "present",
    "canvas": "canvas",
}

# 按后缀判断文件类型，前端据此决定“直接打开”还是“铺到画布”
KIND_BY_SUFFIX = {
    ".png": "img", ".jpg": "img", ".jpeg": "img", ".webp": "img", ".gif": "img",
    ".pptx": "pptx", ".html": "html", ".md": "md", ".txt": "md",
    ".mp4": "video", ".json": "json",
}
MAX_FILES = 6


def _step_files(root: Path, step_id: str) -> list[dict]:
    """这一步真正产出的文件（存在且非空才算，只读不写）。"""
    out: list[dict] = []
    seen: set[str] = set()
    for pattern in skills.SKILL_MAP.get(step_id, {}).get("outputs", []):
        try:
            matches = sorted(root.glob(pattern)) if any(ch in pattern for ch in "*?[") else [root / pattern]
        except Exception:
            continue
        for p in matches:
            try:
                if not p.is_file() or p.stat().st_size <= 0:
                    continue
                rel = p.relative_to(root).as_posix()
            except Exception:
                continue
            if rel in seen:
                continue
            seen.add(rel)
            out.append({
                "rel": rel,
                "name": p.name,
                "kind": KIND_BY_SUFFIX.get(p.suffix.lower(), "file"),
                "kb": max(1, round(p.stat().st_size / 1024)),
            })
            if len(out) >= MAX_FILES:
                return out
    return out


def project_nodes(project_id: str) -> dict:
    """返回 {nodes, final_label, final_confirmed}；nodes 为只读投影，不含任何写入。"""
    detail = projects.get_project(project_id)
    root = projects.project_root(project_id)
    nodes: list[dict] = []
    for s in detail.get("steps") or []:
        sid = str(s.get("id") or "")
        nodes.append({
            "id": f"step:{sid}",
            "kind": "step",
            "ref": sid,
            "order": int(s.get("order") or 0),
            "title": str(s.get("name") or sid),
            "status": str(s.get("status") or ""),
            "status_label": str(s.get("label") or ""),
            "desc": str(s.get("desc") or ""),
            "gate": bool(s.get("gate")),
            "has_output": bool(s.get("has_output")),
            "at": str(s.get("at") or ""),
            "comment": str(s.get("comment") or ""),
            "files": _step_files(root, sid) if s.get("has_output") else [],
        })
    for d in detail.get("deliverables") or []:
        key = str(d.get("key") or "")
        nodes.append({
            "id": f"out:{key}",
            "kind": "output",
            "ref": key,
            "title": str(d.get("label") or key),
            "step": DELIVERABLE_STEP.get(key, ""),
            "url": str(d.get("url") or ""),
            "file_kind": str(d.get("kind") or "file"),
            "editable": bool(d.get("editable")),
            "overridden": bool(d.get("overridden")),
        })
    return {
        "nodes": nodes,
        "final_confirmed": bool(detail.get("final_confirmed")),
        "final_label": str(detail.get("final_label") or ""),
    }
