"""人视效果图场景一：主入口广场（城市界面与公共客厅）。"""
from __future__ import annotations

import random
from svg_kit import SVG, circle, ellipse, line, path, polygon, polyline, rect, text
from persp_kit import sky, sun_glow, clouds, distant_skyline, persp_facade, ground_paving, tree_fg, shrub, person_persp, planter
from persp_kit import PH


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
