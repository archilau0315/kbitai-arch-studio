"""平面图场地配景：周边环境、道路标注、红线退线、景观与庭院、树木、阴影、屋面纹理、出入口与指北针。"""
from __future__ import annotations

import random
import math
from draw_common import car_top, north_arrow, scale_bar, tree_top
from svg_kit import SVG, circle, line, path, polygon, rect, text

from plan_base import PlanMap, block_rects, in_rects, scheme_spaces


# ---------------------------------------------------------------------------
# 场地底图
# ---------------------------------------------------------------------------
def draw_context(svg: SVG, m: PlanMap, pal: dict, alpha: float = 1.0, show_water: bool = True) -> None:
    W, H = m.W, m.H
    water = pal["water"]
    # 南侧主干道
    y_road_s0, y_road_s1 = m.ymin + 1.0, -1.6
    svg.add(m.rect(m.xmin + 1.0, y_road_s0, (W + 10) - (m.xmin + 1.0), y_road_s1 - y_road_s0, fill=pal["road"], opacity=0.88 * alpha))
    svg.add(m.rect(m.xmin + 1.0, -1.6, (W + 10) - (m.xmin + 1.0), 1.5, fill=pal["paving"], opacity=0.9 * alpha))
    svg.add(line(m.X(m.xmin + 2), m.Y((y_road_s0 + y_road_s1) / 2), m.X(W + 9), m.Y((y_road_s0 + y_road_s1) / 2),
                 stroke=pal["paper"], sw=1.1, dash="12 9", opacity=0.75 * alpha))
    for k in range(4):
        car_top(svg, m.X(m.xmin + 28 + k * 46), m.Y(y_road_s0 + (y_road_s1 - y_road_s0) * (0.3 if k % 2 else 0.7)), m.px(4.3), m.px(1.75),
                angle=90 if k % 2 == 0 else -90, color=pal["paper"], opacity=0.55 * alpha)
    # 东侧次干道
    x_e0, x_e1 = W + 1.4, W + 9.5
    svg.add(m.rect(x_e0, m.ymin + 1.0, x_e1 - x_e0, (H + 8) - (m.ymin + 1.0), fill=pal["road"], opacity=0.88 * alpha))
    svg.add(line(m.X((x_e0 + x_e1) / 2), m.Y(m.ymin + 2), m.X((x_e0 + x_e1) / 2), m.Y(H + 8), stroke=pal["paper"], sw=1.0, dash="10 8", opacity=0.7 * alpha))
    # 北侧支路
    y_n0, y_n1 = H + 1.6, H + 8.2
    svg.add(m.rect(m.xmin + 2, y_n0, (W + 10) - (m.xmin + 2), y_n1 - y_n0, fill=pal["road"], opacity=0.82 * alpha))
    svg.add(line(m.X(m.xmin + 4), m.Y((y_n0 + y_n1) / 2), m.X(W + 9), m.Y((y_n0 + y_n1) / 2), stroke=pal["paper"], sw=0.9, dash="8 8", opacity=0.65 * alpha))
    # 西侧滨水绿带 / 河道
    if show_water:
        if m.analysis["site"].get("has_water"):
            xw0, xw1 = m.xmin + 1.0, -8.4
            g = svg.linear([("0%", pal["water_light"]), ("55%", water), ("100%", pal["water_dark"])], x1="0%", y1="0%", x2="100%", y2="0%")
            svg.add(m.rect(xw0, -1.8, xw1 - xw0, H + 9.0, fill=g, opacity=0.95 * alpha))
            for i in range(10):
                yy = 4 + i * 13
                x1 = xw0 + 3 + (i % 3) * 2
                x2 = x1 + 5
                svg.add(path(f"M {m.X(x1):.1f} {m.Y(yy):.1f} q {m.px(2):.1f} {-m.px(0.7):.1f} {m.px(4):.1f} 0 t {m.px(4):.1f} 0",
                             fill="none", stroke=pal["paper"], sw=1.0, opacity=0.4 * alpha))
            svg.add(m.rect(xw1, -1.8, -1.0 - xw1, H + 9.2, fill=pal["landscape_light"], opacity=0.9 * alpha))
            tree_x = -4.7
        else:
            svg.add(m.rect(m.xmin + 1.0, -1.8, -1.0 - (m.xmin + 1.0), H + 9.2, fill=pal["landscape_light"], opacity=0.85 * alpha))
            tree_x = -6.0
        for i, yy in enumerate([4 + j * 9.5 for j in range(int((H + 4) / 9.5))]):
            tree_top(svg, m.X(tree_x + (1.2 if i % 2 else -0.6)), m.Y(yy), m.px(2.3 + 0.5 * (i % 3)), pal, seed=i + 90, opacity=0.9 * alpha)
        # 滨水步道
        svg.add(m.rect(-7.6, 0.5, 2.2, H - 1.0, fill=pal["paving_light"], opacity=0.9 * alpha))
        svg.add(line(m.X(-6.5), m.Y(1), m.X(-6.5), m.Y(H - 1), stroke=pal["paving_dark"], sw=0.8, dash="4 4", opacity=0.7))
    # 场地边界外淡化
    svg.add(m.rect(-0.2, -0.2, W + 0.4, H + 0.4, fill=pal["paper"], opacity=0.0))


