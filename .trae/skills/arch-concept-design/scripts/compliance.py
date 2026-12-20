"""概念方案指标与规范校核：容积率、密度、绿地率、限高、退线、停车、消防与采光提示。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from common import fmt_int, fmt_num, fmt_pct
from massing import block_height, max_floors_for_height

STATUS_CN = {"pass": "通过", "warn": "提示", "fail": "不满足"}


def _chk(key: str, label: str, status: str, value: str, target: str, note: str, kb_refs: list[str] | None = None) -> dict:
    return {
        "key": key,
        "label": label,
        "status": status,
        "value": value,
        "target": target,
        "note": note,
        "kb_refs": kb_refs or [],
    }


def evaluate_compliance(analysis: dict, direction: dict) -> dict:
    ind = analysis["indicators"]
    site = analysis["site"]
    st = direction["stats"]
    blocks = direction["blocks"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    checks: list[dict] = []

    # 1. 计容面积 / 容积率
    target_gfa = float(ind["gfa_target_sqm"])
    actual_gfa = float(st["gfa_above_sqm"])
    dev = (actual_gfa - target_gfa) / target_gfa if target_gfa else 0
    if actual_gfa > target_gfa * 1.003:
        checks.append(_chk("far", "计容面积与容积率", "fail", f"{fmt_int(actual_gfa)}㎡ / FAR {st['far_actual']:.2f}",
                            f"≤ {fmt_int(target_gfa)}㎡ / FAR {ind['far_max']:.2f}",
                            f"超出计容上限 {abs(dev) * 100:.1f}%，需缩减体量。", ["REG-001"]))
    elif dev < -0.06:
        checks.append(_chk("far", "计容面积与容积率", "warn", f"{fmt_int(actual_gfa)}㎡ / FAR {st['far_actual']:.2f}",
                            f"≤ {fmt_int(target_gfa)}㎡ / FAR {ind['far_max']:.2f}",
                            f"仅用足计容指标的 {1 + dev:.0%}，强度偏低，需确认是否放宽限高/密度或调整体量。", ["REG-001"]))
    else:
        checks.append(_chk("far", "计容面积与容积率", "pass", f"{fmt_int(actual_gfa)}㎡ / FAR {st['far_actual']:.2f}",
                            f"≤ {fmt_int(target_gfa)}㎡ / FAR {ind['far_max']:.2f}",
                            f"计容指标用足 {1 + dev:.1%}，未超上限，留有余量。", ["REG-001"]))

    # 2. 建筑密度
    cov, cov_max = float(st["coverage_ratio"]), float(ind["coverage_max"])
    if cov > cov_max + 0.005:
        checks.append(_chk("coverage", "建筑密度", "fail", fmt_pct(cov), f"≤ {fmt_pct(cov_max)}",
                            "基底投影超过上限，需减少占地或缩小体量。", ["REG-001"]))
    elif cov > cov_max * 0.98:
        checks.append(_chk("coverage", "建筑密度", "warn", fmt_pct(cov), f"≤ {fmt_pct(cov_max)}",
                            "密度接近上限，后续增加连廊/雨棚/配套时需防止超限（是否计入按地方规则）。", ["REG-001"]))
    else:
        checks.append(_chk("coverage", "建筑密度", "pass", fmt_pct(cov), f"≤ {fmt_pct(cov_max)}",
                            f"密度满足要求，剩余可渗透地表约 {fmt_pct(st['open_space_ratio'])}。", ["REG-001"]))

    # 3. 绿地率
    green, green_min = float(st["green_ratio_est"]), float(ind["green_min"])
    if green < green_min - 0.002:
        checks.append(_chk("green", "绿地率（地面估算）", "fail", fmt_pct(green), f"≥ {fmt_pct(green_min)}",
                            "地面绿化估算不足；需压缩硬质广场或调整体量，屋顶绿化不得直接抵算。", ["REG-001", "MAT-006"]))
    elif green < green_min + 0.015:
        checks.append(_chk("green", "绿地率（地面估算）", "warn", fmt_pct(green), f"≥ {fmt_pct(green_min)}",
                            "绿地率仅略高于下限，深化阶段需锁定乔木种植与草坪边界，防止被铺装侵占。", ["REG-001", "MAT-006"]))
    else:
        checks.append(_chk("green", "绿地率（地面估算）", "pass", fmt_pct(green), f"≥ {fmt_pct(green_min)}",
                            "按地面绿化估算达标，不含屋顶绿化；最终以景观专项与地方折算规则为准。", ["REG-001", "MAT-006"]))

    # 4. 建筑高度与层数
    h_limit = float(ind["height_limit_m"])
    max_h = float(st["max_height_m"])
    if max_h > h_limit + 0.01:
        checks.append(_chk("height", "建筑限高", "fail", f"{max_h:.1f}m", f"≤ {h_limit:g}m",
                            "建筑高度超过限高，需减少层数或降低层高。", ["REG-002"]))
    elif max_h > h_limit - 1.2:
        checks.append(_chk("height", "建筑限高", "warn", f"{max_h:.1f}m", f"≤ {h_limit:g}m",
                            "高度接近上限，女儿墙、屋面设备、构架须内藏，方案深化不得再加高。", ["REG-002"]))
    else:
        checks.append(_chk("height", "建筑限高", "pass", f"{max_h:.1f}m", f"≤ {h_limit:g}m",
                            "按首层 4.5m + 标准层 4.2m + 女儿墙 0.9m 计算，满足限高。", ["REG-002"]))
    if st["max_floors"] > int(ind["floors_above_limit"]):
        checks.append(_chk("floors", "地上层数", "fail", f"{st['max_floors']} 层", f"≤ {ind['floors_above_limit']} 层",
                            "层数超过任务书上限。", ["REG-002"]))
    else:
        checks.append(_chk("floors", "地上层数", "pass", f"{st['max_floors']} 层", f"≤ {ind['floors_above_limit']} 层",
                            f"限高对应最多约 {max_floors_for_height(h_limit)} 层，方案层数合规。", ["REG-002"]))

    # 5. 退线
    sb = ind["setbacks_m"]
    min_west = min(b["x"] for b in blocks)
    min_south = min(b["y"] for b in blocks)
    min_east = W - max(b["x"] + b["w"] for b in blocks)
    min_north = H - max(b["y"] + b["d"] for b in blocks)
    actual_sb = {"north": min_north, "south": min_south, "east": min_east, "west": min_west}
    sb_ok = all(actual_sb[k] >= float(sb[k]) - 0.05 for k in ("north", "south", "east", "west"))
    checks.append(_chk(
        "setbacks", "建筑退线", "pass" if sb_ok else "fail",
        f"北 {min_north:.1f} / 南 {min_south:.1f} / 东 {min_east:.1f} / 西 {min_west:.1f} m",
        f"北 {sb['north']:g} / 南 {sb['south']:g} / 东 {sb['east']:g} / 西 {sb['west']:g} m",
        "所有建筑体量均落在退线包络内。" if sb_ok else "存在体量侵入退线，需调整落位。", ["REG-003"],
    ))

    # 6. 停车配建
    demand, provided = int(ind["parking_stalls_demand"]), int(st["parking_provided"])
    if provided < demand:
        checks.append(_chk("parking", "机动车停车位", "fail", f"{provided} 辆", f"≥ {demand} 辆",
                            f"缺口 {demand - provided} 辆，需扩大地库或增加地下层数。", ["REG-008"]))
    else:
        checks.append(_chk("parking", "机动车停车位", "pass", f"{provided} 辆", f"≥ {demand} 辆",
                            f"地下 {st['basement']['levels']} 层、约 {fmt_int(st['basement']['total_area_sqm'])}㎡，按每车位 34㎡ 估算；含充电/无障碍车位预留，需专项排布。", ["REG-008"]))

    # 7. 消防车道与登高（概念提示）
    checks.append(_chk("fire_access", "消防车道与登高场地（概念）", "warn",
                        "已预留环通/可通行铺装与北侧/沿街登高面", "净宽净高 ≥ 4m、环通或回车、沿长边登高",
                        "概念阶段无法替代消防专项；总图与景观深化须锁定 4m 净宽消防车道与登高操作场地，不得被树木、景墙、水景占用。",
                        ["REG-004", "REG-005", "LES-003"]))

    # 8. 防火分区与疏散（概念提示）
    max_fp = max(b["footprint_sqm"] for b in blocks)
    checks.append(_chk("fire_egress", "防火分区与安全出口（概念）", "warn",
                        f"最大单体基底约 {fmt_int(max_fp)}㎡，每栋设 ≥2 部疏散楼梯",
                        "防火分区面积与安全出口数量满足 GB 50016",
                        "平面概念已按核心筒居中、上下贯通考虑；中庭、大空间展厅、下沉广场需专项防排烟与防火分隔复核，最终以消防审查为准。",
                        ["REG-004"]))

    # 9. 采光通风与进深提示
    deep_blocks = [b for b in blocks if min(b["w"], b["d"]) > 28]
    if deep_blocks:
        names = "、".join(f"{b['id']}（进深约 {min(b['w'], b['d']):.0f}m）" for b in deep_blocks[:3])
        checks.append(_chk("daylight", "采光与自然通风（概念）", "warn",
                            f"存在较大进深体量：{names}", "主要使用空间获得直接采光/穿堂风",
                            "大进深体量需通过内院、天井或高侧窗补光，标准层深化时需做日照/采光与通风模拟。",
                            ["REG-007", "PRI-005"]))
    else:
        checks.append(_chk("daylight", "采光与自然通风（概念）", "pass",
                            f"标准体量进深约 {min(min(b['w'], b['d']) for b in blocks):.0f}~{max(min(b['w'], b['d']) for b in blocks):.0f}m",
                            "主要使用空间获得直接采光/穿堂风",
                            "体量厚度适中，结合庭院与退台可形成良好采光通风；正式报批前仍需专项模拟。",
                            ["REG-007", "PRI-005"]))

    # 10. 无障碍（概念提示）
    checks.append(_chk("accessibility", "无障碍与全龄友好（概念）", "warn",
                        "主入口设缓坡/电梯，核心筒含无障碍电梯", "连续无障碍路径与无障碍设施",
                        "首层与场地高差处须设缓坡或电梯，公共卫生间设无障碍厕位；具体尺寸按 GB 55019-2021 复核。",
                        ["REG-006"]))

    # 11. 功能面积闭合
    prog_sum = sum(p["area_sqm"] for p in direction.get("program_allocation", []))
    if abs(prog_sum - actual_gfa) <= max(10.0, actual_gfa * 0.002):
        checks.append(_chk("program_sum", "功能面积闭合", "pass", f"{fmt_num(prog_sum, 0)}㎡", f"= 计容 {fmt_num(actual_gfa, 0)}㎡",
                            "各功能面积按任务书配比折算，合计与计容面积一致（尾差 < 0.2%）。", []))
    else:
        checks.append(_chk("program_sum", "功能面积闭合", "warn", f"{fmt_num(prog_sum, 0)}㎡", f"= 计容 {fmt_num(actual_gfa, 0)}㎡",
                            "功能合计与计容面积有偏差，汇报前需核对。", []))

    fails = [c for c in checks if c["status"] == "fail"]
    warns = [c for c in checks if c["status"] == "warn"]
    passes = [c for c in checks if c["status"] == "pass"]
    overall = "fail" if fails else "pass"
    if overall == "pass" and warns:
        overall_label = "通过（含提示项）"
    elif overall == "pass":
        overall_label = "通过"
    else:
        overall_label = "不满足，需调整"
    score_10 = max(4.0, min(10.0, 10.0 - 1.2 * len(fails) - 0.18 * len(warns)))
    suggestions = []
    for c in fails + warns:
        suggestions.append(f"{c['label']}：{c['note']}")

    return {
        "direction_id": direction.get("id", ""),
        "direction_name": direction.get("name", ""),
        "evaluated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "overall": overall,
        "overall_label": overall_label,
        "counts": {"pass": len(passes), "warn": len(warns), "fail": len(fails)},
        "score_10": round(score_10, 2),
        "checks": checks,
        "suggestions": suggestions,
        "disclaimer": "以上为概念方案阶段估算与要点校核，不替代正式报规、消防审查、日照分析、交通评估与施工图审查；规范数值以现行版本及项目所在地规定为准。",
    }


def compliance_to_markdown(result: dict, direction: dict) -> str:
    st = direction["stats"]
    lines = [
        f"# 方案校核报告 · {direction['id']} {direction['name']}",
        "",
        f"- 校核结论：**{result['overall_label']}**（通过 {result['counts']['pass']} 项 / 提示 {result['counts']['warn']} 项 / 不满足 {result['counts']['fail']} 项）",
        f"- 校核时间：{result['evaluated_at']}",
        f"- 核心指标：计容 {fmt_int(st['gfa_above_sqm'])}㎡｜FAR {st['far_actual']:.2f}｜密度 {fmt_pct(st['coverage_ratio'])}｜绿地率估算 {fmt_pct(st['green_ratio_est'])}｜最高 {st['max_height_m']:.1f}m / {st['max_floors']} 层｜车位 {st['parking_provided']} 辆",
        "",
        "| 校核项 | 方案值 | 控制目标 | 结论 | 说明 | 依据 |",
        "|---|---|---|---|---|---|",
    ]
    for c in result["checks"]:
        lines.append(
            f"| {c['label']} | {c['value']} | {c['target']} | {STATUS_CN.get(c['status'], c['status'])} | {c['note']} | {', '.join(c['kb_refs']) or '—'} |"
        )
    lines += ["", f"> 说明：{result['disclaimer']}", ""]
    return "\n".join(lines)
