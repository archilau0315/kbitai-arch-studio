"""各层平面图与场地/景观配景的绘制入口；细分实现见 plan_base / plan_site / plan_floors。

本模块保留原有的对外接口（PlanMap、scheme_spaces、draw_context 等），供 draw_site、
draw_service_plans、draw_axonometric、draw_diagrams、drawings 继续按原方式导入。
"""
from __future__ import annotations

from pathlib import Path

from common import fmt_int, fmt_num, fmt_pct
from draw_common import (  # noqa: F401
    KIND_STYLE, car_top, dim_h, dim_v, kv_table, legend, new_sheet, north_arrow, scale_bar,
    sidebar_heading, tree_elev, tree_top,
)
from massing import union_outline
from plan_base import PlanMap, block_rects, context_texts, in_rects, scheme_spaces, short_context
from plan_floors import (  # noqa: F401
    CORE_BAYS_PREF, ROLE_BAY, ROOM_TINT, draw_block_floor, draw_lower_roof, draw_overall_dims,
    draw_roof_blocks,
)
from plan_site import (  # noqa: F401
    draw_boundaries, draw_context, draw_entrance_markers, draw_landscape, draw_north_and_scale,
    draw_road_labels, draw_shadow_rect, draw_trees, roof_pattern,
)
from programs import role_labels, role_rooms
from svg_kit import SVG, circle, ellipse, fit_text, line, multiline, path, polygon, polyline, rect, text, wrap_text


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