def draw_road_labels(svg: SVG, m: PlanMap, pal: dict, texts: dict) -> None:
    W, H = m.W, m.H
    svg.add(text(m.X(W * 0.52), m.Y(-9.8), texts["south"], size=8.4, fill=pal["ink"], opacity=0.7, anchor="middle", spacing=1.2))
    svg.add(f'<g transform="translate({m.X(W + 10.2):.1f},{m.Y(H * 0.5):.1f}) rotate(-90)">' +
            text(0, 0, texts["east"], size=8.0, fill=pal["ink"], opacity=0.65, anchor="middle", spacing=1.0) + "</g>")
    svg.add(text(m.X(W * 0.58), m.Y(H + 10.2), texts["north"], size=8.0, fill=pal["ink"], opacity=0.62, anchor="middle", spacing=1.0))
    if m.analysis["site"].get("has_water"):
        svg.add(f'<g transform="translate({m.X(-13.6):.1f},{m.Y(H * 0.55):.1f}) rotate(-90)">' +
                text(0, 0, "滨江河道 · 滨水绿带", size=8.4, fill=pal["ink"], opacity=0.7, anchor="middle", spacing=1.8) + "</g>")


def draw_boundaries(svg: SVG, m: PlanMap, analysis: dict, pal: dict) -> None:
    W, H = m.W, m.H
    # 用地红线
    svg.add(m.rect(0, 0, W, H, fill="none", stroke="#B54832", sw=2.0, dash="11 4 2 4"))
    # 退线包络
    sb = analysis["indicators"]["setbacks_m"]
    x0, y0 = sb["west"], sb["south"]
    x1, y1 = W - sb["east"], H - sb["north"]
    svg.add(m.rect(x0, y0, x1 - x0, y1 - y0, fill="none", stroke=pal["accent2"], sw=1.0, dash="5 4", opacity=0.85))
    # 标注
    p = m.P(W - 1.2, -0.8)
    svg.add(text(p[0] - 4, p[1] - 5, "用地红线", size=7.6, fill="#A3412D", anchor="end", weight="bold"))
    p2 = m.P(x0 + 0.5, y0 + 0.5)
    svg.add(text(p2[0] + 2, p2[1] - 4, "建筑退线", size=7.2, fill=pal["accent2"], weight="bold"))


