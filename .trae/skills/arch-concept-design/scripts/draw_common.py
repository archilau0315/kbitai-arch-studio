"""图纸公共版式：A3 图框、图签、指北针、比例尺、尺寸标注、图例、树与人等配景。"""
from __future__ import annotations

import math
import random
from datetime import datetime

from common import FONT_SANS
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text, wrap_text, esc

SHEET_W, SHEET_H = 1600, 1130

KIND_STYLE = {
    "wall": ("fill", "#ffffff", "#1f2b28"),
    "glass": ("fill", "#a9c6d0", "#3f6674"),
    "core": ("fill", "#8a8a82", "#2f3634"),
    "green": ("fill", "#88a57c", "#4f6b55"),
    "terrace": ("fill", "#c9a77a", "#8a6c47"),
    "water": ("fill", "#a5c9cd", "#5f8f98"),
    "boundary": ("line", "#b64e38", "dash"),
    "setback": ("line", "#6c8796", "dash"),
    "paving": ("fill", "#ded4c2", "#a99c87"),
    "tree": ("tree", "#7f9c78", "#4f6b55"),
    "solar": ("solar", "#36546b", "#263e50"),
    "parking": ("fill", "#d8d8d2", "#777"),
    "fire": ("line", "#c44b35", "dash"),
    "wall_cut": ("fill", "#3d322c", "#211b17"),
}


def new_sheet(title: str, en: str, direction: dict, analysis: dict, pal: dict, sheet_no: str,
              scale_label: str = "", notes: str = "", sidebar: bool = True) -> tuple[SVG, dict]:
    meta = analysis["meta"]
    svg = SVG(SHEET_W, SHEET_H, pal["paper"])
    # 纸张轻微颗粒感：几条极淡的渐变横纹
    grad = svg.linear([("0%", pal["paper"]), ("100%", pal["paper_alt"], 0.35)], x2="100%", y2="100%")
    svg.add(rect(0, 0, SHEET_W, SHEET_H, fill=grad))
    # 外框
    svg.add(rect(20, 20, SHEET_W - 40, SHEET_H - 40, fill="none", stroke=pal["ink"], sw=1.1, opacity=0.55))
    # 页眉
    svg.add(rect(46, 46, 5, 40, fill=pal["accent"]))
    svg.add(text(62, 56, f"{meta['project_name']} · 概念方案设计", size=11.5, fill=pal["muted"], spacing=1.0))
    svg.add(text(62, 93, title, size=29, fill=pal["ink"], weight="bold", spacing=1.5))
    svg.add(text(63, 114, en, size=9.5, fill=pal["muted"], spacing=2.2))
    # 右上角方案标识
    svg.add(text(1552, 56, f"方案 {direction['id']}", size=11.5, fill=pal["accent"], weight="bold", anchor="end", spacing=1.5))
    svg.add(text(1552, 86, direction["name"], size=23, fill=pal["ink"], weight="bold", anchor="end", spacing=1.5))
    svg.add(text(1552, 108, direction.get("subtitle", ""), size=9.5, fill=pal["muted"], anchor="end", spacing=0.6))
    svg.add(line(40, 128, 1560, 128, stroke=pal["ink"], sw=0.8, opacity=0.35))
    svg.add(line(40, 128, 240, 128, stroke=pal["accent"], sw=2.4))

    layout = {
        "draw": (44, 140, 1164, 808),
        "sidebar": (1232, 140, 340, 808),
        "notes": (48, 978, 1160, 112),
        "titleblock": (1232, 972, 340, 122),
        "pal": pal,
        "direction": direction,
        "analysis": analysis,
        "sheet_no": sheet_no,
        "scale_label": scale_label or "示意图",
        "title": title,
    }
    if sidebar:
        sx, sy, sw, sh = layout["sidebar"]
        svg.add(rect(sx, sy, sw, sh, fill=pal["paper_alt"], opacity=0.55, rx=2))
        svg.add(line(sx, sy, sx, sy + sh, stroke=pal["ink"], sw=0.8, opacity=0.28))
    _title_block(svg, layout, notes_text=notes)
    return svg, layout


