"""技能清单：把 V1 全流程登记成可单独调用的 9 个小步骤（大技能套小技能）。"""
from __future__ import annotations

import sys
from pathlib import Path

from .paths import ARCH_SCRIPT, SKILL_ROOT

PY = sys.executable or "python"

SKILLS = [
    {
        "id": "parse", "name": "解读任务书", "order": 1, "gate": True,
        "desc": "读取任务书，提取用地、面积、退线、停车、功能与待确认问题。",
        "needs_model": False, "outputs": ["analysis/brief_analysis.json", "analysis/brief_analysis.md"],
    },
    {
        "id": "strategy", "name": "推导设计策略", "order": 2, "gate": True,
        "desc": "结合知识库形成愿景、定位、核心矛盾、策略支柱与空间框架。",
        "needs_model": False, "outputs": ["strategy/strategy.json", "strategy/strategy.md"],
    },
    {
        "id": "workshop", "name": "主创讨论与方向", "order": 3, "gate": True,
        "desc": "模拟多专业角色开展多轮讨论，形成 2~3 个差异化设计方向。",
        "needs_model": False, "outputs": ["workshop/workshop.json", "workshop/discussion.md"],
    },
    {
        "id": "design", "name": "方案体量、指标与比选", "order": 4, "gate": True,
        "desc": "生成各方向体量，精确核算指标、12 项合规校核并加权比选。",
        "needs_model": False, "outputs": ["comparison/comparison.json", "comparison/comparison.md"],
    },
    {
        "id": "draw", "name": "图纸与效果图", "order": 5, "gate": False,
        "desc": "自动绘制总平面、各层平面、立面、剖面、鸟瞰与关键空间效果图。",
        "needs_model": False, "outputs": ["directions/*/manifest.json"],
    },
    {
        "id": "film", "name": "演示视频", "order": 6, "gate": False,
        "desc": "为每个方案生成带字幕的 1080P 概念演示视频。",
        "needs_model": False, "outputs": ["directions/*/film/film.json"],
    },
    {
        "id": "present", "name": "汇报文件", "order": 7, "gate": True,
        "desc": "汇总 PPTX、离线 HTML 成果页与汇报素材。",
        "needs_model": False, "outputs": ["presentation/design_report.pptx", "presentation/report.html"],
    },
    {
        "id": "canvas", "name": "无限画布成果", "order": 8, "gate": False,
        "desc": "把全过程与成果铺到无限画布，供查看、拖拽与标注。",
        "needs_model": False, "outputs": ["canvas/index.html"],
    },
    {
        "id": "check", "name": "交付完整性检查", "order": 9, "gate": False,
        "desc": "逐项核对全部交付物是否齐全，给出通过清单。",
        "needs_model": False, "outputs": [],
    },
]

SKILL_MAP = {s["id"]: s for s in SKILLS}
GATE_STEPS = {s["id"] for s in SKILLS if s["gate"]}

LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"
LABEL_REJECTED = "已否决（用户）"
LABEL_FAILED = "执行失败（未完成）"
LABEL_RUNNING = "AI 正在执行"
LABEL_NOT_STARTED = "未开始"


def list_skills() -> list[dict]:
    """返回技能清单（含 V1 版本与文件是否存在）。"""
    return [
        {
            **s,
            "title": f"{s['order']:02d} · {s['name']}",
            "status": "enabled",
            "engine": "V1 本地引擎（离线可运行）",
            "available": ARCH_SCRIPT.exists(),
        }
        for s in SKILLS
    ]


def output_exists(project_dir: Path, pattern: str) -> bool:
    if not pattern:
        return False
    if any(ch in pattern for ch in "*?["):
        return any(p.exists() and p.stat().st_size > 0 for p in project_dir.glob(pattern))
    p = project_dir / pattern
    return p.exists() and p.stat().st_size > 0


def step_has_output(project_dir: Path, step_id: str) -> bool:
    outputs = SKILL_MAP.get(step_id, {}).get("outputs", [])
    return any(output_exists(project_dir, o) for o in outputs)


def build_command(project_dir: Path, step_id: str, project_name: str, brief_file: Path | None, workers: int = 3) -> list[str]:
    """把界面点击转换成调用 V1 命令行的一组参数。"""
    base = [PY, str(ARCH_SCRIPT), step_id, str(project_dir)]
    if step_id == "parse":
        if brief_file and brief_file.exists():
            base += ["--brief", str(brief_file)]
        if project_name:
            base += ["--name", project_name]
    elif step_id == "workshop":
        base += ["--rounds", "3", "--directions", "3"]
    elif step_id == "draw":
        base += ["--workers", str(max(1, min(int(workers or 3), 6)))]
    elif step_id == "present":
        base += ["--workers", str(max(1, min(int(workers or 2), 4)))]
    return base


def skill_info(step_id: str) -> dict:
    return SKILL_MAP.get(step_id, {})
