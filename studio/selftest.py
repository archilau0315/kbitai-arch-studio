# -*- coding: utf-8 -*-
"""阶段 1 自检：验证本地工作室接口、模型加密、分步确认闸门与“AI 建议”标识。

运行：python -m studio.selftest
用例按分区拆分在同目录的 selftest_cases_*.py，基础设施在 selftest_support.py。
"""
from __future__ import annotations

import shutil
import threading
from http.server import ThreadingHTTPServer

from .paths import PROJECTS_DIR
from .selftest_cases_assets import part_aigen, part_refcards, part_templates
from .selftest_cases_collab import part_board, part_candidates, part_downstream, part_intents, part_links, part_minutes, part_resume, part_roles, part_stale, part_step_rerun, part_vision
from .selftest_cases_compose import part_board_arrows, part_board_compose, part_board_history, part_board_merge, part_board_mobile, part_board_receipt, part_board_redraw, part_board_region, part_board_ux, part_board_zoom
from .selftest_cases_core import part_basic, part_gates, part_models, part_overrides, part_route
from .selftest_cases_inbox import part_inbox
from .selftest_cases_gesture import part_gesture
from .selftest_cases_rerun import part_rerun_impact
from .selftest_cases_snapshot import part_rerun_snapshot
from .selftest_cases_theme import part_theme
from .selftest_cases_lineage import part_board_assets, part_board_batch, part_board_output, part_board_refcard, part_board_skill, part_board_template, part_board_tpldraft, part_lineage
from .selftest_cases_kb import (
    part_board_plugins,
    part_kb,
    part_kb_folders,
    part_kb_images,
    part_models_cleanup,
    part_plugins,
    part_skill_factory,
)
from .selftest_support import MOCK_IMAGE_MODEL, MOCK_MODEL, MOCK_VISION_MODEL, TEST_PROJECT, Ctx, MockLLM, req
from .server import create_server

# 用例执行顺序：前面的分区会为后面的分区准备素材（如模板重排依赖已上传图片）
PART_ORDER = (
    part_basic,
    part_models,
    part_gates,
    part_step_rerun,
    part_links,
    part_downstream,
    part_stale,
    part_resume,
    part_inbox,
    part_route,
    part_overrides,
    part_refcards,
    part_aigen,
    part_templates,
    part_roles,
    part_intents,
    part_board,
    part_board_compose,
    part_board_region,
    part_board_arrows,
    part_board_zoom,
    part_board_receipt,
    part_board_redraw,
    part_board_history,
    part_board_ux,
    part_board_mobile,
    part_board_merge,
    part_rerun_impact,
    part_gesture,
    part_rerun_snapshot,
    part_theme,
    part_candidates,
    part_lineage,
    part_board_assets,
    part_board_template,
    part_board_skill,
    part_board_output,
    part_board_refcard,
    part_board_tpldraft,
    part_board_batch,
    part_minutes,
    part_vision,
    part_kb,
    part_kb_folders,
    part_kb_images,
    part_skill_factory,
    part_plugins,
    part_board_plugins,
    part_models_cleanup,
)


def run() -> int:
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            passed.append(name)
            print(f"  ✓ {name}")
        else:
            failed.append((name, detail))
            print(f"  ✗ {name} {detail}")

    mock = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    mock_port = mock.server_address[1]
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    server = create_server("127.0.0.1", 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ctx = Ctx(
        base=f"http://127.0.0.1:{port}",
        mock_port=mock_port,
        project_dir=PROJECTS_DIR / TEST_PROJECT,
        check=check,
    )

    try:
        for part in PART_ORDER:
            part(ctx)
    except Exception as exc:  # noqa: BLE001
        failed.append(("自检异常", repr(exc)))
        print(f"  ✗ 自检异常：{exc}")
    finally:
        _cleanup(ctx, server, mock)

    print(f"\n阶段 1 自检：通过 {len(passed)} 项，失败 {len(failed)} 项")
    if failed:
        for name, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print("阶段 1 自检通过 ✓")
    return 0


def _cleanup(ctx: Ctx, server, mock) -> None:
    """收尾：删掉本次自检产生的模型、知识、技能、模板与临时项目，避免污染工作台。"""
    base = ctx.base
    try:
        if ctx.model_id:
            req(base, "DELETE", f"/api/models/{ctx.model_id}")
        if ctx.vision_model_id:
            req(base, "DELETE", f"/api/models/{ctx.vision_model_id}")
        cur_models = req(base, "GET", "/api/models")[1].get("models", [])
        for m in cur_models:
            if m.get("name") in (MOCK_MODEL, MOCK_VISION_MODEL, MOCK_IMAGE_MODEL):
                req(base, "DELETE", f"/api/models/{m['id']}")
        if ctx.kb_entry_id:
            req(base, "DELETE", f"/api/kb/entries/{ctx.kb_entry_id}")
        kb_cur = req(base, "GET", "/api/kb")[1]
        for e in kb_cur.get("entries", []):
            if str(e.get("title", "")).startswith("自检"):
                req(base, "DELETE", f"/api/kb/entries/{e['id']}")
        for f in sorted(kb_cur.get("folders", []), key=lambda x: 1 if x.get("parent_id") else 0, reverse=True):
            if str(f.get("name", "")).startswith("自检"):
                req(base, "DELETE", f"/api/kb/folders/{f['id']}")
        for d in kb_cur.get("drafts", []):
            if d.get("source") == "自检资料" or str(d.get("title", "")).startswith("自检"):
                req(base, "DELETE", f"/api/kb/drafts/{d['id']}")
        if ctx.custom_skill_id:
            req(base, "DELETE", f"/api/skill-factory/custom/{ctx.custom_skill_id}")
        sf_cur = req(base, "GET", "/api/skill-factory")[1]
        for d in sf_cur.get("drafts", []):
            if "自检" in str(d.get("name", "")):
                req(base, "DELETE", f"/api/skill-factory/drafts/{d['id']}")
        for s in sf_cur.get("custom", []):
            if "自检" in str(s.get("name", "")):
                req(base, "DELETE", f"/api/skill-factory/custom/{s['id']}")
        if ctx.template_id:
            req(base, "DELETE", f"/api/templates/confirmed/{ctx.template_id}")
        if ctx.tpl_app_id:
            req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{ctx.tpl_app_id}")
        for _aid in ctx.extra_app_ids:
            req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{_aid}")
        tpl_cur = req(base, "GET", "/api/templates")[1]
        for d in tpl_cur.get("drafts", []):
            if "自检" in str(d.get("name", "")):
                req(base, "DELETE", f"/api/templates/drafts/{d['id']}")
        for c in tpl_cur.get("confirmed", []):
            if "自检" in str(c.get("name", "")):
                req(base, "DELETE", f"/api/templates/confirmed/{c['id']}")
    except Exception:
        pass
    server.shutdown()
    server.server_close()
    mock.shutdown()
    mock.server_close()
    if ctx.project_dir.exists():
        shutil.rmtree(ctx.project_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(run())