def draw_landscape(svg: SVG, m: PlanMap, direction: dict, analysis: dict, pal: dict, full: bool = True) -> dict:
    """画场地底色、绿地、庭院、水景、铺装与树阵；返回 scheme_spaces。"""
    W, H = m.W, m.H
    env = direction["massing"]["envelope"]
    sp = scheme_spaces(direction, analysis)
    # 场地内底色（绿地基调）
    svg.add(m.rect(0, 0, W, H, fill=pal["paving_light"]))
    svg.add(m.rect(0, 0, W, H, fill=pal["landscape_light"], opacity=0.48))
    # 周边绿带（退线范围外的地面绿化）
    x0, x1, y0, y1 = env["x0"], env["x1"], env["y0"], env["y1"]
    svg.add(m.rect(W - 6.0, 0, 6.0, H, fill=pal["landscape_light"], opacity=0.65))
    svg.add(m.rect(0, 0, 5.0, H, fill=pal["landscape_light"], opacity=0.7))
    svg.add(m.rect(0, 0, W, 3.0, fill=pal["landscape_light"], opacity=0.6))
    # 南侧入口前场铺装
    py0 = 2.6
    py1 = max(env["y0"] - 2.2, 6.0)
    svg.add(m.rect(x0 - 4, py0, (x1 - x0) + 8, py1 - py0, fill=pal["paving"], opacity=0.95))
    for k in range(int((x1 - x0 + 8) / 4.2) + 1):
        xx = x0 - 4 + k * 4.2
        svg.add(line(m.X(xx), m.Y(py0), m.X(xx), m.Y(py1), stroke=pal["paving_dark"], sw=0.55, opacity=0.45))
    for k in range(1, 3):
        yy = py0 + (py1 - py0) * k / 3
        svg.add(line(m.X(x0 - 4), m.Y(yy), m.X(x1 + 4), m.Y(yy), stroke=pal["paving_dark"], sw=0.5, opacity=0.35))

    arch = direction["archetype"]
    if arch == "courtyard" and "court" in sp:
        c = sp["court"]
        svg.add(m.rect(c["x"], c["y"], c["w"], c["d"], fill=pal["landscape_light"], opacity=0.9, rx=m.px(2)))
        # 环形步道
        svg.add(m.rect(c["x"] + 2.5, c["y"] + 2.5, c["w"] - 5, c["d"] - 5, fill="none", stroke=pal["paving"], sw=m.px(2.0), opacity=0.95, rx=m.px(2)))
        w = sp.get("water")
        if w:
            wg = svg.linear([("0%", pal["water_light"]), ("60%", pal["water"]), ("100%", pal["water_dark"])], x2="100%", y2="100%")
            svg.add(m.rect(w["x"] - 2.5, w["y"] - 2.5, w["w"] + 5, w["d"] + 5, fill=pal["paving"], rx=m.px(1.2), opacity=0.95))
            svg.add(m.rect(w["x"], w["y"], w["w"], w["d"], fill=wg, rx=m.px(1.0), stroke=pal["water_dark"], sw=0.8))
            for k in range(5):
                yy = w["y"] + w["d"] * (0.2 + k * 0.15)
                svg.add(line(m.X(w["x"] + w["w"] * 0.12), m.Y(yy), m.X(w["x"] + w["w"] * (0.3 if k % 2 else 0.42)), m.Y(yy),
                             stroke=pal["paper"], sw=0.9, opacity=0.45, cap="round"))
            # 廊桥
            bx = w["x"] + w["w"] * 0.66
            svg.add(m.rect(bx, w["y"] - 1.4, 3.0, w["d"] + 2.8, fill=pal["timber"], opacity=0.95, stroke=pal["timber_dark"], sw=0.7))
            for k in range(6):
                svg.add(line(m.X(bx), m.Y(w["y"] - 1.0 + k * (w["d"] + 2.0) / 5), m.X(bx + 3.0), m.Y(w["y"] - 1.0 + k * (w["d"] + 2.0) / 5),
                             stroke=pal["timber_dark"], sw=0.45, opacity=0.7))
        # 庭院内小径
        svg.add(line(m.X(c["x"] + c["w"] * 0.5), m.Y(c["y"]), m.X(c["x"] + c["w"] * 0.5), m.Y(c["y"] + c["d"]),
                     stroke=pal["paving"], sw=m.px(1.8), opacity=0.9))
        # 南侧通水岸步道
        mid_y = sp["main_entry"][1] if "main_entry" in sp else 12.0
        svg.add(m.rect(-0.5, 9.2, env["x0"] + 0.8, 2.2, fill=pal["paving"], opacity=0.9))
    elif arch == "staggered" and "court" in sp:
        c = sp["court"]
        svg.add(m.rect(c["x"], c["y"], c["w"], c["d"], fill=pal["landscape"], opacity=0.85, rx=m.px(3)))
        for k in range(3):
            svg.add(m.rect(c["x"] + 1.5 + k * 2.2, c["y"] + 1.5 + k * 2.2, c["w"] - 3 - k * 4.4, c["d"] - 3 - k * 4.4,
                           fill="none", stroke=pal["paving_light"], sw=1.2, opacity=0.55, rx=m.px(2)))
        w = sp.get("water")
        if w:
            svg.add(m.rect(w["x"], w["y"], w["w"], w["d"], fill=pal["water"], opacity=0.95, stroke=pal["paving"], sw=1.8, rx=m.px(0.8)))
        # 入口前场水景
        p = sp["main_entry"]
        svg.add(m.rect(p[0] - 16, 4.2, 32, 3.4, fill=pal["water"], opacity=0.92, stroke=pal["paving"], sw=1.6, rx=m.px(0.4)))
        # 通向水岸的连桥/步道
        svg.add(m.rect(0.5, c["y"] + c["d"] * 0.45, env["x0"] - 0.5, 2.2, fill=pal["paving"], opacity=0.88))
    elif arch == "cluster":
        lane = sp.get("main_lane", {})
        # 主街铺装
        if lane:
            svg.add(m.rect(lane["x"], lane["y"], lane["w"], lane["d"], fill=pal["paving"], opacity=0.96))
            for k in range(int(lane["d"] / 3.2)):
                svg.add(line(m.X(lane["x"]), m.Y(lane["y"] + k * 3.2), m.X(lane["x"] + lane["w"]), m.Y(lane["y"] + k * 3.2),
                             stroke=pal["paving_dark"], sw=0.45, opacity=0.45))
        for yy in sp.get("lanes_ew", []):
            svg.add(m.rect(env["x0"], yy - 3.4, env["x1"] - env["x0"], 6.8, fill=pal["paving"], opacity=0.93))
            svg.add(line(m.X(env["x0"]), m.Y(yy), m.X(env["x1"]), m.Y(yy), stroke=pal["paving_dark"], sw=0.6, dash="5 4", opacity=0.5))
        # 口袋庭院
        for (px_, py_, pw_, pd_) in [
            (env["x0"] + 4, env["y0"] + 26, 12, 10),
            (env["x1"] - 18, env["y0"] + 28, 12, 12),
            (env["x0"] + 16, env["y1"] - 16, 14, 9),
        ]:
            svg.add(m.rect(px_, py_, pw_, pd_, fill=pal["landscape"], opacity=0.6, rx=m.px(1.2)))
        # 南入口广场标识与市集铺装
        if "main_entry" in sp:
            ex = sp["main_entry"][0]
            svg.add(m.rect(ex - 10, 4.5, 20, 3.0, fill=pal["corten"] if "corten" in pal else pal["accent"], opacity=0.85, rx=m.px(0.3)))
    return sp


