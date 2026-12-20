"""总平面图：城市关系、总图布局、交通组织、景观与指标表。"""
from __future__ import annotations

from pathlib import Path

from common import fmt_int, fmt_num, fmt_pct
from draw_common import kv_table, legend, new_sheet, sidebar_heading
from draw_plan import (
    PlanMap, context_texts, draw_boundaries, draw_context, draw_entrance_markers, draw_landscape,
    draw_north_and_scale, draw_roof_blocks, draw_road_labels, draw_trees, scheme_spaces,
)
from svg_kit import fit_text, line, multiline, rect, text


def _space_label(svg, m: PlanMap, label: str, x: float, y: float, tx: float, ty: float, pal: dict, color: str | None = None, anchor="start") -> None:
    color = color or pal["accent"]
    sx, sy = m.X(x), m.Y(y)
    ex, ey = m.X(tx), m.Y(ty)
    svg.add(line(sx, sy, ex, ey, stroke=color, sw=1.0, opacity=0.85, dash="3 2"))
    svg.add(rect(sx - 3, sy - 3, 6, 6, fill=color, stroke=pal["paper"], sw=1.0, rx=3))
    fs = 8.6
    tw = sum(1.0 if ord(c) > 255 else 0.58 for c in label) * fs + 16
    bx = ex if anchor == "start" else ex - tw
    svg.add(rect(bx, ey - fs - 4, tw, fs + 9, fill=pal["paper"], opacity=0.92, stroke=color, sw=0.7, rx=3))
    svg.add(text(bx + tw / 2, ey + 0.5, label, size=fs, fill=color, weight="bold", anchor="middle"))


def _apply_scale(svg, layout: dict, pal: dict, scale_label: str) -> None:
    tx, ty, tw, th = layout["titleblock"]
    svg.add(rect(tx + tw - 108, ty + 26 * 2 + 1, 104, 22, fill=pal["paper"]))
    svg.add(text(tx + tw - 7, ty + 26 * 2 + 16.2, f"比 例  {scale_label}", size=8.0, fill=pal["muted"], anchor="end"))


