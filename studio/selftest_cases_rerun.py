# -*- coding: utf-8 -*-
"""重跑前的影响范围：接口只读、说清保留什么、前端两处入口都先拦一道（自检用例分区）。"""
from __future__ import annotations

from .selftest_support import Ctx, req as _req, TEST_PROJECT


def part_rerun_impact(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4n. 重跑前的影响范围：先报会动什么、你的东西保留多少")
    code, before = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    count_before = len(before.get("cards") or [])
    code, d = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/steps/draw/rerun-impact")
    check("影响范围接口可用", code == 200 and bool((d.get("step") or {}).get("id")), f"{code}/{d.get('error', '')}")
    check("给出这一步的名字", code == 200 and bool((d.get("step") or {}).get("name")), str((d.get("step") or {}).get("name")))
    c = d.get("counts") or {}
    check("报出会碰到的成果与你保留的数量",
          code == 200 and all(k in c for k in ("outputs", "outputs_manual", "cards", "cards_edited", "cards_merged", "candidates_pending")),
          str(sorted(c.keys())))
    check("拦住时给出原因字段", code == 200 and isinstance(d.get("blocked"), str), str(d.get("blocked"))[:40])
    code, after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    check("只看不写：看完画布卡片没有变化", code == 200 and len(after.get("cards") or []) == count_before, f"{count_before}->{len(after.get('cards') or [])}")
    code, bad = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/steps/not-a-step/rerun-impact")
    check("没有的步骤直接拒绝", code == 400, str(bad.get("error", ""))[:40])
    code, wb = _req(base, "GET", "/static/workbench.js")
    check("工作台重跑入口先问影响范围", code == 200 and "askRerun(" in str(wb.get("_raw") or ""), str(code))
    code, bf = _req(base, "GET", "/static/board_flow.js")
    check("画布重跑入口先问影响范围", code == 200 and "askRerun(" in str(bf.get("_raw") or ""), str(code))
    code, js = _req(base, "GET", "/static/rerun_impact.js")
    raw = str(js.get("_raw") or "")
    check("确认弹层有取消与确认两个按钮", code == 200 and "rerun-cancel" in raw and "rerun-ok" in raw and "rerun-impact" in raw, str(code))
    code, dict_js = _req(base, "GET", "/static/i18n_dict_board.js")
    raw = str(dict_js.get("_raw") or "")
    check("影响范围文案中英双语", "先不重跑" in raw and "Not now" in raw and "确认重跑这一步" in raw, str(code))
