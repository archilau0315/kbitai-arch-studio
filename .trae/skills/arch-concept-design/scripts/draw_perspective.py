"""关键空间人视效果图入口；基础画法见 persp_kit，场景见 persp_scene_*。

对外仍暴露 SCENES 与 draw_perspective，drawings.py 无需改动。
"""
from __future__ import annotations

from pathlib import Path

from persp_kit import PW, PH, caption
from persp_scene_courtyard import scene_courtyard
from persp_scene_entrance import scene_entrance
from persp_scene_extra import scene_signature
from svg_kit import SVG, rect


# ---------------------------------------------------------------------------
# 对外入口
# ---------------------------------------------------------------------------
SCENES = [
    ("01", "rendering_01_entrance", "主入口广场 · 人视", lambda d, a, p, s: scene_entrance(d, a, p, s), "入口广场 · 城市界面 · 公共客厅"),
    ("02", "rendering_02_courtyard", "中央庭院 · 人视", lambda d, a, p, s: scene_courtyard(d, a, p, s), "庭院 / 下沉花园 / 创意主街"),
    ("03", "rendering_03_signature", "滨水步道 / 空中露台 · 场景", lambda d, a, p, s: scene_signature(d, a, p, s), "滨水黄昏 / 云端露台 / 创意夜市"),
]


def draw_perspective(direction: dict, analysis: dict, pal: dict, scene_key: str, out_svg: Path) -> Path:
    direction = dict(direction)
    direction["_project_name"] = analysis["meta"]["project_name"]
    scene = next((s for s in SCENES if s[1] == scene_key), SCENES[0])
    svg = SVG(PW, PH)
    svg.add(rect(0, 0, PW, PH, fill=pal["paper"]))
    scene[3](direction, analysis, pal, svg)
    num, _, title, _, subtitle = scene
    arch = direction["archetype"]
    if scene_key == "rendering_02_courtyard":
        title = {"courtyard": "中央水院 · 人视", "staggered": "下沉花园 · 人视", "cluster": "创意主街 · 人视"}.get(arch, title)
        subtitle = {"courtyard": "四水归堂 · 檐下日常", "staggered": "双翼之间的共享客厅", "cluster": "街巷烟火 · 市集日常"}.get(arch, subtitle)
    elif scene_key == "rendering_03_signature":
        title = {"courtyard": "滨水步道 · 黄昏", "staggered": "云端露台 · 金色时刻", "cluster": "创意夜市 · 华灯初上"}.get(arch, title)
        subtitle = {"courtyard": "城市与水岸的柔软过渡", "staggered": "层层叠台 · 城市看台", "cluster": "可漫步、可停留的创意街区"}.get(arch, subtitle)
    dark = scene_key == "rendering_03_signature" and arch in ("courtyard", "cluster")
    caption(svg, num, title, subtitle, direction, pal, dark=dark)
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    svg.save(out_svg)
    return out_svg
