"""汇报公共工具：读取项目数据、整理汇报资产、图片裁剪、HTML 转义。"""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from common import fmt_int, fmt_pct, read_json
from palettes import REPORT_THEME

T = REPORT_THEME
ACCENT = T["accent"]


def h(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def load_all(root: Path) -> dict:
    root = Path(root)
    data = {
        "root": root,
        "analysis": read_json(root / "analysis" / "brief_analysis.json"),
        "strategy": read_json(root / "strategy" / "strategy.json"),
        "workshop": read_json(root / "workshop" / "workshop.json"),
        "comparison": read_json(root / "comparison" / "comparison.json"),
        "directions": {},
        "diagrams": {},
        "films": {},
    }
    for p in sorted((root / "directions").glob("*/direction.json")):
        d = read_json(p)
        data["directions"][d["id"]] = d
        man = p.parent / "manifest.json"
        d["_manifest"] = read_json(man) if man.exists() else {"sheets": [], "renderings": []}
        film = p.parent / "film" / "film.json"
        if film.exists():
            data["films"][d["id"]] = read_json(film)
    dm = root / "diagrams" / "manifest.json"
    if dm.exists():
        for it in read_json(dm).get("items", []):
            data["diagrams"][it["key"]] = it
    data["ranked"] = sorted(data["directions"].values(), key=lambda x: x["score_summary"]["rank"])
    data["recommended"] = data["comparison"]["recommended"]
    return data


def prepare_assets(root: Path) -> dict:
    """把汇报用图片/视频复制到 presentation/assets，返回 key -> 相对路径（相对 presentation/）。"""
    root = Path(root)
    asset_dir = root / "presentation" / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)
    d = load_all(root)
    files: dict[str, Path] = {}

    def add(key: str, src: Path, name: str | None = None):
        if src.exists():
            dst = asset_dir / (name or f"{key}{src.suffix.lower()}")
            if not (dst.exists() and dst.stat().st_size == src.stat().st_size):
                shutil.copy2(src, dst)
            files[key] = dst

    for key, item in d["diagrams"].items():
        add(key, root / item["file_png"], f"{key}.png")
    for did, dd in d["directions"].items():
        base = root / "directions" / did
        for r in dd["_manifest"].get("renderings", []):
            if r["key"].startswith("axo"):
                add(f"{did}_{r['key']}", base / r["file_png"], f"{did}_{r['key']}.jpg")
            else:
                add(f"{did}_{r['key']}", base / r["file_png"], f"{did}_{r['key']}.jpg")
        for s in dd["_manifest"].get("sheets", []):
            add(f"{did}_{s['key']}", base / s["file_png"], f"{did}_{s['key']}.png")
        film = base / "film" / "design_film.mp4"
        if film.exists():
            add(f"{did}_film", film, f"{did}_film.mp4")
        poster = base / "film" / "poster.jpg"
        if poster.exists():
            add(f"{did}_poster", poster, f"{did}_poster.jpg")
    # 用 Pillow 把效果图/鸟瞰转成较轻的 JPEG 副本（保留原 PNG 供下载）
    try:
        from PIL import Image
        for key, p in list(files.items()):
            if p.suffix.lower() == ".png" and (key.startswith("A_") or key.startswith("B_") or key.startswith("C_")) and any(
                    k in key for k in ("axo", "rendering")):
                jpg = p.with_suffix(".jpg")
                im = Image.open(p).convert("RGB")
                im.save(jpg, quality=90, optimize=True)
                files[key] = jpg
    except Exception:
        pass
    d["assets"] = files
    try:
        from common import CATEGORY_LABELS
        from kb import kb_stats, load_kb
        st = kb_stats(load_kb())
        d["kb_stats"] = {"total": st["total"], "by_category": st["by_category"], "labels": CATEGORY_LABELS}
    except Exception:
        d["kb_stats"] = {"total": 0, "by_category": {}, "labels": {}}
    return d


def asset_rel(d: dict, key: str) -> str:
    p = d.get("assets", {}).get(key)
    return f"assets/{p.name}" if p else ""


def crop_cover(src: Path, aspect: float, out_dir: Path) -> Path:
    """按目标宽高比居中裁剪并压缩为 JPEG，避免 PPT 图片变形。"""
    from PIL import Image
    src = Path(src)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{src.stem}_{int(round(aspect * 1000))}.jpg"
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    im = Image.open(src).convert("RGB")
    iw, ih = im.size
    target = aspect
    cur = iw / ih
    if cur > target:
        nw = int(ih * target)
        left = (iw - nw) // 2
        im = im.crop((left, 0, left + nw, ih))
    else:
        nh = int(iw / target)
        top = int((ih - nh) * 0.45)
        im = im.crop((0, top, iw, top + nh))
    max_w = 2200
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)), Image.LANCZOS)
    im.save(out, quality=90, optimize=True)
    return out


def kpi_rows(analysis: dict, d: dict) -> list[tuple[str, str, str]]:
    st = d["stats"]
    ind = analysis["indicators"]
    return [
        ("地上计容面积", f"{fmt_int(st['gfa_above_sqm'])} ㎡", f"≤ {fmt_int(ind['gfa_target_sqm'])} ㎡"),
        ("容积率", f"{st['far_actual']:.2f}", f"≤ {ind['far_max']:.2f}"),
        ("建筑密度", fmt_pct(st["coverage_ratio"]), f"≤ {fmt_pct(ind['coverage_max'])}"),
        ("绿地率（估算）", fmt_pct(st["green_ratio_est"]), f"≥ {fmt_pct(ind['green_min'])}"),
        ("建筑高度 / 层数", f"{st['max_height_m']:.1f}m / {st['max_floors']}F", f"≤ {ind['height_limit_m']:g}m"),
        ("机动车位", f"{st['parking_provided']} 辆", f"需求 {st['parking_demand']} 辆"),
    ]
