"""设计任务书解析：读 md/txt/docx/json，抽取指标、功能、场地与目标，计算与校验并列出待确认问题。

职责分工：brief_reader 负责读文件，brief_extract 负责抽取原值与文字段落，
brief_derive 负责指标推演，本模块负责编排、输出 Markdown 与命令行入口。
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import (
    fmt_int,
    fmt_num,
    fmt_pct,
    init_project,
    now_iso,
    set_phase,
    write_json,
    write_text,
)
from programs import type_label

from brief_derive import GROUND_H, PARAPET_H, UPPER_H, derive_metrics, normalize_program
from brief_extract import (
    _clean_line,
    collect_sections,
    detect_type,
    extract_raw_indicators,
    parse_program,
    parse_project_name,
    parse_site_context,
)
from brief_reader import extract_brief_text


def parse_brief(text: str, input_file: str = "", input_format: str = "", name_override: str = "") -> dict:
    """把任务书正文解析成结构化分析结果（指标、功能、场地、假设与待确认问题）。"""
    raw_lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [_clean_line(ln) for ln in raw_lines if ln.strip()]
    full_text = "\n".join(lines)

    assumptions: list[str] = []
    sources: dict[str, str] = {}
    derived: list[str] = []
    conflicts: list[str] = []

    project_name = parse_project_name(raw_lines, full_text, name_override, assumptions)
    raw = extract_raw_indicators(lines, sources, derived, assumptions)
    best_type, profile = detect_type(project_name, full_text)
    goals, site_notes, program_lines = collect_sections(raw_lines, best_type, lines, assumptions)
    ctx = parse_site_context(site_notes, full_text, assumptions)
    context_en = ctx["context_en"]
    waterfront = ctx["waterfront"]
    has_water = ctx["has_water"]
    climate = ctx["climate"]
    location = ctx["location"]
    raw_program, underground_program = parse_program(program_lines)

    metrics = derive_metrics(raw, profile, assumptions, derived, conflicts)
    site_area = metrics["site_area"]
    site_w = metrics["site_w"]
    site_d = metrics["site_d"]
    gfa_target = metrics["gfa_target"]
    far_max = metrics["far_max"]
    coverage_max = metrics["coverage_max"]
    green_min = metrics["green_min"]
    height_limit = metrics["height_limit"]
    floors_above = metrics["floors_above"]
    floors_below = metrics["floors_below"]
    setbacks = metrics["setbacks"]
    ratio = metrics["ratio"]
    explicit = metrics["explicit"]
    demand = metrics["demand"]
    parking_basis = metrics["parking_basis"]
    underground_gfa = metrics["underground_gfa"]

    program, underground_program = normalize_program(
        raw_program, underground_program, gfa_target, demand, profile, assumptions
    )

    if raw["coverage_max"] is not None and raw["green_min"] is not None:
        if raw["coverage_max"] + raw["green_min"] > 0.95:
            conflicts.append("建筑密度上限与绿地率下限之和已接近或超过 100%，道路与广场空间严重不足，需复核指标。")

    open_questions = [
        "请提供正式用地红线图（含坐标、周边道路红线与河道蓝线）及场地现状竖向、市政管线资料，便于总图精确落位。",
        "请确认项目所在地现行规划技术规定：退线、日照、停车配建、绿地率折算、屋顶绿化与地下空间计容口径。",
        "地下车库、人防与设备用房面积目前按经验估算，需按当地人防与配建标准复核。",
        "概念阶段的指标与规范校核用于方向判断，正式报规前须由有资质设计单位完成日照、消防、交通等专项复核。",
    ]
    if assumptions:
        open_questions.insert(0, "任务书存在未明确项，已按下述假设推进，请确认：" + "；".join(assumptions[:4]))

    type_cn = type_label(best_type)
    analysis = {
        "meta": {
            "project_name": project_name,
            "type_key": best_type,
            "type_label": type_cn,
            "profile": profile["key"],
            "profile_label": profile["label"],
            "location": location,
            "climate": climate,
            "parsed_at": now_iso(),
            "input_file": str(input_file),
            "input_format": input_format,
            "floor_height_concept": {"ground": GROUND_H, "upper": UPPER_H, "parapet": PARAPET_H},
        },
        "site": {
            "area_sqm": round(site_area, 1),
            "width_m": round(site_w, 2),
            "depth_m": round(site_d, 2),
            "orientation": "北",
            "context": context_en,
            "waterfront": waterfront,
            "has_water": has_water,
            "site_notes": site_notes,
        },
        "indicators": {
            "site_area_sqm": round(site_area, 1),
            "site_width_m": round(site_w, 2),
            "site_depth_m": round(site_d, 2),
            "far_max": round(far_max, 3),
            "far_target": round(gfa_target / site_area, 3),
            "gfa_above_sqm": round(gfa_target, 1),
            "gfa_target_sqm": round(gfa_target, 1),
            "gfa_total_sqm": round(gfa_target + (underground_gfa or 0), 1) if underground_gfa else None,
            "underground_gfa_sqm": round(underground_gfa, 1) if underground_gfa else None,
            "coverage_max": round(coverage_max, 4),
            "green_min": round(green_min, 4),
            "height_limit_m": round(float(height_limit), 2),
            "floors_above_limit": int(floors_above),
            "floors_below": int(floors_below),
            "setbacks_m": setbacks,
            "parking_ratio_per_100sqm": round(float(ratio), 3),
            "parking_explicit": explicit,
            "parking_stalls_demand": int(demand),
            "parking_basis": parking_basis,
        },
        "program": program,
        "underground_program": underground_program,
        "goals": goals[:8],
        "site_notes": site_notes,
        "assumptions": assumptions,
        "open_questions": open_questions,
        "conflicts": conflicts,
        "derived": sorted(set(derived)),
        "sources": sources,
    }
    return analysis


# ---------------------------------------------------------------------------
# Markdown 输出
# ---------------------------------------------------------------------------
def analysis_to_markdown(a: dict) -> str:
    meta = a["meta"]
    ind = a["indicators"]
    site = a["site"]
    lines = [
        f"# 任务书解析 · {meta['project_name']}",
        "",
        f"- 项目类型：{meta['type_label']}（{meta['profile_label']}）",
        f"- 项目地点：{meta.get('location') or '待确认'}",
        f"- 气候区：{meta.get('climate') or '待确认'}",
        f"- 解析时间：{meta['parsed_at']}",
        f"- 输入文件：{meta.get('input_file') or '（未记录）'}",
        "",
        "## 一、核心指标",
        "",
        "| 指标 | 数值 | 说明 |",
        "|---|---:|---|",
        f"| 用地面积 | {fmt_int(ind['site_area_sqm'])} ㎡ | 约 {ind['site_width_m']:.0f} m × {ind['site_depth_m']:.0f} m（东西×南北） |",
        f"| 容积率上限 | {ind['far_max']:.2f} | 方案目标容积率 {ind['far_target']:.2f} |",
        f"| 计容建筑面积 | {fmt_int(ind['gfa_above_sqm'])} ㎡ | 地上计容控制目标 |",
        f"| 建筑密度上限 | {fmt_pct(ind['coverage_max'])} | 基底投影 / 用地面积 |",
        f"| 绿地率下限 | {fmt_pct(ind['green_min'])} | 地面绿地估算控制 |",
        f"| 建筑限高 | {ind['height_limit_m']:g} m | 概念层高：首层 4.5m、标准层 4.2m、女儿墙 0.9m |",
        f"| 层数 | 地上 ≤{ind['floors_above_limit']} 层 / 地下 {ind['floors_below']} 层 | 按限高与任务书取严 |",
        f"| 建筑退线 | 北 {ind['setbacks_m']['north']:g}m / 南 {ind['setbacks_m']['south']:g}m / 东 {ind['setbacks_m']['east']:g}m / 西 {ind['setbacks_m']['west']:g}m | 退用地红线 |",
        f"| 机动车位 | ≥ {fmt_int(ind['parking_stalls_demand'])} 辆 | {ind['parking_basis']} |",
        "",
        "## 二、功能构成（地上计容）",
        "",
        "| 功能 | 角色 | 计容面积（㎡） | 占比 |",
        "|---|---|---:|---:|",
    ]
    for p in a["program"]:
        lines.append(f"| {p['name']} | {p['role_label']} | {fmt_num(p['area_sqm'], 0)} | {fmt_pct(p['ratio'])} |")
    total = sum(p["area_sqm"] for p in a["program"])
    lines.append(f"| **合计** |  | **{fmt_num(total, 0)}** | **100.0%** |")
    lines += ["", "地下/配套功能：" + "；".join(f"{p['name']}（约 {fmt_int(p.get('area_sqm'))}㎡）" for p in a.get("underground_program", [])), ""]
    lines += ["## 三、场地条件与周边", ""]
    ctx = site.get("context", {})
    if ctx:
        label = {"north": "北侧", "south": "南侧", "east": "东侧", "west": "西侧"}
        lines += [f"- {label[k]}：{v}" for k, v in ctx.items()]
    if site.get("has_water"):
        wf = {"north": "北", "south": "南", "east": "东", "west": "西"}.get(site.get("waterfront"), "西")
        lines.append(f"- 景观资源：场地{wf}侧临水，具备滨水景观界面。")
    if not a.get("site_notes"):
        lines.append("- 任务书未提供更多场地描述。")
    for note in a.get("site_notes", []):
        lines.append(f"- {note}")
    lines += ["", "## 四、设计目标", ""]
    for g in a["goals"]:
        lines.append(f"- {g}")
    lines += ["", "## 五、待确认问题", ""]
    for q in a.get("open_questions", []):
        lines.append(f"- {q}")
    if a.get("conflicts"):
        lines += ["", "## 六、指标冲突提示", ""]
        for c in a["conflicts"]:
            lines.append(f"- ⚠ {c}")
    if a.get("assumptions"):
        lines += ["", "## 七、暂定假设", ""]
        for s in a["assumptions"]:
            lines.append(f"- {s}")
    return "\n".join(lines) + "\n"


def open_questions_markdown(a: dict) -> str:
    lines = [f"# 待确认清单 · {a['meta']['project_name']}", ""]
    for i, q in enumerate(a.get("open_questions", []), 1):
        lines.append(f"{i}. {q}")
    lines.append("")
    if a.get("conflicts"):
        lines += ["## 指标冲突", ""]
        for c in a["conflicts"]:
            lines.append(f"- {c}")
        lines.append("")
    return "\n".join(lines)


def run_parse(project_dir: str | Path, brief: str | Path | None = None, name: str = "") -> dict:
    root = init_project(project_dir)
    brief_path = Path(brief) if brief else None
    if brief_path is None:
        for cand in ("brief.md", "brief.txt", "brief.docx", "brief.json", "brief.pdf"):
            p = root / cand
            if p.exists():
                brief_path = p
                break
    if brief_path is None or not brief_path.exists():
        raise FileNotFoundError(f"在 {root} 中找不到任务书（brief.md/txt/docx/json），请用 --brief 指定。")
    text, fmt = extract_brief_text(brief_path)
    analysis = parse_brief(text, input_file=str(brief_path), input_format=fmt, name_override=name)
    analysis["meta"]["project_dir"] = str(root)
    out_json = root / "analysis" / "brief_analysis.json"
    out_md = root / "analysis" / "brief_analysis.md"
    out_q = root / "analysis" / "open_questions.md"
    write_json(out_json, analysis)
    write_text(out_md, analysis_to_markdown(analysis))
    write_text(out_q, open_questions_markdown(analysis))
    set_phase(root, "parse", "done", [str(out_json), str(out_md), str(out_q)], "任务书解析完成")
    return analysis


def parse_command(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    analysis = run_parse(root, brief=args.brief, name=args.name or "")
    ind = analysis["indicators"]
    print(f"已解析任务书：{analysis['meta']['project_name']}（{analysis['meta']['type_label']}）")
    print(f"  用地 {fmt_int(ind['site_area_sqm'])}㎡｜容积率≤{ind['far_max']:.2f}｜计容 {fmt_int(ind['gfa_above_sqm'])}㎡｜限高 {ind['height_limit_m']:g}m｜密度≤{fmt_pct(ind['coverage_max'])}｜绿地≥{fmt_pct(ind['green_min'])}｜车位≥{ind['parking_stalls_demand']}")
    print(f"  识别功能 {len(analysis['program'])} 项；暂定假设 {len(analysis['assumptions'])} 条；待确认 {len(analysis['open_questions'])} 条")
    if analysis.get("conflicts"):
        print("  指标冲突：")
        for c in analysis["conflicts"]:
            print(f"    - {c}")
    print(f"  详见：{root / 'analysis' / 'brief_analysis.md'}")
    return 0
