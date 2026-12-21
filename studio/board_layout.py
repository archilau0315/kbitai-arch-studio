"""协作画布的分区与一键整理：按方案 A/B/C 打组排布，避免卡片越铺越乱。

只负责几何计算（哪个方案区、放在哪里），不写盘；读写由 board.py 负责。
"""
from __future__ import annotations

import math
import re

ZONE_TITLES = {"A": "方案 A", "B": "方案 B", "C": "方案 C"}
MISC_KEY = ""
MISC_TITLE = "综合与待归类"

GAP_X = 36
GAP_Y = 40
ROW_W = 1080
HEAD_H = 62
PAD = 26
MIN_W = 560
START_X = 70
START_Y = 60
BAND_GAP = 56

_DIR_REL = re.compile(r"(?:^|/)directions?/([a-z])(?:/|$)", re.I)
_FILE_PREFIX = re.compile(r"^([a-c])[_-]", re.I)
_PLAN_TEXT = re.compile(r"(?:方案|direction|scheme|option)\s*([a-c])", re.I)


def zone_title(key: str) -> str:
    if not key:
        return MISC_TITLE
    return ZONE_TITLES.get(key, f"方案 {key}")


def direction_of(card: dict, by_id: dict | None = None, depth: int = 0) -> str:
    """判断卡片属于哪个方案区：先看关联图纸路径，再看标题文字，最后跟随父卡片。"""
    for rel in (card.get("ref_rel"), card.get("source_rel")):
        rel = str(rel or "")
        if not rel:
            continue
        m = _DIR_REL.search(rel)
        if m:
            return m.group(1).upper()
        m = _FILE_PREFIX.match(rel.split("/")[-1])
        if m:
            return m.group(1).upper()
    for key in ("ref_title", "title"):
        m = _PLAN_TEXT.search(str(card.get(key) or ""))
        if m:
            return m.group(1).upper()
    pid = card.get("parent_id")
    if pid and by_id and depth < 4 and by_id.get(pid):
        return direction_of(by_id[pid], by_id, depth + 1)
    return ""


def card_size(card: dict) -> tuple[int, int]:
    """估算卡片占位（与 styles.css 里的卡片宽度/文字区高度上限一致）。"""
    if card.get("type") == "image":
        try:
            w = int(float(card.get("w") or 420))
            h = int(float(card.get("h") or 280))
        except Exception:
            return 420, 280
        return max(240, w), max(160, h)
    width = 342 if card.get("type") == "reply" else 292
    text = str(card.get("text") or card.get("title") or "")
    lines = max(1, math.ceil(len(text) / 18))
    body = min(240, max(24, lines * 21))
    extra = 44 if card.get("type") == "opinion" else 0
    return width, 34 + body + 12 + 44 + extra


def _ordered(items: list[dict]) -> list[dict]:
    """同一分区内先排意见卡，且让它的 AI 回应紧跟其后，再排图片与其他卡片。"""
    by_parent: dict[str, list[dict]] = {}
    for c in items:
        pid = c.get("parent_id")
        if pid:
            by_parent.setdefault(pid, []).append(c)
    seq: list[dict] = []
    seen: set[str] = set()
    for c in sorted(items, key=lambda x: (str(x.get("at") or ""), str(x.get("id") or ""))):
        if c.get("type") != "opinion":
            continue
        for item in [c] + by_parent.get(c.get("id"), []):
            cid = str(item.get("id"))
            if cid not in seen:
                seen.add(cid)
                seq.append(item)
    for c in items:
        cid = str(c.get("id"))
        if cid not in seen:
            seen.add(cid)
            seq.append(c)
    return seq


def _rows(items: list[dict]) -> list[list[dict]]:
    rows: list[list[dict]] = []
    cur: list[dict] = []
    width = 0
    for c in items:
        w, _h = card_size(c)
        if cur and width + GAP_X + w > ROW_W:
            rows.append(cur)
            cur, width = [], 0
        width += (w + GAP_X) if cur else w
        cur.append(c)
    if cur:
        rows.append(cur)
    return rows


def _row_width(row: list[dict]) -> int:
    return sum(card_size(c)[0] for c in row) + GAP_X * max(0, len(row) - 1)


def zone_groups(cards: list[dict]) -> list[tuple[str, str, list[dict]]]:
    by_id = {str(c.get("id")): c for c in cards}
    buckets: dict[str, list[dict]] = {}
    for c in cards:
        buckets.setdefault(direction_of(c, by_id), []).append(c)
    keys = [k for k in ("A", "B", "C") if buckets.get(k)]
    keys += sorted(k for k in buckets if k not in ("A", "B", "C"))
    return [(k, zone_title(k), buckets[k]) for k in keys]


def arrange(cards: list[dict]) -> list[dict]:
    """把卡片按分区重新排布：原地写入 x / y / zone，返回分区框列表。"""
    y = float(START_Y)
    rects: list[dict] = []
    for key, title, items in zone_groups(cards):
        seq = _ordered(items)
        rows = _rows(seq)
        band_w = max([_row_width(r) for r in rows] + [MIN_W]) + PAD * 2
        row_y = y + HEAD_H
        band_h = float(HEAD_H + PAD)
        for row in rows:
            x = START_X + PAD
            row_h = max(card_size(c)[1] for c in row)
            for c in row:
                w, _h = card_size(c)
                c["x"] = float(x)
                c["y"] = float(row_y)
                c["zone"] = key
                x += w + GAP_X
            row_y += row_h + GAP_Y
            band_h += row_h + GAP_Y
        band_h = band_h - GAP_Y + PAD
        rects.append({
            "key": key, "title": title, "count": len(seq),
            "x": float(START_X), "y": y, "w": float(band_w), "h": float(band_h),
        })
        y += band_h + BAND_GAP
    return rects


def zone_rects(cards: list[dict]) -> list[dict]:
    """按卡片当前位置算分区框，供前端画出方案分区背景。"""
    if not cards:
        return []
    out: list[dict] = []
    for key, title, items in zone_groups(cards):
        xs, ys, x2, y2 = [], [], [], []
        for c in items:
            w, h = card_size(c)
            try:
                x = float(c.get("x") or 0)
                yy = float(c.get("y") or 0)
            except Exception:
                x, yy = 0.0, 0.0
            xs.append(x)
            ys.append(yy)
            x2.append(x + w)
            y2.append(yy + h)
        out.append({
            "key": key, "title": title, "count": len(items),
            "x": round(min(xs) - 22, 1), "y": round(min(ys) - 50, 1),
            "w": round(max(x2) - min(xs) + 44, 1), "h": round(max(y2) - min(ys) + 72, 1),
        })
    return out
