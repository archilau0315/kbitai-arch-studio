# -*- coding: utf-8 -*-
"""角色卡、主创约束、协作画布、纪要与看图（自检用例分区，由 selftest.py 统一调度）。"""
from __future__ import annotations

import json
import os

from PIL import Image

from . import tasks
from .paths import PROJECTS_DIR
from .selftest_support import Ctx, req as _req, wait as _wait, TEST_PROJECT, TINY_PNG_DATAURL

RERUN_PROJECT = "selftest-rerun"
LINKS_PROJECT = "selftest-links"
DOWN_PROJECT = "selftest-downstream"
STALE_PROJECT = "selftest-stale"
RESUME_PROJECT = "selftest-resume"


def part_step_rerun(ctx: Ctx) -> None:
    """单步重跑：任务跑完并确认后，可只重跑某一步，跑完回到待确认并重新对账。"""
    base = ctx.base
    check = ctx.check
    print("3c. 单步重跑：带上当前画布要求重跑一步，跑完回到待确认并重新对账")
    _req(base, "DELETE", f"/api/projects/{RERUN_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {"name": "自检单步重跑", "use_sample": True, "folder": RERUN_PROJECT})
    check("可创建单步重跑用项目", code == 200 and (created.get("project") or {}).get("id") == RERUN_PROJECT, str(created)[:100])
    task = (_req(base, "POST", f"/api/projects/{RERUN_PROJECT}/start", {"steps": ["parse"], "workers": 2})[1] or {}).get("task") or {}
    tid = task.get("id", "")
    task = _wait(base, tid, ("awaiting_confirmation", "failed"))
    check("单步任务先跑到待确认", task.get("status") == "awaiting_confirmation" and task.get("pending_step") == "parse", str(task.get("status")))
    code, card = _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/board/cards", {"text": "自检：重跑前请把退线要求写清楚。"})
    cid = (card.get("card") or {}).get("id", "")
    _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/board/cards/{cid}/dispatch", {"step_id": "parse"})
    code, blocked = _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/steps/parse/rerun", {})
    check("等待确认时不允许重跑单步", code != 200 and "确认" in str(blocked), str(blocked)[:100])
    _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": ""})
    _wait(base, tid, ("done", "failed"))
    code, before = _req(base, "GET", f"/api/projects/{RERUN_PROJECT}/step-runs")
    check("确认后画布意见已清空（重跑不会重复带上）",
          ((before.get("runs") or {}).get("parse") or {}).get("requirement_count") == 0, str(before)[:100])
    code, rerun = _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/steps/parse/rerun", {})
    new_task = rerun.get("task") or {}
    rid = new_task.get("id", "")
    check("可单步重跑且只跑这一步", code == 200 and (new_task.get("steps") or []) == ["parse"], str(rerun)[:110])
    task2 = _wait(base, rid, ("awaiting_confirmation", "failed"))
    check("重跑完成后回到待确认", task2.get("status") == "awaiting_confirmation" and task2.get("pending_step") == "parse",
          str(task2.get("status")))
    code, after = _req(base, "GET", f"/api/projects/{RERUN_PROJECT}/step-runs")
    rec = (after.get("runs") or {}).get("parse") or {}
    check("重跑后重新对账（记录已刷新）",
          rec.get("status") == "done" and rec.get("task_id") == rid and rec.get("requirement_count") == 0, str(rec)[:120])
    code, detail = _req(base, "GET", f"/api/projects/{RERUN_PROJECT}")
    parse_step = next((s for s in detail["project"]["steps"] if s["id"] == "parse"), {})
    check("重跑后该步回到“AI 建议（待确认）”", parse_step.get("label") == "AI 建议（待确认）", str(parse_step.get("label")))
    code, canvas = _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/steps/parse/to-canvas", {})
    card = canvas.get("card") or {}
    check("可把本次变化放到画布", code == 200 and card.get("type") == "plugin" and "运行对账" in str(card.get("label")),
          str(canvas)[:110])
    code, blocked2 = _req(base, "POST", f"/api/projects/{RERUN_PROJECT}/steps/strategy/to-canvas", {})
    check("没跑过的步骤不能放变化卡", code != 200, str(blocked2)[:90])
    _req(base, "POST", f"/api/tasks/{rid}/reject", {"comment": "自检结束"})
    _req(base, "DELETE", f"/api/projects/{RERUN_PROJECT}")


def part_links(ctx: Ctx) -> None:
    """依赖连线：类型对不上、重复、自连、成环都要挡下；额外依赖可加可删，流程自带不能删。"""
    base = ctx.base
    check = ctx.check
    print("3d. 依赖连线：类型化端口、连接校验与循环检测")
    _req(base, "DELETE", f"/api/projects/{LINKS_PROJECT}")
    code, created = _req(base, "POST", "/api/projects",
                         {"name": "自检依赖连线", "use_sample": True, "folder": LINKS_PROJECT})
    check("可创建依赖连线用项目",
          code == 200 and (created.get("project") or {}).get("id") == LINKS_PROJECT, str(created)[:100])
    code, view = _req(base, "GET", f"/api/projects/{LINKS_PROJECT}/board")
    data = view.get("links") or {}
    design = next((n for n in data.get("nodes") or [] if n.get("ref") == "design"), {})
    check("画布带上端口与流程自带依赖",
          code == 200 and (design.get("ports") or {}).get("out", {}).get("id") == "scheme"
          and any(l.get("fixed") for l in data.get("links") or []), str(design)[:120])
    code, bad = _req(base, "POST", f"/api/projects/{LINKS_PROJECT}/links",
                     {"from": "step:parse", "to": "step:design"})
    check("类型对不上的连接被挡下", code != 200 and "接不上" in str(bad), str(bad)[:120])
    code, same = _req(base, "POST", f"/api/projects/{LINKS_PROJECT}/links",
                      {"from": "step:design", "to": "step:design"})
    check("不能把一步连到它自己", code != 200 and "自己" in str(same), str(same)[:110])
    code, dup = _req(base, "POST", f"/api/projects/{LINKS_PROJECT}/links",
                     {"from": "step:design", "to": "step:draw"})
    check("重复的连接被挡下", code != 200 and "已经" in str(dup), str(dup)[:110])
    code, good = _req(base, "POST", f"/api/projects/{LINKS_PROJECT}/links",
                      {"from": "step:film", "to": "step:present"})
    link = good.get("link") or {}
    check("类型对得上的连接可以加上",
          code == 200 and link.get("type") == "film" and link.get("fixed") is False, str(good)[:120])
    code, cyc = _req(base, "POST", f"/api/projects/{LINKS_PROJECT}/links",
                     {"from": "step:design", "to": "step:workshop"})
    check("会造成循环的连接被挡下", code != 200 and "循环" in str(cyc), str(cyc)[:120])
    code, cut = _req(base, "DELETE", f"/api/projects/{LINKS_PROJECT}/links/{link.get('id')}")
    extra = [l for l in cut.get("links") or [] if not l.get("fixed")]
    check("自己加的依赖可以断开", code == 200 and not extra, str(extra)[:110])
    code, fixed = _req(base, "DELETE", f"/api/projects/{LINKS_PROJECT}/links/flow:design-draw")
    check("流程自带的依赖不能删", code != 200 and "自带" in str(fixed), str(fixed)[:110])
    _req(base, "DELETE", f"/api/projects/{LINKS_PROJECT}")


def part_downstream(ctx: Ctx) -> None:
    """下游范围执行：范围由依赖图决定；确认点照常停下；任务在跑时不能再起。"""
    base = ctx.base
    check = ctx.check
    print("3e. 下游范围执行：按依赖图算范围")
    _req(base, "DELETE", f"/api/projects/{DOWN_PROJECT}")
    code, created = _req(base, "POST", "/api/projects",
                         {"name": "自检下游范围", "use_sample": True, "folder": DOWN_PROJECT})
    check("可创建下游范围用项目",
          code == 200 and (created.get("project") or {}).get("id") == DOWN_PROJECT, str(created)[:100])
    code, first = _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/steps/parse/downstream", {})
    task = first.get("task") or {}
    tid = task.get("id")
    check("从第一步往下跑覆盖全部九步",
          code == 200 and task.get("steps") == ["parse", "strategy", "workshop", "design", "draw",
                                                "film", "present", "canvas", "check"], str(task.get("steps")))

    stopped = _wait(base, tid, ("awaiting_confirmation", "failed"), 90) if tid else {}
    check("下游范围会在确认点停下等确认",
          stopped.get("status") == "awaiting_confirmation" and stopped.get("pending_step") == "parse",
          str(stopped)[:160])
    code, busy = _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/steps/film/downstream", {})
    check("等确认时不能再起下游范围", code != 200 and "确认" in str(busy), str(busy)[:110])
    if tid:
        _req(base, "POST", f"/api/tasks/{tid}/cancel", {})
    # 演示视频没有流程自带的下游，范围只有自己
    code, single = _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/steps/film/downstream", {})
    one = single.get("task") or {}
    check("没有下游时只跑这一步", code == 200 and one.get("steps") == ["film"], str(one.get("steps")))
    if one.get("id"):
        _req(base, "POST", f"/api/tasks/{one['id']}/cancel", {})
    # 自己加一条「演示视频 → 汇报文件」，下游范围应跟着变大
    _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/links", {"from": "step:film", "to": "step:present"})
    code, more = _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/steps/film/downstream", {})
    two = more.get("task") or {}
    check("加上连线后下游范围跟着变大",
          code == 200 and two.get("steps") == ["film", "present", "canvas", "check"], str(two.get("steps")))
    if two.get("id"):
        _req(base, "POST", f"/api/tasks/{two['id']}/cancel", {})
    code, unknown = _req(base, "POST", f"/api/projects/{DOWN_PROJECT}/steps/nope/downstream", {})
    check("不存在的步骤不能起下游范围", code != 200, str(unknown)[:100])
    _req(base, "DELETE", f"/api/projects/{DOWN_PROJECT}")


def part_stale(ctx: Ctx) -> None:
    """上游变更新：只把受影响的下游标成“待更新”，不重跑、不改成果；自加的连线也算数。"""
    base = ctx.base
    check = ctx.check
    print("3f. 上游变更：下游标待更新")
    _req(base, "DELETE", f"/api/projects/{STALE_PROJECT}")
    code, created = _req(base, "POST", "/api/projects",
                         {"name": "自检待更新", "use_sample": True, "folder": STALE_PROJECT})
    check("可创建待更新用项目",
          code == 200 and (created.get("project") or {}).get("id") == STALE_PROJECT, str(created)[:100])
    runs_path = PROJECTS_DIR / STALE_PROJECT / "studio" / "step_runs.json"
    times = {"parse": "2026-12-21 10:00:00", "strategy": "2026-12-21 10:05:00",
             "design": "2026-12-21 10:10:00", "present": "2026-12-21 10:12:00",
             "film": "2026-12-21 10:30:00"}

    def _write_runs() -> None:
        steps = {sid: {"step_id": sid, "step_name": sid, "task_id": "t_stale", "status": "done",
                       "started_at": at, "finished_at": at, "requirement_count": 0,
                       "requirements": [], "added": 0, "updated": 0, "changed": []}
                 for sid, at in times.items()}
        runs_path.write_text(json.dumps({"steps": steps}, ensure_ascii=False), encoding="utf-8")

    _write_runs()
    code, first = _req(base, "GET", f"/api/projects/{STALE_PROJECT}/step-runs")
    check("没连线的上游再新也不影响别人", code == 200 and first.get("stale") == {}, str(first.get("stale"))[:120])
    # 自加「演示视频 → 汇报文件」：演示视频更新更晚，汇报文件就该标待更新
    _req(base, "POST", f"/api/projects/{STALE_PROJECT}/links", {"from": "step:film", "to": "step:present"})
    code, linked = _req(base, "GET", f"/api/projects/{STALE_PROJECT}/step-runs")
    stale_linked = linked.get("stale") or {}
    check("自加连线的上游更新也会标待更新",
          "演示视频" in (stale_linked.get("present") or {}).get("reasons", []) and "strategy" not in stale_linked,
          str(stale_linked)[:150])
    # 重跑了解读任务书：它后面跑过的几步都要标，它自己与没跑过的步骤不标
    times["parse"] = "2026-12-21 10:40:00"
    _write_runs()
    code, after = _req(base, "GET", f"/api/projects/{STALE_PROJECT}/step-runs")
    stale_after = after.get("stale") or {}
    check("上游重跑后受影响的下游都标待更新",
          {"strategy", "design", "present", "film"} <= set(stale_after)
          and "parse" not in stale_after, str(stale_after)[:160])
    check("没跑过的步骤不标待更新", "canvas" not in stale_after and "check" not in stale_after, str(stale_after)[:120])
    _req(base, "DELETE", f"/api/projects/{STALE_PROJECT}")


def part_resume(ctx: Ctx) -> None:
    """失败恢复：等待确认不能续跑；停止或失败后只补跑断点及后续步骤。"""
    base = ctx.base
    check = ctx.check
    print("3g. 失败恢复：从断点接着跑，已完成步骤不重跑")
    _req(base, "DELETE", f"/api/projects/{RESUME_PROJECT}")
    code, created = _req(base, "POST", "/api/projects",
                         {"name": "自检断点续跑", "use_sample": True, "folder": RESUME_PROJECT})
    check("可创建断点续跑用项目",
          code == 200 and (created.get("project") or {}).get("id") == RESUME_PROJECT, str(created)[:100])
    initial = (_req(base, "POST", f"/api/projects/{RESUME_PROJECT}/start", {"workers": 1})[1] or {}).get("task") or {}
    tid = initial.get("id", "")
    waiting = _wait(base, tid, ("awaiting_confirmation", "failed"), 90)
    code, blocked = _req(base, "POST", f"/api/tasks/{tid}/resume", {})
    check("等待确认时不能直接续跑",
          waiting.get("status") == "awaiting_confirmation" and code != 200 and "确认" in str(blocked), str(blocked)[:120])
    _req(base, "POST", f"/api/tasks/{tid}/cancel", {})
    code, resumed = _req(base, "POST", f"/api/tasks/{tid}/resume", {})
    resumed_task = resumed.get("task") or {}
    rid = resumed_task.get("id", "")
    check("停止后续跑保留剩余范围并使用新任务号",
          code == 200 and rid and rid != tid and resumed_task.get("steps") == initial.get("steps"), str(resumed)[:150])
    if rid:
        _wait(base, rid, ("awaiting_confirmation", "failed"), 90)
        _req(base, "POST", f"/api/tasks/{rid}/cancel", {})

    # 固定构造一个中点失败的历史任务，验证范围计算不依赖模型是否再次失败。
    failed_id = "t_selftest_resume_failed"
    with tasks._LOCK:
        tasks._TASKS[failed_id] = {
            "id": failed_id, "project_id": RESUME_PROJECT, "folder": str(PROJECTS_DIR / RESUME_PROJECT),
            "status": "failed", "steps": ["design", "strategy", "workshop"], "step_index": 1,
            "current_step": "strategy", "pending_step": "", "workers": 1,
            "created_at": "2999-01-01 00:00:00", "updated_at": "2999-01-01 00:00:00",
            "events": [], "error": "自检：中点失败", "step_results": [],
        }
    code, retry = _req(base, "POST", f"/api/tasks/{failed_id}/resume", {})
    retry_task = retry.get("task") or {}
    retry_id = retry_task.get("id", "")
    check("失败后只从断点步骤补跑剩余两步",
          code == 200 and retry_task.get("steps") == ["strategy", "workshop"]
          and retry_task.get("step_index") == 0 and retry_id != failed_id, str(retry)[:150])
    if retry_id:
        _wait(base, retry_id, ("awaiting_confirmation", "failed"), 90)
        _req(base, "POST", f"/api/tasks/{retry_id}/cancel", {})
    _req(base, "DELETE", f"/api/projects/{RESUME_PROJECT}")


def part_roles(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4. AI 员工角色卡与对话（只提建议，并自动带项目上下文）")
    code, roles_data = _req(base, "GET", "/api/roles")
    role_list = roles_data.get("roles", [])
    check("AI 员工岗位为 9 个", code == 200 and len(role_list) == 9, str(len(role_list)))
    check("角色卡写明不替用户拍板边界", all(r.get("boundary") for r in role_list), "")
    code, chat_data = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {
        "role_id": "assistant", "text": "请用一句话总结任务书要点",
    })
    reply = chat_data.get("reply") or {}
    check("对话可调用文本模型并回复", code == 200 and reply.get("content") == "连接正常",
          f"content={reply.get('content')!r} model={reply.get('model_name')!r}")
    check("AI 回复统一标为“AI 建议（待确认）”", reply.get("label") == "AI 建议（待确认）", str(reply.get("label")))
    check("对话自动带入项目上下文", "项目名称" in (chat_data.get("context_used") or ""), "")
    code, chat_load = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/chat")
    check("对话记录已保存并可读取", code == 200 and len(chat_load.get("messages", [])) >= 2, str(len(chat_load.get("messages", []))))


def part_intents(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4b. 主创约束：可随时补充/删除，并自动带入 AI 上下文")
    intent_text = "参考图只借鉴材质、灯光和屋顶绿化，不采用高层塔楼。"
    code, added_intent = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/intents", {"text": intent_text})
    intent_items = added_intent.get("items") or []
    check("可添加主创已确认约束", code == 200 and len(intent_items) == 1 and intent_items[0].get("label") == "已确认（用户）", str(added_intent)[:100])
    code, chat_ctx = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "我补充的约束是什么？"})
    ctx_text = chat_ctx.get("context_used") or ""
    check("AI 对话上下文自动带入主创约束", code == 200 and "主创已确认的约束" in ctx_text and "不采用高层塔楼" in ctx_text, ctx_text[-80:])
    iid = intent_items[0]["id"] if intent_items else ""
    code, del_intent = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/intents/{iid}")
    check("主创约束可删除", code == 200 and len(del_intent.get("items", [])) == 0, str(del_intent)[:80])


