"""PPT 前半部分：封面、目录、任务书解读、场地、策略、知识库、主创讨论、总览、比选、下一步、封底。"""
from __future__ import annotations

from pres_common import ACCENT, T, fmt_int, fmt_pct
from pres_ppt_kit import INK, LINE, MUTED, OCHRE, PAPER, SAGE, WHITE, Deck, Slide
from pptx_native import Pptx


def _short(s: str, n: int) -> str:
    s = str(s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip("，。；、 ") + "…"


def slide_cover(deck: Deck) -> Slide:
    data = deck.data
    a = data["analysis"]
    proj = a["meta"]["project_name"]
    rec = data["recommended"]
    s = deck.add(INK, section="", dark=True, footer=False)
    # 右侧主视觉（推荐方案鸟瞰）
    key = f"{rec['id']}_axo_01_se" if f"{rec['id']}_axo_01_se" in data["assets"] else f"{rec['id']}_axo_02_sw"
    deck.img(s, key, 690, 0, 910, 900, mode="cover", placeholder="场地鸟瞰")
    s.rect(690, 0, 16, 900, fill=ACCENT)
    s.rect(660, 0, 30, 900, fill=INK, alpha=0.55)
    # 左侧文字
    s.rect(78, 126, 6, 210, fill=ACCENT)
    s.text(104, 126, 540, 24, "建筑概念方案设计 ｜ 全流程推演成果", size=11.5, color="#C6D0C7", char_spacing=1.2)
    s.text(100, 176, 590, 78, proj, size=40, color="#F7F3EA", bold=True, char_spacing=1.5)
    s.text(104, 260, 540, 36, "概念方案汇报", size=21, color="#E7C9B0", bold=True, char_spacing=4)
    s.text(104, 314, 520, 24, f"{a['meta'].get('type_label', '')} ｜ {a['meta'].get('climate', '')}地区 ｜ 方案比选与推荐", size=11, color="#AFC0B6")
    s.hline(104, 620, 372, "#4C5E57", 1.0)
    # 三个方向
    y = 404
    pal_ids = {"A": "#B9643C", "B": "#5E8094", "C": "#8A7650"}
    for d in data["ranked"]:
        col = pal_ids.get(d["id"], ACCENT)
        s.rect(104, y + 4, 10, 28, fill=col)
        s.text(128, y, 60, 30, d["id"], size=16, color=col, bold=True)
        s.text(174, y, 250, 30, d["name"], size=16, color="#F4F0E8", bold=True)
        s.text(352, y + 4, 280, 24, d.get("subtitle", ""), size=9.5, color="#9FB1A8")
        y += 52
    s.text(104, 598, 540, 60, "从任务书解析、知识库依据、多轮主创讨论，到三案深化、图纸效果图、视频与汇报文件的一体化交付。", size=10.5, color="#A9BBB2", line_spacing=1.45)
    s.hline(104, 620, 700, "#3E4F49", 0.8)
    s.text(104, 720, 540, 24, "汇报文件：PPTX ｜ HTML 成果页 ｜ 无限画布 ｜ 设计演示视频", size=9.8, color="#8FA39A")
    s.text(104, 754, 540, 24, "概念方案阶段成果 · 不替代报规、消防审查与施工图设计", size=9.2, color="#7F938A")
    return s


def slide_toc(deck: Deck, entries: list[dict]) -> Slide:
    s = deck.add(PAPER, section="目录", dark=False)
    s.rect(0, 0, 1600, 7, fill=ACCENT)
    s.text(64, 128, 300, 30, "目录", size=56, color=INK, bold=True, char_spacing=6)
    s.text(68, 206, 300, 24, "CONTENTS", size=12, color=ACCENT, bold=True, char_spacing=4)
    s.hline(64, 330, 250, LINE, 1.0)
    s.text(64, 690, 250, 90, "从条件到空间\n从三案到推荐", size=13, color=MUTED, line_spacing=1.6)
    # 2 列 × 4 行
    x0, y0, cw, ch = 380, 126, 570, 172
    for i, e in enumerate(entries[:8]):
        cx = x0 + (i % 2) * (cw + 20)
        cy = y0 + (i // 2) * (ch + 4)
        s.rect(cx, cy, cw, ch - 18, fill=WHITE, line=LINE, line_w=0.75)
        s.rect(cx, cy, 5, ch - 18, fill=ACCENT if i in (4, 5, 6) else SAGE)
        s.text(cx + 22, cy + 18, 50, 34, e["no"], size=22, color=OCHRE, bold=True)
        s.text(cx + 78, cy + 20, cw - 176, 28, e["title"], size=16, color=INK, bold=True)
        s.text(cx + 78, cy + 52, cw - 110, 74, e["desc"], size=9.8, color=MUTED, line_spacing=1.3)
        s.text(cx + cw - 96, cy + 24, 78, 22, f"P{e['page']:02d}", size=11, color=ACCENT, bold=True, align="r")
    return s


def slide_brief(deck: Deck) -> Slide:
    data = deck.data
    a = data["analysis"]
    ind = a["indicators"]
    proj = a["meta"]["project_name"]
    s = deck.base("01 / 项目解读", "设计任务书解读", f"{proj} ｜ 用地 · 指标 · 功能 · 目标")
    cards = [
        ("用地面积", f"{fmt_int(ind['site_area_sqm'])} ㎡", f"东西约 {ind['site_width_m']:.0f}m × 南北约 {ind['site_depth_m']:.0f}m"),
        ("地上计容上限", f"{fmt_int(ind['gfa_target_sqm'])} ㎡", f"容积率 ≤ {ind['far_max']:.2f}"),
        ("建筑密度", f"≤ {fmt_pct(ind['coverage_max'])}", f"绿地率 ≥ {fmt_pct(ind['green_min'])}"),
        ("建筑高度", f"≤ {ind['height_limit_m']:g} m", f"地上 ≤ {ind['floors_above_limit']} 层 · 地下 {ind['floors_below']} 层"),
        ("机动车位", f"≥ {ind['parking_stalls_demand']} 辆", f"配比 {ind.get('parking_ratio_per_100sqm', 0.8)} 车位 / 100㎡ ｜ 任务书要求 ≥ {ind.get('parking_explicit', '')} 辆"),
        ("退线要求", f"北{ind['setbacks_m']['north']:g} / 南{ind['setbacks_m']['south']:g} / 东{ind['setbacks_m']['east']:g} / 西{ind['setbacks_m']['west']:g} m", "建筑须落在退线包络内"),
    ]
    for i, (lab, val, tgt) in enumerate(cards):
        x = 64 + (i % 2) * 346
        y = 146 + (i // 2) * 132
        deck.card(s, x, y, 330, 116, fill=WHITE, line=LINE)
        s.text(x + 20, y + 16, 280, 22, lab, size=10, color=MUTED)
        s.text(x + 20, y + 40, 296, 40, val, size=20 if len(val) < 14 else 14, color=INK, bold=True)
        s.text(x + 20, y + 84, 294, 22, _short(tgt, 28), size=8.8, color=ACCENT)
    # 右侧功能构成
    rx = 792
    s.text(rx, 138, 500, 26, "功能构成", size=14, color=INK, bold=True)
    s.text(1536, 142, 200, 20, "PROGRAM", size=8.5, color=MUTED, align="r", char_spacing=1.5)
    progs = a.get("program", [])[:5]
    max_ratio = max([p["ratio"] for p in progs] or [1])
    for i, p in enumerate(progs):
        y = 176 + i * 44
        s.text(rx, y, 138, 22, p["name"], size=10.8, color=INK)
        s.rect(rx + 136, y + 6, 310, 12, fill="#E6DED0")
        s.rect(rx + 136, y + 6, max(8, 310 * p["ratio"] / max_ratio), 12, fill=ACCENT if i % 2 == 0 else SAGE)
        s.text(rx + 462, y, 130, 22, f"{fmt_int(p.get('area_sqm', 0))} ㎡", size=9.8, color=INK, bold=True)
        s.text(rx + 600, y, 140, 22, f"{p['ratio'] * 100:.1f}%", size=9.6, color=MUTED, align="r")
    # 目标与定位
    s.hline(rx, 1536, 418, LINE, 0.8)
    s.text(rx, 434, 500, 26, "目标与定位", size=14, color=INK, bold=True)
    goals = [g for g in a.get("goals", [])[1:5]][:4]
    yy = 470
    for i, g in enumerate(goals):
        s.rect(rx, yy + 4, 22, 22, fill=SAGE, radius=4)
        s.text(rx, yy + 5.5, 22, 18, str(i + 1), size=9, color="#FFFFFF", bold=True, align="ctr")
        s.text(rx + 34, yy, 710, 68, _short(g, 72), size=10.2, color=T["ink"], line_spacing=1.35)
        yy += 72
    # 底部提示
    s.rect(rx, 772, 744, 52, fill="#EFE8DA", radius=4)
    s.text(rx + 18, 786, 710, 26, "核心理念：南动北静、东车西景；以院落 / 退台 / 街巷回应江南滨水气质，公共生活沿水岸展开。", size=10.2, color=ACCENT, bold=True)
    return s


def slide_site(deck: Deck) -> Slide:
    data = deck.data
    s = deck.base("02 / 场地条件", "场地解读：约束与资源", "南动北静 · 东车西景 · 向水而生")
    deck.img(s, "site_analysis", 44, 136, 1064, 599, mode="contain", placeholder="场地条件分析图")
    rx, rw = 1128, 408
    cards = [
        ("城市界面", "南侧城市主干道为城市展示面与人流来向，设主入口与前场；东侧次干道集中车行与后勤；北侧居住社区控制噪声与体量压迫。"),
        ("景观资源", "西侧紧邻滨江绿带与河道，是最重要的景观面；降低西侧体量并留出视线通廊，滨水步道与场地步行系统连通。"),
        ("约束与命题", "计容 50,400㎡、密度 ≤ 38%、限高 36m、退线 8~12m；满铺基底平均约 4.7 层，必须用庭院、退台与街巷提升体验。"),
    ]
    for i, (title_, body) in enumerate(cards):
        y = 146 + i * 208
        deck.card(s, rx, y, rw, 194, fill=WHITE, line=LINE, bar=ACCENT if i == 2 else SAGE)
        s.text(rx + 22, y + 16, rw - 40, 26, title_, size=13, color=INK, bold=True)
        s.text(rx + 22, y + 52, rw - 40, 128, body, size=10.2, color=T["ink"], line_spacing=1.42)
    s.rect(rx, 786, rw, 58, fill=INK, radius=4)
    s.text(rx + 18, 798, rw - 36, 38, "设计命题：把城市客流引向水岸，让公共生活发生在院落与街巷之间。", size=10.6, color=PAPER, bold=True, line_spacing=1.3)
    return s


def slide_strategy(deck: Deck) -> Slide:
    data = deck.data
    st = data["strategy"]
    s = deck.base("03 / 设计策略", "设计策略框架", st.get("positioning", ""))
    deck.img(s, "strategy_framework", 44, 136, 1064, 599, mode="contain", placeholder="策略框架图")
    rx, rw = 1128, 408
    s.text(rx, 138, rw, 26, "核心矛盾与回应", size=13.5, color=INK, bold=True)
    for i, t in enumerate(st.get("core_tensions", [])[:4]):
        y = 170 + i * 148
        deck.card(s, rx, y, rw, 136, fill=WHITE, line=LINE)
        s.rect(rx + 16, y + 16, 24, 24, fill=ACCENT, radius=4)
        s.text(rx + 16, y + 18, 24, 20, str(i + 1), size=10, color="#FFFFFF", bold=True, align="ctr")
        s.text(rx + 50, y + 16, rw - 64, 26, t.get("title", ""), size=11.8, color=INK, bold=True)
        s.text(rx + 16, y + 50, rw - 32, 74, _short("回应：" + t.get("response", ""), 72), size=9.3, color=MUTED, line_spacing=1.35)
    sf = st.get("spatial_framework", {})
    s.rect(rx, 770, rw, 74, fill="#EFE8DA", radius=4)
    s.text(rx + 16, 780, rw - 32, 20, "空间结构", size=8.8, color=ACCENT, bold=True, char_spacing=1.5)
    s.text(rx + 16, 800, rw - 32, 32, sf.get("title", "一核 · 两轴 · 多院 · 多点"), size=16, color=INK, bold=True)
    return s


def slide_knowledge(deck: Deck) -> Slide:
    data = deck.data
    s = deck.base("03 / 知识依据", "知识库：设计输出的依据", "规范标准 · 设计原理 · 类型要点 · 案例参考 · 地方经验")
    kb = data.get("kb_stats", {})
    counts = kb.get("by_category", {})
    labels = kb.get("labels", {})
    tiles = [("regulation", "规范标准"), ("principle", "设计原理"), ("typology", "类型要点"), ("case", "案例参考")]
    lx = 64
    for i, (key, lab) in enumerate(tiles):
        x = lx + (i % 2) * 202
        y = 142 + (i // 2) * 122
        deck.card(s, x, y, 190, 108, fill=WHITE, line=LINE)
        s.text(x + 16, y + 14, 160, 22, lab, size=9.8, color=MUTED)
        s.text(x + 16, y + 38, 160, 42, str(counts.get(key, 0)), size=26, color=ACCENT, bold=True)
        s.text(x + 16, y + 82, 160, 18, "条可检索知识", size=8.2, color=MUTED)
    # 维护说明
    deck.card(s, lx, 392, 392, 440, fill="#EFE8DA", line=LINE)
    s.text(lx + 20, 408, 352, 26, "动态迭代 · 随时维护", size=12.5, color=INK, bold=True)
    lines = [
        "知识库以 JSON 存储于 knowledge/kb.json，是策略推导、合规校核与汇报引用的共同依据。",
        "新增：arch.py kb add --category regulation --title ...",
        "检索：arch.py kb search 关键词 --project-type cultural_creative",
        "修改 / 删除：arch.py kb update <ID> / arch.py kb delete <ID>",
        "导出：arch.py kb export --out knowledge/kb.md",
    ]
    yy = 446
    for ln in lines:
        s.rect(lx + 20, yy + 7, 5, 5, fill=ACCENT, radius=2.5)
        s.text(lx + 34, yy, 340, 62, ln, size=9.2, color=T["ink"], line_spacing=1.35)
        yy += 62 if len(ln) > 32 else 38
    s.text(lx + 20, 788, 352, 30, f"本次方案共引用 {len(data['strategy'].get('knowledge_used', []))} 条知识（见右）", size=9.5, color=ACCENT, bold=True)
    # 右侧知识卡
    used = data["strategy"].get("knowledge_used", [])[:8]
    for i, k in enumerate(used):
        x = 504 + (i % 2) * 520
        y = 142 + (i // 2) * 174
        deck.card(s, x, y, 504, 160, fill=WHITE, line=LINE)
        s.rect(x, y, 4, 160, fill=SAGE if k.get("category") != "regulation" else ACCENT)
        chip_w = deck.chip(s, x + 16, y + 14, k.get("id", ""), fill=ACCENT if k.get("category") == "regulation" else SAGE, size=8.5, pad=9)
        cat = labels.get(k.get("category", ""), k.get("category", ""))
        s.text(x + 24 + chip_w, y + 17, 200, 20, cat, size=8.8, color=MUTED)
        s.text(x + 16, y + 48, 472, 24, _short(k.get("title", ""), 30), size=11.5, color=INK, bold=True)
        s.text(x + 16, y + 76, 472, 70, _short(k.get("summary", ""), 78), size=9.4, color=T["ink"], line_spacing=1.34)
    return s


def slide_workshop(deck: Deck) -> Slide:
    data = deck.data
    w = data["workshop"]
    s = deck.base("04 / 主创讨论", "模拟主创讨论：三轮推演", "破题发散 → 质询碰撞 → 收敛定调")
    for i, rnd in enumerate(w.get("rounds", [])[:3]):
        x = 64 + i * 504
        deck.card(s, x, 144, 472, 426, fill=WHITE, line=LINE, bar=ACCENT if i == 2 else SAGE)
        s.text(x + 22, 160, 200, 22, f"第 {rnd['no']} 轮", size=10, color=ACCENT, bold=True, char_spacing=1.2)
        s.text(x + 22, 184, 420, 32, rnd.get("title", ""), size=17, color=INK, bold=True)
        s.text(x + 22, 224, 428, 44, _short("目标：" + rnd.get("goal", ""), 58), size=9.4, color=MUTED, line_spacing=1.35)
        s.hline(x + 22, x + 450, 274, LINE, 0.7)
        speeches = rnd.get("speeches", [])
        picks = speeches[:2]
        yy = 286
        for sp in picks:
            s.text(x + 22, yy, 420, 20, f"{sp['speaker']}（{sp['role']}{' · ' + sp['topic'] if sp.get('topic') else ''}）", size=9.2, color=ACCENT, bold=True)
            s.text(x + 22, yy + 22, 426, 96, _short(sp.get("text", ""), 104), size=9.1, color=T["ink"], line_spacing=1.34)
            yy += 132
    # 主创拍板
    s.text(64, 584, 400, 26, "主创拍板", size=13.5, color=INK, bold=True)
    s.text(1536, 588, 300, 20, "DECISIONS", size=8.5, color=MUTED, align="r", char_spacing=1.4)
    for i, dcs in enumerate(w.get("decisions", [])[:3]):
        y = 618 + i * 72
        deck.card(s, 64, y, 1472, 62, fill=WHITE, line=LINE)
        s.rect(64, y, 68, 62, fill=ACCENT if i == 0 else SAGE)
        s.text(64, y + 18, 68, 26, dcs.get("id", f"D{i + 1}"), size=13, color="#FFFFFF", bold=True, align="ctr")
        s.text(150, y + 9, 128, 24, dcs.get("title", ""), size=11.2, color=INK, bold=True)
        s.text(280, y + 9, 1230, 46, _short(dcs.get("text", ""), 88), size=10.2, color=T["ink"], line_spacing=1.3, valign="ctr")
    return s


def slide_overview(deck: Deck) -> Slide:
    data = deck.data
    s = deck.base("04 / 方案总览", "三个差异化方向", "同一场地 · 同一指标 · 三种空间原型")
    pal_cols = {"A": "#B65C38", "B": "#5E8094", "C": "#8A7650"}
    for i, d in enumerate(data["ranked"][:3]):
        x = 64 + i * 496
        deck.card(s, x, 140, 472, 708, fill=WHITE, line=LINE)
        deck.img(s, f"{d['id']}_axo_01_se", x + 14, 154, 444, 250, mode="cover", placeholder="鸟瞰")
        col = pal_cols.get(d["id"], ACCENT)
        s.rect(x + 14, 154, 444, 6, fill=col)
        if d.get("recommended"):
            s.rect(x + 314, 168, 130, 30, fill=col, radius=15)
            s.text(x + 314, 173, 130, 22, "★ 推荐深化", size=9.5, color="#FFFFFF", bold=True, align="ctr")
        s.text(x + 18, 420, 90, 44, d["id"], size=30, color=col, bold=True)
        s.text(x + 72, 420, 380, 36, d["name"], size=21, color=INK, bold=True, char_spacing=1.5)
        s.text(x + 74, 458, 380, 22, d.get("subtitle", ""), size=10.2, color=ACCENT, bold=True)
        s.text(x + 18, 492, 436, 46, _short(d.get("tagline", ""), 46), size=10.2, color=MUTED, line_spacing=1.35)
        st = d["stats"]
        kpis = [(fmt_int(st["gfa_above_sqm"]) + "㎡", "地上计容"), (f"{st['far_actual']:.2f}", "容积率"),
                (fmt_pct(st["coverage_ratio"]), "密度"), (f"{st['max_height_m']:.1f}m / {st['max_floors']}F", "高度 / 层数")]
        for j, (val, lab) in enumerate(kpis):
            kx = x + 18 + (j % 2) * 222
            ky = 552 + (j // 2) * 58
            s.text(kx, ky, 208, 28, val, size=14, color=INK, bold=True)
            s.text(kx, ky + 26, 208, 18, lab, size=8.6, color=MUTED)
        s.hline(x + 18, x + 454, 682, LINE, 0.7)
        ss = d["score_summary"]
        s.text(x + 18, 696, 436, 24, f"综合得分 {ss['final_score']:.2f} ｜ 合规 {ss['compliance_score']:.2f}/10", size=11.2, color=col, bold=True)
        s.text(x + 18, 726, 436, 22, f"排名第 {ss['rank']} 名" + (" · 优先深化" if d.get("recommended") else " · 备选方向"), size=9.6, color=MUTED)
        s.text(x + 18, 762, 436, 62, _short(d.get("recommendation", ""), 52), size=9.2, color=T["ink"], line_spacing=1.34)
    return s


def slide_comparison(deck: Deck) -> Slide:
    data = deck.data
    cmp_ = data["comparison"]
    s = deck.base("08 / 方案比选", "方案比选与推荐结论", cmp_.get("formula", ""))
    deck.img(s, "comparison_chart", 44, 136, 1064, 599, mode="contain", placeholder="方案比选图")
    rx, rw = 1128, 408
    rec = cmp_["recommended"]
    s.rect(rx, 146, rw, 196, fill=INK, radius=5)
    s.text(rx + 20, 160, 200, 20, "推荐方案", size=9.5, color=OCHRE, bold=True, char_spacing=1.5)
    s.text(rx + 20, 184, 260, 28, f"{rec['id']} · {rec['name']}", size=20, color=PAPER, bold=True)
    s.text(rx + rw - 20, 184, 120, 26, f"{rec['final_score']:.2f}", size=20, color=OCHRE, bold=True, align="r")
    s.text(rx + 20, 224, rw - 40, 22, rec.get("subtitle", ""), size=9.5, color="#D4C5B3")
    s.text(rx + 20, 254, rw - 40, 76, _short(rec.get("reason", ""), 82), size=9.2, color="#C6D0C8", line_spacing=1.34)
    s.text(rx, 360, rw, 24, "下一步工作", size=12.5, color=INK, bold=True)
    for i, step in enumerate(cmp_.get("next_steps", [])[:5]):
        y = 392 + i * 86
        s.rect(rx, y + 2, 22, 22, fill=SAGE, radius=11)
        s.text(rx, y + 3.5, 22, 18, str(i + 1), size=9, color="#FFFFFF", bold=True, align="ctr")
        s.text(rx + 32, y, rw - 32, 76, _short(step, 68), size=9.3, color=T["ink"], line_spacing=1.34)
    return s


def slide_next(deck: Deck) -> Slide:
    data = deck.data
    rec = data["recommended"]
    d = data["directions"][rec["id"]]
    s = deck.base("08 / 推荐与下一步", "推荐方案与深化路线", "建议以 A 为深化首选，B / C 作为备选与策略补充")
    deck.card(s, 64, 146, 660, 534, fill=INK, line=None)
    s.rect(64, 146, 8, 534, fill=ACCENT)
    s.text(100, 170, 200, 22, "推荐深化方案", size=10, color=OCHRE, bold=True, char_spacing=1.5)
    s.text(100, 200, 220, 110, d["id"], size=92, color=ACCENT, bold=True)
    s.text(240, 216, 460, 46, d["name"], size=32, color=PAPER, bold=True, char_spacing=2)
    s.text(242, 264, 440, 26, d.get("subtitle", ""), size=13, color="#E7C9B0", bold=True)
    s.text(242, 302, 450, 40, _short(d.get("tagline", ""), 40), size=10.2, color="#B8C7BF")
    s.hline(100, 688, 362, "#42534D", 0.8)
    yy = 384
    for i, txt in enumerate([d.get("recommendation", "")] + d.get("pros", [])[:2]):
        s.rect(100, yy + 7, 6, 6, fill=OCHRE, radius=3)
        s.text(118, yy, 566, 76, _short(txt, 74), size=10.1, color="#D6DED8" if i else "#F0E7DA", line_spacing=1.36)
        yy += 82
    s.text(100, 632, 580, 24, f"综合得分 {d['score_summary']['final_score']:.2f} ｜ 合规 {d['score_summary']['compliance_score']:.2f}/10 ｜ 排名第 1", size=10.2, color=OCHRE, bold=True)
    # 右侧步骤与确认
    rx = 768
    s.text(rx, 138, 500, 24, "深化工作路线", size=12.5, color=INK, bold=True)
    for i, step in enumerate(data["comparison"].get("next_steps", [])[:5]):
        y = 170 + i * 92
        deck.card(s, rx, y, 768, 80, fill=WHITE, line=LINE)
        s.rect(rx, y, 54, 80, fill=ACCENT if i == 0 else SAGE)
        s.text(rx, y + 26, 54, 28, f"0{i + 1}", size=14, color="#FFFFFF", bold=True, align="ctr")
        s.text(rx + 72, y + 12, 680, 58, _short(step, 66), size=10.1, color=T["ink"], line_spacing=1.34, valign="ctr")
    s.rect(rx, 654, 768, 138, fill="#EFE8DA", line=LINE, radius=4)
    s.text(rx + 20, 668, 720, 24, "需与业主确认事项", size=10.8, color=ACCENT, bold=True)
    items = ["计容口径与地方规则（屋顶绿化、连廊、雨棚）", "消防车道 / 登高场地与地下车库坡道位置", "分期建设与运营主体（A 首选、B/C 备选）"]
    yy = 700
    for it in items:
        s.rect(rx + 20, yy + 7, 6, 6, fill=ACCENT, radius=3)
        s.text(rx + 36, yy, 710, 24, it, size=9.8, color=T["ink"])
        yy += 28
    return s


def slide_closing(deck: Deck) -> Slide:
    data = deck.data
    proj = data["analysis"]["meta"]["project_name"]
    s = deck.add(INK, section="", dark=True, footer=True)
    s.rect(0, 0, 1600, 7, fill=ACCENT)
    s.rect(94, 190, 8, 360, fill=ACCENT)
    s.text(134, 196, 900, 30, proj, size=17, color="#B8C7BF", char_spacing=1.2)
    s.text(130, 254, 1200, 100, "谢谢聆听 · 敬请指正", size=56, color="#F7F3EA", bold=True, char_spacing=4)
    s.text(134, 386, 1200, 44, "THANK YOU · 期待与您共同深化下一步设计", size=16, color=OCHRE, bold=True, char_spacing=2)
    s.hline(134, 1466, 466, "#42534D", 1.0)
    y = 500
    for d in data["ranked"]:
        s.rect(134, y + 2, 10, 26, fill="#B9643C" if d["id"] == "A" else ("#5E8094" if d["id"] == "B" else "#8A7650"))
        s.text(158, y, 800, 30, f"方案 {d['id']} · {d['name']} — {d.get('tagline', '')}", size=13.5, color="#DDE5DF")
        y += 44
    s.text(134, 690, 1200, 60, "交付物：汇报 PPTX ｜ HTML 成果展示页 ｜ 无限画布 ｜ 三方案演示视频 ｜ 全套图纸与效果图\n概念方案阶段成果 · 不替代报规、消防审查、日照分析、交通评估与施工图设计", size=10.5, color="#93A69D", line_spacing=1.55)
    return s
