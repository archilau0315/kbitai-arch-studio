#!/usr/bin/env python
"""建筑概念方案设计技能统一命令行入口。

常用：
  arch.py doctor
  arch.py run <项目目录> --brief <任务书> --name "项目名称"
  arch.py kb list|search|show|add|update|delete|stats|export
"""
from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

SKILL_ROOT = SCRIPTS_DIR.parent

from brief_parser import parse_command, run_parse
from canvas import build_canvas, canvas_command
from common import fmt_int, fmt_pct, init_project, now_iso, read_json, set_phase, write_json
from design import design_command, run_design
from drawings import drawings_command, generate_all
from kb import ensure_kb, kb_command, kb_stats, load_kb
from presentation import build_presentation, present_command
from strategy import run_strategy, strategy_command
from video import film_command, generate_film
from workshop import run_workshop, workshop_command

COMMANDS = {}


def cmd(fn):
    COMMANDS[fn.__name__] = fn
    return fn


# ---------------------------------------------------------------------------
# 通用命令
# ---------------------------------------------------------------------------
@cmd
def doctor(args):
    print("建筑概念方案设计技能 · 环境检查")
    print(f"  Python      : {sys.version.split()[0]}  ({sys.executable})")
    print(f"  系统        : {platform.system()} {platform.release()}")
    ok = True
    try:
        import PIL
        print(f"  Pillow      : {PIL.__version__}  ✓（视频/裁剪/缩略图）")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"  Pillow      : 缺失 ✗（{exc}）")
    try:
        import yaml  # noqa: F401
        print("  PyYAML      : 可用 ✓（可选）")
    except Exception:
        print("  PyYAML      : 未安装（可选）")
    from render import find_browser, find_ffmpeg
    br = find_browser()
    print(f"  浏览器渲染  : {br or '未找到 Chrome / Edge ✗（图纸与效果图无法出 PNG）'}")
    if not br:
        ok = False
    ff = find_ffmpeg()
    print(f"  ffmpeg      : {ff or '未找到（视频将降级为 GIF + HTML）'}")
    for name in ("report_template.html", "canvas_template.html"):
        p = SKILL_ROOT / "templates" / name
        print(f"  模板 {name:<26}: {'✓' if p.exists() else '缺失 ✗'}")
        ok = ok and p.exists()
    try:
        ensure_kb()
        st = kb_stats(load_kb())
        print(f"  知识库      : {st['total']} 条（{SKILL_ROOT / 'knowledge' / 'kb.json'}）")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"  知识库      : 异常 ✗ {exc}")
    for f in ("msyh.ttc", "msyhbd.ttc"):
        print(f"  中文字体    : {f} {'✓' if (Path(r'C:\Windows\Fonts') / f).exists() else '未找到（视频中文可能受影响）'}")
    print("环境检查：" + ("通过 ✓" if ok else "存在缺失项，请查看上面的提示"))
    return 0 if ok else 1


@cmd
def init(args):
    root = init_project(args.project_dir)
    ensure_kb()
    print(f"已初始化项目目录：{root}")
    print(f"目录结构：analysis / strategy / workshop / directions / comparison / presentation / canvas / diagrams")
    print(f"知识库：{SKILL_ROOT / 'knowledge' / 'kb.json'}（{kb_stats(load_kb())['total']} 条）")
    return 0


