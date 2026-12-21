# -*- coding: utf-8 -*-
"""基础页面、模型设置与分步确认闸门（自检用例分区，由 selftest.py 统一调度）。"""
from __future__ import annotations

import json
import shutil

from .selftest_support import (Ctx, wait as _wait, req as _req, MOCK_MODEL, MOCK_VISION_MODEL, TEST_PROJECT, TEST_SECRET)
from .paths import MODELS_FILE


def part_basic(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("1. 基础页面与技能清单")
    code, health = _req(base, "GET", "/api/health")
    check("健康检查", code == 200 and health.get("ok"), str(health))
    code, skills = _req(base, "GET", "/api/skills")
    check("技能清单为 9 个小步骤", code == 200 and len(skills.get("skills", [])) == 9, str(len(skills.get("skills", []))))
    check("关键确认步骤已标记", sum(1 for s in skills.get("skills", []) if s.get("gate")) == 5)
    code, brief = _req(base, "GET", "/api/sample-brief")
    check("示例任务书可读取", code == 200 and "滨江" in brief.get("text", ""), str(brief)[:80])
    code, html = _req(base, "GET", "/")
    check("工作台页面可打开且带 AI 建议标识", code == 200 and "AI 建议（待确认）" in html.get("_raw", ""), "")
    code, js = _req(base, "GET", "/static/workbench_steps.js")
    check("前端步骤卡内含确认/否决交互", code == 200 and "确认并继续" in js.get("_raw", "") and "否决并停止" in js.get("_raw", ""), "")
    code, inbox = _req(base, "GET", "/api/inbox")
    check("待我确认收件箱接口可用", code == 200 and isinstance(inbox.get("confirms"), list), str(inbox)[:80])


def part_models(ctx: Ctx) -> None:
    base = ctx.base
    mock_port = ctx.mock_port
    check = ctx.check
    print("2. 模型设置：密钥只加密保存、测试连接")
    if ctx.project_dir.exists():
        shutil.rmtree(ctx.project_dir)
    # 清理同名自检模型
    code, old_models = _req(base, "GET", "/api/models")
    for m in old_models.get("models", []):
        if m.get("name") in (MOCK_MODEL, MOCK_VISION_MODEL):
            _req(base, "DELETE", f"/api/models/{m['id']}")
    code, created = _req(base, "POST", "/api/models", {
        "name": MOCK_MODEL, "kind": "text",
        "base_url": f"http://127.0.0.1:{mock_port}/v1",
        "model": "mock-model", "api_key": TEST_SECRET, "timeout": 15, "is_default": True,
    })
    ctx.model_id = (created.get("model") or {}).get("id", "")
    check("模型可保存", code == 200 and bool(ctx.model_id), str(created))
    pub_text = json.dumps(created, ensure_ascii=False)
    check("接口返回不含明文密钥", TEST_SECRET not in pub_text and created.get("model", {}).get("has_key") is True, "")
    raw_file = MODELS_FILE.read_text(encoding="utf-8") if MODELS_FILE.exists() else ""
    check("配置文件不含明文密钥", TEST_SECRET not in raw_file and "dpapi:" in raw_file, "")
    code, tested = _req(base, "POST", f"/api/models/{ctx.model_id}/test", {})
    res = tested.get("result") or {}
    check("模型连通测试通过", code == 200 and res.get("ok") is True and "连接正常" in res.get("reply", ""), str(tested))
    code, created_v = _req(base, "POST", "/api/models", {
        "name": MOCK_VISION_MODEL, "kind": "vision",
        "base_url": f"http://127.0.0.1:{mock_port}/v1",
        "model": "mock-vision", "api_key": TEST_SECRET, "timeout": 15, "is_default": True,
    })
    ctx.vision_model_id = (created_v.get("model") or {}).get("id", "")
    check("可保存看图模型（自检用）", code == 200 and bool(ctx.vision_model_id), str(created_v)[:100])


def part_gates(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("3. 项目与分步确认闸门（解析 → 确认 → 策略 → 确认 → 收尾）")
    code, created_p = _req(base, "POST", "/api/projects", {
        "name": "工作室自检项目", "use_sample": True, "folder": TEST_PROJECT,
    })
    check("可用示例任务书创建项目", code == 200 and created_p.get("project", {}).get("id") == TEST_PROJECT, str(created_p)[:120])
    check("初始成果标注为 AI 建议（待确认）", created_p.get("project", {}).get("final_label") == "AI 建议（待确认）", "")
    code, started = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/start", {"steps": ["parse", "strategy"], "workers": 2})
    task = started.get("task") or {}
    tid = task.get("id", "")
    check("任务可启动", code == 200 and bool(tid), str(started)[:120])
    task = _wait(base, tid, ("awaiting_confirmation", "failed"))
    check("解析完成后停下等确认（不自动进入下一步）", task.get("status") == "awaiting_confirmation" and task.get("pending_step") == "parse", f"{task.get('status')} / {task.get('pending_step')}")
    code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    parse_step = next((s for s in detail["project"]["steps"] if s["id"] == "parse"), {})
    check("解析结果带“AI 建议（待确认）”标签", parse_step.get("label") == "AI 建议（待确认）", str(parse_step.get("label")))
    code, op_card = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": "自检：解析结果请补充滨水步道宽度的依据。"})
    op_id = (op_card.get("card") or {}).get("id", "")
    code, op_disp = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}/dispatch", {"step_id": "parse"})
    check("意见可交给当前待确认步骤", code == 200 and bool((op_disp.get("step_notes") or {}).get("parse")), str(op_disp)[:90])
    code, s_card = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": "自检：策略阶段请把滨水步道写成主策略之一。"})
    s_op_id = (s_card.get("card") or {}).get("id", "")
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{s_op_id}/dispatch", {"step_id": "strategy"})
    code, approved = _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": "自检：同意解析结果"})
    check("确认接口可用", code == 200 and approved.get("task", {}).get("status") == "running", str(approved)[:120])
    task = _wait(base, tid, ("awaiting_confirmation", "failed"))
    check("仅推进到下一步并再次停下", task.get("status") == "awaiting_confirmation" and task.get("pending_step") == "strategy", f"{task.get('status')} / {task.get('pending_step')}")
    code, runs = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/step-runs")
    strat_run = (runs.get("runs") or {}).get("strategy") or {}
    check("运行对账：本步带上了画布要求", strat_run.get("requirement_count") == 1
          and any("滨水步道" in str(r.get("text")) for r in strat_run.get("requirements") or []), str(strat_run)[:120])
    check("运行对账：产出变化可核对", strat_run.get("status") == "done"
          and (strat_run.get("added", 0) + strat_run.get("updated", 0)) >= 1, str(strat_run.get("changed"))[:120])
    check("运行对账：要求清单落成可读文件", bool(strat_run.get("requirements_file")), str(strat_run.get("requirements_file")))
    code, bd_closed = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    closed_card = next((c for c in (bd_closed.get("cards") or []) if c.get("id") == op_id), {})
    code, notes_closed = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/step-notes")
    check("确认某一步后画布意见自动标为已解决", closed_card.get("status") == "resolved" and not (notes_closed.get("notes") or {}).get("parse"), str(closed_card)[:100])
    _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}")
    code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    steps_map = {s["id"]: s for s in detail["project"]["steps"]}
    check("已确认步骤变为“已确认（用户）”", steps_map["parse"]["label"] == "已确认（用户）", str(steps_map["parse"]["label"]))
    check("未确认的策略仍标“AI 建议（待确认）”", steps_map["strategy"]["label"] == "AI 建议（待确认）", str(steps_map["strategy"]["label"]))
    check("确认意见已留痕", "自检：同意解析结果" in steps_map["parse"].get("comment", ""), "")
    code, approved = _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": ""})
    task = _wait(base, tid, ("done", "failed"))
    check("全部完成后任务结束", task.get("status") == "done", str(task.get("status")))
    code, runs2 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/step-runs")
    check("确认后要求清单仍可对账", ((runs2.get("runs") or {}).get("strategy") or {}).get("requirement_count") == 1, str(runs2)[:100])
    if s_op_id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{s_op_id}")
    code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    check("全部完成但未最终确认时仍为 AI 建议", detail["project"]["final_label"] == "AI 建议（待确认）", "")
    code, final = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/confirm-final", {})
    check("用户确认后成果生效", code == 200 and final["project"]["final_label"] == "已确认（用户）", str(final)[:100])
    deliv_keys = [d["key"] for d in final["project"].get("deliverables", [])]
    check("成果预览链接已生成", "brief_md" in deliv_keys, str(deliv_keys))

    # 静态文件接口可访问成果
    if deliv_keys:
        url = next(d["url"] for d in final["project"]["deliverables"] if d["key"] == "brief_md")
        code, txt = _req(base, "GET", url)
        check("成果文件可通过工作台打开", code == 200 and len(txt.get("_raw", "")) > 20, str(code))