def draw_trees(svg: SVG, m: PlanMap, direction: dict, analysis: dict, pal: dict, sp: dict | None = None, density: float = 0.5) -> None:
    blocks = direction["blocks"]
    excluded = block_rects(blocks, pad=2.4)
    # 排除水景和主要铺装
    hard_rects: list[tuple[float, float, float, float]] = []
    if sp:
        if sp.get("water"):
            w = sp["water"]
            hard_rects.append((w["x"] - 1.5, w["y"] - 1.5, w["x"] + w["w"] + 1.5, w["y"] + w["d"] + 1.5))
        if sp.get("main_lane"):
            l = sp["main_lane"]
            hard_rects.append((l["x"], l["y"], l["x"] + l["w"], l["y"] + l["d"]))
    env = direction["massing"]["envelope"]
    rnd = random.Random(1000 + sum(ord(c) for c in direction["name"]))
    idx = 0
    # 南侧前场树阵（规则 + 微扰）
    n_row = max(3, int((env["x1"] - env["x0"]) / 15))
    for i in range(n_row):
        tx = env["x0"] + 3 + (env["x1"] - env["x0"] - 6) * i / max(1, n_row - 1)
        ty = 5.2 + rnd.uniform(-0.6, 0.6)
        if in_rects(tx, ty, excluded):
            continue
        tree_top(svg, m.X(tx), m.Y(ty), m.px(2.1 + rnd.random() * 0.7), pal, seed=idx)
        idx += 1
    # 场地内自由树丛
    y = env["y0"] + 2.0
    while y < env["y1"] + 4:
        x = env["x0"] + 1.5
        while x < env["x1"] - 1.0:
            jx, jy = x + rnd.uniform(-2.0, 2.0), y + rnd.uniform(-2.0, 2.0)
            if not in_rects(jx, jy, excluded) and not in_rects(jx, jy, hard_rects) and rnd.random() < density:
                tree_top(svg, m.X(jx), m.Y(jy), m.px(1.9 + rnd.random() * 1.2), pal, seed=idx, opacity=0.95)
            idx += 1
            x += 8.2
        y += 8.2
    # 边界外侧绿化带
    for i in range(int(env["x1"] / 11)):
        tx = 3 + i * 11 + rnd.uniform(-1, 1)
        ty = m.H - 1.8 - rnd.uniform(0, 0.8)
        tree_top(svg, m.X(tx), m.Y(ty), m.px(2.0 + rnd.random() * 0.6), pal, seed=idx, opacity=0.85)
        idx += 1


