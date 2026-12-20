"""四向立面图：与体量数据同源，按方案材料语言生成，带标高、尺寸、材质标注与配景。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from common import fmt_int, fmt_num
from draw_common import (
    dim_h, dim_v, kv_table, legend, new_sheet, person, sidebar_heading, tree_elev,
)
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, rect, text, wrap_text

SIDE_META = {
    "south": {"cn": "南立面图", "en": "SOUTH ELEVATION", "view": "视点由南向北 · 主立面 / 城市展示面"},
    "north": {"cn": "北立面图", "en": "NORTH ELEVATION", "view": "视点由北向南 · 社区界面"},
    "east": {"cn": "东立面图", "en": "EAST ELEVATION", "view": "视点由东向西 · 车行与次入口界面"},
    "west": {"cn": "西立面图", "en": "WEST ELEVATION", "view": "视点由西向东 · 滨水景观界面"},
}


def project_block(b: dict, side: str, W: float, H: float) -> tuple[float, float, int]:
    """返回 (投影起点 u, 投影宽度 span, 深度排序值)；u 随屏幕从左到右增加。"""
    x, y, w, d = b["x"], b["y"], b["w"], b["d"]
    if side == "south":
        return x, w, 0
    if side == "north":
        return W - (x + w), w, 0
    if side == "east":
        return y, d, 0
    return H - (y + d), d, 0


def draw_elevation_sheet(direction: dict, analysis: dict, pal: dict, side: str, sheet_no: str, out_svg: Path) -> Path:
    meta = SIDE_META[side]
    W, H = float(analysis["site"]["width_m"]), float(analysis["site"]["depth_m"])
    blocks = direction["blocks"]
    arch = direction["archetype"]
    st = direction["stats"]
    max_h = st["max_height_m"]
    style = direction["facade"]["style"]
    mats = direction["facade"].get("materials", [])
    notes = (
        f"{meta['cn']}：{direction['name']}，{style}。立面遵循“基座—标准段—冠部”三段式逻辑，主要材料为{'、'.join(mats[:4])}。"
        f"建筑最高点 {max_h:.1f}m（{st['max_floors']} 层），屋面设备与电梯机房均内藏于女儿墙或构架内。"
        "本图为概念方案立面示意，门窗分格、材料构造、遮阳与夜景照明需在方案深化阶段结合平面、剖面与节点专项设计。"
    )
    svg, layout = new_sheet(meta["cn"], meta["en"], direction, analysis, pal, sheet_no, notes=notes)
    dx, dy, dw, dh = layout["draw"]

    # 投影与比例
    proj = []
    for b in blocks:
        u, span, _ = project_block(b, side, W, H)
        proj.append((b, u, span))
    min_u = min(u for _, u, _ in proj)
    max_u = max(u + s for _, u, s in proj)
    extent_u = max(max_u - min_u, 1.0)
    margin = max(10.0, extent_u * 0.09)
    total_w_m = extent_u + margin * 2
    ground_y = dy + dh - 126
    top_margin = 30
    s_w = (dw - 48) / total_w_m
    s_h = (ground_y - (dy + top_margin)) / (max_h + 8.0)
    s = min(s_w, s_h)
    left0 = dx + (dw - total_w_m * s) / 2
    X0 = left0 + margin * s - min_u * s

    def X(u: float) -> float:
        return X0 + u * s

    def Z(z: float) -> float:
        return ground_y - z * s

    # 天空与远景
    sky = svg.linear([("0%", pal["sky_top"]), ("60%", pal["sky_bottom"]), ("100%", pal["paper"])])
    svg.add(rect(dx, dy, dw, ground_y - dy + 6, fill=sky))
    # 太阳光晕
    sun_x, sun_y = dx + dw * (0.2 if side in ("south", "east") else 0.78), dy + 118
    glow = svg.radial([("0%", pal["glow"], 0.65), ("55%", pal["glow"], 0.22), ("100%", pal["glow"], 0)])
    svg.add(circle(sun_x, sun_y, 155, fill=glow))
    svg.add(circle(sun_x, sun_y, 24, fill=pal["paper"], opacity=0.5))
    rnd = random.Random(77 + sum(ord(c) for c in side + direction["id"]))
    for k in range(4):
        cx, cy = dx + 120 + rnd.random() * (dw - 240), dy + 60 + rnd.random() * 110
        svg.add(ellipse(cx, cy, rnd.uniform(55, 95), rnd.uniform(9, 15), fill=pal["paper"], opacity=0.35))

    # 远处树带与邻建轮廓（淡化）
    for k in range(16):
        tx = dx + 20 + k * (dw - 40) / 15 + rnd.uniform(-15, 15)
        if X(min_u) - 15 < tx < X(max_u) + 15:
            continue
        tree_elev(svg, tx, ground_y + 2, rnd.uniform(55, 90), pal, seed=k, opacity=0.28)
    for k in range(5):
        bw = rnd.uniform(70, 130)
        bx = dx + 20 if k < 2 else dx + dw - 160 + rnd.uniform(-20, 20)
        by = ground_y
        bh = rnd.uniform(55, 120)
        svg.add(rect(bx, by - bh, bw, bh, fill=pal["muted"], opacity=0.10))
        for j in range(1, int(bh / 16)):
            svg.add(line(bx + 4, by - j * 16, bx + bw - 4, by - j * 16, stroke=pal["paper"], sw=0.7, opacity=0.35))

    # 地面
    gg = svg.linear([("0%", pal["paving_light"]), ("100%", pal["paving"])])
    svg.add(rect(dx, ground_y, dw, dy + dh - ground_y, fill=gg))
    for k in range(1, 4):
        yy = ground_y + k * 13
        if yy < dy + dh + 4:
            svg.add(line(dx + 10, yy, dx + dw - 10, yy, stroke=pal["paving_dark"], sw=0.5, opacity=0.35))

    # 按远近排序
    if side == "south":
        order = sorted(proj, key=lambda t: -(t[0]["y"] + t[0]["d"] / 2))
    elif side == "north":
        order = sorted(proj, key=lambda t: t[0]["y"] + t[0]["d"] / 2)
    elif side == "east":
        order = sorted(proj, key=lambda t: t[0]["x"] + t[0]["w"] / 2)
    else:
        order = sorted(proj, key=lambda t: -(t[0]["x"] + t[0]["w"] / 2))
    depth_vals = [proj_depth(b, side, W, H) for b, _, _ in order]
    near_idx = []
    for i, (b, u, span) in enumerate(order):
        near_idx.append((b, u, span, i))

    for b, u, span in order:
        _draw_block_elevation(svg, b, X(u), span * s, ground_y, s, arch, pal, side)
    # 屋顶绿化/设备已由 _draw_block_elevation 处理

    # 前景树与人物
    if side in ("south", "west"):
        positions = [X(min_u) - 26, X(max_u) + 24, X(min_u + extent_u * 0.17), X(min_u + extent_u * 0.84)]
    else:
        positions = [X(min_u) - 24, X(max_u) + 22, X(min_u + extent_u * 0.2)]
    for j, tx in enumerate(positions):
        if dx + 26 < tx < dx + dw - 26:
            tree_elev(svg, tx, ground_y + 4, s * (6.4 + 1.8 * (j % 2)), pal, seed=20 + j, opacity=0.95)
    # 人物（按 1.7m 真实高度）
    person_xs = [X(min_u) + extent_u * s * frac for frac in (0.16, 0.235, 0.51, 0.56, 0.72, 0.83, 0.9)]
    for j, px_ in enumerate(person_xs):
        if dx + 30 < px_ < dx + dw - 30:
            person(svg, px_, ground_y + 5, max(9.5, 1.72 * s), color=pal["line"], opacity=0.72, pose=j % 2)

    # 标高符号
    _level_marks(svg, X(max_u) + 26, ground_y, s, max_h, pal, st, direction)
    # 尺寸标注
    dim_h(svg, X(min_u), X(max_u), ground_y + 40, f"{extent_u:.0f} m", pal["muted"], bg=pal["paper"], size=8.5)
    top_y = ground_y - max_h * s
    dim_v(svg, X(min_u) - 26, top_y, ground_y, f"{max_h:.1f} m", pal["muted"], bg=pal["paper"], size=8.5)
    # 总高度参考线（限高）
    limit = analysis["indicators"]["height_limit_m"]
    if limit > max_h + 0.2:
        ly = ground_y - limit * s
        svg.add(line(X(min_u) - 42, ly, X(max_u) + 42, ly, stroke=pal["accent"], sw=0.9, dash="7 4", opacity=0.75))
        svg.add(text(X(min_u) - 42, ly - 5, f"规划限高 {limit:g}m", size=7.6, fill=pal["accent"], weight="bold"))

    # 视点信息 & 材质引线
    svg.add(text(62, 172, meta["view"], size=8.8, fill=pal["muted"], spacing=0.8))
    svg.add(text(62, 222, direction["name"], size=42, fill=pal["ink"], opacity=0.07, weight="bold"))
    _material_callouts(svg, direction, arch, pal, X(min_u), X(max_u), ground_y, s, max_h, dx, dw)

    # 侧栏
    sx, sy, sw, sh = layout["sidebar"]
    y = sidebar_heading(svg, layout, sy + 26, "立面信息", "ELEVATION DATA")
    rows = [
        ("立面朝向", meta["cn"].replace("图", "")),
        ("立面风格", style),
        ("最高点", f"{max_h:.1f} m / {st['max_floors']}F"),
        ("建筑面宽", f"{extent_u:.0f} m"),
        ("主要材料数", f"{min(len(mats), 5)} 种"),
        ("三段式", "基座 / 标准段 / 冠部"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=25.5, font_size=9.3)
    y += 16
    y = sidebar_heading(svg, layout, y, "材料与色彩", "MATERIALS")
    swatches = {
        "courtyard": [("白色肌理涂料", pal["facade"]), ("木纹铝板格栅", pal["timber"]), ("深灰窗框 / 金属屋面", pal["roof"]), ("Low-E 中空玻璃", pal["glass"])],
        "staggered": [("云白铝板", pal["facade"]), ("浅灰竖向百叶", pal["facade_side"]), ("Low-E 玻璃幕墙", pal["glass"]), ("木色露台铝板", pal["timber"])],
        "cluster": [("清水红砖", pal["facade"]), ("耐候钢", pal.get("corten", pal["accent"])), ("深灰钢框", pal["frame"]), ("超白工业玻璃", pal["glass"])],
    }.get(arch, [])
    for name, col in swatches:
        svg.add(rect(sx + 16, y - 7, 22, 13, fill=col, stroke=pal["ink"], sw=0.7, rx=1))
        svg.add(text(sx + 46, y + 4, name, size=8.9, fill=pal["ink"]))
        y += 22.5
    y += 12
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    for label, kind in [("实墙 / 基座", "wall"), ("玻璃窗 / 幕墙", "glass"), ("木格栅 / 金属遮阳", "terrace"), ("金属屋面 / 女儿墙", "core"), ("屋顶绿化 / 露台", "green")]:
        col = {"wall": pal["facade"], "glass": pal["glass"], "terrace": pal["timber"], "core": pal["roof"], "green": pal["roof_green"]}[kind]
        svg.add(rect(sx + 16, y - 7, 24, 13, fill=col, stroke=pal["ink"], sw=0.7, rx=1))
        svg.add(text(sx + 48, y + 4, label, size=8.7, fill=pal["ink"]))
        y += 22
    y += 12
    y = sidebar_heading(svg, layout, y, "立面要点", "NOTES")
    for t, d in [
        ("基座", "首层及裙房强调通透与人体尺度，入口设深檐/雨棚，沿街界面连续可渗透。"),
        ("标准段", direction["facade"].get("proportion", "统一开窗模数与材料分格，控制虚实比例。")),
        ("冠部", "女儿墙收边、屋顶设备内藏；露台与绿化形成第五立面的层次。"),
    ]:
        if y > 892:
            break
        svg.add(text(sx + 16, y + 4, t, size=9.2, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 16, y + 19, d, 8.4, pal["muted"], sw - 34, line_h=12.6)
        y += 8

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


def proj_depth(b: dict, side: str, W: float, H: float) -> float:
    if side == "south":
        return -(b["y"] + b["d"] / 2)
    if side == "north":
        return b["y"] + b["d"] / 2
    if side == "east":
        return b["x"] + b["w"] / 2
    return -(b["x"] + b["w"] / 2)


def _draw_block_elevation(svg: SVG, b: dict, x: float, w: float, ground_y: float, s: float, arch: str, pal: dict, side: str) -> None:
    h = b["height_m"]
    hpx = h * s
    top = ground_y - hpx
    floor_h_px = 4.2 * s
    ground_h_px = 4.5 * s
    if w < 3:
        return
    # 阴影在地面
    svg.add(rect(x + 4, ground_y - 2, w + 8, 5, fill=pal["shadow"], opacity=0.12))
    # 体量底色
    if arch == "cluster":
        base = pal["facade"]
        shade = pal["facade_side"]
    elif arch == "courtyard":
        base = pal["facade"]
        shade = pal["facade_side"]
    else:
        base = pal["facade"]
        shade = pal["facade_side"]
    g = svg.linear([("0%", pal["facade_light"] if arch != "cluster" else pal["facade_light"]), ("45%", base), ("100%", shade)], x1="0%", y1="0%", x2="100%", y2="0%")
    svg.add(rect(x, top, w, hpx, fill=g, stroke=pal["ink"], sw=0.9, opacity=0.98))

    # 层数与开间参数
    floors = int(b["floors"])
    n_bay = max(1, int(round((b["w"] if side in ("south", "north") else b["d"]) / 3.6)))
    bay_w = w / n_bay
    glass_grad = svg.linear([("0%", pal["glass_light"]), ("45%", pal["glass"]), ("100%", pal["glass_dark"])], x1="0%", y1="0%", x2="0%", y2="100%")
    roof_style = b.get("roof", "green")

    if arch == "courtyard":
        # 白墙 + 深檐 + 木格栅
        svg.add(rect(x, ground_y - ground_h_px, w, ground_h_px, fill=pal["facade_side"], opacity=0.55))
        for fl in range(floors):
            y_fl = ground_y - (ground_h_px + fl * floor_h_px) if fl > 0 else ground_y
            top_fl = y_fl - (ground_h_px if fl == 0 else floor_h_px)
            # 楼层线
            svg.add(line(x, y_fl, x + w, y_fl, stroke=pal["ink"], sw=0.6, opacity=0.35))
            # 窗带：大窗 55% 宽，两侧留白墙
            win_h = floor_h_px * (0.48 if fl > 0 else 0.58)
            wy = top_fl + floor_h_px * 0.24
            pad_x = bay_w * 0.14
            svg.add(rect(x + pad_x, wy, w - pad_x * 2, win_h, fill=glass_grad, opacity=0.96))
            svg.add(rect(x + pad_x, wy, w - pad_x * 2, win_h, fill="none", stroke=pal["frame"], sw=0.9))
            for k in range(1, n_bay):
                xx = x + k * bay_w
                svg.add(line(xx, wy, xx, wy + win_h, stroke=pal["frame"], sw=0.75))
            # 木格栅竖线（标准层）
            if fl > 0:
                n_fin = max(3, int(w / max(5.5, s * 1.1)))
                for k in range(n_fin + 1):
                    xx = x + (w - pad_x * 2) * k / n_fin + pad_x
                    svg.add(line(xx, wy - 1, xx, wy + win_h + 1, stroke=pal["timber"], sw=1.15, opacity=0.78))
            # 窗台线
            svg.add(line(x, wy + win_h + 1.2, x + w, wy + win_h + 1.2, stroke=pal["ink"], sw=0.7, opacity=0.45))
        # 深色踢脚 / 基座
        svg.add(rect(x, ground_y - 0.9 * s, w, 0.9 * s, fill=pal["facade_side"], opacity=0.9))
        # 入口门洞
        if (side == "south" and b["id"] in ("S", "W", "E")) or (side == "west" and b["id"] in ("W", "S")) or (side == "north" and b["id"] == "N"):
            dw = min(w * 0.24, s * 9.0)
            dx_ = x + w * (0.5 if b["id"] in ("S", "W", "N") else 0.35) - dw / 2
            dh_ = ground_h_px * 0.72
            svg.add(rect(dx_, ground_y - dh_, dw, dh_, fill=pal["glass_dark"], opacity=0.8, stroke=pal["frame"], sw=0.8))
            svg.add(line(dx_ + dw / 2, ground_y - dh_, dx_ + dw / 2, ground_y, stroke=pal["frame"], sw=0.9))
            # 深檐雨棚
            svg.add(rect(dx_ - s * 1.6, ground_y - dh_ - s * 0.55, dw + s * 3.2, s * 0.38, fill=pal["timber_dark"], opacity=0.92))
    elif arch == "staggered":
        # 云白铝板 + 横向玻璃带 + 竖向百叶
        for fl in range(floors):
            y_fl = ground_y - (ground_h_px + fl * floor_h_px) if fl > 0 else ground_y
            top_fl = y_fl - (ground_h_px if fl == 0 else floor_h_px)
            fh = ground_h_px if fl == 0 else floor_h_px
            svg.add(line(x, y_fl, x + w, y_fl, stroke=pal["frame"], sw=0.65, opacity=0.4))
            win_y = top_fl + fh * 0.26
            win_h = fh * (0.48 if fl > 0 else 0.56)
            # 白色横向窗间墙
            svg.add(rect(x, top_fl, w, fh * 0.26, fill=pal["facade_light"], opacity=0.45))
            svg.add(rect(x, win_y, w, win_h, fill=glass_grad, opacity=0.97))
            svg.add(rect(x, win_y, w, win_h, fill="none", stroke=pal["frame"], sw=0.8))
            # 竖向分格
            for k in range(1, n_bay + 1):
                xx = x + k * bay_w
                if k < n_bay:
                    svg.add(line(xx, win_y, xx, win_y + win_h, stroke=pal["frame"], sw=0.7, opacity=0.85))
            # 横向遮阳/金属带
            svg.add(rect(x, win_y - 2.0, w, 2.4, fill=pal["frame"], opacity=0.78))
            svg.add(rect(x, win_y + win_h - 1.2, w, 2.2, fill=pal["facade_side"], opacity=0.95))
            # 竖向百叶（局部，每两开间一组）
            if fl > 0:
                for k in range(0, n_bay, 2):
                    for j in range(4):
                        xx = x + k * bay_w + (j + 0.5) * bay_w / 5
                        svg.add(line(xx, win_y - 1, xx, win_y + win_h + 1, stroke=pal["frame"], sw=0.9, opacity=0.5))
        # 入口雨棚
        if side == "south" and b["id"] == "P":
            cw = w * 0.34
            cx = x + w * 0.5 - cw / 2
            svg.add(rect(cx, ground_y - ground_h_px * 0.72, cw, ground_h_px * 0.72, fill=pal["glass_dark"], opacity=0.82, stroke=pal["frame"], sw=0.9))
            svg.add(rect(cx - 5, ground_y - ground_h_px * 0.78 - 2.5, cw + 10, 3.2, fill=pal["frame"], opacity=0.9))
            for k in range(1, 6):
                svg.add(line(cx + cw * k / 6, ground_y - ground_h_px * 0.72, cx + cw * k / 6, ground_y, stroke=pal["frame"], sw=0.6))
    else:
        # 红砖 + 钢框大玻璃 + 耐候钢
        steel = pal["frame"]
        # 砖缝水平肌理
        n_course = max(4, int(hpx / 4.5))
        for k in range(1, n_course):
            yy = top + k * hpx / n_course
            svg.add(line(x, yy, x + w, yy, stroke=pal["facade_side"], sw=0.45, opacity=0.45))
        # 每层钢框大窗
        for fl in range(floors):
            fh = ground_h_px if fl == 0 else floor_h_px
            y_fl = ground_y - (ground_h_px + fl * floor_h_px) if fl > 0 else ground_y
            top_fl = y_fl - fh
            svg.add(line(x, y_fl, x + w, y_fl, stroke=steel, sw=0.8, opacity=0.55))
            win_y = top_fl + fh * 0.2
            win_h = fh * (0.62 if fl == 0 else 0.58)
            # 每个开间一扇工业钢窗；局部实墙间隔
            for k in range(n_bay):
                bx = x + k * bay_w + bay_w * 0.12
                bw_ = bay_w * 0.76
                if fl > 0 and (k + fl) % 5 == 3:
                    continue  # 实墙留白
                svg.add(rect(bx, win_y, bw_, win_h, fill=glass_grad, opacity=0.96))
                svg.add(rect(bx, win_y, bw_, win_h, fill="none", stroke=steel, sw=1.15))
                svg.add(line(bx + bw_ / 2, win_y, bx + bw_ / 2, win_y + win_h, stroke=steel, sw=0.65))
                if win_h > 12:
                    svg.add(line(bx, win_y + win_h * 0.45, bx + bw_, win_y + win_h * 0.45, stroke=steel, sw=0.55))
            # 层间钢带
            svg.add(rect(x, top_fl, w, 1.8, fill=steel, opacity=0.55))
        # 底层入口：红砖柱 + 大玻璃 + 耐候钢雨棚
        if side == "south" and b["id"] in ("1", "2", "3"):
            cw = min(w * 0.72, s * 18)
            cx = x + w * 0.5 - cw / 2
            svg.add(rect(cx, ground_y - ground_h_px * 0.82, cw, ground_h_px * 0.82, fill=glass_grad, opacity=0.9, stroke=steel, sw=1.2))
            for k in range(1, 5):
                svg.add(line(cx + cw * k / 5, ground_y - ground_h_px * 0.82, cx + cw * k / 5, ground_y, stroke=steel, sw=0.65))
            svg.add(rect(cx - 4, ground_y - ground_h_px * 0.88 - 2.2, cw + 8, 3.0, fill=pal.get("corten", pal["accent"]), opacity=0.95))
        elif side == "east" and b["id"] == "7":
            svg.add(rect(x + w * 0.3, ground_y - ground_h_px * 0.8, w * 0.45, ground_h_px * 0.8, fill=steel, opacity=0.85))

    # 女儿墙 / 冠部
    wp = 0.9 * s
    svg.add(rect(x, top, w, wp, fill=pal["roof"], opacity=0.96))
    svg.add(line(x, top + wp, x + w, top + wp, stroke=pal["ink"], sw=0.8, opacity=0.6))
    svg.add(rect(x, top, w, 3.0, fill=pal["line"], opacity=0.75))
    # 屋顶绿化 / 露台 / 光伏
    if roof_style == "green":
        svg.add(rect(x + 2, top - 1.8, w - 4, 2.4, fill=pal["roof_green"], opacity=0.95))
        n_tree = max(1, int(w / 52))
        for k in range(n_tree):
            tx = x + 16 + (w - 32) * k / max(1, n_tree - 1)
            svg.add(circle(tx, top - 5.5, min(7.5, max(3.2, w * 0.03)), fill=pal["landscape_dark"], opacity=0.9))
            svg.add(circle(tx - 1.5, top - 7, min(5.0, max(2.0, w * 0.02)), fill=pal["landscape"], opacity=0.85))
    elif roof_style == "terrace":
        svg.add(rect(x + 4, top - 2.0, w - 8, 2.2, fill=pal["timber"], opacity=0.95))
        # 栏杆
        for k in range(int(w / 6) + 1):
            svg.add(line(x + 4 + k * 6, top - 5.0, x + 4 + k * 6, top - 1.0, stroke=pal["frame"], sw=0.5, opacity=0.7))
        svg.add(line(x + 4, top - 5.0, x + w - 4, top - 5.0, stroke=pal["frame"], sw=0.8, opacity=0.8))
        n_p = max(1, int(w / 74))
        for k in range(n_p):
            px_ = x + 18 + (w - 36) * k / max(1, n_p - 1)
            svg.add(rect(px_ - 2, top - 8.5, 4.5, 3.4, fill=pal["landscape_dark"], opacity=0.9))
    elif roof_style == "solar":
        n_pan = max(2, int(w / 22))
        for k in range(n_pan):
            px_ = x + 8 + k * (w - 20) / max(1, n_pan - 1)
            if px_ + 15 > x + w:
                break
            svg.add(polygon([(px_, top - 1.2), (px_ + 14, top - 1.2), (px_ + 12, top - 6.0), (px_ - 2, top - 6.0)],
                            fill=pal["glass_dark"], opacity=0.86, stroke=pal["frame"], sw=0.45))
        # 内藏设备箱
        if w > 70:
            svg.add(rect(x + w - 26, top - 5.5, 16, 5.5, fill=pal["roof"], opacity=0.95, stroke=pal["frame"], sw=0.5))


def _level_marks(svg: SVG, x: float, ground_y: float, s: float, max_h: float, pal: dict, st: dict, direction: dict) -> None:
    levels = [0.0, 4.5]
    z = 4.5 + 4.2
    while z < max_h - 0.5:
        levels.append(z)
        z += 4.2
    levels.append(max_h)
    levels = sorted(set(round(v, 1) for v in levels))
    # 只标注首尾和每两层，避免拥挤
    shown = [levels[0], levels[1]] + [v for i, v in enumerate(levels[2:-1]) if i % 2 == 0] + [levels[-1]]
    for v in shown:
        y = ground_y - v * s
        svg.add(line(x - 6, y, x + 6, y, stroke=pal["ink"], sw=0.7))
        if v == 0:
            lab = "±0.000"
        elif v == max_h:
            lab = f"{v:.2f} (女儿墙顶)"
        else:
            lab = f"{v:.3f}"
        svg.add(polygon([(x, y), (x - 4.5, y - 7), (x + 4.5, y - 7)], fill="none", stroke=pal["ink"], sw=0.7))
        svg.add(text(x + 9, y + 2.6, lab, size=7.4, fill=pal["muted"]))


def _material_callouts(svg: SVG, direction: dict, arch: str, pal: dict, xmin: float, xmax: float, ground_y: float, s: float, max_h: float, dx: float, dw: float) -> None:
    arch = arch
    callouts = {
        "courtyard": [("深灰金属屋面 + 内藏设备", 0.78, 0.96), ("木纹铝板格栅 + 深檐", 0.62, 0.72), ("白色肌理涂料墙面", 0.36, 0.52)],
        "staggered": [("云白铝板 + 横向窗间墙", 0.72, 0.88), ("Low-E 玻璃 + 竖向百叶", 0.48, 0.64), ("木色露台 + 屋顶花园", 0.26, 0.92)],
        "cluster": [("耐候钢雨棚 + 深灰钢框", 0.66, 0.84), ("钢框大玻璃工业窗", 0.48, 0.6), ("清水红砖墙面", 0.32, 0.42)],
    }.get(arch, [])
    for i, (label, fx, fz) in enumerate(callouts):
        tx = xmin + (xmax - xmin) * fx
        ty = ground_y - max_h * s * fz
        # 标在右侧/左侧外缘，交错放置
        right = i % 2 == 0
        lx = (xmax + 42) if right else (xmin - 42)
        if right and lx + 150 > dx + dw:
            lx = xmax - 150
        ly = ty - 16 + i * 8
        svg.add(line(tx, ty, lx, ly, stroke=pal["ink"], sw=0.7, opacity=0.6))
        svg.add(circle(tx, ty, 2.6, fill=pal["accent"]))
        fs = 8.2
        tw = sum(1.0 if ord(c) > 255 else 0.56 for c in label) * fs + 14
        bx = lx if right else lx - tw
        svg.add(rect(bx, ly - fs - 2, tw, fs + 9, fill=pal["paper"], opacity=0.92, stroke=pal["ink"], sw=0.55, rx=2))
        svg.add(text(bx + tw / 2, ly + 1.5, label, size=fs, fill=pal["ink"], anchor="middle"))
