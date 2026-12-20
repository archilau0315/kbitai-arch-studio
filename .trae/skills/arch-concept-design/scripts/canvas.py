"""无限画布：把全流程成果编排成可拖拽、可缩放、可批注的卡片数据与离线页面。"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from common import fmt_int, fmt_pct, init_project, now_iso, read_json, set_phase, write_json, write_text
from palettes import get_palette
from render import find_browser

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_ROOT / "templates" / "canvas_template.html"


def _thumb(root: Path, src: Path, name: str, max_w: int = 960) -> str:
    out_dir = root / "canvas" / "thumbs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{name}.jpg"
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB")
        if im.width > max_w:
            im = im.resize((max_w, int(im.height * max_w / im.width)), Image.LANCZOS)
        im.save(out, quality=84, optimize=True)
    except Exception:
        if src.exists():
            shutil.copy2(src, out)
    return f"thumbs/{out.name}"


def _rel(root: Path, p: Path) -> str:
    return os.path.relpath(p, root / "canvas").replace("\\", "/")


def build_canvas_data(root: Path) -> dict:
    analysis = read_json(root / "analysis" / "brief_analysis.json")
    strategy = read_json(root / "strategy" / "strategy.json")
    workshop = read_json(root / "workshop" / "workshop.json")
    comparison = read_json(root / "comparison" / "comparison.json")
    directions = {p.parent.name: read_json(p) for p in sorted((root / "directions").glob("*/direction.json"))}
    ranked = sorted(directions.values(), key=lambda d: d["score_summary"]["rank"])
    films = {}
    for did in directions:
        fp = root / "directions" / did / "film" / "film.json"
        if fp.exists():
            films[did] = read_json(fp)
    proj = analysis["meta"]["project_name"]
    ind = analysis["indicators"]

    lanes = [
        {"key": "analysis", "title": "任务书解读", "en": "BRIEF & SITE", "sub": "条件 · 指标 · 命题", "width": 660, "accent": "#B65C38"},
        {"key": "strategy", "title": "知识与策略", "en": "KNOWLEDGE & STRATEGY", "sub": "依据 · 矛盾 · 支柱", "width": 680, "accent": "#5F7F72"},
        {"key": "workshop", "title": "主创讨论", "en": "DESIGN WORKSHOP", "sub": "三轮推演 · 拍板", "width": 700, "accent": "#C29A58"},
    ]
    for d in ranked:
        pal = get_palette(d["archetype"])
        lanes.append({"key": d["id"], "title": f"方案 {d['id']} · {d['name']}", "en": f"SCHEME {d['id']}",
                      "sub": d.get("subtitle", ""), "width": 1150, "accent": pal["accent"]})
    lanes.append({"key": "compare", "title": "比选与交付", "en": "COMPARISON & DELIVERY", "sub": "综合得分 · 推荐 · 下一步", "width": 720, "accent": "#1E2B29"})

    cards: list[dict] = []

    def add(lane, col, title, subtitle, kind="text", **kw):
        c = {"id": kw.pop("id", f"{lane}_{col}_{len(cards)}"), "lane": lane, "col": col, "title": title, "subtitle": subtitle, "kind": kind}
        c.update(kw)
        cards.append(c)
        return c

    # 01 解读
    sums = f"用地 {fmt_int(ind['site_area_sqm'])}㎡（{ind['site_width_m']:.0f}m × {ind['site_depth_m']:.0f}m）\n地上计容 ≤ {fmt_int(ind['gfa_target_sqm'])}㎡ · 容积率 ≤ {ind['far_max']:.2f}\n密度 ≤ {fmt_pct(ind['coverage_max'])} · 绿地率 ≥ {fmt_pct(ind['green_min'])} · 限高 {ind['height_limit_m']:g}m / {ind['floors_above_limit']}F\n停车 ≥ {ind['parking_stalls_demand']} 辆（含 400 辆要求与 {ind.get('parking_ratio_per_100sqm', 0.8)} 车位/100㎡）\n退线：北{ind['setbacks_m']['north']:g} / 南{ind['setbacks_m']['south']:g} / 东{ind['setbacks_m']['east']:g} / 西{ind['setbacks_m']['west']:g} m"
    add("analysis", 0, "任务书解读", "条件 · 指标 · 约束", "text", id="a_brief", badge="01 解读", body=sums,
        meta=["南动北静", "东车西景", "向水而生"], accent="#B65C38")
    progs = "\n".join(f"{p['name']}　{fmt_int(p['area_sqm'])}㎡ · {p['ratio'] * 100:.1f}%" for p in analysis.get("program", [])[:6])
    add("analysis", 0, "功能构成", "面积配比与定位", "text", id="a_program", badge="01 解读", body=progs, meta=["公共功能沿南侧展开"])
    goals = "\n".join(f"· {g}" for g in analysis.get("goals", [])[:5])
    add("analysis", 0, "目标与定位", "任务书目标拆解", "text", id="a_goals", badge="01 解读", body=goals)
    site_png = root / "analysis" / "diagrams" / "site_analysis.png"
    if site_png.exists():
        add("analysis", 1, "场地条件与设计命题", "城市界面 · 景观资源 · 约束", "image", id="a_site",
            thumb=_thumb(root, site_png, "site_analysis"), full=_rel(root, site_png), fit="wide", badge="01 解读", accent="#B65C38",
            body="南侧主干道展示面、东侧车行、北侧社区、西侧滨江；设计命题：把城市客流引向水岸，让公共生活发生在院落与街巷之间。")

    # 02 策略
    sf_png = root / "strategy" / "diagrams" / "strategy_framework.png"
    if sf_png.exists():
        add("strategy", 0, "设计策略框架", "从矛盾到空间原型", "image", id="s_framework",
            thumb=_thumb(root, sf_png, "strategy_framework"), full=_rel(root, sf_png), fit="wide", badge="02 策略", accent="#5F7F72",
            body=strategy.get("vision", ""))
    pillars = "\n".join(f"0{i + 1}　{p.get('title', '')} —— {p.get('outcome', '')}" for i, p in enumerate(strategy.get("pillars", [])[:6]))
    add("strategy", 0, "六大策略支柱", "城市 · 功能 · 空间 · 交通 · 生态 · 立面", "text", id="s_pillars", badge="02 策略", body=pillars, accent="#5F7F72")
    sf = strategy.get("spatial_framework", {})
    sftxt = "\n".join(f"{it.get('name', '')}：{it.get('desc', '')}" for it in sf.get("items", [])[:4])
    add("strategy", 1, sf.get("title", "空间结构"), "空间结构原型", "text", id="s_structure", badge="02 策略", body=sftxt, accent="#5F7F72",
        meta=["一核 · 两轴 · 多院 · 多点"])
    used = "\n".join(f"{k.get('id', '')}　{k.get('title', '')}" for k in strategy.get("knowledge_used", [])[:8])
    add("strategy", 1, "知识库引用", "规范 · 原理 · 类型 · 案例 · 材料", "text", id="s_kb", badge="02 知识库", body=used,
        meta=["knowledge/kb.json", "arch.py kb add/update/delete"], accent="#C29A58")

    # 03 主创讨论
    for i, rnd in enumerate(workshop.get("rounds", [])[:3]):
        quotes = "\n\n".join(f"{sp['speaker']}（{sp['role']}）：{sp['text'][:78]}…" for sp in rnd.get("speeches", [])[:2])
        add("workshop", 0 if i < 2 else 1, f"第 {rnd['no']} 轮 · {rnd['title']}", rnd.get("goal", ""), "text", id=f"w_round_{rnd['no']}",
            badge=f"03 讨论 · 第{rnd['no']}轮", body=quotes, accent="#C29A58", meta=[f"{len(rnd.get('speeches', []))} 位角色发言"])
    dec = "\n\n".join(f"{dc.get('id', '')} {dc.get('title', '')}：{dc.get('text', '')}" for dc in workshop.get("decisions", [])[:4])
    add("workshop", 1, "主创拍板", "方向与原则确定", "text", id="w_decisions", badge="03 讨论 · 结论", body=dec, accent="#B65C38")

    # 04-06 方案
    for d in ranked:
        did = d["id"]
        pal = get_palette(d["archetype"])
        col = pal["accent"]
        base = root / "directions" / did
        man = read_json(base / "manifest.json") if (base / "manifest.json").exists() else {"sheets": [], "renderings": []}
        sheets = {s["key"]: base / s["file_png"] for s in man.get("sheets", [])}
        renders = {r["key"]: base / r["file_png"] for r in man.get("renderings", [])}
        st = d["stats"]
        comp = d["compliance"]
        score = d["score_summary"]
        moves = "\n".join(f"· {m.get('title', '')}：{m.get('desc', '')}" for m in d.get("spatial_moves", [])[:4])
        add(did, 0, f"方案 {did} · {d['name']}", f"{d.get('subtitle', '')} ｜ {d.get('tagline', '')}", "hero", id=f"{did}_summary",
            badge=("★ 推荐深化" if d.get("recommended") else "备选方向"), body=d.get("concept", "") + "\n\n" + moves,
            meta=[f"计容 {fmt_int(st['gfa_above_sqm'])}㎡", f"FAR {st['far_actual']:.2f}", f"密度 {fmt_pct(st['coverage_ratio'])}",
                  f"最高 {st['max_height_m']:.1f}m/{st['max_floors']}F", f"车位 {st['parking_provided']}",
                  f"综合 {score['final_score']:.2f}", f"合规 {score['compliance_score']:.2f}/10"],
            accent=col, recommended=bool(d.get("recommended")))

        def add_render(key, label, col_i, fit="wide"):
            if key in renders and renders[key].exists():
                src = renders[key]
                add(did, col_i, label, "程序化概念示意 · 非实景表现", "image", id=f"{did}_{key}",
                    thumb=_thumb(root, src, f"{did}_{key}"), full=_rel(root, src), fit="wide", badge=f"方案 {did} · 效果图", accent=col)

        add_render("axo_01_se", "场地鸟瞰 · 东南视角", 0)
        add_render("axo_02_sw", "场地鸟瞰 · 西南视角", 1)
        cg = base / "diagrams" / "concept_generation.png"
        if cg.exists():
            add(did, 0, "设计生成逻辑", "体量 · 功能 · 景观 · 交通", "image", id=f"{did}_concept",
                thumb=_thumb(root, cg, f"{did}_concept"), full=_rel(root, cg), fit="wide", badge=f"方案 {did} · 生成", accent=col,
                body=d.get("tagline", ""))
        add_render("rendering_01_entrance", "主入口广场 · 人视", 0)
        add_render("rendering_02_courtyard", "中央庭院 / 街巷 · 人视", 0)
        add_render("rendering_03_signature", "标志场景 · 人视", 1)

        def add_sheet(key, label, col_i):
            if key in sheets and sheets[key].exists():
                src = sheets[key]
                add(did, col_i, label, "A3 概念图纸 · 点击放大查看", "image", id=f"{did}_{key}",
                    thumb=_thumb(root, src, f"{did}_{key}", 1050), full=_rel(root, src), fit="sheet", badge=f"方案 {did} · 图纸", accent=col)

        add_sheet("site_plan", "总平面图", 1)
        add_sheet("floor_1", "首层平面图", 1)
        add_sheet("elevation_south", "南立面图", 1)
        add_sheet("section_1-1", "1-1 剖面图", 1)
        # 合规卡片
        cks = "\n".join(f"{'●' if c['status'] == 'pass' else ('▲' if c['status'] == 'warn' else '✕')} {c['label']}：{c['value']}" for c in comp.get("checks", []))
        add(did, 0, "指标与合规校核", f"{comp.get('overall_label', '')} ｜ {comp['score_10']:.2f}/10", "text", id=f"{did}_compliance",
            badge=f"方案 {did} · 合规", body=cks, accent=col,
            meta=[f"通过 {comp['counts'].get('pass', 0)}", f"提示 {comp['counts'].get('warn', 0)}", f"不满足 {comp['counts'].get('fail', 0)}"])
        # 视频卡片
        film = films.get(did)
        film_mp4 = base / "film" / "design_film.mp4"
        poster = base / "film" / "poster.jpg"
        if film and film_mp4.exists() and poster.exists():
            add(did, 0, "设计演示视频", f"时长约 {film['duration']:.0f} 秒 · {film['format'].upper()} · 点击播放", "video", id=f"{did}_film",
                thumb=_thumb(root, poster, f"{did}_film", 960), video=_rel(root, film_mp4), badge=f"方案 {did} · 视频", accent=col,
                body="章节：" + " / ".join(sl.get("label", "") for sl in film.get("slides", [])[:6]) + " …",
                meta=[f"{film['duration']:.0f}s", f"{film['fps']}fps", "无音轨 · 可后期配音"])

    # 07 比选与交付
    cc = root / "comparison" / "comparison_chart.png"
    if cc.exists():
        add("compare", 0, "三案比选图表", "综合得分 · 指标对比 · 推荐", "image", id="c_chart",
            thumb=_thumb(root, cc, "comparison_chart"), full=_rel(root, cc), fit="wide", badge="04 比选", accent="#1E2B29")
    rec = comparison["recommended"]
    add("compare", 0, f"推荐方案：{rec['id']} · {rec['name']}", f"综合得分 {rec['final_score']:.2f}", "hero", id="c_reco",
        badge="★ 推荐结论", body=comparison.get("recommendation_reason", ""), accent="#B65C38",
        meta=[f"加权 {rec['base_score']:.2f}", f"合规 {rec['compliance_score']:.2f}", f"综合 {rec['final_score']:.2f}"],
        links=[("打开 HTML 成果页", "../presentation/report.html"), ("下载汇报 PPTX", "../presentation/design_report.pptx")])
    steps = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(comparison.get("next_steps", [])[:5]))
    add("compare", 1, "下一步与深化路线", "需与业主确认事项", "text", id="c_next", badge="04 下一步", body=steps,
        meta=["确认计容口径", "消防与地库", "分期与运营"], accent="#5F7F72")
    add("compare", 1, "成果包与说明", "交付物导航", "links", id="c_deliver", badge="04 交付",
        body="PPTX · HTML 成果页 · 无限画布 · 三方案演示视频 · 全套图纸与效果图。\n所有成果由同一套数据与色板驱动，口径一致、风格统一。",
        links=[("打开 HTML 成果展示页", "../presentation/report.html"), ("下载标准化汇报 PPTX", "../presentation/design_report.pptx"),
               ("比选报告 comparison.md", "../comparison/comparison.md"), ("主创讨论纪要 discussion.md", "../workshop/discussion.md"),
               ("推荐方案说明 summary.md", f"../directions/{rec['id']}/summary.md"), ("无限画布使用提示", "help.html")])
    add("compare", 0, "使用提示", "无限画布操作说明", "help", id="c_help", badge="04 画布指南",
        body="● 拖拽卡片标题栏移动；滚轮缩放；在空白处拖动平移；右上角「全览」一键回到全图。\n● 左侧工具：便签（可编辑）、文字标签、画笔（自由手绘）、连线（依次点击两张卡片建立关联）。\n● 点击图片放大；点击视频卡片播放；布局与批注自动保存在浏览器，可导出 / 重置。\n● 顶部阶段标签可筛选：任务书 / 策略 / 讨论 / 方案 A / B / C / 比选与交付。")

    data = {
        "project": proj,
        "subtitle": f"{analysis['meta'].get('type_label', '')} ｜ {analysis['meta'].get('climate', '')}地区 ｜ 建筑概念方案设计全流程",
        "generated_at": now_iso(),
        "lanes": lanes,
        "cards": cards,
        "recommended": rec,
        "meta": {"analysis_time": analysis["meta"].get("generated_at", ""), "kb_version": "dynamic"},
    }
    return data


def build_canvas(project_dir: str | Path, progress=None, selftest: bool = False) -> dict:
    root = init_project(project_dir)
    data = build_canvas_data(root)
    out_dir = root / "canvas"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_text(out_dir / "data.js", "window.ARCH_CANVAS_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    tpl = TEMPLATE.read_text(encoding="utf-8")
    html = tpl.replace("{{PROJECT}}", data["project"])
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    # 帮助小页（file:// 下浏览器直接打开 md 可能乱码，这里给一个安静提示页）
    (out_dir / "help.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>无限画布使用提示</title><body style='font-family:Microsoft YaHei;background:#141b1a;color:#f4f0e8;padding:40px;line-height:1.9'>"
        "<h2>无限画布 · 使用提示</h2><p>拖拽卡片标题栏移动；滚轮缩放；空白处拖动平移；顶部标签筛选阶段；左侧工具可添加便签、文字、手绘与连线。</p>"
        "<p>布局自动保存在当前浏览器；可在顶部导出 / 重置。</p></body>", encoding="utf-8")
    manifest = {
        "generated_at": now_iso(),
        "file": "canvas/index.html",
        "data": "canvas/data.js",
        "lanes": len(data["lanes"]),
        "cards": len(data["cards"]),
    }
    if selftest:
        res = selftest_canvas(root)
        manifest["selftest"] = res
        if progress:
            progress(f"画布自检：{'通过' if res.get('ok') else '未通过'}（{res.get('detail', '')}）")
    write_json(out_dir / "manifest.json", manifest)
    set_phase(root, "canvas", "done", [str(out_dir / "index.html")], f"无限画布：{len(data['lanes'])} 条泳道，{len(data['cards'])} 张卡片")
    if progress:
        progress(f"无限画布已生成：{len(data['lanes'])} 条泳道，{len(data['cards'])} 张卡片")
    return manifest


def selftest_canvas(root: Path, timeout: int = 45) -> dict:
    """用无头浏览器打开 ?selftest=1，检查画布脚本是否正常完成初始化并输出自检标记。"""
    browser = find_browser()
    url = (root / "canvas" / "index.html").resolve().as_uri() + "?selftest=1"
    if not browser:
        return {"ok": False, "detail": "未找到 Chrome/Edge，跳过页面自检"}
    import tempfile
    prof = tempfile.mkdtemp(prefix="arch_cv_")
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
           f"--user-data-dir={prof}", "--window-size=1600,1000", "--virtual-time-budget=6000", "--dump-dom", url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=timeout)
        dom = proc.stdout or ""
        ok = "SELFTEST OK" in dom
        detail = ""
        if ok:
            import re
            m = re.search(r"SELFTEST OK[^<\"]*", dom)
            detail = m.group(0)[:120] if m else "SELFTEST OK"
        else:
            detail = "未检测到 SELFTEST OK 标记（可能脚本报错或超时）"
        return {"ok": ok, "detail": detail}
    except Exception as exc:
        return {"ok": False, "detail": f"自检执行失败：{exc}"}
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def canvas_command(args: argparse.Namespace) -> int:
    m = build_canvas(args.project_dir, progress=print, selftest=getattr(args, "selftest", False))
    print(f"画布：{m['file']} · {m['lanes']} 泳道 · {m['cards']} 卡片")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("project_dir", nargs="?", default=".")
    ap.add_argument("--selftest", action="store_true")
    raise SystemExit(canvas_command(ap.parse_args()))
