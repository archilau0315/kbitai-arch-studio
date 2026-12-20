"""图纸与效果图批量生成：总平/各层平面/立面/剖面 + 鸟瞰 + 人视效果图，并调用浏览器渲染为 PNG。"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import (
    fmt_int,
    init_project,
    now_iso,
    read_json,
    set_phase,
    write_json,
)
from draw_axonometric import draw_axonometric
from draw_elevation import draw_elevation_sheet
from draw_perspective import SCENES as PERSPECTIVE_SCENES, draw_perspective
from draw_plan import draw_floor_sheet
from draw_section import draw_section_sheet
from draw_service_plans import draw_basement_sheet, draw_roof_sheet
from draw_site import draw_site_sheet
from palettes import get_palette
from render import render_many

SHEET_W, SHEET_H = 1600, 1130
RENDER_W, RENDER_H = 1920, 1080
SIDE_ORDER = ["south", "north", "east", "west"]
SIDE_CN = {"south": "南立面图", "north": "北立面图", "east": "东立面图", "west": "西立面图"}
SIDE_EN = {"south": "SOUTH ELEVATION", "north": "NORTH ELEVATION", "east": "EAST ELEVATION", "west": "WEST ELEVATION"}


def _sheet_plan(direction: dict) -> list[dict]:
    """返回该方案所有 A3 图纸的任务清单。"""
    n = int(direction["stats"]["max_floors"])
    plan = [
        {"key": "site_plan", "sheet_no": "Z-01", "title": "总平面图", "title_en": "SITE PLAN", "kind": "site"},
        {"key": "basement", "sheet_no": "A-00", "title": "地下一层平面图", "title_en": "BASEMENT FLOOR PLAN", "kind": "basement"},
    ]
    for lvl in range(1, n + 1):
        cn = "首层平面图" if lvl == 1 else f"{'二三四五六七八九十'[lvl - 2] if lvl <= 10 else lvl}层平面图"
        en = "GROUND FLOOR PLAN" if lvl == 1 else f"FLOOR {lvl} PLAN"
        plan.append({"key": f"floor_{lvl}", "sheet_no": f"A-{lvl:02d}", "title": cn, "title_en": en, "kind": "floor", "level": lvl})
    plan.append({"key": "roof", "sheet_no": f"A-{n + 1:02d}", "title": "屋顶层平面图", "title_en": "ROOF PLAN", "kind": "roof"})
    for i, side in enumerate(SIDE_ORDER, start=1):
        plan.append({"key": f"elevation_{side}", "sheet_no": f"E-{i:02d}", "title": SIDE_CN[side], "title_en": SIDE_EN[side], "kind": "elevation", "side": side})
    plan += [
        {"key": "section_1-1", "sheet_no": "P-01", "title": "1-1 剖面图", "title_en": "SECTION 1-1 · EAST–WEST", "kind": "section", "section": "1-1"},
        {"key": "section_2-2", "sheet_no": "P-02", "title": "2-2 剖面图", "title_en": "SECTION 2-2 · NORTH–SOUTH", "kind": "section", "section": "2-2"},
    ]
    return plan


def _draw_sheet(direction: dict, analysis: dict, pal: dict, item: dict, out_svg: Path) -> Path:
    kind = item["kind"]
    if kind == "site":
        return draw_site_sheet(direction, analysis, pal, item["sheet_no"], out_svg)
    if kind == "basement":
        return draw_basement_sheet(direction, analysis, pal, item["sheet_no"], out_svg)
    if kind == "floor":
        return draw_floor_sheet(direction, analysis, item["level"], pal, item["sheet_no"], out_svg,
                                total_floors=int(direction["stats"]["max_floors"]))
    if kind == "roof":
        return draw_roof_sheet(direction, analysis, pal, item["sheet_no"], out_svg)
    if kind == "elevation":
        return draw_elevation_sheet(direction, analysis, pal, item["side"], item["sheet_no"], out_svg)
    if kind == "section":
        return draw_section_sheet(direction, analysis, pal, item["section"], item["sheet_no"], out_svg)
    raise ValueError(f"未知图纸类型：{kind}")


def _render_plan(direction: dict) -> list[dict]:
    plan = [
        {"key": "axo_01_se", "title": "场地鸟瞰 · 东南视角", "kind": "axo", "view": "se"},
        {"key": "axo_02_sw", "title": "场地鸟瞰 · 西南视角", "kind": "axo", "view": "sw"},
    ]
    for num, key, title, _fn, _sub in PERSPECTIVE_SCENES:
        plan.append({"key": key, "title": title, "kind": "perspective", "scene": key, "num": num})
    return plan


def _draw_render(direction: dict, analysis: dict, pal: dict, item: dict, out_svg: Path) -> Path:
    if item["kind"] == "axo":
        return draw_axonometric(direction, analysis, pal, item["view"], out_svg)
    return draw_perspective(direction, analysis, pal, item["scene"], out_svg)


def generate_direction(root: Path, direction: dict, analysis: dict, kinds: tuple[str, ...] = ("sheets", "axo", "perspectives"),
                       render: bool = True, workers: int = 3, progress=None) -> dict:
    did = direction["id"]
    pal = get_palette(direction["archetype"])
    base = root / "directions" / did
    svg_dir = base / "drawings"
    rnd_svg = base / "renderings"
    png_dir = svg_dir / "png"
    rnd_png = rnd_svg / "png"
    for p in (svg_dir, rnd_svg, png_dir, rnd_png):
        p.mkdir(parents=True, exist_ok=True)

    sheets: list[dict] = []
    renderings: list[dict] = []
    jobs: list[tuple[Path, Path, float]] = []
    errors: list[dict] = []

    if "sheets" in kinds:
        for item in _sheet_plan(direction):
            svg_path = svg_dir / f"{item['sheet_no']}_{item['key']}.svg"
            png_path = png_dir / f"{item['sheet_no']}_{item['key']}.png"
            try:
                _draw_sheet(direction, analysis, pal, item, svg_path)
                jobs.append((svg_path, png_path, 1.5))
            except Exception as exc:  # noqa: BLE001
                errors.append({"file": svg_path.name, "error": str(exc)})
            sheets.append({
                "key": item["key"], "sheet_no": item["sheet_no"], "title": item["title"], "title_en": item["title_en"],
                "kind": item["kind"], "file_svg": f"drawings/{svg_path.name}", "file_png": f"drawings/png/{png_path.name}",
                "width": SHEET_W, "height": SHEET_H,
            })

    if "axo" in kinds or "perspectives" in kinds:
        for item in _render_plan(direction):
            if item["kind"] == "axo" and "axo" not in kinds:
                continue
            if item["kind"] == "perspective" and "perspectives" not in kinds:
                continue
            svg_path = rnd_svg / f"{item['key']}.svg"
            png_path = rnd_png / f"{item['key']}.png"
            try:
                _draw_render(direction, analysis, pal, item, svg_path)
                jobs.append((svg_path, png_path, 1.0))
            except Exception as exc:  # noqa: BLE001
                errors.append({"file": svg_path.name, "error": str(exc)})
            renderings.append({
                "key": item["key"], "title": item["title"], "kind": item["kind"],
                "file_svg": f"renderings/{svg_path.name}", "file_png": f"renderings/png/{png_path.name}",
                "width": RENDER_W, "height": RENDER_H,
            })

    render_errors: dict[str, str] = {}
    if render and jobs:
        results = render_many(jobs, workers=workers, progress=progress)
        for png, err in results:
            if err:
                render_errors[png.name] = err
                errors.append({"file": png.name, "error": err})

    # 局部重出某一类图纸时，保留上一次清单中其他类别的记录，避免“只重出立面后效果图清单丢失”
    old_path = base / "manifest.json"
    if old_path.exists():
        try:
            old = read_json(old_path)
            if "sheets" not in kinds:
                sheets = old.get("sheets", []) + sheets
            for r in old.get("renderings", []):
                if r.get("kind") == "axo" and "axo" not in kinds:
                    renderings.insert(0, r)
                elif r.get("kind") == "perspective" and "perspectives" not in kinds:
                    renderings.append(r)
        except Exception:  # noqa: BLE001
            pass

    for s in sheets:
        s["rendered"] = (base / s["file_png"]).exists()
    for r in renderings:
        r["rendered"] = (base / r["file_png"]).exists()

    manifest = {
        "direction_id": did,
        "name": direction["name"],
        "archetype": direction["archetype"],
        "generated_at": now_iso(),
        "sheets": sheets,
        "renderings": renderings,
        "errors": errors,
    }
    write_json(base / "manifest.json", manifest)
    return manifest


def generate_all(project_dir: str | Path, only: list[str] | None = None, kinds: tuple[str, ...] = ("sheets", "axo", "perspectives"),
                 render: bool = True, workers: int = 3, progress=None) -> dict:
    root = init_project(project_dir)
    a_file = root / "analysis" / "brief_analysis.json"
    if not a_file.exists():
        raise FileNotFoundError("缺少任务书解析结果，请先运行 parse。")
    analysis = read_json(a_file)
    dir_root = root / "directions"
    ids = []
    for d in sorted(dir_root.glob("*/direction.json")):
        did = d.parent.name
        if only and did not in only:
            continue
        ids.append(did)
    if not ids:
        raise FileNotFoundError("未找到方案数据，请先运行 design。")
    out = {}
    outputs = []
    for did in ids:
        direction = read_json(dir_root / did / "direction.json")
        if progress:
            progress(f"开始生成方案 {did} {direction['name']}")
        manifest = generate_direction(root, direction, analysis, kinds=kinds, render=render, workers=workers, progress=progress)
        out[did] = manifest
        outputs.append(str(dir_root / did / "manifest.json"))
        if progress:
            ok_s = sum(1 for s in manifest["sheets"] if s["rendered"])
            ok_r = sum(1 for r in manifest["renderings"] if r["rendered"])
            progress(f"方案 {did} 完成：图纸 {ok_s}/{len(manifest['sheets'])} 张，效果图 {ok_r}/{len(manifest['renderings'])} 张，错误 {len(manifest['errors'])} 个")
    set_phase(root, "drawings", "done", outputs, f"生成 {len(out)} 个方案的图纸与效果图")
    return out


def drawings_command(args: argparse.Namespace) -> int:
    only = [x.strip().upper() for x in args.directions.split(",")] if getattr(args, "directions", "") else None
    kinds = tuple(args.kinds.split(",")) if getattr(args, "kinds", "") else ("sheets", "axo", "perspectives")
    def prog(*a):
        if len(a) == 4:
            done, total, name, err = a
            print(f"  {'渲染失败' if err else '渲染'} {done}/{total} {name}" + (f"：{err}" if err else ""))
        elif a:
            print(f"  {a[0]}")
    out = generate_all(args.project_dir, only=only, kinds=kinds, render=not args.no_render, workers=args.workers, progress=prog)
    for did, m in out.items():
        print(f"方案 {did} {m['name']}：图纸 {len(m['sheets'])} 张，效果图 {len(m['renderings'])} 张，错误 {len(m['errors'])} 个")
    return 0