def draw_site_sheet(direction: dict, analysis: dict, pal: dict, sheet_no: str, out_svg: Path) -> Path:
    st = direction["stats"]
    ind = analysis["indicators"]
    notes = (
        f"总图策略：南侧退让主入口前场，首层公共功能沿城市界面展开；东侧集中机动车与后勤出入口，地下车库坡道避开主广场；"
        f"西侧滨水界面降低体量并预留步行通廊。计容 {fmt_num(st['gfa_above_sqm'], 0)}㎡，容积率 {st['far_actual']:.2f}，"
        f"建筑密度 {fmt_pct(st['coverage_ratio'])}，绿地率估算 {fmt_pct(st['green_ratio_est'])}（不含屋顶绿化），最高 {st['max_height_m']:.1f}m。"
        "本图为概念方案总平面示意，红线、市政管线、消防登高与竖向标高需专项复核。"
    )
    title = "总平面图"
    svg, layout = new_sheet(title, "MASTER PLAN · SITE & URBAN STRATEGY", direction, analysis, pal, sheet_no, notes=notes)
    m = PlanMap(layout, analysis, context=True)
    _apply_scale(svg, layout, pal, m.scale_label())

    draw_context(svg, m, pal)
    draw_road_labels(svg, m, pal, context_texts(analysis))
    sp = draw_landscape(svg, m, direction, analysis, pal)
    draw_boundaries(svg, m, analysis, pal)
    draw_trees(svg, m, direction, analysis, pal, sp, density=0.48)
    draw_roof_blocks(svg, m, direction, pal)
    draw_entrance_markers(svg, m, direction, analysis, pal)
    draw_north_and_scale(svg, m, pal)

    # 关键空间引线标注
    env = direction["massing"]["envelope"]
    arch = direction["archetype"]
    if arch == "courtyard" and "court" in sp:
        c = sp["court"]
        _space_label(svg, m, "中央水院", c["x"] + c["w"] * 0.28, c["y"] + c["d"] * 0.7,
                     c["x"] + c["w"] * 0.22, c["y"] + c["d"] * 0.92, pal, pal["accent2"], anchor="start")
        _space_label(svg, m, "屋顶花园 / 露台", env["x1"] - 15, env["y0"] + 68,
                     min(env["x1"] - 34, env["x1"] - 10), env["y0"] + 80, pal, pal["accent"], anchor="end")
    elif arch == "staggered" and "court" in sp:
        c = sp["court"]
        _space_label(svg, m, "中央下沉花园", c["x"] + c["w"] * 0.45, c["y"] + c["d"] * 0.35,
                     c["x"] + c["w"] * 0.35, c["y"] + c["d"] * 0.82, pal, pal["accent2"], anchor="start")
        _space_label(svg, m, "空中连桥 / 共享连廊", direction["blocks"][-1]["x"] + 8, direction["blocks"][-1]["y"] + 8,
                     env["x1"] - 10, env["y1"] - 8, pal, pal["accent"], anchor="end")
    elif arch == "cluster":
        lane = sp.get("main_lane", {})
        if lane:
            _space_label(svg, m, "创意主街", lane["x"] + 2, lane["y"] + 34,
                         lane["x"] + 2, lane["y"] + 46, pal, pal["accent"], anchor="start")
        _space_label(svg, m, "口袋庭院", env["x0"] + 9, env["y0"] + 30, env["x0"] + 16, env["y0"] + 24, pal, pal["accent2"], anchor="start")

    # 顶部小标
    svg.add(text(1178, 172, "北向朝上 · 比例见左下角", size=8.5, fill=pal["muted"], anchor="end", spacing=0.6))

    # 侧栏
    sx, sy, sw, sh = layout["sidebar"]
    y = sidebar_heading(svg, layout, sy + 26, "主要技术经济指标", "INDICATORS")
    rows = [
        ("用地面积", f"{fmt_int(st['site_area_sqm'])} ㎡"),
        ("计容建筑面积", f"{fmt_int(st['gfa_above_sqm'])} ㎡"),
        ("总建筑面积（含地下）", f"{fmt_int(st['gfa_above_sqm'] + st['basement']['total_area_sqm'])} ㎡"),
        ("容积率", f"{st['far_actual']:.2f}  ≤ {ind['far_max']:.2f}"),
        ("建筑密度", f"{fmt_pct(st['coverage_ratio'])}  ≤ {fmt_pct(ind['coverage_max'])}"),
        ("绿地率（地面估算）", f"{fmt_pct(st['green_ratio_est'])}  ≥ {fmt_pct(ind['green_min'])}"),
        ("建筑高度 / 层数", f"{st['max_height_m']:.1f} m / {st['max_floors']}F"),
        ("机动车位", f"{st['parking_provided']} 辆  ≥ {fmt_int(st['parking_demand'])}"),
        ("地下建筑面积", f"{fmt_int(st['basement']['total_area_sqm'])} ㎡（{st['basement']['levels']} 层）"),
        ("屋顶绿化 / 露台", f"约 {fmt_int(st['roof_green_area_sqm'])} ㎡"),
    ]
    y = kv_table(svg, sx + 16, y, sw - 32, rows, pal, row_h=25.5, font_size=9.1)
    y += 16
    y = sidebar_heading(svg, layout, y, "图例", "LEGEND")
    y = legend(svg, sx + 16, y + 6, [
        ("boundary", "用地红线"), ("setback", "建筑退线"),
        ("green", "地面绿地 / 庭院"), ("water", "水景"),
        ("terrace", "屋顶露台"), ("solar", "屋顶光伏"),
        ("paving", "广场铺装 / 步道"), ("fire", "消防通道（预留）"),
    ], pal, cols=2, col_w=154, row_h=23, font_size=8.5)
    y += 14
    y = sidebar_heading(svg, layout, y, "空间结构", "CONCEPT")
    for mv in direction.get("spatial_moves", [])[:3]:
        if y > 900:
            break
        svg.add(rect(sx + 16, y - 5, 8, 13, fill=pal["accent"], opacity=0.85, rx=1))
        svg.add(text(sx + 30, y + 5.5, mv["title"], size=9.2, fill=pal["ink"], weight="bold"))
        y = multiline(svg, sx + 30, y + 19.5, mv["desc"], 8.3, pal["muted"], sw - 48, line_h=12.4)
        y += 8

    # 图内小注：退线数据
    p = m.P(0, 0)
    sb = ind["setbacks_m"]
    svg.add(text(1178, 902, f"退线：北 {sb['north']:g}m / 南 {sb['south']:g}m / 东 {sb['east']:g}m / 西 {sb['west']:g}m", size=8.0, fill=pal["muted"], anchor="end"))

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg
