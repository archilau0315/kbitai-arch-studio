"""示例插件：建筑图纸交付清单。只读检查项目成果文件，输出一份通俗自检清单，供主创参考。"""
from __future__ import annotations

from pathlib import Path

CHECKS = [
    ("任务书解读", ["analysis/brief_analysis.md"]),
    ("设计策略说明", ["strategy/strategy.md"]),
    ("主创讨论纪要", ["workshop/discussion.md"]),
    ("方案比选说明", ["comparison/comparison.md"]),
    ("比选图表", ["comparison/comparison_chart.png"]),
    ("汇报 PPT", ["presentation/design_report.pptx"]),
    ("HTML 成果页", ["presentation/report.html"]),
    ("无限画布成果", ["canvas/index.html"]),
    ("方案图纸与效果图", ["directions/*/manifest.json"]),
    ("演示视频", ["directions/*/film/film.json"]),
]


def _exists(root: Path, pattern: str) -> bool:
    if any(ch in pattern for ch in "*?["):
        return any(p.exists() and p.stat().st_size > 0 for p in root.glob(pattern))
    p = root / pattern
    return p.exists() and p.stat().st_size > 0


def run(context: dict) -> str:
    raw_root = str(context.get("project_root") or "").strip()
    if not raw_root:
        return "没有拿到项目目录，无法核对。请确认已选择项目。"
    root = Path(raw_root)
    name = context.get("project_name") or context.get("project_id") or "本项目"
    lines = [f"交付自检清单 —— {name}", "说明：以下由示例插件按项目目录自动核对，仅供主创参考，不代表审批结论。"]
    missing = 0
    for idx, (label, patterns) in enumerate(CHECKS, 1):
        ok = any(_exists(root, pat) for pat in patterns)
        if not ok:
            missing += 1
        lines.append(f"{idx}. {label}：{'已有' if ok else '暂缺'}")
    lines.append("")
    if missing:
        lines.append(f"小结：还有 {missing} 项暂缺，可回到“工作台”按步骤继续生成或确认。")
    else:
        lines.append("小结：各项成果均已出现，请继续核对内容质量与确认状态（最终由主创拍板）。")
    return "\n".join(lines)
