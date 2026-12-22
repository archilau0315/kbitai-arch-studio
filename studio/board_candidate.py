"""选中成果的候选版本：复制一份可编辑草稿，并排放在原件右侧。

只动画布数据，不碰项目成果文件；采纳/丢弃都只是打标，原件内容永远不被覆盖。
比较是纯本地计算（不调模型）：把两张卡的类型、专业、状态、字数和行级差异算清。
版本谱系：同一张原件的所有候选共用一条谱系，带版本号、父版本与分支；采纳只有一枚指针，切换采用不删历史。
"""
from __future__ import annotations

import threading
import uuid

from . import board

_LOCK = threading.RLock()
LABEL_DRAFT = "候选版本（待采纳）"
LABEL_ADOPTED = "已采纳的新版本"
LABEL_DROPPED = "已丢弃的候选"
LABEL_REPLACED = "历史版本（已被更新版本替换）"


def _find(cards: list[dict], card_id: str) -> dict:
    return next((c for c in cards if c.get("id") == card_id), None)


def _lineage_of(cards: list[dict], card: dict) -> str:
    """谱系根编号：老数据没写 lineage 时沿父链上溯到非候选卡（根卡）。"""
    line = str(card.get("lineage") or "")
    if line:
        return line
    cur, seen = card, set()
    while cur.get("type") == "candidate" and cur.get("parent_id"):
        pid = str(cur.get("parent_id"))
        if pid in seen:
            return pid
        seen.add(pid)
        parent = _find(cards, pid)
        if not parent:
            return pid
        if str(parent.get("lineage") or ""):
            return str(parent["lineage"])
        cur = parent
    return str(cur.get("id") or "")


def _version_map(cards: list[dict]) -> dict[str, int]:
    """版本序号：同一谱系内按创建时间递增，根卡记为 0；老数据缺序号时现算（只算不写）。"""
    groups: dict[str, list[dict]] = {}
    for c in cards:
        if c.get("type") == "candidate":
            groups.setdefault(_lineage_of(cards, c), []).append(c)
    out: dict[str, int] = {}
    for group in groups.values():
        fixed = {str(c.get("id")): int(c["version"]) for c in group
                 if isinstance(c.get("version"), int) and c.get("version") > 0}
        top = max(fixed.values(), default=0)
        for c in sorted((c for c in group if str(c.get("id")) not in fixed),
                        key=lambda x: str(x.get("at") or "")):
            top += 1
            out[str(c.get("id"))] = top
        out.update(fixed)
    return out