# ---------------------------------------------------------------------------
# 全流程
# ---------------------------------------------------------------------------
@cmd
def run(args):
    root = init_project(args.project_dir)
    ensure_kb()
    print(f"=== 建筑概念方案设计全流程：{root} ===")
    if args.brief or getattr(args, "force_parse", False) or not (root / "analysis" / "brief_analysis.json").exists():
        a = run_parse(root, brief=args.brief, name=args.name or "")
        print(f"[1/8] 任务书解析完成：{a['meta']['project_name']} ｜ 计容 ≤ {fmt_int(a['indicators']['gfa_target_sqm'])}㎡ ｜ 未决问题 {len(a.get('open_questions', []))} 项")
    else:
        print("[1/8] 已有任务书解析结果，跳过（如需重跑请加 --brief）")
    s = run_strategy(root)
    print(f"[2/8] 设计策略完成：{len(s.get('pillars', []))} 大策略支柱 ｜ 引用知识 {len(s.get('knowledge_used', []))} 条")
    w = run_workshop(root, rounds=args.rounds, directions=args.directions)
    print(f"[3/8] 主创讨论完成：{len(w['rounds'])} 轮 ｜ {len(w['directions'])} 个方向")
    built = run_design(root)
    rec = built["comparison"]["recommended"]
    print(f"[4/8] 方案生成与校核完成：推荐 {rec['id']} {rec['name']}（综合 {rec['final_score']:.2f}）")
    if not args.skip_draw:
        def dprog(*a):
            if len(a) == 4:
                done, total, name, err = a
                print(f"      渲染 {done}/{total} {name}" + (f"：{err}" if err else ""))
            elif a:
                print(f"      {a[0]}")
        out = generate_all(root, kinds=("sheets", "axo", "perspectives"), render=True, workers=args.workers, progress=dprog)
        print(f"[5/8] 图纸与效果图完成：{sum(len(m['sheets']) for m in out.values())} 张图纸，{sum(len(m['renderings']) for m in out.values())} 张效果图")
    else:
        print("[5/8] 已跳过图纸生成（--skip-draw）")
    if not args.skip_film:
        films = generate_film(root, progress=print)
        print(f"[6/8] 演示视频完成：{len(films)} 个方案 ｜ " + "，".join(f"{k} {v['duration']:.0f}s/{v['format']}" for k, v in films.items()))
    else:
        print("[6/8] 已跳过视频生成（--skip-film）")
    pres = build_presentation(root, workers=args.workers, progress=print)
    print(f"[7/8] 汇报文件完成：PPTX {pres['pptx'].get('slides', 0)} 页（{'校验通过' if pres['pptx'].get('ok') else '校验失败'}） + HTML 成果页")
    can = build_canvas(root, progress=print, selftest=True)
    print(f"[8/8] 无限画布完成：{can['lanes']} 泳道 ｜ {can['cards']} 张卡片 ｜ 自检 {'通过' if can.get('selftest', {}).get('ok') else '请看提示'}")
    rc = check_command(argparse.Namespace(project_dir=str(root)))
    return rc


# ---------------------------------------------------------------------------
# 检查交付完整性
# ---------------------------------------------------------------------------
def _exists(p: Path, min_size: int = 1) -> bool:
    return p.exists() and p.stat().st_size >= min_size


@cmd
def check(args):
    return check_command(args)


