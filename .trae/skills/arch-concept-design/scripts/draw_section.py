"""剖面图：自动选择剖切位置，绘制切到的体量、楼板、核心筒、地下车库、庭院配景与标高尺寸。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from common import fmt_int, fmt_num
from draw_common import dim_h, dim_v, kv_table, legend, new_sheet, person, sidebar_heading, tree_elev
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text

SECTION_META = {
    "1-1": {"cn": "1-1 剖面图", "en": "SECTION 1-1 · EAST–WEST", "axis": "ew"},
    "2-2": {"cn": "2-2 剖面图", "en": "SECTION 2-2 · NORTH–SOUTH", "axis": "ns"},
}


def _choose_cut(blocks: list[dict], axis: str) -> float:
    """在一组候选坐标中选能切到最多/最重要体量的剖切线。"""
    if axis == "ew":
        centers = [b["y"] + b["d"] / 2 for b in blocks]
        edges = sorted({b["y"] for b in blocks} | {b["y"] + b["d"] for b in blocks})
        gaps = [(edges[i] + edges[i + 1]) / 2 for i in range(len(edges) - 1)]
        cands = centers + gaps
    else:
        centers = [b["x"] + b["w"] / 2 for b in blocks]
        edges = sorted({b["x"] for b in blocks} | {b["x"] + b["w"] for b in blocks})
        gaps = [(edges[i] + edges[i + 1]) / 2 for i in range(len(edges) - 1)]
        cands = centers + gaps
    best, best_score = cands[0] if cands else 0.0, -1e9
    for c in cands:
        hit = []
        for b in blocks:
            lo, hi = (b["y"], b["y"] + b["d"]) if axis == "ew" else (b["x"], b["x"] + b["w"])
            if lo + 0.6 < c < hi - 0.6:
                hit.append(b)
        if not hit:
            continue
        # 是否跨越多个分离体量（中间形成庭院/街巷）
        spans = []
        for b in hit:
            lo_, hi_ = (b["x"], b["x"] + b["w"]) if axis == "ew" else (b["y"], b["y"] + b["d"])
            spans.append((lo_, hi_, b["floors"]))
        spans.sort()
        gap_bonus = 0.0
        for i in range(len(spans) - 1):
            if spans[i + 1][0] - spans[i][1] > 4.0:
                gap_bonus += 3.0
        width_m = sum(s[1] - s[0] for s in spans)
        max_fl = max(b["floors"] for b in hit)
        # 避免切在核心筒边缘：中心候选略加分
        center_bonus = 0.8 if any(abs(c - cc) < 0.3 for cc in centers) else 0.0
        score = len(hit) * 4.5 + gap_bonus + width_m / 55.0 + max_fl * 0.45 + center_bonus
        # 优先不切穿过窄的端部
        if width_m / len(hit) < 12:
            score -= 4.0
        if score > best_score:
            best, best_score = c, score
    return best


def draw_section_sheet(direction: dict, analysis: dict, pal: dict, sec_id: str, sheet_no: str, out_svg: Path) -> Path:
    meta = SECTION_META[sec_id]
    axis = meta["axis"]
    blocks = direction["blocks"]
    env = direction["massing"]["envelope"]
    st = direction["stats"]
    W, H = float(analysis["site"]["width_m"]), float(analysis["site"]["depth_m"])
    cut = _choose_cut(blocks, axis)
    if axis == "ew":
        hit = [b for b in blocks if b["y"] + 0.6 < cut < b["y"] + b["d"] - 0.6]
        hit.sort(key=lambda b: b["x"])
        u0 = lambda b: b["x"]
        u1 = lambda b: b["x"] + b["w"]
        behind = [b for b in blocks if b["y"] > cut and b not in hit]
        view_txt = f"沿东西向剖切（剖切线位于南北向 {cut:.0f}m 处），视点向北"
        span_total = W
    else:
        hit = [b for b in blocks if b["x"] + 0.6 < cut < b["x"] + b["w"] - 0.6]
        hit.sort(key=lambda b: b["y"])
        u0 = lambda b: b["y"]
        u1 = lambda b: b["y"] + b["d"]
        behind = [b for b in blocks if b["x"] > cut and b not in hit]
        view_txt = f"沿南北向剖切（剖切线位于东西向 {cut:.0f}m 处），视点向东"
        span_total = H
    if not hit:
        hit = [max(blocks, key=lambda b: b["floors"])]

    # 地下车库是否被剖到
    bm = st["basement"]["rect"]
    if axis == "ew":
        basement_hit = (bm["y"] + 0.5 < cut < bm["y"] + bm["d"] - 0.5)
        bu0, bu1 = bm["x"], bm["x"] + bm["w"]
    else:
        basement_hit = (bm["x"] + 0.5 < cut < bm["x"] + bm["w"] - 0.5)
        bu0, bu1 = bm["y"], bm["y"] + bm["d"]
    basement_depth = 4.0 * int(st["basement"]["levels"])
    max_h = max(b["height_m"] for b in hit)
    min_u = min(u0(b) for b in hit)
    max_u = max(u1(b) for b in hit)
    margin = max(12.0, (max_u - min_u) * 0.12)
    dom_u0, dom_u1 = max(0.0, min_u - margin), min(span_total, max_u + margin)
    if dom_u1 - dom_u0 < 20:
        dom_u1 = dom_u0 + 20
    total_span = dom_u1 - dom_u0

    fac_elems = "、".join(f"{b['id']} {b['name']}（{b['floors']}F）" for b in hit)
    notes = (
        f"{meta['cn']}：{view_txt}，剖切到 {fac_elems}。层高按首层 4.5m + 标准层 4.2m + 女儿墙 0.9m 表达，最高点 {max_h:.1f}m；"
        f"地下 {st['basement']['levels']} 层车库按概念层高 4.0m 示意。室内隔墙、家具、核心筒、地下停车与景观配景均为概念表达，"
        "梁柱截面、设备管线、净高、防火分区与结构标高需在深化阶段专项设计。"
    )
    svg, layout = new_sheet(meta["cn"], meta["en"], direction, analysis, pal, sheet_no, notes=notes)
    dx, dy, dw, dh = layout["draw"]

    ground_y = dy + dh - 168
    top_y_min = dy + 32
    s_w = (dw - 56) / total_span
    s_h = (ground_y - top_y_min - 46) / (max_h + 5.0)
    s = min(s_w, s_h)
    left0 = dx + (dw - total_span * s) / 2
    X = lambda u: left0 + (u - dom_u0) * s
    Z = lambda z: ground_y - z * s

    # 天空与远景
    sky = svg.linear([("0%", pal["sky_top"]), ("65%", pal["sky_bottom"]), ("100%", pal["paper"])])
    svg.add(rect(dx, dy, dw, ground_y - dy + 6, fill=sky))
    glow = svg.radial([("0%", pal["glow"], 0.6), ("60%", pal["glow"], 0.2), ("100%", pal["glow"], 0)])
    svg.add(circle(X(dom_u0 + total_span * 0.72), dy + 100, 145, fill=glow))
    rnd = random.Random(55 + sum(ord(c) for c in direction["id"] + sec_id))
    # 背景远处树线与邻建
    for k in range(12):
        tx = dx + 30 + k * (dw - 60) / 11 + rnd.uniform(-12, 12)
        tree_elev(svg, tx, ground_y + 2, rnd.uniform(48, 78), pal, seed=k, opacity=0.24)

    # 未剖到但位于视点后方的体量：淡色剪影
    for b in behind:
        ux0, ux1 = (b["x"], b["x"] + b["w"]) if axis == "ew" else (b["y"], b["y"] + b["d"])
        x0, x1 = X(ux0), X(ux1)
        if x1 < dx or x0 > dx + dw:
            continue
        top = Z(b["height_m"])
        svg.add(rect(x0, top, x1 - x0, ground_y - top, fill=pal["facade"], opacity=0.22, stroke=pal["muted"], sw=0.5))
        for fl in range(1, b["floors"]):
            yz = Z(4.5 + (fl - 1) * 4.2)
            svg.add(line(x0 + 2, yz, x1 - 2, yz, stroke=pal["muted"], sw=0.4, opacity=0.22))

    # 地面与地下土体
    earth_grad = svg.linear([("0%", pal["earth"]), ("100%", pal["paper_alt"])])
    svg.add(rect(dx, ground_y, dw, dy + dh - ground_y + 8, fill=earth_grad, opacity=0.9))
    # 土层斜纹
    for k in range(26):
        xx = dx + 8 + k * 46
        svg.add(line(xx, ground_y + 4, xx + 26, ground_y + 40, stroke=pal["muted"], sw=0.45, opacity=0.18))
    svg.add(line(dx, ground_y, dx + dw, ground_y, stroke=pal["ink"], sw=2.6))

    # 庭院/广场地面景观（剖切块之间的空地）
    def gap_landscape() -> None:
        sorted_hit = sorted(hit, key=lambda b: u0(b))
        intervals = []
        prev = dom_u0
        for b in sorted_hit:
            a, z = u0(b), u1(b)
            if a - prev > 2.0:
                intervals.append((prev, a))
            prev = max(prev, z)
        if dom_u1 - prev > 2.0:
            intervals.append((prev, dom_u1))
        for i, (a, z) in enumerate(intervals):
            gx0, gx1 = X(a) + 3, X(z) - 3
            w = gx1 - gx0
            if w < 22:
                continue
            # 铺装 / 草地 / 水院
            svg.add(rect(gx0, ground_y - 2, w, 4, fill=pal["landscape_light"], opacity=0.95))
            n_tree = max(1, int(w / 85))
            for k in range(n_tree):
                tx = gx0 + w * (k + 0.5) / n_tree + rnd.uniform(-8, 8)
                tree_elev(svg, tx, ground_y + 1, s * rnd.uniform(5.6, 7.6), pal, seed=100 + i * 5 + k, opacity=0.97)
            n_pp = max(1, int(w / 55))
            for k in range(n_pp):
                px_ = gx0 + w * (k + 0.3) / n_pp + rnd.uniform(-7, 7)
                person(svg, px_, ground_y + 3, 1.72 * s, color=pal["line"], opacity=0.7, pose=k % 2)
            if direction["archetype"] == "courtyard" and axis == "ew" and i == 0:
                # 水院水面
                ww = min(w * 0.5, s * 26)
                wx = gx0 + (w - ww) / 2
                svg.add(rect(wx, ground_y - 1.2, ww, 3.0, fill=pal["water"], opacity=0.92))
                svg.add(text(wx + ww / 2, ground_y - 7, "中央水院", size=7.8, fill=pal["muted"], anchor="middle", weight="bold"))
                # 廊桥
                bxx = gx0 + w * 0.72
                svg.add(rect(bxx, ground_y - s * 3.2, s * 10, s * 0.35, fill=pal["timber"], opacity=0.95))
                svg.add(line(bxx + 2, ground_y - s * 3.0, bxx + 2, ground_y, stroke=pal["timber_dark"], sw=1.2))
                svg.add(line(bxx + s * 10 - 2, ground_y - s * 3.0, bxx + s * 10 - 2, ground_y, stroke=pal["timber_dark"], sw=1.2))
            elif direction["archetype"] == "staggered" and i == 0:
                svg.add(text(gx0 + w * 0.5, ground_y - 6, "下沉花园 / 公共庭院", size=7.8, fill=pal["muted"], anchor="middle", weight="bold"))
            elif direction["archetype"] == "cluster":
                svg.add(text(gx0 + w * 0.5, ground_y - 6, "创意街巷", size=7.8, fill=pal["muted"], anchor="middle", weight="bold"))

    gap_landscape()

    # 地下车库剖面
    if basement_hit:
        bx0, bx1 = X(bu0), X(bu1)
        by_top = ground_y
        by_bot = ground_y + basement_depth * s
        svg.add(rect(bx0, by_top, bx1 - bx0, by_bot - by_top, fill=pal["paper_alt"], opacity=0.94))
        # 地下外墙与底板
        wt = max(5.0, 0.35 * s)
        svg.add(rect(bx0, by_top, wt, by_bot - by_top, fill=pal["section_cut"]))
        svg.add(rect(bx1 - wt, by_top, wt, by_bot - by_top, fill=pal["section_cut"]))
        svg.add(rect(bx0, by_bot - wt, bx1 - bx0, wt, fill=pal["section_cut"]))
        # 顶板
        svg.add(rect(bx0, by_top, bx1 - bx0, max(4.0, 0.3 * s), fill=pal["section_cut"], opacity=0.9))
        # 地库内车位/柱/车
        inner_y0 = by_top + max(4.0, 0.3 * s)
        # 柱子
        nx = max(2, int((bu1 - bu0) / 8.4))
        for k in range(nx + 1):
            xx = bx0 + (bx1 - bx0) * k / max(nx, 1)
            if bx0 + 5 < xx < bx1 - 5:
                svg.add(rect(xx - 2.0, inner_y0, 4.0, by_bot - by_top - wt - 1, fill=pal["core"], opacity=0.75))
        # 汽车剪影
        n_car = int((bx1 - bx0) / (s * 8.5))
        for k in range(min(n_car, 10)):
            cx = bx0 + 24 + k * (bx1 - bx0 - 48) / max(1, min(n_car, 10) - 1) if min(n_car, 10) > 1 else (bx0 + bx1) / 2
            cy = by_bot - wt
            cw, ch = 4.4 * s, 1.35 * s
            svg.add(rect(cx - cw / 2, cy - ch, cw, ch * 0.62, fill=pal["muted"], opacity=0.55, rx=ch * 0.2))
            svg.add(rect(cx - cw * 0.28, cy - ch - ch * 0.42, cw * 0.56, ch * 0.46, fill=pal["muted"], opacity=0.45, rx=2))
            svg.add(circle(cx - cw * 0.28, cy - ch * 0.08, max(1.6, 0.32 * s), fill=pal["line"], opacity=0.65))
            svg.add(circle(cx + cw * 0.28, cy - ch * 0.08, max(1.6, 0.32 * s), fill=pal["line"], opacity=0.65))
        p = ((bx0 + bx1) / 2, by_bot - wt - 0.9 * s)
        svg.add(text(p[0], p[1], f"地下车库 B1（停车 + 设备）·  {int(st['basement']['levels'])} 层 / 层高约 4.0m", size=7.8, fill=pal["ink"], weight="bold", anchor="middle"))
        # 地库尺寸
        dim_v(svg, bx1 + 16, by_top, by_bot, f"{basement_depth:.1f}m", pal["muted"], bg=pal["earth"], size=7.6, label_left=False)
        # 地库顶板上覆土带
        svg.add(rect(bx0, ground_y - 2, bx1 - bx0, 3, fill=pal["landscape_light"], opacity=0.85))

    # 剖切体量
    for b in hit:
        _draw_cut_block(svg, b, X(u0(b)), X(u1(b)), ground_y, s, pal, direction, analysis)

    # 前景树与人（剖切块外部）
    for k in range(9):
        tx = dx + 40 + k * (dw - 80) / 8
        # 仅放在没有切块的位置
        blocked = any(X(u0(b)) - 12 < tx < X(u1(b)) + 12 for b in hit)
        if not blocked and rnd.random() < 0.75:
            tree_elev(svg, tx, ground_y + 2, s * rnd.uniform(5.2, 7.2), pal, seed=300 + k, opacity=0.9)

    # 标高与尺寸
    _section_levels(svg, X(dom_u1) - 6, ground_y, s, max_h, pal, hit)
    dim_h(svg, X(u0(hit[0])), X(u1(hit[-1])), ground_y + 54, f"{max_u - min_u:.0f} m", pal["muted"], bg=pal["earth"], size=8.4)
    dim_v(svg, X(dom_u0) + 18, Z(max_h), ground_y, f"{max_h:.1f} m", pal["muted"], bg=pal["paper"], size=8.4, label_left=False)
    # 视点/剖切号
    svg.add(text(62, 170, view_txt, size=8.8, fill=pal["muted"], spacing=0.8))
    svg.add(text(62, 222, sec_id, size=52, fill=pal["accent"], opacity=0.14, weight="bold"))
    svg.add(text(62 + 86, 220, meta["cn"].replace("图", ""), size=17, fill=pal["ink"], opacity=0.16, weight="bold"))

    # 侧栏
    _section_sidebar(svg, layout, direction, analysis, pal, sec_id, axis, cut, hit, fac_elems, max_h, basement_hit, span_total)

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


def _draw_cut_block(svg: SVG, b: dict, x0: float, x1: float, ground_y: float, s: float, pal: dict, direction: dict, analysis: dict) -> None:
    w = max(x1 - x0, 8.0)
    h = b["height_m"]
    top = ground_y - h * s
    floors = int(b["floors"])
    ground_h, upper_h, parapet = 4.5, 4.2, 0.9
    # 室内底色
    svg.add(rect(x0, top, w, ground_y - top, fill=pal["section_fill"], stroke=pal["ink"], sw=0.9))
    # 室内功能淡色区分
    role_tint = {"main": "#F6F1E7", "culture": "#F1EADD", "commercial": "#F8EEE1", "shared": "#F4F0E6", "workshop": "#F2ECE2", "public": "#FAF5EB"}.get(b["role"], pal["section_fill"])
    svg.add(rect(x0 + 2, top + 3, w - 4, ground_y - top - 4, fill=role_tint, opacity=0.75))

    # 每层楼板、层高与室内
    levels = [0.0, ground_h]
    for k in range(1, floors):
        levels.append(ground_h + k * upper_h)
    levels = levels[:floors]  # 每层地面标高
    slab_t = max(2.4, 0.28 * s)
    for i, z in enumerate(levels):
        yf = ground_y - z * s
        if i > 0:
            svg.add(rect(x0, yf - slab_t / 2, w, slab_t, fill=pal["section_cut"], opacity=0.9))
        # 楼层踢脚/吊顶细线
        if i < floors - 1:
            # 室内分隔墙（每层随机 2~3 道，避开核心筒）
            n_bay = max(2, int(round((w / s) / 8.5)))
            hh = (levels[i + 1] if i + 1 < len(levels) else h - parapet) - z
            for k in range(1, n_bay):
                xx = x0 + w * k / n_bay
                svg.add(line(xx, yf, xx, yf - (hh - 0.3) * s, stroke=pal["ink"], sw=0.6, opacity=0.32))
    # 顶层屋面与女儿墙
    roof_y = ground_y - (h - parapet) * s
    svg.add(rect(x0, roof_y - 2.0, w, max(3.2, 0.26 * s), fill=pal["section_cut"], opacity=0.95))
    # 两侧女儿墙
    pw = max(3.0, 0.24 * s)
    svg.add(rect(x0, top, pw, roof_y - top + 2, fill=pal["section_cut"]))
    svg.add(rect(x1 - pw, top, pw, roof_y - top + 2, fill=pal["section_cut"]))
    # 屋顶绿化 / 露台
    if b.get("roof") == "green":
        svg.add(rect(x0 + pw, roof_y - 5.5, w - 2 * pw, 4.2, fill=pal["landscape"], opacity=0.85, rx=2))
        for k in range(max(1, int(w / 48))):
            tx = x0 + 14 + (w - 28) * k / max(1, int(w / 48) - 1)
            svg.add(circle(tx, roof_y - 8.5, 5.2, fill=pal["landscape_dark"], opacity=0.9))
            svg.add(circle(tx - 1.5, roof_y - 10, 3.5, fill=pal["landscape_light"], opacity=0.85))
    elif b.get("roof") == "terrace":
        svg.add(rect(x0 + pw + 2, roof_y - 3.2, w - 2 * pw - 4, 2.5, fill=pal["timber"], opacity=0.9))
        for k in range(int((w - 2 * pw) / 7)):
            svg.add(line(x0 + pw + 3 + k * 7, roof_y - 10, x0 + pw + 3 + k * 7, roof_y - 3, stroke=pal["frame"], sw=0.55, opacity=0.75))
        svg.add(line(x0 + pw + 2, roof_y - 10, x1 - pw - 2, roof_y - 10, stroke=pal["frame"], sw=0.8, opacity=0.8))
    elif b.get("roof") == "solar":
        for k in range(max(1, int(w / 26))):
            px_ = x0 + pw + 6 + k * 22
            if px_ + 16 > x1 - pw:
                break
            svg.add(polygon([(px_, roof_y - 3.0), (px_ + 15, roof_y - 3.0), (px_ + 12, roof_y - 9.5), (px_ - 1, roof_y - 9.5)],
                            fill=pal["glass_dark"], opacity=0.85))

    # 外墙切面（加粗，带一点剖切填充）
    wall_t = max(3.2, 0.32 * s)
    svg.add(rect(x0, ground_y, wall_t, -(h * s), fill=pal["section_cut"]))
    svg.add(rect(x1 - wall_t, ground_y, wall_t, -(h * s), fill=pal["section_cut"]))
    svg.add(rect(x0 - 1, top, w + 2, max(2.8, 0.22 * s), fill=pal["section_cut"], opacity=0.95))

    # 核心筒：竖向从首层到屋顶，上部贯通
    core_w = max(min(w * 0.2, s * 11.5), min(w * 0.36, 14.0))
    cx0 = x0 + (w - core_w) / 2
    cx1 = cx0 + core_w
    svg.add(rect(cx0, top + 2, core_w, ground_y - top - 2, fill="#CFCBC1", opacity=0.92))
    # 核心筒壁
    cwt = max(2.2, 0.22 * s)
    svg.add(rect(cx0, roof_y, cwt, ground_y - roof_y, fill=pal["core"], opacity=0.95))
    svg.add(rect(cx1 - cwt, roof_y, cwt, ground_y - roof_y, fill=pal["core"], opacity=0.95))
    # 每层核心筒隔板 / 楼梯折线
    for i, z in enumerate(levels):
        yf = ground_y - z * s
        svg.add(rect(cx0, yf - 1.2, core_w, 2.4, fill=pal["core"], opacity=0.8))
        y_top = yf - (ground_h if i == 0 else upper_h) * s
        if yf - y_top > 12:
            # 楼梯斜线
            steps = 4
            pts = []
            for st in range(steps + 1):
                pts.append((cx0 + cwt + 2 + (core_w - 2 * cwt - 4) * st / steps, yf - (yf - y_top) * (st % 2) * 0.85 - 4))
            svg.add(polyline(pts, stroke=pal["ink"], sw=0.65, opacity=0.55))
    # 核心筒标签
    p = (cx0 + core_w / 2, ground_y - 4.5 * s * 0.5)
    svg.add(rect(p[0] - 18, p[1] - 8, 36, 15, fill=pal["paper"], opacity=0.85, rx=2))
    svg.add(text(p[0], p[1] + 3.2, "核心筒", size=6.8, fill=pal["ink"], weight="bold", anchor="middle"))

    # 室内人物
    for z_i in range(min(floors, 3)):
        z = levels[z_i]
        for j, frac in enumerate((0.16, 0.8)):
            px_ = x0 + w * frac + (rnd_shift(b, z_i, j))
            if cx0 - 8 < px_ < cx1 + 8:
                continue
            person(svg, px_, ground_y - z * s - 1.2, 1.68 * s, color=pal["line"], opacity=0.55, pose=j % 2)
    # 体块标签
    label = f"{b['id']} · {b['name']} ｜ {b['floors']}F · H={b['height_m']:.1f}m"
    fs = 8.0
    tw = sum(1.0 if ord(c) > 255 else 0.58 for c in label) * fs + 14
    if top - 22 > 148:
        svg.add(rect(x0 + w / 2 - tw / 2, top - 23, tw, 18, fill=pal["paper"], opacity=0.92, stroke=pal["ink"], sw=0.5, rx=2))
        svg.add(text(x0 + w / 2, top - 10, label, size=fs, fill=pal["ink"], weight="bold", anchor="middle"))
    # 首层入口/空间标高文字（放在室内左侧）
    if w > 54:
        svg.add(text(x0 + 9, ground_y - ground_h * s * 0.42, b["name"], size=7.2, fill=pal["muted"], opacity=0.9))


def rnd_shift(b: dict, i: int, j: int) -> float:
    return (((sum(ord(c) for c in str(b["id"])) * 7 + i * 13 + j * 5) % 9) - 4) * 2.0


def _section_levels(svg: SVG, x: float, ground_y: float, s: float, max_h: float, pal: dict, hit: list[dict]) -> None:
    levels = [0.0, 4.5]
    z = 4.5 + 4.2
    while z < max_h - 0.5:
        levels.append(z)
        z += 4.2
    levels.append(max_h)
    shown = [levels[0], levels[1]] + [v for i, v in enumerate(levels[2:-1]) if i % 2 == 0] + [levels[-1]]
    for v in shown:
        y = ground_y - v * s
        svg.add(line(x - 5, y, x + 6, y, stroke=pal["ink"], sw=0.7))
        svg.add(polygon([(x, y), (x - 4.2, y - 6.5), (x + 4.2, y - 6.5)], fill="none", stroke=pal["ink"], sw=0.65))
        lab = "±0.000" if v == 0 else ("屋顶" if v >= max_h - 0.05 else f"{v:.3f}")
        svg.add(text(x + 9, y + 2.5, lab, size=7.2, fill=pal["muted"]))


def _section_sidebar(svg: SVG, layout: dict, direction: dict, analysis: dict, pal: dict, sec_id: str, axis: str,
                     cut: float, hit: list[dict], fac_elems: str, max_h: float, basement_hit: bool, span_total: float) -> None:
    sx, sy, sw, sh = layout["sidebar"]
    st = direction["stats"]
    y = sidebar_heading(svg, layout, sy + 26, "剖面信息", "SECTION DATA")
    direction_text = "东西向 / 向北看" if axis == "ew" else "南北向 / 向东看"
    rows = [
        ("剖面编号", f"{sec_id} 剖面"),
        ("剖切方向", direction_text),
        ("剖切位置", f"距南/西边界约 {cut:.0f} m"),
        ("切到体量", f"{len(hit)} 栋"),
        ("层高体系", "首层 4.5m / 标准层 4.2m"),
        ("最高点", f"{max_h:.1f} m"),
        ("地下车库", ("已剖到 B1" if basement_hit else "本剖面未切到")),
        ("女儿墙 / 设备", "0.9m，设备内藏"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=24.2, font_size=8.9)
    y += 12
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    y = legend(svg, sx + 16, y + 6, [
        ("wall_cut", "剖切墙体 / 楼板"), ("glass", "玻璃 / 窗"),
        ("green", "屋顶绿化 / 庭院"), ("terrace", "露台 / 木平台"),
        ("core", "核心筒 / 设备"), ("parking", "地下车库"),
        ("water", "水景"), ("paving", "铺装 / 地面"),
    ], pal, cols=2, col_w=154, row_h=22, font_size=8.3)
    y += 8
    y = sidebar_heading(svg, layout, y, "剖面设计要点", "NOTES")
    for t, d in [
        ("竖向分区", f"首层 4.5m 布置公共客厅、展览与共享大厅；上部 4.2m 标准层布置办公、工坊与共享服务，最高 {max_h:.1f}m 不超限高。"),
        ("核心筒", "核心筒从首层贯通至屋顶，楼梯与电梯上下对齐；首层与庭院、地下车库通过电梯厅联系。"),
        ("地下空间", f"地下 {st['basement']['levels']} 层车库，层高约 4.0m，覆土与顶板降板在深化阶段结合景观确定。"),
    ]:
        if y > 878:
            break
        svg.add(text(sx + 16, y + 4, t, size=9.0, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 16, y + 18.5, d, 8.2, pal["muted"], sw - 34, line_h=12.0)
        y += 6
    # 索引小图
    kp_y = 892
    if y > kp_y:
        kp_y = min(y + 4, 900)
    kx, ky, kw, kh = sx + 16, kp_y, sw - 32, 50
    svg.add(rect(kx, ky, kw, kh, fill=pal["paper"], stroke=pal["ink"], sw=0.5, opacity=0.8))
    W, H = float(analysis["site"]["width_m"]), float(analysis["site"]["depth_m"])
    sc = min((kw - 62) / W, (kh - 10) / H)
    ox = kx + 8 + (kw - 62 - W * sc) / 2
    oy = ky + kh - 5
    svg.add(rect(ox, oy - H * sc, W * sc, H * sc, fill="none", stroke=pal["muted"], sw=0.5, dash="2 2"))
    for b in direction["blocks"]:
        svg.add(rect(ox + b["x"] * sc, oy - (b["y"] + b["d"]) * sc, b["w"] * sc, b["d"] * sc, fill=pal["muted"], opacity=0.45))
    if axis == "ew":
        yy = oy - cut * sc
        svg.add(line(ox - 4, yy, ox + W * sc + 4, yy, stroke=pal["accent"], sw=1.4, dash="4 2"))
        svg.add(polygon([(ox + W * sc + 6, yy), (ox + W * sc, yy - 3), (ox + W * sc, yy + 3)], fill=pal["accent"]))
        svg.add(text(ox + W * sc + 10, yy + 3, sec_id, size=7.4, fill=pal["accent"], weight="bold"))
    else:
        xx = ox + cut * sc
        svg.add(line(xx, oy - H * sc - 4, xx, oy + 4, stroke=pal["accent"], sw=1.4, dash="4 2"))
        svg.add(polygon([(xx, oy - H * sc - 6), (xx - 3, oy - H * sc), (xx + 3, oy - H * sc)], fill=pal["accent"]))
        svg.add(text(xx + 5, oy - H * sc - 2, sec_id, size=7.4, fill=pal["accent"], weight="bold"))
    svg.add(text(kx + kw - 6, ky + 12, "剖切索引", size=7.2, fill=pal["muted"], anchor="end"))
