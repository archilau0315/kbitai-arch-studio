"""把汇报内容装配为标准化 PPTX（封面 → 目录 → 解读/策略/讨论 → 三案 → 比选 → 封底）。"""
from __future__ import annotations

import shutil
from pathlib import Path

from pres_common import prepare_assets
from pres_ppt_dir import (
    slide_divider, slide_elevations, slide_generation, slide_kpi, slide_narrative, slide_plans,
    slide_render1, slide_render2, slide_section, slide_site_plan,
)
from pres_ppt_intro import (
    slide_brief, slide_closing, slide_comparison, slide_cover, slide_knowledge, slide_next,
    slide_overview, slide_site, slide_strategy, slide_toc, slide_workshop,
)
from pres_ppt_kit import Deck
from pptx_native import validate_pptx


def build_pptx(root: str | Path, progress=None) -> dict:
    root = Path(root)
    data = prepare_assets(root)
    proj = data["analysis"]["meta"]["project_name"]
    deck = Deck(data, title=f"{proj} · 建筑概念方案设计")
    chapters: dict[str, int] = {}

    slide_cover(deck)
    chapters["01"] = len(deck.pptx.slides) + 1
    slide_brief(deck)
    chapters["02"] = len(deck.pptx.slides) + 1
    slide_site(deck)
    chapters["03"] = len(deck.pptx.slides) + 1
    slide_strategy(deck)
    slide_knowledge(deck)
    chapters["04"] = len(deck.pptx.slides) + 1
    slide_workshop(deck)
    slide_overview(deck)

    chapter_names = {5: "05", 6: "06", 7: "07"}
    for i, d in enumerate(data["ranked"][:3]):
        cn = chapter_names.get(5 + i, f"{5 + i:02d}")
        chapters[cn] = len(deck.pptx.slides) + 1
        if progress:
            progress(f"排版方案章节 {d['id']} {d['name']}")
        slide_divider(deck, d, 5 + i)
        slide_narrative(deck, d)
        slide_generation(deck, d)
        slide_site_plan(deck, d)
        slide_plans(deck, d)
        slide_elevations(deck, d)
        slide_section(deck, d)
        slide_render1(deck, d)
        slide_render2(deck, d)
        slide_kpi(deck, d)

    chapters["08"] = len(deck.pptx.slides) + 1
    slide_comparison(deck)
    slide_next(deck)
    slide_closing(deck)

    # 目录（插到封面后，页码按最终位置计算）
    dir_names = " / ".join(f"{d['id']} {d['name']}" for d in data["ranked"][:3])
    entries = [
        {"no": "01", "title": "项目解读", "desc": "任务书指标、功能配比与目标定位", "page": chapters["01"] + 1},
        {"no": "02", "title": "场地条件", "desc": "城市界面、景观资源与约束条件", "page": chapters["02"] + 1},
        {"no": "03", "title": "知识依据与策略", "desc": "知识库引用、策略框架与空间结构", "page": chapters["03"] + 1},
        {"no": "04", "title": "主创讨论与总览", "desc": "三轮推演、方向生成与三案总览", "page": chapters["04"] + 1},
        {"no": "05", "title": f"方案 {data['ranked'][0]['id']} · {data['ranked'][0]['name']}", "desc": "概念、图纸、效果图、视频与合规校核", "page": chapters["05"] + 1},
        {"no": "06", "title": f"方案 {data['ranked'][1]['id']} · {data['ranked'][1]['name']}" if len(data["ranked"]) > 1 else "备选方案", "desc": "概念、图纸、效果图、视频与合规校核", "page": chapters["06"] + 1},
        {"no": "07", "title": f"方案 {data['ranked'][2]['id']} · {data['ranked'][2]['name']}" if len(data["ranked"]) > 2 else "备选方案", "desc": "概念、图纸、效果图、视频与合规校核", "page": chapters["07"] + 1},
        {"no": "08", "title": "比选结论与下一步", "desc": "综合评分、推荐结论与深化工作路线", "page": chapters["08"] + 1},
    ]
    toc = slide_toc(deck, entries)
    toc_meta = deck.meta.pop()
    deck.pptx.slides.pop()
    deck.pptx.slides.insert(1, toc)
    deck.meta.insert(1, toc_meta)

    deck.finalize_footers(proj)
    out = root / "presentation" / "design_report.pptx"
    out.parent.mkdir(parents=True, exist_ok=True)
    deck.pptx.save(out)
    report = validate_pptx(out)
    report["file"] = "presentation/design_report.pptx"
    report["size_mb"] = round(out.stat().st_size / 1024 / 1024, 2)
    if progress:
        progress(f"PPT 生成完成：{report['slides']} 页，{report['media']} 张媒体，{report['size_mb']}MB，校验 {'通过' if report['ok'] else '失败'}")
    return report


if __name__ == "__main__":
    import sys
    r = build_pptx(sys.argv[1] if len(sys.argv) > 1 else ".", progress=print)
    print(r)