def _title_block(svg: SVG, layout: dict, notes_text: str = "") -> None:
    pal = layout["pal"]
    d = layout["direction"]
    a = layout["analysis"]
    nx, ny, nw, nh = layout["notes"]
    tx, ty, tw, th = layout["titleblock"]
    # 左侧说明
    svg.add(line(nx, ny - 8, nx + nw, ny - 8, stroke=pal["ink"], sw=0.7, opacity=0.25))
    if notes_text:
        svg.add(text(nx, ny + 8, "设计说明 / NOTES", size=8.6, fill=pal["muted"], weight="bold", spacing=1.4))
        multiline(svg, nx, ny + 26, notes_text, 9.8, pal["ink"], nw, line_h=16.5, opacity=0.9)
    # 图签
    svg.add(rect(tx, ty, tw, th, fill=pal["paper"], stroke=pal["ink"], sw=0.9))
    svg.add(rect(tx, ty, tw, 26, fill=pal["ink"]))
    svg.add(text(tx + 10, ty + 17.5, "筑境 · 建筑概念方案", size=9.2, fill=pal["paper"], weight="bold", spacing=1.0))
    svg.add(text(tx + tw - 10, ty + 17.5, "CONCEPT DESIGN", size=7.6, fill=pal["paper"], anchor="end", opacity=0.75, spacing=1.2))
    rows = [
        ("项目名称", a["meta"]["project_name"], f"图 幅  A3"),
        ("方案名称", f"{d['id']} · {d['name']}", f"比 例  {layout['scale_label']}"),
        ("图    名", layout["title"], f"图 号  {layout['sheet_no']}"),
    ]
    y = ty + 26
    row_h = 25
    for i, (k, v, right) in enumerate(rows):
        y0 = y + i * row_h
        svg.add(line(tx, y0, tx + tw, y0, stroke=pal["ink"], sw=0.5, opacity=0.25))
        svg.add(text(tx + 9, y0 + 16.2, k, size=7.8, fill=pal["muted"], spacing=0.8))
        svg.add(text(tx + 62, y0 + 16.4, v, size=9.6, fill=pal["ink"], weight="bold"))
        svg.add(line(tx + tw - 112, y0, tx + tw - 112, y0 + row_h, stroke=pal["ink"], sw=0.4, opacity=0.2))
        svg.add(text(tx + tw - 7, y0 + 16.2, right, size=8.0, fill=pal["muted"], anchor="end"))
    svg.add(line(tx, y + 3 * row_h, tx + tw, y + 3 * row_h, stroke=pal["ink"], sw=0.6, opacity=0.3))
    svg.add(text(tx + 9, y + 3 * row_h + 14.5, f"日期 {datetime.now().strftime('%Y.%m.%d')}    概念方案阶段 · 非报建文件", size=7.7, fill=pal["muted"]))


def sidebar_heading(svg: SVG, layout: dict, y: float, title: str, en: str = "") -> float:
    pal = layout["pal"]
    x, _, w, _ = layout["sidebar"]
    svg.add(rect(x + 16, y - 10, 17, 3, fill=pal["accent"]))
    svg.add(text(x + 16, y + 9, title, size=12.2, fill=pal["ink"], weight="bold", spacing=0.8))
    if en:
        svg.add(text(x + w - 16, y + 8, en, size=7.3, fill=pal["muted"], anchor="end", spacing=1.2))
    return y + 26


def kv_table(svg: SVG, x: float, y: float, w: float, rows: list[tuple], pal: dict, row_h: float = 25,
             font_size: float = 9.6, label_ratio: float = 0.46, bold_last: bool = False, zebra: bool = True) -> float:
    cy = y
    for i, row in enumerate(rows):
        label, value = row[0], row[1]
        note = row[2] if len(row) > 2 else None
        if zebra and i % 2 == 0:
            svg.add(rect(x, cy, w, row_h, fill=pal["ink"], opacity=0.035))
        svg.add(line(x, cy + row_h, x + w, cy + row_h, stroke=pal["ink"], sw=0.4, opacity=0.16))
        b = ("bold" if (bold_last and i == len(rows) - 1) else None)
        svg.add(text(x + 4, cy + row_h / 2 + font_size * 0.36, label, size=font_size, fill=pal["muted"], weight=b))
        val = str(value)
        vs = fit_text(val, w * (1 - label_ratio) - 10, font_size)
        svg.add(text(x + w - 4, cy + row_h / 2 + font_size * 0.36, val, size=vs, fill=pal["ink"], weight=b, anchor="end"))
        cy += row_h
    return cy


