"""分析图与概念生成图：场地解读、策略框架、方案生成逻辑、比选图表。全部为 1600×900 演示比例。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from common import fmt_int, fmt_pct
from draw_plan import scheme_spaces
from palettes import REPORT_THEME, get_palette
from render import render_many
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text, wrap_text

DW, DH = 1600, 900
T = REPORT_THEME


def _bg(svg: SVG, project: str, tag: str, title: str, subtitle: str = "", accent: str = T["accent"]) -> None:
    svg.add(rect(0, 0, DW, DH, fill=T["paper"]))
    svg.add(rect(0, 0, DW, 8, fill=accent))
    svg.add(rect(56, 46, 5, 64, fill=accent))
    svg.add(text(74, 64, f"{project} ｜ {tag}", size=13, fill=T["muted"], spacing=1.2))
    svg.add(text(74, 108, title, size=34, fill=T["ink"], weight="bold", spacing=2))
    if subtitle:
        svg.add(text(DW - 56, 106, subtitle, size=13, fill=T["muted"], anchor="end"))
    svg.add(line(56, 134, DW - 56, 134, stroke=T["line"], sw=1.0))


def _arrow(svg: SVG, x1, y1, x2, y2, color, sw=2.4, dash=None, head=10) -> None:
    svg.add(line(x1, y1, x2, y2, stroke=color, sw=sw, dash=dash, cap="round"))
    ang = math.atan2(y2 - y1, x2 - x1)
    pts = [(x2, y2), (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42)),
           (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))]
    svg.add(polygon(pts, fill=color))


def _chip(svg: SVG, x, y, label, fill, text_col="#FFFFFF", size=11.5, pad=10) -> float:
    w = sum(1.0 if ord(c) > 255 else 0.56 for c in label) * size + pad * 2
    svg.add(rect(x, y, w, size + 10, fill=fill, rx=(size + 10) / 2))
    svg.add(text(x + w / 2, y + size + 1.5, label, size=size, fill=text_col, anchor="middle"))
    return w


# ---------------------------------------------------------------------------
# 1. 场地条件分析图
# ---------------------------------------------------------------------------
def draw_site_analysis(analysis: dict, out_svg: Path) -> Path:
    a = analysis
    site = a["site"]
    ind = a["indicators"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    svg = SVG(DW, DH)
    _bg(svg, a["meta"]["project_name"], "01 场地解读", "场地条件与设计命题", "SITE READING · 城市关系 · 资源与约束")

    # 地图区域
    mx0, my0, mw, mh = 56, 160, 940, 690
    svg.add(rect(mx0, my0, mw, mh, fill=T["white"], stroke=T["line"], sw=1.0, rx=6))
    ox = mx0 + 36
    oy = my0 + 44
    s = min((mw - 72) / (W + 46), (mh - 100) / (H + 36))
    X = lambda x: ox + (x + 30) * s
    Y = lambda y: my0 + mh - 42 - (y + 14) * s

    # 周边底色
    for k in range(7):
        svg.add(line(mx0 + 8, my0 + 20 + k * 96, mx0 + mw - 8, my0 + 20 + k * 96, stroke=T["line"], sw=0.5, opacity=0.18))
    # 水系（西）
    if site.get("has_water"):
        xw = X(-30)
        xw2 = X(-7)
        wg = svg.linear([("0%", "#CBE0E2"), ("100%", "#8FB6BC")], x2="100%", y2="0%")
        svg.add(rect(xw, my0 + 20, xw2 - xw, mh - 40, fill=wg))
        for k in range(7):
            yy = my0 + 70 + k * 88
            svg.add(path(f"M {xw + 12} {yy} q 18 -8 36 0 t 36 0", fill="none", stroke="#FFFFFF", sw=1.2, opacity=0.45))
        svg.add(text(xw + (xw2 - xw) / 2, my0 + 42, "滨江绿带 / 河道", size=11.5, fill=T["ink"], anchor="middle", spacing=1.0))
    # 绿带
    svg.add(rect(X(-7), Y(H + 14), X(-0.3) - X(-7), (H + 28) * s, fill="#B7C9A6", opacity=0.7))
    # 道路
    # 南侧主干道
    svg.add(rect(X(-26), Y(-3) , (W + 52) * s, 10 * s, fill="#C7C5BD"))
    svg.add(line(X(-26), Y(-3) - 5 * s, X(W + 26), Y(-3) - 5 * s, stroke="#FFFFFF", sw=2.0, dash="14 10", opacity=0.85))
    svg.add(text(X(W * 0.45), Y(-8.3), "南侧城市主干道 · 滨江大道 ｜ 城市展示面 / 人流来向", size=12.5, fill=T["ink"], anchor="middle", spacing=0.8))
    # 东侧次干道
    svg.add(rect(X(W + 2.0), Y(H + 12), 8 * s, (H + 30) * s, fill="#C7C5BD"))
    for k in range(11):
        yy = Y(4 + k * 14)
        svg.add(line(X(W + 6.0), yy, X(W + 6.0), yy - 12, stroke="#FFFFFF", sw=1.4, opacity=0.8))
    svg.add(f'<g transform="rotate(90 {X(W + 7.2)} {Y(H * 0.48)})">' + text(X(W + 7.2), Y(H * 0.48), "东侧次干道 · 创意路 ｜ 车行 / 后勤", size=11.5, fill=T["ink"], anchor="middle", spacing=1.0) + "</g>")
    # 北侧支路
    svg.add(rect(X(-26), Y(H + 10), (W + 52) * s, 6 * s, fill="#D2D0C8"))
    svg.add(text(X(W * 0.5), Y(H + 16), "北侧支路 · 书院街 ｜ 成熟居住社区（需控制噪声与压迫）", size=12, fill=T["ink"], anchor="middle", spacing=0.8))

    # 用地红线
    svg.add(rect(X(0), Y(H), W * s, H * s, fill=T["paper"], opacity=0.75, stroke=T["accent"], sw=2.2, dash="10 5 2 5"))
    # 退线包络
    sb = ind["setbacks_m"]
    svg.add(rect(X(sb["west"]), Y(H - sb["north"]), (W - sb["west"] - sb["east"]) * s, (H - sb["north"] - sb["south"]) * s,
                 fill="none", stroke=T["sage"], sw=1.4, dash="6 4"))
    svg.add(text(X(W / 2), Y(H - sb["north"]) - 7, f"退线包络 {W - sb['west'] - sb['east']:.0f}m × {H - sb['north'] - sb['south']:.0f}m", size=10.5, fill=T["sage"], anchor="middle"))
    # 尺寸
    _arrow(svg, X(0), Y(-13), X(W), Y(-13), T["muted"], 1.2, head=7)
    svg.add(rect(X(W / 2) - 42, Y(-13) - 20, 84, 18, fill=T["paper"]))
    svg.add(text(X(W / 2), Y(-13) - 6.5, f"用地东西 {W:.0f}m", size=11, fill=T["muted"], anchor="middle"))
    _arrow(svg, X(W + 13), Y(0), X(W + 13), Y(H), T["muted"], 1.2, head=7)
    svg.add(f'<g transform="rotate(90 {X(W + 13)} {Y(H / 2)})">' + text(X(W + 13), Y(H / 2), f"南北 {H:.0f}m", size=11, fill=T["muted"], anchor="middle") + "</g>")

    # 场地内：中心绿地/水院示意 + 树
    rnd = random.Random(7)
    for k in range(26):
        tx = X(rnd.uniform(2, W - 2))
        ty = Y(rnd.uniform(2, H - 2))
        svg.add(circle(tx, ty, rnd.uniform(4, 9), fill="#93AE86", opacity=0.5))
    # 视线与流线
    # 主入口（南）
    _arrow(svg, X(W * 0.5), Y(-8), X(W * 0.5), Y(5), T["accent"], 3.0, head=12)
    svg.add(rect(X(W * 0.5) - 38, Y(-9.5) - 26, 76, 22, fill=T["accent"], rx=11))
    svg.add(text(X(W * 0.5), Y(-9.5) - 10, "主入口", size=12, fill="#FFFFFF", weight="bold", anchor="middle"))
    # 次入口（东）
    _arrow(svg, X(W + 10.5), Y(H * 0.52), X(W - 1), Y(H * 0.52), T["ink"], 2.6, head=10)
    svg.add(rect(X(W + 10.5) - 48, Y(H * 0.52) - 32, 96, 22, fill=T["ink"], rx=11))
    svg.add(text(X(W + 10.5), Y(H * 0.52) - 16, "车行 / 后勤", size=11.5, fill="#FFFFFF", anchor="middle"))
    # 滨水渗透
    for yy_f in (0.32, 0.55, 0.76):
        _arrow(svg, X(-4), Y(H * yy_f), X(18), Y(H * yy_f), T["accent2"] if "accent2" in T else T["sage"], 2.2, dash="5 4", head=9)
    svg.add(rect(X(-1.5), Y(H * 0.24) - 12, 128, 22, fill=T["sage"], rx=11))
    svg.add(text(X(-1.5) + 64, Y(H * 0.24) + 3, "滨水视线通廊", size=11.5, fill="#FFFFFF", anchor="middle"))
    # 日照弧线
    sun_cx, sun_cy = X(W * 0.80), Y(H * 0.92)
    svg.add(path(f"M {sun_cx - 120} {sun_cy + 34} A 138 112 0 0 1 {sun_cx + 120} {sun_cy + 34}", fill="none", stroke="#D8A94E", sw=2.0, dash="5 4"))
    svg.add(circle(sun_cx - 96, sun_cy - 54, 15, fill="#E9BE63"))
    for k in range(8):
        a_ = k / 8 * math.tau
        svg.add(line(sun_cx - 96 + math.cos(a_) * 19, sun_cy - 54 + math.sin(a_) * 19, sun_cx - 96 + math.cos(a_) * 25, sun_cy - 54 + math.sin(a_) * 25, stroke="#D8A94E", sw=1.4))
    svg.add(text(sun_cx - 20, sun_cy - 70, "南向采光 / 夏季东南风", size=11, fill="#9B7426", anchor="middle"))
    # 北侧住宅剪影 + 隔声
    for k in range(7):
        bx = X(10 + k * 27)
        bh = rnd.uniform(34, 62)
        svg.add(rect(bx, Y(H + 11), 52, bh, fill="#D8D0C0", opacity=0.85, stroke=T["line"], sw=0.5))
        for j in range(3):
            svg.add(rect(bx + 8 + j * 17, Y(H + 11) + bh * 0.3, 9, 8, fill=T["white"], opacity=0.8))
    svg.add(text(X(W * 0.30), Y(H + 11) - 74, "← 声屏障 / 绿化缓冲带（北侧居住）", size=11, fill=T["muted"]))
    # 指北针 & 比例
    svg.add(circle(mx0 + mw - 46, my0 + 46, 22, fill=T["paper"], stroke=T["ink"], sw=1.0))
    svg.add(polygon([(mx0 + mw - 46, my0 + 26), (mx0 + mw - 53, my0 + 52), (mx0 + mw - 46, my0 + 47), (mx0 + mw - 39, my0 + 52)], fill=T["ink"]))
    svg.add(text(mx0 + mw - 46, my0 + 86, "N", size=13, fill=T["ink"], weight="bold", anchor="middle"))
    bar_w = 20 * s
    svg.add(rect(mx0 + 24, my0 + mh - 30, bar_w, 5, fill=T["ink"]))
    svg.add(rect(mx0 + 24 + bar_w, my0 + mh - 30, bar_w, 5, fill=T["white"], stroke=T["ink"], sw=0.6))
    svg.add(text(mx0 + 24, my0 + mh - 12, "0          20m", size=9.5, fill=T["muted"]))

    # 右侧条件解读
    rx0, ry0, rw = 1028, 160, 516
    cards = [
        ("用地与指标", f"{fmt_int(ind['site_area_sqm'])}㎡ · FAR ≤ {ind['far_max']:.1f} · 计容 ≤ {fmt_int(ind['gfa_target_sqm'])}㎡ · 密度 ≤ {fmt_pct(ind['coverage_max'], 0)} · 绿地 ≥ {fmt_pct(ind['green_min'], 0)} · 限高 {ind['height_limit_m']:g}m / {ind['floors_above_limit']}F"),
        ("功能构成", " ｜ ".join(f"{p['name']} {p['ratio'] * 100:.0f}%" for p in a.get("program", [])[:5]) or "按任务书功能配比"),
        ("交通界面", "南侧：城市展示 / 人流来向，设主入口；东侧：车行次干道，设车库坡道与后勤入口；北侧：社区界面，控制噪声与体量压迫。"),
        ("景观资源", "西侧紧邻滨江绿带与河道，是最重要的景观面；建议降低西侧体量、留出视线通廊并连通滨水步道。"),
        ("气候与风貌", f"{a['meta'].get('climate', '夏热冬冷')}地区：夏季东南风、冬季西北风；建筑宜南北向采光、设置遮阳与通风廊道；风貌回应地域气质，避免符号化拼贴。"),
        ("关键挑战", "在限高与计容刚性约束下，同时解决：城市界面连续性、车行与人行分流、开放空间品质、消防与地库，以及可分期运营。"),
    ]
    cy = ry0
    for i, (title, body) in enumerate(cards):
        h = 82 if i in (0, 1) else 78
        svg.add(rect(rx0, cy, rw, h, fill=T["white"], stroke=T["line"], sw=0.8, rx=5))
        svg.add(rect(rx0, cy, 4, h, fill=T["accent"] if i in (0, 5) else T["sage"], rx=2))
        svg.add(text(rx0 + 18, cy + 23, title, size=14.5, fill=T["ink"], weight="bold"))
        multiline(svg, rx0 + 18, cy + 43, body, 11.0, T["muted"], rw - 36, line_h=15.5)
        cy += h + 10
    # 命题横幅
    svg.add(rect(rx0, 810, rw, 42, fill=T["ink"], rx=5))
    svg.add(text(rx0 + 18, 836, "设计命题：把城市客流引向水岸，让公共生活发生在院落与街巷之间。", size=12.2, fill=T["paper"], weight="bold"))
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


# ---------------------------------------------------------------------------
# 2. 设计策略框架图
# ---------------------------------------------------------------------------
def draw_strategy_framework(strategy: dict, analysis: dict, out_svg: Path) -> Path:
    svg = SVG(DW, DH)
    _bg(svg, analysis["meta"]["project_name"], "02 设计策略", "设计策略框架：从矛盾到空间原型", strategy.get("positioning", ""))
    # 愿景横幅
    svg.add(rect(56, 156, DW - 112, 74, fill=T["ink"], rx=6))
    svg.add(text(80, 184, "设计愿景", size=12.5, fill=T["ochre"], weight="bold", spacing=2))
    vision = strategy.get("vision", "")
    vlines = wrap_text(vision, DW - 240, 14.5)
    svg.add(text(80, 210, vlines[0] if vlines else "", size=14.5, fill=T["paper"]))
    if len(vlines) > 1:
        svg.add(text(80, 226, vlines[1] + ("…" if len(vlines) > 2 else ""), size=11.5, fill="#C8CFC8"))
    # 左：核心矛盾
    lx, ly, lw = 56, 246, 404
    svg.add(text(lx, ly + 4, "核心矛盾与回应", size=15, fill=T["ink"], weight="bold"))
    svg.add(text(lx + lw, ly + 4, "TENSIONS", size=10.5, fill=T["muted"], anchor="end", spacing=1.2))
    cy = ly + 18
    for i, t in enumerate(strategy.get("core_tensions", [])[:4]):
        th = 118
        svg.add(rect(lx, cy, lw, th, fill=T["white"], stroke=T["line"], sw=0.8, rx=5))
        svg.add(circle(lx + 24, cy + 22, 12, fill=T["accent"]))
        svg.add(text(lx + 24, cy + 26.5, str(i + 1), size=12, fill="#FFFFFF", weight="bold", anchor="middle"))
        svg.add(text(lx + 44, cy + 27, t.get("title", ""), size=13.5, fill=T["ink"], weight="bold"))
        multiline(svg, lx + 16, cy + 45, "矛盾：" + t.get("tension", ""), 9.6, T["muted"], lw - 32, line_h=12.6)
        multiline(svg, lx + 16, cy + 82, "回应：" + t.get("response", ""), 9.6, T["ink"], lw - 32, line_h=12.6)
        cy += th + 8
    # 中：六大策略
    px, py = 484, 246
    cols = 2
    pw = (DW - 56 - px - 16) / cols
    ph = 158
    svg.add(text(px, py + 4, "六大策略支柱", size=15, fill=T["ink"], weight="bold"))
    svg.add(text(DW - 56, py + 4, "SIX STRATEGIES", size=10.5, fill=T["muted"], anchor="end", spacing=1.2))
    for i, p in enumerate(strategy.get("pillars", [])[:6]):
        cx = px + (i % cols) * (pw + 16)
        cyy = py + 18 + (i // cols) * (ph + 10)
        svg.add(rect(cx, cyy, pw, ph, fill=T["white"], stroke=T["line"], sw=0.8, rx=5))
        svg.add(rect(cx, cyy, pw, 5, fill=T["sage"] if i % 2 else T["accent"], rx=2))
        svg.add(text(cx + 16, cyy + 27, f"0{i + 1}", size=16, fill=T["ochre"], weight="bold"))
        svg.add(text(cx + 44, cyy + 27, p.get("title", ""), size=13.2, fill=T["ink"], weight="bold"))
        actions = p.get("actions", [])[:3]
        txt = " · ".join(actions)
        multiline(svg, cx + 16, cyy + 47, txt, 9.6, T["ink"], pw - 32, line_h=12.8)
        svg.add(line(cx + 16, cyy + ph - 36, cx + pw - 16, cyy + ph - 36, stroke=T["line"], sw=0.6))
        svg.add(text(cx + 16, cyy + ph - 19, "成效", size=9.3, fill=T["sage"], weight="bold"))
        ol = wrap_text(p.get("outcome", ""), pw - 66, 9.3)
        svg.add(text(cx + 44, cyy + ph - 19, (ol[0][:36] if ol else ""), size=9.3, fill=T["muted"]))
    # 底部空间结构
    sy = 774
    svg.add(rect(56, sy, DW - 112, 78, fill=T["paper_alt"], rx=6))
    sf = strategy.get("spatial_framework", {})
    svg.add(text(78, sy + 26, "空间结构", size=11.5, fill=T["accent"], weight="bold", spacing=1.5))
    svg.add(text(78, sy + 54, sf.get("title", "一核 · 两轴 · 多院 · 多点"), size=20, fill=T["ink"], weight="bold", spacing=1.5))
    x = 420
    for item in sf.get("items", [])[:4]:
        label = f"{item.get('name', '')}：{item.get('desc', '')}"
        lines = wrap_text(label, 254, 9.6)
        svg.add(text(x, sy + 28, item.get("name", ""), size=11.5, fill=T["ink"], weight="bold"))
        for j, ln in enumerate(lines[:2]):
            svg.add(text(x, sy + 46 + j * 13.5, ln, size=9.6, fill=T["muted"]))
        if x + 270 < DW - 70:
            svg.add(line(x - 14, sy + 14, x - 14, sy + 64, stroke=T["line"], sw=0.8))
        x += 268
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


# ---------------------------------------------------------------------------
# 3. 单方案概念生成图（四联图）
# ---------------------------------------------------------------------------
ROLE_COLORS = {
    "culture": "#B65C38",
    "office": "#5F7F72",
    "commercial": "#C29A58",
    "shared": "#7E93A6",
    "workshop": "#8A6E52",
    "public": "#B65C38",
    "service": "#8C8B84",
}


def draw_concept_diagram(direction: dict, analysis: dict, out_svg: Path) -> Path:
    d = direction
    pal = get_palette(d["archetype"])
    a = analysis
    W, H = float(a["site"]["width_m"]), float(a["site"]["depth_m"])
    env = d["massing"]["envelope"]
    st = d["stats"]
    arch = d["archetype"]
    svg = SVG(DW, DH)
    _bg(svg, a["meta"]["project_name"], f"方案 {d['id']} · 设计生成", f"{d['id']} {d['name']}：从条件到空间", d.get("tagline", ""), accent=pal["accent"])

    panels = [
        ("01", "体量生成", "指标反推 · 退线包络内落位"),
        ("02", "功能分区", "首层公共 · 上层办公/工坊"),
        ("03", "景观结构", "庭院 / 街巷 / 滨水渗透"),
        ("04", "交通流线", "南人东车 · 消防环通"),
    ]
    pw, ph = 730, 322
    positions = [(56, 156), (814, 156), (56, 492), (814, 492)]
    sp = scheme_spaces(d, a)
    for (num, ptitle, psub), (px, py) in zip(panels, positions):
        svg.add(rect(px, py, pw, ph, fill=T["white"], stroke=T["line"], sw=0.9, rx=6))
        svg.add(rect(px, py, pw, 40, fill=T["paper_alt"], rx=6))
        svg.add(rect(px, py, pw, 40, fill="none", stroke=T["line"], sw=0.7, rx=6))
        svg.add(rect(px + 12, py + 8, 46, 24, fill=pal["accent"], rx=4))
        svg.add(text(px + 35, py + 25, num, size=12.5, fill="#FFFFFF", weight="bold", anchor="middle"))
        svg.add(text(px + 70, py + 26, ptitle, size=15.5, fill=T["ink"], weight="bold"))
        svg.add(text(px + pw - 14, py + 25, psub, size=10.5, fill=T["muted"], anchor="end"))
        # 地图区域
        mx0, my0, mw, mh = px + 16, py + 50, pw - 32, ph - 64
        s = min((mw - 14) / (W + 10), (mh - 22) / (H + 6))
        map_w, map_h = W * s, H * s
        bx = mx0 + (mw - map_w) / 2
        by = my0 + (mh - map_h) / 2 + 4
        X = lambda x: bx + x * s
        Y = lambda y: by + map_h - y * s
        # 场地底
        svg.add(rect(bx, by, map_w, map_h, fill=pal["paving_light"], stroke=pal["ink"], sw=1.2))
        # 水系/绿带
        if a["site"].get("has_water"):
            svg.add(rect(bx - 13, by, 11, map_h, fill=pal["water"], opacity=0.9))
        svg.add(rect(bx, by, 3.2 * s, map_h, fill=pal["landscape_light"], opacity=0.8))
        # 周边道路
        svg.add(rect(bx, by + map_h + 3, map_w, 6, fill=pal["road"]))
        svg.add(rect(bx + map_w + 3, by, 6, map_h, fill=pal["road"]))

        if num == "01":
            # 退线包络与建筑
            sb = a["indicators"]["setbacks_m"]
            svg.add(rect(X(sb["west"]), Y(H - sb["north"]), (W - sb["west"] - sb["east"]) * s, (H - sb["north"] - sb["south"]) * s,
                         fill=pal["accent_soft"], opacity=0.35, stroke=pal["accent"], sw=1.1, dash="5 3"))
            for b in sorted(d["blocks"], key=lambda x: -x["floors"]):
                svg.add(rect(X(b["x"]), Y(b["y"] + b["d"]), b["w"] * s, b["d"] * s, fill=pal["facade"], stroke=pal["ink"], sw=1.3, rx=2))
                # 体量阴影/层数条纹
                if b["floors"] > 1:
                    for fl in range(1, b["floors"]):
                        yy = Y(b["y"] + b["d"]) + b["d"] * s * fl / b["floors"]
                        svg.add(line(X(b["x"]) + 2, yy, X(b["x"] + b["w"]) - 2, yy, stroke=pal["ink"], sw=0.4, opacity=0.18))
                lx, ly = X(b["x"] + b["w"] / 2), Y(b["y"] + b["d"] / 2)
                svg.add(text(lx, ly + 2, f"{b['id']} · {b['floors']}F", size=11.5, fill=pal["ink"], weight="bold", anchor="middle"))
                svg.add(text(lx, ly + 16, f"{b['height_m']:.1f}m", size=9.2, fill=pal["muted"], anchor="middle"))
            # 指标 chips
            chips = [f"计容 {fmt_int(st['gfa_above_sqm'])}㎡", f"FAR {st['far_actual']:.2f}", f"密度 {fmt_pct(st['coverage_ratio'])}", f"最高 {st['max_height_m']:.1f}m"]
            cx_ = px + 20
            for c_ in chips:
                cx_ += _chip(svg, cx_, py + ph - 32, c_, pal["ink"], pal["paper"], 10.0, 8) + 8
        elif num == "02":
            for b in d["blocks"]:
                col = ROLE_COLORS.get(b["role"], pal["accent"])
                svg.add(rect(X(b["x"]), Y(b["y"] + b["d"]), b["w"] * s, b["d"] * s, fill=col, opacity=0.86, stroke=pal["ink"], sw=1.2, rx=2))
                lx, ly = X(b["x"] + b["w"] / 2), Y(b["y"] + b["d"] / 2)
                svg.add(text(lx, ly + 1, b["name"], size=int(max(8.5, min(12.5, b["w"] * s / max(4, len(b["name"])) * 1.25))), fill="#FFFFFF", weight="bold", anchor="middle"))
                if b["floors"] > 1:
                    from programs import role_labels as _rl
                    _labels = _rl(a["meta"].get("profile", "creative"))
                    svg.add(text(lx, ly + 14, f"{_labels.get(b['role'], b['role'])} · {b['floors']}F", size=8.6, fill="#F4EFE4", anchor="middle"))
            # 图例
            roles = []
            for b in d["blocks"]:
                if b["role"] not in roles:
                    roles.append(b["role"])
            from programs import role_labels
            labels = role_labels(a["meta"].get("profile", "creative"))
            lx_ = px + 20
            for r_ in roles[:6]:
                col = ROLE_COLORS.get(r_, pal["accent"])
                svg.add(rect(lx_, py + ph - 27, 12, 12, fill=col, rx=2))
                lbl = labels.get(r_, r_)
                svg.add(text(lx_ + 17, py + ph - 17, lbl, size=10.2, fill=pal["ink"]))
                lx_ += 30 + len(lbl) * 11.2
        elif num == "03":
            # 绿地底色 + 庭院 + 水 + 轴线
            for b in d["blocks"]:
                svg.add(rect(X(b["x"]), Y(b["y"] + b["d"]), b["w"] * s, b["d"] * s, fill=pal["facade_side"], opacity=0.55, stroke=pal["ink"], sw=0.8, rx=2))
            court = sp.get("court")
            if court:
                svg.add(rect(X(court["x"]), Y(court["y"] + court["d"]), court["w"] * s, court["d"] * s, fill=pal["landscape_light"], stroke=pal["landscape_dark"], sw=1.0, rx=4))
                svg.add(text(X(court["x"] + court["w"] / 2), Y(court["y"] + court["d"]) + 14, "中央庭院", size=10.5, fill=pal["ink"], weight="bold", anchor="middle"))
            w_ = sp.get("water")
            if w_:
                svg.add(rect(X(w_["x"]), Y(w_["y"] + w_["d"]), w_["w"] * s, w_["d"] * s, fill=pal["water"], stroke=pal["water_dark"], sw=0.8))
            lane = sp.get("main_lane")
            if lane:
                svg.add(rect(X(lane["x"]), Y(lane["y"] + lane["d"]), lane["w"] * s, lane["d"] * s, fill=pal["paving"], stroke=pal["paving_dark"], sw=0.8))
                svg.add(text(X(lane["x"] + lane["w"] / 2) + 2, Y(lane["y"] + lane["d"] * 0.5), "创 意 主 街", size=11, fill=pal["ink"], weight="bold", anchor="middle"))
            # 绿化点
            rnd = random.Random(3)
            for k in range(30):
                tx, ty = rnd.uniform(1, W - 1), rnd.uniform(1, H - 1)
                if any(b["x"] - 2 < tx < b["x"] + b["w"] + 2 and b["y"] - 2 < ty < b["y"] + b["d"] + 2 for b in d["blocks"]):
                    continue
                svg.add(circle(X(tx), Y(ty), rnd.uniform(3.2, 6.2), fill=pal["landscape_dark"], opacity=0.62))
            # 轴线箭头
            if arch == "courtyard" and court:
                _arrow(svg, X(court["x"] + court["w"] / 2), Y(3) - 2, X(court["x"] + court["w"] / 2), Y(court["y"] + court["d"] * 0.5), pal["accent"], 2.4, dash="6 4", head=9)
            elif arch == "staggered" and court:
                _arrow(svg, X(W * 0.5), Y(2) - 2, X(W * 0.5), Y(court["y"] + court["d"] * 0.55), pal["accent"], 2.4, dash="6 4", head=9)
            elif lane:
                _arrow(svg, X(lane["x"] + lane["w"] / 2), Y(4) - 3, X(lane["x"] + lane["w"] / 2), Y(lane["y"] + lane["d"] * 0.8), pal["accent"], 2.4, dash="6 4", head=9)
            # 滨水渗透箭头
            if a["site"].get("has_water"):
                for yy_f in (0.38, 0.66):
                    _arrow(svg, X(-1.5), Y(H * yy_f), X(26), Y(H * yy_f), pal["accent2"], 1.8, dash="4 3", head=8)
            # 图例
            lx_ = px + 20
            for lbl, col in [("公共空间/绿地", pal["landscape_light"]), ("水景", pal["water"]), ("铺装/街巷", pal["paving"]), ("视线/活力轴", pal["accent"])]:
                svg.add(rect(lx_, py + ph - 27, 12, 12, fill=col, rx=2))
                svg.add(text(lx_ + 17, py + ph - 17, lbl, size=10.2, fill=pal["ink"]))
                lx_ += 30 + len(lbl) * 11.2
        else:
            # 交通
            for b in d["blocks"]:
                svg.add(rect(X(b["x"]), Y(b["y"] + b["d"]), b["w"] * s, b["d"] * s, fill=pal["facade_side"], opacity=0.65, stroke=pal["ink"], sw=0.8, rx=2))
            # 消防环道虚线
            off = 5.0
            svg.add(rect(X(off), Y(H - off), (W - 2 * off) * s, (H - 2 * off) * s, fill="none", stroke=pal["accent"], sw=1.8, dash="8 4"))
            svg.add(text(X(W / 2), Y(off) - 4, "消防环通车道（净宽 ≥ 4m）", size=9.5, fill=pal["accent"], anchor="middle"))
            # 出入口
            me = sp.get("main_entry", (W * 0.5, env["y0"]))
            _arrow(svg, X(me[0]), Y(-2), X(me[0]), Y(5.5), pal["accent"], 2.6, head=10)
            svg.add(rect(X(me[0]) - 27, Y(-2) - 22, 54, 18, fill=pal["accent"], rx=9))
            svg.add(text(X(me[0]), Y(-2) - 9, "主入口", size=10.2, fill="#FFFFFF", weight="bold", anchor="middle"))
            # 车行入口
            ce_y = H * 0.42
            _arrow(svg, X(W + 4), Y(ce_y), X(W - 7), Y(ce_y), pal["ink"], 2.6, head=10)
            svg.add(rect(X(W + 3) - 26, Y(ce_y) - 28, 54, 18, fill=pal["ink"], rx=9))
            svg.add(text(X(W + 3), Y(ce_y) - 15, "车行", size=10, fill="#FFFFFF", anchor="middle"))
            # 地库坡道
            bm = st["basement"]["rect"]
            ramp_x, ramp_y = bm["x"] + bm["w"] - 8, bm["y"] + 6
            svg.add(rect(X(ramp_x), Y(ramp_y + 10), 9 * s, 10 * s, fill=pal["muted"], opacity=0.55, stroke=pal["ink"], sw=0.8, rx=2))
            svg.add(text(X(ramp_x + 4.5), Y(ramp_y + 5) + 2, "坡道", size=8.8, fill=pal["ink"], anchor="middle"))
            # 步行轴
            if arch == "cluster" and sp.get("main_lane"):
                lane = sp["main_lane"]
                _arrow(svg, X(lane["x"] + 3), Y(3), X(lane["x"] + lane["w"] - 3), Y(3), pal["accent2"], 0, head=0)
                _arrow(svg, X(lane["x"] + lane["w"] / 2), Y(3), X(lane["x"] + lane["w"] / 2), Y(lane["y"] + lane["d"] * 0.8), pal["accent2"], 2.2, dash="5 4", head=9)
            else:
                court = sp.get("court")
                if court:
                    cx_ = court["x"] + court["w"] / 2
                    _arrow(svg, X(cx_), Y(3), X(cx_), Y(court["y"] + court["d"] * 0.6), pal["accent2"], 2.2, dash="5 4", head=9)
                _arrow(svg, X(2), Y(H * 0.5), X(22), Y(H * 0.5), pal["accent2"], 2.0, dash="4 3", head=8)
                svg.add(text(X(2), Y(H * 0.5) - 7, "滨水步道", size=9.2, fill=pal["accent2"], weight="bold"))
            # 图例
            lx_ = px + 20
            for lbl, col in [("车行 / 坡道", pal["ink"]), ("步行 / 活力轴", pal["accent2"]), ("消防环道", pal["accent"])]:
                svg.add(rect(lx_, py + ph - 27, 12, 12, fill=col, rx=2))
                svg.add(text(lx_ + 17, py + ph - 17, lbl, size=10.2, fill=pal["ink"]))
                lx_ += 36 + len(lbl) * 11.4

    # 底部说明条
    svg.add(rect(56, 826, DW - 112, 48, fill=T["ink"], rx=5))
    svg.add(text(78, 855, f"概念：{d.get('tagline', '')}", size=13, fill=T["paper"], weight="bold"))
    raw_moves = d.get("spatial_moves", [])
    if isinstance(raw_moves, list):
        move_texts = [m.get("title") or m.get("text") or str(m) if isinstance(m, dict) else str(m) for m in raw_moves]
        moves = " → ".join(move_texts[:3])
    else:
        moves = str(raw_moves)
    svg.add(text(DW - 78, 855, moves[:58], size=11, fill="#C9D0C8", anchor="end"))
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


# ---------------------------------------------------------------------------
# 4. 方案比选图表
# ---------------------------------------------------------------------------
def draw_comparison_chart(comparison: dict, out_svg: Path) -> Path:
    svg = SVG(DW, DH)
    project = comparison["project_name"]
    _bg(svg, project, "04 方案比选", "三案比选：综合得分与关键指标", comparison.get("formula", ""))
    dirs = comparison["directions"]
    colors = {"A": "#B65C38", "B": "#5E8094", "C": "#8A7650"}
    # 总分区
    svg.add(rect(56, 160, 690, 330, fill=T["white"], stroke=T["line"], sw=0.8, rx=6))
    svg.add(text(80, 194, "综合得分", size=16, fill=T["ink"], weight="bold"))
    svg.add(text(722, 194, "加权分 × 85% + 合规分 × 15%", size=10.5, fill=T["muted"], anchor="end"))
    max_score = 10.0
    bx, by = 86, 230
    bar_h = 54
    for i, d in enumerate(dirs):
        y = by + i * 72
        col = colors.get(d["id"], T["sage"])
        svg.add(rect(bx, y + 14, 56, 28, fill=col, rx=5))
        svg.add(text(bx + 28, y + 33, d["id"], size=15, fill="#FFFFFF", weight="bold", anchor="middle"))
        svg.add(text(bx + 68, y + 22, d["name"], size=13, fill=T["ink"], weight="bold"))
        svg.add(text(bx + 68, y + 40, d.get("tagline", "")[:20], size=9.8, fill=T["muted"]))
        bar_x = bx + 210
        bar_w = 360
        svg.add(rect(bar_x, y + 18, bar_w, 18, fill=T["paper_alt"], rx=9))
        fw = bar_w * min(1.0, d["final_score"] / max_score)
        svg.add(rect(bar_x, y + 18, fw, 18, fill=col, rx=9))
        # 组成（基础/合规）
        svg.add(text(bar_x + bar_w + 10, y + 32, f"{d['final_score']:.2f}", size=16, fill=T["ink"], weight="bold"))
        svg.add(text(bar_x, y + 54, f"加权 {d['base_score']:.2f} ｜ 合规 {d['compliance_score']:.2f} ｜ 排名 {d['rank']}" + ("  ★ 推荐" if d.get("recommended") else ""), size=10.3, fill=col if d.get("recommended") else T["muted"]))
    # 评分维度雷达折线简化为小条形（右下）
    svg.add(rect(56, 510, 690, 330, fill=T["white"], stroke=T["line"], sw=0.8, rx=6))
    svg.add(text(80, 544, "分维度评分", size=16, fill=T["ink"], weight="bold"))
    dims = comparison.get("scoring_dimensions", [])
    if dims:
        col_w = 190
        x0 = 86
        for di, dim in enumerate(dims[:6]):
            idx = di % 3
            row = di // 3
            dx = x0 + idx * 212
            dy = 574 + row * 128
            svg.add(text(dx, dy, dim["label"], size=11, fill=T["muted"]))
            for j, d in enumerate(dirs):
                val = float(d["scores"].get(dim["key"], 0))
                y = dy + 12 + j * 24
                svg.add(text(dx, y + 10, d["id"], size=9.5, fill=colors.get(d["id"], T["ink"]), weight="bold"))
                svg.add(rect(dx + 18, y + 1, 132, 11, fill=T["paper_alt"], rx=5))
                svg.add(rect(dx + 18, y + 1, 132 * min(1.0, val / 10.0), 11, fill=colors.get(d["id"], T["sage"]), rx=5))
                svg.add(text(dx + 156, y + 10, f"{val:.1f}", size=9.2, fill=T["muted"]))
    # 右侧：关键指标对比表 + 推荐
    tx, ty, tw = 778, 160, 766
    svg.add(rect(tx, ty, tw, 460, fill=T["white"], stroke=T["line"], sw=0.8, rx=6))
    svg.add(text(tx + 24, ty + 34, "关键技术指标对比", size=16, fill=T["ink"], weight="bold"))
    cols_x = [tx + 24, tx + 250, tx + 420, tx + 590]
    hs = ["指标", "A 曲水云院", "B 双翼叠台", "C 创意聚落"]
    # 用真实名称
    for i, d in enumerate(dirs):
        hs[i + 1] = f"{d['id']} {d['name']}"
    for i, h_ in enumerate(hs):
        svg.add(text(cols_x[i], ty + 76, h_, size=12.2, fill=T["ink"], weight="bold"))
    svg.add(line(tx + 24, ty + 88, tx + tw - 24, ty + 88, stroke=T["ink"], sw=1.0))
    rows = [
        ("地上计容（㎡）", lambda d: fmt_int(d["stats"]["gfa_above_sqm"])),
        ("容积率", lambda d: f"{d['stats']['far_actual']:.2f}"),
        ("建筑密度", lambda d: fmt_pct(d["stats"]["coverage_ratio"])),
        ("绿地率（估算）", lambda d: fmt_pct(d["stats"]["green_ratio_est"])),
        ("最高高度 / 层数", lambda d: f"{d['stats']['height_m']:.1f}m / {d['stats']['floors']}F"),
        ("机动车位（需求）", lambda d: f"{d['stats']['parking_provided']} / {d['stats']['parking_demand']}"),
        ("合规校核", lambda d: f"{d['compliance']['overall_label']} · {d['compliance']['score_10']:.2f}/10"),
        ("综合得分", lambda d: f"{d['final_score']:.2f}"),
    ]
    for ri, (label, fn) in enumerate(rows):
        ry = ty + 112 + ri * 40
        if ri % 2 == 0:
            svg.add(rect(tx + 16, ry - 20, tw - 32, 34, fill=T["paper"], opacity=0.7, rx=3))
        svg.add(text(cols_x[0], ry + 2, label, size=12, fill=T["muted"]))
        for i, d in enumerate(dirs):
            svg.add(text(cols_x[i + 1], ry + 2, fn(d), size=12, fill=T["ink"], weight="bold" if label in ("综合得分", "合规校核") else None))
    # 推荐卡片
    rec = comparison["recommended"]
    svg.add(rect(tx, 640, tw, 200, fill=T["ink"], rx=6))
    svg.add(text(tx + 24, 674, "推荐方案", size=12.5, fill=T["ochre"], weight="bold", spacing=2))
    svg.add(text(tx + 24, 712, f"{rec['id']} · {rec['name']}", size=26, fill=T["paper"], weight="bold", spacing=1.5))
    svg.add(text(tx + tw - 24, 712, f"综合得分 {rec['final_score']:.2f}", size=15, fill=T["ochre"], weight="bold", anchor="end"))
    reason = wrap_text(comparison.get("recommendation_reason", ""), tw - 48, 11.5)
    for j, ln in enumerate(reason[:3]):
        svg.add(text(tx + 24, 742 + j * 18, ln, size=11.5, fill="#D5DCD5"))
    svg.add(rect(tx + 24, 800, tw - 48, 1, fill="#4A5A55"))
    rec_note = rec.get("reason", "")
    svg.add(text(tx + 24, 822, fit_text(rec_note, tw - 48, 11) and rec_note[:58], size=11, fill="#AFC0B8"))
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


# ---------------------------------------------------------------------------
# 批量生成并渲染
# ---------------------------------------------------------------------------
def generate_diagrams(root: Path, render: bool = True, workers: int = 2, progress=None) -> dict:
    from common import read_json, now_iso, write_json
    analysis = read_json(root / "analysis" / "brief_analysis.json")
    strategy = read_json(root / "strategy" / "strategy.json")
    comparison = read_json(root / "comparison" / "comparison.json")
    items = []

    def add(key, title, svg_path, fn):
        fn(svg_path)
        png = svg_path.with_suffix(".png")
        items.append({"key": key, "title": title, "file_svg": str(svg_path.relative_to(root)).replace("\\", "/"),
                      "file_png": str(png.relative_to(root)).replace("\\", "/")})

    add("site_analysis", "场地条件分析", root / "analysis" / "diagrams" / "site_analysis.svg", lambda p: draw_site_analysis(analysis, p))
    add("strategy_framework", "设计策略框架", root / "strategy" / "diagrams" / "strategy_framework.svg", lambda p: draw_strategy_framework(strategy, analysis, p))
    for dfile in sorted((root / "directions").glob("*/direction.json")):
        d = read_json(dfile)
        did = d["id"]
        add(f"concept_{did}", f"方案 {did} 设计生成", root / "directions" / did / "diagrams" / "concept_generation.svg",
            lambda p, d=d: draw_concept_diagram(d, analysis, p))
    add("comparison_chart", "方案比选图表", root / "comparison" / "comparison_chart.svg", lambda p: draw_comparison_chart(comparison, p))

    jobs = [(root / it["file_svg"], root / it["file_png"], 1.5) for it in items]
    errors = []
    if render:
        for png, err in render_many(jobs, workers=workers, progress=None):
            if err:
                errors.append({"file": png.name, "error": err})
    for it in items:
        it["rendered"] = (root / it["file_png"]).exists()
    manifest = {"generated_at": now_iso(), "items": items, "errors": errors}
    (root / "diagrams").mkdir(parents=True, exist_ok=True)
    write_json(root / "diagrams" / "manifest.json", manifest)
    return manifest
