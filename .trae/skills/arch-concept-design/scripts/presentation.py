"""汇报文件编排：生成分析图 → PPTX → 离线 HTML 成果页，并写出汇报清单。"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import init_project, now_iso, set_phase, write_json
from draw_diagrams import generate_diagrams
from pres_html import build_html
from pres_ppt import build_pptx


def build_presentation(project_dir: str | Path, workers: int = 2, progress=None) -> dict:
    root = init_project(project_dir)
    if progress:
        progress("生成 / 更新分析图与比选图表…")
    dman = generate_diagrams(root, render=True, workers=workers)
    html_info = build_html(root, progress=progress)
    ppt_info = build_pptx(root, progress=progress)
    manifest = {
        "generated_at": now_iso(),
        "pptx": ppt_info,
        "html": html_info,
        "diagrams": dman,
        "assets": "presentation/assets/",
        "pages": ppt_info.get("slides", 0),
    }
    out = root / "presentation" / "manifest.json"
    write_json(out, manifest)
    set_phase(root, "presentation", "done" if ppt_info.get("ok") else "warn",
              [str(root / "presentation" / "design_report.pptx"), str(root / "presentation" / "report.html")],
              f"PPT {ppt_info.get('slides', 0)} 页（{'校验通过' if ppt_info.get('ok') else '校验失败'}）+ HTML 成果页")
    return manifest


def present_command(args: argparse.Namespace) -> int:
    m = build_presentation(args.project_dir, workers=getattr(args, "workers", 2), progress=print)
    print(f"PPTX：{m['pptx'].get('file')} · {m['pptx'].get('slides')} 页 · {m['pptx'].get('size_mb')}MB · 校验 {'通过' if m['pptx'].get('ok') else '失败'}")
    if m["pptx"].get("errors"):
        for e in m["pptx"]["errors"]:
            print("  错误：", e)
    print(f"HTML：{m['html']['file']} · {m['html']['size_kb']}KB")
    return 0 if m["pptx"].get("ok") else 1


if __name__ == "__main__":
    import sys
    ap = argparse.ArgumentParser()
    ap.add_argument("project_dir", nargs="?", default=".")
    ap.add_argument("--workers", type=int, default=2)
    raise SystemExit(present_command(ap.parse_args()))