def add_candidate(project_id: str, card_id: str, text: str = "") -> dict:
    """生成候选草稿：可从任意卡片或任意候选版本派生（跨节点分支），并排放在右侧，不覆盖原件。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        cards = board._load(root)
        src = _find(cards, card_id)
        if not src:
            raise ValueError("要改的卡片不存在，可能已被删除")
        if src.get("type") == "candidate" and src.get("status") == "dropped":
            raise ValueError("已丢弃的版本不能再往下派生，请换个版本继续")
        from_candidate = src.get("type") == "candidate"
        base = str(text or src.get("text") or src.get("title") or "").strip()
        if not base:
            raise ValueError("这张卡片没有可改的文字，请直接在画布上写要求")
        line = _lineage_of(cards, src)
        vmap = _version_map(cards)
        siblings = [c for c in cards if c.get("type") == "candidate" and c.get("parent_id") == card_id]
        version = max([vmap.get(str(c.get("id")), 0) for c in cards
                       if c.get("type") == "candidate" and _lineage_of(cards, c) == line], default=0) + 1
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "candidate",
            "parent_id": card_id,
            "lineage": line,
            "version": version,
            "source_kind": "candidate" if from_candidate else "card",
            "text": base[:2500],
            "source_text": base[:2500],
            "x": board._clamp(float(src.get("x", 120)) + 360 * (len(siblings) + 1)),
            "y": board._clamp(float(src.get("y", 120))),
            "role_id": src.get("role_id") or "",
            "role_name": src.get("role_name") or "",
            "ref_rel": src.get("ref_rel") or "",
            "ref_title": src.get("ref_title") or "",
            "title": str(src.get("title") or "")[:80],
            "label": LABEL_DRAFT,
            "status": "draft",
            "at": board.now_text(),
            "updated_at": board.now_text(),
        }
        cards.append(card)
        board._save(root, cards)
    return board._result(cards, card=card)


def _mark(project_id: str, card_id: str, status: str) -> tuple[list[dict], dict]:
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        cards = board._load(root)
        card = _find(cards, card_id)
        if not card or card.get("type") != "candidate":
            raise ValueError("这不是候选卡")
        if status == "adopted" and card.get("status") == "dropped":
            raise ValueError("已丢弃的候选不能采纳")
        line = _lineage_of(cards, card)
        card["lineage"] = line
        card["status"] = status
        card["label"] = LABEL_ADOPTED if status == "adopted" else LABEL_DROPPED
        card[f"{status}_at"] = board.now_text()
        card["updated_at"] = board.now_text()
        root_card = _find(cards, line)
        if status == "adopted":
            # 一条谱系只留一枚采用指针：旧版本降级为历史，内容与时间全部保留。
            for other in cards:
                if (other.get("type") == "candidate" and other.get("id") != card_id
                        and other.get("status") == "adopted" and _lineage_of(cards, other) == line):
                    other["status"] = "replaced"
                    other["label"] = LABEL_REPLACED
                    other["replaced_by"] = card_id
                    other["replaced_at"] = board.now_text()
                    other["updated_at"] = board.now_text()
            src = _find(cards, card.get("parent_id"))
            if src:
                src["superseded_by"] = card["id"]
                src["superseded_at"] = board.now_text()
            if root_card and root_card.get("type") != "candidate":
                root_card["adopted_candidate"] = card["id"]
                root_card["adopted_version"] = _version_map(cards).get(card_id, 0)
                root_card["adopted_at"] = board.now_text()
        elif root_card and root_card.get("adopted_candidate") == card_id:
            root_card["adopted_candidate"] = ""
            root_card["adopted_version"] = 0
            root_card["adopted_at"] = ""
        board._save(root, cards)
    return cards, card


def adopt(project_id: str, card_id: str) -> dict:
    """采纳候选：给候选和原件各打一个标记，原件文字保持原样（不覆盖正式成果）。"""
    cards, card = _mark(project_id, card_id, "adopted")
    return board._result(cards, card=card, note="原件内容保持原样，只标注“已出新版本”")


def drop(project_id: str, card_id: str) -> dict:
    cards, card = _mark(project_id, card_id, "dropped")
    return board._result(cards, card=card)


def apply_to_step(project_id: str, card_id: str, step_id: str) -> dict:
    """把已采纳的候选交给工作台的某个步骤：写成该步执行要求，不覆盖任何已生成文件。"""
    from . import projects

    step_id = str(step_id or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    step = next((s for s in (projects.get_project(project_id).get("steps") or [])
                 if s.get("id") == step_id), None)
    if not step:
        raise ValueError("请选择要交给的工作台步骤")
    if step.get("status") == "confirmed":
        raise ValueError("这一步已确认生效，如需修改请先在工作台重新执行该步骤")
    with _LOCK:
        cards = board._load(root)
        card = _find(cards, card_id)
        if not card or card.get("type") != "candidate":
            raise ValueError("这不是候选卡")
        if card.get("status") != "adopted":
            raise ValueError("请先采纳这一版候选，再交给工作台")
        if card.get("applied_step") == step_id:
            raise ValueError("这一版已经交给该步骤了")
        data = board._notes_load(root)
        board._notes_drop(data, card_id)
        data["notes"].setdefault(step_id, []).append({
            "card_id": card_id,
            "text": str(card.get("text") or "")[:1500],
            "ref_rel": str(card.get("ref_rel") or ""),
            "ref_title": str(card.get("ref_title") or ""),
            "from_candidate": True,
            "parent_id": str(card.get("parent_id") or ""),
            "at": board.now_text(),
        })
        board._notes_save(root, data)
        card["applied_step"] = step_id
        card["applied_step_name"] = step.get("name") or step_id
        card["applied_at"] = board.now_text()
        card["updated_at"] = board.now_text()
        board._save(root, cards)
        notes = data["notes"]
    return board._result(cards, card=card, step_notes=notes,
                         step={"id": step_id, "name": step.get("name") or step_id})


def lineage(project_id: str, card_id: str) -> dict:
    """版本谱系：根卡 + 全部版本（编号/父版本/状态/时间/来源/子分支）+ 唯一采用指针。"""
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    card = _find(cards, card_id)
    if not card:
        raise ValueError("卡片不存在，可能已被删除")
    line = _lineage_of(cards, card)
    vmap = _version_map(cards)
    root_card = _find(cards, line)
    versions = []
    for c in cards:
        if c.get("type") != "candidate" or _lineage_of(cards, c) != line:
            continue
        pid = str(c.get("parent_id") or "")
        parent = _find(cards, pid)
        versions.append({
            "id": c.get("id"),
            "version": vmap.get(str(c.get("id")), 0),
            "parent_id": pid,
            "parent_version": vmap.get(pid, 0),
            "parent_label": str((parent or {}).get("label") or (parent or {}).get("title") or ""),
            "source_kind": "candidate" if (parent or {}).get("type") == "candidate" else "card",
            "status": c.get("status") or "draft",
            "chars": len(str(c.get("text") or "")),
            "applied_step": c.get("applied_step") or "",
            "at": c.get("at") or "",
            "updated_at": c.get("updated_at") or "",
            "children": [],
        })
    versions.sort(key=lambda v: (v["version"], v["at"]))
    for v in versions:
        v["children"] = [o["version"] for o in versions if o["parent_id"] == v["id"]]
    adopted = next((v for v in versions if v["status"] == "adopted"), None)
    return {
        "lineage": line,
        "current": card.get("id"),
        "root": {
            "id": line,
            "type": (root_card or {}).get("type") or "",
            "label": str((root_card or {}).get("label") or ""),
            "title": str((root_card or {}).get("title") or ""),
            "text": str((root_card or {}).get("text") or "")[:160],
            "chars": len(str((root_card or {}).get("text") or "")),
            "exists": bool(root_card),
            "adopted_version": int((root_card or {}).get("adopted_version") or 0),
            "superseded_by": str((root_card or {}).get("superseded_by") or ""),
        },
        "versions": versions,
        "adopted": adopted.get("id") if adopted else "",
        "adopted_version": adopted.get("version") if adopted else 0,
        "count": len(versions),
        "branch_points": len([v for v in versions if v["children"]]),
    }


def _lines(card: dict) -> list[str]:
    text = str(card.get("text") or card.get("title") or "")
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def compare(project_id: str, ids) -> dict:
    """本地对比 2~3 张卡片：不调模型、不改数据，只算字段与行级差异。"""
    wanted = list(dict.fromkeys([str(i or "").strip() for i in (ids or []) if str(i or "").strip()]))
    if len(wanted) < 2:
        raise ValueError("请选择两张以上卡片再比较")
    wanted = wanted[:3]
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with board._LOCK:
        cards = board._load(root)
    picks = [_find(cards, i) for i in wanted]
    if any(p is None for p in picks):
        raise ValueError("有卡片已不存在，请重新选择")
    vmap = _version_map(cards)
    items = []
    for c in picks:
        text = str(c.get("text") or "")
        items.append({
            "id": c.get("id"), "type": c.get("type") or "", "label": c.get("label") or "",
            "title": str(c.get("title") or "")[:80], "status": c.get("status") or "",
            "role_name": c.get("role_name") or "", "ref_title": c.get("ref_title") or "",
            "parent_id": c.get("parent_id") or "", "chars": len(text),
            "at": c.get("at") or "",
            "lineage": _lineage_of(cards, c) if c.get("type") == "candidate" else "",
            "version": vmap.get(str(c.get("id")), 0) if c.get("type") == "candidate" else 0,
            "adopted": c.get("status") == "adopted",
        })
    la, lb = _lines(picks[0]), _lines(picks[1])
    only_a = [ln for ln in la if ln not in lb]
    only_b = [ln for ln in lb if ln not in la]
    return {
        "items": items,
        "diff": {
            "same": len([ln for ln in la if ln in lb]),
            "only_a": len(only_a), "only_b": len(only_b),
            "sample_a": only_a[0][:120] if only_a else "",
            "sample_b": only_b[0][:120] if only_b else "",
        },
        # 版本元数据：同一谱系时前端可标出“当前采用的是第几版”
        "same_lineage": len({it["lineage"] for it in items if it["lineage"]}) == 1,
        "adopted_version": next((it["version"] for it in items if it["adopted"]), 0),
    }


MERGE_MAX_LINES = 200
MERGE_MAX_CHARS = 2500


def _pair(project_id: str, base_id: str, other_id: str) -> tuple[dict, dict]:
    """取要比对/合并的两张卡；同一张卡不能和自己合并。"""
    base_id, other_id = str(base_id or "").strip(), str(other_id or "").strip()
    if not base_id or not other_id:
        raise ValueError("请选择要比对的两张卡片")
    if base_id == other_id:
        raise ValueError("同一张卡片不用合并，请换一张")
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        cards = board._load(root)
    a, b = _find(cards, base_id), _find(cards, other_id)
    if not a or not b:
        raise ValueError("有卡片已不存在，请重新选择")
    return a, b


def _brief(cards: list[dict], card: dict) -> dict:
    vmap = _version_map(cards)
    return {
        "id": card.get("id"),
        "title": str(card.get("title") or "")[:80],
        "label": str(card.get("label") or card.get("type") or ""),
        "version": int(vmap.get(str(card.get("id")), 0) or card.get("version") or 0),
        "chars": len(str(card.get("text") or "")),
    }


def merge_plan(project_id: str, base_id: str, other_id: str) -> dict:
    """逐行给出合并选项：我的行默认勾上，新建议里多出来的行默认不勾（默认保留我的）。"""
    a, b = _pair(project_id, base_id, other_id)
    la, lb = _lines(a), _lines(b)
    rows, seen = [], set()
    for ln in la:
        if ln in seen:
            continue
        seen.add(ln)
        rows.append({"text": ln, "in_base": True, "in_other": ln in lb, "keep": True})
    for ln in lb:
        if ln in seen:
            continue
        seen.add(ln)
        rows.append({"text": ln, "in_base": False, "in_other": True, "keep": False})
    cards = board._load(board._root(project_id))
    return {
        "base": _brief(cards, a),
        "other": _brief(cards, b),
        "lines": rows[:MERGE_MAX_LINES],
        "total": len(rows),
        "truncated": len(rows) > MERGE_MAX_LINES,
        "keep_count": len([r for r in rows[:MERGE_MAX_LINES] if r["keep"]]),
    }


def merge(project_id: str, base_id: str, other_id: str, lines) -> dict:
    """按勾选的行合成一张新候选版本：两版原样保留，原件正文不被覆盖。"""
    a, b = _pair(project_id, base_id, other_id)
    picked = [str(x).strip() for x in (lines or []) if str(x or "").strip()]
    if not picked:
        raise ValueError("至少要勾选一行内容才能合并")
    if len(picked) > MERGE_MAX_LINES:
        raise ValueError(f"合并后最多 {MERGE_MAX_LINES} 行，请先精简")
    text = "\n".join(picked)[:MERGE_MAX_CHARS]
    if not text.strip():
        raise ValueError("合并结果为空，请重新勾选")
    root = board._root(project_id)
    with _LOCK:
        cards = board._load(root)
        line = _lineage_of(cards, a)
        vmap = _version_map(cards)
        version = max([vmap.get(str(c.get("id")), 0) for c in cards
                       if c.get("type") == "candidate" and _lineage_of(cards, c) == line], default=0) + 1
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "candidate",
            "parent_id": str(a.get("id")),
            "lineage": line,
            "version": version,
            "source_kind": "candidate" if a.get("type") == "candidate" else "card",
            "text": text,
            "source_text": text,
            "merged_from": [str(a.get("id")), str(b.get("id"))],
            "merged_note": f"手工合并的第 {version} 版：共 {len(picked)} 行",
            "x": board._clamp(float(b.get("x", 120)) + 360),
            "y": board._clamp(float(b.get("y", 120))),
            "role_id": a.get("role_id") or "",
            "role_name": a.get("role_name") or "",
            "ref_rel": a.get("ref_rel") or "",
            "ref_title": a.get("ref_title") or "",
            "title": str(a.get("title") or "")[:80],
            "label": LABEL_DRAFT,
            "status": "draft",
            "at": board.now_text(),
            "updated_at": board.now_text(),
        }
        cards.append(card)
        board._save(root, cards)
    return board._result(cards, card=card,
                         note="合并结果是一张新的候选版本，原件和两版原文都还在，采纳与否由您决定")