def check_command(args) -> int:
    root = Path(args.project_dir).resolve()
    rows: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = ""):
        rows.append((name, bool(ok), detail))

    add("任务书解析", _exists(root / "analysis" / "brief_analysis.json"), "analysis/brief_analysis.json")
    add("场地分析图", _exists(root / "analysis" / "diagrams" / "site_analysis.png", 5000), "site_analysis.png")
    add("设计策略", _exists(root / "strategy" / "strategy.json"), "strategy/strategy.json")
    add("策略框架图", _exists(root / "strategy" / "diagrams" / "strategy_framework.png", 5000), "strategy_framework.png")
    add("主创讨论", _exists(root / "workshop" / "workshop.json"), "workshop/workshop.json")
    add("方案比选", _exists(root / "comparison" / "comparison.json") and _exists(root / "comparison" / "comparison_chart.png", 5000), "comparison/")
    dirs = []
    for f in sorted((root / "directions").glob("*/direction.json")):
        dirs.append((f.parent.name, read_json(f), f.parent))
    add("方案数量（2~3 个）", 2 <= len(dirs) <= 3, f"当前 {len(dirs)} 个")
    total_sheets = total_render = ok_sheets = ok_render = total_film = ok_film = 0
    for did, d, base in dirs:
        add(f"方案 {did} 指标与合规", _exists(base / "direction.json") and _exists(base / "compliance.json"), f"{d.get('name', '')} ｜ 合规 {d.get('compliance', {}).get('overall_label', '')}")
        add(f"方案 {did} 生成逻辑图", _exists(base / "diagrams" / "concept_generation.png", 5000), "concept_generation.png")
        man = read_json(base / "manifest.json") if (base / "manifest.json").exists() else {"sheets": [], "renderings": []}
        for s in man.get("sheets", []):
            total_sheets += 1
            ok_sheets += int(_exists(base / s["file_png"], 5000) and _exists(base / s["file_svg"], 1000))
        for r in man.get("renderings", []):
            total_render += 1
            ok_render += int(_exists(base / r["file_png"], 5000) and _exists(base / r["file_svg"], 1000))
        fp = base / "film" / "film.json"
        if fp.exists():
            total_film += 1
            fm = read_json(fp)
            actual = base / "film" / ("design_film.mp4" if fm.get("format") == "mp4" else "design_film.gif")
            ok_film += int(_exists(actual, 10000) and _exists(base / "film" / "film.html", 100))
        elif not getattr(args, "quiet", False):
            print(f"  （提示：方案 {did} 尚未生成演示视频）")
    add("A3 图纸（总平/平面/立面/剖面）", total_sheets > 0 and ok_sheets == total_sheets, f"{ok_sheets}/{total_sheets} 张")
    add("效果图（鸟瞰+人视）", total_render > 0 and ok_render == total_render, f"{ok_render}/{total_render} 张")
    add("设计演示视频", total_film == len(dirs) and ok_film == total_film, f"{ok_film}/{len(dirs)} 个")
    pptx = root / "presentation" / "design_report.pptx"
    if pptx.exists():
        from pptx_native import validate_pptx
        vr = validate_pptx(pptx)
        add("标准化汇报 PPTX", vr["ok"] and vr["slides"] >= 10, f"{vr['slides']} 页，{vr['media']} 媒体，{round(pptx.stat().st_size / 1024 / 1024, 2)}MB，校验{'通过' if vr['ok'] else '失败'}")
    else:
        add("标准化汇报 PPTX", False, "缺失")
    add("HTML 成果展示页", _exists(root / "presentation" / "report.html", 5000) and _exists(root / "presentation" / "assets", 1), "presentation/report.html")
    can_ok = _exists(root / "canvas" / "index.html", 5000) and _exists(root / "canvas" / "data.js", 1000)
    cm = read_json(root / "canvas" / "manifest.json") if (root / "canvas" / "manifest.json").exists() else {}
    can_detail = f"{cm.get('lanes', '?')} 泳道，{cm.get('cards', '?')} 卡片" + ("；自检通过" if cm.get("selftest", {}).get("ok") else "")
    add("无限画布 UI", can_ok, can_detail)
    print(f"交付完整性检查：{root}")
    width = max(len(r[0]) for r in rows) + 2
    for name, ok, detail in rows:
        print(f"  [{'✓' if ok else '✗'}] {name:<{width}} {detail}")
    bad = [r for r in rows if not r[1]]
    print(f"结果：{'全部通过 ✓' if not bad else f'{len(bad)} 项待补齐'}")
    set_phase(root, "check", "done" if not bad else "warn", [], f"{len(rows) - len(bad)}/{len(rows)} 项通过")
    return 0 if not bad else 1


