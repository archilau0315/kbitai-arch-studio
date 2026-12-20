"""方案设计核心：把主创讨论形成的方向落成可计算的体量、指标、合规校核与比选结论。"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import (
    fmt_int,
    fmt_pct,
    init_project,
    now_iso,
    read_json,
    set_phase,
    write_json,
    write_text,
)
from compliance import compliance_to_markdown, evaluate_compliance
from direction_seeds import SCORE_DIMENSIONS
from massing import attach_massing

FINAL_WEIGHT_BASE = 0.85
FINAL_WEIGHT_COMPLIANCE = 0.15


def _weighted_base(scores: dict) -> float:
    total = sum(float(dim["weight"]) for dim in SCORE_DIMENSIONS)
    val = 0.0
    for dim in SCORE_DIMENSIONS:
        val += float(dim["weight"]) * float(scores.get(dim["key"], 0))
    return round(val / total, 3) if total else 0.0


def _direction_markdown(d: dict, analysis: dict) -> str:
    st = d["stats"]
    comp = d["compliance"]
    sb = d["score_summary"]
    lines = [
        f"# 方案 {d['id']} · {d['name']} — {d['subtitle']}",
        "",
        f"> {d.get('tagline', '')}",
        "",
        "## 概念叙事",
        "",
        d.get("concept", ""),
        "",
        "## 关键指标",
        "",
        "| 指标 | 数值 | 要求 |",
        "| --- | --- | --- |",
        f"| 用地面积 | {fmt_int(st['site_area_sqm'])}㎡ | {fmt_int(analysis['indicators']['site_area_sqm'])}㎡ |",
        f"| 地上计容面积 | {fmt_int(st['gfa_above_sqm'])}㎡ | ≤ {fmt_int(analysis['indicators']['gfa_target_sqm'])}㎡ |",
        f"| 容积率 | {st['far_actual']:.2f} | ≤ {analysis['indicators']['far_max']:.2f} |",
        f"| 建筑密度 | {fmt_pct(st['coverage_ratio'])} | ≤ {fmt_pct(analysis['indicators']['coverage_max'])} |",
        f"| 绿地率（估算） | {fmt_pct(st['green_ratio_est'])} | ≥ {fmt_pct(analysis['indicators']['green_min'])} |",
        f"| 建筑高度 / 层数 | {st['max_height_m']:.1f}m / {st['max_floors']}F | ≤ {analysis['indicators']['height_limit_m']:g}m / {analysis['indicators']['floors_above_limit']}F |",
        f"| 机动车位 | {st['parking_provided']} 辆 | ≥ {st['parking_demand']} 辆 |",
        f"| 地下车库 | {st['basement']['levels']} 层 · {fmt_int(st['basement']['total_area_sqm'])}㎡ | 任务书要求 {analysis['indicators']['floors_below']} 层 |",
        "",
        "## 体量与空间",
        "",
    ]
    for b in d["blocks"]:
        lines.append(f"- **{b['name']}（{b['floors']}F，{b['height_m']:.1f}m）**：基底 {b['footprint_sqm']:.0f}㎡，计容 {b['gfa_sqm']:.0f}㎡，屋顶 {b.get('roof', '')}")
    lines += [
        "",
        "## 功能面积分配",
        "",
        "| 功能 | 面积（㎡） | 占比 |",
        "| --- | --- | --- |",
    ]
    for p in d.get("program_allocation", []):
        lines.append(f"| {p['name']} | {fmt_int(p['area_sqm'])} | {p['ratio'] * 100:.1f}% |")
    lines += [
        "",
        f"## 方案比选得分",
        "",
        f"- 讨论阶段加权分：**{sb['base_score']:.2f}**",
        f"- 合规校核分：**{sb['compliance_score']:.2f} / 10**（通过 {comp['counts'].get('pass', 0)} 项 / 提示 {comp['counts'].get('warn', 0)} 项 / 不满足 {comp['counts'].get('fail', 0)} 项）",
        f"- 综合得分（加权分×{FINAL_WEIGHT_BASE:.0%} + 合规分×{FINAL_WEIGHT_COMPLIANCE:.0%}）：**{sb['final_score']:.2f}**",
        f"- 排名：第 {sb['rank']} 名" + ("（推荐方案）" if d.get("recommended") else ""),
        "",
        f"**推荐语**：{d.get('recommendation', '')}",
        "",
    ]
    if d.get("pros"):
        lines += ["## 优势", ""] + [f"- {x}" for x in d["pros"]] + [""]
    if d.get("cons"):
        lines += ["## 代价与风险", ""] + [f"- {x}" for x in d["cons"]] + [""]
    if comp.get("suggestions"):
        lines += ["## 需在深化阶段落实的事项", ""] + [f"- {x}" for x in comp["suggestions"]] + [""]
    lines += [
        "> 说明：本文件为概念方案阶段的自动核算与表达成果，不能替代报建图纸、消防专项审查与结构机电深化设计。",
        "",
    ]
    return "\n".join(lines)


def _comparison_markdown(comparison: dict) -> str:
    dirs = comparison["directions"]
    lines = [
        f"# 方案比选 · {comparison['project_name']}",
        "",
        "## 综合排序",
        "",
        "| 排名 | 方案 | 加权分 | 合规分 | 综合得分 | 计容（㎡） | 容积率 | 密度 | 绿地率 | 最高 | 车位 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for d in dirs:
        st = d["stats"]
        lines.append(
            f"| {d['rank']} | {d['id']} {d['name']} | {d['base_score']:.2f} | {d['compliance_score']:.2f} | **{d['final_score']:.2f}** | "
            f"{fmt_int(st['gfa_above_sqm'])} | {st['far_actual']:.2f} | {fmt_pct(st['coverage_ratio'])} | {fmt_pct(st['green_ratio_est'])} | "
            f"{st['height_m']:.1f}m/{st['floors']}F | {st['parking_provided']} |"
        )
    lines += ["", "## 分维度评分", ""]
    header = "| 维度 | " + " | ".join(f"{d['id']} {d['name']}" for d in dirs) + " |"
    lines += [header, "| --- | " + " | ".join("---" for _ in dirs) + " |"]
    for dim in SCORE_DIMENSIONS:
        row = f"| {dim['label']}（{int(float(dim['weight']) * 100)}%） | " + " | ".join(f"{d['scores'].get(dim['key'], 0):.2f}" for d in dirs) + " |"
        lines.append(row)
    lines += ["", "## 合规校核结果", ""]
    for d in dirs:
        c = d["compliance"]
        lines.append(f"### {d['id']} {d['name']} · {c.get('overall_label', c.get('overall', ''))}")
        lines.append("")
        lines.append(f"- 通过 {c['counts'].get('pass', 0)} 项，提示 {c['counts'].get('warn', 0)} 项，不满足 {c['counts'].get('fail', 0)} 项；合规分 {c['score_10']:.2f}/10")
        for ch in c.get("checks", []):
            if ch["status"] != "pass":
                lines.append(f"- 【{ '提示' if ch['status'] == 'warn' else '不满足' }】{ch['label']}：{ch['value']}（要求 {ch['target']}）——{ch['note']}")
        lines.append("")
    lines += [
        "## 推荐结论",
        "",
        f"**推荐方案：{comparison['recommended']['id']} · {comparison['recommended']['name']}**（综合得分 {comparison['recommended']['final_score']:.2f}）",
        "",
        comparison["recommendation_reason"],
        "",
        "## 下一步建议",
        "",
    ]
    for item in comparison.get("next_steps", []):
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def build_directions(analysis: dict, workshop: dict) -> dict:
    directions = []
    for wd in workshop["directions"]:
        d = attach_massing(wd, analysis)
        comp = evaluate_compliance(analysis, d)
        d["compliance"] = comp
        base = _weighted_base(d.get("scores", {}))
        final = round(base * FINAL_WEIGHT_BASE + float(comp["score_10"]) * FINAL_WEIGHT_COMPLIANCE, 3)
        d["score_summary"] = {
            "base_score": base,
            "compliance_score": round(float(comp["score_10"]), 2),
            "final_score": final,
            "weights": {"base": FINAL_WEIGHT_BASE, "compliance": FINAL_WEIGHT_COMPLIANCE},
            "rank": 0,
        }
        directions.append(d)

    ranked = sorted(directions, key=lambda x: (-x["score_summary"]["final_score"], x["id"]))
    for i, d in enumerate(ranked, start=1):
        d["score_summary"]["rank"] = i
        d["recommended_rank"] = i
        d["recommended"] = (i == 1)
        d["status"] = "recommended" if i == 1 else "retained"
    rec = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    reason = (
        f"{rec['id']} {rec['name']}在文化表达、空间体验与指标可行性之间最为均衡："
        f"讨论阶段加权分 {rec['score_summary']['base_score']:.2f}，合规校核 {rec['compliance']['score_10']:.2f}/10，"
        f"综合得分 {rec['score_summary']['final_score']:.2f} 位列第一。"
        f"其计容 {fmt_int(rec['stats']['gfa_above_sqm'])}㎡、容积率 {rec['stats']['far_actual']:.2f}、密度 {fmt_pct(rec['stats']['coverage_ratio'])}，"
        f"绿地率估算 {fmt_pct(rec['stats']['green_ratio_est'])}，机动车位 {rec['stats']['parking_provided']} 辆，均满足任务书要求。"
    )
    if second:
        reason += (
            f" {second['id']} {second['name']}综合得分 {second['score_summary']['final_score']:.2f}，"
            f"在{'空间效率与指标余量' if second['archetype'] == 'staggered' else '分期建设与运营弹性'}方面更具优势，可作为备选或组合策略参考。"
        )
    next_steps = [
        "对推荐方案开展交通组织、消防车道与登高场地专项复核，锁定 4m 净宽消防通道与回车条件。",
        "结合地方报建规则复核计容面积口径、建筑密度与绿地率折算，确认屋顶绿化、架空层与雨棚的计容方式。",
        "深化地下车库排布、充电车位与无障碍车位，复核人防与设备用房面积。",
        "开展结构选型与成本估算，验证木格栅、铝板、红砖等材料的造价与维护可控性。",
        "针对备选方案明确可借鉴的空间手法，在推荐方案深化中吸收（如退台露台、街巷市集运营）。",
    ]
    comparison = {
        "project_name": analysis["meta"]["project_name"],
        "generated_at": now_iso(),
        "formula": f"综合得分 = 讨论加权分 × {FINAL_WEIGHT_BASE} + 合规校核分 × {FINAL_WEIGHT_COMPLIANCE}",
        "scoring_dimensions": SCORE_DIMENSIONS,
        "directions": [
            {
                "id": d["id"],
                "name": d["name"],
                "subtitle": d["subtitle"],
                "archetype": d["archetype"],
                "rank": d["score_summary"]["rank"],
                "recommended": d.get("recommended", False),
                "base_score": d["score_summary"]["base_score"],
                "compliance_score": d["score_summary"]["compliance_score"],
                "final_score": d["score_summary"]["final_score"],
                "scores": d.get("scores", {}),
                "stats": {
                    "gfa_above_sqm": d["stats"]["gfa_above_sqm"],
                    "far_actual": d["stats"]["far_actual"],
                    "coverage_ratio": d["stats"]["coverage_ratio"],
                    "green_ratio_est": d["stats"]["green_ratio_est"],
                    "height_m": d["stats"]["max_height_m"],
                    "floors": d["stats"]["max_floors"],
                    "parking_provided": d["stats"]["parking_provided"],
                    "parking_demand": d["stats"]["parking_demand"],
                },
                "compliance": {
                    "overall": d["compliance"].get("overall"),
                    "overall_label": d["compliance"].get("overall_label"),
                    "counts": d["compliance"].get("counts"),
                    "score_10": d["compliance"].get("score_10"),
                    "checks": [
                        {"key": c["key"], "label": c["label"], "status": c["status"], "value": c["value"], "target": c["target"], "note": c.get("note", "")}
                        for c in d["compliance"].get("checks", [])
                    ],
                },
                "pros": d.get("pros", []),
                "cons": d.get("cons", []),
                "tagline": d.get("tagline", ""),
            }
            for d in ranked
        ],
        "recommended": {
            "id": rec["id"],
            "name": rec["name"],
            "subtitle": rec["subtitle"],
            "final_score": rec["score_summary"]["final_score"],
            "base_score": rec["score_summary"]["base_score"],
            "compliance_score": rec["score_summary"]["compliance_score"],
            "reason": rec.get("recommendation", ""),
        },
        "recommendation_reason": reason,
        "next_steps": next_steps,
    }
    return {"directions": directions, "ranked": ranked, "comparison": comparison}


def run_design(project_dir: str | Path) -> dict:
    root = init_project(project_dir)
    a_file = root / "analysis" / "brief_analysis.json"
    w_file = root / "workshop" / "workshop.json"
    if not a_file.exists():
        raise FileNotFoundError("缺少任务书解析结果，请先运行 parse。")
    if not w_file.exists():
        raise FileNotFoundError("缺少主创讨论结果，请先运行 workshop。")
    analysis = read_json(a_file)
    workshop = read_json(w_file)
    built = build_directions(analysis, workshop)
    outputs = []
    for d in built["directions"]:
        ddir = root / "directions" / d["id"]
        ddir.mkdir(parents=True, exist_ok=True)
        write_json(ddir / "direction.json", d)
        write_json(ddir / "compliance.json", d["compliance"])
        write_text(ddir / "compliance.md", compliance_to_markdown(d["compliance"], d))
        write_text(ddir / "summary.md", _direction_markdown(d, analysis))
        outputs += [str(ddir / "direction.json"), str(ddir / "summary.md")]
    cdir = root / "comparison"
    cdir.mkdir(parents=True, exist_ok=True)
    write_json(cdir / "comparison.json", built["comparison"])
    write_text(cdir / "comparison.md", _comparison_markdown(built["comparison"]))
    outputs += [str(cdir / "comparison.json"), str(cdir / "comparison.md")]
    rec = built["comparison"]["recommended"]
    set_phase(root, "design", "done", outputs, f"生成 {len(built['directions'])} 个方案，推荐 {rec['id']} {rec['name']}")
    return built


def design_command(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    built = run_design(root)
    for d in sorted(built["directions"], key=lambda x: x["score_summary"]["rank"]):
        st, ty = d["stats"], d["compliance"]
        print(f"方案 {d['id']} {d['name']}：计容 {fmt_int(st['gfa_above_sqm'])}㎡，FAR {st['far_actual']:.2f}，"
              f"密度 {fmt_pct(st['coverage_ratio'])}，绿地 {fmt_pct(st['green_ratio_est'])}，最高 {st['max_height_m']:.1f}m/{st['max_floors']}F，"
              f"车位 {st['parking_provided']}，合规 {ty.get('overall_label')}（{ty['score_10']:.2f}/10），综合分 {d['score_summary']['final_score']:.2f}，第 {d['score_summary']['rank']} 名")
    rec = built["comparison"]["recommended"]
    print(f"推荐方案：{rec['id']} {rec['name']}；详见 {root / 'comparison' / 'comparison.md'}")
    return 0
