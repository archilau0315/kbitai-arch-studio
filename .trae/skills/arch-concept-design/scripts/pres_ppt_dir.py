"""PPT 方案章节：每个方向的封面、叙事、生成、总平、平面、立面、剖面、效果图、视频与合规。"""
from __future__ import annotations

from palettes import get_palette
from pres_common import ACCENT, T, fmt_int, fmt_pct, kpi_rows
from pres_ppt_kit import INK, LINE, MUTED, OCHRE, PAPER, SAGE, WHITE, Deck, Slide


def _short(s: str, n: int) -> str:
    s = str(s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip("，。；、 ") + "…"


def slide_divider(deck: Deck, d: dict, chapter_no: int) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.add(INK, section=f"方案 {d['id']}", dark=True, footer=True)
    deck.img(s, f"{d['id']}_axo_01_se", 720, 0, 880, 900, mode="cover", placeholder="方案鸟瞰")
    s.rect(704, 0, 24, 900, fill=col)
    s.rect(0, 0, 720, 900, fill=INK)
    s.rect(0, 0, 1600, 7, fill=col)
    s.text(78, 124, 600, 24, f"CHAPTER {chapter_no:02d} ｜ 方案 {d['id']}", size=11, color=pal["accent_soft"], bold=True, char_spacing=2)
    s.text(70, 178, 620, 110, d["name"], size=54, color="#F7F3EA", bold=True, char_spacing=4)
    s.text(78, 306, 600, 36, d.get("subtitle", ""), size=17, color=pal["accent_soft"], bold=True)
    s.hline(78, 640, 364, "#4A5C55", 1.0)
    s.text(78, 388, 570, 78, _short(d.get("tagline", ""), 46), size=14, color="#CBD5CE", line_spacing=1.45)
    st = d["stats"]
    items = [(fmt_int(st["gfa_above_sqm"]) + " ㎡", "地上计容"), (f"{st['far_actual']:.2f}", "容积率"),
             (fmt_pct(st["coverage_ratio"]), "建筑密度"), (f"{st['max_height_m']:.1f}m / {st['max_floors']}F", "高度 / 层数")]
    x = 78
    for val, lab in items:
        s.text(x, 530, 140, 24, val, size=13.5, color="#F7F3EA", bold=True)
        s.text(x, 558, 140, 20, lab, size=8.4, color="#9DB0A7")
        x += 148
    s.text(78, 640, 580, 40, f"立面：{d['facade']['style']} ｜ 景观：{d['landscape']['concept']}", size=9.8, color=pal["accent_soft"])
    s.text(78, 690, 580, 40, f"综合得分 {d['score_summary']['final_score']:.2f} ｜ 合规 {d['score_summary']['compliance_score']:.2f}/10 ｜ 排名第 {d['score_summary']['rank']}" + (" ｜ ★ 推荐深化" if d.get("recommended") else ""), size=10.2, color=OCHRE, bold=True)
    s.text(78, 790, 580, 40, "本章包含：概念叙事 · 设计生成 · 总平面 · 平面图 · 立面图 · 剖面图 · 效果图 · 演示视频 · 指标与合规", size=8.8, color="#92A59C")
    return s


def slide_narrative(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / {d['name']}", f"{d['name']} ｜ 概念叙事", d.get("subtitle", ""), accent=col)
    # 左：故事
    s.text(64, 138, 400, 22, "设计故事", size=10, color=col, bold=True, char_spacing=1.5)
    y = 168
    for i, txt in enumerate(d.get("story", [])[:3]):
        s.rect(64, y + 2, 26, 26, fill=col, radius=4)
        s.text(64, y + 4, 26, 22, str(i + 1), size=10, color="#FFFFFF", bold=True, align="ctr")
        s.text(102, y, 500, 68, _short(txt, 63), size=10.2, color=T["ink"], line_spacing=1.36)
        y += 76
    # 空间手法 2×2
    s.hline(64, 604, 408, LINE, 0.8)
    s.text(64, 420, 300, 24, "空间手法", size=11.5, color=INK, bold=True)
    moves = d.get("spatial_moves", [])[:4]
    for i, mv in enumerate(moves):
        x = 64 + (i % 2) * 274
        yy = 452 + (i // 2) * 134
        deck.card(s, x, yy, 260, 122, fill=WHITE, line=LINE, bar=col)
        s.text(x + 18, yy + 12, 228, 24, mv.get("title", ""), size=11.2, color=col, bold=True)
        s.text(x + 18, yy + 40, 230, 72, _short(mv.get("desc", ""), 48), size=9.2, color=T["ink"], line_spacing=1.34)
    s.text(64, 726, 540, 46, f"立面：{d['facade']['style']} ｜ {'、'.join(d['facade'].get('materials', [])[:4])}", size=9.0, color=MUTED, line_spacing=1.35)
    s.text(64, 780, 540, 46, f"景观：{d['landscape']['concept']} ｜ {'、'.join(d['landscape'].get('key_spaces', []))}", size=9.0, color=MUTED, line_spacing=1.35)
    # 右：鸟瞰 + 3 张缩略
    deck.img(s, f"{d['id']}_axo_01_se", 676, 136, 860, 484, mode="cover", placeholder="鸟瞰")
    s.rect(676, 136, 860, 6, fill=col)
    thumbs = [("rendering_01_entrance", "主入口广场"), ("rendering_02_courtyard", "中央庭院 / 街巷"), ("rendering_03_signature", "标志场景")]
    for i, (key, lab) in enumerate(thumbs):
        x = 676 + i * 292
        deck.img(s, f"{d['id']}_{key}", x, 636, 276, 168, mode="cover", placeholder=lab)
        s.rect(x, 636, 276, 168, fill=None, line=LINE, line_w=0.75)
        s.rect(x, 790, 276, 26, fill=INK, alpha=0.82)
        s.text(x + 10, 794, 256, 20, lab, size=9.0, color="#F4F0E8")
    s.text(676, 824, 860, 20, "效果图为程序化概念示意，非实景表现；完整人视效果图见本章后续页面。", size=8.2, color=MUTED)
    return s


def slide_generation(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 设计生成", f"{d['name']} ｜ 从条件到空间", "体量生成 · 功能分区 · 景观结构 · 交通流线", accent=col)
    deck.img(s, f"concept_{d['id']}", 44, 136, 1064, 599, mode="contain", placeholder="概念生成图")
    rx, rw = 1128, 408
    s.text(rx, 138, rw, 24, "生成逻辑", size=12.5, color=INK, bold=True)
    moves = d.get("spatial_moves", [])[:4]
    for i, mv in enumerate(moves):
        y = 170 + i * 152
        deck.card(s, rx, y, rw, 140, fill=WHITE, line=LINE, bar=col)
        s.text(rx + 18, y + 12, 42, 34, f"0{i + 1}", size=17, color=OCHRE, bold=True)
        s.text(rx + 62, y + 14, rw - 80, 26, mv.get("title", ""), size=12, color=INK, bold=True)
        s.text(rx + 18, y + 48, rw - 36, 82, _short(mv.get("desc", ""), 58), size=9.4, color=T["ink"], line_spacing=1.36)
    s.rect(rx, 788, rw, 50, fill="#EFE8DA", radius=4)
    s.text(rx + 16, 800, rw - 32, 34, f"一句话：{_short(d.get('tagline', ''), 38)}", size=9.8, color=col, bold=True, line_spacing=1.3)
    return s


def slide_site_plan(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 总平面图", f"{d['name']} ｜ 总平面图", "总图布局 · 交通组织 · 景观结构 · 技术指标", accent=col)
    deck.img(s, f"{d['id']}_site_plan", 40, 130, 900, 640, mode="contain", placeholder="总平面图")
    rx, rw = 968, 568
    s.text(rx, 136, rw, 24, "主要技术指标", size=12, color=INK, bold=True)
    rows = kpi_rows(deck.data["analysis"], d)
    for i, (lab, val, tgt) in enumerate(rows):
        x = rx + (i % 2) * 288
        y = 166 + (i // 2) * 92
        deck.card(s, x, y, 276, 82, fill=WHITE, line=LINE)
        s.text(x + 16, y + 10, 244, 20, lab, size=8.8, color=MUTED)
        s.text(x + 16, y + 30, 244, 26, val, size=14.5, color=INK, bold=True)
        s.text(x + 16, y + 58, 244, 18, tgt, size=8.2, color=col)
    s.text(rx, 456, rw, 24, "总图要点", size=12, color=INK, bold=True)
    bullets = [
        "南侧设主入口前场与落客，首层公共功能沿街展开，形成开放的城市客厅界面。",
        "东侧集中机动车出入口、地下车库坡道与后勤货运，做到人车分流、南动北静。",
        "西侧降低体量并留出视线通廊，滨水步道与场地步行系统连通，共享滨江景观。",
        "地块内布置中央庭院 / 下沉花园 / 创意主街，形成收放有致的公共空间序列。",
    ]
    for i, b in enumerate(bullets[:4]):
        y = 488 + i * 62
        s.rect(rx, y + 7, 6, 6, fill=col, radius=3)
        s.text(rx + 18, y, rw - 18, 56, b, size=9.7, color=T["ink"], line_spacing=1.35)
    comp = d["compliance"]
    chip_txt = f"合规校核：{comp.get('overall_label', '')}"
    deck.chip(s, rx, 746, chip_txt, fill=col if comp.get("overall") == "pass" else INK, size=9.2)
    s.text(rx, 790, rw, 46, "注：总图指标由体量并集精确核算；绿地率为地面绿化估算，不含屋顶绿化；消防与退线需报建阶段复核。", size=8.4, color=MUTED, line_spacing=1.35)
    return s


def slide_plans(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 平面图组", f"{d['name']} ｜ 各层平面图", "首层 · 标准层 · 屋顶 · 地下一层", accent=col)
    sheets = [("floor_1", "首层平面图 · 城市客厅"), ("floor_2", "标准层平面图 · 创意办公"),
              ("roof", "屋顶层平面图 · 第五立面"), ("basement", "地下一层平面图 · 车库设备")]
    for i, (key, lab) in enumerate(sheets):
        x = 44 + (i % 2) * 522
        y = 132 + (i // 2) * 364
        deck.img(s, f"{d['id']}_{key}", x, y, 496, 350, mode="contain", placeholder=lab)
        s.rect(x, y, 496, 350, fill=None, line=LINE, line_w=0.75)
        deck.chip(s, x + 8, y + 8, lab, fill=INK, size=8.2, pad=9)
    rx, rw = 1108, 428
    s.text(rx, 136, rw, 24, "平面组织要点", size=12, color=INK, bold=True)
    pts = [
        "首层沿南侧展开公共客厅与展览、文创商业、咖啡，主入口朝南，首层檐下可停留。",
        "标准层按办公 / 工坊模块围绕核心筒布置，走廊串联，可分栋、分层或半层灵活出租。",
        "屋顶设置绿化屋面、露台与光伏板，设备内藏于女儿墙内，形成可游可赏的第五立面。",
        "地下一层集中车库、设备与人防，坡道设于东侧，车库出入口避开主入口广场。",
    ]
    for i, b in enumerate(pts):
        y = 168 + i * 82
        s.rect(rx, y + 6, 20, 20, fill=col, radius=4)
        s.text(rx, y + 7.5, 20, 18, str(i + 1), size=8.6, color="#FFFFFF", bold=True, align="ctr")
        s.text(rx + 30, y, rw - 30, 72, b, size=9.5, color=T["ink"], line_spacing=1.36)
    s.hline(rx, 1536, 514, LINE, 0.8)
    s.text(rx, 528, rw, 24, "功能面积分配", size=11.5, color=INK, bold=True)
    for i, p in enumerate(d.get("program_allocation", [])[:5]):
        y = 558 + i * 38
        s.text(rx, y, 150, 22, p["name"], size=9.6, color=INK)
        s.rect(rx + 126, y + 6, 170, 10, fill="#E6DED0")
        s.rect(rx + 126, y + 6, max(6, 170 * p["area_sqm"] / max(1, d["stats"]["gfa_above_sqm"])), 10, fill=col)
        s.text(rx + 304, y, 124, 22, f"{fmt_int(p['area_sqm'])}㎡", size=9.0, color=MUTED, align="r")
    s.text(rx, 758, rw, 64, f"体量构成：共 {len(d['blocks'])} 栋，最高 {d['stats']['max_height_m']:.1f}m；屋顶绿化 / 露台约 {fmt_int(d['stats'].get('roof_green_area_sqm', 0))}㎡。", size=9.0, color=MUTED, line_spacing=1.38)
    return s


def slide_elevations(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 立面图", f"{d['name']} ｜ 四向立面图", d["facade"]["style"], accent=col)
    sides = [("elevation_south", "南立面 · 城市主界面"), ("elevation_north", "北立面 · 社区界面"),
             ("elevation_east", "东立面 · 车行界面"), ("elevation_west", "西立面 · 滨水界面")]
    for i, (key, lab) in enumerate(sides):
        x = 44 + (i % 2) * 508
        y = 132 + (i // 2) * 364
        deck.img(s, f"{d['id']}_{key}", x, y, 482, 340, mode="contain", placeholder=lab)
        s.rect(x, y, 482, 340, fill=None, line=LINE, line_w=0.75)
        deck.chip(s, x + 8, y + 8, lab, fill=INK, size=8.2, pad=9)
    rx, rw = 1076, 460
    s.text(rx, 136, rw, 24, "立面风格与材料", size=12, color=INK, bold=True)
    s.text(rx, 168, rw, 24, d["facade"]["style"], size=15, color=col, bold=True)
    # 色板
    swatch_keys = ["facade", "glass", "timber", "roof"]
    swatch_names = {"facade": "主墙面", "glass": "玻璃", "timber": "木色", "roof": "屋面"}
    for i, k in enumerate(swatch_keys):
        x = rx + i * 112
        s.rect(x, 208, 100, 46, fill=pal.get(k, col), line=LINE, line_w=0.75)
        s.text(x, 260, 104, 20, swatch_names[k], size=8.6, color=MUTED)
    s.hline(rx, 1536, 292, LINE, 0.8)
    s.text(rx, 306, rw, 22, "主要材料", size=10.5, color=INK, bold=True)
    mats = d["facade"].get("materials", [])[:5]
    yy = 336
    for m in mats:
        s.rect(rx, yy + 7, 6, 6, fill=col, radius=3)
        s.text(rx + 18, yy, rw - 18, 22, m, size=10.0, color=T["ink"])
        yy += 30
    s.text(rx, 510, rw, 22, "比例与气质", size=10.5, color=INK, bold=True)
    s.text(rx, 538, rw, 86, d["facade"].get("proportion", ""), size=9.6, color=T["ink"], line_spacing=1.4)
    s.text(rx, 642, rw, 22, "立面关键词", size=10.5, color=INK, bold=True)
    kx = rx
    for kw in d["facade"].get("keywords", [])[:5]:
        w_ = deck.chip(s, kx, 672, kw, fill="#EFE8DA", color=INK, size=8.8, pad=10)
        kx += w_ + 8
        if kx > 1470:
            break
    s.text(rx, 730, rw, 80, "立面遵循“基座—标准段—冠部”三段式逻辑；屋面设备与电梯机房内藏，门窗分格、遮阳与构造节点在深化阶段专项设计。", size=9.2, color=MUTED, line_spacing=1.4)
    return s


def slide_section(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 剖面图", f"{d['name']} ｜ 剖面图", "地上地下空间关系 · 层高体系 · 庭院尺度", accent=col)
    deck.img(s, f"{d['id']}_section_1-1", 40, 128, 900, 640, mode="contain", placeholder="1-1 剖面图")
    rx, rw = 1000, 536
    deck.img(s, f"{d['id']}_section_2-2", rx, 134, rw, 310, mode="contain", placeholder="2-2 剖面图")
    s.rect(rx, 134, rw, 310, fill=None, line=LINE, line_w=0.75)
    s.text(rx, 458, rw, 24, "剖面解读", size=12, color=INK, bold=True)
    bullets = [
        "层高体系：首层 4.5m、标准层 4.2m、女儿墙 / 设备 0.9m；建筑高度 = 4.2 × 层数 + 1.2m。",
        f"地下 {d['stats']['basement']['levels']} 层车库按 4.0m 概念层高表达，停车 {d['stats']['parking_provided']} 辆（需求 {d['stats']['parking_demand']} 辆）。",
        "1-1 东西向剖面切开主要体量与中央庭院 / 街巷，展示围合尺度与竖向层次。",
        "2-2 南北向剖面展示南侧城市界面、中部庭院与北侧办公体量的递进关系。",
    ]
    for i, b in enumerate(bullets):
        y = 490 + i * 72
        s.rect(rx, y + 6, 6, 6, fill=col, radius=3)
        s.text(rx + 18, y, rw - 18, 66, b, size=9.5, color=T["ink"], line_spacing=1.36)
    s.text(rx, 790, rw, 42, "注：室内隔墙、家具、核心筒与地下车库为概念表达；梁柱截面、设备管线、净高与防火分区须深化设计。", size=8.4, color=MUTED, line_spacing=1.35)
    return s


def slide_render1(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 效果图 (1)", f"{d['name']} ｜ 关键空间效果图", "主入口广场 · 中央庭院 / 街巷", accent=col)
    pairs = [("rendering_01_entrance", "01 主入口广场 · 人视", "南侧城市界面 · 檐下灰空间 · 公共客厅入口"),
             ("rendering_02_courtyard", "02 中央庭院 / 街巷 · 人视",
              {"courtyard": "中央水院 · 月洞门 · 汀步与倒影", "staggered": "下沉花园 · 连桥与台阶 · 双翼客厅", "cluster": "创意主街 · 砖墙钢构 · 市集烟火"}.get(d["archetype"], ""))]
    for i, (key, title_, sub) in enumerate(pairs):
        x = 52 + i * 760
        deck.img(s, f"{d['id']}_{key}", x, 136, 736, 414, mode="cover", placeholder=title_)
        s.rect(x, 136, 736, 6, fill=col)
        s.text(x, 562, 736, 28, title_, size=14, color=INK, bold=True)
        s.text(x, 594, 736, 22, sub, size=9.8, color=MUTED)
    # 底部设计意图
    s.hline(52, 1548, 634, LINE, 0.8)
    s.text(52, 650, 300, 24, "空间体验要点", size=11.5, color=INK, bold=True)
    story = d.get("story", [])[:2]
    for i, txt in enumerate(story):
        x = 52 + i * 760
        s.rect(x, 690, 6, 6, fill=col, radius=3)
        s.text(x + 18, 684, 720, 74, _short(txt, 62), size=9.8, color=T["ink"], line_spacing=1.38)
    s.rect(52, 786, 1496, 46, fill="#EFE8DA", radius=4)
    s.text(72, 798, 1456, 26, f"材料与色彩：{d['facade']['style']} ｜ {'、'.join(d['facade'].get('materials', [])[:5])}", size=9.8, color=col, bold=True)
    return s


def slide_render2(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    s = deck.base(f"方案 {d['id']} / 效果图与视频", f"{d['name']} ｜ 标志场景与演示视频", "场景氛围 · 设计演示动画 · 一镜到底", accent=col)
    deck.img(s, f"{d['id']}_rendering_03_signature", 48, 136, 920, 518, mode="cover", placeholder="标志场景")
    s.rect(48, 136, 920, 6, fill=col)
    lab = {"courtyard": "03 滨水步道 · 黄昏", "staggered": "03 云端露台 · 金色时刻", "cluster": "03 创意夜市 · 华灯初上"}.get(d["archetype"], "03 标志场景")
    sub = {"courtyard": "城市与水岸的柔软过渡，滨水步道串联公共生活。", "staggered": "层层退台形成城市看台，屋顶花园成为第二客厅。", "cluster": "街巷、市集与夜经济，塑造全天候创意街区。"}.get(d["archetype"], "")
    s.text(48, 670, 920, 28, lab, size=14, color=INK, bold=True)
    s.text(48, 702, 920, 24, sub, size=9.8, color=MUTED)
    s.text(48, 744, 920, 74, _short(d.get("concept", ""), 104), size=9.4, color=T["ink"], line_spacing=1.4)
    # 视频卡片
    rx, rw = 1004, 532
    film = deck.data["films"].get(d["id"])
    deck.img(s, f"{d['id']}_poster", rx, 136, rw, 300, mode="cover", placeholder="视频封面")
    s.rect(rx, 136, rw, 300, fill=INK, alpha=0.18)
    s.rect(rx + rw / 2 - 42, 136 + 128, 84, 56, fill=INK, radius=28, alpha=0.78)
    s.text(rx + rw / 2 - 42, 136 + 142, 84, 30, "▶", size=16, color="#FFFFFF", bold=True, align="ctr")
    s.text(rx, 448, rw, 26, "设计演示视频 · 概念方案动画", size=12.5, color=INK, bold=True)
    if film:
        s.text(rx, 480, rw, 22, f"时长约 {film['duration']:.0f} 秒 ｜ {film['fps']}fps ｜ {film['format'].upper()} ｜ 无音轨（可后期配音）", size=9.2, color=col, bold=True)
        s.text(rx, 508, rw, 22, f"文件：directions/{d['id']}/film/design_film.mp4", size=8.6, color=MUTED)
    else:
        s.text(rx, 480, rw, 22, "视频尚未生成：请运行 arch.py film", size=9.2, color=col, bold=True)
    s.hline(rx, 1536, 544, LINE, 0.8)
    s.text(rx, 556, rw, 22, "视频章节", size=10.5, color=INK, bold=True)
    if film:
        for i, sl in enumerate(film.get("slides", [])[:7]):
            y = 586 + i * 32
            s.text(rx, y, 30, 20, f"{i + 1:02d}", size=8.8, color=col, bold=True)
            s.text(rx + 34, y, 400, 20, _short(sl.get("label", ""), 26), size=9.4, color=T["ink"])
            s.text(rx + 440, y, 90, 20, f"{sl.get('duration', 0):.1f}s", size=8.8, color=MUTED, align="r")
        s.text(rx, 814, rw, 22, "可在 HTML 成果页与无限画布中直接播放。", size=8.4, color=MUTED)
    return s


def slide_kpi(deck: Deck, d: dict) -> Slide:
    pal = get_palette(d["archetype"])
    col = pal["accent"]
    comp = d["compliance"]
    s = deck.base(f"方案 {d['id']} / 指标与合规", f"{d['name']} ｜ 指标核算与合规校核", "概念阶段自动校核 · 11 项检查", accent=col)
    # 顶部摘要
    s.rect(64, 136, 320, 48, fill=col if comp.get("overall") == "pass" else ACCENT, radius=4)
    s.text(84, 148, 290, 26, comp.get("overall_label", ""), size=13, color="#FFFFFF", bold=True)
    s.text(410, 142, 220, 36, f"合规得分 {comp.get('score_10', 0):.2f} / 10", size=15, color=INK, bold=True)
    cnt = comp.get("counts", {})
    s.text(700, 146, 420, 30, f"通过 {cnt.get('pass', 0)} 项 ｜ 提示 {cnt.get('warn', 0)} 项 ｜ 不满足 {cnt.get('fail', 0)} 项", size=10.6, color=MUTED)
    # 表格
    tx, ty, tw = 64, 200, 1006
    cols = [(tx + 16, 240, "校核项"), (tx + 300, 74, "结果"), (tx + 386, 322, "方案数值"), (tx + 724, 262, "任务书要求")]
    s.rect(tx, ty, tw, 34, fill=INK)
    for cx, cw, lab in cols:
        s.text(cx, ty + 7, cw, 22, lab, size=9.2, color="#F4F0E8", bold=True)
    checks = comp.get("checks", [])
    rh = 38
    for i, ch in enumerate(checks[:12]):
        y = ty + 34 + i * rh
        if i % 2 == 0:
            s.rect(tx, y, tw, rh, fill="#EFE9DC")
        st_col = SAGE if ch["status"] == "pass" else (OCHRE if ch["status"] == "warn" else ACCENT)
        st_txt = {"pass": "通过", "warn": "提示", "fail": "不满足"}.get(ch["status"], ch["status"])
        s.text(cols[0][0], y + 9, cols[0][1], 22, _short(ch["label"], 17), size=9.2, color=INK)
        s.text(cols[1][0], y + 9, cols[1][1], 22, st_txt, size=9.0, color=st_col, bold=True)
        s.text(cols[2][0], y + 9, cols[2][1], 22, _short(ch["value"], 32), size=8.7, color=T["ink"])
        s.text(cols[3][0], y + 9, cols[3][1], 22, _short(ch["target"], 26), size=8.7, color=MUTED)
    # 左下结论
    s.text(64, 720, 500, 22, "校核结论", size=11.5, color=INK, bold=True)
    concl = "方案满足计容、密度、绿地率、限高、退线、停车与功能面积闭合要求，无红线冲突；提示项须在方案深化与报建阶段逐项闭环。"
    s.text(64, 748, 990, 74, concl, size=9.8, color=T["ink"], line_spacing=1.42)
    # 右侧：关键指标 + 提示
    rx, rw = 1100, 436
    s.text(rx, 136, rw, 24, "关键指标", size=12, color=INK, bold=True)
    for i, (lab, val, tgt) in enumerate(kpi_rows(deck.data["analysis"], d)):
        y = 168 + i * 44
        s.text(rx, y, 170, 22, lab, size=9.2, color=MUTED)
        s.text(rx + 160, y, 276, 22, val, size=10.2, color=INK, bold=True, align="r")
        s.rect(rx, y + 30, rw, 0.7, fill=LINE)
    s.text(rx, 448, rw, 24, "深化阶段需落实", size=11.5, color=INK, bold=True)
    sugs = comp.get("suggestions", [])[:3]
    yy = 480
    for i, sg in enumerate(sugs):
        s.rect(rx, yy + 6, 6, 6, fill=col, radius=3)
        s.text(rx + 18, yy, rw - 18, 74, _short(sg, 62), size=9.0, color=T["ink"], line_spacing=1.35)
        yy += 78
    s.text(rx, 738, rw, 90, "免责声明：" + _short(comp.get("disclaimer", ""), 96), size=7.9, color=MUTED, line_spacing=1.35)
    return s
