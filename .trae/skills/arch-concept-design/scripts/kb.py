"""建筑设计知识库：增删改查、检索、按项目推荐与 Markdown 导出。"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from common import (
    CATEGORY_LABELS,
    CATEGORY_PREFIX,
    DEFAULT_KB,
    SKILL_ROOT,
    ensure_dir,
    fmt_num,
    now_iso,
    read_json,
    read_text,
    write_json,
    write_text,
)
from knowledge_seed import SEED_ENTRIES


def _seed_kb() -> dict:
    stamp = now_iso()
    entries = []
    for raw in SEED_ENTRIES:
        e = copy.deepcopy(raw)
        e.setdefault("subcategory", CATEGORY_LABELS.get(e["category"], ""))
        e.setdefault("applicability", "方案设计参考")
        e.setdefault("source", "项目经验整理")
        e.setdefault("source_type", "设计知识")
        e.setdefault("status", "reference")
        e.setdefault("confidence", "medium")
        e["version"] = 1
        e["created_at"] = stamp
        e["updated_at"] = stamp
        entries.append(e)
    return {
        "meta": {
            "name": "建筑概念方案设计知识库",
            "version": "1.0.0",
            "schema_version": 1,
            "created_at": stamp,
            "updated_at": stamp,
            "count": len(entries),
        },
        "entries": entries,
    }


def ensure_kb(path: str | Path | None = None) -> Path:
    kb_path = Path(path) if path else DEFAULT_KB
    if not kb_path.exists():
        ensure_dir(kb_path.parent)
        write_json(kb_path, _seed_kb())
    return kb_path


def load_kb(path: str | Path | None = None) -> dict:
    kb_path = ensure_kb(path)
    data = read_json(kb_path)
    if not isinstance(data, dict):
        data = _seed_kb()
    data.setdefault("meta", {})
    data.setdefault("entries", [])
    return data


def save_kb(kb: dict, path: str | Path | None = None) -> Path:
    kb_path = Path(path) if path else DEFAULT_KB
    kb.setdefault("meta", {})
    kb["meta"]["count"] = len(kb.get("entries", []))
    kb["meta"]["updated_at"] = now_iso()
    return write_json(kb_path, kb)


def _next_id(kb: dict, category: str) -> str:
    prefix = CATEGORY_PREFIX.get(category, "GEN")
    ids = []
    for e in kb.get("entries", []):
        eid = str(e.get("id", ""))
        if eid.startswith(prefix + "-"):
            try:
                ids.append(int(eid.split("-")[-1]))
            except ValueError:
                pass
    return f"{prefix}-{(max(ids) + 1 if ids else 1):03d}"


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [s.strip() for s in str(value).replace("；", ",").replace("，", ",").split(",") if s.strip()]


def add_entry(kb: dict, payload: dict) -> dict:
    category = payload.get("category", "").strip()
    if category not in CATEGORY_LABELS:
        raise ValueError(f"未知类别：{category}。可选：{', '.join(CATEGORY_LABELS)}")
    title = (payload.get("title") or "").strip()
    summary = (payload.get("summary") or "").strip()
    if not title or not summary:
        raise ValueError("新增知识必须提供 title 与 summary")
    stamp = now_iso()
    entry = {
        "id": payload.get("id") or _next_id(kb, category),
        "category": category,
        "subcategory": payload.get("subcategory") or CATEGORY_LABELS[category],
        "title": title,
        "tags": _as_list(payload.get("tags")),
        "project_types": _as_list(payload.get("project_types")) or ["通用"],
        "summary": summary,
        "content": _as_list(payload.get("content")),
        "applicability": payload.get("applicability") or "方案设计参考",
        "source": payload.get("source") or "用户补充",
        "source_type": payload.get("source_type") or "设计知识",
        "status": payload.get("status") or "draft",
        "confidence": payload.get("confidence") or "medium",
        "version": 1,
        "created_at": stamp,
        "updated_at": stamp,
    }
    kb.setdefault("entries", []).append(entry)
    return entry


def find_entry(kb: dict, entry_id: str) -> dict | None:
    target = entry_id.strip().upper()
    for e in kb.get("entries", []):
        if str(e.get("id", "")).upper() == target:
            return e
    return None


def update_entry(kb: dict, entry_id: str, payload: dict) -> dict:
    entry = find_entry(kb, entry_id)
    if not entry:
        raise KeyError(f"找不到知识条目：{entry_id}")
    scalar_fields = [
        "category", "subcategory", "title", "summary", "applicability",
        "source", "source_type", "status", "confidence",
    ]
    for field in scalar_fields:
        if payload.get(field) is not None:
            if field == "category" and payload[field] not in CATEGORY_LABELS:
                raise ValueError(f"未知类别：{payload[field]}")
            entry[field] = payload[field]
    if payload.get("tags") is not None:
        entry["tags"] = _as_list(payload["tags"])
    if payload.get("project_types") is not None:
        entry["project_types"] = _as_list(payload["project_types"])
    if payload.get("content"):
        entry["content"] = _as_list(payload["content"])
    entry["version"] = int(entry.get("version", 1)) + 1
    entry["updated_at"] = now_iso()
    return entry


def delete_entry(kb: dict, entry_id: str) -> dict:
    entry = find_entry(kb, entry_id)
    if not entry:
        raise KeyError(f"找不到知识条目：{entry_id}")
    kb["entries"] = [e for e in kb["entries"] if e is not entry]
    return entry


def _entry_text(entry: dict) -> str:
    parts = [
        entry.get("id", ""),
        entry.get("title", ""),
        entry.get("summary", ""),
        " ".join(entry.get("tags", [])),
        " ".join(entry.get("project_types", [])),
        " ".join(entry.get("content", [])),
        entry.get("subcategory", ""),
        entry.get("applicability", ""),
    ]
    return " ".join(str(p) for p in parts).lower()


def search_entries(
    kb: dict,
    query: str = "",
    category: str = "",
    project_type: str = "",
    tags: list[str] | None = None,
    limit: int = 20,
) -> list[dict]:
    tokens = [t.strip().lower() for t in query.replace("，", " ").replace(",", " ").split() if t.strip()]
    # 中文查询补充二字切片，提升“滨水院落”这类连写查询的命中率
    expanded: list[str] = []
    for t in tokens:
        expanded.append(t)
        if len(t) >= 3 and any("\u4e00" <= ch <= "\u9fff" for ch in t):
            expanded.extend(t[i:i + 2] for i in range(len(t) - 1))
    expanded = list(dict.fromkeys(expanded))

    results: list[tuple[int, dict]] = []
    for raw in kb.get("entries", []):
        e = raw
        if category and e.get("category") != category:
            continue
        if project_type:
            pts = " ".join(e.get("project_types", []))
            if project_type not in pts and "通用" not in pts:
                continue
        if tags and not set(tags).issubset(set(e.get("tags", []))):
            continue
        score = 0
        if not query.strip():
            score = 1
        else:
            title = str(e.get("title", "")).lower()
            tag_text = " ".join(e.get("tags", [])).lower()
            summary = str(e.get("summary", "")).lower()
            full = _entry_text(e)
            for tok in expanded:
                if tok == str(e.get("id", "")).lower():
                    score += 30
                if tok in title:
                    score += 10
                if tok in tag_text:
                    score += 7
                if tok in summary:
                    score += 4
                if tok in full:
                    score += 2
            # 对规范/原理类给轻微打底，避免汇报类条目在专业查询中排太前
            if score > 0 and e.get("category") in ("regulation", "principle", "typology"):
                score += 1
        if score > 0:
            item = copy.deepcopy(e)
            item["_score"] = score
            results.append((score, item))
    results.sort(key=lambda pair: (-pair[0], pair[1].get("id", "")))
    return [item for _, item in results[:limit]]


def retrieve_for_project(kb: dict, analysis: dict, limit: int = 14) -> list[dict]:
    """按项目类型、目标、场地与功能自动检索，并保证类别多样性。"""
    meta = analysis.get("meta", {})
    goals = " ".join(analysis.get("goals", []))
    site_notes = " ".join(analysis.get("site_notes", []))
    project_names = " ".join(p.get("name", "") for p in analysis.get("program", []))
    type_key = meta.get("type_key", "mixed")
    label = meta.get("type_label", "")
    profile = meta.get("profile", "creative")
    query = f"{label} {profile} {goals} {site_notes} {project_names}"

    scored: list[tuple[float, dict]] = []
    tokens = [t for t in query.replace("，", " ").replace(",", " ").split() if len(t) >= 2]
    for raw in kb.get("entries", []):
        e = copy.deepcopy(raw)
        text = _entry_text(e)
        score = 0.0
        pts = " ".join(e.get("project_types", []))
        if label and label in pts:
            score += 6
        if type_key in ("residential", "education", "culture") and any(
            kw in pts for kw in ("居住", "教育", "文化")
        ):
            score += 2
        if "通用" in pts:
            score += 1
        for tok in tokens:
            if tok and tok in text:
                score += 1.2
        for kw in ["滨水", "院落", "共享", "公共", "停车", "消防", "绿色", "屋顶", "文创", "活力"]:
            if kw in query and kw in text:
                score += 1.5
        cat = e.get("category")
        # 策略阶段需要规范、原理、类型、案例、材料、气候；汇报与复盘权重降低
        score += {"regulation": 2.0, "principle": 1.8, "typology": 2.2, "case": 1.4,
                  "material": 1.2, "climate": 1.0, "presentation": 0.4, "lesson": 0.6}.get(cat, 0.0)
        scored.append((score, e))
    scored.sort(key=lambda pair: (-pair[0], pair[1].get("id", "")))

    chosen: list[dict] = []
    chosen_ids: set[str] = set()
    # 先保证每个类别至少一条最有代表性的条目
    for cat in ["regulation", "principle", "typology", "case", "material", "climate", "lesson"]:
        for score, e in scored:
            if e.get("category") == cat and e["id"] not in chosen_ids:
                chosen.append(e)
                chosen_ids.add(e["id"])
                break
    for score, e in scored:
        if len(chosen) >= limit:
            break
        if e["id"] not in chosen_ids:
            chosen.append(e)
            chosen_ids.add(e["id"])
    for e in chosen:
        e["relevance"] = round(float(next((s for s, x in scored if x["id"] == e["id"]), 0)), 2)
    return chosen[:limit]


def kb_stats(kb: dict) -> dict:
    entries = kb.get("entries", [])
    by_cat: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for e in entries:
        by_cat[e.get("category", "other")] = by_cat.get(e.get("category", "other"), 0) + 1
        by_status[e.get("status", "draft")] = by_status.get(e.get("status", "draft"), 0) + 1
    return {"total": len(entries), "by_category": by_cat, "by_status": by_status, "updated_at": kb.get("meta", {}).get("updated_at")}


def export_markdown(kb: dict, out_path: str | Path | None = None) -> Path:
    out = Path(out_path) if out_path else SKILL_ROOT / "knowledge" / "knowledge_export.md"
    lines = [
        "# 建筑概念方案设计知识库",
        "",
        f"- 版本：{kb.get('meta', {}).get('version', '1.0')}",
        f"- 条目数：{len(kb.get('entries', []))}",
        f"- 更新时间：{kb.get('meta', {}).get('updated_at', '')}",
        "",
    ]
    for cat, label in CATEGORY_LABELS.items():
        items = [e for e in kb.get("entries", []) if e.get("category") == cat]
        if not items:
            continue
        lines += [f"## {label}（{cat} · {len(items)} 条）", ""]
        for e in items:
            lines += [
                f"### {e['id']} · {e['title']}",
                "",
                f"- 摘要：{e.get('summary', '')}",
                f"- 标签：{', '.join(e.get('tags', []))}",
                f"- 适用项目：{', '.join(e.get('project_types', []))}",
                f"- 适用阶段：{e.get('applicability', '')}",
                f"- 来源：{e.get('source', '')}",
                f"- 状态：{e.get('status', '')}（{e.get('confidence', '')}）",
                "",
            ]
            for point in e.get("content", []):
                lines.append(f"- {point}")
            lines.append("")
    return write_text(out, "\n".join(lines) + "\n")


def _print_entry(entry: dict) -> None:
    print(f"\n[{entry['id']}] {entry['title']}  （{CATEGORY_LABELS.get(entry.get('category'), entry.get('category'))} / {entry.get('status')}）")
    print(f"  摘要：{entry.get('summary', '')}")
    print(f"  标签：{', '.join(entry.get('tags', []))}｜适用：{', '.join(entry.get('project_types', []))}")
    print(f"  来源：{entry.get('source', '')}")
    for point in entry.get("content", []):
        print(f"  - {point}")


def kb_command(args: argparse.Namespace) -> int:
    kb_path = Path(args.kb) if getattr(args, "kb", None) else None
    kb = load_kb(kb_path)
    action = args.kb_action

    if action == "list":
        entries = kb.get("entries", [])
        if getattr(args, "category", None):
            entries = [e for e in entries if e.get("category") == args.category]
        if getattr(args, "status", None):
            entries = [e for e in entries if e.get("status") == args.status]
        print(f"知识库共 {len(kb.get('entries', []))} 条，当前筛选 {len(entries)} 条：")
        for e in entries[: args.limit]:
            print(f"  {e['id']:<8} {CATEGORY_LABELS.get(e['category'], e['category']):<6} {e.get('status', ''):<10} {e['title']}")
        return 0

    if action == "search":
        results = search_entries(
            kb,
            query=args.query or "",
            category=args.category or "",
            project_type=args.project_type or "",
            limit=args.limit,
        )
        if not results:
            print("没有找到匹配条目。可以换个关键词，或用 kb add 新增知识。")
            return 0
        print(f"找到 {len(results)} 条相关知识：")
        for e in results:
            print(f"\n  {e['id']}｜{e['title']}（相关度 {e.get('_score', 0)}）")
            print(f"    {e.get('summary', '')}")
        return 0

    if action == "show":
        entry = find_entry(kb, args.id)
        if not entry:
            print(f"找不到条目：{args.id}")
            return 1
        _print_entry(entry)
        return 0

    if action == "add":
        payload = vars(args).copy()
        try:
            entry = add_entry(kb, payload)
        except ValueError as exc:
            print(f"新增失败：{exc}")
            return 1
        save_kb(kb, kb_path)
        print(f"已新增知识条目 {entry['id']}：{entry['title']}（当前共 {len(kb['entries'])} 条）")
        return 0

    if action == "update":
        payload = vars(args).copy()
        try:
            entry = update_entry(kb, args.id, payload)
        except (KeyError, ValueError) as exc:
            print(f"更新失败：{exc}")
            return 1
        save_kb(kb, kb_path)
        print(f"已更新 {entry['id']}（版本 v{entry['version']}，{entry['updated_at']}）")
        return 0

    if action == "delete":
        entry = find_entry(kb, args.id)
        if not entry:
            print(f"找不到条目：{args.id}")
            return 1
        if not getattr(args, "yes", False):
            print(f"将删除 {entry['id']}《{entry['title']}》。确认删除请追加 --yes。")
            return 1
        delete_entry(kb, args.id)
        save_kb(kb, kb_path)
        print(f"已删除 {entry['id']}《{entry['title']}》（剩余 {len(kb['entries'])} 条）")
        return 0

    if action == "stats":
        stats = kb_stats(kb)
        print(f"知识库统计（更新时间 {stats['updated_at']}）：共 {stats['total']} 条")
        for cat, label in CATEGORY_LABELS.items():
            print(f"  {label:<6} {stats['by_category'].get(cat, 0):>3} 条")
        print("  状态分布：" + "，".join(f"{k} {v} 条" for k, v in stats["by_status"].items()))
        return 0

    if action == "export":
        out = export_markdown(kb, getattr(args, "out", None))
        print(f"已导出 Markdown：{out}")
        return 0

    print("未知知识库操作。可用：list / search / show / add / update / delete / stats / export")
    return 1
