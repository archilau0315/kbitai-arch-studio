"""屋顶平面图与地下车库平面图。"""
from __future__ import annotations

from pathlib import Path

from common import fmt_int, fmt_num, fmt_pct
from draw_common import kv_table, legend, new_sheet, north_arrow, scale_bar, sidebar_heading
from draw_plan import (
    PlanMap, context_texts, draw_boundaries, draw_context, draw_landscape, draw_north_and_scale,
    draw_road_labels, draw_roof_blocks, draw_trees,
)
from svg_kit import circle, fit_text, line, multiline, path, polygon, polyline, rect, text


def _apply_scale(svg, layout: dict, pal: dict, scale_label: str) -> None:
    tx, ty, tw, th = layout["titleblock"]
    svg.add(rect(tx + tw - 108, ty + 26 * 2 + 1, 104, 22, fill=pal["paper"]))
    svg.add(text(tx + tw - 7, ty + 26 * 2 + 16.2, f"比 例  {scale_label}", size=8.0, fill=pal["muted"], anchor="end"))


def draw_roof_sheet(direction: dict, analysis: dict, pal: dict, sheet_no: str, out_svg: Path) -> Path:
    st = direction["stats"]
    notes = (
        f"屋顶是建筑的“第五立面”。方案屋面总面积约 {fmt_int(st['footprint_area_sqm'])}㎡，其中绿化屋面与可上人露台约 {fmt_int(st['roof_green_area_sqm'])}㎡，"
        "其余布置光伏阵列、采光天窗与内藏式设备。屋顶绿化按简式种植屋面控制，需设置防水层、耐根穿刺层、蓄排水层与过滤层；"
        "屋顶绿化不计入强制绿地率，仅作为生态与空间品质加分项。屋面排水、女儿墙收口与设备基础需在深化阶段专项设计。"
    )
    title = "屋顶层平面图"
    svg, layout = new_sheet(title, "ROOF PLAN · FIFTH FACADE", direction, analysis, pal, sheet_no, notes=notes)
    m = PlanMap(layout, analysis, context=True)
    _apply_scale(svg, layout, pal, m.scale_label())

    draw_context(svg, m, pal, alpha=0.65)
    draw_road_labels(svg, m, pal, context_texts(analysis))
    sp = draw_landscape(svg, m, direction, analysis, pal)
    draw_boundaries(svg, m, analysis, pal)
    draw_roof_blocks(svg, m, direction, pal)
    draw_north_and_scale(svg, m, pal)

    # 屋面说明引线
    env = direction["massing"]["envelope"]
    _add_tag(svg, m, "绿化屋面 / 屋顶花园", env["x0"] + 16, env["y0"] + 70, env["x0"] + 28, env["y0"] + 92, pal, pal["accent2"])
    _add_tag(svg, m, "光伏阵列 · 设备内藏", env["x1"] - 25, env["y1"] - 40, env["x1"] - 45, env["y1"] - 22, pal, pal["muted"])
    svg.add(text(1178, 172, "屋顶绿化不计入强制绿地率", size=8.5, fill=pal["muted"], anchor="end"))
    svg.add(text(1178, 902, f"屋顶绿化 / 露台约 {fmt_int(st['roof_green_area_sqm'])}㎡ ｜ 屋面总面积约 {fmt_int(st['footprint_area_sqm'])}㎡", size=8.0, fill=pal["muted"], anchor="end"))

    sx, sy, sw, sh = layout["sidebar"]
    y = sidebar_heading(svg, layout, sy + 26, "屋顶指标", "ROOF DATA")
    rows = [
        ("屋面总面积（基底）", f"{fmt_int(st['footprint_area_sqm'])} ㎡"),
        ("屋顶绿化 / 露台", f"约 {fmt_int(st['roof_green_area_sqm'])} ㎡"),
        ("最高点（含女儿墙）", f"{st['max_height_m']:.1f} m"),
        ("最高层数", f"{st['max_floors']} F"),
        ("屋顶利用", "花园 / 露台 / 光伏 / 设备"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=26, font_size=9.3)
    y += 16
    y = sidebar_heading(svg, layout, y, "屋面类型", "ROOF TYPES")
    for b in direction["blocks"]:
        label = {"green": "种植屋面", "terrace": "可上人露台", "solar": "光伏 + 检修屋面"}.get(b.get("roof"), "屋面")
        col = pal["roof_green"] if b.get("roof") == "green" else (pal["timber"] if b.get("roof") == "terrace" else pal["glass"])
        svg.add(rect(sx + 16, y - 5, 12, 11, fill=col, opacity=0.9, rx=2))
        svg.add(text(sx + 34, y + 5, f"{b['id']} · {b['name']}", size=8.8, fill=pal["ink"]))
        svg.add(text(sx + sw - 16, y + 5, f"{label} / {b['height_m']:.1f}m", size=7.9, fill=pal["muted"], anchor="end"))
        y += 20.0
    y += 14
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    y = legend(svg, sx + 16, y + 6, [
        ("green", "种植屋面"), ("terrace", "露台 / 木平台"), ("solar", "光伏阵列"),
        ("wall", "女儿墙 / 屋面边界"), ("core", "屋顶设备 / 机房"), ("tree", "屋顶乔木"),
        ("glass", "采光天窗"), ("paving", "屋面检修通道"),
    ], pal, cols=2, col_w=154, row_h=23, font_size=8.5)
    y += 14
    y = sidebar_heading(svg, layout, y, "设计要点", "NOTES")
    for t, d in [
        ("第五立面", "屋顶体量与塔楼高度呼应，低层屋面形成可进入的露台与花园，削弱大体量压迫感。"),
        ("构造层次", "种植屋面：防水层 + 耐根穿刺层 + 蓄排水层 + 种植土；乔木需局部加厚并做抗风固定。"),
        ("设备与排水", "电梯机房、空调与光伏设备结合女儿墙或构架内藏，避免突破限高；屋面找坡与溢流口同步设计。"),
    ]:
        if y > 892:
            break
        svg.add(text(sx + 16, y + 4, t, size=9.2, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 16, y + 19, d, 8.4, pal["muted"], sw - 34, line_h=12.6)
        y += 8

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg


def _add_tag(svg, m: PlanMap, label: str, x: float, y: float, tx: float, ty: float, pal: dict, color: str) -> None:
    sx, sy = m.X(x), m.Y(y)
    ex, ey = m.X(tx), m.Y(ty)
    svg.add(line(sx, sy, ex, ey, stroke=color, sw=0.9, dash="3 2"))
    svg.add(circle(sx, sy, 3.2, fill=color, stroke=pal["paper"], sw=1.0))
    fs = 8.4
    tw = sum(1.0 if ord(c) > 255 else 0.56 for c in label) * fs + 14
    svg.add(rect(ex, ey - fs - 4, tw, fs + 9, fill=pal["paper"], opacity=0.92, stroke=color, sw=0.6, rx=3))
    svg.add(text(ex + 7, ey + 0.5, label, size=fs, fill=color, weight="bold"))


def draw_basement_sheet(direction: dict, analysis: dict, pal: dict, sheet_no: str, out_svg: Path) -> Path:
    st = direction["stats"]
    ind = analysis["indicators"]
    b = st["basement"]
    br = b["rect"]
    demand = st["parking_demand"]
    provided = st["parking_provided"]
    levels = b["levels"]
    notes = (
        f"地下车库按 {levels} 层布置，总建筑面积约 {fmt_int(b['total_area_sqm'])}㎡，本层（B1）约 {fmt_int(b['per_level_area_sqm'])}㎡；"
        f"按每车位约 34㎡（含通道与设备分摊）估算，可提供机动车位约 {provided} 辆，满足任务书不少于 {demand} 辆的要求。"
        "车库坡道设于东侧次干道，避开南侧主入口广场；设备用房与人防预留区靠边角布置。地下轮廓、防火分区、充电车位比例、"
        "人防面积与抗浮防水需按地方规定及专项审批复核，本图为概念示意。"
    )
    title = "地下车库平面图（B1）"
    svg, layout = new_sheet(title, "BASEMENT PLAN · PARKING & SERVICES", direction, analysis, pal, sheet_no, notes=notes)
    m = PlanMap(layout, analysis, context=True)
    _apply_scale(svg, layout, pal, m.scale_label())

    draw_context(svg, m, pal, alpha=0.55)
    draw_road_labels(svg, m, pal, context_texts(analysis))
    draw_boundaries(svg, m, analysis, pal)
    # 场地底色
    svg.add(m.rect(0, 0, m.W, m.H, fill=pal["paper_alt"], opacity=0.7))

    # 地库轮廓
    x0, y0, bw, bd = br["x"], br["y"], br["w"], br["d"]
    cx0, cy0, cx1, cy1 = m.X(x0), m.Y(y0 + bd), m.X(x0 + bw), m.Y(y0)
    svg.add(m.rect(x0, y0, bw, bd, fill="#E4E1D8", stroke=pal["ink"], sw=2.6))
    svg.add(m.rect(x0 + 0.35, y0 + 0.35, bw - 0.7, bd - 0.7, fill="none", stroke=pal["ink"], sw=0.8, opacity=0.55))
    # 地库底纹
    for k in range(int(bw / 8.4) + 1):
        xx = x0 + 4.2 + k * 8.4
        if xx < x0 + bw - 1:
            svg.add(line(m.X(xx), cy0 + 5, m.X(xx), cy1 - 5, stroke=pal["muted"], sw=0.35, opacity=0.18))
    for k in range(int(bd / 8.4) + 1):
        yy = y0 + 4.2 + k * 8.4
        if yy < y0 + bd - 1:
            svg.add(line(cx0 + 5, m.Y(yy), cx1 - 5, m.Y(yy), stroke=pal["muted"], sw=0.35, opacity=0.18))

    # 停车带：双排背靠背 + 6m 车道
    stall_w, stall_d = 2.5, 5.2
    aisle = 6.0
    margin = 5.5
    ycur = y0 + margin
    row_idx = 0
    while ycur + stall_d * 2 <= y0 + bd - margin:
        # 两排背靠背车位
        for (ry, inout) in ((ycur, 0), (ycur + stall_d, 1)):
            n = int((bw - 2 * margin) / stall_w)
            start_x = x0 + margin
            for i in range(n + 1):
                xx = start_x + i * stall_w
                svg.add(line(m.X(xx), m.Y(ry), m.X(xx), m.Y(ry + stall_d), stroke=pal["muted"], sw=0.55, opacity=0.55))
            svg.add(m.rect(x0 + margin, ry, n * stall_w, stall_d, fill="none", stroke=pal["muted"], sw=0.7, opacity=0.65))
            # 车位编号示意短线与小方块（无障碍/充电车位点缀）
            if inout == 1 and row_idx == 0:
                for i in range(0, n, 11):
                    svg.add(m.rect(x0 + margin + i * stall_w + 0.3, ry + stall_d - 0.7, stall_w - 0.6, 0.45, fill=pal["accent2"], opacity=0.6))
            row_idx += 1
        ycur += stall_d * 2 + aisle
    # 停车带标签
    for i, lab_y in enumerate([y0 + margin + stall_d + 0.9, y0 + margin + stall_d * 4 + aisle + 0.9]):
        if lab_y < y0 + bd - 8:
            svg.add(m.rect(cx0 + 12, m.Y(lab_y + 1.2), 78, 17, fill=pal["paper"], opacity=0.9, rx=2))
            svg.add(text(cx0 + 51, m.Y(lab_y + 1.2) + 12, f"停车区 {'Ⅰ' if i == 0 else 'Ⅱ'} · 标准车位", size=7.8, fill=pal["ink"], weight="bold", anchor="middle"))

    # 塔楼核心筒落位（覆盖车位）
    for blk in direction["blocks"]:
        # 核心筒范围取本栋平面中部约 38% 宽、55% 深
        cw_, cd_ = blk["w"] * 0.40, blk["d"] * 0.58
        cx_, cy_ = blk["x"] + (blk["w"] - cw_) / 2, blk["y"] + (blk["d"] - cd_) / 2
        if cx_ < x0 + 1 or cy_ < y0 + 1 or cx_ + cw_ > x0 + bw - 1 or cy_ + cd_ > y0 + bd - 1:
            continue
        svg.add(m.rect(cx_, cy_, cw_, cd_, fill=pal["paper"], stroke=pal["ink"], sw=1.4, opacity=0.96))
        svg.add(m.rect(cx_ + 0.25, cy_ + 0.25, cw_ - 0.5, cd_ - 0.5, fill="none", stroke=pal["ink"], sw=0.5, opacity=0.4))
        p = m.P(cx_ + cw_ / 2, cy_ + cd_ / 2)
        lab = "楼电梯厅" if m.px(cw_) > 55 else "核心筒"
        svg.add(text(p[0], p[1] + 3, lab, size=7.8 if lab == "楼电梯厅" else 6.8, fill=pal["ink"], weight="bold", anchor="middle"))
        svg.add(text(p[0], p[1] + 13, f"上至 {blk['floors']}F", size=6.4, fill=pal["muted"], anchor="middle"))

    # 设备用房（东北角）与人防预留区（西北角）
    eq_w, eq_d = min(26.0, bw * 0.19), min(15.0, bd * 0.18)
    svg.add(m.rect(x0 + bw - eq_w - 5.5, y0 + bd - eq_d - 5.5, eq_w, eq_d, fill=pal["paper_alt"], stroke=pal["ink"], sw=1.3, opacity=0.97))
    p = m.P(x0 + bw - eq_w / 2 - 5.5, y0 + bd - eq_d / 2 - 5.5)
    svg.add(text(p[0], p[1] - 2, "设备用房", size=8.2, fill=pal["ink"], weight="bold", anchor="middle"))
    svg.add(text(p[0], p[1] + 10, "变配电 / 水泵 / 消防", size=6.6, fill=pal["muted"], anchor="middle"))
    rf_w, rf_d = min(30.0, bw * 0.22), min(16.0, bd * 0.19)
    svg.add(m.rect(x0 + 5.5, y0 + bd - rf_d - 5.5, rf_w, rf_d, fill=pal["paper_alt"], stroke=pal["ink"], sw=1.3, dash="5 3", opacity=0.97))
    p = m.P(x0 + 5.5 + rf_w / 2, y0 + bd - 5.5 - rf_d / 2)
    svg.add(text(p[0], p[1] - 2, "人防预留区", size=8.2, fill=pal["ink"], weight="bold", anchor="middle"))
    svg.add(text(p[0], p[1] + 10, "以当地人防审批为准", size=6.6, fill=pal["muted"], anchor="middle"))
    # 装卸/垃圾收集靠南侧边缘
    svg.add(m.rect(x0 + 5.5, y0 + 5.5, 20, 9.5, fill=pal["paper_alt"], stroke=pal["ink"], sw=1.1, opacity=0.95))
    p = m.P(x0 + 15.5, y0 + 10.2)
    svg.add(text(p[0], p[1] + 3, "装卸 / 垃圾收集", size=7.4, fill=pal["ink"], weight="bold", anchor="middle"))

    # 防火分区界线
    for frac in (0.36, 0.68):
        yy = y0 + bd * frac
        svg.add(line(cx0 + 8, m.Y(yy), cx1 - 8, m.Y(yy), stroke=pal["accent"], sw=1.4, dash="12 5 2 5", opacity=0.8))
    svg.add(text(cx1 - 12, m.Y(y0 + bd * 0.36) - 4, "防火分区界（示意）", size=7.0, fill=pal["accent"], anchor="end"))

    # 东侧双车道坡道
    rw, rd = 7.0, min(28.0, bd * 0.32)
    rx0, ry0 = x0 + bw - rw + 1.5, y0 + bd * 0.34
    svg.add(m.rect(rx0, ry0, rw, rd, fill=pal["paving"], stroke=pal["ink"], sw=1.5))
    svg.add(line(m.X(rx0 + rw / 2), m.Y(ry0 + 1), m.X(rx0 + rw / 2), m.Y(ry0 + rd - 1), stroke=pal["ink"], sw=0.8, dash="5 3"))
    for k in range(5):
        yy = ry0 + rd * (0.15 + 0.15 * k)
        svg.add(polygon([(m.X(rx0 + 1.2), m.Y(yy)), (m.X(rx0 + rw / 2 - 0.6), m.Y(yy + 1.6)), (m.X(rx0 + rw / 2 - 0.6), m.Y(yy - 0.2))],
                        fill=pal["ink"], opacity=0.55 if k % 2 == 0 else 0.3))
        svg.add(polygon([(m.X(rx0 + rw - 1.2), m.Y(yy)), (m.X(rx0 + rw / 2 + 0.6), m.Y(yy - 1.6)), (m.X(rx0 + rw / 2 + 0.6), m.Y(yy + 0.2))],
                        fill=pal["ink"], opacity=0.55 if k % 2 == 1 else 0.3))
    p = m.P(rx0 + rw / 2, ry0 + rd + 1.0)
    svg.add(rect(p[0] - 46, p[1], 92, 17, fill=pal["paper"], opacity=0.92, rx=2))
    svg.add(text(p[0], p[1] + 12, "车库坡道 · 双车道", size=7.6, fill=pal["ink"], weight="bold", anchor="middle"))
    # 坡道出入口箭头（东侧）
    ax, ay = m.X(x0 + bw + 1.0), m.Y(ry0 + rd * 0.5)
    svg.add(line(m.X(x0 + bw + 10), ay, m.X(x0 + bw + 1.0), ay, stroke=pal["accent"], sw=2.6, cap="round"))
    svg.add(polygon([(m.X(x0 + bw + 1.0), ay), (m.X(x0 + bw + 4.5), ay - 5), (m.X(x0 + bw + 4.5), ay + 5)], fill=pal["accent"]))
    svg.add(text(m.X(x0 + bw + 10.5), ay - 9, "车库出入口（东侧）", size=8.0, fill=pal["accent"], weight="bold", anchor="end"))

    # 车位总数标签
    p = m.P(x0 + bw * 0.52, y0 - 2.4)
    svg.add(rect(p[0] - 72, p[1] - 15, 144, 21, fill=pal["paper"], opacity=0.94, stroke=pal["ink"], sw=0.7, rx=3))
    svg.add(text(p[0], p[1], f"机动车位约 {provided} 辆 ｜ 地下 {levels} 层", size=8.6, fill=pal["ink"], weight="bold", anchor="middle"))

    draw_north_and_scale(svg, m, pal)
    svg.add(text(64, 236, "BASEMENT B1", size=54, fill=pal["ink"], opacity=0.055, weight="bold", spacing=2))
    svg.add(text(64, 260, "停车 · 设备 · 人防预留", size=9.5, fill=pal["muted"], spacing=1.4))

    # 侧栏
    sx, sy, sw, sh = layout["sidebar"]
    y = sidebar_heading(svg, layout, sy + 26, "地下层指标", "BASEMENT DATA")
    rows = [
        ("地下层数", f"{levels} 层"),
        ("地下总建筑面积", f"{fmt_int(b['total_area_sqm'])} ㎡"),
        ("B1 建筑面积", f"{fmt_int(b['per_level_area_sqm'])} ㎡"),
        ("机动车位（估算）", f"{provided} 辆"),
        ("任务书需求", f"≥ {fmt_int(demand)} 辆"),
        ("车位当量面积", "约 34 ㎡ / 辆"),
        ("坡道", "东侧双车道 1 处"),
        ("设备 / 人防", "边角预留"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=25, font_size=9.2)
    y += 16
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    y = legend(svg, sx + 16, y + 6, [
        ("parking", "标准停车位"), ("wall", "核心筒 / 塔楼落位"),
        ("core", "设备用房"), ("boundary", "用地红线"),
        ("paving", "车库坡道"), ("fire", "防火分区界"),
        ("setback", "地库轮廓线"), ("terrace", "装卸 / 垃圾房"),
    ], pal, cols=2, col_w=154, row_h=23, font_size=8.5)
    y += 14
    y = sidebar_heading(svg, layout, y, "设计要点", "NOTES")
    for t, d in [
        ("轮廓规整", "地库集中紧凑，避开南侧主入口广场与西侧滨水绿带，减少外墙与底板面积。"),
        ("坡道靠东", "车库坡道设于东侧次干道，右进右出并留缓冲；人员经核心筒电梯厅进入地面。"),
        ("设备与人防", "设备用房、消防水池与人防预留靠边角布置；充电车位、无障碍车位按当地标准预留。"),
    ]:
        if y > 892:
            break
        svg.add(text(sx + 16, y + 4, t, size=9.2, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 16, y + 19, d, 8.4, pal["muted"], sw - 34, line_h=12.6)
        y += 8

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg
