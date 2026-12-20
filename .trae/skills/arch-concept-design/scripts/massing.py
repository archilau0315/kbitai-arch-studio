"""参数化体量生成：把三个方向的原型转成米制建筑体量、面积指标、绿地估算与停车方案。"""
from __future__ import annotations

import copy
import math
from collections import defaultdict

from common import fmt_int
from programs import role_labels

GROUND_H = 4.5
UPPER_H = 4.2
PARAPET_H = 0.9

# 每个原型在“可建包络”内的归一化坐标（x0,x1,y0,y1 均为 0~1，原点在西南角，y 向北）
RECIPES: dict[str, list[dict]] = {
    "courtyard": [
        {"key": "S", "x0": 0.12, "x1": 0.76, "y0": 0.00, "y1": 0.17, "floors": 3, "role": "public", "roof": "green", "bias": 0.55},
        {"key": "W", "x0": 0.00, "x1": 0.185, "y0": 0.21, "y1": 0.60, "floors": 4, "role": "workshop", "roof": "green", "bias": 0.70},
        {"key": "E", "x0": 0.73, "x1": 1.00, "y0": 0.21, "y1": 0.60, "floors": 5, "role": "culture", "roof": "terrace", "bias": 0.85},
        {"key": "N", "x0": 0.07, "x1": 0.85, "y0": 0.63, "y1": 0.895, "floors": 6, "role": "main", "roof": "solar", "bias": 1.15},
    ],
    "staggered": [
        {"key": "P", "x0": 0.20, "x1": 0.72, "y0": 0.00, "y1": 0.19, "floors": 3, "role": "shared", "roof": "green", "bias": 0.55},
        {"key": "S1", "x0": 0.04, "x1": 0.29, "y0": 0.215, "y1": 0.36, "floors": 7, "role": "workshop", "roof": "terrace", "bias": 0.80},
        {"key": "S2", "x0": 0.31, "x1": 0.52, "y0": 0.215, "y1": 0.36, "floors": 8, "role": "main", "roof": "solar", "bias": 1.10},
        {"key": "S3", "x0": 0.54, "x1": 0.76, "y0": 0.215, "y1": 0.36, "floors": 7, "role": "culture", "roof": "green", "bias": 0.90},
        {"key": "N1", "x0": 0.12, "x1": 0.40, "y0": 0.60, "y1": 0.78, "floors": 8, "role": "main", "roof": "green", "bias": 1.10},
        {"key": "N2", "x0": 0.42, "x1": 0.66, "y0": 0.60, "y1": 0.78, "floors": 8, "role": "workshop", "roof": "solar", "bias": 0.95},
        {"key": "N3", "x0": 0.68, "x1": 0.94, "y0": 0.60, "y1": 0.78, "floors": 7, "role": "culture", "roof": "terrace", "bias": 0.90},
        {"key": "C", "x0": 0.63, "x1": 0.80, "y0": 0.375, "y1": 0.585, "floors": 6, "role": "shared", "roof": "green", "bias": 0.78},
    ],
    "cluster": [
        {"key": "1", "x0": 0.07, "x1": 0.32, "y0": 0.03, "y1": 0.19, "floors": 3, "role": "commercial", "roof": "terrace", "bias": 0.50},
        {"key": "2", "x0": 0.37, "x1": 0.63, "y0": 0.03, "y1": 0.19, "floors": 4, "role": "shared", "roof": "green", "bias": 0.70},
        {"key": "3", "x0": 0.68, "x1": 0.86, "y0": 0.03, "y1": 0.19, "floors": 3, "role": "commercial", "roof": "terrace", "bias": 0.50},
        {"key": "4", "x0": 0.015, "x1": 0.20, "y0": 0.28, "y1": 0.52, "floors": 6, "role": "workshop", "roof": "solar", "bias": 0.88},
        {"key": "5", "x0": 0.25, "x1": 0.51, "y0": 0.28, "y1": 0.52, "floors": 7, "role": "main", "roof": "green", "bias": 1.10},
        {"key": "6", "x0": 0.56, "x1": 0.76, "y0": 0.28, "y1": 0.52, "floors": 6, "role": "culture", "roof": "green", "bias": 0.85},
        {"key": "7", "x0": 0.81, "x1": 0.985, "y0": 0.28, "y1": 0.52, "floors": 5, "role": "workshop", "roof": "solar", "bias": 0.75},
        {"key": "8", "x0": 0.05, "x1": 0.31, "y0": 0.61, "y1": 0.81, "floors": 7, "role": "main", "roof": "green", "bias": 1.05},
        {"key": "9", "x0": 0.36, "x1": 0.61, "y0": 0.61, "y1": 0.81, "floors": 7, "role": "main", "roof": "solar", "bias": 1.00},
        {"key": "10", "x0": 0.66, "x1": 0.88, "y0": 0.61, "y1": 0.81, "floors": 6, "role": "culture", "roof": "terrace", "bias": 0.85},
    ],
}


def block_height(floors: int) -> float:
    return GROUND_H + max(int(floors) - 1, 0) * UPPER_H + PARAPET_H


def max_floors_for_height(height_limit: float) -> int:
    return max(1, int(math.floor((height_limit - PARAPET_H - GROUND_H) / UPPER_H + 1e-6)) + 1)


def union_area(rects: list[tuple[float, float, float, float]]) -> float:
    """矩形并集面积（精确坐标压缩，适用于轴对齐矩形）。"""
    if not rects:
        return 0.0
    xs = sorted({round(r[0], 4) for r in rects} | {round(r[2], 4) for r in rects})
    ys = sorted({round(r[1], 4) for r in rects} | {round(r[3], 4) for r in rects})
    total = 0.0
    for i in range(len(xs) - 1):
        cx = (xs[i] + xs[i + 1]) / 2
        dx = xs[i + 1] - xs[i]
        for j in range(len(ys) - 1):
            cy = (ys[j] + ys[j + 1]) / 2
            for x0, y0, x1, y1 in rects:
                if x0 <= cx <= x1 and y0 <= cy <= y1:
                    total += dx * (ys[j + 1] - ys[j])
                    break
    return total


def union_outline(rects: list[tuple[float, float, float, float]]) -> list[list[tuple[float, float]]]:
    """矩形并集外轮廓（含洞），返回若干闭合折线，用于绘制干净的屋面/基底轮廓。"""
    if not rects:
        return []
    xs = sorted({round(r[0], 2) for r in rects} | {round(r[2], 2) for r in rects})
    ys = sorted({round(r[1], 2) for r in rects} | {round(r[3], 2) for r in rects})
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx <= 0 or ny <= 0:
        return []
    grid = [[False] * ny for _ in range(nx)]
    for i in range(nx):
        cx = (xs[i] + xs[i + 1]) / 2
        for j in range(ny):
            cy = (ys[j] + ys[j + 1]) / 2
            for x0, y0, x1, y1 in rects:
                if x0 <= cx <= x1 and y0 <= cy <= y1:
                    grid[i][j] = True
                    break
    edges: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i in range(nx):
        for j in range(ny):
            if not grid[i][j]:
                continue
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            if j == 0 or not grid[i][j - 1]:
                edges.append(((x0, y0), (x1, y0)))
            if j == ny - 1 or not grid[i][j + 1]:
                edges.append(((x1, y1), (x0, y1)))
            if i == 0 or not grid[i - 1][j]:
                edges.append(((x0, y1), (x0, y0)))
            if i == nx - 1 or not grid[i + 1][j]:
                edges.append(((x1, y0), (x1, y1)))
    adj: dict[tuple[float, float], list[tuple[float, float]]] = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    loops: list[list[tuple[float, float]]] = []
    while adj:
        start = next(iter(adj))
        loop = [start]
        cur = start
        guard = 0
        while guard < 10000:
            guard += 1
            nxts = adj.get(cur)
            if not nxts:
                break
            nxt = nxts.pop()
            if not nxts:
                del adj[cur]
            loop.append(nxt)
            if nxt == start:
                break
            cur = nxt
        if len(loop) >= 4:
            loops.append(loop)
    return loops


def _init_blocks(recipe: str, analysis: dict) -> tuple[list[dict], dict, int, float]:
    ind = analysis["indicators"]
    site = analysis["site"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    sb = ind["setbacks_m"]
    env = {
        "x0": float(sb["west"]),
        "x1": W - float(sb["east"]),
        "y0": float(sb["south"]),
        "y1": H - float(sb["north"]),
    }
    if env["x1"] - env["x0"] < 10 or env["y1"] - env["y0"] < 10:
        raise ValueError("退线后剩余可建范围过小，请核对退线或用地面积。")
    Wb, Db = env["x1"] - env["x0"], env["y1"] - env["y0"]
    h_limit = float(ind["height_limit_m"])
    max_floors = max(1, min(max_floors_for_height(h_limit), int(ind["floors_above_limit"])))
    labels = role_labels(analysis["meta"].get("profile", "creative"))
    blocks: list[dict] = []
    for rb in RECIPES[recipe]:
        x0 = env["x0"] + rb["x0"] * Wb
        x1 = env["x0"] + rb["x1"] * Wb
        y0 = env["y0"] + rb["y0"] * Db
        y1 = env["y0"] + rb["y1"] * Db
        floors = max(1, min(int(rb["floors"]), max_floors))
        blocks.append({
            "id": rb["key"],
            "role": rb["role"],
            "name": labels.get(rb["role"], rb["role"]),
            "x": round(x0, 3),
            "y": round(y0, 3),
            "w": round(x1 - x0, 3),
            "d": round(y1 - y0, 3),
            "floors": floors,
            "pref_floors": int(rb["floors"]),
            "roof": rb.get("roof", "green"),
            "bias": float(rb.get("bias", 1.0)),
        })
    return blocks, env, max_floors, h_limit


def _gfa_estimate(blocks: list[dict]) -> float:
    return sum(b["w"] * b["d"] * b["floors"] for b in blocks)


def _scale_blocks(blocks: list[dict], env: dict, s: float) -> None:
    for b in blocks:
        cx, cy = b["x"] + b["w"] / 2, b["y"] + b["d"] / 2
        nw, nd = b["w"] * s, b["d"] * s
        nx = max(env["x0"], min(env["x1"] - nw, cx - nw / 2))
        ny = max(env["y0"], min(env["y1"] - nd, cy - nd / 2))
        b["x"], b["y"], b["w"], b["d"] = round(nx, 3), round(ny, 3), round(nw, 3), round(nd, 3)


def build_massing(direction: dict, analysis: dict) -> dict:
    ind = analysis["indicators"]
    site = analysis["site"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    site_area = float(ind["site_area_sqm"])
    target_gfa = float(ind["gfa_above_sqm"])
    max_cov = float(ind["coverage_max"])
    recipe = direction.get("recipe") or direction.get("archetype", "courtyard")
    if recipe not in RECIPES:
        recipe = "courtyard"
    blocks, env, max_floors, h_limit = _init_blocks(recipe, analysis)
    notes: list[str] = []

    # 1) 若原始体量面积不足，按 bias 优先加层，直到接近目标或达到限高
    est = _gfa_estimate(blocks)
    guard = 0
    while est < target_gfa * 0.975 and guard < 40:
        guard += 1
        cands = [b for b in blocks if b["floors"] < max_floors]
        if not cands:
            break
        b = max(cands, key=lambda x: x["bias"] / (1.0 + 0.35 * max(0, x["floors"] - x["pref_floors"])))
        b["floors"] += 1
        est = _gfa_estimate(blocks)
    if est < target_gfa * 0.94:
        notes.append(f"受限于限高 {h_limit:g}m 与可建包络，体量容量约 {fmt_int(est)}㎡，低于计容目标 {fmt_int(target_gfa)}㎡，需放宽限高/密度或增加层数。")

    # 2) 缩放基底以逼近目标计容，同时不突破密度上限
    s = math.sqrt(target_gfa / est) if est > 0 else 1.0
    s = max(0.80, min(1.05, s))
    cov_est = sum(b["w"] * b["d"] for b in blocks) / site_area
    if cov_est > 0 and cov_est * s * s > max_cov * 0.995:
        s = min(s, math.sqrt(max_cov * 0.995 / cov_est))
    _scale_blocks(blocks, env, s)

    # 3) 精确统计
    for b in blocks:
        b["prefix"] = direction.get("id", "A")
        b["height_m"] = round(block_height(b["floors"]), 2)
        b["footprint_sqm"] = round(b["w"] * b["d"], 1)
        b["gfa_sqm"] = round(b["w"] * b["d"] * b["floors"], 1)
    max_above = max(b["floors"] for b in blocks)
    footprint_rects = [(b["x"], b["y"], b["x"] + b["w"], b["y"] + b["d"]) for b in blocks]
    footprint = union_area(footprint_rects)
    coverage = footprint / site_area
    floor_areas: dict[str, float] = {}
    for lvl in range(1, max_above + 1):
        rects = [(b["x"], b["y"], b["x"] + b["w"], b["y"] + b["d"]) for b in blocks if b["floors"] >= lvl]
        floor_areas[str(lvl)] = round(union_area(rects), 1)
    gfa_actual = sum(floor_areas.values())
    far_actual = gfa_actual / site_area
    max_height = max(b["height_m"] for b in blocks)
    green_est = max(0.0, 1.0 - coverage - (0.52 * coverage + 0.055))
    hardscape_est = max(0.0, 1.0 - coverage - green_est)

    # 4) 地下车库与停车
    demand = int(ind["parking_stalls_demand"])
    levels_below = max(1, int(ind.get("floors_below") or 1))
    basement_total = int(math.ceil((demand * 34 + 600) / 100.0) * 100)
    per_level_target = basement_total / levels_below
    max_fp = max((W - 16) * (H - 16), site_area * 0.55)
    per_level_actual = min(per_level_target, max_fp)
    bw = math.sqrt(per_level_actual * 1.75)
    bd = per_level_actual / bw if bw > 0 else 0
    max_bw, max_bd = W - 16, H - 16
    if bw > max_bw:
        bw = max_bw
        bd = per_level_actual / bw
    if bd > max_bd:
        bd = max_bd
        bw = per_level_actual / bd
    bx = max(8.0, min(W - 8.0 - bw, W / 2 - bw / 2))
    by = max(8.0, min(H - 8.0 - bd, H * 0.55 - bd / 2))
    basement_area = per_level_actual * levels_below
    parking_provided = int(max(0, (basement_area - 600) // 34))
    basement = {
        "levels": levels_below,
        "total_area_sqm": round(basement_area, 1),
        "per_level_area_sqm": round(per_level_actual, 1),
        "rect": {"x": round(bx, 2), "y": round(by, 2), "w": round(bw, 2), "d": round(bd, 2)},
        "parking_provided": parking_provided,
        "ramp_side": "east",
        "notes": "按每车位约 34㎡（含通道、设备分摊）估算；人防与设备用房需按地方要求复核。",
    }

    # 5) 功能面积落到实际计容面积
    program_alloc = []
    running = 0.0
    target_prog_total = gfa_actual
    progs = analysis.get("program", [])
    for i, p in enumerate(progs):
        if i == len(progs) - 1:
            area = round(max(0.0, target_prog_total - running), 1)
        else:
            area = round(target_prog_total * float(p["ratio"]) / 10.0) * 10
            area = min(area, round(max(0.0, target_prog_total - running), 1))
            running += area
        program_alloc.append({
            "name": p["name"],
            "role": p["role"],
            "role_label": p.get("role_label", p["role"]),
            "ratio": p["ratio"],
            "area_sqm": round(area, 1),
        })

    roof_green = sum(b["footprint_sqm"] for b in blocks if b["roof"] in ("green", "terrace"))
    stats = {
        "site_area_sqm": round(site_area, 1),
        "footprint_area_sqm": round(footprint, 1),
        "coverage_ratio": round(coverage, 4),
        "gfa_above_sqm": round(gfa_actual, 1),
        "far_actual": round(far_actual, 3),
        "floor_areas_by_level": floor_areas,
        "max_floors": max_above,
        "max_height_m": round(max_height, 2),
        "green_ratio_est": round(green_est, 4),
        "hardscape_ratio_est": round(hardscape_est, 4),
        "parking_demand": demand,
        "parking_provided": parking_provided,
        "basement": basement,
        "roof_green_area_sqm": round(roof_green, 1),
        "open_space_ratio": round(1.0 - coverage, 4),
        "fit_scale": round(s, 4),
    }
    massing = {
        "recipe": recipe,
        "envelope": {k: round(v, 2) for k, v in env.items()},
        "fit_scale": round(s, 4),
        "floor_height": {"ground": GROUND_H, "upper": UPPER_H, "parapet": PARAPET_H},
        "max_floors_allowed": max_floors,
        "notes": notes,
    }
    return {"blocks": blocks, "massing": massing, "stats": stats, "program_allocation": program_alloc}


def attach_massing(direction: dict, analysis: dict) -> dict:
    d = copy.deepcopy(direction)
    result = build_massing(d, analysis)
    d.update(result)
    d["kpis"] = {
        "gfa_above_sqm": d["stats"]["gfa_above_sqm"],
        "far": d["stats"]["far_actual"],
        "coverage": d["stats"]["coverage_ratio"],
        "green": d["stats"]["green_ratio_est"],
        "height_m": d["stats"]["max_height_m"],
        "parking": d["stats"]["parking_provided"],
        "floors": d["stats"]["max_floors"],
    }
    return d