def part_route(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4. 选中感知路由：目标绑定、意图预览与低置信澄清")

    def _route(text, selection=None, action="", pending=False):
        body = {"text": text, "pending": pending, "action": action}
        if selection:
            body["selection"] = selection
        return _req(base, "POST", "/api/route", body)[1].get("route") or {}

    img_sel = {"kind": "card", "id": "bd-image-1", "type": "image", "label": "A 方案入口效果图",
               "role": "form", "count": 1}
    r = _route("这张图的立面太碎了", img_sel)
    check("选中卡片后目标绑定选中对象", r.get("target", {}).get("kind") == "card"
          and r.get("target", {}).get("label") == "A 方案入口效果图" and r.get("scope") == "card", str(r.get("target")))
    check("选中图片的意见带“引用这张图、不改原图”提示",
          r.get("intent") == "adjust" and "reference" in (r.get("risks") or []) and "candidate" in (r.get("risks") or []),
          str(r.get("risks")))
    r2 = _route("再简洁一些", img_sel)
    check("选中图片后的短句按“调整”处理", r2.get("action") == "opinion" and r2.get("intent") == "adjust", str(r2.get("action")))
    check("文本没关键词时沿用选中卡片的专业", r2.get("role") == "form" and "沿用选中对象" in r2.get("reason", ""),
          f"{r2.get('role')} / {r2.get('reason')}")
    r3 = _route("再简洁一些怎么看", img_sel)
    check("拿不准时给出两个意图候选且不擅自执行", len(r3.get("clarify") or []) == 2
          and {c.get("action") for c in r3.get("clarify") or []} == {"opinion", "chat"}, str(r3.get("clarify")))
    r4 = _route("哪个更好", {"kind": "card", "id": "", "type": "image", "label": "", "count": 2})
    check("框选两张比较：意图为比较、范围是选中组", r4.get("intent") == "compare" and r4.get("scope") == "selection",
          f"{r4.get('intent')} / {r4.get('scope')}")
    r5 = _route("再简洁一些怎么看", img_sel, action="chat")
    check("用户明确指定动作后不再弹澄清", r5.get("action") == "chat" and r5.get("clarify") == [], str(r5.get("clarify")))
    r6 = _route("帮我出一张入口效果图")
    check("无选中时目标为新卡片，并提示会产生生图费用",
          r6.get("action") == "image" and r6.get("target", {}).get("kind") == "new" and "cost" in (r6.get("risks") or []),
          str(r6.get("risks")))
    r7 = _route("确认，可以继续", {"kind": "step", "id": "step:parse", "type": "step", "label": "解读任务书",
                                 "step_id": "parse", "count": 1}, pending=True)
    check("有待确认步骤时目标为步骤并提示需要确认",
          r7.get("action") == "confirm" and r7.get("scope") == "step" and "gate" in (r7.get("risks") or []),
          f"{r7.get('action')} / {r7.get('risks')}")


def part_overrides(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("3b. 文字成果可人工修改/覆盖，AI 重跑不静默覆盖，且可恢复原版")
    code, ovlist = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/overrides")
    ov_items = ovlist.get("items") or []
    brief_item = next((x for x in ov_items if x.get("key") == "brief_md"), None)
    check("文字成果列表可读取", code == 200 and brief_item is not None and brief_item.get("has_original"), str(ovlist)[:100])
    code, orig = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/overrides/brief_md")
    orig_text = (orig.get("item") or {}).get("content", "")
    check("可读取 AI 原版内容", code == 200 and len(orig_text) > 20, str(len(orig_text)))
    manual_text = "主创手动修改：优先核对退线与限高（自检）。\n" + orig_text[:40]
    code, saved_ov = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/overrides/brief_md", {"content": manual_text})
    sitem = saved_ov.get("item") or {}
    check("可保存人工修改并标为已确认（用户）", code == 200 and sitem.get("has_override") and sitem.get("label") == "已确认（用户）", str(saved_ov)[:100])
    code, detail2 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    dm = next((d for d in detail2.get("project", {}).get("deliverables", []) if d.get("key") == "brief_md"), {})
    check("成果预览优先指向用户覆盖版本", dm.get("overridden") is True and "/studio/overrides/brief_md.md" in dm.get("url", ""), str(dm)[:100])
    code, ov_file = _req(base, "GET", dm.get("url", ""))
    check("覆盖文件可打开且包含用户修改", code == 200 and "主创手动修改" in ov_file.get("_raw", ""), str(code))
    code, reverted = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/overrides/brief_md")
    ritem = reverted.get("item") or {}
    check("可恢复 AI 原版", code == 200 and ritem.get("has_override") is False and ritem.get("original_url", "").endswith("analysis/brief_analysis.md"), str(ritem)[:100])
    code, detail3 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    dm3 = next((d for d in detail3.get("project", {}).get("deliverables", []) if d.get("key") == "brief_md"), {})
    check("恢复后预览回到 AI 原版", dm3.get("overridden") is False and "/analysis/brief_analysis.md" in dm3.get("url", ""), str(dm3)[:100])