def legend(svg: SVG, x: float, y: float, items: list[tuple[str, str]], pal: dict, cols: int = 2, col_w: float = 152,
           row_h: float = 23, font_size: float = 8.8) -> float:
    for i, (kind, label) in enumerate(items):
        cx = x + (i % cols) * col_w
        cy = y + (i // cols) * row_h
        style = KIND_STYLE.get(kind, KIND_STYLE["wall"])
        if style[0] == "fill":
            svg.add(rect(cx, cy - 7, 24, 13, fill=style[1], stroke=style[2], sw=0.9))
        elif style[0] == "line":
            dash = "6 3" if len(style) > 2 and style[2] == "dash" else None
            svg.add(line(cx, cy, cx + 24, cy, stroke=style[1], sw=1.8, dash=dash))
        elif style[0] == "tree":
            svg.add(circle(cx + 12, cy, 7.5, fill=style[1], stroke=style[2], sw=0.7, opacity=0.9))
            svg.add(circle(cx + 9, cy - 2, 3.2, fill="#b7c9a8", opacity=0.8))
        elif style[0] == "solar":
            svg.add(rect(cx, cy - 7, 24, 13, fill="#e2e8ea", stroke=style[2], sw=0.7))
            for k in range(1, 4):
                svg.add(line(cx + k * 6, cy - 7, cx + k * 6, cy + 6, stroke=style[1], sw=1.0))
            svg.add(line(cx, cy - 1, cx + 24, cy - 1, stroke=style[1], sw=1.0))
        svg.add(text(cx + 31, cy + font_size * 0.35, label, size=font_size, fill=pal["ink"]))
    rows = math.ceil(len(items) / max(1, cols))
    return y + rows * row_h


def north_arrow(svg: SVG, cx: float, cy: float, r: float, pal: dict, angle: float = 0, label: str = "N", light: bool = False) -> None:
    bg = pal["paper"] if not light else pal["paper"]
    svg.add(circle(cx, cy, r, fill=bg, opacity=0.92))
    svg.add(circle(cx, cy, r, fill="none", stroke=pal["ink"], sw=0.9, opacity=0.6))
    g_open = f'<g transform="rotate({angle} {cx} {cy})">'
    svg.add(g_open)
    svg.add(polygon([(cx, cy - r * 0.72), (cx - r * 0.26, cy + r * 0.15), (cx, cy - r * 0.02), (cx + r * 0.26, cy + r * 0.15)],
                    fill=pal["ink"], stroke=pal["ink"], sw=0.5))
    svg.add(polygon([(cx, cy - r * 0.72), (cx, cy - r * 0.02), (cx + r * 0.26, cy + r * 0.15)], fill=pal["accent"]))
    svg.add(text(cx, cy - r * 0.86, label, size=r * 0.42, fill=pal["ink"], weight="bold", anchor="middle", family=FONT_SANS))
    svg.add("</g>")


def _nice_length(raw: float) -> float:
    if raw <= 0:
        return 1
    exp = math.floor(math.log10(raw))
    base = 10 ** exp
    for m in (5, 2, 1):
        if m * base <= raw:
            return m * base
    return base


def scale_bar(svg: SVG, x: float, y: float, px_per_m: float, pal: dict, max_w: float = 170, font_size: float = 8.2) -> float:
    length_m = _nice_length(max_w / max(px_per_m, 1e-6))
    total_w = length_m * px_per_m
    h = 6
    for i in range(4):
        fill = pal["ink"] if i % 2 == 0 else pal["paper"]
        svg.add(rect(x + total_w * i / 4, y, total_w / 4, h, fill=fill, stroke=pal["ink"], sw=0.6))
    for frac, lab in ((0, "0"), (0.5, f"{length_m / 2:g}"), (1.0, f"{length_m:g} m")):
        tx = x + total_w * frac
        svg.add(line(tx, y - 2, tx, y + h + 2, stroke=pal["ink"], sw=0.7))
        svg.add(text(tx, y + h + 13, lab, size=font_size, fill=pal["ink"], anchor="middle" if frac < 1 else "end"))
    return total_w


def dim_h(svg: SVG, x1: float, x2: float, y: float, label: str, color: str, size: float = 8.5, bg: str | None = None, tick: float = 4) -> None:
    svg.add(line(x1, y, x2, y, stroke=color, sw=0.75))
    svg.add(line(x1, y - tick, x1, y + tick, stroke=color, sw=0.9))
    svg.add(line(x2, y - tick, x2, y + tick, stroke=color, sw=0.9))
    svg.add(polygon([(x1, y), (x1 + 5, y - 2.2), (x1 + 5, y + 2.2)], fill=color))
    svg.add(polygon([(x2, y), (x2 - 5, y - 2.2), (x2 - 5, y + 2.2)], fill=color))
    mx = (x1 + x2) / 2
    tw = len(label) * size * 0.56 + 8
    if bg:
        svg.add(rect(mx - tw / 2, y - size * 0.92, tw, size * 1.45, fill=bg, opacity=0.9))
    svg.add(text(mx, y + size * 0.28, label, size=size, fill=color, anchor="middle", weight="bold"))


def dim_v(svg: SVG, x: float, y1: float, y2: float, label: str, color: str, size: float = 8.5, bg: str | None = None, tick: float = 4, label_left: bool = True) -> None:
    svg.add(line(x, y1, x, y2, stroke=color, sw=0.75))
    svg.add(line(x - tick, y1, x + tick, y1, stroke=color, sw=0.9))
    svg.add(line(x - tick, y2, x + tick, y2, stroke=color, sw=0.9))
    svg.add(polygon([(x, y1), (x - 2.2, y1 + 5), (x + 2.2, y1 + 5)], fill=color))
    svg.add(polygon([(x, y2), (x - 2.2, y2 - 5), (x + 2.2, y2 - 5)], fill=color))
    my = (y1 + y2) / 2
    tw = len(label) * size * 0.56 + 8
    lx = x - 8 if label_left else x + 8
    anchor = "end" if label_left else "start"
    if bg:
        svg.add(rect(lx - (tw if label_left else 0), my - size * 0.72, tw, size * 1.45, fill=bg, opacity=0.9))
    svg.add(text(lx, my + size * 0.28, label, size=size, fill=color, anchor=anchor, weight="bold"))


def tree_top(svg: SVG, x: float, y: float, r: float, pal: dict, seed: int = 0, opacity: float = 1.0) -> None:
    rnd = random.Random(seed)
    svg.add(ellipse(x + r * 0.25, y + r * 0.25, r * 0.95, r * 0.62, fill=pal["shadow"], opacity=0.16 * opacity))
    svg.add(circle(x, y, r, fill=pal["landscape_dark"], opacity=0.9 * opacity))
    svg.add(circle(x - r * 0.22, y - r * 0.2, r * 0.7, fill=pal["landscape"], opacity=0.95 * opacity))
    svg.add(circle(x + r * 0.3, y + r * 0.08, r * 0.48, fill=pal["landscape_dark"], opacity=0.75 * opacity))
    svg.add(circle(x - r * 0.34, y - r * 0.32, r * 0.34, fill=pal["landscape_light"], opacity=0.9 * opacity))
    for _ in range(3):
        a = rnd.random() * math.tau
        rr = rnd.random() * r * 0.55
        svg.add(circle(x + math.cos(a) * rr, y + math.sin(a) * rr, r * 0.1, fill=pal["landscape_light"], opacity=0.5 * opacity))
    svg.add(circle(x, y, max(1.1, r * 0.09), fill=pal["timber_dark"], opacity=0.7 * opacity))


def tree_elev(svg: SVG, x: float, ground_y: float, h_px: float, pal: dict, seed: int = 0, opacity: float = 1.0, slim: bool = False) -> None:
    rnd = random.Random(seed)
    tw = max(1.6, h_px * 0.035)
    th = h_px * 0.42
    svg.add(path(f"M {x - tw:.1f} {ground_y:.1f} L {x - tw * 0.45:.1f} {ground_y - th:.1f} L {x + tw * 0.45:.1f} {ground_y - th:.1f} L {x + tw:.1f} {ground_y:.1f} Z",
                 fill=pal["timber_dark"], opacity=0.85 * opacity))
    cr = h_px * (0.22 if slim else 0.3)
    cy = ground_y - h_px * 0.68
    svg.add(ellipse(x, cy + cr * 0.5, cr * 0.95, cr * 0.95, fill=pal["landscape_dark"], opacity=0.9 * opacity))
    for i in range(5):
        ang = rnd.uniform(0, math.tau)
        dx = math.cos(ang) * cr * 0.6
        dy = math.sin(ang) * cr * 0.45
        rr = cr * rnd.uniform(0.55, 0.85)
        col = pal["landscape"] if i % 2 else pal["landscape_dark"]
        svg.add(circle(x + dx, cy + dy - cr * 0.25, rr, fill=col, opacity=0.92 * opacity))
    svg.add(circle(x - cr * 0.45, cy - cr * 0.55, cr * 0.42, fill=pal["landscape_light"], opacity=0.85 * opacity))


def person(svg: SVG, x: float, ground_y: float, h_px: float, color: str = "#2b3330", opacity: float = 0.8, pose: int = 0) -> None:
    """剪影人物，h_px 为身高像素（约 1.7m）。"""
    s = h_px
    svg.add(ellipse(x, ground_y, max(1.5, s * 0.17), max(0.8, s * 0.035), fill="#222", opacity=0.16 * opacity))
    head_r = s * 0.075
    hx = x
    hy = ground_y - s * 0.92
    svg.add(circle(hx, hy, head_r, fill=color, opacity=opacity))
    # 躯干
    if pose == 0:
        body = [(hx - s * 0.085, ground_y - s * 0.82), (hx + s * 0.085, ground_y - s * 0.82), (hx + s * 0.075, ground_y - s * 0.45),
                (hx - s * 0.075, ground_y - s * 0.45)]
        svg.add(polygon(body, fill=color, opacity=opacity))
        svg.add(line(hx - s * 0.04, ground_y - s * 0.46, hx - s * 0.06, ground_y, stroke=color, sw=s * 0.055, opacity=opacity, cap="round"))
        svg.add(line(hx + s * 0.04, ground_y - s * 0.46, hx + s * 0.07, ground_y, stroke=color, sw=s * 0.055, opacity=opacity, cap="round"))
        svg.add(line(hx - s * 0.08, ground_y - s * 0.78, hx - s * 0.14, ground_y - s * 0.52, stroke=color, sw=s * 0.04, opacity=opacity, cap="round"))
        svg.add(line(hx + s * 0.08, ground_y - s * 0.78, hx + s * 0.15, ground_y - s * 0.55, stroke=color, sw=s * 0.04, opacity=opacity, cap="round"))
    else:
        body = [(hx - s * 0.09, ground_y - s * 0.8), (hx + s * 0.09, ground_y - s * 0.8), (hx + s * 0.11, ground_y - s * 0.42),
                (hx - s * 0.06, ground_y - s * 0.42)]
        svg.add(polygon(body, fill=color, opacity=opacity))
        svg.add(line(hx - s * 0.07, ground_y - s * 0.44, hx - s * 0.15, ground_y - s * 0.02, stroke=color, sw=s * 0.055, opacity=opacity, cap="round"))
        svg.add(line(hx + s * 0.05, ground_y - s * 0.44, hx + s * 0.12, ground_y - s * 0.02, stroke=color, sw=s * 0.055, opacity=opacity, cap="round"))


def car_top(svg: SVG, x: float, y: float, length: float, width: float, angle: float = 0, color: str = "#c9c6bd", opacity: float = 0.9) -> None:
    g = f'<g transform="translate({x:.1f} {y:.1f}) rotate({angle})">'
    svg.add(g)
    svg.add(rect(-length / 2 + 2, -width / 2 + 2, length, width, fill="#222", opacity=0.16, rx=width * 0.25))
    svg.add(rect(-length / 2, -width / 2, length, width, fill=color, stroke="#5a5a55", sw=0.6, rx=width * 0.24, opacity=opacity))
    svg.add(rect(-length * 0.22, -width * 0.38, length * 0.24, width * 0.76, fill="#5f7074", opacity=0.75, rx=width * 0.12))
    svg.add(rect(length * 0.13, -width * 0.34, length * 0.14, width * 0.68, fill="#7b8b8e", opacity=0.65, rx=width * 0.1))
    svg.add("</g>")


def note_line(svg: SVG, x: float, y: float, s: str, pal: dict, size: float = 9, color: str | None = None) -> None:
    svg.add(text(x, y, s, size=size, fill=color or pal["ink"]))