def part_board(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4c. 协作画布：用户意见卡可拖拽定位，AI 回应标“AI 建议”，用户可改/确认/删除")
    code, bd0 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    check("协作画布初始为空", code == 200 and bd0.get("cards") == [], str(bd0)[:80])
    code, bd_add = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检：入口不要高层塔楼，只借鉴材质灯光和屋顶绿化", "role_id": "form", "x": 160, "y": 180,
    })
    op_card = bd_add.get("card") or {}
    op_id = op_card.get("id", "")
    check("可添加用户意见卡（标“用户提出”）", code == 200 and op_id and op_card.get("type") == "opinion" and op_card.get("label") == "用户提出", str(op_card)[:100])
    code, bd_ask = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}/ask", {})
    rp_card = bd_ask.get("card") or {}
    rp_id = rp_card.get("id", "")
    check("可请 AI 回应意见卡", code == 200 and rp_card.get("type") == "reply" and rp_card.get("content") is None and rp_card.get("text") == "连接正常", str(rp_card)[:100])
    check("AI 回应卡标“AI 建议（待确认）”", rp_card.get("label") == "AI 建议（待确认）" and rp_card.get("status") == "pending", str(rp_card.get("label")))
    if rp_id:
        code, bd_edit = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{rp_id}", {
            "text": "主创已手改：先出两版入口意向，不动指标。", "x": 520, "y": 210,
        })
        ed_card = bd_edit.get("card") or {}
        check("AI 回应卡可手动修改", code == 200 and "主创已手改" in ed_card.get("text", "") and ed_card.get("edited") is True and ed_card.get("x") == 520, str(ed_card)[:90])
        code, bd_conf = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{rp_id}", {"status": "confirmed"})
        cf_card = bd_conf.get("card") or {}
        check("用户确认后回应卡标“已确认（用户）”", code == 200 and cf_card.get("status") == "confirmed" and cf_card.get("label") == "已确认（用户）", str(cf_card)[:90])
        code, bd_ctx = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "画布上已确认的要求是什么？"})
        bd_ctx_text = bd_ctx.get("context_used") or ""
        check("画布已确认的 AI 建议自动带入后续对话", "主创在协作画布上已确认的 AI 建议" in bd_ctx_text and "主创已手改" in bd_ctx_text, bd_ctx_text[-100:])
        code, bd_pos = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/positions", {
            "positions": {op_id: {"x": 300, "y": 320}, rp_id: {"x": 760, "y": 330}},
        })
        pos_map = {c.get("id"): c for c in bd_pos.get("cards", [])}
        check("卡片位置可拖动保存", code == 200 and pos_map.get(op_id, {}).get("x") == 300 and pos_map.get(rp_id, {}).get("y") == 330, str(pos_map.get(op_id))[:80])
        code, bd_res = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}", {"status": "resolved"})
        rs_card = bd_res.get("card") or {}
        check("意见卡可标为已解决", code == 200 and rs_card.get("status") == "resolved", str(rs_card.get("status")))
        code, bd_del = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}")
        left_ids = [c.get("id") for c in bd_del.get("cards", [])]
        check("删除意见卡会同时删除它的 AI 回应", code == 200 and op_id not in left_ids and rp_id not in left_ids, str(left_ids)[:80])
        code, bd_ctx2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "还有画布确认要求吗？"})
        check("删除后不再带入已删的画布建议", "主创在协作画布上已确认的 AI 建议" not in (bd_ctx2.get("context_used") or ""), "")

    code, va_bd = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
    bd_assets = va_bd.get("items") or []
    if bd_assets:
        code, bd_img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
            "source_rels": [bd_assets[0]["rel"]], "title": "自检图纸",
        })
        ic = (bd_img.get("created") or [{}])[0]
        img_card_id = ic.get("id", "")
        check("可把项目图纸/效果图铺到画布", code == 200 and ic.get("type") == "image" and ic.get("label") == "项目成果图" and ic.get("image_url"), str(ic)[:110])
        if img_card_id:
            code, ic_img = _req(base, "GET", ic.get("image_url", ""))
            check("画布图片可打开", code == 200 and len(ic_img.get("_raw", "")) > 1000, str(code))
            code, ic_pos = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/positions", {"positions": {img_card_id: {"x": 480, "y": 520}}})
            ic_after = next((c for c in ic_pos.get("cards", []) if c.get("id") == img_card_id), {})
            check("图片卡片可拖动保存位置", code == 200 and ic_after.get("x") == 480 and ic_after.get("y") == 520, str(ic_after)[:80])
            code, ic_del = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{img_card_id}")
            check("图片卡片可删除", code == 200 and all(c.get("id") != img_card_id for c in ic_del.get("cards", [])), "")
    code, bd_bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {"source_rels": ["../evil.png"]})
    check("画布图片校验素材来源", code == 400 and "素材" in bd_bad.get("error", ""), str(bd_bad)[:80])
    _board_ref_and_layout(ctx)


def part_candidates(ctx: Ctx) -> None:
    """候选版本与并排比较：全程不调模型，采纳也只是打标、原件不被覆盖。"""
    base = ctx.base
    check = ctx.check
    src_text = "自检：入口雨棚太重\n希望更轻\n保留檐口比例"
    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": src_text, "role_id": "form", "x": 200, "y": 200})
    src = (made.get("card") or {}).get("id", "")
    check("候选前置：建一张意见卡", code == 200 and bool(src), str(made.get("error", "")))
    code, cand = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{src}/candidates", {})
    card = cand.get("card") or {}
    cid = card.get("id", "")
    check("生成候选：类型/父卡/并排坐标正确",
          code == 200 and card.get("type") == "candidate" and card.get("parent_id") == src
          and float(card.get("x", 0)) > 200 and card.get("text") == src_text, str(cand.get("error", "")))
    code, again = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/candidates", {})
    child = again.get("card") or {}
    check("可从候选版本再派生（跨节点分支）",
          code == 200 and child.get("parent_id") == cid and child.get("version") == 2
          and child.get("lineage") == src, str(again.get("error", "")))
    code, cmp1 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/compare", {"ids": [src, cid]})
    diff = cmp1.get("diff") or {}
    check("并排比较：两张卡 + 行级差异",
          code == 200 and len(cmp1.get("items") or []) == 2 and diff.get("same") == 3
          and diff.get("only_a") == 0 and diff.get("only_b") == 0, str(cmp1.get("error", "")))
    code, cmp_bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/compare", {"ids": [src]})
    check("比较至少需要两张卡", code == 400, str(cmp_bad.get("error", "")))
    code, pj = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    pj = pj.get("project") or pj
    open_steps = [s for s in (pj.get("steps") or []) if s.get("status") != "confirmed"]
    step_id = open_steps[-1]["id"] if open_steps else ""
    code, early = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{cid}/apply", {"step_id": step_id})
    check("未采纳的候选不能交给工作台", code == 400, str(early.get("error", "")))
    code, adopt = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{cid}/adopt", {})
    cards = {c.get("id"): c for c in (adopt.get("cards") or [])}
    check("采纳候选：候选打标 + 原件只标注不改文字",
          code == 200 and cards.get(cid, {}).get("status") == "adopted"
          and cards.get(src, {}).get("superseded_by") == cid
          and cards.get(src, {}).get("text") == src_text, str(adopt.get("error", "")))
    code, applied = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{cid}/apply",
                         {"step_id": step_id}) if step_id else (0, {})
    notes = (applied.get("step_notes") or {}).get(step_id) or [] if step_id else []
    note = next((n for n in notes if n.get("card_id") == cid), {})
    check("采纳后可把这一版交给某一步（写入该步执行要求）",
          code == 200 and note.get("from_candidate") is True and note.get("text") == src_text
          and (applied.get("card") or {}).get("applied_step") == step_id, str(applied.get("error", "")))
    code, twice = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{cid}/apply",
                       {"step_id": step_id}) if step_id else (0, {})
    check("同一版不能重复交给同一步", code == 400, str(twice.get("error", "")))
    code, undone = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/undispatch", {})
    undone_card = {c.get("id"): c for c in (undone.get("cards") or [])}.get(cid, {})
    check("撤回交办会清掉该步要求与候选标记",
          code == 200 and not undone_card.get("applied_step")
          and not ((undone.get("step_notes") or {}).get(step_id)), str(undone.get("error", "")))
    code, cand2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{src}/candidates", {})
    card2 = cand2.get("card") or {}
    cid2 = card2.get("id", "")
    check("多版候选并排不重叠（第二版更靠右）",
          code == 200 and float(card2.get("x", 0)) > float(card.get("x", 0)), str(card2.get("x")))
    code, dropped = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{cid2}/drop", {})
    check("丢弃候选：状态为 dropped", code == 200 and (dropped.get("card") or {}).get("status") == "dropped",
          str(dropped.get("error", "")))
    code, bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{src}/adopt", {})
    check("非候选卡不能采纳", code == 400, str(bad.get("error", "")))
    for x in (cid2, child.get("id", ""), cid, src):
        if x:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{x}")


def _board_ref_and_layout(ctx: Ctx) -> None:
    """意见卡关联图纸/成果 + 按方案分区一键整理。"""
    base = ctx.base
    check = ctx.check
    print("4d. 画布 2.0：意见卡可关联图纸，按方案 A/B/C 分区并一键整理")
    fix = ctx.project_dir / "board_fixture" / "A_rendering_01.png"
    fix.parent.mkdir(parents=True, exist_ok=True)
    Image.frombytes("RGB", (240, 160), os.urandom(240 * 160 * 3)).save(fix)
    code, va = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
    rel = next((a.get("rel", "") for a in va.get("items", []) if a.get("rel", "").endswith("A_rendering_01.png")), "")
    check("自检图纸已进入项目素材", bool(rel), str(va)[:80])
    code, ref_add = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检：这张入口效果图太亮，希望压暗并弱化玻璃反射。",
        "ref_rel": rel, "ref_title": "A 方案入口效果图",
    })
    ref_card = ref_add.get("card") or {}
    ref_id = ref_card.get("id", "")
    check("意见卡可关联到具体图纸/成果", code == 200 and ref_card.get("ref_rel") == rel and ref_card.get("ref_title") == "A 方案入口效果图", str(ref_card)[:110])
    code, ref_bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": "自检：越权路径", "ref_rel": "../evil.png"})
    check("意见卡关联路径越权被拒绝", code == 400, str(ref_bad)[:80])
    if not ref_id:
        return
    code, ref_ask = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/ask", {})
    check("关联图纸的意见卡可请 AI 回应", code == 200 and (ref_ask.get("card") or {}).get("type") == "reply", str(ref_ask)[:90])
    code, laid = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/layout", {})
    zones = laid.get("zones") or []
    keyed = {z.get("key"): z for z in zones}
    placed = {c.get("id"): c for c in laid.get("cards", [])}
    check("一键整理按方案分区（含方案 A）", code == 200 and "A" in keyed, str([z.get("title") for z in zones])[:90])
    check("整理后卡片写入所属方案区并有坐标", placed.get(ref_id, {}).get("zone") == "A" and isinstance(placed.get(ref_id, {}).get("x"), float), str(placed.get(ref_id))[:90])
    check("分区框返回位置与卡片张数", bool(zones) and all(z.get("count") and z.get("w") for z in zones), str(zones)[:90])
    code, view = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    check("画布视图带分区框（刷新后仍在）", code == 200 and len(view.get("zones") or []) == len(zones), str(len(view.get("zones") or [])))
    code, bad_step = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/dispatch", {"step_id": "not-a-step"})
    check("交给工作台的步骤必须有效", code == 400, str(bad_step)[:80])
    code, proj = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
    open_steps = [s.get("id") for s in ((proj.get("project") or {}).get("steps") or []) if s.get("status") != "confirmed"]
    tsid = open_steps[0] if open_steps else ""
    code, disp = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/dispatch", {"step_id": tsid})
    notes = (disp.get("step_notes") or {}).get(tsid) or []
    check("意见卡可交给工作台某一步", code == 200 and any(n.get("card_id") == ref_id for n in notes), str(disp)[:110])
    code, disp2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/dispatch", {"step_id": tsid})
    check("同一条意见不能重复交给同一步骤", code == 400, str(disp2)[:80])
    code, notes_api = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/step-notes")
    check("工作台可读取画布意见", code == 200 and bool((notes_api.get("notes") or {}).get(tsid)), str(notes_api)[:90])
    code, und = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/undispatch")
    check("可把意见从工作台撤回", code == 200 and not ((und.get("step_notes") or {}).get(tsid)), str(und)[:90])
    code, ti = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{ref_id}/to-intent")
    items = ti.get("items") or []
    check("画布意见可升级为主创约束", code == 200 and any("入口效果图" in str(x.get("text")) for x in items), str(items[-1])[:90])
    if items:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/intents/{items[-1].get('id')}")


