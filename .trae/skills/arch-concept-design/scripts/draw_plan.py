"""各层平面图、地下车库平面图、屋顶平面图，以及场地/景观配景的公共绘制函数。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from common import fmt_int, fmt_num, fmt_pct
from draw_common import (
    KIND_STYLE, car_top, dim_h, dim_v, kv_table, legend, new_sheet, north_arrow, scale_bar,
    sidebar_heading, tree_elev, tree_top,
)
from massing import union_outline
from programs import role_labels, role_rooms
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text, wrap_text


# ---------------------------------------------------------------------------
# 坐标映射
# ---------------------------------------------------------------------------
class PlanMap:
    def __init__(self, layout: dict, analysis: dict, context: bool = True, zoom: float = 1.0):
        self.analysis = analysis
        self.site = analysis["site"]
        self.W, self.H = float(self.site["width_m"]), float(self.site["depth_m"])
        has_water = bool(self.site.get("has_water"))
        if context:
            self.xmin = -20.0 if has_water else -14.0
            self.xmax = self.W + 12.0
            self.ymin = -12.0
            self.ymax = self.H + 11.5
        else:
            self.xmin, self.xmax, self.ymin, self.ymax = -2.0, self.W + 2.0, -2.0, self.H + 2.0
        dx, dy, dw, dh = layout["draw"]
        inset = 10
        raw_w, raw_h = self.xmax - self.xmin, self.ymax - self.ymin
        self.s = min((dw - inset * 2) / raw_w, (dh - inset * 2) / raw_h) * zoom
        tw, th = raw_w * self.s, raw_h * self.s
        self.ox = dx + (dw - tw) / 2 - self.xmin * self.s
        self.oy = dy + (dh - th) / 2 + self.ymax * self.s
        self.layout = layout

    def X(self, x: float) -> float:
        return self.ox + x * self.s

    def Y(self, y: float) -> float:
        return self.oy - y * self.s

    def P(self, x: float, y: float) -> tuple[float, float]:
        return self.X(x), self.Y(y)

    def px(self, m: float) -> float:
        return m * self.s

    def rect(self, x: float, y: float, w: float, d: float, **kw) -> str:
        return rect(self.X(x), self.Y(y + d), w * self.s, d * self.s, **kw)

    def scale_label(self) -> str:
        # 96dpi 下 1px≈0.2646mm；反推图纸比例并取整到 50
        denom = 1000.0 / (self.s * 0.2646)
        nice = int(round(denom / 50.0) * 50)
        return f"约 1:{max(100, nice)}"


def short_context(ctx_text: str, default: str) -> str:
    if not ctx_text:
        return default
    s = str(ctx_text).strip()
    # 优先取括号里的道路/地名
    if "（" in s or "(" in s:
        inner = s.replace("(", "（").split("（", 1)[1].split("）", 1)[0]
        for part in inner.replace("，", ",").split(","):
            p = part.strip()
            if any(k in p for k in ("路", "街", "道", "江", "河", "湖", "公园", "绿带", "社区", "站")):
                return p[:14]
    s = s.replace("南侧为", "").replace("北侧为", "").replace("东侧为", "").replace("西侧为", "")
    s = s.replace("南侧", "").replace("北侧", "").replace("东侧", "").replace("西侧", "")
    return (s[:14] or default).strip("，。 ")


def context_texts(analysis: dict) -> dict:
    ctx = analysis["site"].get("context", {})
    return {
        "north": short_context(ctx.get("north", ""), "北侧相邻用地"),
        "south": short_context(ctx.get("south", ""), "城市道路"),
        "east": short_context(ctx.get("east", ""), "城市次干道"),
        "west": short_context(ctx.get("west", ""), "滨水绿带" if analysis["site"].get("has_water") else "相邻用地"),
    }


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


def block_rects(blocks: list[dict], pad: float = 0.0) -> list[tuple[float, float, float, float]]:
    return [(b["x"] - pad, b["y"] - pad, b["x"] + b["w"] + pad, b["y"] + b["d"] + pad) for b in blocks]


def in_rects(x: float, y: float, rects: list[tuple[float, float, float, float]]) -> bool:
    for x0, y0, x1, y1 in rects:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return True
    return False


def scheme_spaces(direction: dict, analysis: dict) -> dict:
    """根据真实体量计算庭院/水院/街巷等关键公共空间位置。"""
    blocks = {b["id"]: b for b in direction["blocks"]}
    env = direction["massing"]["envelope"]
    site = analysis["site"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    arch = direction["archetype"]
    out: dict = {"arch": arch, "W": W, "H": H, "env": env}
    if arch == "courtyard" and all(k in blocks for k in ("S", "W", "E", "N")):
        s, w, e, n = blocks["S"], blocks["W"], blocks["E"], blocks["N"]
        cx0, cx1 = w["x"] + w["w"] + 1.5, e["x"] - 1.5
        cy0, cy1 = s["y"] + s["d"] + 1.5, n["y"] - 1.5
        out["court"] = {"x": cx0, "y": cy0, "w": cx1 - cx0, "d": cy1 - cy0}
        ww = min(46.0, (cx1 - cx0) * 0.44)
        wd = min(14.0, (cy1 - cy0) * 0.3)
        out["water"] = {"x": (cx0 + cx1) / 2 - ww / 2, "y": (cy0 + cy1) / 2 - wd / 2 + 1.5, "w": ww, "d": wd}
        out["main_entry"] = (s["x"] + s["w"] * 0.5, s["y"])
        out["public_space"] = "中央水院"
    elif arch == "staggered" and all(k in blocks for k in ("P", "S2", "N2")):
        rows_s = [b for b in direction["blocks"] if b["id"] in ("S1", "S2", "S3")]
        rows_n = [b for b in direction["blocks"] if b["id"] in ("N1", "N2", "N3")]
        conn = blocks.get("C")
        sy1 = max(b["y"] + b["d"] for b in rows_s)
        ny0 = min(b["y"] for b in rows_n)
        cx0 = env["x0"] + 6
        cx1 = (conn["x"] - 2.0) if conn else env["x1"] - 10
        out["court"] = {"x": cx0, "y": sy1 + 2.0, "w": cx1 - cx0, "d": ny0 - sy1 - 4.0}
        c = out["court"]
        out["water"] = {"x": c["x"] + c["w"] * 0.12, "y": c["y"] + c["d"] * 0.62, "w": c["w"] * 0.34, "d": max(5.0, c["d"] * 0.15)}
        out["main_entry"] = (blocks["P"]["x"] + blocks["P"]["w"] * 0.5, blocks["P"]["y"])
        out["public_space"] = "中央下沉花园"
    elif arch == "cluster":
        lane = [b for b in direction["blocks"] if b["id"] == "5"]
        east_lane = [b for b in direction["blocks"] if b["id"] == "6"]
        c2 = blocks.get("2")
        x_lane = ((lane[0]["x"] + lane[0]["w"]) + east_lane[0]["x"]) / 2 if lane and east_lane else W * 0.5
        out["main_lane"] = {"x": x_lane - 4.0, "y": 20.0, "w": 8.0, "d": H * 0.72}
        rows = sorted(direction["blocks"], key=lambda b: b["y"])
        south_row = [b for b in direction["blocks"] if b["id"] in ("1", "2", "3")]
        mid_row = [b for b in direction["blocks"] if b["id"] in ("4", "5", "6", "7")]
        north_row = [b for b in direction["blocks"] if b["id"] in ("8", "9", "10")]
        if south_row and mid_row and north_row:
            y1 = (max(b["y"] + b["d"] for b in south_row) + min(b["y"] for b in mid_row)) / 2
            y2 = (max(b["y"] + b["d"] for b in mid_row) + min(b["y"] for b in north_row)) / 2
            out["lanes_ew"] = [y1, y2]
        out["public_space"] = "创意主街"
        out["main_entry"] = (c2["x"] + c2["w"] * 0.5, c2["y"]) if c2 else (W * 0.5, 12.0)
    else:
        out["court"] = {"x": env["x0"] + 8, "y": env["y0"] + 8, "w": (env["x1"] - env["x0"]) - 16, "d": (env["y1"] - env["y0"]) - 16}
        out["main_entry"] = (W * 0.5, env["y0"])
        out["public_space"] = "中央公共空间"
    return out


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


# ---------------------------------------------------------------------------
# 场地/总图屋顶视角的建筑体量
# ---------------------------------------------------------------------------
def draw_roof_blocks(svg: SVG, m: PlanMap, direction: dict, pal: dict, labels: bool = True, compact: bool = False) -> None:
    for b in sorted(direction["blocks"], key=lambda x: -x["floors"]):
        draw_shadow_rect(svg, m, b, pal)
        x, y, w, d = b["x"], b["y"], b["w"], b["d"]
        svg.add(m.rect(x, y, w, d, fill=pal["roof"], stroke=pal["ink"], sw=1.4))
        roof_pattern(svg, m, b, pal)
        svg.add(m.rect(x, y, w, d, fill="none", stroke=pal["ink"], sw=1.3))
        svg.add(m.rect(x + 0.35, y + 0.35, w - 0.7, d - 0.7, fill="none", stroke=pal["paper"], sw=0.6, opacity=0.5))
        if labels and w > 10 and d > 10:
            cx, cy = m.X(x + w / 2), m.Y(y + d / 2)
            name = b["name"]
            fs = 8.6 if not compact else 7.8
            l1 = f"{b['id']} · {name}" if m.px(w) > 80 else name
            l2 = f"{b['floors']}F · H={b['height_m']:.1f}m"
            l1 = l1 if len(l1) <= 10 else l1[:9] + "…"
            tw = max(len(l1) * fs, len(l2) * fs * 0.68) + 12
            th = fs * 2.5 + 6
            if m.px(w) > tw * 0.75 and m.px(d) > th * 0.8:
                lum = pal.get("roof", "#777")
                svg.add(rect(cx - tw / 2, cy - th / 2, tw, th, fill=pal["paper"], opacity=0.88, rx=3))
                svg.add(text(cx, cy - 1.5, l1, size=fs, fill=pal["ink"], weight="bold", anchor="middle"))
                svg.add(text(cx, cy + fs + 1.5, l2, size=fs * 0.72, fill=pal["muted"], anchor="middle"))


# ---------------------------------------------------------------------------
# 楼层平面内部详细绘制
# ---------------------------------------------------------------------------
ROLE_BAY = {"main": 8.6, "culture": 11.0, "commercial": 8.0, "shared": 8.6, "workshop": 9.2, "public": 9.8,
            "residential": 9.0, "education": 9.0, "office": 8.6}
ROOM_TINT = {
    "main": ["#FBF7EE", "#F6F0E4", "#FAF4E9"],
    "culture": ["#F7F1E6", "#F2EADC", "#F8F3EA"],
    "commercial": ["#FBF3E7", "#F7EBDD", "#FAF1E4"],
    "shared": ["#F6F2E9", "#F0ECE2", "#F8F4EC"],
    "workshop": ["#F5EFE6", "#EFE7DB", "#F7F1E8"],
    "public": ["#FBF6EC", "#F6EFE2", "#FAF4E9"],
    "residential": ["#FBF6EE", "#F5EEE2"],
    "education": ["#F8F4EA", "#F2EDE1"],
}
CORE_BAYS_PREF = {"main": 1, "culture": 1, "commercial": 1, "shared": 1, "workshop": 1, "public": 1}


def _furniture(svg: SVG, role: str, room_w: float, room_h: float, rnd: random.Random, pal: dict, variant: int) -> None:
    """在局部坐标（原点在房间左上）画淡色家具示意。"""
    if room_w < 26 or room_h < 20:
        return
    col = pal["muted"]
    op = 0.28
    pad = 6
    if role in ("main", "office", "workshop", "education"):
        cols = max(1, int((room_w - pad * 2) / 15))
        rows = max(1, int((room_h - pad * 2) / 12))
        for i in range(min(cols, 4)):
            for j in range(min(rows, 3)):
                x = pad + i * (room_w - pad * 2) / max(cols, 1) + 1.5
                y = pad + j * (room_h - pad * 2) / max(rows, 1) + 1.5
                svg.add(rect(x, y, min(10, room_w / 5), min(5.2, room_h / 6), fill="none", stroke=col, sw=0.55, opacity=op, rx=1))
    elif role in ("culture",):
        for k in range(2):
            x = pad + k * (room_w - pad * 2) / 2 + 2
            svg.add(rect(x, pad + 4, max(8, (room_w - pad * 2) / 2 - 6), max(5, room_h - pad * 2 - 8), fill="none", stroke=col, sw=0.55, opacity=op))
        svg.add(line(room_w * 0.5, pad, room_w * 0.5, room_h - pad, stroke=col, sw=0.45, opacity=op * 0.7))
    elif role in ("commercial", "public", "shared"):
        if room_w > 40 and room_h > 24:
            n = min(4, max(2, int(room_w / 22)))
            for i in range(n):
                cx = pad + 8 + i * (room_w - pad * 2 - 16) / max(n - 1, 1)
                cy = room_h * (0.38 if i % 2 == 0 else 0.64)
                svg.add(circle(cx, cy, min(5.2, room_h * 0.13), fill="none", stroke=col, sw=0.55, opacity=op))
                for a in range(3):
                    ang = a * math.tau / 3 + variant
                    svg.add(circle(cx + math.cos(ang) * 8.5, cy + math.sin(ang) * 8.5, 2.0, fill="none", stroke=col, sw=0.5, opacity=op))
    elif role == "residential":
        svg.add(rect(room_w * 0.18, room_h * 0.22, room_w * 0.26, room_h * 0.3, fill="none", stroke=col, sw=0.55, opacity=op, rx=1))
        svg.add(rect(room_w * 0.58, room_h * 0.22, room_w * 0.22, room_h * 0.16, fill="none", stroke=col, sw=0.55, opacity=op, rx=1))


def draw_block_floor(svg: SVG, m: PlanMap, b: dict, pal: dict, level: int, profile: str) -> None:
    """绘制单栋建筑的楼层平面（墙体、房间、走廊、核心筒、家具与文字）。"""
    x, y, w, d = b["x"], b["y"], b["w"], b["d"]
    px0, py0 = m.X(x), m.Y(y + d)
    pw, pd = m.px(w), m.px(d)
    role = b.get("role", "main")
    rooms = role_rooms(profile, role)[:]
    # 阴影
    draw_shadow_rect(svg, m, b, pal, opacity=0.12)
    # 建筑底色 + 外墙
    svg.add(rect(px0, py0, pw, pd, fill=pal["facade_light"], stroke=pal["ink"], sw=2.4))
    # 局部坐标：长边为 u（水平向右），短边为 v（向下）
    horiz = w >= d
    L, S = (pw, pd) if horiz else (pd, pw)
    if horiz:
        g_open = f'<g transform="translate({px0:.2f},{py0:.2f})">'
        to_screen = lambda u, v: (px0 + u, py0 + v)
    else:
        # 旋转 90°：局部 +u 向下，局部 +v 向左；原点在右上角
        g_open = f'<g transform="translate({px0 + pw:.2f},{py0:.2f}) rotate(90)">'
        to_screen = lambda u, v: (px0 + pw - v, py0 + u)
    svg.add(g_open)
    # 内墙面
    wall = max(2.4, m.px(0.34))
    svg.add(rect(wall, wall, L - 2 * wall, S - 2 * wall, fill="none", stroke=pal["ink"], sw=0.75, opacity=0.55))
    iu0, iv0 = wall, wall
    iu1, iv1 = L - wall, S - wall
    iw, ih = iu1 - iu0, iv1 - iv0
    # 走廊
    cw = max(9.0, min(m.px(2.4), ih * 0.2))
    cy0 = iv0 + (ih - cw) / 2
    cy1 = cy0 + cw
    svg.add(rect(iu0, cy0, iw, cw, fill=pal["paper"], opacity=0.9))
    # 开间
    bay_m = ROLE_BAY.get(role, 8.8)
    n_bays = max(2, int(round((L / m.s) / bay_m)))
    bay = iw / n_bays
    core_w = max(bay, m.px(8.4)) if bay < m.px(8.4) else bay
    core_bays = 1
    while core_bays * bay < core_w - 1 and core_bays < max(1, n_bays - 2):
        core_bays += 1
    core_start = (n_bays - core_bays) // 2
    core_u0 = iu0 + core_start * bay
    core_u1 = core_u0 + core_bays * bay
    core_w_px = core_u1 - core_u0
    # 房间
    tints = ROOM_TINT.get(role, ROOM_TINT["main"])
    rnd = random.Random(hash((b["id"], level)) & 0xFFFF)
    bay_assign = []
    for i in range(n_bays):
        if core_start <= i < core_start + core_bays:
            bay_assign.append(None)
        else:
            bay_assign.append(i)
    room_names_top = []
    room_names_bottom = []
    idx_room = 0
    for i in range(n_bays):
        if core_start <= i < core_start + core_bays:
            continue
        u0 = iu0 + i * bay
        u1 = u0 + bay
        room_top = [u0 + wall * 0.5, iv0, bay - wall, cy0 - iv0]
        room_bot = [u0 + wall * 0.5, cy1, bay - wall, iv1 - cy1]
        # 家具
        svg.add(f'<g transform="translate({room_top[0]:.1f},{room_top[1]:.1f})">')
        _furniture(svg, role, room_top[2], room_top[3], rnd, pal, idx_room)
        svg.add("</g>")
        svg.add(f'<g transform="translate({room_bot[0]:.1f},{room_bot[1]:.1f})">')
        _furniture(svg, role, room_bot[2], room_bot[3], rnd, pal, idx_room + 1)
        svg.add("</g>")
        # 房间淡底色（叠在家具后面不好，改为低透明覆盖）
        svg.add(rect(u0 + 1, iv0 + 1, bay - 2, cy0 - iv0 - 2, fill=tints[idx_room % len(tints)], opacity=0.38))
        svg.add(rect(u0 + 1, cy1 + 1, bay - 2, iv1 - cy1 - 2, fill=tints[(idx_room + 1) % len(tints)], opacity=0.38))
        # 分隔墙（开间边界）
        if i not in (0, core_start - 1, core_start + core_bays - 1, n_bays - 1) or i in (0, n_bays - 1):
            svg.add(line(u0, iv0, u0, cy0, stroke=pal["ink"], sw=0.9, opacity=0.75))
            svg.add(line(u0, cy1, u0, iv1, stroke=pal["ink"], sw=0.9, opacity=0.75))
        # 门：走廊边开口 + 门扇
        ds = min(9.0, bay * 0.24)
        for (yv, side) in ((cy0, 1), (cy1, -1)):
            du = u0 + bay * 0.5
            # 门扇（局部）
            svg.add(line(du - ds / 2, yv, du - ds / 2, yv - side * ds * 0.8, stroke=pal["ink"], sw=0.55, opacity=0.6))
            svg.add(path(f"M {du - ds / 2:.1f} {yv - side * ds * 0.8:.1f} A {ds * 0.8:.1f} {ds * 0.8:.1f} 0 0 {1 if side > 0 else 0} {du - ds / 2 + ds * 0.8:.1f} {yv:.1f}",
                         fill="none", stroke=pal["ink"], sw=0.45, opacity=0.45))
        rn1 = rooms[idx_room % len(rooms)]
        rn2 = rooms[(idx_room + 1) % len(rooms)]
        room_names_top.append((rn1, (u0 + bay / 2, (iv0 + cy0) / 2), bay, cy0 - iv0))
        room_names_bottom.append((rn2, (u0 + bay / 2, (cy1 + iv1) / 2), bay, iv1 - cy1))
        idx_room += 2
    # 走廊边界线（带门口断点）
    for k in range(n_bays):
        u0 = iu0 + k * bay
        u1 = u0 + bay
        if core_start <= k < core_start + core_bays:
            continue
        du = u0 + bay * 0.5
        ds = min(9.0, bay * 0.24)
        svg.add(line(u0, cy0, du - ds / 2, cy0, stroke=pal["ink"], sw=0.8, opacity=0.7))
        svg.add(line(du + ds / 2, cy0, u1, cy0, stroke=pal["ink"], sw=0.8, opacity=0.7))
        svg.add(line(u0, cy1, du - ds / 2, cy1, stroke=pal["ink"], sw=0.8, opacity=0.7))
        svg.add(line(du + ds / 2, cy1, u1, cy1, stroke=pal["ink"], sw=0.8, opacity=0.7))
    # 核心筒：替换中部走廊与房间
    svg.add(rect(core_u0, iv0, core_w_px, ih, fill="#D9D6CC", stroke=pal["ink"], sw=1.6))
    # 斜线填充
    step = 8.0
    n_hatch = int((core_w_px + ih) / step)
    for k in range(n_hatch):
        x1h = core_u0 + k * step
        x2h = x1h - ih
        # 限制在核心筒矩形内
        px1, py1 = max(core_u0, min(core_u0 + core_w_px, x1h)), iv0
        px2, py2 = max(core_u0, min(core_u0 + core_w_px, x2h)), iv1
        if px1 == px2:
            svg.add(line(px1, py1, px2, py2, stroke=pal["muted"], sw=0.45, opacity=0.28))
    # 用 clip 更准确：直接画核心筒内部构件覆盖斜线
    stair_w = core_w_px * 0.5
    svg.add(rect(core_u0 + 3, iv0 + 4, stair_w - 5, ih - 8, fill=pal["paper"], opacity=0.82))
    # 楼梯踏步
    n_steps = max(6, int((ih - 14) / 5))
    for k in range(n_steps):
        yy = iv0 + 8 + (ih - 16) * k / max(n_steps - 1, 1)
        svg.add(line(core_u0 + 6, yy, core_u0 + stair_w - 5, yy, stroke=pal["ink"], sw=0.5, opacity=0.65))
    svg.add(line(core_u0 + 8, iv0 + 10, core_u0 + 8, cy0 - 2, stroke=pal["ink"], sw=0.8, opacity=0.75))
    svg.add(line(core_u0 + stair_w - 9, cy1 + 2, core_u0 + stair_w - 9, iv1 - 10, stroke=pal["ink"], sw=0.8, opacity=0.75))
    svg.add(text(core_u0 + stair_w / 2, iv0 + 11, "楼梯", size=min(7.4, max(5.6, stair_w * 0.17)), fill=pal["ink"], opacity=0.8, anchor="middle"))
    # 电梯井（右侧两个）
    elev_x = core_u0 + stair_w + 5
    elev_w = core_u1 - elev_x - 5
    elev_n = 2 if ih > 42 else 1
    for k in range(elev_n):
        eh = (ih - 12 - (elev_n - 1) * 5) / elev_n
        ey = iv0 + 6 + k * (eh + 5)
        svg.add(rect(elev_x, ey, max(6, elev_w - 2), eh, fill=pal["paper"], stroke=pal["ink"], sw=0.9, opacity=0.9))
        svg.add(line(elev_x, ey, elev_x + elev_w - 2, ey + eh, stroke=pal["ink"], sw=0.55, opacity=0.5))
        svg.add(line(elev_x + elev_w - 2, ey, elev_x, ey + eh, stroke=pal["ink"], sw=0.55, opacity=0.5))
    svg.add("</g>")  # 结束局部坐标

    # 房间文字（屏幕坐标，保持水平可读）
    for rn, (u, v), rw, rh in room_names_top + room_names_bottom:
        if rw < 25 or rh < 12:
            continue
        sx, sy = to_screen(u, v)
        fs = fit_text(rn, rw - 5, 7.6, 5.8)
        svg.add(text(sx, sy + fs * 0.35, rn, size=fs, fill=pal["ink"], anchor="middle", opacity=0.86))
        # 房间面积估算
        area = (rw * 0.24) * (rh * 0.24)
        if rw > 48 and rh > 26:
            svg.add(text(sx, sy + fs * 0.35 + fs + 1.5, f"约 {int(area)}㎡", size=6.1, fill=pal["muted"], anchor="middle", opacity=0.85))
    # 走廊文字
    if iw > 70:
        cu = (iu0 + core_u0) / 2
        sx, sy = to_screen(cu, (cy0 + cy1) / 2)
        svg.add(text(sx, sy + 2.4, "走廊", size=6.6, fill=pal["muted"], anchor="middle", opacity=0.85, spacing=1.2))
    # 核心筒标签：找中心屏幕坐标
    csx, csy = to_screen((core_u0 + core_u1) / 2, (iv0 + iv1) / 2)
    fs_c = min(7.4, max(5.8, core_w_px * 0.14))
    label = "核心筒" if (core_w_px * ih) > 1500 else "核"
    svg.add(rect(csx - fs_c * 2.1, csy - fs_c * 0.95, fs_c * 4.2, fs_c * 1.75, fill=pal["paper"], opacity=0.88, rx=2))
    svg.add(text(csx, csy + fs_c * 0.32, label, size=fs_c, fill=pal["ink"], weight="bold", anchor="middle"))
    # 建筑编号标签
    tag = f"{b['id']} · {b['name']}  {level}F"
    fs_t = 8.3
    tw = len(tag) * 5.6 + 14
    if pw < tw + 8:
        tag = f"{b['id']} · {level}F"
        tw = len(tag) * 5.6 + 12
    svg.add(rect(px0 + 4, py0 - 1, tw, 17, fill=pal["ink"], opacity=0.92, rx=2.5))
    svg.add(text(px0 + 4 + tw / 2, py0 + 11.2, tag, size=fs_t, fill=pal["paper"], weight="bold", anchor="middle"))
    # 玻璃/幕墙示意：沿外墙内侧点缀淡蓝窗带
    if pw > 70 and pd > 40:
        svg.add(rect(px0 + 2.0, py0 + 2.0, pw - 4, 2.6, fill=pal["glass_light"], opacity=0.5))
        svg.add(rect(px0 + 2.0, py0 + pd - 4.6, pw - 4, 2.6, fill=pal["glass_light"], opacity=0.42))


def draw_lower_roof(svg: SVG, m: PlanMap, b: dict, pal: dict) -> None:
    """上层平面中，把较低楼栋的屋顶作为浅色背景。"""
    x, y, w, d = b["x"], b["y"], b["w"], b["d"]
    svg.add(m.rect(x, y, w, d, fill=pal["paper_alt"], opacity=0.8, stroke=pal["muted"], sw=0.75, dash="4 3"))
    svg.add(m.rect(x + 0.4, y + 0.4, w - 0.8, d - 0.8, fill="none", stroke=pal["muted"], sw=0.5, opacity=0.45))
    if w > 14 and d > 10:
        p = m.P(x + w / 2, y + d / 2)
        svg.add(text(p[0], p[1] + 2.5, f"{b['name']} · {b['floors']}F 屋面", size=6.8, fill=pal["muted"], anchor="middle", opacity=0.9))


def draw_overall_dims(svg: SVG, m: PlanMap, blocks: list[dict], pal: dict) -> None:
    if not blocks:
        return
    minx = min(b["x"] for b in blocks)
    maxx = max(b["x"] + b["w"] for b in blocks)
    miny = min(b["y"] for b in blocks)
    maxy = max(b["y"] + b["d"] for b in blocks)
    # 水平总尺寸（放在建筑群南侧下方）
    y_dim = m.Y(miny) + 26
    dim_h(svg, m.X(minx), m.X(maxx), y_dim, f"{maxx - minx:.0f} m", pal["muted"], size=8.4, bg=pal["paper"])
    # 竖向总尺寸（放在西侧）
    x_dim = m.X(minx) - 22
    dim_v(svg, x_dim, m.Y(maxy), m.Y(miny), f"{maxy - miny:.0f} m", pal["muted"], size=8.4, bg=pal["paper"])


def draw_north_and_scale(svg: SVG, m: PlanMap, pal: dict, x_n: float = 1170, y_n: float = 180) -> None:
    svg.add(rect(48, 908, 178, 34, fill=pal["paper"], opacity=0.86, rx=3))
    north_arrow(svg, x_n, y_n, 24, pal)
    scale_bar(svg, 64, 924, m.s, pal, max_w=150)


# ---------------------------------------------------------------------------
# 楼层平面图纸
# ---------------------------------------------------------------------------
def _floor_name(level: int) -> str:
    cn = {1: "首层", 2: "二层", 3: "三层", 4: "四层", 5: "五层", 6: "六层", 7: "七层", 8: "八层", 9: "九层", 10: "十层"}
    return f"{level}F {cn.get(level, '标准层')}平面图"


def draw_floor_sheet(direction: dict, analysis: dict, level: int, pal: dict, sheet_no: str, out_svg: Path, total_floors: int = 8) -> Path:
    profile = analysis["meta"].get("profile", "creative")
    title = _floor_name(level)
    active = [b for b in direction["blocks"] if b["floors"] >= level]
    lower = [b for b in direction["blocks"] if b["floors"] < level]
    level_area = direction["stats"]["floor_areas_by_level"].get(str(level), 0.0)
    floor_h = 4.5 if level == 1 else 4.2
    st = analysis["indicators"]
    first_note = (
        "首层沿南侧界面设置主入口、共享大厅与开放公共功能，形成连续檐下灰空间；西、东、北三翼围绕中央庭院布置展览、工坊与办公门厅。车行与后勤入口设于东侧，消防车道结合入口前场与庭院铺装预留。核心筒居中、上下贯通，主入口设无障碍坡道。"
        if level == 1 else
        f"本层为 {level}F，层高 {floor_h}m，计容建筑面积约 {fmt_num(level_area, 0)}㎡。标准层围绕核心筒组织 { '、'.join(sorted({b['name'] for b in active})) } 单元；主要使用空间争取南向或庭院/景观面，走廊净宽约 2.4m。本图为概念平面示意，结构柱网、防火分区与疏散距离需在深化阶段复核。"
    )
    svg, layout = new_sheet(title, f"FLOOR PLAN · LEVEL {level:02d}", direction, analysis, pal, sheet_no, notes=first_note)

    # 先测量一次得到比例用于图签
    m = PlanMap(layout, analysis, context=True)
    layout["scale_label"] = m.scale_label()
    # 重绘图签以更新比例
    svg2, layout = new_sheet(title, f"FLOOR PLAN · LEVEL {level:02d}", direction, analysis, pal, sheet_no, notes=first_note)
    layout["scale_label"] = m.scale_label()
    # 重画图签（直接覆写更简单：在图签比例处覆盖）
    svg2.add(rect(layout["titleblock"][0] + layout["titleblock"][2] - 108, layout["titleblock"][1] + 26 * 2 + 1, 104, 22, fill=pal["paper"]))
    svg2.add(text(layout["titleblock"][0] + layout["titleblock"][2] - 7, layout["titleblock"][1] + 26 * 2 + 16.2,
                  f"比 例  {m.scale_label()}", size=8.0, fill=pal["muted"], anchor="end"))
    svg, layout = svg2, layout

    draw_context(svg, m, pal, alpha=0.82)
    draw_road_labels(svg, m, pal, context_texts(analysis))
    sp = draw_landscape(svg, m, direction, analysis, pal)
    draw_boundaries(svg, m, analysis, pal)
    draw_trees(svg, m, direction, analysis, pal, sp, density=0.42)
    # 低层屋面
    for b in lower:
        draw_lower_roof(svg, m, b, pal)
    # 当前楼层体量
    for b in sorted(active, key=lambda x: -x["floors"]):
        draw_block_floor(svg, m, b, pal, level, profile)
    if level == 1:
        draw_entrance_markers(svg, m, direction, analysis, pal)
    draw_overall_dims(svg, m, active, pal)
    draw_north_and_scale(svg, m, pal)

    # 楼层水印
    svg.add(text(64, 236, f"LEVEL {level:02d}", size=64, fill=pal["ink"], opacity=0.055, weight="bold", spacing=2))
    svg.add(text(64, 262, "首层公共客厅与城市界面" if level == 1 else f"{level}F 标准层 / 上部楼层", size=9.5, fill=pal["muted"], spacing=1.4))

    # 侧栏
    sx, sy, sw, sh = layout["sidebar"]
    y = sidebar_heading(svg, layout, sy + 26, "楼层信息", "FLOOR DATA")
    level_tag = "首层" if level == 1 else ("顶层" if level >= int(direction["stats"]["max_floors"]) else "标准层")
    rows = [
        ("楼层", f"{level}F · {level_tag}"),
        ("层高", f"{floor_h:.1f} m"),
        ("本层建筑面积", f"{fmt_num(level_area, 0)} ㎡"),
        ("本层主要功能", "、".join(dict.fromkeys(b["name"] for b in active))[:18]),
        ("本层楼栋数", f"{len(active)} 栋"),
        ("建筑高度", f"最高 {direction['stats']['max_height_m']:.1f} m"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=26, font_size=9.4)
    y += 18
    y = sidebar_heading(svg, layout, y, "本层体量", "VOLUMES")
    for b in active[:10]:
        svg.add(rect(sx + 16, y - 5, 8, 13, fill=pal["accent"], opacity=0.85, rx=1))
        svg.add(text(sx + 30, y + 5.5, f"{b['id']} · {b['name']}", size=9.0, fill=pal["ink"], weight="bold"))
        svg.add(text(sx + sw - 16, y + 5.5, f"{b['floors']}F / {b['height_m']:.1f}m", size=8.2, fill=pal["muted"], anchor="end"))
        y += 20.5
    y += 14
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    y = legend(svg, sx + 16, y + 6, [
        ("wall", "墙体 / 建筑外轮廓"), ("glass", "玻璃 / 门窗"),
        ("core", "核心筒（楼电梯）"), ("paving", "铺装 / 走廊"),
        ("green", "庭院绿地"), ("water", "水景"),
        ("boundary", "用地红线"), ("setback", "建筑退线"),
    ], pal, cols=2, col_w=154, row_h=23, font_size=8.5)
    y += 12
    y = sidebar_heading(svg, layout, y, "设计要点", "NOTES")
    tips = direction.get("spatial_moves", [])[:3] if level == 1 else [
        {"title": "核心筒", "desc": "楼电梯与管井上下对齐，标准层围绕核心筒组织可灵活分隔的单元。"},
        {"title": "采光通风", "desc": "主要房间朝向庭院或南侧，利用中庭与可开启窗扇形成自然通风。"},
        {"title": "结构与消防", "desc": "规整柱网、每栋不少于两部疏散楼梯；深化阶段复核防火分区。"},
    ]
    for tip in tips:
        if y > 890:
            break
        svg.add(text(sx + 16, y + 4, tip["title"], size=9.2, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 16, y + 19, tip["desc"], 8.6, pal["muted"], sw - 34, line_h=13.2, opacity=0.95)
        y += 7

    # 图上说明标签
    svg.add(text(900, 190, f"层高 {floor_h:.1f} m ｜ 计容 {fmt_num(level_area, 0)}㎡", size=8.5, fill=pal["muted"], anchor="end"))
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg
