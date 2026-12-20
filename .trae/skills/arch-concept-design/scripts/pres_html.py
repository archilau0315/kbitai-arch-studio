"""生成离线 HTML 设计成果展示页（单文件 + assets 目录，支持灯箱、视频与打印）。"""
from __future__ import annotations

import shutil
from pathlib import Path

from palettes import get_palette
from pres_common import T, asset_rel, prepare_assets
from common import fmt_int, fmt_pct, now_iso

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_ROOT / "templates" / "report_template.html"
PAL_COLS = {"A": "#B65C38", "B": "#5E8094", "C": "#8A7650"}


def _h(s) -> str:
    from pres_common import h
    return h(s)


def _fig(d: dict, key: str, cap: str = "", paper: bool = False, tag: str = "") -> str:
    rel = asset_rel(d, key)
    if not rel:
        return ""
    cls = "figure paperbg" if paper else "figure"
    cap_html = f'<div class="cap"><span>{_h(cap)}</span><a href="{_h(rel)}" target="_blank" rel="noopener">查看原图 ↗</a></div>' if cap else ""
    return (f'<figure class="{cls}" style="margin:0">'
            f'<img src="{_h(rel)}" alt="{_h(cap)}" loading="lazy" data-lightbox="{_h(rel)}" data-cap="{_h(cap)}">'
            f'{cap_html}</figure>')


def _short(s: str, n: int) -> str:
    s = str(s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip("，。；、 ") + "…"


def section_overview(data: dict) -> str:
    a = data["analysis"]
    cmp_ = data["comparison"]
    total_sheets = sum(len(d["_manifest"].get("sheets", [])) for d in data["directions"].values())
    total_renders = sum(len(d["_manifest"].get("renderings", [])) for d in data["directions"].values())
    total_diagrams = len(data["diagrams"])
    total_videos = len(data["films"])
    rec = data["recommended"]
    cards = []
    stats = [
        (str(len(data["directions"])), "差异化设计方向", "围合院落 / 板式退台 / 街巷聚落"),
        (str(total_sheets), "A3 概念图纸", "总平 · 各层平面 · 四向立面 · 剖面"),
        (str(total_renders), "鸟瞰与人视效果图", "每案 2 张鸟瞰 + 3 张关键空间"),
        (str(total_videos), "设计演示视频", f"另含 {total_diagrams} 张分析图与 1 套 PPT/HTML/画布"),
    ]
    for v, l, sub in stats:
        cards.append(f'<div class="card stat"><div class="l">{_h(l)}</div><div class="v">{_h(v)}</div><div class="t">{_h(sub)}</div></div>')
    dir_cards = []
    for d in data["ranked"]:
        did = d["id"]
        col = PAL_COLS.get(did, T["accent"])
        rel = asset_rel(d, f"{did}_axo_01_se")
        dir_cards.append(
            f'<a class="card" href="#dir-{did}" style="padding:0;overflow:hidden;display:block;border-top:4px solid {col}">'
            f'<img src="{_h(rel)}" alt="{_h(d["name"])}鸟瞰" loading="lazy" style="width:100%;aspect-ratio:16/8.2;object-fit:cover">'
            f'<div style="padding:20px 22px"><div style="display:flex;justify-content:space-between;align-items:center">'
            f'<span class="num" style="color:{col};font-weight:800;letter-spacing:1.5px">方案 {did}</span>'
            f'<span class="pill {"accent" if d.get("recommended") else ""}">{"★ 推荐深化" if d.get("recommended") else "备选方向"}</span></div>'
            f'<h3 style="margin:8px 0 4px;font-size:23px">{_h(d["name"])}</h3>'
            f'<p style="color:var(--muted);font-size:13.5px;margin-bottom:12px">{_h(d.get("subtitle", ""))}</p>'
            f'<p style="font-size:14px">{_h(_short(d.get("tagline", ""), 40))}</p>'
            f'<div style="display:flex;gap:16px;margin-top:14px;font-size:12.5px;color:var(--muted)">'
            f'<span>综合 <b style="color:{col};font-size:16px">{d["score_summary"]["final_score"]:.2f}</b></span>'
            f'<span>合规 <b>{d["score_summary"]["compliance_score"]:.2f}</b>/10</span>'
            f'<span>排名 <b>{d["score_summary"]["rank"]}</b></span></div></div></a>'
        )
    return f'''
<section class="sec" id="overview">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">OVERVIEW · 成果概览</div>
      <h2>从一份任务书，到一套可汇报的完整方案</h2>
      <p>{_h(a["meta"]["project_name"])} 概念方案设计覆盖任务书解析、知识库引用、策略推导、三轮主创讨论、三案推演、图纸与效果图、演示视频与标准化汇报。以下为全部成果入口。</p></div>
    <div class="grid g4 reveal">{''.join(cards)}</div>
    <div class="grid g3 reveal" style="margin-top:22px">{''.join(dir_cards)}</div>
  </div>
</section>'''


def section_brief(data: dict) -> str:
    a = data["analysis"]
    ind = a["indicators"]
    metrics = [
        ("用地面积", f"{fmt_int(ind['site_area_sqm'])} ㎡", f"东西 {ind['site_width_m']:.0f}m × 南北 {ind['site_depth_m']:.0f}m"),
        ("地上计容上限", f"{fmt_int(ind['gfa_target_sqm'])} ㎡", f"容积率 ≤ {ind['far_max']:.2f}"),
        ("建筑密度", f"≤ {fmt_pct(ind['coverage_max'])}", f"绿地率 ≥ {fmt_pct(ind['green_min'])}"),
        ("建筑高度", f"≤ {ind['height_limit_m']:g} m", f"地上 ≤ {ind['floors_above_limit']} 层 · 地下 {ind['floors_below']} 层"),
        ("机动车停车", f"≥ {ind['parking_stalls_demand']} 辆", f"配比 {ind.get('parking_ratio_per_100sqm', 0.8)} 车位 / 100㎡"),
        ("建筑退线", f"北{ind['setbacks_m']['north']:g} / 南{ind['setbacks_m']['south']:g} / 东{ind['setbacks_m']['east']:g} / 西{ind['setbacks_m']['west']:g} m", "体量须落在退线包络内"),
    ]
    m_html = "".join(f'<div class="card stat"><div class="l">{_h(l)}</div><div class="v" style="font-size:{"25px" if len(v) < 15 else "19px"}">{_h(v)}</div><div class="t">{_h(t)}</div></div>' for l, v, t in metrics)
    progs = a.get("program", [])
    max_r = max([p["ratio"] for p in progs] or [1])
    prog_html = ""
    for p in progs:
        w = max(4, p["ratio"] / max_r * 100)
        prog_html += (f'<div style="display:grid;grid-template-columns:90px 1fr 76px 58px;gap:10px;align-items:center;margin:9px 0;font-size:13.5px">'
                      f'<span>{_h(p["name"])}</span><span style="height:9px;background:#E4DBCB;border-radius:6px;overflow:hidden;display:block">'
                      f'<i style="display:block;height:100%;width:{w:.1f}%;background:var(--sage);border-radius:6px"></i></span>'
                      f'<b style="font-size:12.5px;text-align:right">{fmt_int(p.get("area_sqm", 0))}㎡</b>'
                      f'<span style="font-size:12px;color:var(--muted);text-align:right">{p["ratio"] * 100:.0f}%</span></div>')
    goals = "".join(f'<li>{_h(g)}</li>' for g in a.get("goals", [])[1:6])
    return f'''
<section class="sec alt" id="brief">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">01 · 任务书解读</div><h2>先把条件和约束读透</h2>
      <p>程序自动解析任务书中的用地、指标、功能配比、退线与目标，形成统一的设计输入，并由指标反推体量容量与可能的冲突项。</p></div>
    <div class="two-col">
      <div class="reveal">
        <h3 class="subsec-title" style="margin-top:0"><span>CONTROL</span>核心控制指标</h3>
        <div class="grid g3">{m_html}</div>
        <div class="card" style="margin-top:20px">
          <h3>功能构成与面积配比</h3>{prog_html}
        </div>
      </div>
      <div class="reveal">
        <h3 class="subsec-title" style="margin-top:0"><span>GOALS</span>目标与定位</h3>
        <div class="card"><ul class="list">{goals}</ul></div>
        <div class="card" style="margin-top:18px;background:#F8F2E8">
          <h3 style="font-size:16px">设计命题</h3>
          <p>把城市客流引向水岸，让公共生活发生在院落与街巷之间；在刚性指标与限高之内，用空间原型而不是表皮符号建立场所感。</p>
        </div>
      </div>
    </div>
  </div>
</section>'''


def section_site(data: dict) -> str:
    return f'''
<section class="sec" id="site">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">02 · 场地解读</div><h2>城市关系、景观资源与约束</h2>
      <p>南侧主干道是城市展示面与人流来向，东侧次干道承担车行与后勤，北侧居住社区需要声与尺度的缓冲，西侧滨江绿带与河道是最重要的景观面。</p></div>
    <div class="two-col wide-left reveal">
      <div>{_fig(data, "site_analysis", "场地条件与设计命题分析图")}</div>
      <div>
        <div class="card" style="border-left:4px solid var(--sage)"><h3>城市界面</h3><p>南动北静、东车西景：主入口与前场面向南侧城市干道；机动车与地库坡道集中东侧；北侧控制体量与噪声。</p></div>
        <div class="card" style="margin-top:16px;border-left:4px solid var(--sage)"><h3>景观资源</h3><p>西侧滨江绿带与河道：降低西侧体量、留出视线通廊，滨水步道与场地步行系统连续衔接。</p></div>
        <div class="card" style="margin-top:16px;border-left:4px solid var(--accent)"><h3>约束与挑战</h3><p>计容 50,400㎡、密度 ≤ 38%、限高 36m、退线 8~12m；满铺基底平均约 4.7 层，必须依靠庭院、退台与街巷创造体验。</p></div>
      </div>
    </div>
  </div>
</section>'''


def section_strategy(data: dict) -> str:
    st = data["strategy"]
    tiles = ""
    kb = data.get("kb_stats", {})
    for cat, lab in [("regulation", "规范标准"), ("principle", "设计原理"), ("topology", "类型要点"), ("case", "案例参考"), ("material", "材料构造")]:
        key = "typology" if cat == "topology" else cat
        tiles += f'<span class="pill">{_h(lab)} <b style="color:var(--accent)">{kb.get("by_category", {}).get(key, 0)}</b></span>'
    used_cards = ""
    for k in st.get("knowledge_used", [])[:6]:
        used_cards += f'<div class="card" style="padding:18px 20px"><div style="display:flex;gap:8px;align-items:center;margin-bottom:6px"><span class="pill accent" style="font-size:11px">{_h(k.get("id", ""))}</span><span style="font-size:11.5px;color:var(--muted)">{_h(kb.get("labels", {}).get(k.get("category", ""), ""))}</span></div><h3 style="font-size:15.5px;margin-bottom:4px">{_h(k.get("title", ""))}</h3><p style="font-size:12.8px">{_h(_short(k.get("summary", ""), 60))}</p></div>'
    return f'''
<section class="sec alt" id="strategy">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">03 · 知识依据与设计策略</div><h2>从矛盾到空间原型</h2>
      <p>知识库中的规范、原理、案例与材料经验，与场地条件和任务书目标一起，推导出六大策略支柱与“一核·两轴·多院·多点”的空间结构。</p></div>
    <div class="reveal">{_fig(data, "strategy_framework", "设计策略框架图")}</div>
    <div class="subsec reveal">
      <h3 class="subsec-title"><span>KNOWLEDGE</span>知识库依据与动态维护</h3>
      <div class="two-col wide-right" style="align-items:center">
        <div>
          <div class="pill-row" style="margin-bottom:14px"><span class="pill accent">共 {kb.get("total", 0)} 条知识</span>{tiles}</div>
          <div class="card"><h3 style="font-size:17px">可随时增、改、删的知识库</h3>
            <p style="margin-bottom:10px">知识库存储于技能目录 <code>knowledge/kb.json</code>，是策略推导、合规校核与汇报引用的共同依据；每次新增、修改、删除都会立即影响后续检索与设计输出。</p>
            <p style="font-size:12.5px;color:var(--muted);line-height:1.9;font-family:Consolas,monospace">arch.py kb list / search 关键词 / add / update &lt;ID&gt; / delete &lt;ID&gt; / export</p></div>
        </div>
        <div class="grid g2">{used_cards}</div>
      </div>
    </div>
  </div>
</section>'''


def section_workshop(data: dict) -> str:
    w = data["workshop"]
    rounds = ""
    for rnd in w.get("rounds", []):
        sps = "".join(
            f'<div style="margin-top:12px"><div style="font-size:12px;color:var(--accent);font-weight:700">{_h(sp["speaker"])}（{_h(sp["role"])}{" · " + _h(sp["topic"]) if sp.get("topic") else ""}）</div>'
            f'<p style="font-size:13px;color:#3C4A45;line-height:1.72;margin-top:3px">{_h(_short(sp.get("text", ""), 120))}</p></div>'
            for sp in rnd.get("speeches", [])[:3])
        rounds += (f'<div class="card" style="border-top:4px solid {"var(--accent)" if rnd["no"] == 3 else "var(--sage)"}">'
                   f'<div class="num">第 {rnd["no"]} 轮</div><h3 style="font-size:21px;margin:4px 0 6px">{_h(rnd["title"])}</h3>'
                   f'<p style="font-size:12.5px;color:var(--muted)">目标：{_h(_short(rnd.get("goal", ""), 60))}</p>{sps}</div>')
    decisions = "".join(f'<div class="kv"><span><span class="pill accent" style="margin-right:8px">{_h(d.get("id", ""))}</span><b style="color:var(--ink)">{_h(d.get("title", ""))}</b></span><span style="text-align:right;max-width:780px">{_h(d.get("text", ""))}</span></div>' for d in w.get("decisions", []))
    return f'''
<section class="sec" id="workshop">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">04 · 模拟主创讨论</div><h2>先碰撞，再收敛</h2>
      <p>模拟主创建筑师、城市设计与总图、空间与功能、形态与立面、景观与生态、结构与成本、运营与策划等角色，围绕条件与知识库展开三轮讨论，形成 2~3 个真正不同的方向。</p></div>
    <div class="grid g3 reveal">{rounds}</div>
    <div class="card reveal" style="margin-top:22px"><h3>主创拍板</h3><div style="margin-top:8px">{decisions}</div></div>
  </div>
</section>'''


def section_compare(data: dict) -> str:
    cmp_ = data["comparison"]
    rows = []
    for d in cmp_["directions"]:
        st = d["stats"]
        rows.append(f'<tr><td><b>{_h(d["id"])} {_h(d["name"])}</b>{" <span class=\"pill accent\">★ 推荐</span>" if d.get("recommended") else ""}</td>'
                    f'<td class="r">{d["base_score"]:.2f}</td><td class="r">{d["compliance_score"]:.2f}</td><td class="r"><b style="font-size:15px">{d["final_score"]:.2f}</b></td>'
                    f'<td class="r">{fmt_int(st["gfa_above_sqm"])}㎡</td><td class="r">{st["far_actual"]:.2f}</td><td class="r">{fmt_pct(st["coverage_ratio"])}</td>'
                    f'<td class="r">{fmt_pct(st["green_ratio_est"])}</td><td class="r">{st["height_m"]:.1f}m / {st["floors"]}F</td><td class="r">{st["parking_provided"]}</td></tr>')
    steps = "".join(f'<li>{_h(s)}</li>' for s in cmp_.get("next_steps", []))
    rec = cmp_["recommended"]
    return f'''
<section class="sec alt" id="compare">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker">08 · 方案比选</div><h2>让推荐结论有据可依</h2>
      <p>{_h(cmp_.get("formula", ""))}；合规校核覆盖计容、密度、绿地、限高、层数、退线、停车、消防、采光、无障碍与面积闭合等 12 项。</p></div>
    <div class="reveal">{_fig(data, "comparison_chart", "三案比选：综合得分与关键技术指标")}</div>
    <div class="reveal" style="margin-top:22px;overflow:auto">
      <table class="tbl"><thead><tr><th>方案</th><th class="r">加权分</th><th class="r">合规分</th><th class="r">综合得分</th><th class="r">计容</th><th class="r">容积率</th><th class="r">密度</th><th class="r">绿地率</th><th class="r">最高</th><th class="r">车位</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
    </div>
    <div class="reco reveal" style="margin-top:26px">
      <div><div class="k">推荐方案 · RECOMMENDED</div><div class="big">{_h(rec["id"])} · {_h(rec["name"])}</div>
        <p style="margin:0 0 6px">{_h(rec.get("subtitle", ""))}</p><p style="margin:0">{_h(cmp_.get("recommendation_reason", ""))}</p></div>
      <div><div class="k" style="margin-bottom:8px">下一步深化路线</div><ul class="list dark">{steps}</ul></div>
    </div>
  </div>
</section>'''


def section_direction(data: dict, d: dict) -> str:
    did = d["id"]
    col = PAL_COLS.get(did, T["accent"])
    a = data["analysis"]
    st = d["stats"]
    comp = d["compliance"]
    film = data["films"].get(did)
    # 叙事
    story = "".join(f'<li>{_h(s)}</li>' for s in d.get("story", []))
    moves = "".join(f'<div class="move"><b>{_h(m.get("title", ""))}</b><span>{_h(m.get("desc", ""))}</span></div>' for m in d.get("spatial_moves", []))
    # 生成图
    gen_fig = _fig(data, f"concept_{did}", f"方案 {did} 生成逻辑：体量生成 / 功能分区 / 景观结构 / 交通流线")
    # 效果图
    r1 = _fig(data, f"{did}_rendering_01_entrance", "01 主入口广场 · 人视")
    r2 = _fig(data, f"{did}_rendering_02_courtyard", "02 中央庭院 / 街巷 · 人视")
    r3 = _fig(data, f"{did}_rendering_03_signature", "03 标志场景 · 人视")
    r4 = _fig(data, f"{did}_rendering_02_courtyard", "02 中央庭院 / 街巷 · 人视")
    # 图纸
    site_fig = _fig(data, f"{did}_site_plan", "总平面图 · SITE PLAN", paper=True)
    floor_figs = "".join(_fig(data, f"{did}_{k}", cap, paper=True) for k, cap in [("floor_1", "首层平面图 · 城市客厅"), ("floor_2", "标准层平面图 · 创意办公"), ("roof", "屋顶层平面图 · 第五立面"), ("basement", "地下一层平面图 · 车库设备")])
    elev_figs = "".join(_fig(data, f"{did}_{k}", cap, paper=True) for k, cap in [("elevation_south", "南立面图 · 城市主界面"), ("elevation_north", "北立面图 · 社区界面"), ("elevation_east", "东立面图 · 车行界面"), ("elevation_west", "西立面图 · 滨水界面")])
    sec_figs = "".join(_fig(data, f"{did}_{k}", cap, paper=True) for k, cap in [("section_1-1", "1-1 剖面图 · 东西向"), ("section_2-2", "2-2 剖面图 · 南北向")])
    # 视频
    video_html = ""
    if film and asset_rel(data, f"{did}_film"):
        videos = "".join(f'<span class="pill">{_h(sl.get("label", ""))} · {sl.get("duration", 0):.1f}s</span>' for sl in film.get("slides", []))
        video_html = f'''
        <div class="two-col wide-left">
          <div class="video-card"><video controls preload="metadata" poster="{_h(asset_rel(data, f"{did}_poster"))}"><source src="{_h(asset_rel(data, f"{did}_film"))}" type="video/mp4">您的浏览器不支持视频播放，请<a href="{_h(asset_rel(data, f"{did}_film"))}" download>下载 MP4</a>。</video>
            <div class="meta"><span><b>方案 {did} · {_h(d["name"])} 设计演示视频</b>　{film["duration"]:.0f} 秒 · {film["fps"]}fps · {film["format"].upper()}</span><a class="btn btn-ghost" href="../directions/{did}/film/film.html" target="_blank" style="padding:6px 14px;font-size:12px">独立播放页 ↗</a></div></div>
          <div><h3 class="subsec-title" style="margin-top:0"><span>FILM</span>视频章节</h3><div class="pill-row">{videos}</div>
            <p class="note" style="margin-top:16px">视频由方案图纸、分析图与效果图自动合成，带平移缩放与字幕，无音轨（正式汇报可后期配音/配乐）。同时输出 MP4 与离线播放页。</p>
            <div style="margin-top:16px"><a class="btn btn-dark" href="../directions/{did}/film/film.html" target="_blank">打开视频播放页</a></div></div>
        </div>'''
    # 指标与合规
    kpis = [("地上计容面积", f"{fmt_int(st['gfa_above_sqm'])} ㎡", f"≤ {fmt_int(a['indicators']['gfa_target_sqm'])} ㎡"),
            ("容积率", f"{st['far_actual']:.2f}", f"≤ {a['indicators']['far_max']:.2f}"),
            ("建筑密度", fmt_pct(st["coverage_ratio"]), f"≤ {fmt_pct(a['indicators']['coverage_max'])}"),
            ("绿地率（估算）", fmt_pct(st["green_ratio_est"]), f"≥ {fmt_pct(a['indicators']['green_min'])}"),
            ("建筑高度 / 层数", f"{st['max_height_m']:.1f}m / {st['max_floors']}F", f"≤ {a['indicators']['height_limit_m']:g}m"),
            ("机动车位", f"{st['parking_provided']} 辆", f"需求 {st['parking_demand']} 辆")]
    kv_html = "".join(f'<div class="kv"><span>{_h(l)}</span><b>{_h(v)} <small style="color:var(--muted);font-weight:400">{_h(t)}</small></b></div>' for l, v, t in kpis)
    prog_rows = "".join(f'<div class="kv"><span>{_h(p["name"])}</span><b>{fmt_int(p["area_sqm"])} ㎡ <small style="color:var(--muted);font-weight:400">{p["ratio"] * 100:.1f}%</small></b></div>' for p in d.get("program_allocation", []))
    checks = "".join(
        f'<div class="check"><span class="dot {_h(c["status"])}"></span><div><b>{_h(c["label"])} <span class="cmp-tag tag-{_h(c["status"])}">{"通过" if c["status"] == "pass" else ("提示" if c["status"] == "warn" else "不满足")}</span></b>'
        f'<small>{_h(c["value"])}　｜　要求 {_h(c["target"])}</small></div></div>'
        for c in comp.get("checks", [])
    )
    sugs = "".join(f'<li>{_h(s)}</li>' for s in comp.get("suggestions", [])[:5])
    score = d["score_summary"]
    # 图库：渲染图用 2 张+1 张
    return f'''
<section class="sec {'alt' if did in ('B',) else ''}" id="dir-{did}" style="--c:{col}">
  <div class="wrap">
    <div class="dir-head reveal">
      <div class="txt">
        <div class="id" style="color:{col}">方案 {did} ｜ CHAPTER {5 + ["A", "B", "C"].index(did) if did in "ABC" else 0:02d}</div>
        <h3>{_h(d["name"])}</h3>
        <div class="sub">{_h(d.get("subtitle", ""))}</div>
        <p class="tag">{_h(d.get("tagline", ""))}</p>
        <div class="metrics">
          <div><b>{fmt_int(st["gfa_above_sqm"])}㎡</b><span>地上计容</span></div>
          <div><b>{st["far_actual"]:.2f}</b><span>容积率</span></div>
          <div><b>{fmt_pct(st["coverage_ratio"])}</b><span>建筑密度</span></div>
          <div><b>{st["max_height_m"]:.1f}m / {st["max_floors"]}F</b><span>高度 / 层数</span></div>
          <div><b>{_h(d["facade"]["style"])}</b><span>立面风格</span></div>
        </div>
      </div>
      <div class="img"><img src="{_h(asset_rel(data, f"{did}_axo_02_sw" if f"{did}_axo_02_sw" in data["assets"] else f"{did}_axo_01_se"))}" alt="{_h(d["name"])}鸟瞰" loading="lazy"></div>
      <div class="score">综合得分 <b>{score["final_score"]:.2f}</b>合规 {score["compliance_score"]:.2f}/10 · 第 {score["rank"]} 名{" · ★ 推荐" if d.get("recommended") else ""}</div>
    </div>

    <div class="subsec reveal" style="margin-top:0">
      <h3 class="subsec-title"><span>CONCEPT</span>概念叙事与空间手法</h3>
      <div class="two-col">
        <div><p style="font-size:15px;color:#364540;margin:0 0 14px">{_h(d.get("concept", ""))}</p><ul class="list">{story}</ul></div>
        <div><div class="moves">{moves}</div>
          <div class="card" style="margin-top:14px"><h3 style="font-size:16px">立面与景观</h3>
            <p style="font-size:13.5px;margin-bottom:6px"><b>立面：</b>{_h(d["facade"]["style"])} —— {_h("、".join(d["facade"].get("materials", [])))}</p>
            <p style="font-size:13.5px"><b>景观：</b>{_h(d["landscape"]["concept"])} —— {_h("、".join(d["landscape"].get("key_spaces", [])))}</p></div>
        </div>
      </div>
    </div>

    <div class="subsec reveal">
      <h3 class="subsec-title"><span>GENERATION</span>设计生成：体量 · 功能 · 景观 · 交通</h3>
      {gen_fig}
    </div>

    <div class="subsec reveal">
      <h3 class="subsec-title"><span>PERSPECTIVES</span>关键空间效果图</h3>
      <div class="gallery two">{r1}{r2}</div>
      <div class="gallery" style="grid-template-columns:1.25fr .75fr;margin-top:16px">{r3}<div class="card" style="background:linear-gradient(160deg,#F8F3E9,#EFE6D6)"><div class="num">空间氛围</div><h3 style="font-size:22px;margin:6px 0 10px">{_h(d.get("tagline", ""))}</h3><p style="font-size:13.8px">{_h(_short(d.get("story", [""])[0] if d.get("story") else "", 96))}</p><div class="pill-row" style="margin-top:16px"><span class="pill accent">{_h(d["facade"]["style"])}</span><span class="pill">{_h(d["landscape"]["concept"])}</span></div></div></div>
    </div>

    <div class="subsec reveal">
      <h3 class="subsec-title"><span>DRAWINGS</span>图纸成果：总平 · 平面 · 立面 · 剖面</h3>
      {site_fig}
      <div class="gallery four" style="margin-top:16px">{floor_figs}</div>
      <div class="gallery four" style="margin-top:16px">{elev_figs}</div>
      <div class="gallery two" style="margin-top:16px">{sec_figs}</div>
    </div>

    <div class="subsec reveal">
      <h3 class="subsec-title"><span>FILM</span>设计演示视频</h3>
      {video_html}
    </div>

    <div class="subsec reveal">
      <h3 class="subsec-title"><span>INDICATORS &amp; COMPLIANCE</span>技术指标与合规校核</h3>
      <div class="two-col">
        <div><div class="card"><h3 style="margin-bottom:6px">关键技术指标</h3>{kv_html}</div>
          <div class="card" style="margin-top:16px"><h3 style="margin-bottom:6px">功能面积分配</h3>{prog_rows}</div>
          <div class="pill-row" style="margin-top:16px"><a class="btn btn-outline" href="../directions/{did}/summary.md" target="_blank">方案说明 MD ↗</a><a class="btn btn-outline" href="../directions/{did}/compliance.md" target="_blank">合规报告 MD ↗</a></div></div>
        <div><div class="card" style="display:flex;gap:18px;align-items:center;justify-content:space-between;flex-wrap:wrap;border-left:5px solid {col if comp.get("overall") == "pass" else "#B64C32"}">
            <div><div class="num">合规校核结论</div><h3 style="font-size:23px;margin:4px 0 2px">{_h(comp.get("overall_label", ""))}</h3><p style="font-size:12.8px">通过 {comp["counts"].get("pass", 0)} 项 · 提示 {comp["counts"].get("warn", 0)} 项 · 不满足 {comp["counts"].get("fail", 0)} 项</p></div>
            <div style="text-align:right"><div style="font-size:36px;font-weight:800;color:{col};line-height:1">{comp["score_10"]:.2f}</div><div style="font-size:12px;color:var(--muted)">合规得分 / 10</div></div></div>
          <div class="checks" style="margin-top:14px">{checks}</div>
          <div class="card" style="margin-top:14px"><h3 style="font-size:16px">深化阶段需落实</h3><ul class="list" style="margin-top:8px">{sugs}</ul><p class="note" style="margin-top:10px">{_h(comp.get("disclaimer", ""))}</p></div>
        </div>
      </div>
    </div>
  </div>
</section>'''


def section_deliver(data: dict) -> str:
    rec = data["recommended"]
    videos = "".join(f'<a href="assets/{_h(did)}_film.mp4" target="_blank"><b>方案 {did} 演示视频</b><small>{_h(d["name"])} · {data["films"][did]["duration"]:.0f} 秒</small><em>打开 MP4 ↗</em></a>' for did, d in data["directions"].items() if did in data["films"] and asset_rel(data, f"{did}_film"))
    return f'''
<section class="sec dark" id="deliver">
  <div class="wrap">
    <div class="sec-head reveal"><div class="kicker" style="color:#E7C7AC">DELIVERABLES · 最终交付</div><h2>可直接用于项目汇报的成果包</h2>
      <p>所有成果均由同一套数据与色板驱动：图纸、效果图、演示视频、PPTX、HTML 成果页与无限画布保持口径一致、风格统一。</p></div>
    <div class="deliver reveal">
      <a href="design_report.pptx" download><b>标准化汇报 PPTX</b><small>41 页 · 16:9 · 封面、目录、解读、策略、讨论、三案逐案阐述、比选与深化路线</small><em>下载设计汇报文件 ↓</em></a>
      <a href="report.html"><b>HTML 成果展示页</b><small>离线单页 · 图片灯箱 · 内嵌视频 · 支持打印为 PDF</small><em>当前页面</em></a>
      <a href="../canvas/index.html" target="_blank"><b>无限画布工作台</b><small>阶段泳道 · 卡片拖拽 · 便签 / 画笔 / 连线批注 · 多内容并行展示</small><em>打开无限画布 ↗</em></a>
      {videos}
      <a href="../comparison/comparison.md" target="_blank"><b>比选报告</b><small>综合得分、分维度评分与合规校核明细</small><em>查看 Markdown ↗</em></a>
      <a href="../workshop/discussion.md" target="_blank"><b>主创讨论纪要</b><small>三轮模拟讨论全过程与主创拍板记录</small><em>查看 Markdown ↗</em></a>
      <a href="../strategy/strategy.md" target="_blank"><b>设计策略与知识引用</b><small>愿景、核心矛盾、六大策略与知识库引用清单</small><em>查看 Markdown ↗</em></a>
    </div>
    <p class="note" style="margin-top:24px">交付结构：<code>presentation/</code>（PPTX、HTML 与 assets）· <code>canvas/</code>（无限画布）· <code>directions/A|B|C/</code>（direction.json、图纸 SVG/PNG、效果图、视频、合规报告）· <code>analysis/</code> · <code>strategy/</code> · <code>workshop/</code> · <code>comparison/</code>。推荐方案：{_h(rec["id"])} {_h(rec["name"])}（综合得分 {rec["final_score"]:.2f}）。</p>
  </div>
</section>'''


def build_html(root: str | Path, progress=None) -> dict:
    root = Path(root)
    data = prepare_assets(root)
    a = data["analysis"]
    proj = a["meta"]["project_name"]
    rec = data["recommended"]
    hero_img = asset_rel(data, f"{rec['id']}_axo_01_se") or asset_rel(data, "site_analysis")
    chips = "".join(f'<span class="chip"><b>方案 {_h(d["id"])}</b> {_h(d["name"])} · {_h(d.get("subtitle", ""))}</span>' for d in data["ranked"])
    ind = a["indicators"]
    st = rec.get("stats") or data["directions"][rec["id"]]["stats"]
    hero = f'''
<section class="hero" id="top">
  <div class="hero-bg" style="background-image:url('{_h(hero_img)}')"></div>
  <div class="wrap">
    <div class="kicker">建筑概念方案设计 ｜ 全流程推演成果</div>
    <h1>{_h(proj)}</h1>
    <div class="sub">概念方案设计汇报</div>
    <p class="lead">{_h(a["meta"].get("type_label", ""))} ｜ {_h(a["meta"].get("climate", ""))}地区 ｜ 从任务书解析、知识库引用与多轮主创讨论，到三案深化、全套图纸效果图、演示视频与标准化汇报文件的一体化交付。</p>
    <div class="chips">{chips}</div>
    <div class="hero-metrics">
      <div><b>{fmt_int(ind["site_area_sqm"])}㎡</b><span>用地面积</span></div>
      <div><b>{fmt_int(ind["gfa_target_sqm"])}㎡</b><span>地上计容上限</span></div>
      <div><b>{ind["height_limit_m"]:g}m / {ind["floors_above_limit"]}F</b><span>限高 / 层数</span></div>
      <div><b>{fmt_pct(ind["green_min"])}</b><span>绿地率下限</span></div>
    </div>
    <div class="hero-actions">
      <a class="btn btn-primary" href="#dir-{rec["id"]}">查看推荐方案 {_h(rec["id"])} · {_h(rec["name"])}</a>
      <a class="btn btn-ghost" href="#dir-A">三案对比</a>
      <a class="btn btn-ghost" href="../canvas/index.html" target="_blank">打开无限画布 ↗</a>
      <a class="btn btn-ghost" href="design_report.pptx" download>下载汇报 PPTX ↓</a>
    </div>
  </div>
  <div class="scroll-hint">向下浏览</div>
</section>'''
    nav = [("overview", "概览"), ("brief", "任务书"), ("site", "场地"), ("strategy", "策略与知识"), ("workshop", "主创讨论")]
    nav += [(f"dir-{d['id']}", f"方案 {d['id']}") for d in data["ranked"]]
    nav += [("compare", "比选"), ("deliver", "交付成果")]
    navlinks = "".join(f'<a href="#{k}">{_h(v)}</a>' for k, v in nav)
    direction_html = "".join(section_direction(data, d) for d in data["ranked"])
    content = "\n".join([
        hero,
        section_overview(data),
        section_brief(data),
        section_site(data),
        section_strategy(data),
        section_workshop(data),
        direction_html,
        section_compare(data),
        section_deliver(data),
        f'''<footer class="footer"><div class="wrap"><div><b>{_h(proj)}</b> ｜ 建筑概念方案设计成果页 · {now_iso()[:10]}</div><div>推荐方案：{_h(rec["id"])} {_h(rec["name"])} · 综合得分 {rec["final_score"]:.2f} ｜ 概念方案阶段成果，不替代报规、消防审查与施工图设计</div></div></footer>''',
    ])
    tpl = TEMPLATE.read_text(encoding="utf-8")
    html = tpl.replace("{{TITLE}}", f"{proj} · 建筑概念方案设计成果").replace("{{PROJECT}}", _h(proj)).replace("{{NAVLINKS}}", navlinks).replace("{{CONTENT}}", content)
    out = root / "presentation" / "report.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    if progress:
        progress(f"HTML 成果页已生成：{out.name}（{out.stat().st_size / 1024:.0f}KB）")
    return {"file": "presentation/report.html", "size_kb": round(out.stat().st_size / 1024, 1)}