def part_minutes(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("5. 讨论纪要：AI 草稿可编辑，用户确认后才写入正式文件")
    code, gen = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/generate", {})
    draft = (gen.get("state") or {}).get("draft") or {}
    check("可生成 AI 纪要草稿", code == 200 and bool(draft.get("content")), str(gen)[:120])
    check("草稿标注 AI 建议（待确认）", draft.get("label") == "AI 建议（待确认）", str(draft.get("label")))
    edited_text = str(draft.get("content") or "") + "\n\n主创补充：优先确认总平面与退线。"
    code, saved = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/draft", {"content": edited_text})
    saved_draft = (saved.get("state") or {}).get("draft") or {}
    check("可保存用户的手动修改", code == 200 and saved_draft.get("edited") is True and "主创补充" in saved_draft.get("content", ""), "")
    check("确认前不写入正式纪要", not (saved.get("state") or {}).get("confirmed"), "")
    code, confirmed = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/confirm", {"content": edited_text})
    state = confirmed.get("state") or {}
    check("用户确认后写入正纪要并清除草稿", code == 200 and state.get("draft") is None and len(state.get("confirmed", [])) == 1, str(state)[:100])
    if state.get("confirmed"):
        url = state["confirmed"][0]["url"]
        code, md = _req(base, "GET", url)
        check("正式纪要带“已确认（用户）”并保留用户修改", code == 200 and "已确认（用户）" in md.get("_raw", "") and "主创补充" in md.get("_raw", ""), "")


def part_vision(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("6. 看图提建议：上传图片只生成 AI 建议，不自动改成果")
    code, vis = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/vision", {
        "role_id": "form", "filename": "草图.png", "question": "这张图有什么可借鉴？",
        "image_data": TINY_PNG_DATAURL,
    })
    vreply = vis.get("reply") or {}
    check("可上传图片并调用视觉模型", code == 200 and vreply.get("content") == "连接正常",
          f"code={code} content={vreply.get('content')!r} err={vis.get('error')}")
    check("看图回复标为“AI 建议（待确认）”", vreply.get("label") == "AI 建议（待确认）", str(vreply.get("label")))
    img_url = vis.get("image_url") or ""
    code_img, _blob = _req(base, "GET", img_url) if img_url else (0, {})
    check("上传图片已保存并可打开", code_img == 200, str(img_url)[:80])
    user_with_img = next((m for m in vis.get("messages", []) if m.get("role") == "user" and m.get("image_url")), {})
    check("对话记录保留上传图片入口", bool(user_with_img.get("image_url")), "")
