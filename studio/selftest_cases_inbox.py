# -*- coding: utf-8 -*-
"""待我确认收件箱：把工作台确认、画布 AI 回复与未解决意见、全部完成待终审汇总到一处并能定位回节点。"""
from __future__ import annotations

from .selftest_support import Ctx, req as _req, wait as _wait

INBOX_PROJECT = "selftest-inbox"


def part_inbox(ctx: Ctx) -> None:
    """收件箱只做聚合与定位：条目的卡片 id / 步骤 id 必须能对回原节点。"""
    base = ctx.base
    check = ctx.check
    print("3i. 待我确认收件箱：工作台确认 + 画布回复 + 未解决意见 + 待终审都汇总")
    _req(base, "DELETE", f"/api/projects/{INBOX_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {"name": "自检收件箱", "use_sample": True, "folder": INBOX_PROJECT})
    check("可创建收件箱自检项目", code == 200 and (created.get("project") or {}).get("id") == INBOX_PROJECT, str(created)[:100])
    code, card = _req(base, "POST", f"/api/projects/{INBOX_PROJECT}/board/cards", {"text": "自检：入口需要更通透。"})
    cid = (card.get("card") or {}).get("id", "")
    code, ask = _req(base, "POST", f"/api/projects/{INBOX_PROJECT}/board/cards/{cid}/ask", {})
    rid = (ask.get("card") or {}).get("id", "")
    code, inbox = _req(base, "GET", "/api/inbox")
    mine = next((o for o in inbox.get("opinions") or [] if o.get("project_id") == INBOX_PROJECT), {})
    check("未解决意见进收件箱并带首张卡片 id", bool(cid) and mine.get("card") == cid and mine.get("count") == 1, str(mine)[:120])
    rows = [r for r in inbox.get("replies") or [] if r.get("project_id") == INBOX_PROJECT]
    check("画布 AI 回复待确认进收件箱并带卡片 id", bool(rid) and bool(rows) and rows[0].get("card") == rid, str(rows)[:120])
    total_before = inbox.get("total") or 0
    task = (_req(base, "POST", f"/api/projects/{INBOX_PROJECT}/start", {"steps": ["parse"], "workers": 1})[1] or {}).get("task") or {}
    tid = task.get("id", "")
    task = _wait(base, tid, ("awaiting_confirmation", "failed"))
    code, inbox2 = _req(base, "GET", "/api/inbox")
    conf = next((c for c in inbox2.get("confirms") or [] if c.get("project_id") == INBOX_PROJECT), {})
    check("工作台等待确认的步骤进收件箱", conf.get("step_id") == "parse" and bool(conf.get("step_name")), str(conf)[:110])
    _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": ""})
    _wait(base, tid, ("done", "failed"))
    code, inbox3 = _req(base, "GET", "/api/inbox")
    finals = [f for f in inbox3.get("finals") or [] if f.get("project_id") == INBOX_PROJECT]
    check("跑完但未终审的项目进收件箱", bool(finals), str(inbox3.get("finals"))[:110])
    check("收件箱总数覆盖新增待办", (inbox3.get("total") or 0) >= total_before + 1, str(inbox3.get("total")))
    _req(base, "DELETE", f"/api/projects/{INBOX_PROJECT}")