# ---------------------------------------------------------------------------
# 参数解析
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="arch.py", description="建筑概念方案设计技能 · 全流程命令行")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("doctor", help="检查运行环境与依赖")
    p.set_defaults(func=doctor)

    p = sub.add_parser("init", help="初始化项目目录与知识库")
    p.add_argument("project_dir")
    p.set_defaults(func=init)

    p = sub.add_parser("parse", help="读取并解析设计任务书")
    p.add_argument("project_dir")
    p.add_argument("--brief", default="", help="任务书路径（md/txt/json/docx/pdf）")
    p.add_argument("--name", default="", help="覆盖项目名称")
    p.set_defaults(func=parse_command)

    p = sub.add_parser("strategy", help="生成设计策略框架")
    p.add_argument("project_dir")
    p.add_argument("--kb", default="", help="自定义知识库路径")
    p.set_defaults(func=strategy_command)

    p = sub.add_parser("workshop", help="模拟主创多轮讨论并形成 2~3 个方向")
    p.add_argument("project_dir")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--directions", type=int, default=3, choices=[2, 3])
    p.set_defaults(func=workshop_command)

    p = sub.add_parser("design", help="方案体量、指标核算、合规校核与比选")
    p.add_argument("project_dir")
    p.set_defaults(func=design_command)

    p = sub.add_parser("draw", help="批量生成图纸与效果图（SVG → PNG）")
    p.add_argument("project_dir")
    p.add_argument("--directions", default="", help="仅生成指定方案，如 A,B")
    p.add_argument("--kinds", default="", help="sheets,axo,perspectives 的子集")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--no-render", action="store_true", help="只生成 SVG，不启动浏览器渲染")
    p.set_defaults(func=drawings_command)

    p = sub.add_parser("film", help="生成方案设计演示视频")
    p.add_argument("project_dir")
    p.add_argument("--directions", default="", help="仅生成指定方案，如 A,B")
    p.set_defaults(func=film_command)

    p = sub.add_parser("present", help="生成标准化汇报 PPTX 与 HTML 成果页")
    p.add_argument("project_dir")
    p.add_argument("--workers", type=int, default=2)
    p.set_defaults(func=present_command)

    p = sub.add_parser("canvas", help="生成无限画布 UI")
    p.add_argument("project_dir")
    p.add_argument("--selftest", action="store_true", help="用无头浏览器执行页面自检")
    p.set_defaults(func=canvas_command)

    p = sub.add_parser("check", help="检查交付物完整性")
    p.add_argument("project_dir")
    p.set_defaults(func=check_command)

    p = sub.add_parser("run", help="一键跑完全流程")
    p.add_argument("project_dir")
    p.add_argument("--brief", default="", help="任务书路径")
    p.add_argument("--name", default="", help="项目名称")
    p.add_argument("--directions", type=int, default=3, choices=[2, 3])
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--skip-draw", action="store_true")
    p.add_argument("--skip-film", action="store_true")
    p.set_defaults(func=run)

    # kb 子命令
    p = sub.add_parser("kb", help="动态知识库：list/search/show/add/update/delete/stats/export")
    ksub = p.add_subparsers(dest="kb_action", required=True)
    kp = ksub.add_parser("list", help="列出知识条目")
    kp.add_argument("--kb", default="")
    kp.add_argument("--category", default="")
    kp.add_argument("--status", default="")
    kp.add_argument("--limit", type=int, default=80)
    kp = ksub.add_parser("search", help="检索知识")
    kp.add_argument("query", nargs="?", default="")
    kp.add_argument("--kb", default="")
    kp.add_argument("--category", default="")
    kp.add_argument("--project-type", dest="project_type", default="")
    kp.add_argument("--limit", type=int, default=10)
    kp = ksub.add_parser("show", help="查看单条知识")
    kp.add_argument("id")
    kp.add_argument("--kb", default="")
    kp = ksub.add_parser("add", help="新增知识")
    kp.add_argument("--kb", default="")
    kp.add_argument("--category", required=True, help="regulation/principle/typology/case/material/climate/precedent/lesson")
    kp.add_argument("--title", required=True)
    kp.add_argument("--summary", required=True)
    kp.add_argument("--content", action="append", default=[])
    kp.add_argument("--tags", default="")
    kp.add_argument("--project-types", dest="project_types", default="")
    kp.add_argument("--subcategory", default="")
    kp.add_argument("--applicability", default="")
    kp.add_argument("--source", default="")
    kp.add_argument("--source-type", dest="source_type", default="")
    kp.add_argument("--status", default="draft")
    kp.add_argument("--confidence", default="medium")
    kp.add_argument("--id", default="")
    kp = ksub.add_parser("update", help="修改知识")
    kp.add_argument("id")
    kp.add_argument("--kb", default="")
    kp.add_argument("--category", default=None)
    kp.add_argument("--title", default=None)
    kp.add_argument("--summary", default=None)
    kp.add_argument("--content", action="append", default=None)
    kp.add_argument("--tags", default=None)
    kp.add_argument("--project-types", dest="project_types", default=None)
    kp.add_argument("--subcategory", default=None)
    kp.add_argument("--applicability", default=None)
    kp.add_argument("--source", default=None)
    kp.add_argument("--source-type", dest="source_type", default=None)
    kp.add_argument("--status", default=None)
    kp.add_argument("--confidence", default=None)
    kp = ksub.add_parser("delete", help="删除知识")
    kp.add_argument("id")
    kp.add_argument("--kb", default="")
    kp.add_argument("--yes", action="store_true")
    kp = ksub.add_parser("stats", help="知识库统计")
    kp.add_argument("--kb", default="")
    kp = ksub.add_parser("export", help="导出 Markdown")
    kp.add_argument("--kb", default="")
    kp.add_argument("--out", default="")
    p.set_defaults(func=kb_command)
    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "kb":
        ensure_kb(Path(args.kb) if getattr(args, "kb", "") else None)
    else:
        ensure_kb()
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print(f"执行失败：{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
