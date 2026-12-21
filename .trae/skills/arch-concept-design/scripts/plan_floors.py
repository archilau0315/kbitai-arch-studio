"""楼层平面绘制：房间排布、家具、核心筒、屋面块与总尺寸标注。"""
from __future__ import annotations

import random
import math
from draw_common import dim_h, dim_v
from programs import role_rooms
from svg_kit import SVG, circle, fit_text, line, path, rect, text

from plan_base import PlanMap, block_rects, in_rects, scheme_spaces
from plan_site import draw_shadow_rect, roof_pattern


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
