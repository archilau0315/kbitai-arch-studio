"""人视效果图场景二：中央庭院 / 下沉花园 / 创意主街。"""
from __future__ import annotations

import random
from svg_kit import SVG, circle, ellipse, line, path, polygon, polyline, rect, text
from persp_kit import qcell, sky, sun_glow, clouds, persp_facade, ground_paving, tree_fg, shrub, person_persp, planter
from persp_kit import PH


def scene_courtyard(direction: dict, analysis: dict, pal: dict, svg: SVG) -> None:
    arch = direction["archetype"]
    rnd = random.Random(202 + ord(direction["id"]))
    horizon = int(PH * 0.52)
    vp = (960, 520)
    variant = "day" if arch != "cluster" else "dusk"
    sky(svg, pal, horizon, variant)
    sun_glow(svg, 1380 if arch != "cluster" else 1420, 170, 280, pal, opacity=0.55 if arch == "cluster" else 0.6)
    clouds(svg, rnd, horizon, pal, count=5, opacity=0.35)
    # 地面
    if arch == "cluster":
        ground_paving(svg, horizon, PH, vp[0], vp[1], pal, "#C6B49D", "#A8957D", "#6B5B48", n_rad=11, n_trans=11, opacity=0.45)
    else:
        ground_paving(svg, horizon, PH, vp[0], vp[1], pal, pal["paving_light"], pal["paving"], pal["paving_dark"], n_rad=11, n_trans=10, opacity=0.34)

    # 左右建筑立面
    qL = [(-30, 1110), (706, 574), (706, 332), (-30, -10)]
    qR = [(1214, 574), (1950, 1110), (1950, -10), (1214, 332)]
    rows = 5 if arch != "staggered" else 6
    persp_facade(svg, qL, cols=7, rows=rows, pal=pal, arch=arch, shade=0.04, warm=(arch != "cluster"))
    persp_facade(svg, qR, cols=7, rows=rows, pal=pal, arch=arch, shade=0.10, warm=(arch != "cluster"))
    # 顶部压线
    svg.add(polyline([qL[3], qL[2]], stroke=pal["ink"], sw=6, opacity=0.8))
    svg.add(polyline([qR[2], qR[3]], stroke=pal["ink"], sw=6, opacity=0.8))

    # 中央背景墙
    if arch == "courtyard":
        svg.add(rect(706, 332, 508, 246, fill=pal["facade"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(706, 332, 508, 248, fill=svg.linear([("0%", pal["facade_light"]), ("100%", pal["facade_side"])]), opacity=0.55))
        # 灰瓦檐口
        svg.add(polygon([(684, 332), (1236, 332), (1222, 312), (698, 312)], fill=pal["roof"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(706, 344, 508, 12, fill=pal["shadow"], opacity=0.18))
        # 月洞门 + 洞后庭院
        cid = svg.uid("moon")
        svg.add_def(f'<clipPath id="{cid}"><circle cx="960" cy="466" r="94"/></clipPath>')
        svg.add(f'<g clip-path="url(#{cid})">')
        svg.add(rect(850, 350, 220, 230, fill=svg.linear([("0%", "#DDE9D4"), ("100%", "#9DB88E")])))
        # 洞内竹林与水面
        svg.add(rect(850, 520, 220, 48, fill=pal["water"], opacity=0.9))
        for k in range(6):
            bx = 880 + k * 30
            svg.add(line(bx, 545, bx + rnd.uniform(-10, 10), 390 + rnd.uniform(0, 40), stroke=pal["landscape_dark"], sw=3.0, opacity=0.8))
            for j in range(4):
                svg.add(ellipse(bx + rnd.uniform(-16, 16), 420 + j * 26, 16, 6, fill=pal["landscape"], opacity=0.8))
        svg.add("</g>")
        svg.add(circle(960, 466, 94, fill="none", stroke=pal["roof"], sw=8))
        svg.add(circle(960, 466, 99, fill="none", stroke=pal["ink"], sw=1.2, opacity=0.6))
        # 两侧木格栅墙面
        for base_x, w_ in ((730, 128), (1062, 128)):
            svg.add(rect(base_x, 392, w_, 176, fill=pal["timber"], opacity=0.24, stroke=pal["timber_dark"], sw=1.0))
            for k in range(1, 12):
                xx = base_x + k * w_ / 12
                svg.add(line(xx, 392, xx, 568, stroke=pal["timber"], sw=2.2, opacity=0.85))
        # 水院倒影池（前景）
        pool = [(838, 578), (1082, 578), (1360, 1080), (560, 1080)]
        svg.add(polygon([(818, 578), (1102, 578), (1392, 1080), (528, 1080)], fill=pal["paving"], stroke=pal["paving_dark"], sw=1.0))
        wg = svg.linear([("0%", pal["water_light"]), ("55%", pal["water"]), ("100%", pal["water_dark"])])
        svg.add(polygon(pool, fill=wg, stroke=pal["water_dark"], sw=1.0))
        # 倒影 & 波光
        svg.add(polygon([(884, 598), (1036, 598), (1170, 880), (760, 880)], fill="#E6F1EA", opacity=0.22))
        for k in range(12):
            t = (k + 1) / 13
            yy = 590 + (1080 - 590) * t ** 1.5
            x1 = 960 - (960 - 560) * t - rnd.uniform(0, 40)
            x2 = x1 + rnd.uniform(28, 100) * (0.4 + t)
            svg.add(line(x1, yy, min(x2, 1360), yy, stroke=pal["paper"], sw=1.6, opacity=0.35))
        # 汀步
        for k in range(6):
            t = 0.12 + k * 0.14
            yy = 590 + 490 * t ** 1.6
            cw_ = 44 + 120 * t
            cx_ = 960 - (k - 2.5) * (12 + 32 * t)
            svg.add(ellipse(cx_, yy, cw_ / 2, cw_ / 5.5, fill=pal["paving_light"], stroke=pal["paving_dark"], sw=2.0, opacity=0.97))
        # 池边树
        for (tx, ty, th_) in [(700, 640, 210), (1245, 655, 225)]:
            tree_fg(svg, tx, ty, th_, pal, seed=int(tx), opacity=0.96)
        # 灯笼
        for (lx, ly) in [(760, 390), (1160, 392)]:
            svg.add(line(lx, 344, lx, ly - 26, stroke=pal["frame"], sw=1.4))
            svg.add(ellipse(lx, ly, 11, 15, fill=pal["accent"], opacity=0.9))
            svg.add(rect(lx - 6, ly - 20, 12, 4, fill=pal["frame"]))
    elif arch == "staggered":
        # 玻璃门厅 + 连桥 + 下沉花园
        wg = svg.linear([("0%", "#FFEAC2"), ("55%", "#F2CC92"), ("100%", "#C28E5A")], x2="100%", y2="100%")
        svg.add(rect(720, 336, 480, 238, fill=wg, stroke=pal["frame"], sw=2.0))
        for k in range(1, 6):
            xx = 720 + k * 80
            svg.add(line(xx, 336, xx, 574, stroke=pal["frame"], sw=1.8))
        svg.add(line(720, 460, 1200, 460, stroke=pal["frame"], sw=2.4))
        # 连桥横跨
        svg.add(rect(690, 322, 540, 22, fill=pal["facade_light"], stroke=pal["ink"], sw=1.0))
        svg.add(rect(690, 300, 540, 22, fill=svg.linear([("0%", pal["glass_light"]), ("100%", pal["glass"])]), stroke=pal["frame"], sw=0.9, opacity=0.72))
        for k in range(26):
            svg.add(line(704 + k * 21, 300, 704 + k * 21, 322, stroke=pal["frame"], sw=0.8, opacity=0.55))
        # 桥上植物
        for k in range(7):
            shrub(svg, 720 + k * 78, 300, 44, pal, seed=70 + k)
        # 两侧立面局部遮阳
        for q, side in ((qL, 0), (qR, 1)):
            for r_ in range(1, rows):
                vv = r_ / rows
                svg.add(qcell(q, 0.0, 1.0, vv - 0.006, vv + 0.01, pal["frame"], opacity=0.28))
        # 下沉花园：大台阶 + 草坪 + 镜面水
        # 台阶
        for k in range(5):
            yy = 578 + k * 13
            hw = 280 + k * 46
            svg.add(rect(960 - hw, yy, hw * 2, 12, fill=pal["paving_light"] if k % 2 == 0 else pal["facade_side"], stroke=pal["paving_dark"], sw=0.7))
        lawn = [(660, 650), (1260, 650), (1460, 1080), (460, 1080)]
        svg.add(polygon(lawn, fill=svg.linear([("0%", pal["landscape_light"]), ("100%", pal["landscape"])]), stroke=pal["paving_dark"], sw=1.0))
        # 中轴木栈道
        svg.add(polygon([(900, 650), (1020, 650), (1130, 1080), (790, 1080)], fill=pal["timber"], opacity=0.95, stroke=pal["timber_dark"], sw=1.0))
        for k in range(10):
            t = (k + 1) / 11
            yy = 650 + 430 * t ** 1.35
            xl = 900 - 110 * t ** 1.35
            xr = 1020 + 110 * t ** 1.35
            svg.add(line(xl, yy, xr, yy, stroke=pal["timber_dark"], sw=0.9, opacity=0.55))
        # 水景两侧
        for xx0, xx1 in ((700, 860), (1060, 1220)):
            svg.add(polygon([(xx0, 672), (xx1, 672), (xx1 + 60, 840), (xx0 - 60, 840)], fill=pal["water"], opacity=0.9, stroke=pal["paving"], sw=1.2))
        tree_fg(svg, 596, 750, 255, pal, seed=21, opacity=0.96)
        tree_fg(svg, 1332, 765, 275, pal, seed=22, opacity=0.96)
        tree_fg(svg, 760, 650, 165, pal, seed=23, opacity=0.96)
        tree_fg(svg, 1160, 650, 170, pal, seed=24, opacity=0.96)
        # 连桥人影
        for xx in (860, 930, 1010, 1100):
            person_persp(svg, xx, 322, 58, pal["line"], opacity=0.7, variant=0)
    else:
        # 工业街巷：砖墙、钢结构、串灯、摊位
        # 中央远门框
        svg.add(rect(760, 346, 400, 228, fill=pal["facade"], stroke=pal["ink"], sw=1.2))
        svg.add(rect(808, 386, 304, 188, fill=svg.linear([("0%", "#FFD69A"), ("100%", "#D88B5E")]), stroke=pal["frame"], sw=4.0))
        for k in range(1, 4):
            svg.add(line(808 + k * 76, 386, 808 + k * 76, 574, stroke=pal["frame"], sw=2.4))
        svg.add(line(808, 480, 1112, 480, stroke=pal["frame"], sw=2.0))
        svg.add(rect(780, 332, 360, 16, fill=pal["frame"]))
        svg.add(text(960, 372, "CREATIVE LANE", size=17, fill="#F3DCBF", weight="bold", anchor="middle", spacing=4))
        # 摊位
        for side in (-1, 1):
            for k in range(2):
                bx = 960 + side * (180 + k * 96)
                by = 610 + k * 62
                bw_ = 130 - k * 20
                bh_ = 74 - k * 12
                svg.add(rect(bx - bw_ / 2, by - bh_, bw_, bh_, fill=pal["frame"], opacity=0.92))
                svg.add(polygon([(bx - bw_ / 2 - 8, by - bh_), (bx + bw_ / 2 + 8, by - bh_), (bx + bw_ / 2, by - bh_ - 20), (bx - bw_ / 2, by - bh_ - 20)], fill=pal["accent"] if (k + (side > 0)) % 2 else pal["timber"]))
                for j in range(4):
                    svg.add(rect(bx - bw_ / 2 + 8 + j * (bw_ - 16) / 4, by - bh_ + 14, (bw_ - 16) / 4 - 5, bh_ - 28, fill="#FFD9A0", opacity=0.55, rx=2))
        # 串灯（3 道）
        for row, (yy, sag, n) in enumerate([(338, 78, 13), (300, 96, 15), (264, 112, 17)]):
            x_start = 700 - row * 20
            x_end = 1220 + row * 20
            pts = []
            for i in range(n + 1):
                t = i / n
                xx = x_start + (x_end - x_start) * t
                yv = yy + sag * (4 * t * (1 - t))
                pts.append((xx, yv))
            svg.add(polyline(pts, stroke=pal["frame"], sw=1.6, opacity=0.75))
            for i in range(1, n, 1):
                bx, by_ = pts[i]
                svg.add(circle(bx, by_ + 5, 7, fill=pal["glow"], opacity=0.32))
                svg.add(circle(bx, by_ + 5, 3.2, fill="#FFF1CE", opacity=0.98))
        # 砖墙/工业大门在左右立面底部压暗
        for q, side in ((qL, 0), (qR, 1)):
            svg.add(qcell(q, 0, 1, 0, 0.03, pal["frame"], opacity=0.6))
        # 地面室外座位
        for (tx, ty, ts) in [(660, 800, 1.0), (1260, 820, 1.05), (780, 700, 0.7), (1140, 700, 0.72)]:
            r_ = 26 * ts
            svg.add(ellipse(tx, ty, r_ * 2.3, r_ * 0.8, fill=pal["shadow"], opacity=0.2))
            svg.add(ellipse(tx, ty - r_ * 0.55, r_, r_ * 0.45, fill=pal["timber"], stroke=pal["timber_dark"], sw=1.2))
            svg.add(rect(tx - 4, ty - r_ * 0.5, 8, r_ * 0.7, fill=pal["frame"]))
            for a in (-1, 1):
                svg.add(rect(tx + a * r_ * 1.4 - r_ * 0.3, ty - r_ * 0.9, r_ * 0.6, r_ * 0.55, fill=pal["frame"], opacity=0.9, rx=3))
                svg.add(rect(tx + a * r_ * 1.4 - r_ * 0.3, ty - r_ * 0.38, r_ * 0.6, r_ * 0.16, fill=pal["frame"], opacity=0.9, rx=2))
        # 自行车剪影（中景）
        bx, by_ = 1220, 890
        for wx in (bx - 52, bx + 52):
            svg.add(circle(wx, by_, 34, fill="none", stroke=pal["frame"], sw=3.0))
        svg.add(polyline([(bx - 52, by_), (bx - 12, by_ - 58), (bx + 26, by_ - 58), (bx + 52, by_), (bx + 2, by_), (bx - 12, by_ - 58)], stroke=pal["frame"], sw=3.0))
        svg.add(line(bx + 26, by_ - 58, bx + 36, by_ - 84, stroke=pal["frame"], sw=3.0))
        svg.add(line(bx + 20, by_ - 84, bx + 52, by_ - 84, stroke=pal["frame"], sw=3.0))
        # 树与花箱
        tree_fg(svg, 535, 810, 280, pal, seed=31, opacity=0.95)
        tree_fg(svg, 1395, 805, 290, pal, seed=32, opacity=0.95)
        planter(svg, 520, 1040, 260, 70, pal, seed=51)
        planter(svg, 1420, 1050, 250, 68, pal, seed=52)

    # 人群
    if arch == "cluster":
        people = [(300, 1010, 290, 1), (420, 980, 250, 0), (600, 930, 210, 0), (760, 845, 155, 1), (1280, 960, 225, 1),
                  (1460, 1010, 280, 0), (1150, 835, 150, 0), (850, 760, 110, 1), (1040, 770, 108, 0), (960, 690, 78, 0)]
    else:
        people = [(560, 1000, 270, 0), (690, 895, 180, 1), (1230, 1000, 265, 1), (1330, 890, 185, 0), (790, 740, 100, 0),
                  (1120, 745, 102, 1), (960, 690, 72, 0), (845, 660, 62, 2), (1088, 665, 64, 0)]
    for (px_, py_, ph_, var) in people:
        col = pal["line"] if var != 2 else pal["accent"]
        person_persp(svg, px_, py_, ph_, col, opacity=0.82, variant=var, bag=(var == 1 and px_ > 1000))

    # 前景植物框景
    if arch == "courtyard":
        shrub(svg, 70, 1075, 250, pal, seed=61)
        shrub(svg, 1420, 1085, 230, pal, seed=62)
        tree_fg(svg, 1825, 1100, 510, pal, seed=63, opacity=0.97, flip=True)
    elif arch == "staggered":
        planter(svg, 250, 1060, 320, 62, pal, seed=64)
        planter(svg, 1580, 1065, 300, 60, pal, seed=65)
        tree_fg(svg, 1870, 1090, 520, pal, seed=66, opacity=0.96, flip=True)
    else:
        tree_fg(svg, 110, 1105, 520, pal, seed=67, opacity=0.94, flip=True)