def draw_shadow_rect(svg: SVG, m: PlanMap, b: dict, pal: dict, opacity: float = 0.15) -> None:
    off_x = m.px(0.26 * b["floors"] + 1.0)
    off_y = m.px(0.18 * b["floors"] + 0.8)
    svg.add(rect(m.X(b["x"]) + off_x, m.Y(b["y"] + b["d"]) - off_y, m.px(b["w"]), m.px(b["d"]), fill=pal["shadow"], opacity=opacity))


def roof_pattern(svg: SVG, m: PlanMap, b: dict, pal: dict) -> None:
    """屋面材质图案：绿化、露台、光伏或普通屋面。"""
    x, y, w, d = m.X(b["x"]), m.Y(b["y"] + b["d"]), m.px(b["w"]), m.px(b["d"])
    style = b.get("roof", "green")
    if style in ("green", "terrace"):
        inner_x, inner_y = x + 5, y + 5
        iw, ih = w - 10, d - 10
        if style == "green":
            svg.add(rect(inner_x, inner_y, iw, ih, fill=pal["roof_green"], opacity=0.88, rx=3))
            # 种植纹理
            for k in range(int(iw / 12) + 1):
                svg.add(line(inner_x + k * 12, inner_y + 3, inner_x + k * 12, inner_y + ih - 3, stroke=pal["landscape_dark"], sw=0.4, opacity=0.3))
            if min(iw, ih) > 34:
                # 屋顶小树 / 灌木
                for (fx, fy) in [(0.22, 0.3), (0.55, 0.62), (0.78, 0.35)]:
                    svg.add(circle(inner_x + iw * fx, inner_y + ih * fy, min(7, max(3.5, min(iw, ih) * 0.09)), fill=pal["landscape_dark"], opacity=0.85))
                    svg.add(circle(inner_x + iw * fx - 1.5, inner_y + ih * fy - 1.5, min(4.5, max(2.2, min(iw, ih) * 0.055)), fill=pal["landscape_light"], opacity=0.85))
        else:
            svg.add(rect(inner_x, inner_y, iw, ih, fill=pal["timber"], opacity=0.82, rx=2))
            for k in range(int(ih / 7) + 1):
                svg.add(line(inner_x + 2, inner_y + k * 7, inner_x + iw - 2, inner_y + k * 7, stroke=pal["timber_dark"], sw=0.45, opacity=0.55))
            if min(iw, ih) > 36:
                for fx in (0.18, 0.36, 0.68):
                    svg.add(rect(inner_x + iw * fx, inner_y + ih * 0.22, min(18, iw * 0.14), min(7, ih * 0.16), fill=pal["paper"], opacity=0.75, rx=2))
                    svg.add(circle(inner_x + iw * (fx + 0.07), inner_y + ih * 0.72, min(6, ih * 0.12), fill=pal["landscape_dark"], opacity=0.85))
    elif style == "solar":
        svg.add(rect(x + 5, y + 5, w - 10, d - 10, fill=pal["roof"], opacity=0.92, rx=2))
        # 光伏阵列
        cols = max(2, int((w - 24) / 22))
        rows = max(1, int((d - 22) / 16))
        pw = min(18, (w - 24) / cols - 3)
        ph = min(10, (d - 22) / rows - 3)
        for i in range(cols):
            for j in range(rows):
                if (i + j) % 5 == 4:
                    continue
                svg.add(rect(x + 12 + i * (w - 24) / cols, y + 10 + j * (d - 20) / max(rows, 1), pw, ph,
                             fill="#DCE6E8", opacity=0.88, stroke="#324D60", sw=0.45, rx=1))
    else:
        svg.add(rect(x + 4, y + 4, w - 8, d - 8, fill=pal["roof"], opacity=0.9, rx=2))


