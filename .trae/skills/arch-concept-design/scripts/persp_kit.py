"""人视效果图基础画法：透视网格、天空、远景、立面、地面、树、人、说明条。"""
from __future__ import annotations

from svg_kit import SVG, circle, ellipse, line, path, polygon, rect, text
import math
import random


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
