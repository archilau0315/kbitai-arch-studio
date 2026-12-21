"""人视效果图场景三：滨水黄昏、云端露台与创意夜市。"""
from __future__ import annotations

import math
import random
from svg_kit import SVG, circle, ellipse, line, path, polygon, polyline, rect, text
from persp_kit import qcell, _clip_rect, sky, sun_glow, clouds, distant_skyline, persp_facade, ground_paving, tree_fg, shrub, person_persp, planter
from persp_kit import PW, PH


def scene_signature(direction: dict, analysis: dict, pal: dict, svg: SVG) -> None:
    arch = direction["archetype"]
    if arch == "courtyard":
        _scene_waterfront(pal, svg, direction)
    elif arch == "staggered":
        _scene_terrace(pal, svg, direction)
    else:
        _scene_night_market(pal, svg, direction)


def _scene_waterfront(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(333)
    horizon = 548
    # 黄昏天空
    sky(svg, pal, horizon, "dusk")
    sun_glow(svg, 1370, 488, 320, pal, color="#FFD59A", opacity=0.88)
    svg.add(circle(1370, 488, 48, fill="#FFE7BE", opacity=0.96))
    clouds(svg, rnd, horizon, pal, count=7, opacity=0.4)
    distant_skyline(svg, rnd, horizon, pal, x0=1180, x1=1920, opacity=0.32, lit=True)
    distant_skyline(svg, rnd, horizon, pal, x0=0, x1=760, opacity=0.2)
    # 水面
    wg = svg.linear([("0%", "#F1C08E"), ("26%", "#C9A99A"), ("58%", pal["water"]), ("100%", pal["water_dark"])])
    svg.add(rect(0, horizon, PW, PH - horizon, fill=wg))
    # 水面倒影
    for k in range(24):
        t = k / 24
        yy = horizon + 8 + t * 480
        wv = 45 + 200 * t
        xx = 1370 - wv * 0.42 + rnd.uniform(-90, 90) * (0.4 + t)
        svg.add(ellipse(xx, yy, wv * (0.5 + t), 4 + 6 * t, fill="#FFE0B0", opacity=0.24 - t * 0.12))
    for k in range(22):
        yy = horizon + 14 + k * 22 + rnd.uniform(-4, 4)
        x1 = rnd.uniform(0, PW - 100)
        ln = rnd.uniform(40, 180)
        svg.add(line(x1, yy, x1 + ln, yy, stroke=pal["paper"], sw=1.1 + k * 0.05, opacity=0.16))
    # 远岸与桥
    svg.add(rect(0, horizon - 8, 760, 12, fill=pal["landscape_dark"], opacity=0.28))
    svg.add(path("M 1480 512 Q 1640 470 1810 512", fill="none", stroke=pal["muted"], sw=2.2, opacity=0.45))
    for k in range(7):
        xx = 1520 + k * 44
        svg.add(line(xx, 512 - math.sin(k / 6 * math.pi) * 22 * 0 + (10 if 1 < k < 6 else 0), xx, 500, stroke=pal["muted"], sw=1.3, opacity=0.38))
    # 左侧建筑：白墙木构，沿滨水退台
    qL = [(-30, 1020), (640, 566), (640, 346), (-30, 40)]
    persp_facade(svg, qL, cols=6, rows=4, pal=pal, arch="courtyard", shade=0.05, warm=True)
    # 滨水木栈道
    deck = [(0, 1080), (1010, 1080), (905, 566), (636, 566)]
    dg = svg.linear([("0%", "#D9B58B"), ("100%", pal["timber"])])
    svg.add(polygon(deck, fill=dg, stroke=pal["timber_dark"], sw=1.0))
    cid = _clip_rect(svg, 0, 566, 1015, 520)
    svg.add(f'<g clip-path="url(#{cid})">')
    for k in range(1, 26):
        t = (k / 26) ** 1.25
        yy = 566 + 514 * t
        x_right = 905 + (1010 - 905) * t
        svg.add(line(0, yy, x_right, yy, stroke=pal["timber_dark"], sw=1.0 + t * 1.2, opacity=0.45))
    for k in range(9):
        xt = 80 + k * 112
        svg.add(line(xt, 1080, 650 + k * 32, 566, stroke=pal["shadow"], sw=1.0, opacity=0.2))
    svg.add("</g>")
    # 玻璃栏杆
    rail_pts = [(905, 566), (1010, 1080)]
    svg.add(line(rail_pts[0][0], rail_pts[0][1] - 76, rail_pts[1][0], rail_pts[1][1] - 116, stroke=pal["frame"], sw=4.0))
    svg.add(line(rail_pts[0][0], rail_pts[0][1] - 76, rail_pts[1][0], rail_pts[1][1] - 116, stroke=pal["glass_light"], sw=2.0, opacity=0.8))
    for k in range(7):
        t = k / 6
        xx = 905 + 105 * t
        yy = 566 + 514 * t
        svg.add(line(xx, yy, xx, yy - 76 - 40 * t, stroke=pal["frame"], sw=3.0, opacity=0.85))
    svg.add(polygon([(905, 566), (1010, 1080), (1040, 1080), (910, 566)], fill=pal["glass_light"], opacity=0.3))
    # 滨水树、长椅、路灯
    for k, (tx, ty, th_) in enumerate([(560, 690, 230), (590, 640, 170), (760, 620, 150), (250, 1000, 420)]):
        tree_fg(svg, tx, ty, th_, pal, seed=80 + k, opacity=0.97)
    # 长椅
    bx, by_ = 520, 870
    svg.add(rect(bx - 90, by_ - 26, 180, 18, fill=pal["timber_dark"], opacity=0.9, rx=3))
    svg.add(rect(bx - 90, by_ - 52, 180, 10, fill=pal["timber_dark"], opacity=0.85, rx=3))
    for xx in (bx - 66, bx + 66):
        svg.add(rect(xx - 5, by_ - 26, 10, 36, fill=pal["frame"]))
    # 路灯暖光
    for (lx, ly, lh) in [(690, 690, 150), (900, 1080, 330)]:
        svg.add(line(lx, ly, lx, ly - lh, stroke=pal["frame"], sw=4.0))
        svg.add(circle(lx, ly - lh - 12, 26, fill=pal["glow"], opacity=0.3))
        svg.add(circle(lx, ly - lh - 12, 12, fill="#FFEAC2", opacity=0.96))
    # 水上小船
    svg.add(path("M 1260 690 Q 1340 720 1430 690 L 1410 716 Q 1340 734 1280 714 Z", fill=pal["frame"], opacity=0.65))
    svg.add(line(1345, 690, 1345, 640, stroke=pal["frame"], sw=2.5, opacity=0.65))
    # 人群
    for (px_, py_, ph_, var) in [(220, 1035, 265, 1), (360, 930, 195, 0), (430, 850, 150, 2), (760, 760, 105, 1), (820, 1040, 250, 0), (885, 935, 190, 0)]:
        person_persp(svg, px_, py_, ph_, pal["line"], opacity=0.84, variant=var, bag=(var == 1))
    # 前景芦苇
    for k in range(18):
        rx_ = 1720 + k * 10
        svg.add(line(rx_, 1090, rx_ + rnd.uniform(-18, 18), 1090 - rnd.uniform(90, 190), stroke=pal["landscape_dark"], sw=2.2, opacity=0.85))
        svg.add(ellipse(rx_ + rnd.uniform(-16, 16), 1090 - rnd.uniform(100, 180), 5, 13, fill=pal["timber"], opacity=0.8))


def _scene_terrace(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(444)
    horizon = 520
    sky(svg, pal, horizon, "golden")
    sun_glow(svg, 440, 350, 300, pal, color="#FFD8A0", opacity=0.82)
    svg.add(circle(440, 350, 42, fill="#FFEBCB", opacity=0.95))
    clouds(svg, rnd, horizon, pal, count=6, opacity=0.42)
    # 远景城市与水面
    distant_skyline(svg, rnd, horizon, pal, x0=360, x1=1920, opacity=0.26, lit=False)
    wg = svg.linear([("0%", "#F2CFA8"), ("55%", pal["water"]), ("100%", pal["water_dark"])])
    svg.add(rect(360, horizon, PW - 360, 95, fill=wg, opacity=0.9))
    for k in range(12):
        yy = horizon + 12 + k * 7
        svg.add(line(700 + rnd.uniform(-80, 90), yy, 1200 + rnd.uniform(0, 240), yy, stroke=pal["paper"], sw=1.0, opacity=0.28))
    # 中景层层退台花园
    for k in range(4):
        y0 = 548 + k * 52
        x0_ = 360 - k * 60
        col = [pal["landscape_light"], pal["landscape"], pal["landscape_dark"], pal["landscape"]][k]
        svg.add(polygon([(x0_, y0 + 30), (PW + 20, y0 + 60), (PW + 20, y0 + 112), (x0_, y0 + 76)], fill=col, opacity=0.96))
        svg.add(polygon([(x0_, y0 + 76), (PW + 20, y0 + 112), (PW + 20, y0 + 124), (x0_, y0 + 86)], fill=pal["facade_side"], opacity=0.95))
        for j in range(5):
            tx = 520 + k * 120 + j * 280 + rnd.uniform(-30, 30)
            tree_fg(svg, tx, y0 + 44 + j * 9, 74 + k * 20, pal, seed=k * 10 + j, opacity=0.95)
    # 左侧玻璃塔楼（退台）
    qL = [(-40, 700), (360, 520), (360, -10), (-40, -10)]
    persp_facade(svg, qL, cols=4, rows=7, pal=pal, arch="staggered", shade=0.02, warm=True)
    svg.add(polyline([qL[3], qL[2]], stroke=pal["ink"], sw=6, opacity=0.8))
    # 露台木平台
    deck_y = 760
    dg = svg.linear([("0%", "#E2C49B"), ("100%", pal["timber"])])
    svg.add(rect(0, deck_y, PW, PH - deck_y, fill=dg))
    cid = _clip_rect(svg, 0, deck_y, PW, PH - deck_y)
    svg.add(f'<g clip-path="url(#{cid})">')
    vp = (1100, 560)
    for i in range(19):
        xb = -1800 + i * 300
        svg.add(line(vp[0], vp[1], xb, PH + 30, stroke=pal["timber_dark"], sw=1.2, opacity=0.5))
    for k in range(1, 9):
        t = (k / 9) ** 1.7
        yy = deck_y + (PH - deck_y) * t
        svg.add(line(0, yy, PW, yy, stroke=pal["timber_dark"], sw=1.0 + t * 1.2, opacity=0.42))
    svg.add("</g>")
    # 玻璃栏杆
    svg.add(rect(0, deck_y - 86, PW, 86, fill=pal["glass_light"], opacity=0.28))
    svg.add(line(0, deck_y - 86, PW, deck_y - 86, stroke=pal["frame"], sw=5.0))
    svg.add(line(0, deck_y - 40, PW, deck_y - 40, stroke=pal["frame"], sw=1.6, opacity=0.55))
    for k in range(13):
        xx = 40 + k * 160
        svg.add(line(xx, deck_y - 86, xx, deck_y, stroke=pal["frame"], sw=3.4, opacity=0.9))
    # 花池与植物
    for k, (bx, bw) in enumerate([(470, 240), (1420, 300)]):
        planter(svg, bx, deck_y + 10, bw, 78, pal, seed=90 + k)
    for k in range(5):
        shrub(svg, 500 + k * 58, deck_y - 2, 70, pal, seed=95 + k)
    tree_fg(svg, 1660, deck_y + 14, 290, pal, seed=99, opacity=0.97)
    # 藤架与串灯（左侧）
    svg.add(rect(-20, 0, 560, 40, fill=pal["frame"], opacity=0.9))
    for k in range(14):
        xx = 10 + k * 40
        svg.add(rect(xx, 40, 10, 120, fill=pal["frame"], opacity=0.82))
    svg.add(rect(0, 160, 580, 12, fill=pal["frame"]))
    for k in range(8):
        bx = 50 + k * 68
        svg.add(line(bx, 172, bx + 22, 320, stroke=pal["frame"], sw=1.6, opacity=0.65))
        svg.add(circle(bx + 22, 326, 22, fill=pal["glow"], opacity=0.28))
        svg.add(circle(bx + 22, 326, 9, fill="#FFEFC9", opacity=0.98))
    # 咖啡桌椅
    for (tx, ty, ts) in [(720, 905, 1.0), (1180, 930, 1.1), (930, 1000, 1.25)]:
        r_ = 28 * ts
        svg.add(ellipse(tx, ty, r_ * 2.4, r_ * 0.75, fill=pal["shadow"], opacity=0.2))
        svg.add(rect(tx - 4, ty - r_ * 1.0, 8, r_ * 1.0, fill=pal["frame"]))
        svg.add(ellipse(tx, ty - r_ * 1.0, r_ * 1.5, r_ * 0.46, fill=pal["facade_light"], stroke=pal["frame"], sw=1.4))
        for a in (-1, 1):
            cx_ = tx + a * r_ * 2.0
            svg.add(rect(cx_ - r_ * 0.45, ty - r_ * 1.15, r_ * 0.9, r_ * 0.75, fill=pal["frame"], opacity=0.92, rx=4))
            svg.add(rect(cx_ - r_ * 0.45, ty - r_ * 0.5, r_ * 0.9, r_ * 0.2, fill=pal["frame"], opacity=0.92, rx=3))
    # 人影（观景、交谈）
    for (px_, py_, ph_, var) in [(400, 880, 255, 0), (545, 890, 240, 1), (830, 1010, 310, 0), (1020, 960, 270, 1),
                                 (1300, 1000, 300, 2), (1330, 990, 285, 0), (700, 790, 160, 0), (1500, 880, 220, 1)]:
        person_persp(svg, px_, py_, ph_, pal["line"] if var != 2 else pal["accent"], opacity=0.84, variant=var, bag=(var == 1 and px_ < 700))
    # 飞鸟
    for k in range(6):
        bx, by = 600 + k * 54, 150 + (k % 2) * 24
        svg.add(path(f"M {bx} {by} q 9 -8 18 0 q 9 -8 18 0", fill="none", stroke=pal["muted"], sw=1.5, opacity=0.5))


def _scene_night_market(pal: dict, svg: SVG, direction: dict) -> None:
    rnd = random.Random(555)
    horizon = 500
    vp = (960, 500)
    sky(svg, pal, horizon, "night")
    sun_glow(svg, 960, 500, 360, pal, color="#FFD7A0", opacity=0.42)
    distant_skyline(svg, rnd, horizon, pal, x0=760, x1=1180, opacity=0.35, lit=True)
    # 中央远景
    svg.add(rect(820, 420, 280, 90, fill=pal["facade"], opacity=0.9))
    svg.add(rect(846, 446, 228, 58, fill=svg.linear([("0%", "#FFD59A"), ("100%", "#D4925B")]), opacity=0.9))
    # 地面
    ground_paving(svg, horizon, PH, vp[0], vp[1], pal, "#B6A38C", "#8E7A64", "#5B4A3A", n_rad=11, n_trans=13, opacity=0.5)
    # 左右砖楼
    qL = [(-30, 1110), (720, 566), (720, 284), (-30, -20)]
    qR = [(1200, 566), (1950, 1110), (1950, -20), (1200, 284)]
    persp_facade(svg, qL, cols=6, rows=5, pal=pal, arch="cluster", shade=0.16, warm=True)
    persp_facade(svg, qR, cols=6, rows=5, pal=pal, arch="cluster", shade=0.24, warm=True)
    # 暖色窗光点缀（盖在部分窗上）
    for q, sd in ((qL, 0), (qR, 1)):
        for r in range(3):
            for c in range(6):
                if (c + r + sd) % 3 == 0:
                    v0, v1 = r / 5 + 0.05, r / 5 + 0.15
                    u0, u1 = (c + 0.16) / 6, (c + 0.84) / 6
                    svg.add(qcell(q, u0, u1, v0, v1, "#FFD18C", opacity=0.45))
    # 两侧摊位与遮阳棚
    for side in (-1, 1):
        for k in range(2):
            bx = 960 + side * (215 + k * 120)
            by = 640 + k * 90
            bw_, bh_ = 190 - k * 30, 118 - k * 26
            svg.add(rect(bx - bw_ / 2, by - bh_, bw_, bh_, fill=pal["frame"], opacity=0.95))
            awn = pal["accent"] if (k + (side > 0)) % 2 else pal["timber"]
            svg.add(polygon([(bx - bw_ / 2 - 14, by - bh_), (bx + bw_ / 2 + 14, by - bh_), (bx + bw_ / 2, by - bh_ - 30), (bx - bw_ / 2, by - bh_ - 30)], fill=awn))
            for j in range(5):
                svg.add(rect(bx - bw_ / 2 + 12 + j * (bw_ - 24) / 5, by - bh_ + 22, (bw_ - 24) / 5 - 8, bh_ - 42, fill="#FFD79C", opacity=0.6, rx=3))
            svg.add(rect(bx - bw_ / 2, by - bh_ - 30, bw_, 8, fill=pal["frame"], opacity=0.85))
            svg.add(circle(bx, by - bh_ - 44, 22, fill=pal["glow"], opacity=0.28))
            svg.add(circle(bx, by - bh_ - 44, 9, fill="#FFF0CB", opacity=0.96))
    # 串灯四道
    for row, (yy, sag, n) in enumerate([(310, 86, 13), (260, 104, 15), (214, 120, 17), (172, 132, 19)]):
        xs = 720 - row * 14
        xe = 1200 + row * 14
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((xs + (xe - xs) * t, yy + sag * 4 * t * (1 - t)))
        svg.add(polyline(pts, stroke=pal["frame"], sw=1.8, opacity=0.8))
        for i in range(1, n):
            bx, by_ = pts[i]
            svg.add(circle(bx, by_ + 6, 10, fill=pal["glow"], opacity=0.3))
            svg.add(circle(bx, by_ + 6, 4.2, fill="#FFF1CE", opacity=0.98))
    # 地面反光
    for k in range(9):
        yy = 610 + k * 54
        svg.add(ellipse(960 + rnd.uniform(-180, 180), yy, rnd.uniform(60, 150), 8 + k * 1.4, fill=pal["glow"], opacity=0.14))
    # 露天桌椅
    for (tx, ty, ts) in [(760, 880, 1.1), (1160, 895, 1.15), (960, 760, 0.68)]:
        r_ = 28 * ts
        svg.add(ellipse(tx, ty, r_ * 2.4, r_ * 0.8, fill=pal["shadow"], opacity=0.3))
        svg.add(ellipse(tx, ty - r_ * 0.55, r_, r_ * 0.46, fill=pal["timber"], stroke=pal["timber_dark"], sw=1.4))
        svg.add(rect(tx - 4, ty - r_ * 0.5, 8, r_ * 0.7, fill=pal["frame"]))
        for a in (-1, 1):
            cx_ = tx + a * r_ * 1.55
            svg.add(rect(cx_ - r_ * 0.4, ty - r_ * 1.05, r_ * 0.8, r_ * 0.72, fill=pal["frame"], opacity=0.95, rx=4))
            svg.add(rect(cx_ - r_ * 0.4, ty - r_ * 0.42, r_ * 0.8, r_ * 0.18, fill=pal["frame"], opacity=0.95, rx=3))
    # 吊牌
    svg.add(rect(560, 420, 104, 46, fill=pal["frame"], opacity=0.94, rx=3))
    svg.add(text(612, 449, " MARKET ", size=15, fill="#F4DFC2", weight="bold", anchor="middle", spacing=3))
    svg.add(rect(1260, 438, 104, 46, fill=pal["frame"], opacity=0.94, rx=3))
    svg.add(text(1312, 467, " 工坊 ", size=16, fill="#F4DFC2", weight="bold", anchor="middle", spacing=2))
    # 人群
    for (px_, py_, ph_, var) in [(280, 1020, 290, 1), (440, 960, 230, 0), (620, 900, 190, 1), (800, 810, 132, 0), (1110, 800, 130, 1),
                                 (1410, 990, 262, 0), (1560, 1035, 300, 1), (980, 730, 95, 0), (900, 670, 70, 2), (1040, 668, 70, 0), (1050, 1020, 280, 0)]:
        person_persp(svg, px_, py_, ph_, pal["line"] if var != 2 else pal["accent"], opacity=0.88, variant=var, bag=(var == 1 and px_ < 900))
    # 前景树与灯笼
    tree_fg(svg, 60, 1100, 520, pal, seed=111, opacity=0.85, flip=True)
    tree_fg(svg, 1870, 1100, 510, pal, seed=112, opacity=0.85)
    for lx in (300, 1620):
        svg.add(line(lx, 0, lx, 250, stroke=pal["frame"], sw=2.5))
        svg.add(circle(lx, 270, 34, fill=pal["glow"], opacity=0.3))
        svg.add(ellipse(lx, 270, 16, 22, fill=pal["accent"], opacity=0.95))
        svg.add(rect(lx - 9, 244, 18, 5, fill=pal["frame"]))