def draw_entrance_markers(svg: SVG, m: PlanMap, direction: dict, analysis: dict, pal: dict) -> None:
    sp = scheme_spaces(direction, analysis)
    W, H = m.W, m.H
    accent = pal["accent"]
    ink = pal["ink"]

    def arrow(x1, y1, x2, y2, color=accent, sw=2.6, head=7):
        svg.add(line(m.X(x1), m.Y(y1), m.X(x2), m.Y(y2), stroke=color, sw=sw, cap="round"))
        ang = math.atan2(m.Y(y2) - m.Y(y1), m.X(x2) - m.X(x1))
        hx, hy = m.X(x2), m.Y(y2)
        p1 = (hx - head * math.cos(ang - 0.45), hy - head * math.sin(ang - 0.45))
        p2 = (hx - head * math.cos(ang + 0.45), hy - head * math.sin(ang + 0.45))
        svg.add(polygon([(hx, hy), p1, p2], fill=color))

    def label(x, y, s, color=None, anchor="middle", size=8.4, bg=None):
        px_, py_ = m.X(x), m.Y(y)
        tw = sum(1.0 if ord(c) > 255 else 0.56 for c in s) * size + 12
        bx = px_ - (tw / 2 if anchor == "middle" else (tw if anchor == "end" else 0))
        svg.add(rect(bx, py_ - size - 2, tw, size + 7, fill=bg or pal["paper"], opacity=0.9, rx=2))
        svg.add(text(px_, py_, s, size=size, fill=color or ink, weight="bold", anchor=anchor))

    mx, my = sp["main_entry"]
    arrow(mx, my - 5.5, mx, my - 0.8, color=accent, sw=3.0, head=8)
    label(mx, my - 7.6, "主入口 / MAIN ENTRANCE", color=accent, size=8.6, bg=pal["paper"])
    # 东侧车库坡道
    b = direction["stats"]["basement"]["rect"]
    gx = min(W - 5.5, b["x"] + b["w"] - 3.0)
    gy = max(22.0, min(H - 22.0, b["y"] + b["d"] * 0.72))
    arrow(W - 10.0, gy, W - 3.5, gy, color=ink, sw=2.2, head=6.5)
    label(W - 1.5, gy + 0.4, "地下车库出入口", color=ink, anchor="end", size=7.8)
    # 西侧滨水次入口
    if analysis["site"].get("has_water"):
        wy = sp.get("court", {}).get("y", H * 0.48) + sp.get("court", {}).get("d", 40) * 0.45
        arrow(6.0, wy, 1.5, wy, color=pal["accent2"], sw=2.4, head=6.5)
        label(4.4, wy - 2.3, "滨水步道入口", color=pal["accent2"], anchor="start", size=7.8)
    # 北侧后勤
    arrow(W - 22.0, H + 4.2, W - 22.0, H - 1.2, color=pal["muted"], sw=2.0, head=6.2)
    label(W - 22.0, H + 6.2, "后勤 / 货运入口", color=pal["muted"], size=7.8)
    # 地下车库范围线
    svg.add(m.rect(b["x"], b["y"], b["w"], b["d"], fill="none", stroke=pal["muted"], sw=0.9, dash="9 4 2 4", opacity=0.8))
    lp = m.P(b["x"] + 1.4, b["y"] + 1.4)
    svg.add(text(lp[0] + 2, lp[1] - 3, "地下车库范围线", size=7.0, fill=pal["muted"]))


def draw_north_and_scale(svg: SVG, m: PlanMap, pal: dict, x_n: float = 1170, y_n: float = 180) -> None:
    svg.add(rect(48, 908, 178, 34, fill=pal["paper"], opacity=0.86, rx=3))
    north_arrow(svg, x_n, y_n, 24, pal)
    scale_bar(svg, 64, 924, m.s, pal, max_w=150)
