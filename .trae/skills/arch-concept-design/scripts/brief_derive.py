"""任务书指标推演：把原值换算成可用的控制指标与功能配比。"""
from __future__ import annotations

import math

from common import fmt_int, fmt_pct
from programs import role_labels

from brief_extract import classify_role

GROUND_H = 4.5
UPPER_H = 4.2
PARAPET_H = 0.9


def derive_metrics(raw: dict, profile: dict, assumptions: list[str], derived: list[str], conflicts: list[str]) -> dict:
    """把原值推演成可用的控制指标（场地尺寸、计容、限高、层数、退线、车位），缺失项按经验补齐并记假设。"""
    site_area = raw["site_area"]
    gfa_above = raw["gfa_above"]
    far_max = raw["far_max"]

    if site_area is None and gfa_above is not None and far_max:
        site_area = gfa_above / far_max
        derived.append("site_area_sqm")
        assumptions.append(f"任务书未提供用地面积，按计容面积 ÷ 容积率推算约 {fmt_int(site_area)}㎡，需以红线图为准。")
    if site_area is None:
        # 尝试从 title/正文数字兜底，否则报错让用户补充
        raise ValueError("任务书缺少“用地面积”（或可用“计容面积 + 容积率”推算）。请补充用地面积后重试。")

    if gfa_above is None:
        if far_max is not None:
            gfa_above = site_area * far_max
            derived.append("gfa_above_sqm")
            assumptions.append(f"任务书未提供计容建筑面积，按用地面积 × 容积率上限计算为 {fmt_int(gfa_above)}㎡。")
        else:
            raise ValueError("任务书缺少“计容/地上建筑面积”或“容积率”，无法确定建设规模。请补充后重试。")

    if far_max is None:
        far_max = gfa_above / site_area
        derived.append("far_max")
        assumptions.append(f"任务书未提供容积率，按计容面积 ÷ 用地面积反算为 {far_max:.2f}。")

    cap_gfa = site_area * far_max
    if gfa_above > cap_gfa * 1.001:
        conflicts.append(
            f"任务书要求计容面积 {fmt_int(gfa_above)}㎡，但按容积率上限 {far_max:g} 计算最多 {fmt_int(cap_gfa)}㎡，两者矛盾；方案按更严格的 {fmt_int(cap_gfa)}㎡ 控制。"
        )
        gfa_above = cap_gfa
        derived.append("gfa_above_sqm(capped)")
    gfa_target = min(gfa_above, cap_gfa)

    if raw["site_width"] and raw["site_depth"]:
        site_w, site_d = raw["site_width"], raw["site_depth"]
        if abs(site_w * site_d - site_area) / max(site_area, 1) > 0.05:
            assumptions.append(
                f"任务书给出的东西×南北尺寸（{site_w:g}×{site_d:g}m={fmt_int(site_w * site_d)}㎡）与用地面积 {fmt_int(site_area)}㎡ 有偏差，图形采用面积 {fmt_int(site_area)}㎡ 并按长宽比例近似生成。"
            )
            scale = math.sqrt(site_area / (site_w * site_d))
            site_w *= scale
            site_d *= scale
            derived.append("site_dims")
    else:
        aspect = 1.45
        site_w = math.sqrt(site_area * aspect)
        site_d = site_area / site_w
        derived.append("site_dims")
        assumptions.append(f"任务书未给出场地长宽，按东西:南北 ≈ {aspect}:1 生成近似矩形（约 {site_w:.0f}m × {site_d:.0f}m），仅用于概念示意，须以红线图替换。")

    coverage_max = raw["coverage_max"]
    if coverage_max is None:
        coverage_max = profile["default_coverage"]
        derived.append("coverage_max")
        assumptions.append(f"任务书未明确建筑密度上限，暂按 {fmt_pct(coverage_max, 0)}（{profile['label']}经验值）控制。")
    green_min = raw["green_min"]
    if green_min is None:
        green_min = profile["default_green"]
        derived.append("green_min")
        assumptions.append(f"任务书未明确绿地率下限，暂按 {fmt_pct(green_min, 0)} 控制。")

    height_limit = raw["height_limit"]
    floors_above = raw["floors_above"]
    default_heights = {"creative": 36, "office": 45, "commercial": 36, "residential": 54, "education": 24, "culture": 30}
    if height_limit is None and floors_above is not None:
        height_limit = GROUND_H + max(floors_above - 1, 0) * UPPER_H + PARAPET_H
        derived.append("height_limit_m")
        assumptions.append(f"任务书未给出限高，按地上 {floors_above} 层（首层 4.5m + 标准层 4.2m + 女儿墙 0.9m）推定为约 {height_limit:.1f}m。")
    elif height_limit is None:
        height_limit = float(default_heights.get(profile["key"], 36))
        derived.append("height_limit_m")
        assumptions.append(f"任务书未给出限高，暂按 {height_limit:g}m（经验值）控制，需以规划条件为准。")

    max_floors_by_height = max(1, int(math.floor((height_limit - PARAPET_H - GROUND_H) / UPPER_H + 1e-6)) + 1)
    if floors_above is None:
        floors_above = max_floors_by_height
        derived.append("floors_above_limit")
    else:
        allowed = max(1, int(math.floor((height_limit - PARAPET_H - GROUND_H) / UPPER_H + 1e-6)) + 1)
        if floors_above > allowed:
            conflicts.append(
                f"任务书要求地上 {floors_above} 层，但按限高 {height_limit:g}m 与概念层高（首层 4.5m、标准层 4.2m）最多约 {allowed} 层；方案按 {allowed} 层控制，或需调整层高。"
            )
            floors_above = allowed
            derived.append("floors_above_limit")
    floors_below = raw["floors_below"] or 1
    if raw["floors_below"] is None:
        assumptions.append("任务书未明确地下层数，暂按地下 1 层布置车库与设备用房。")

    # 退线
    default_setback = {"north": 10.0, "south": 10.0, "east": 8.0, "west": 8.0} if height_limit > 24 else {
        "north": 6.0, "south": 6.0, "east": 5.0, "west": 5.0,
    }
    setbacks = {k: float(raw["setbacks"].get(k, default_setback[k])) for k in ("north", "south", "east", "west")}
    missing_sb = [k for k in ("north", "south", "east", "west") if k not in raw["setbacks"]]
    if missing_sb:
        label_cn = {"north": "北", "south": "南", "east": "东", "west": "西"}
        assumptions.append(
            "任务书退线未完整给出，缺项暂按：" + "、".join(f"{label_cn[k]}侧 {setbacks[k]:g}m" for k in missing_sb) + "，需以规划条件为准。"
        )
        derived.append("setbacks_m")

    # 停车
    ratio = raw["parking_ratio"]
    if ratio is None:
        ratio = float(profile["default_parking_ratio"])
        derived.append("parking_ratio_per_100sqm")
        assumptions.append(f"任务书未给出停车配比，暂按 {ratio:g} 车位/100㎡ 估算，需按当地配建标准复核。")
    parking_from_ratio = int(math.ceil(gfa_target / 100.0 * ratio - 1e-9))
    explicit = raw["parking_explicit"]
    demand = max(parking_from_ratio, int(explicit) if explicit else 0)
    if explicit and demand > parking_from_ratio:
        parking_basis = f"任务书要求不少于 {explicit} 辆，且按 {ratio:g} 车位/100㎡ 计算需 {parking_from_ratio} 辆，取较大值 {demand} 辆"
    else:
        parking_basis = f"按 {ratio:g} 车位/100㎡ × 计容面积 {fmt_int(gfa_target)}㎡ 计算，约 {parking_from_ratio} 辆（向上取整），方案取 {demand} 辆"
    underground_gfa = raw["underground_gfa"] or raw["gfa_total"] and max(raw["gfa_total"] - gfa_target, 0) or None
    if underground_gfa and underground_gfa > 0:
        pass
    else:
        underground_gfa = None
    return {
        "site_area": site_area, "site_w": site_w, "site_d": site_d,
        "gfa_target": gfa_target, "far_max": far_max,
        "coverage_max": coverage_max, "green_min": green_min,
        "height_limit": height_limit, "floors_above": floors_above,
        "floors_below": floors_below, "setbacks": setbacks,
        "ratio": ratio, "explicit": explicit, "demand": demand,
        "parking_basis": parking_basis, "underground_gfa": underground_gfa,
    }


def normalize_program(raw_program: list[dict], underground_program: list[dict], gfa_target: float, demand: int, profile: dict, assumptions: list[str]) -> tuple[list[dict], list[dict]]:
    """把功能面积归一化到计容总面积，补全角色标签与占比，地下功能按停车需求估算。"""
    role_cn = role_labels(profile["key"])
    if not raw_program:
        raw_program = [
            {"name": nm, "brief_area_sqm": None, "percent": pct, "raw": "按项目类型经验默认配比"}
            for nm, role, pct in profile["default_program"]
        ]
        assumptions.append("任务书未列出功能面积构成，已按项目类型经验配比生成默认功能构成，需与业主确认。")

    known = []
    for item in raw_program:
        area = item.get("brief_area_sqm")
        pct = item.get("percent")
        est = area if area is not None else (gfa_target * pct if pct is not None else None)
        known.append(est)
    known_vals = [v for v in known if v is not None]
    known_sum = sum(known_vals)
    missing_idx = [i for i, v in enumerate(known) if v is None]
    if missing_idx:
        remain = max(gfa_target - known_sum, 0.0)
        each = remain / len(missing_idx) if remain > 0 else gfa_target / len(raw_program)
        for i in missing_idx:
            known[i] = each
    total_est = sum(known) or 1.0
    # 以任务书给出的总量归一化到计容面积
    normalized_areas = [v / total_est * gfa_target for v in known]
    # 四舍五入到 10㎡ 并修正最后一项
    rounded = [round(v / 10.0) * 10 for v in normalized_areas[:-1]]
    rounded.append(round(gfa_target - sum(rounded)))
    program = []
    for item, area in zip(raw_program, rounded):
        role = classify_role(item["name"])
        program.append({
            "name": item["name"],
            "role": role,
            "role_label": role_cn.get(role, role),
            "area_sqm": float(area),
            "ratio": round(area / gfa_target, 4) if gfa_target else 0,
            "brief_area_sqm": item.get("brief_area_sqm"),
            "percent_in_brief": item.get("percent"),
            "raw": item.get("raw", ""),
        })
    if not underground_program:
        underground_program = [{"name": "地下车库及设备用房", "area_sqm": round(demand * 34 + 600, -2), "raw": "按停车需求估算"}]
        assumptions.append("地下功能按停车需求 + 设备用房估算，最终以地下室专项方案为准。")
    return program, underground_program
