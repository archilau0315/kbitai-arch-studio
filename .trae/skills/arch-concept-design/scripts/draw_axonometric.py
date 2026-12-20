"""场地鸟瞰轴测图：两个视角，含周边道路、滨水、景观、阴影、立面开窗、屋顶与引线标注。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from common import fmt_int, fmt_pct
from draw_plan import block_rects, draw_context, scheme_spaces, short_context
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text

AXO_W, AXO_H = 1920, 1080


class Axo:
    def __init__(self, direction: dict, analysis: dict, pal: dict, view: str = "se"):
        self.d = direction
        self.a = analysis
        self.pal = pal
        self.view = view
        self.W = float(analysis["site"]["width_m"])
        self.H = float(analysis["site"]["depth_m"])
        self.c = math.cos(math.radians(30))
        self.sn = math.sin(math.radians(30))
        self.camx = 1.0 if view == "se" else -1.0
        self.camy = -1.0
        self.raw = {}
        self._fit()

    def _raw(self, x: float, y: float, z: float) -> tuple[float, float]:
        if self.view == "se":
            u = (x - y) * self.c
        else:
            u = (y - x) * self.c
        v = -(x + y) * self.sn - z * 1.05
        return u, v

    def _fit(self) -> None:
        W, H = self.W, self.H
        pts = []
        for x, y in [(-24, -14), (W + 14, -14), (W + 14, H + 14), (-24, H + 14)]:
            pts.append(self._raw(x, y, 0))
        for b in self.d["blocks"]:
            for xx, yy in [(b["x"], b["y"]), (b["x"] + b["w"], b["y"]), (b["x"] + b["w"], b["y"] + b["d"]), (b["x"], b["y"] + b["d"])]:
                pts.append(self._raw(xx, yy, b["height_m"]))
        us = [p[0] for p in pts]
        vs = [p[1] for p in pts]
        self.umin, self.umax, self.vmin, self.vmax = min(us), max(us), min(vs), max(vs)
        left, right, top, bottom = 70, AXO_W - 70, 178, AXO_H - 78
        self.scale = min((right - left) / (self.umax - self.umin), (bottom - top) / (self.vmax - self.vmin))
        self.cx = (left + right) / 2 - (self.umin + self.umax) / 2 * self.scale
        self.cy = (top + bottom) / 2 - (self.vmin + self.vmax) / 2 * self.scale

    def P(self, x: float, y: float, z: float = 0.0) -> tuple[float, float]:
        u, v = self._raw(x, y, z)
        return self.cx + u * self.scale, self.cy + v * self.scale

    def near(self, x: float, y: float) -> float:
        return x * self.camx + y * self.camy

    def _q(self, q: list[tuple[float, float]], u: float, v: float) -> tuple[float, float]:
        """双线性插值：q = [u0v0, u1v0, u1v1, u0v1]。"""
        p0, p1, p2, p3 = q
        ax, ay = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
        bx, by = p3[0] + (p2[0] - p3[0]) * u, p3[1] + (p2[1] - p3[1]) * u
        return ax + (bx - ax) * v, ay + (by - ay) * v

    def cell(self, q, u0, u1, v0, v1, fill, stroke=None, sw=0.4, opacity=None) -> str:
        pts = [self._q(q, u0, v0), self._q(q, u1, v0), self._q(q, u1, v1), self._q(q, u0, v1)]
        return polygon(pts, fill=fill, stroke=stroke, sw=sw, opacity=opacity)


def _ground_poly(svg: SVG, axo: Axo, pts_m: list[tuple[float, float]], fill: str, opacity: float = 1.0, stroke=None, sw=0.8, dash=None) -> None:
    pts = [axo.P(x, y, 0) for x, y in pts_m]
    svg.add(polygon(pts, fill=fill, stroke=stroke, sw=sw, opacity=opacity, dash=dash))


def _rect_m(x, y, w, d):
    return [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]


def draw_axonometric(direction: dict, analysis: dict, pal: dict, view: str, out_svg: Path) -> Path:
    axo = Axo(direction, analysis, pal, view)
    W, H = axo.W, axo.H
    env = direction["massing"]["envelope"]
    st = direction["stats"]
    arch = direction["archetype"]
    sp = scheme_spaces(direction, analysis)
    svg = SVG(AXO_W, AXO_H)

    # 背景
    bg = svg.linear([("0%", pal["paper"]), ("55%", pal["paper_alt"]), ("100%", pal["paper"])], x2="100%", y2="100%")
    svg.add(rect(0, 0, AXO_W, AXO_H, fill=bg))
    glow = svg.radial([("0%", pal["glow"], 0.42), ("55%", pal["glow"], 0.12), ("100%", pal["glow"], 0)])
    svg.add(circle(1580, 130, 340, fill=glow))
    # 淡淡的等高线装饰
    for i in range(5):
        ry = 70 + i * 34
        svg.add(f'<ellipse cx="{1560 - i*20}" cy="{120 + i*10}" rx="{260 + i*32}" ry="{ry}" fill="none" stroke="{pal["accent"]}" stroke-width="0.8" opacity="{0.08 - i*0.01:.2f}"/>')

    # 周边大地
    _ground_poly(svg, axo, _rect_m(-24, -14, W + 38, H + 28), pal["paper_alt"], opacity=0.55)
    # 水系（西侧）
    if analysis["site"].get("has_water"):
        xw0, xw1 = -24.0, -8.2
        wg = svg.linear([("0%", pal["water_light"]), ("55%", pal["water"]), ("100%", pal["water_dark"])], x2="100%", y2="100%")
        _ground_poly(svg, axo, _rect_m(xw0, -14, xw1 - xw0, H + 28), wg, opacity=0.96)
        for k in range(12):
            yy = -4 + k * 12.5
            x1 = -21 + (k % 3) * 2.5
            pts = [axo.P(x1, yy, 0), axo.P(x1 + 5, yy + 0.6, 0), axo.P(x1 + 8.5, yy, 0)]
            svg.add(polyline(pts, stroke=pal["paper"], sw=1.0, opacity=0.38))
        _ground_poly(svg, axo, _rect_m(xw1, -14, -1.0 - xw1, H + 28), pal["landscape_light"], opacity=0.92)
    else:
        _ground_poly(svg, axo, _rect_m(-17.0, -14, 16.0, H + 28), pal["landscape_light"], opacity=0.9)

    # 道路
    road_col = pal["road"]
    # 南侧主干道
    _ground_poly(svg, axo, _rect_m(-22, -11.0, W + 34, 8.6), road_col, opacity=0.95)
    _ground_poly(svg, axo, _rect_m(-22, -12.4, W + 34, 1.5), pal["paving"], opacity=0.95)
    _ground_poly(svg, axo, _rect_m(-22, -2.4, W + 34, 1.5), pal["paving"], opacity=0.95)
    for k in range(16):
        x = -16 + k * 14
        pts = [axo.P(x, -6.7, 0), axo.P(x + 7, -6.7, 0)]
        svg.add(polyline(pts, stroke=pal["paper"], sw=2.0, opacity=0.72))
    # 东侧次干道
    _ground_poly(svg, axo, _rect_m(W + 1.6, -11, 8.4, H + 20), road_col, opacity=0.95)
    _ground_poly(svg, axo, _rect_m(W + 0.3, -11, 1.3, H + 20), pal["paving"], opacity=0.9)
    _ground_poly(svg, axo, _rect_m(W + 10.0, -11, 1.3, H + 20), pal["paving"], opacity=0.9)
    for k in range(11):
        y = -8 + k * 14
        svg.add(polyline([axo.P(W + 5.8, y, 0), axo.P(W + 5.8, y + 7, 0)], stroke=pal["paper"], sw=1.8, opacity=0.68))
    # 北侧支路
    _ground_poly(svg, axo, _rect_m(-12, H + 1.8, W + 24, 6.6), road_col, opacity=0.88)

    # 人行道与场地内部
    _ground_poly(svg, axo, _rect_m(0, 0, W, H), pal["paving_light"], opacity=0.98)
    _ground_poly(svg, axo, _rect_m(0, 0, W, H), pal["landscape_light"], opacity=0.42)

    # 场地绿化与铺装（平铺投影）
    # 周边绿带
    _ground_poly(svg, axo, _rect_m(0.4, 0.2, 4.4, H - 0.4), pal["landscape_light"], opacity=0.88)
    _ground_poly(svg, axo, _rect_m(W - 5.0, 0, 5.0, H), pal["landscape_light"], opacity=0.7)
    _ground_poly(svg, axo, _rect_m(0, 0, W, 2.4), pal["landscape_light"], opacity=0.75)
    # 南入口前场
    pz0, pz1 = 2.4, max(env["y0"] - 2.0, 6.0)
    _ground_poly(svg, axo, _rect_m(env["x0"] - 4, pz0, (env["x1"] - env["x0"]) + 8, pz1 - pz0), pal["paving"], opacity=0.98)
    for k in range(int((env["x1"] - env["x0"] + 8) / 5.0) + 1):
        xx = env["x0"] - 4 + k * 5.0
        svg.add(polyline([axo.P(xx, pz0, 0), axo.P(xx, pz1, 0)], stroke=pal["paving_dark"], sw=0.7, opacity=0.5))
    for k in range(1, 3):
        yy = pz0 + (pz1 - pz0) * k / 3
        svg.add(polyline([axo.P(env["x0"] - 4, yy, 0), axo.P(env["x1"] + 4, yy, 0)], stroke=pal["paving_dark"], sw=0.7, opacity=0.4))

    water_rect = None
    if arch == "courtyard" and "court" in sp:
        c = sp["court"]
        _ground_poly(svg, axo, _rect_m(c["x"], c["y"], c["w"], c["d"]), pal["landscape_light"], opacity=0.96)
        _ground_poly(svg, axo, _rect_m(c["x"] + 2.2, c["y"] + 2.2, c["w"] - 4.4, c["d"] - 4.4), pal["landscape"], opacity=0.75)
        # 环路
        ring = _rect_m(c["x"] + 2.8, c["y"] + 2.8, c["w"] - 5.6, c["d"] - 5.6)
        svg.add(polyline([axo.P(x, y, 0) for x, y in ring + [ring[0]]], stroke=pal["paving"], sw=axo.scale * 2.0, opacity=0.85))
        w = sp.get("water")
        if w:
            water_rect = w
            wg2 = svg.linear([("0%", pal["water_light"]), ("55%", pal["water"]), ("100%", pal["water_dark"])], x2="100%", y2="100%")
            _ground_poly(svg, axo, _rect_m(w["x"] - 2.0, w["y"] - 2.0, w["w"] + 4.0, w["d"] + 4.0), pal["paving"], opacity=0.98)
            _ground_poly(svg, axo, _rect_m(w["x"], w["y"], w["w"], w["d"]), wg2, opacity=0.97, stroke=pal["water_dark"], sw=0.8)
            for k in range(4):
                yy = w["y"] + w["d"] * (0.22 + k * 0.18)
                svg.add(polyline([axo.P(w["x"] + w["w"] * 0.12, yy, 0), axo.P(w["x"] + w["w"] * 0.36, yy + 0.1, 0)], stroke=pal["paper"], sw=1.0, opacity=0.45))
            bx = w["x"] + w["w"] * 0.66
            _ground_poly(svg, axo, _rect_m(bx, w["y"] - 1.2, 3.0, w["d"] + 2.4), pal["timber"], opacity=0.96, stroke=pal["timber_dark"], sw=0.8)
        # 通往水岸的步道
        _ground_poly(svg, axo, _rect_m(-0.5, 9.3, env["x0"] + 0.6, 2.2), pal["paving"], opacity=0.9)
    elif arch == "staggered" and "court" in sp:
        c = sp["court"]
        _ground_poly(svg, axo, _rect_m(c["x"], c["y"], c["w"], c["d"]), pal["landscape"], opacity=0.9)
        for k in range(3):
            _ground_poly(svg, axo, _rect_m(c["x"] + 1.5 + k * 2.0, c["y"] + 1.5 + k * 2.0, c["w"] - 3 - k * 4.0, c["d"] - 3 - k * 4.0),
                         "none", stroke=pal["paving_light"], sw=1.2, dash=None)
        w = sp.get("water")
        if w:
            _ground_poly(svg, axo, _rect_m(w["x"], w["y"], w["w"], w["d"]), pal["water"], opacity=0.95, stroke=pal["paving"], sw=1.6)
        p = sp["main_entry"]
        _ground_poly(svg, axo, _rect_m(p[0] - 16, 4.0, 32, 3.2), pal["water"], opacity=0.92, stroke=pal["paving"], sw=1.4)
        _ground_poly(svg, axo, _rect_m(0.4, c["y"] + c["d"] * 0.46, env["x0"] - 0.4, 2.1), pal["paving"], opacity=0.88)
    elif arch == "cluster":
        lane = sp.get("main_lane", {})
        if lane:
            _ground_poly(svg, axo, _rect_m(lane["x"], lane["y"], lane["w"], lane["d"]), pal["paving"], opacity=0.97)
            for k in range(int(lane["d"] / 3.6)):
                yy = lane["y"] + k * 3.6
                svg.add(polyline([axo.P(lane["x"], yy, 0), axo.P(lane["x"] + lane["w"], yy, 0)], stroke=pal["paving_dark"], sw=0.6, opacity=0.45))
        for yy in sp.get("lanes_ew", []):
            _ground_poly(svg, axo, _rect_m(env["x0"], yy - 3.4, env["x1"] - env["x0"], 6.8), pal["paving"], opacity=0.95)
        if "main_entry" in sp:
            ex = sp["main_entry"][0]
            _ground_poly(svg, axo, _rect_m(ex - 10, 4.2, 20, 2.8), pal.get("corten", pal["accent"]), opacity=0.85)
        for (a_, b_, c_, d_) in [(env["x0"] + 3, env["y0"] + 25, 12, 10), (env["x1"] - 18, env["y0"] + 27, 12, 12), (env["x0"] + 15, env["y1"] - 17, 14, 9)]:
            _ground_poly(svg, axo, _rect_m(a_, b_, c_, d_), pal["landscape"], opacity=0.68)

    # 场地红线
    ring = _rect_m(0, 0, W, H)
    svg.add(polyline([axo.P(x, y, 0) for x, y in ring + [ring[0]]], stroke="#B54832", sw=2.2, dash="12 5 2 5", opacity=0.9))

    # 轴线箭头（公共活力轴）
    if arch == "courtyard" and "court" in sp:
        c = sp["court"]
        _axis_arrow(svg, axo, c["x"] + c["w"] * 0.5, 4.0, c["x"] + c["w"] * 0.5, c["y"] + c["d"] * 0.42, pal["accent"], 0.75)
    elif arch == "staggered" and "court" in sp:
        c = sp["court"]
        p = sp["main_entry"]
        _axis_arrow(svg, axo, p[0], 4.0, p[0], c["y"] + c["d"] * 0.45, pal["accent"], 0.75)
    elif arch == "cluster" and sp.get("main_lane"):
        lane = sp["main_lane"]
        _axis_arrow(svg, axo, lane["x"] + 4.0, 6.0, lane["x"] + 4.0, lane["y"] + lane["d"] * 0.72, pal["accent"], 0.7)

    # 收集可移动对象：建筑、树、人、车
    objects: list[dict] = []
    # 建筑阴影统一先画在地面（按近到远或远到近均可）
    for b in direction["blocks"]:
        h = b["height_m"]
        sx_, sy_ = 0.30 * h + 1.0, 0.36 * h + 1.0
        if axo.view == "sw":
            sx_, sy_ = 0.30 * h + 1.0, 0.36 * h + 1.0
        # 入口方向决定影子朝东北
        sh_pts = []
        for xx, yy in [(b["x"], b["y"]), (b["x"] + b["w"], b["y"]), (b["x"] + b["w"], b["y"] + b["d"]), (b["x"], b["y"] + b["d"])]:
            sh_pts.append(axo.P(xx, yy, 0))
        off = (axo.P(sx_, sy_, 0)[0] - axo.P(0, 0, 0)[0], axo.P(sx_, sy_, 0)[1] - axo.P(0, 0, 0)[1])
        svg.add(polygon([(p[0] + off[0], p[1] + off[1]) for p in sh_pts], fill=pal["shadow"], opacity=0.15))

    # 道路上的车（3D 小盒子，轴测里简化为扁平斜四边形 + 顶面）
    def _car_obj(x, y, horizontal: bool, color: str):
        objects.append({"type": "car", "x": x, "y": y, "horizontal": horizontal, "color": color, "near": axo.near(x, y)})

    for k in range(5):
        cx_ = 22 + k * 34 + (k % 2) * 8
        _car_obj(cx_, -8.3 if k % 2 else -4.6, True, pal["paper"] if k % 2 else pal["muted"])
    for k in range(3):
        _car_obj(W + 4.4 if k % 2 else W + 7.2, 24 + k * 32, False, pal["paper"])

    # 树：场地内 + 周边
    rnd = random.Random(2026 + sum(ord(c) for c in direction["name"]))
    excl = block_rects(direction["blocks"], pad=2.8)
    hard = []
    if water_rect:
        hard.append((water_rect["x"] - 2, water_rect["y"] - 2, water_rect["x"] + water_rect["w"] + 2, water_rect["y"] + water_rect["d"] + 2))
    if sp.get("main_lane"):
        l = sp["main_lane"]
        hard.append((l["x"], l["y"], l["x"] + l["w"], l["y"] + l["d"]))
    in_r = lambda x, y, rs: any(a <= x <= c and b <= y <= d for a, b, c, d in rs)

    def add_tree(x, y, size=1.0, palette_shift=0):
        objects.append({"type": "tree", "x": x, "y": y, "size": size, "shift": palette_shift, "near": axo.near(x, y) - 0.5})

    # 前场树阵
    n = max(3, int((env["x1"] - env["x0"]) / 15))
    for i in range(n):
        tx = env["x0"] + 3 + (env["x1"] - env["x0"] - 6) * i / max(1, n - 1)
        add_tree(tx, 5.3 + rnd.uniform(-0.5, 0.5), rnd.uniform(0.85, 1.05))
    # 场地内部
    yy = env["y0"] + 2
    while yy < env["y1"] + 2:
        xx = env["x0"] + 1.5
        while xx < env["x1"] - 1:
            jx, jy = xx + rnd.uniform(-1.8, 1.8), yy + rnd.uniform(-1.8, 1.8)
            if not in_r(jx, jy, excl) and not in_r(jx, jy, hard) and rnd.random() < 0.56:
                add_tree(jx, jy, rnd.uniform(0.8, 1.25))
            xx += 8.4
        yy += 8.4
    # 屋顶小树（仅有绿化/露台）
    for b in direction["blocks"]:
        if b.get("roof") in ("green", "terrace") and b["footprint_sqm"] > 500:
            for k in range(2):
                tx = b["x"] + b["w"] * (0.28 + 0.38 * k)
                ty = b["y"] + b["d"] * (0.32 if k == 0 else 0.68)
                objects.append({"type": "roof_tree", "x": tx, "y": ty, "z": b["height_m"], "size": 0.62, "shift": 1,
                                "near": axo.near(b["x"] + b["w"] / 2, b["y"] + b["d"] / 2) + 0.4})
    # 滨水绿带
    tx_w = -4.8
    for i in range(int((H + 6) / 9)):
        add_tree(tx_w + rnd.uniform(-0.8, 0.8), 3 + i * 9 + rnd.uniform(-1, 1), rnd.uniform(0.95, 1.25))
    if analysis["site"].get("has_water"):
        for i in range(int((H + 6) / 15)):
            add_tree(-13.5 + rnd.uniform(-1, 1), 4 + i * 15, rnd.uniform(0.7, 0.95))
    # 北侧与东侧行道树
    for i in range(int(W / 16)):
        add_tree(6 + i * 16 + rnd.uniform(-1, 1), H + 1.0, rnd.uniform(0.63, 0.8))
    for i in range(int(H / 16)):
        add_tree(W - 3.0, 8 + i * 16, rnd.uniform(0.63, 0.8))

    # 人（前场与庭院）
    p_centers = [sp.get("main_entry", (W * 0.5, env["y0"]))]
    if "court" in sp:
        c = sp["court"]
        p_centers.append((c["x"] + c["w"] * 0.3, c["y"] + c["d"] * 0.4))
    for i in range(12):
        bx, by = rnd.choice(p_centers)
        px_, py_ = bx + rnd.uniform(-18, 18), by + rnd.uniform(-7, 7)
        if in_r(px_, py_, excl):
            px_, py_ = sp.get("main_entry", (W * 0.5, 12))[0] + rnd.uniform(-14, 14), px_ * 0 + 7.2 + rnd.uniform(-1.5, 1.5)
        objects.append({"type": "person", "x": px_, "y": py_, "near": axo.near(px_, py_) - 0.2, "color": pal["line"] if i % 3 else pal["accent"]})

    for b in direction["blocks"]:
        objects.append({"type": "building", "b": b, "near": axo.near(b["x"] + b["w"] / 2, b["y"] + b["d"] / 2)})

    objects.sort(key=lambda o: o["near"])

    # 绘制对象
    for o in objects:
        if o["type"] == "building":
            _draw_axo_building(svg, axo, o["b"], pal, arch)
        elif o["type"] in ("tree", "roof_tree"):
            _draw_axo_tree(svg, axo, o, pal)
        elif o["type"] == "person":
            _draw_axo_person(svg, axo, o, pal)
        elif o["type"] == "car":
            _draw_axo_car(svg, axo, o, pal)

    # 周边建筑剪影（很淡，放在最远背景，不参与遮挡；在对象后补一层地面旁的淡影）
    # 注释标签
    _axo_header(svg, axo, direction, analysis, pal, view)
    _axo_labels(svg, axo, direction, analysis, pal, sp, view)
    _axo_footer(svg, axo, direction, analysis, pal, view)

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


def _axis_arrow(svg: SVG, axo: Axo, x1, y1, x2, y2, color, opacity=0.7):
    p1, p2 = axo.P(x1, y1, 0), axo.P(x2, y2, 0)
    svg.add(line(p1[0], p1[1], p2[0], p2[1], stroke=color, sw=2.6, opacity=opacity, dash="9 6", cap="round"))
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    head = 11
    pts = [(p2[0], p2[1]), (p2[0] - head * math.cos(ang - 0.45), p2[1] - head * math.sin(ang - 0.45)),
           (p2[0] - head * math.cos(ang + 0.45), p2[1] - head * math.sin(ang + 0.45))]
    svg.add(polygon(pts, fill=color, opacity=opacity + 0.12))


def _draw_axo_building(svg: SVG, axo: Axo, b: dict, pal: dict, arch: str) -> None:
    x0, y0, x1, y1 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["d"]
    h = b["height_m"]
    floors = int(b["floors"])
    ground_h, upper_h, parapet = 4.5, 4.2, 0.9
    # 面定义
    south_q = [axo.P(x0, y0, 0), axo.P(x1, y0, 0), axo.P(x1, y0, h), axo.P(x0, y0, h)]
    if axo.view == "se":
        side_q = [axo.P(x1, y0, 0), axo.P(x1, y1, 0), axo.P(x1, y1, h), axo.P(x1, y0, h)]
        side_len = b["d"]
    else:
        side_q = [axo.P(x0, y0, 0), axo.P(x0, y1, 0), axo.P(x0, y1, h), axo.P(x0, y0, h)]
        side_len = b["d"]
    roof_pts = [axo.P(x0, y0, h), axo.P(x1, y0, h), axo.P(x1, y1, h), axo.P(x0, y1, h)]

    # 可见的两个立面
    for q, face_w, is_side in ((south_q, b["w"], False), (side_q, side_len, True)):
        _draw_face(svg, axo, q, face_w, h, floors, b, pal, arch, is_side)

    # 屋面
    svg.add(polygon(roof_pts, fill=pal["roof"], stroke=pal["ink"], sw=1.1))
    # 屋顶详细：内缩四边形
    inset = 1.6
    in_pts = [axo.P(x0 + inset, y0 + inset, h), axo.P(x1 - inset, y0 + inset, h), axo.P(x1 - inset, y1 - inset, h), axo.P(x0 + inset, y1 - inset, h)]
    style = b.get("roof", "green")
    if style in ("green", "terrace"):
        col = pal["roof_green"] if style == "green" else pal["timber"]
        svg.add(polygon(in_pts, fill=col, stroke=pal["roof"], sw=0.8, opacity=0.92))
        # 纹理
        n_lines = 3 if min(b["w"], b["d"]) > 18 else 2
        for k in range(1, n_lines):
            f = k / n_lines
            pa = axo.P(x0 + inset + (b["w"] - 2 * inset) * f, y0 + inset, h)
            pb = axo.P(x0 + inset + (b["w"] - 2 * inset) * f, y1 - inset, h)
            svg.add(line(pa[0], pa[1], pb[0], pb[1], stroke=pal["paper"], sw=0.7, opacity=0.35))
        # 天窗/木平台小方块
        if style == "terrace":
            sx0, sy0 = x0 + b["w"] * 0.3, y0 + b["d"] * 0.28
            pts = [axo.P(sx0, sy0, h), axo.P(sx0 + min(7, b["w"] * 0.22), sy0, h), axo.P(sx0 + min(7, b["w"] * 0.22), sy0 + min(4, b["d"] * 0.18), h), axo.P(sx0, sy0 + min(4, b["d"] * 0.18), h)]
            svg.add(polygon(pts, fill=pal["paper"], opacity=0.7, stroke=pal["timber_dark"], sw=0.6))
        # 绿化小点
        if style == "green":
            rnd = random.Random(sum(ord(c) for c in b["id"]))
            for k in range(4):
                px_, py_ = x0 + inset + rnd.random() * max(1, b["w"] - 2 * inset), y0 + inset + rnd.random() * max(1, b["d"] - 2 * inset)
                cx_, cy_ = axo.P(px_, py_, h)
                svg.add(ellipse(cx_, cy_, axo.scale * 1.4, axo.scale * 1.0, fill=pal["landscape_dark"], opacity=0.8))
    elif style == "solar":
        for k in range(max(1, int(b["w"] / 9))):
            for j in range(max(1, int(b["d"] / 7))):
                px_ = x0 + 2.5 + k * 8.6
                py_ = y0 + 2.2 + j * 6.4
                if px_ + 6 > x1 - 1.5 or py_ + 3.6 > y1 - 1.5:
                    continue
                if (k + j) % 4 == 3:
                    continue
                pts = [axo.P(px_, py_, h), axo.P(px_ + 6.2, py_, h), axo.P(px_ + 6.2, py_ + 3.8, h), axo.P(px_, py_ + 3.8, h)]
                svg.add(polygon(pts, fill=pal["glass_dark"], stroke=pal["paper"], sw=0.35, opacity=0.86))
    # 女儿墙描边
    svg.add(polyline(roof_pts + [roof_pts[0]], stroke=pal["ink"], sw=1.2, opacity=0.85))
    # 屋顶设备箱（藏在女儿墙内）
    if h > 12 and style != "green":
        ex, ey = x0 + b["w"] * 0.72, y0 + b["d"] * 0.6
        _small_box(svg, axo, ex, ey, 3.2, 2.4, 0.9, h, pal["roof"], pal["ink"])


def _small_box(svg: SVG, axo: Axo, x, y, w, d, bh, z0, col, stroke, opacity=1.0) -> None:
    p000, p100, p110, p010 = axo.P(x, y, z0), axo.P(x + w, y, z0), axo.P(x + w, y + d, z0), axo.P(x, y + d, z0)
    p001, p101, p111, p011 = axo.P(x, y, z0 + bh), axo.P(x + w, y, z0 + bh), axo.P(x + w, y + d, z0 + bh), axo.P(x, y + d, z0 + bh)
    svg.add(polygon([p010, p110, p111, p011], fill=col, stroke=stroke, sw=0.5, opacity=opacity))
    if axo.view == "se":
        svg.add(polygon([p100, p110, p111, p101], fill=col, stroke=stroke, sw=0.5, opacity=opacity))
    else:
        svg.add(polygon([p000, p010, p011, p001], fill=col, stroke=stroke, sw=0.5, opacity=opacity))
    svg.add(polygon([p001, p101, p111, p011], fill=col, stroke=stroke, sw=0.6, opacity=opacity))
    svg.add(polygon([p000, p100, p101, p001], fill=col, stroke=stroke, sw=0.5, opacity=opacity))


def _draw_face(svg: SVG, axo: Axo, q, face_w: float, h: float, floors: int, b: dict, pal: dict, arch: str, is_side: bool) -> None:
    ground_h, upper_h, parapet = 4.5, 4.2, 0.9
    # 面底色
    if arch == "courtyard":
        base = pal["facade_side"] if is_side else pal["facade"]
    elif arch == "staggered":
        base = pal["facade_side"] if is_side else pal["facade"]
    else:
        base = pal["facade_side"] if is_side else pal["facade"]
    svg.add(polygon(q, fill=base, stroke=pal["ink"], sw=0.9))
    # 纵向渐变（底部略暗，增加体量感）
    grad = svg.linear([("0%", pal["paper"], 0.10), ("55%", pal["shadow"], 0.0), ("100%", pal["shadow"], 0.16)])
    svg.add(polygon(q, fill=grad))
    glass_grad = svg.linear([("0%", pal["glass_light"]), ("50%", pal["glass"]), ("100%", pal["glass_dark"])], x2="100%", y2="100%")
    bay_m = 3.8 if arch != "cluster" else 4.2
    nb = max(1, int(round(face_w / bay_m)))
    # 逐层
    for fl in range(floors):
        z0 = 0 if fl == 0 else ground_h + (fl - 1) * upper_h
        fh = ground_h if fl == 0 else upper_h
        v0, v1 = z0 / h, (z0 + fh) / h
        if arch == "courtyard":
            wv0 = v0 + fh / h * 0.28
            wv1 = v0 + fh / h * (0.80 if fl == 0 else 0.72)
            for k in range(nb):
                u0, u1 = (k + 0.16) / nb, (k + 0.84) / nb
                svg.add(axo.cell(q, u0, u1, wv0, wv1, glass_grad, stroke=pal["frame"], sw=0.55))
                # 窗中梃
                svg.add(axo.cell(q, (u0 + u1) / 2 - 0.004, (u0 + u1) / 2 + 0.004, wv0, wv1, pal["frame"], opacity=0.75))
                if fl > 0:
                    # 木格栅（两根）
                    for fu in (0.33, 0.67):
                        uu = u0 + (u1 - u0) * fu
                        svg.add(axo.cell(q, uu - 0.011, uu + 0.011, wv0 - 0.02, wv1 + 0.025, pal["timber"], opacity=0.9))
            # 楼层线
            if fl > 0:
                svg.add(axo.cell(q, 0, 1, max(0, v0 - 0.006), v0 + 0.008, pal["ink"], opacity=0.35))
        elif arch == "staggered":
            wv0 = v0 + fh / h * (0.20 if fl == 0 else 0.25)
            wv1 = v0 + fh / h * (0.76 if fl == 0 else 0.72)
            # 连续横向玻璃带
            svg.add(axo.cell(q, 0.025, 0.975, wv0, wv1, glass_grad, stroke=pal["frame"], sw=0.6))
            for k in range(1, nb):
                uu = 0.025 + 0.95 * k / nb
                svg.add(axo.cell(q, uu - 0.0035, uu + 0.0035, wv0, wv1, pal["frame"], opacity=0.8))
            # 横向金属遮阳带
            svg.add(axo.cell(q, 0, 1, wv1, wv1 + 0.016, pal["frame"], opacity=0.82))
            svg.add(axo.cell(q, 0, 1, wv0 - 0.018, wv0, pal["frame"], opacity=0.72))
            # 部分竖向百叶
            if fl > 0:
                for k in range(0, nb, 2):
                    for j in range(3):
                        uu = (k + 0.25 + j * 0.18) / nb
                        svg.add(axo.cell(q, uu - 0.004, uu + 0.004, wv0, wv1, pal["frame"], opacity=0.55))
        else:
            wv0 = v0 + fh / h * (0.12 if fl == 0 else 0.23)
            wv1 = v0 + fh / h * (0.82 if fl == 0 else 0.76)
            for k in range(nb):
                if fl > 0 and (k + fl + (1 if is_side else 0)) % 5 == 3:
                    continue
                u0, u1 = (k + 0.10) / nb, (k + 0.90) / nb
                svg.add(axo.cell(q, u0, u1, wv0, wv1, glass_grad, stroke=pal["frame"], sw=1.2))
                midu = (u0 + u1) / 2
                svg.add(axo.cell(q, midu - 0.004, midu + 0.004, wv0, wv1, pal["frame"], opacity=0.8))
                midv = (wv0 + wv1) / 2
                svg.add(axo.cell(q, u0, u1, midv - 0.008, midv + 0.008, pal["frame"], opacity=0.65))
            # 层间钢带
            svg.add(axo.cell(q, 0, 1, max(0, v0 - 0.007), v0 + 0.012, pal["frame"], opacity=0.62))
        # 窗间墙边线
        svg.add(axo.cell(q, 0, 0.012, v0, v1, pal["ink"], opacity=0.22))
        svg.add(axo.cell(q, 0.988, 1, v0, v1, pal["ink"], opacity=0.22))

    # 砖纹（cluster）
    if arch == "cluster":
        n_course = max(4, int(face_w / 6))
        for k in range(n_course):
            vv = k / n_course
            svg.add(axo.cell(q, 0.01, 0.99, vv - 0.002, vv + 0.002, pal["facade_side"], opacity=0.35))
        # 入口雨棚（南立面底层）
        if not is_side and b["id"] in ("1", "2", "3"):
            svg.add(axo.cell(q, 0.12, 0.88, ground_h / h - 0.03, ground_h / h + 0.01, pal.get("corten", pal["accent"]), opacity=0.95))
    if arch == "staggered":
        # 端部木色格栅
        if not is_side:
            svg.add(axo.cell(q, 0.0, 0.05, 0.04, 0.97, pal["timber"], opacity=0.72))
            svg.add(axo.cell(q, 0.95, 1.0, 0.04, 0.97, pal["timber"], opacity=0.72))
        # 底层入口
        if not is_side and b["id"] == "P":
            svg.add(axo.cell(q, 0.33, 0.67, 0.015, 0.16, glass_grad, stroke=pal["frame"], sw=0.9))
            svg.add(axo.cell(q, 0.31, 0.69, 0.165, 0.19, pal["frame"], opacity=0.9))
    if arch == "courtyard":
        # 底部基座
        svg.add(axo.cell(q, 0, 1, 0, 0.75 / h, pal["facade_side"], opacity=0.7))
        # 入口雨棚
        if not is_side and b["id"] in ("S", "W", "E", "N"):
            svg.add(axo.cell(q, 0.40, 0.60, 0.0, ground_h / h * 0.74, glass_grad, stroke=pal["frame"], sw=0.8, opacity=0.85))
            svg.add(axo.cell(q, 0.37, 0.63, ground_h / h * 0.78, ground_h / h * 0.84, pal["timber_dark"], opacity=0.95))

    # 女儿墙与屋顶边带
    svg.add(axo.cell(q, 0, 1, (h - parapet) / h, 1, pal["roof"] if arch != "cluster" else pal["frame"], opacity=0.93))
    svg.add(axo.cell(q, 0, 1, (h - parapet) / h - 0.008, (h - parapet) / h + 0.014, pal["ink"], opacity=0.35))
    # 底部地面阴影接触线
    svg.add(axo.cell(q, 0, 1, 0, 0.015, pal["shadow"], opacity=0.3))


def _draw_axo_tree(svg: SVG, axo: Axo, o: dict, pal: dict) -> None:
    x, y, size = o["x"], o["y"], o.get("size", 1.0)
    z = o.get("z", 0.0)
    px_, py_ = axo.P(x, y, z)
    s = axo.scale
    if z <= 0:
        # 地面阴影
        svg.add(ellipse(px_ + s * 2.2, py_ + s * 0.6, s * 3.4 * size, s * 1.7 * size, fill=pal["shadow"], opacity=0.16))
    # 树干
    top = axo.P(x, y, z + 2.4 * size)
    svg.add(line(px_, py_, top[0], top[1], stroke=pal["timber_dark"], sw=max(1.2, 0.42 * s * size), opacity=0.9))
    # 树冠（层叠椭圆）
    cx_, cy_ = axo.P(x, y, z + 4.6 * size)
    rx, ry = 3.6 * s * size, 3.1 * s * size
    col_d = pal["landscape_dark"]
    col_m = pal["landscape"]
    col_l = pal["landscape_light"]
    if o.get("shift") == 1:
        col_d, col_m, col_l = pal["roof_green"], pal["landscape"], pal["landscape_light"]
    svg.add(ellipse(cx_, cy_ + ry * 0.28, rx, ry * 0.92, fill=col_d, opacity=0.96))
    svg.add(ellipse(cx_ - rx * 0.22, cy_ + ry * 0.05, rx * 0.78, ry * 0.78, fill=col_m, opacity=0.96))
    svg.add(ellipse(cx_ - rx * 0.38, cy_ - ry * 0.25, rx * 0.46, ry * 0.46, fill=col_l, opacity=0.9))
    svg.add(ellipse(cx_ + rx * 0.3, cy_ + ry * 0.3, rx * 0.4, ry * 0.38, fill=col_d, opacity=0.7))


def _draw_axo_person(svg: SVG, axo: Axo, o: dict, pal: dict) -> None:
    x, y = o["x"], o["y"]
    px_, py_ = axo.P(x, y, 0)
    s = axo.scale
    hpx = 1.72 * s * 1.05
    svg.add(ellipse(px_ + 2, py_ + 1, hpx * 0.22, hpx * 0.08, fill=pal["shadow"], opacity=0.2))
    col = o.get("color", pal["line"])
    svg.add(circle(px_, py_ - hpx * 0.9, hpx * 0.09, fill=col, opacity=0.85))
    svg.add(line(px_, py_ - hpx * 0.78, px_, py_ - hpx * 0.35, stroke=col, sw=max(2.0, hpx * 0.16), opacity=0.85, cap="round"))
    svg.add(line(px_, py_ - hpx * 0.38, px_ - hpx * 0.11, py_, stroke=col, sw=max(1.6, hpx * 0.09), opacity=0.85, cap="round"))
    svg.add(line(px_, py_ - hpx * 0.38, px_ + hpx * 0.11, py_, stroke=col, sw=max(1.6, hpx * 0.09), opacity=0.85, cap="round"))


def _draw_axo_car(svg: SVG, axo: Axo, o: dict, pal: dict) -> None:
    x, y = o["x"], o["y"]
    horizontal = o.get("horizontal", True)
    L, Wd, Hc = (4.5, 1.85, 1.45) if horizontal else (1.85, 4.5, 1.45)
    col = o.get("color", pal["paper"])
    x0, y0 = x - L / 2, y - Wd / 2
    _small_box(svg, axo, x0, y0, L, Wd, Hc * 0.58, 0, col, pal["muted"], opacity=0.92)
    _small_box(svg, axo, x0 + L * 0.22, y0 + Wd * 0.12, L * 0.5, Wd * 0.76, Hc * 0.46, Hc * 0.58, pal["glass_dark"], pal["muted"], opacity=0.82)


def _axo_header(svg: SVG, axo: Axo, direction: dict, analysis: dict, pal: dict, view: str) -> None:
    view_cn = "东南视角" if view == "se" else "西南视角"
    svg.add(rect(70, 46, 5, 36, fill=pal["accent"]))
    svg.add(text(88, 58, f"{analysis['meta']['project_name']} · 概念方案设计", size=13, fill=pal["muted"], spacing=1.4))
    svg.add(text(88, 108, "场地鸟瞰", size=44, fill=pal["ink"], weight="bold", spacing=3))
    svg.add(text(88 + 214, 108, view_cn, size=24, fill=pal["accent"], weight="bold", spacing=2))
    svg.add(text(88, 138, f"{direction['id']} · {direction['name']} ｜ {direction.get('tagline', '')} ｜ 轴测示意", size=14, fill=pal["muted"], spacing=1.2))
    # 指北针（按轴测投影方向）
    nx_, ny_ = axo._raw(0, 1, 0)
    angle = math.degrees(math.atan2(nx_, -ny_))  # 相对屏幕上方
    cx_, cy_ = 1790, 96
    svg.add(circle(cx_, cy_, 34, fill=pal["paper"], opacity=0.9))
    svg.add(circle(cx_, cy_, 34, fill="none", stroke=pal["ink"], sw=1.0, opacity=0.55))
    svg.add(f'<g transform="rotate({angle:.1f} {cx_} {cy_})">')
    svg.add(polygon([(cx_, cy_ - 24), (cx_ - 8, cy_ + 9), (cx_, cy_ + 3), (cx_ + 8, cy_ + 9)], fill=pal["ink"]))
    svg.add(polygon([(cx_, cy_ - 24), (cx_, cy_ + 3), (cx_ + 8, cy_ + 9)], fill=pal["accent"]))
    svg.add("</g>")
    svg.add(text(cx_, cy_ + 54, "N", size=15, fill=pal["ink"], weight="bold", anchor="middle"))
    svg.add(text(1730, 164, f"鸟瞰高度约 120m · 比例示意", size=11.5, fill=pal["muted"], anchor="end"))


def _axo_footer(svg: SVG, axo: Axo, direction: dict, analysis: dict, pal: dict, view: str) -> None:
    st = direction["stats"]
    y = AXO_H - 58
    svg.add(line(70, y - 20, AXO_W - 70, y - 20, stroke=pal["ink"], sw=0.7, opacity=0.25))
    # 色板/图例
    items = [("建筑体量", pal["facade"]), ("玻璃", pal["glass"]), ("屋顶绿化", pal["roof_green"]), ("水景", pal["water"]), ("铺装", pal["paving"]), ("绿地", pal["landscape"])]
    x = 72
    for label, col in items:
        svg.add(rect(x, y - 11, 20, 13, fill=col, stroke=pal["ink"], sw=0.7, rx=1))
        svg.add(text(x + 27, y + 0.5, label, size=12, fill=pal["ink"]))
        x += 34 + len(label) * 13.5
    svg.add(text(AXO_W - 70, y + 0.5, f"计容 {fmt_int(st['gfa_above_sqm'])}㎡ ｜ FAR {st['far_actual']:.2f} ｜ 密度 {fmt_pct(st['coverage_ratio'])} ｜ 最高 {st['max_height_m']:.1f}m ｜ 概念示意 · 非实景表现", size=12, fill=pal["muted"], anchor="end"))


def _axo_labels(svg: SVG, axo: Axo, direction: dict, analysis: dict, pal: dict, sp: dict, view: str) -> None:
    W, H = axo.W, axo.H
    env = direction["massing"]["envelope"]
    arch = direction["archetype"]
    labels = []

    def add_label(text_, ax, ay, az, tx, ty, color=None, anchor="start", sub=None):
        labels.append({"text": text_, "anchor": axo.P(ax, ay, az), "pos": (tx, ty), "color": color or pal["ink"], "anchor_side": anchor, "sub": sub})

    # 主要体块标注（最多 4 个：最高、公共、特色、临水）
    blocks = direction["blocks"]
    top = max(blocks, key=lambda b: b["floors"])
    add_label(f"{top['name']} · {top['floors']}F", top["x"] + top["w"] * 0.5, top["y"] + top["d"] * 0.55, top["height_m"],
              1240 if view == "se" else 250, 230, pal["ink"], "start", f"高 {top['height_m']:.1f}m")
    if arch == "courtyard":
        s = [b for b in blocks if b["id"] == "S"][0]
        add_label(f"{s['name']} · 南侧城市客厅", s["x"] + s["w"] * 0.35, s["y"] + s["d"] * 0.4, s["height_m"],
                  190, 880, pal["accent"], "start", "主入口 / 檐下灰空间")
        c = sp.get("court", {})
        if c:
            add_label("中央水院", c["x"] + c["w"] * 0.35, c["y"] + c["d"] * 0.55, 0,
                      770, 470, pal["accent2"], "start", "约 90m × 50m 内聚庭院")
    elif arch == "staggered":
        p = [b for b in blocks if b["id"] == "P"][0]
        add_label(f"{p['name']} · 公共基座", p["x"] + p["w"] * 0.42, p["y"] + p["d"] * 0.45, p["height_m"],
                  180, 870, pal["accent"], "start", "主入口 / 下沉花园")
        c = sp.get("court", {})
        if c:
            add_label("中央下沉花园", c["x"] + c["w"] * 0.4, c["y"] + c["d"] * 0.55, 0,
                      735, 500, pal["accent2"], "start", "连接南北双翼的共享客厅")
    else:
        lane = sp.get("main_lane", {})
        if lane:
            add_label("创意主街", lane["x"] + lane["w"] * 0.5, lane["y"] + lane["d"] * 0.36, 0,
                      1580 if view == "se" else 180, 840, pal["accent"], "end" if view == "se" else "start", "步行街巷 / 市集 / 外摆")
        c3 = [b for b in blocks if b["id"] == "2"][0]
        add_label(f"{c3['name']} · {c3['floors']}F", c3["x"] + c3["w"] * 0.4, c3["y"] + c3["d"] * 0.4, c3["height_m"],
                  160, 880, pal["accent"], "start", "南入口广场")
    # 景观资源
    if analysis["site"].get("has_water"):
        add_label("滨江绿带 / 河道", -12, H * 0.6, 0, 95, 620, pal["accent2"], "start", "滨水步道与生态驳岸")
    # 主入口
    mx, my = sp.get("main_entry", (W * 0.5, env["y0"]))
    ex, ey = axo.P(mx, 4.5, 0)
    svg.add(line(ex, ey, ex - 6, ey - 30, stroke=pal["accent"], sw=1.6))
    svg.add(circle(ex, ey, 4.5, fill=pal["accent"], stroke=pal["paper"], sw=1.4))
    svg.add(rect(ex - 46, ey - 52, 92, 24, fill=pal["accent"], rx=12))
    svg.add(text(ex, ey - 36, "主入口", size=13, fill=pal["paper"], weight="bold", anchor="middle", spacing=2))

    for lab in labels:
        ax_, ay_ = lab["anchor"]
        tx_, ty_ = lab["pos"]
        anchor_side = lab["anchor_side"]
        col = lab["color"]
        fs = 15.5
        title = lab["text"]
        sub = lab.get("sub") or ""
        tw = max(sum(1.0 if ord(c) > 255 else 0.58 for c in title) * fs, sum(1.0 if ord(c) > 255 else 0.58 for c in sub) * 11.5) + 28
        th = 48 if sub else 34
        bx = tx_ if anchor_side == "start" else tx_ - tw
        # 引线连接
        lx = bx + (0 if anchor_side == "start" else tw)
        ly = ty_ - 12
        midx = lx + (-24 if anchor_side == "start" else 24)
        svg.add(polyline([(ax_, ay_), (midx, ly), (lx, ly)], stroke=col, sw=1.1, opacity=0.75, dash="4 3"))
        svg.add(circle(ax_, ay_, 4.0, fill=col, stroke=pal["paper"], sw=1.4))
        svg.add(rect(bx, ty_ - 28, tw, th, fill=pal["paper"], opacity=0.94, stroke=col, sw=0.9, rx=5))
        svg.add(rect(bx, ty_ - 28, 5, th, fill=col, rx=2))
        svg.add(text(bx + 16, ty_ - 8, title, size=fs, fill=pal["ink"], weight="bold"))
        if sub:
            svg.add(text(bx + 16, ty_ + 11, sub, size=11.5, fill=pal["muted"]))
