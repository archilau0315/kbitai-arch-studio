"""关键空间人视效果图：入口广场、中央庭院/街巷、滨水步道/云端露台，全部为程序化矢量场景。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from draw_plan import scheme_spaces
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text, wrap_text

PW, PH = 1920, 1080


# ---------------------------------------------------------------------------
# 透视基础工具
# ---------------------------------------------------------------------------
def bil(q, u: float, v: float) -> tuple[float, float]:
    p0, p1, p2, p3 = q
    ax, ay = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
    bx, by = p3[0] + (p2[0] - p3[0]) * u, p3[1] + (p2[1] - p3[1]) * u
    return ax + (bx - ax) * v, ay + (by - ay) * v


def qcell(q, u0, u1, v0, v1, fill, stroke=None, sw=0.5, opacity=None) -> str:
    pts = [bil(q, u0, v0), bil(q, u1, v0), bil(q, u1, v1), bil(q, u0, v1)]
    return polygon(pts, fill=fill, stroke=stroke, sw=sw, opacity=opacity)


def qpoly(svg: SVG, q, fill, stroke=None, sw=0.8, opacity=None, dash=None) -> None:
    svg.add(polygon(q, fill=fill, stroke=stroke, sw=sw, opacity=opacity, dash=dash))


def _clip_rect(svg: SVG, x, y, w, h) -> str:
    cid = svg.uid("clip")
    svg.add_def(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>')
    return cid


def sky(svg: SVG, pal: dict, horizon: int, variant: str = "day") -> None:
    if variant == "dusk":
        stops = [("0%", "#6F7E8F"), ("42%", "#C9A9A0"), ("74%", pal["glow"]), ("100%", "#F6D3A4")]
    elif variant == "golden":
        stops = [("0%", pal["sky_top"]), ("48%", "#F2E2CC"), ("78%", "#F5D2A4"), ("100%", "#F7DDB9")]
    elif variant == "night":
        stops = [("0%", "#2E3348"), ("46%", "#6B5361"), ("80%", "#D18E69"), ("100%", "#F1C58F")]
    else:
        stops = [("0%", pal["sky_top"]), ("62%", pal["sky_bottom"]), ("100%", pal["paper"])]
    g = svg.linear(stops)
    svg.add(rect(0, 0, PW, horizon + 20, fill=g))


def sun_glow(svg: SVG, x: float, y: float, radius: float, pal: dict, color: str | None = None, opacity: float = 0.75) -> None:
    col = color or pal["glow"]
    g = svg.radial([("0%", col, opacity), ("38%", col, opacity * 0.45), ("100%", col, 0)])
    svg.add(circle(x, y, radius, fill=g))


def clouds(svg: SVG, rnd: random.Random, horizon: int, pal: dict, count: int = 5, opacity: float = 0.4) -> None:
    for _ in range(count):
        cx, cy = rnd.uniform(80, PW - 80), rnd.uniform(60, horizon * 0.55)
        w = rnd.uniform(90, 220)
        svg.add(ellipse(cx, cy, w, w * 0.16, fill=pal["paper"], opacity=opacity * 0.6))
        svg.add(ellipse(cx + w * 0.35, cy - 4, w * 0.5, w * 0.12, fill=pal["paper"], opacity=opacity * 0.5))


def distant_skyline(svg: SVG, rnd: random.Random, horizon: int, pal: dict, x0: float = 0, x1: float = PW, opacity: float = 0.22, lit: bool = False) -> None:
    x = x0
    while x < x1:
        w = rnd.uniform(32, 95)
        h = rnd.uniform(28, 135)
        svg.add(rect(x, horizon - h, w, h + 4, fill=pal["muted"], opacity=opacity))
        if lit and rnd.random() < 0.7:
            for i in range(int(w / 13)):
                for j in range(int(h / 16)):
                    if rnd.random() < 0.35:
                        svg.add(rect(x + 5 + i * 13, horizon - h + 7 + j * 16, 4, 5, fill=pal["glow"], opacity=0.75))
        x += w + rnd.uniform(4, 22)


def persp_facade(svg: SVG, q, cols: int, rows: int, pal: dict, arch: str, shade: float = 0.0,
                 ground_open: bool = True, fade: bool = False, warm: bool = False) -> None:
    """在透视四边形 q=[左下,右下,右上,左上] 上绘制整片立面。"""
    ncol, nrow = max(2, cols), max(2, rows)
    if arch == "courtyard":
        base = pal["facade"]
    elif arch == "staggered":
        base = pal["facade"]
    else:
        base = pal["facade"]
    svg.add(polygon(q, fill=base, stroke=pal["ink"], sw=1.0))
    svg.add(polygon(q, fill=svg.linear([("0%", pal["paper"], 0.05 + shade * 0.8), ("100%", pal["shadow"], 0.10 + shade)])))
    glass_grad = svg.linear([("0%", pal["glass_light"]), ("50%", pal["glass"]), ("100%", pal["glass_dark"])], x2="100%", y2="100%")
    warm_grad = svg.linear([("0%", "#FFE6B8"), ("55%", "#F5C987"), ("100%", "#D99E62")], x2="100%", y2="100%")
    for r in range(nrow):
        v0, v1 = r / nrow, (r + 1) / nrow
        is_ground = (r == 0)
        if arch == "courtyard":
            wv0 = v0 + (v1 - v0) * 0.26
            wv1 = v0 + (v1 - v0) * (0.82 if is_ground else 0.72)
            for c in range(ncol):
                u0, u1 = (c + 0.14) / ncol, (c + 0.86) / ncol
                gcol = warm_grad if (is_ground and warm) else glass_grad
                svg.add(qcell(q, u0, u1, wv0, wv1, gcol, stroke=pal["frame"], sw=0.9, opacity=0.96))
                if not (is_ground and warm):
                    svg.add(qcell(q, (u0 + u1) / 2 - 0.004, (u0 + u1) / 2 + 0.004, wv0, wv1, pal["frame"], opacity=0.75))
                if r > 0:
                    for fu in (0.32, 0.68):
                        uu = u0 + (u1 - u0) * fu
                        svg.add(qcell(q, uu - 0.009, uu + 0.009, wv0 - 0.018, wv1 + 0.02, pal["timber"], opacity=0.88))
                # 窗台
                svg.add(qcell(q, u0, u1, wv1, wv1 + 0.012, pal["facade_side"], opacity=0.85))
            if r > 0:
                svg.add(qcell(q, 0, 1, v0 - 0.004, v0 + 0.006, pal["ink"], opacity=0.3))
        elif arch == "staggered":
            wv0 = v0 + (v1 - v0) * (0.20 if is_ground else 0.25)
            wv1 = v0 + (v1 - v0) * (0.78 if is_ground else 0.72)
            gcol = warm_grad if (is_ground and warm) else glass_grad
            svg.add(qcell(q, 0.03, 0.97, wv0, wv1, gcol, stroke=pal["frame"], sw=0.9, opacity=0.97))
            for c in range(1, ncol):
                uu = 0.03 + 0.94 * c / ncol
                svg.add(qcell(q, uu - 0.003, uu + 0.003, wv0, wv1, pal["frame"], opacity=0.8))
            svg.add(qcell(q, 0, 1, wv1, wv1 + 0.018, pal["frame"], opacity=0.82))
            svg.add(qcell(q, 0, 1, wv0 - 0.016, wv0, pal["facade_side"], opacity=0.95))
            if r > 0:
                for c in range(0, ncol, 2):
                    for j in range(3):
                        uu = (c + 0.25 + j * 0.18) / ncol
                        svg.add(qcell(q, uu - 0.003, uu + 0.003, wv0, wv1, pal["frame"], opacity=0.48))
        else:
            # 红砖工业立面
            for c in range(ncol):
                if r > 0 and (c + r) % 5 == 3:
                    continue
                u0, u1 = (c + 0.1) / ncol, (c + 0.9) / ncol
                wv0 = v0 + (v1 - v0) * (0.14 if is_ground else 0.24)
                wv1 = v0 + (v1 - v0) * (0.8 if is_ground else 0.74)
                gcol = warm_grad if (is_ground and warm) else glass_grad
                svg.add(qcell(q, u0, u1, wv0, wv1, gcol, stroke=pal["frame"], sw=1.8, opacity=0.96))
                svg.add(qcell(q, (u0 + u1) / 2 - 0.005, (u0 + u1) / 2 + 0.005, wv0, wv1, pal["frame"], opacity=0.8))
                svg.add(qcell(q, u0, u1, (wv0 + wv1) / 2 - 0.008, (wv0 + wv1) / 2 + 0.008, pal["frame"], opacity=0.65))
            svg.add(qcell(q, 0, 1, v0 - 0.006, v0 + 0.012, pal["frame"], opacity=0.65))
            # 砖缝
            for k in range(1, 4):
                vv = v0 + (v1 - v0) * k / 4
                svg.add(qcell(q, 0.01, 0.99, vv - 0.0016, vv + 0.0016, pal["facade_side"], opacity=0.3))
    # 女儿墙 / 顶部收边
    if arch == "cluster":
        svg.add(qcell(q, 0, 1, 1 - 1.0 / nrow * 0.2, 1, pal["frame"], opacity=0.9))
    else:
        svg.add(qcell(q, 0, 1, 1 - 1.0 / nrow * 0.2, 1, pal["roof"], opacity=0.94))
        if arch == "courtyard":
            svg.add(qcell(q, 0, 1, 1 - 1.0 / nrow * 0.2 - 0.022, 1 - 1.0 / nrow * 0.2, pal["timber_dark"], opacity=0.95))
    svg.add(polygon(q, fill="none", stroke=pal["ink"], sw=1.1, opacity=0.7))


def ground_paving(svg: SVG, y0: int, y1: int, vp_x: float, vp_y: float, pal: dict, fill_a: str, fill_b: str,
                  line_color: str, n_rad: int = 13, n_trans: int = 9, opacity: float = 0.35) -> None:
    g = svg.linear([("0%", fill_a), ("100%", fill_b)])
    svg.add(rect(0, y0, PW, y1 - y0, fill=g))
    cid = _clip_rect(svg, 0, y0, PW, y1 - y0)
    svg.add(f'<g clip-path="url(#{cid})">')
    for i in range(n_rad + 1):
        xb = -1500 + i * (PW + 3000) / n_rad
        svg.add(line(vp_x, vp_y, xb, y1 + 20, stroke=line_color, sw=0.9, opacity=opacity))
    for k in range(1, n_trans + 1):
        t = (k / n_trans) ** 1.7
        yy = y0 + (y1 - y0) * t
        svg.add(line(0, yy, PW, yy, stroke=line_color, sw=0.8, opacity=opacity * 0.9))
    svg.add("</g>")


def tree_fg(svg: SVG, x: float, ground_y: float, h: float, pal: dict, seed: int = 0, opacity: float = 1.0, flip: bool = False) -> None:
    rnd = random.Random(seed)
    tw = h * 0.035
    svg.add(ellipse(x, ground_y + 3, h * 0.22, h * 0.045, fill=pal["shadow"], opacity=0.22 * opacity))
    svg.add(path(f"M {x - tw:.1f} {ground_y:.1f} C {x - tw * 0.7:.1f} {ground_y - h * 0.3:.1f} {x - tw * 0.4:.1f} {ground_y - h * 0.5:.1f} {x:.1f} {ground_y - h * 0.62:.1f} "
                 f"C {x + tw * 0.4:.1f} {ground_y - h * 0.5:.1f} {x + tw * 0.7:.1f} {ground_y - h * 0.3:.1f} {x + tw:.1f} {ground_y:.1f} Z",
                 fill=pal["timber_dark"], opacity=0.9 * opacity))
    # 枝干
    for (dx, dy, sw) in [(-h * 0.17, -h * 0.62, 0.022), (h * 0.2, -h * 0.66, 0.02), (-h * 0.06, -h * 0.82, 0.018)]:
        svg.add(path(f"M {x:.1f} {ground_y - h * 0.4:.1f} Q {x + dx * 0.4:.1f} {ground_y - h * 0.56:.1f} {x + dx:.1f} {ground_y - h * 0.64 + dy * 0.5:.1f}",
                     fill="none", stroke=pal["timber_dark"], sw=max(2.0, h * sw), opacity=0.8 * opacity, extra='stroke-linecap="round"'))
    cy = ground_y - h * 0.76
    cols = [pal["landscape_dark"], pal["landscape"], pal["landscape_light"], pal["landscape_dark"], pal["landscape"]]
    blobs = []
    for i in range(9):
        ang = rnd.uniform(0, math.tau)
        rr = rnd.uniform(0, h * 0.23)
        bx = x + math.cos(ang) * h * 0.24 * (0.9 if flip else 1)
        by = cy + math.sin(ang) * h * 0.15
        br = h * rnd.uniform(0.085, 0.15)
        blobs.append((by, bx, br, cols[i % len(cols)]))
    for by, bx, br, col in sorted(blobs, key=lambda t: t[0]):
        svg.add(circle(bx, by, br, fill=col, opacity=0.96 * opacity))
    # 高光
    for _ in range(5):
        bx = x + rnd.uniform(-h * 0.24, h * 0.24)
        by = cy + rnd.uniform(-h * 0.13, h * 0.03)
        svg.add(circle(bx, by, h * rnd.uniform(0.028, 0.055), fill=pal["landscape_light"], opacity=0.62 * opacity))


def shrub(svg: SVG, x: float, y: float, w: float, pal: dict, seed: int = 0, opacity: float = 1.0) -> None:
    rnd = random.Random(seed)
    for i in range(7):
        dx = rnd.uniform(-w / 2, w / 2)
        r = w * rnd.uniform(0.14, 0.24)
        svg.add(ellipse(x + dx, y - r * 0.5, r * 1.2, r * 0.85, fill=rnd.choice([pal["landscape_dark"], pal["landscape"], pal["landscape_light"]]), opacity=0.95 * opacity))


def person_persp(svg: SVG, x: float, foot_y: float, h: float, color: str, opacity: float = 0.86, variant: int = 0, bag: bool = False) -> None:
    """人视剪影：h 为像素身高，按近大远小传入。"""
    rnd = random.Random(int(x))
    svg.add(ellipse(x, foot_y + 1, h * 0.2, h * 0.035, fill="#1c1c1a", opacity=0.24 * opacity))
    hr = h * 0.072
    svg.add(circle(x, foot_y - h * 0.92 + (0 if variant != 2 else h * 0.05), hr, fill=color, opacity=opacity))
    if variant == 1:
        # 行走
        svg.add(path(f"M {x - h*0.085:.1f} {foot_y - h*0.82:.1f} L {x + h*0.085:.1f} {foot_y - h*0.82:.1f} L {x + h*0.075:.1f} {foot_y - h*0.46:.1f} L {x - h*0.07:.1f} {foot_y - h*0.46:.1f} Z", fill=color, opacity=opacity))
        svg.add(path(f"M {x - h*0.05:.1f} {foot_y - h*0.47:.1f} L {x - h*0.12:.1f} {foot_y:.1f} L {x - h*0.07:.1f} {foot_y:.1f} L {x:.1f} {foot_y - h*0.2:.1f} Z", fill=color, opacity=opacity))
        svg.add(path(f"M {x + h*0.05:.1f} {foot_y - h*0.47:.1f} L {x + h*0.1:.1f} {foot_y:.1f} L {x + h*0.15:.1f} {foot_y:.1f} L {x + h*0.03:.1f} {foot_y - h*0.22:.1f} Z", fill=color, opacity=opacity))
        svg.add(line(x - h * 0.08, foot_y - h * 0.78, x - h * 0.15, foot_y - h * 0.54, stroke=color, sw=h * 0.04, opacity=opacity, cap="round"))
        svg.add(line(x + h * 0.08, foot_y - h * 0.78, x + h * 0.16, foot_y - h * 0.55, stroke=color, sw=h * 0.04, opacity=opacity, cap="round"))
    elif variant == 2:
        # 儿童：头身比更大
        svg.add(circle(x, foot_y - h * 0.88, h * 0.095, fill=color, opacity=opacity))
        svg.add(path(f"M {x - h*0.085:.1f} {foot_y - h*0.76:.1f} L {x + h*0.085:.1f} {foot_y - h*0.76:.1f} L {x + h*0.08:.1f} {foot_y - h*0.42:.1f} L {x - h*0.075:.1f} {foot_y - h*0.42:.1f} Z", fill=color, opacity=opacity))
        svg.add(line(x - h * 0.04, foot_y - h * 0.42, x - h * 0.055, foot_y, stroke=color, sw=h * 0.06, opacity=opacity, cap="round"))
        svg.add(line(x + h * 0.04, foot_y - h * 0.42, x + h * 0.06, foot_y, stroke=color, sw=h * 0.06, opacity=opacity, cap="round"))
        svg.add(line(x - h * 0.075, foot_y - h * 0.72, x - h * 0.14, foot_y - h * 0.52, stroke=color, sw=h * 0.045, opacity=opacity, cap="round"))
        svg.add(line(x + h * 0.075, foot_y - h * 0.72, x + h * 0.14, foot_y - h * 0.56, stroke=color, sw=h * 0.045, opacity=opacity, cap="round"))
    else:
        # 站立/交谈
        svg.add(path(f"M {x - h*0.085:.1f} {foot_y - h*0.82:.1f} L {x + h*0.085:.1f} {foot_y - h*0.82:.1f} L {x + h*0.08:.1f} {foot_y - h*0.46:.1f} L {x - h*0.075:.1f} {foot_y - h*0.46:.1f} Z", fill=color, opacity=opacity))
        svg.add(line(x - h * 0.04, foot_y - h * 0.46, x - h * 0.055, foot_y, stroke=color, sw=h * 0.055, opacity=opacity, cap="round"))
        svg.add(line(x + h * 0.04, foot_y - h * 0.46, x + h * 0.065, foot_y, stroke=color, sw=h * 0.055, opacity=opacity, cap="round"))
        svg.add(line(x - h * 0.08, foot_y - h * 0.78, x - h * 0.135, foot_y - h * 0.52, stroke=color, sw=h * 0.04, opacity=opacity, cap="round"))
        svg.add(line(x + h * 0.08, foot_y - h * 0.78, x + h * 0.145, foot_y - h * 0.56, stroke=color, sw=h * 0.04, opacity=opacity, cap="round"))
    if bag:
        svg.add(rect(x + h * 0.1, foot_y - h * 0.56, h * 0.12, h * 0.14, fill=pal_bag_color, opacity=opacity, rx=h * 0.02))


pal_bag_color = "#8A5A3C"


def planter(svg: SVG, x: float, base_y: float, w: float, h: float, pal: dict, seed: int = 0, dark_glass: bool = False) -> None:
    rnd = random.Random(seed)
    svg.add(rect(x - w / 2 + 6, base_y - h + 4, w, h, fill=pal["timber_dark"], opacity=0.9, rx=3))
    g = svg.linear([("0%", pal["facade_light"]), ("100%", pal["facade_side"])])
    svg.add(rect(x - w / 2, base_y - h, w, h, fill=g, stroke=pal["line"], sw=1.0, rx=3, opacity=0.97))
    svg.add(rect(x - w / 2 + 5, base_y - h + 5, w - 10, 4, fill=pal["landscape_dark"], opacity=0.9))
    # 植物
    for i in range(int(w / 22)):
        bx = x - w / 2 + 12 + i * (w - 24) / max(1, int(w / 22) - 1)
        hh = rnd.uniform(h * 1.0, h * 2.1)
        svg.add(line(bx, base_y - h + 2, bx + rnd.uniform(-8, 8), base_y - h - hh, stroke=pal["landscape_dark"], sw=2.0, opacity=0.9))
        for k in range(3):
            svg.add(ellipse(bx + rnd.uniform(-10, 10), base_y - h - hh * (0.3 + k * 0.25), rnd.uniform(7, 13), rnd.uniform(12, 20), fill=rnd.choice([pal["landscape_dark"], pal["landscape"], pal["landscape_light"]]), opacity=0.92))


def caption(svg: SVG, num: str, title: str, subtitle: str, direction: dict, pal: dict, dark: bool = False) -> None:
    # 底部柔和压暗，保证文字可读
    if dark:
        g = svg.linear([("0%", "#10100E", 0.0), ("100%", "#10100E", 0.62)], x2="0%", y2="100%")
    else:
        g = svg.linear([("0%", pal["paper"], 0.0), ("100%", pal["paper"], 0.88)], x2="0%", y2="100%")
    svg.add(rect(0, PH - 190, PW, 190, fill=g))
    ink = pal["paper"] if dark else pal["ink"]
    sub_col = "#E4D8C6" if dark else pal["muted"]
    svg.add(rect(64, PH - 94, 52, 52, fill=pal["accent"], rx=6))
    svg.add(text(90, PH - 60, num, size=23, fill="#FFF8EE", weight="bold", anchor="middle"))
    svg.add(text(136, PH - 66, title, size=27, fill=ink, weight="bold", spacing=1.2))
    svg.add(text(136, PH - 38, f"{subtle_project(direction)} ｜ 方案 {direction['id']} · {direction['name']} ｜ {subtitle}", size=12.5, fill=sub_col, spacing=1.0))
    svg.add(text(PW - 64, PH - 44, "概念方案效果示意 · 非实景表现", size=11.5, fill=sub_col, anchor="end", spacing=0.8))


def subtle_project(direction: dict) -> str:
    return direction.get("_project_name", "建筑概念方案")


# ---------------------------------------------------------------------------
# 场景 1：主入口广场人视
# ---------------------------------------------------------------------------
def scene_entrance(direction: dict, analysis: dict, pal: dict, svg: SVG) -> None:
    arch = direction["archetype"]
    rnd = random.Random(101 + ord(direction["id"]))
    horizon = 612
    vp = (960, 590)
    # 天空
    sky(svg, pal, horizon, "day")
    sun_glow(svg, 1490, 200, 310, pal, opacity=0.68)
    clouds(svg, rnd, horizon, pal, count=6, opacity=0.38)
    distant_skyline(svg, rnd, horizon, pal, x0=240, x1=1760, opacity=0.2 if arch != "cluster" else 0.26)
    # 地面广场
    ground_paving(svg, horizon, PH, vp[0], vp[1], pal, pal["paving_light"], pal["paving"], pal["paving_dark"], n_rad=15, n_trans=10, opacity=0.36)
    # 远处绿带与树
    for k in range(8):
        tx = 300 + k * 185 + rnd.uniform(-30, 30)
        tree_fg(svg, tx, horizon + 6, rnd.uniform(70, 105), pal, seed=k + 30, opacity=0.55)
    # 左右两翼建筑
    qL = [(-30, 1110), (748, 642), (748, 338), (-30, 12)]
    qR = [(1218, 640), (1950, 1110), (1950, 188), (1218, 328)]
    rows = 6 if arch != "staggered" else 7
    persp_facade(svg, qL, cols=8, rows=rows, pal=pal, arch=arch, shade=0.05, warm=True)
    persp_facade(svg, qR, cols=7, rows=max(4, rows - 1), pal=pal, arch=arch, shade=0.12, warm=True)
    # 屋顶压顶厚度
    svg.add(polyline([qL[3], qL[2]], stroke=pal["ink"], sw=7, opacity=0.85))
    svg.add(polyline([qR[2], qR[3]], stroke=pal["ink"], sw=6, opacity=0.85))

    # 中央入口体量
    if arch == "courtyard":
        # 白墙 + 深檐 + 木格栅 + 大玻璃
        svg.add(polygon([(754, 642), (1196, 642), (1196, 320), (754, 320)], fill=pal["facade"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(754, 320, 442, 322, fill=svg.linear([("0%", pal["facade_light"]), ("100%", pal["facade_side"])]), opacity=0.55))
        # 屋顶灰瓦压顶
        svg.add(polygon([(724, 318), (1226, 318), (1212, 300), (738, 300)], fill=pal["roof"], stroke=pal["ink"], sw=1.0))
        # 檐下阴影
        svg.add(rect(754, 352, 442, 18, fill=pal["shadow"], opacity=0.2))
        # 木格栅竖带
        for k in range(36):
            xx = 770 + k * 11.6
            svg.add(line(xx, 362, xx, 610, stroke=pal["timber"], sw=2.0, opacity=0.55))
        # 中央大玻璃 + 暖光室内
        wg = svg.linear([("0%", "#FFE8BE"), ("55%", "#F3C887"), ("100%", "#C78D55")], x2="100%", y2="100%")
        svg.add(rect(842, 388, 266, 236, fill=wg, stroke=pal["frame"], sw=3.0))
        for k in range(1, 5):
            xx = 842 + k * 266 / 5
            svg.add(line(xx, 388, xx, 624, stroke=pal["frame"], sw=2.0))
        svg.add(line(842, 500, 1108, 500, stroke=pal["frame"], sw=1.8))
        # 玻璃上室内剪影/灯
        for k in range(3):
            svg.add(circle(890 + k * 72, 440, 9, fill="#FFF4D8", opacity=0.85))
            svg.add(line(890 + k * 72, 438, 890 + k * 72, 414, stroke="#6A5846", sw=1.2, opacity=0.7))
        # 室内人剪影
        for k, xx in enumerate((886, 954, 1022, 1072)):
            svg.add(ellipse(xx, 605, 10, 5, fill="#5F4A36", opacity=0.3))
            svg.add(circle(xx, 560, 9, fill="#5F4A36", opacity=0.5))
            svg.add(rect(xx - 9, 570, 18, 34, fill="#5F4A36", opacity=0.45, rx=6))
        # 木雨棚（挑出）
        svg.add(polygon([(702, 332), (1248, 332), (1238, 360), (712, 360)], fill=pal["timber"], stroke=pal["timber_dark"], sw=1.2))
        svg.add(polygon([(712, 360), (1238, 360), (1230, 368), (720, 368)], fill=pal["timber_dark"], opacity=0.85))
        for xx in (736, 1212):
            svg.add(rect(xx - 5, 360, 10, 282, fill=pal["timber_dark"]))
        # 标识
        svg.add(text(960, 322, direction.get("_project_name", "建筑概念方案"), size=21, fill=pal["ink"], weight="bold", anchor="middle", spacing=4))
        # 两侧白墙 + 花窗
        for xx in (786, 1118):
            svg.add(rect(xx, 444, 26, 60, fill="none", stroke=pal["roof"], sw=1.4))
            svg.add(line(xx, 474, xx + 26, 474, stroke=pal["roof"], sw=0.9))
            svg.add(line(xx + 13, 444, xx + 13, 504, stroke=pal["roof"], sw=0.9))
    elif arch == "staggered":
        # 云白玻璃门厅 + 悬浮雨棚 + 连桥
        # 连桥
        svg.add(rect(742, 276, 444, 22, fill=pal["facade_light"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(742, 258, 444, 18, fill=svg.linear([("0%", pal["glass_light"]), ("100%", pal["glass"])]), stroke=pal["frame"], sw=0.8, opacity=0.75))
        for k in range(20):
            svg.add(line(758 + k * 22, 258, 758 + k * 22, 276, stroke=pal["frame"], sw=0.8, opacity=0.5))
        # 入口体量
        svg.add(rect(756, 330, 440, 312, fill=pal["facade"], stroke=pal["ink"], sw=1.0))
        wg = svg.linear([("0%", "#FFEAC4"), ("50%", "#F5CF93"), ("100%", "#C99258")], x2="100%", y2="100%")
        svg.add(rect(772, 372, 408, 260, fill=wg, stroke=pal["frame"], sw=2.2))
        for k in range(1, 7):
            xx = 772 + k * 408 / 7
            svg.add(line(xx, 372, xx, 632, stroke=pal["frame"], sw=1.6))
        svg.add(line(772, 496, 1180, 496, stroke=pal["frame"], sw=2.4))
        # 室内高光
        for k in range(4):
            svg.add(circle(830 + k * 94, 422, 13, fill="#FFF6E0", opacity=0.8))
            svg.add(rect(820 + k * 94, 430, 20, 6, fill="#6C5A44", opacity=0.5, rx=3))
        # 悬浮雨棚
        svg.add(polygon([(684, 320), (1268, 320), (1244, 346), (708, 346)], fill=pal["facade_light"], stroke=pal["frame"], sw=1.4))
        svg.add(polygon([(708, 346), (1244, 346), (1232, 356), (720, 356)], fill=pal["timber"], opacity=0.9))
        # 细柱
        for xx in (716, 1204):
            svg.add(line(xx, 346, xx, 640, stroke=pal["frame"], sw=3.2))
        # 门厅上层标识
        svg.add(text(960, 374, direction.get("_project_name", "建筑概念方案"), size=18, fill=pal["ink"], weight="bold", anchor="middle", spacing=4))
        # 入口台阶/水池
        svg.add(rect(760, 644, 400, 16, fill=pal["facade_light"], stroke=pal["frame"], sw=0.8))
        svg.add(rect(800, 660, 320, 16, fill=pal["facade_side"], stroke=pal["frame"], sw=0.8))
    else:
        # 工业风：红砖门架 + 耐候钢雨棚 + 钢框大玻璃
        svg.add(rect(752, 300, 448, 342, fill=pal["facade"], stroke=pal["ink"], sw=1.0))
        # 砖缝
        for k in range(1, 16):
            svg.add(line(752, 300 + k * 21, 1200, 300 + k * 21, stroke=pal["facade_side"], sw=0.7, opacity=0.55))
        wg = svg.linear([("0%", "#FFE0A8"), ("55%", "#EEB36F"), ("100%", "#B67848")], x2="100%", y2="100%")
        svg.add(rect(800, 386, 352, 250, fill=wg, stroke=pal["frame"], sw=5.0))
        for k in range(1, 4):
            svg.add(line(800 + k * 88, 386, 800 + k * 88, 636, stroke=pal["frame"], sw=2.6))
        svg.add(line(800, 510, 1152, 510, stroke=pal["frame"], sw=2.2))
        # 钢柱与桁架
        svg.add(rect(770, 300, 12, 342, fill=pal["frame"]))
        svg.add(rect(1170, 300, 12, 342, fill=pal["frame"]))
        svg.add(rect(744, 300, 464, 12, fill=pal["frame"]))
        for k in range(7):
            xx = 780 + k * 62
            svg.add(line(xx, 300, xx + 31, 336, stroke=pal["frame"], sw=1.5, opacity=0.8))
            svg.add(line(xx + 31, 336, xx + 62, 300, stroke=pal["frame"], sw=1.5, opacity=0.8))
        # 耐候钢雨棚
        svg.add(polygon([(690, 344), (1262, 344), (1262, 368), (690, 368)], fill=pal.get("corten", pal["accent"]), stroke=pal["frame"], sw=1.2))
        svg.add(polygon([(690, 368), (1262, 368), (1248, 378), (704, 378)], fill=pal["frame"], opacity=0.55))
        # 标识牌
        svg.add(rect(862, 266, 196, 34, fill=pal["frame"]))
        svg.add(text(960, 289, direction.get("_project_name", "建筑概念方案"), size=16, fill="#F4E7D4", weight="bold", anchor="middle", spacing=3))
        # 入口室内人影
        for xx in (856, 936, 1024, 1100):
            svg.add(circle(xx, 558, 10, fill="#4C3829", opacity=0.55))
            svg.add(rect(xx - 10, 568, 20, 52, fill="#4C3829", opacity=0.5, rx=6))

    # 入口前花池、树与人
    for k, (bx, bw) in enumerate([(770, 120), (1030, 120)]):
        planter(svg, bx, 660, bw, 34, pal, seed=40 + k)
    tree_fg(svg, 856, 660, 145, pal, seed=5, opacity=0.95)
    tree_fg(svg, 1064, 660, 145, pal, seed=6, opacity=0.95)
    # 广场上的人（近大远小）
    people = [(360, 1040, 300, 0), (470, 965, 235, 1), (560, 905, 190, 0), (1350, 1030, 290, 1), (1470, 950, 225, 0),
              (1620, 900, 180, 2), (1250, 880, 170, 0), (780, 855, 150, 1), (1110, 850, 145, 0), (655, 790, 112, 2),
              (1300, 780, 108, 1), (960, 700, 64, 0)]
    for (px_, py_, ph_, var) in people:
        person_persp(svg, px_, py_, ph_, pal["line"] if var != 2 else pal["accent"], opacity=0.78, variant=var, bag=(var == 1 and px_ < 1400))
    # 前景框景树与植物
    tree_fg(svg, 86, 1120, 760, pal, seed=11, opacity=0.98)
    tree_fg(svg, 1852, 1140, 700, pal, seed=12, opacity=0.95, flip=True)
    shrub(svg, 150, 1090, 250, pal, seed=13)
    shrub(svg, 1790, 1100, 240, pal, seed=14)
    # 飞鸟
    for k in range(5):
        bx, by = 420 + k * 48, 140 + (k % 2) * 22
        svg.add(path(f"M {bx} {by} q 8 -7 16 0 q 8 -7 16 0", fill="none", stroke=pal["muted"], sw=1.4, opacity=0.45))


# ---------------------------------------------------------------------------
# 场景 2：中央庭院 / 下沉花园 / 创意主街
# ---------------------------------------------------------------------------
def scene_courtyard(direction: dict, analysis: dict, pal: dict, svg: SVG) -> None:
    arch = direction["archetype"]
    rnd = random.Random(202 + ord(direction["id"]))
    horizon = int(PH * 0.52)
    vp = (960, 520)
    variant = "day" if arch != "cluster" else "dusk"
    sky(svg, pal, horizon, variant)
    sun_glow(svg, 1380 if arch != "cluster" else 1420, 170, 280, pal, opacity=0.55 if arch == "cluster" else 0.6)
    clouds(svg, rnd, horizon, pal, count=5, opacity=0.35)
    # 地面
    if arch == "cluster":
        ground_paving(svg, horizon, PH, vp[0], vp[1], pal, "#C6B49D", "#A8957D", "#6B5B48", n_rad=11, n_trans=11, opacity=0.45)
    else:
        ground_paving(svg, horizon, PH, vp[0], vp[1], pal, pal["paving_light"], pal["paving"], pal["paving_dark"], n_rad=11, n_trans=10, opacity=0.34)

    # 左右建筑立面
    qL = [(-30, 1110), (706, 574), (706, 332), (-30, -10)]
    qR = [(1214, 574), (1950, 1110), (1950, -10), (1214, 332)]
    rows = 5 if arch != "staggered" else 6
    persp_facade(svg, qL, cols=7, rows=rows, pal=pal, arch=arch, shade=0.04, warm=(arch != "cluster"))
    persp_facade(svg, qR, cols=7, rows=rows, pal=pal, arch=arch, shade=0.10, warm=(arch != "cluster"))
    # 顶部压线
    svg.add(polyline([qL[3], qL[2]], stroke=pal["ink"], sw=6, opacity=0.8))
    svg.add(polyline([qR[2], qR[3]], stroke=pal["ink"], sw=6, opacity=0.8))

    # 中央背景墙
    if arch == "courtyard":
        svg.add(rect(706, 332, 508, 246, fill=pal["facade"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(706, 332, 508, 248, fill=svg.linear([("0%", pal["facade_light"]), ("100%", pal["facade_side"])]), opacity=0.55))
        # 灰瓦檐口
        svg.add(polygon([(684, 332), (1236, 332), (1222, 312), (698, 312)], fill=pal["roof"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(706, 344, 508, 12, fill=pal["shadow"], opacity=0.18))
        # 月洞门 + 洞后庭院
        cid = svg.uid("moon")
        svg.add_def(f'<clipPath id="{cid}"><circle cx="960" cy="466" r="94"/></clipPath>')
        svg.add(f'<g clip-path="url(#{cid})">')
        svg.add(rect(850, 350, 220, 230, fill=svg.linear([("0%", "#DDE9D4"), ("100%", "#9DB88E")])))
        # 洞内竹林与水面
        svg.add(rect(850, 520, 220, 48, fill=pal["water"], opacity=0.9))
        for k in range(6):
            bx = 880 + k * 30
            svg.add(line(bx, 545, bx + rnd.uniform(-10, 10), 390 + rnd.uniform(0, 40), stroke=pal["landscape_dark"], sw=3.0, opacity=0.8))
            for j in range(4):
                svg.add(ellipse(bx + rnd.uniform(-16, 16), 420 + j * 26, 16, 6, fill=pal["landscape"], opacity=0.8))
        svg.add("</g>")
        svg.add(circle(960, 466, 94, fill="none", stroke=pal["roof"], sw=8))
        svg.add(circle(960, 466, 99, fill="none", stroke=pal["ink"], sw=1.2, opacity=0.6))
        # 两侧木格栅墙面
        for base_x, w_ in ((730, 128), (1062, 128)):
            svg.add(rect(base_x, 392, w_, 176, fill=pal["timber"], opacity=0.24, stroke=pal["timber_dark"], sw=1.0))
            for k in range(1, 12):
                xx = base_x + k * w_ / 12
                svg.add(line(xx, 392, xx, 568, stroke=pal["timber"], sw=2.2, opacity=0.85))
        # 水院倒影池（前景）
        pool = [(838, 578), (1082, 578), (1360, 1080), (560, 1080)]
        svg.add(polygon([(818, 578), (1102, 578), (1392, 1080), (528, 1080)], fill=pal["paving"], stroke=pal["paving_dark"], sw=1.0))
        wg = svg.linear([("0%", pal["water_light"]), ("55%", pal["water"]), ("100%", pal["water_dark"])])
        svg.add(polygon(pool, fill=wg, stroke=pal["water_dark"], sw=1.0))
        # 倒影 & 波光
        svg.add(polygon([(884, 598), (1036, 598), (1170, 880), (760, 880)], fill="#E6F1EA", opacity=0.22))
        for k in range(12):
            t = (k + 1) / 13
            yy = 590 + (1080 - 590) * t ** 1.5
            x1 = 960 - (960 - 560) * t - rnd.uniform(0, 40)
            x2 = x1 + rnd.uniform(28, 100) * (0.4 + t)
            svg.add(line(x1, yy, min(x2, 1360), yy, stroke=pal["paper"], sw=1.6, opacity=0.35))
        # 汀步
        for k in range(6):
            t = 0.12 + k * 0.14
            yy = 590 + 490 * t ** 1.6
            cw_ = 44 + 120 * t
            cx_ = 960 - (k - 2.5) * (12 + 32 * t)
            svg.add(ellipse(cx_, yy, cw_ / 2, cw_ / 5.5, fill=pal["paving_light"], stroke=pal["paving_dark"], sw=2.0, opacity=0.97))
        # 池边树
        for (tx, ty, th_) in [(700, 640, 210), (1245, 655, 225)]:
            tree_fg(svg, tx, ty, th_, pal, seed=int(tx), opacity=0.96)
        # 灯笼
        for (lx, ly) in [(760, 390), (1160, 392)]:
            svg.add(line(lx, 344, lx, ly - 26, stroke=pal["frame"], sw=1.4))
            svg.add(ellipse(lx, ly, 11, 15, fill=pal["accent"], opacity=0.9))
            svg.add(rect(lx - 6, ly - 20, 12, 4, fill=pal["frame"]))
    elif arch == "staggered":
        # 玻璃门厅 + 连桥 + 下沉花园
        wg = svg.linear([("0%", "#FFEAC2"), ("55%", "#F2CC92"), ("100%", "#C28E5A")], x2="100%", y2="100%")
        svg.add(rect(720, 336, 480, 238, fill=wg, stroke=pal["frame"], sw=2.0))
        for k in range(1, 6):
            xx = 720 + k * 80
            svg.add(line(xx, 336, xx, 574, stroke=pal["frame"], sw=1.8))
        svg.add(line(720, 460, 1200, 460, stroke=pal["frame"], sw=2.4))
        # 连桥横跨
        svg.add(rect(690, 322, 540, 22, fill=pal["facade_light"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(690, 300, 540, 22, fill=svg.linear([("0%", pal["glass_light"]), ("100%", pal["glass"])]), stroke=pal["frame"], sw=0.9, opacity=0.72))
        for k in range(26):
            svg.add(line(704 + k * 21, 300, 704 + k * 21, 322, stroke=pal["frame"], sw=0.8, opacity=0.55))
        # 桥上植物
        for k in range(7):
            shrub(svg, 720 + k * 78, 300, 44, pal, seed=70 + k)
        # 两侧立面局部遮阳
        for q, side in ((qL, 0), (qR, 1)):
            for r_ in range(1, rows):
                vv = r_ / rows
                svg.add(qcell(q, 0.0, 1.0, vv - 0.006, vv + 0.01, pal["frame"], opacity=0.28))
        # 下沉花园：大台阶 + 草坪 + 镜面水
        # 台阶
        for k in range(5):
            yy = 578 + k * 13
            hw = 280 + k * 46
            svg.add(rect(960 - hw, yy, hw * 2, 12, fill=pal["paving_light"] if k % 2 == 0 else pal["facade_side"], stroke=pal["paving_dark"], sw=0.7))
        lawn = [(660, 650), (1260, 650), (1460, 1080), (460, 1080)]
        svg.add(polygon(lawn, fill=svg.linear([("0%", pal["landscape_light"]), ("100%", pal["landscape"])]), stroke=pal["paving_dark"], sw=1.0))
        # 中轴木栈道
        svg.add(polygon([(900, 650), (1020, 650), (1130, 1080), (790, 1080)], fill=pal["timber"], opacity=0.95, stroke=pal["timber_dark"], sw=1.0))
        for k in range(10):
            t = (k + 1) / 11
            yy = 650 + 430 * t ** 1.35
            xl = 900 - 110 * t ** 1.35
            xr = 1020 + 110 * t ** 1.35
            svg.add(line(xl, yy, xr, yy, stroke=pal["timber_dark"], sw=0.9, opacity=0.55))
        # 水景两侧
        for xx0, xx1 in ((700, 860), (1060, 1220)):
            svg.add(polygon([(xx0, 672), (xx1, 672), (xx1 + 60, 840), (xx0 - 60, 840)], fill=pal["water"], opacity=0.9, stroke=pal["paving"], sw=1.2))
        tree_fg(svg, 596, 750, 255, pal, seed=21, opacity=0.96)
        tree_fg(svg, 1332, 765, 275, pal, seed=22, opacity=0.96)
        tree_fg(svg, 760, 650, 165, pal, seed=23, opacity=0.96)
        tree_fg(svg, 1160, 650, 170, pal, seed=24, opacity=0.96)
        # 连桥人影
        for xx in (860, 930, 1010, 1100):
            person_persp(svg, xx, 322, 58, pal["line"], opacity=0.7, variant=0)
    else:
        # 工业街巷：砖墙、钢结构、串灯、摊位
        # 中央远门框
        svg.add(rect(760, 346, 400, 228, fill=pal["facade"], stroke=pal["ink"], sw=1.2))
        svg.add(rect(808, 386, 304, 188, fill=svg.linear([("0%", "#FFD69A"), ("100%", "#D88B5E")]), stroke=pal["frame"], sw=4.0))
        for k in range(1, 4):
            svg.add(line(808 + k * 76, 386, 808 + k * 76, 574, stroke=pal["frame"], sw=2.4))
        svg.add(line(808, 480, 1112, 480, stroke=pal["frame"], sw=2.0))
        svg.add(rect(780, 332, 360, 16, fill=pal["frame"]))
        svg.add(text(960, 372, "CREATIVE LANE", size=17, fill="#F3DCBF", weight="bold", anchor="middle", spacing=4))
        # 摊位
        for side in (-1, 1):
            for k in range(2):
                bx = 960 + side * (180 + k * 96)
                by = 610 + k * 62
                bw_ = 130 - k * 20
                bh_ = 74 - k * 12
                svg.add(rect(bx - bw_ / 2, by - bh_, bw_, bh_, fill=pal["frame"], opacity=0.92))
                svg.add(polygon([(bx - bw_ / 2 - 8, by - bh_), (bx + bw_ / 2 + 8, by - bh_), (bx + bw_ / 2, by - bh_ - 20), (bx - bw_ / 2, by - bh_ - 20)], fill=pal["accent"] if (k + (side > 0)) % 2 else pal["timber"]))
                for j in range(4):
                    svg.add(rect(bx - bw_ / 2 + 8 + j * (bw_ - 16) / 4, by - bh_ + 14, (bw_ - 16) / 4 - 5, bh_ - 28, fill="#FFD9A0", opacity=0.55, rx=2))
        # 串灯（3 道）
        for row, (yy, sag, n) in enumerate([(338, 78, 13), (300, 96, 15), (264, 112, 17)]):
            x_start = 700 - row * 20
            x_end = 1220 + row * 20
            pts = []
            for i in range(n + 1):
                t = i / n
                xx = x_start + (x_end - x_start) * t
                yv = yy + sag * (4 * t * (1 - t))
                pts.append((xx, yv))
            svg.add(polyline(pts, stroke=pal["frame"], sw=1.6, opacity=0.75))
            for i in range(1, n, 1):
                bx, by_ = pts[i]
                svg.add(circle(bx, by_ + 5, 7, fill=pal["glow"], opacity=0.32))
                svg.add(circle(bx, by_ + 5, 3.2, fill="#FFF1CE", opacity=0.98))
        # 砖墙/工业大门在左右立面底部压暗
        for q, side in ((qL, 0), (qR, 1)):
            svg.add(qcell(q, 0, 1, 0, 0.03, pal["frame"], opacity=0.6))
        # 地面室外座位
        for (tx, ty, ts) in [(660, 800, 1.0), (1260, 820, 1.05), (780, 700, 0.7), (1140, 700, 0.72)]:
            r_ = 26 * ts
            svg.add(ellipse(tx, ty, r_ * 2.3, r_ * 0.8, fill=pal["shadow"], opacity=0.2))
            svg.add(ellipse(tx, ty - r_ * 0.55, r_, r_ * 0.45, fill=pal["timber"], stroke=pal["timber_dark"], sw=1.2))
            svg.add(rect(tx - 4, ty - r_ * 0.5, 8, r_ * 0.7, fill=pal["frame"]))
            for a in (-1, 1):
                svg.add(rect(tx + a * r_ * 1.4 - r_ * 0.3, ty - r_ * 0.9, r_ * 0.6, r_ * 0.55, fill=pal["frame"], opacity=0.9, rx=3))
                svg.add(rect(tx + a * r_ * 1.4 - r_ * 0.3, ty - r_ * 0.38, r_ * 0.6, r_ * 0.16, fill=pal["frame"], opacity=0.9, rx=2))
        # 自行车剪影（中景）
        bx, by_ = 1220, 890
        for wx in (bx - 52, bx + 52):
            svg.add(circle(wx, by_, 34, fill="none", stroke=pal["frame"], sw=3.0))
        svg.add(polyline([(bx - 52, by_), (bx - 12, by_ - 58), (bx + 26, by_ - 58), (bx + 52, by_), (bx + 2, by_), (bx - 12, by_ - 58)], stroke=pal["frame"], sw=3.0))
        svg.add(line(bx + 26, by_ - 58, bx + 36, by_ - 84, stroke=pal["frame"], sw=3.0))
        svg.add(line(bx + 20, by_ - 84, bx + 52, by_ - 84, stroke=pal["frame"], sw=3.0))
        # 树与花箱
        tree_fg(svg, 535, 810, 280, pal, seed=31, opacity=0.95)
        tree_fg(svg, 1395, 805, 290, pal, seed=32, opacity=0.95)
        planter(svg, 520, 1040, 260, 70, pal, seed=51)
        planter(svg, 1420, 1050, 250, 68, pal, seed=52)

    # 人群
    if arch == "cluster":
        people = [(300, 1010, 290, 1), (420, 980, 250, 0), (600, 930, 210, 0), (760, 845, 155, 1), (1280, 960, 225, 1),
                  (1460, 1010, 280, 0), (1150, 835, 150, 0), (850, 760, 110, 1), (1040, 770, 108, 0), (960, 690, 78, 0)]
    else:
        people = [(560, 1000, 270, 0), (690, 895, 180, 1), (1230, 1000, 265, 1), (1330, 890, 185, 0), (790, 740, 100, 0),
                  (1120, 745, 102, 1), (960, 690, 72, 0), (845, 660, 62, 2), (1088, 665, 64, 0)]
    for (px_, py_, ph_, var) in people:
        col = pal["line"] if var != 2 else pal["accent"]
        person_persp(svg, px_, py_, ph_, col, opacity=0.82, variant=var, bag=(var == 1 and px_ > 1000))

    # 前景植物框景
    if arch == "courtyard":
        shrub(svg, 70, 1075, 250, pal, seed=61)
        shrub(svg, 1420, 1085, 230, pal, seed=62)
        tree_fg(svg, 1825, 1100, 510, pal, seed=63, opacity=0.97, flip=True)
    elif arch == "staggered":
        planter(svg, 250, 1060, 320, 62, pal, seed=64)
        planter(svg, 1580, 1065, 300, 60, pal, seed=65)
        tree_fg(svg, 1870, 1090, 520, pal, seed=66, opacity=0.96, flip=True)
    else:
        tree_fg(svg, 110, 1105, 520, pal, seed=67, opacity=0.94, flip=True)


# ---------------------------------------------------------------------------
# 场景 3：滨水步道 / 云端露台 / 创意夜市
# ---------------------------------------------------------------------------
def scene_signature(direction: dict, analysis: dict, pal: dict, svg: SVG) -> None:
    arch = direction["archetype"]
    if arch == "courtyard":
        _scene_waterfront(pal, svg, direction)
    elif arch == "staggered":
        _scene_terrace(pal, svg, direction)
    else:
        _scene_night_market(pal, svg, direction)


def _scene_waterfront(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(333)
    horizon = 548
    # 黄昏天空
    sky(svg, pal, horizon, "dusk")
    sun_glow(svg, 1370, 488, 320, pal, color="#FFD59A", opacity=0.88)
    svg.add(circle(1370, 488, 48, fill="#FFE7BE", opacity=0.96))
    clouds(svg, rnd, horizon, pal, count=7, opacity=0.4)
    distant_skyline(svg, rnd, horizon, pal, x0=1180, x1=1920, opacity=0.32, lit=True)
    distant_skyline(svg, rnd, horizon, pal, x0=0, x1=760, opacity=0.2)
    # 水面
    wg = svg.linear([("0%", "#F1C08E"), ("26%", "#C9A99A"), ("58%", pal["water"]), ("100%", pal["water_dark"])])
    svg.add(rect(0, horizon, PW, PH - horizon, fill=wg))
    # 水面倒影
    for k in range(24):
        t = k / 24
        yy = horizon + 8 + t * 480
        wv = 45 + 200 * t
        xx = 1370 - wv * 0.42 + rnd.uniform(-90, 90) * (0.4 + t)
        svg.add(ellipse(xx, yy, wv * (0.5 + t), 4 + 6 * t, fill="#FFE0B0", opacity=0.24 - t * 0.12))
    for k in range(22):
        yy = horizon + 14 + k * 22 + rnd.uniform(-4, 4)
        x1 = rnd.uniform(0, PW - 100)
        ln = rnd.uniform(40, 180)
        svg.add(line(x1, yy, x1 + ln, yy, stroke=pal["paper"], sw=1.1 + k * 0.05, opacity=0.16))
    # 远岸与桥
    svg.add(rect(0, horizon - 8, 760, 12, fill=pal["landscape_dark"], opacity=0.28))
    svg.add(path("M 1480 512 Q 1640 470 1810 512", fill="none", stroke=pal["muted"], sw=2.2, opacity=0.45))
    for k in range(7):
        xx = 1520 + k * 44
        svg.add(line(xx, 512 - math.sin(k / 6 * math.pi) * 22 * 0 + (10 if 1 < k < 6 else 0), xx, 500, stroke=pal["muted"], sw=1.3, opacity=0.38))
    # 左侧建筑：白墙木构，沿滨水退台
    qL = [(-30, 1020), (640, 566), (640, 346), (-30, 40)]
    persp_facade(svg, qL, cols=6, rows=4, pal=pal, arch="courtyard", shade=0.05, warm=True)
    # 滨水木栈道
    deck = [(0, 1080), (1010, 1080), (905, 566), (636, 566)]
    dg = svg.linear([("0%", "#D9B58B"), ("100%", pal["timber"])])
    svg.add(polygon(deck, fill=dg, stroke=pal["timber_dark"], sw=1.0))
    cid = _clip_rect(svg, 0, 566, 1015, 520)
    svg.add(f'<g clip-path="url(#{cid})">')
    for k in range(1, 26):
        t = (k / 26) ** 1.25
        yy = 566 + 514 * t
        x_right = 905 + (1010 - 905) * t
        svg.add(line(0, yy, x_right, yy, stroke=pal["timber_dark"], sw=1.0 + t * 1.2, opacity=0.45))
    for k in range(9):
        xt = 80 + k * 112
        svg.add(line(xt, 1080, 650 + k * 32, 566, stroke=pal["shadow"], sw=1.0, opacity=0.2))
    svg.add("</g>")
    # 玻璃栏杆
    rail_pts = [(905, 566), (1010, 1080)]
    svg.add(line(rail_pts[0][0], rail_pts[0][1] - 76, rail_pts[1][0], rail_pts[1][1] - 116, stroke=pal["frame"], sw=4.0))
    svg.add(line(rail_pts[0][0], rail_pts[0][1] - 76, rail_pts[1][0], rail_pts[1][1] - 116, stroke=pal["glass_light"], sw=2.0, opacity=0.8))
    for k in range(7):
        t = k / 6
        xx = 905 + 105 * t
        yy = 566 + 514 * t
        svg.add(line(xx, yy, xx, yy - 76 - 40 * t, stroke=pal["frame"], sw=3.0, opacity=0.85))
    svg.add(polygon([(905, 566), (1010, 1080), (1040, 1080), (910, 566)], fill=pal["glass_light"], opacity=0.3))
    # 滨水树、长椅、路灯
    for k, (tx, ty, th_) in enumerate([(560, 690, 230), (590, 640, 170), (760, 620, 150), (250, 1000, 420)]):
        tree_fg(svg, tx, ty, th_, pal, seed=80 + k, opacity=0.97)
    # 长椅
    bx, by_ = 520, 870
    svg.add(rect(bx - 90, by_ - 26, 180, 18, fill=pal["timber_dark"], opacity=0.9, rx=3))
    svg.add(rect(bx - 90, by_ - 52, 180, 10, fill=pal["timber_dark"], opacity=0.85, rx=3))
    for xx in (bx - 66, bx + 66):
        svg.add(rect(xx - 5, by_ - 26, 10, 36, fill=pal["frame"]))
    # 路灯暖光
    for (lx, ly, lh) in [(690, 690, 150), (900, 1080, 330)]:
        svg.add(line(lx, ly, lx, ly - lh, stroke=pal["frame"], sw=4.0))
        svg.add(circle(lx, ly - lh - 12, 26, fill=pal["glow"], opacity=0.3))
        svg.add(circle(lx, ly - lh - 12, 12, fill="#FFEAC2", opacity=0.96))
    # 水上小船
    svg.add(path("M 1260 690 Q 1340 720 1430 690 L 1410 716 Q 1340 734 1280 714 Z", fill=pal["frame"], opacity=0.65))
    svg.add(line(1345, 690, 1345, 640, stroke=pal["frame"], sw=2.5, opacity=0.65))
    # 人群
    for (px_, py_, ph_, var) in [(220, 1035, 265, 1), (360, 930, 195, 0), (430, 850, 150, 2), (760, 760, 105, 1), (820, 1040, 250, 0), (885, 935, 190, 0)]:
        person_persp(svg, px_, py_, ph_, pal["line"], opacity=0.84, variant=var, bag=(var == 1))
    # 前景芦苇
    for k in range(18):
        rx_ = 1720 + k * 10
        svg.add(line(rx_, 1090, rx_ + rnd.uniform(-18, 18), 1090 - rnd.uniform(90, 190), stroke=pal["landscape_dark"], sw=2.2, opacity=0.85))
        svg.add(ellipse(rx_ + rnd.uniform(-16, 16), 1090 - rnd.uniform(100, 180), 5, 13, fill=pal["timber"], opacity=0.8))


def _scene_terrace(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(444)
    horizon = 520
    sky(svg, pal, horizon, "golden")
    sun_glow(svg, 440, 350, 300, pal, color="#FFD8A0", opacity=0.82)
    svg.add(circle(440, 350, 42, fill="#FFEBCB", opacity=0.95))
    clouds(svg, rnd, horizon, pal, count=6, opacity=0.42)
    # 远景城市与水面
    distant_skyline(svg, rnd, horizon, pal, x0=360, x1=1920, opacity=0.26, lit=False)
    wg = svg.linear([("0%", "#F2CFA8"), ("55%", pal["water"]), ("100%", pal["water_dark"])])
    svg.add(rect(360, horizon, PW - 360, 95, fill=wg, opacity=0.9))
    for k in range(12):
        yy = horizon + 12 + k * 7
        svg.add(line(700 + rnd.uniform(-80, 90), yy, 1200 + rnd.uniform(0, 240), yy, stroke=pal["paper"], sw=1.0, opacity=0.28))
    # 中景层层退台花园
    for k in range(4):
        y0 = 548 + k * 52
        x0_ = 360 - k * 60
        col = [pal["landscape_light"], pal["landscape"], pal["landscape_dark"], pal["landscape"]][k]
        svg.add(polygon([(x0_, y0 + 30), (PW + 20, y0 + 60), (PW + 20, y0 + 112), (x0_, y0 + 76)], fill=col, opacity=0.96))
        svg.add(polygon([(x0_, y0 + 76), (PW + 20, y0 + 112), (PW + 20, y0 + 124), (x0_, y0 + 86)], fill=pal["facade_side"], opacity=0.95))
        for j in range(5):
            tx = 520 + k * 120 + j * 280 + rnd.uniform(-30, 30)
            tree_fg(svg, tx, y0 + 44 + j * 9, 74 + k * 20, pal, seed=k * 10 + j, opacity=0.95)
    # 左侧玻璃塔楼（退台）
    qL = [(-40, 700), (360, 520), (360, -10), (-40, -10)]
    persp_facade(svg, qL, cols=4, rows=7, pal=pal, arch="staggered", shade=0.02, warm=True)
    svg.add(polyline([qL[3], qL[2]], stroke=pal["ink"], sw=6, opacity=0.8))
    # 露台木平台
    deck_y = 760
    dg = svg.linear([("0%", "#E2C49B"), ("100%", pal["timber"])])
    svg.add(rect(0, deck_y, PW, PH - deck_y, fill=dg))
    cid = _clip_rect(svg, 0, deck_y, PW, PH - deck_y)
    svg.add(f'<g clip-path="url(#{cid})">')
    vp = (1100, 560)
    for i in range(19):
        xb = -1800 + i * 300
        svg.add(line(vp[0], vp[1], xb, PH + 30, stroke=pal["timber_dark"], sw=1.2, opacity=0.5))
    for k in range(1, 9):
        t = (k / 9) ** 1.7
        yy = deck_y + (PH - deck_y) * t
        svg.add(line(0, yy, PW, yy, stroke=pal["timber_dark"], sw=1.0 + t * 1.2, opacity=0.42))
    svg.add("</g>")
    # 玻璃栏杆
    svg.add(rect(0, deck_y - 86, PW, 86, fill=pal["glass_light"], opacity=0.28))
    svg.add(line(0, deck_y - 86, PW, deck_y - 86, stroke=pal["frame"], sw=5.0))
    svg.add(line(0, deck_y - 40, PW, deck_y - 40, stroke=pal["frame"], sw=1.6, opacity=0.55))
    for k in range(13):
        xx = 40 + k * 160
        svg.add(line(xx, deck_y - 86, xx, deck_y, stroke=pal["frame"], sw=3.4, opacity=0.9))
    # 花池与植物
    for k, (bx, bw) in enumerate([(470, 240), (1420, 300)]):
        planter(svg, bx, deck_y + 10, bw, 78, pal, seed=90 + k)
    for k in range(5):
        shrub(svg, 500 + k * 58, deck_y - 2, 70, pal, seed=95 + k)
    tree_fg(svg, 1660, deck_y + 14, 290, pal, seed=99, opacity=0.97)
    # 藤架与串灯（左侧）
    svg.add(rect(-20, 0, 560, 40, fill=pal["frame"], opacity=0.9))
    for k in range(14):
        xx = 10 + k * 40
        svg.add(rect(xx, 40, 10, 120, fill=pal["frame"], opacity=0.82))
    svg.add(rect(0, 160, 580, 12, fill=pal["frame"]))
    for k in range(8):
        bx = 50 + k * 68
        svg.add(line(bx, 172, bx + 22, 320, stroke=pal["frame"], sw=1.6, opacity=0.65))
        svg.add(circle(bx + 22, 326, 22, fill=pal["glow"], opacity=0.28))
        svg.add(circle(bx + 22, 326, 9, fill="#FFEFC9", opacity=0.98))
    # 咖啡桌椅
    for (tx, ty, ts) in [(720, 905, 1.0), (1180, 930, 1.1), (930, 1000, 1.25)]:
        r_ = 28 * ts
        svg.add(ellipse(tx, ty, r_ * 2.4, r_ * 0.75, fill=pal["shadow"], opacity=0.2))
        svg.add(rect(tx - 4, ty - r_ * 1.0, 8, r_ * 1.0, fill=pal["frame"]))
        svg.add(ellipse(tx, ty - r_ * 1.0, r_ * 1.5, r_ * 0.46, fill=pal["facade_light"], stroke=pal["frame"], sw=1.4))
        for a in (-1, 1):
            cx_ = tx + a * r_ * 2.0
            svg.add(rect(cx_ - r_ * 0.45, ty - r_ * 1.15, r_ * 0.9, r_ * 0.75, fill=pal["frame"], opacity=0.92, rx=4))
            svg.add(rect(cx_ - r_ * 0.45, ty - r_ * 0.5, r_ * 0.9, r_ * 0.2, fill=pal["frame"], opacity=0.92, rx=3))
    # 人影（观景、交谈）
    for (px_, py_, ph_, var) in [(400, 880, 255, 0), (545, 890, 240, 1), (830, 1010, 310, 0), (1020, 960, 270, 1),
                                 (1300, 1000, 300, 2), (1330, 990, 285, 0), (700, 790, 160, 0), (1500, 880, 220, 1)]:
        person_persp(svg, px_, py_, ph_, pal["line"] if var != 2 else pal["accent"], opacity=0.84, variant=var, bag=(var == 1 and px_ < 700))
    # 飞鸟
    for k in range(6):
        bx, by = 600 + k * 54, 150 + (k % 2) * 24
        svg.add(path(f"M {bx} {by} q 9 -8 18 0 q 9 -8 18 0", fill="none", stroke=pal["muted"], sw=1.5, opacity=0.5))


def _scene_night_market(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(555)
    horizon = 500
    vp = (960, 500)
    sky(svg, pal, horizon, "night")
    sun_glow(svg, 960, 500, 360, pal, color="#FFD7A0", opacity=0.42)
    distant_skyline(svg, rnd, horizon, pal, x0=760, x1=1180, opacity=0.35, lit=True)
    # 中央远景
    svg.add(rect(820, 420, 280, 90, fill=pal["facade"], opacity=0.9))
    svg.add(rect(846, 446, 228, 58, fill=svg.linear([("0%", "#FFD59A"), ("100%", "#D4925B")]), opacity=0.9))
    # 地面
    ground_paving(svg, horizon, PH, vp[0], vp[1], pal, "#B6A38C", "#8E7A64", "#5B4A3A", n_rad=11, n_trans=13, opacity=0.5)
    # 左右砖楼
    qL = [(-30, 1110), (720, 566), (720, 284), (-30, -20)]
    qR = [(1200, 566), (1950, 1110), (1950, -20), (1200, 284)]
    persp_facade(svg, qL, cols=6, rows=5, pal=pal, arch="cluster", shade=0.16, warm=True)
    persp_facade(svg, qR, cols=6, rows=5, pal=pal, arch="cluster", shade=0.24, warm=True)
    # 暖色窗光点缀（盖在部分窗上）
    for q, sd in ((qL, 0), (qR, 1)):
        for r in range(3):
            for c in range(6):
                if (c + r + sd) % 3 == 0:
                    v0, v1 = r / 5 + 0.05, r / 5 + 0.15
                    u0, u1 = (c + 0.16) / 6, (c + 0.84) / 6
                    svg.add(qcell(q, u0, u1, v0, v1, "#FFD18C", opacity=0.45))
    # 两侧摊位与遮阳棚
    for side in (-1, 1):
        for k in range(2):
            bx = 960 + side * (215 + k * 120)
            by = 640 + k * 90
            bw_, bh_ = 190 - k * 30, 118 - k * 26
            svg.add(rect(bx - bw_ / 2, by - bh_, bw_, bh_, fill=pal["frame"], opacity=0.95))
            awn = pal["accent"] if (k + (side > 0)) % 2 else pal["timber"]
            svg.add(polygon([(bx - bw_ / 2 - 14, by - bh_), (bx + bw_ / 2 + 14, by - bh_), (bx + bw_ / 2, by - bh_ - 30), (bx - bw_ / 2, by - bh_ - 30)], fill=awn))
            for j in range(5):
                svg.add(rect(bx - bw_ / 2 + 12 + j * (bw_ - 24) / 5, by - bh_ + 22, (bw_ - 24) / 5 - 8, bh_ - 42, fill="#FFD79C", opacity=0.6, rx=3))
            svg.add(rect(bx - bw_ / 2, by - bh_ - 30, bw_, 8, fill=pal["frame"], opacity=0.85))
            svg.add(circle(bx, by - bh_ - 44, 22, fill=pal["glow"], opacity=0.28))
            svg.add(circle(bx, by - bh_ - 44, 9, fill="#FFF0CB", opacity=0.96))
    # 串灯四道
    for row, (yy, sag, n) in enumerate([(310, 86, 13), (260, 104, 15), (214, 120, 17), (172, 132, 19)]):
        xs = 720 - row * 14
        xe = 1200 + row * 14
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((xs + (xe - xs) * t, yy + sag * 4 * t * (1 - t)))
        svg.add(polyline(pts, stroke=pal["frame"], sw=1.8, opacity=0.8))
        for i in range(1, n):
            bx, by_ = pts[i]
            svg.add(circle(bx, by_ + 6, 10, fill=pal["glow"], opacity=0.3))
            svg.add(circle(bx, by_ + 6, 4.2, fill="#FFF1CE", opacity=0.98))
    # 地面反光
    for k in range(9):
        yy = 610 + k * 54
        svg.add(ellipse(960 + rnd.uniform(-180, 180), yy, rnd.uniform(60, 150), 8 + k * 1.4, fill=pal["glow"], opacity=0.14))
    # 露天桌椅
    for (tx, ty, ts) in [(760, 880, 1.1), (1160, 895, 1.15), (960, 760, 0.68)]:
        r_ = 28 * ts
        svg.add(ellipse(tx, ty, r_ * 2.4, r_ * 0.8, fill=pal["shadow"], opacity=0.3))
        svg.add(ellipse(tx, ty - r_ * 0.55, r_, r_ * 0.46, fill=pal["timber"], stroke=pal["timber_dark"], sw=1.4))
        svg.add(rect(tx - 4, ty - r_ * 0.5, 8, r_ * 0.7, fill=pal["frame"]))
        for a in (-1, 1):
            cx_ = tx + a * r_ * 1.55
            svg.add(rect(cx_ - r_ * 0.4, ty - r_ * 1.05, r_ * 0.8, r_ * 0.72, fill=pal["frame"], opacity=0.95, rx=4))
            svg.add(rect(cx_ - r_ * 0.4, ty - r_ * 0.42, r_ * 0.8, r_ * 0.18, fill=pal["frame"], opacity=0.95, rx=3))
    # 吊牌
    svg.add(rect(560, 420, 104, 46, fill=pal["frame"], opacity=0.94, rx=3))
    svg.add(text(612, 449, " MARKET ", size=15, fill="#F4DFC2", weight="bold", anchor="middle", spacing=3))
    svg.add(rect(1260, 438, 104, 46, fill=pal["frame"], opacity=0.94, rx=3))
    svg.add(text(1312, 467, " 工坊 ", size=16, fill="#F4DFC2", weight="bold", anchor="middle", spacing=2))
    # 人群
    for (px_, py_, ph_, var) in [(280, 1020, 290, 1), (440, 960, 230, 0), (620, 900, 190, 1), (800, 810, 132, 0), (1110, 800, 130, 1),
                                 (1410, 990, 262, 0), (1560, 1035, 300, 1), (980, 730, 95, 0), (900, 670, 70, 2), (1040, 668, 70, 0), (1050, 1020, 280, 0)]:
        person_persp(svg, px_, py_, ph_, pal["line"] if var != 2 else pal["accent"], opacity=0.88, variant=var, bag=(var == 1 and px_ < 900))
    # 前景树与灯笼
    tree_fg(svg, 60, 1100, 520, pal, seed=111, opacity=0.85, flip=True)
    tree_fg(svg, 1870, 1100, 510, pal, seed=112, opacity=0.85)
    for lx in (300, 1620):
        svg.add(line(lx, 0, lx, 250, stroke=pal["frame"], sw=2.5))
        svg.add(circle(lx, 270, 34, fill=pal["glow"], opacity=0.3))
        svg.add(ellipse(lx, 270, 16, 22, fill=pal["accent"], opacity=0.95))
        svg.add(rect(lx - 9, 244, 18, 5, fill=pal["frame"]))


# ---------------------------------------------------------------------------
# 对外入口
# ---------------------------------------------------------------------------
SCENES = [
    ("01", "rendering_01_entrance", "主入口广场 · 人视", lambda d, a, p, s: scene_entrance(d, a, p, s), "入口广场 · 城市界面 · 公共客厅"),
    ("02", "rendering_02_courtyard", "中央庭院 · 人视", lambda d, a, p, s: scene_courtyard(d, a, p, s), "庭院 / 下沉花园 / 创意主街"),
    ("03", "rendering_03_signature", "滨水步道 / 空中露台 · 场景", lambda d, a, p, s: scene_signature(d, a, p, s), "滨水黄昏 / 云端露台 / 创意夜市"),
]


def draw_perspective(direction: dict, analysis: dict, pal: dict, scene_key: str, out_svg: Path) -> Path:
    direction = dict(direction)
    direction["_project_name"] = analysis["meta"]["project_name"]
    scene = next((s for s in SCENES if s[1] == scene_key), SCENES[0])
    svg = SVG(PW, PH)
    svg.add(rect(0, 0, PW, PH, fill=pal["paper"]))
    scene[3](direction, analysis, pal, svg)
    num, _, title, _, subtitle = scene
    arch = direction["archetype"]
    if scene_key == "rendering_02_courtyard":
        title = {"courtyard": "中央水院 · 人视", "staggered": "下沉花园 · 人视", "cluster": "创意主街 · 人视"}.get(arch, title)
        subtitle = {"courtyard": "四水归堂 · 檐下日常", "staggered": "双翼之间的共享客厅", "cluster": "街巷烟火 · 市集日常"}.get(arch, subtitle)
    elif scene_key == "rendering_03_signature":
        title = {"courtyard": "滨水步道 · 黄昏", "staggered": "云端露台 · 金色时刻", "cluster": "创意夜市 · 华灯初上"}.get(arch, title)
        subtitle = {"courtyard": "城市与水岸的柔软过渡", "staggered": "层层叠台 · 城市看台", "cluster": "可漫步、可停留的创意街区"}.get(arch, subtitle)
    dark = scene_key == "rendering_03_signature" and arch in ("courtyard", "cluster")
    caption(svg, num, title, subtitle, direction, pal, dark=dark)
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg
