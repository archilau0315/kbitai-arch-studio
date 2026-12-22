"""画布可放入的资产清单：知识、模板、技能与已启用插件（轻量摘要，不含全文）。"""
from __future__ import annotations


def board_assets() -> dict:
    """汇总可放入画布的知识、模板、技能和可用插件（轻量摘要，不含全文）。"""
    from . import knowledge, plugins, skills, templates

    kb = []
    try:
        for e in (knowledge.get_state().get("entries") or [])[:30]:
            kb.append({
                "id": e.get("id", ""),
                "title": str(e.get("title") or "")[:80],
                "category": str(e.get("category") or ""),
                "summary": str(e.get("summary") or "")[:200],
            })
    except Exception:  # noqa: BLE001
        pass
    tpl = []
    try:
        state = templates.get_state()
        for t in (state.get("confirmed") or []) + (state.get("presets") or []):
            summary = "；".join(str(x) for x in (t.get("rules") or [])[:3])
            tpl.append({
                "id": t.get("id", ""),
                "title": str(t.get("name") or t.get("title") or "")[:80],
                "summary": (summary or str(t.get("style") or t.get("desc") or ""))[:200],
            })
    except Exception:  # noqa: BLE001
        pass
    sk = []
    try:
        for s in skills.list_skills():
            sk.append({
                "id": s.get("id", ""),
                "title": str(s.get("title") or s.get("name") or "")[:80],
                "summary": str(s.get("desc") or s.get("description") or "")[:200],
            })
    except Exception:  # noqa: BLE001
        pass
    pl = []
    try:
        for p in plugins.list_plugins():
            if p.get("healthy") and p.get("enabled"):
                pl.append({
                    "id": p.get("id", ""),
                    "title": str(p.get("name") or "")[:80],
                    "category": str(p.get("domain") or "插件"),
                    "summary": str(p.get("description") or "")[:200],
                })
    except Exception:  # noqa: BLE001
        pass
    return {"knowledge": kb, "templates": tpl, "skills": sk, "plugins": pl}
