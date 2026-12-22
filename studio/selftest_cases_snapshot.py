# -*- coding: utf-8 -*-
"""重跑前的成果快照：起跑前先备份、能列出、能整份还原、旧的不堆（自检用例分区）。"""
from __future__ import annotations

from .paths import PROJECTS_DIR
from .rerun_snapshot import MAX_PER_STEP, capture, list_snapshots
from .selftest_support import Ctx, req as _req, wait

SNAP_PROJECT = "_selftest-snapshot"


def part_rerun_snapshot(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("3h. 重跑前的成果快照：先备份再动手，跑坏了能整份还原")
    _req(base, "DELETE", f"/api/projects/{SNAP_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检重跑快照", "use_sample": True, "folder": SNAP_PROJECT,
    })
    check("可创建快照用项目", code == 200 and (created.get("project") or {}).get("id") == SNAP_PROJECT, str(created)[:100])

    task = (_req(base, "POST", f"/api/projects/{SNAP_PROJECT}/start", {"steps": ["parse"], "workers": 2})[1] or {}).get("task") or {}
    tid = task.get("id", "")
    wait(base, tid, ("awaiting_confirmation", "failed"))
    _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": ""})
    wait(base, tid, ("done", "failed"))

    root = PROJECTS_DIR / SNAP_PROJECT
    md = root / "analysis" / "brief_analysis.md"
    check("这一步已有可备份的成果文件", md.exists(), str(md))

    code, first = _req(base, "GET", f"/api/projects/{SNAP_PROJECT}/steps/parse/rerun-snapshots")
    check("还没重跑过时快照列表为空", code == 200 and not (first.get("items") or []), str(first)[:100])

    code, impact = _req(base, "GET", f"/api/projects/{SNAP_PROJECT}/steps/parse/rerun-impact")
    backup = impact.get("backup") or {}
    check("影响范围里先说清会备份几个文件", code == 200 and backup.get("will_backup", 0) >= 1, str(backup)[:120])

    before_text = md.read_text(encoding="utf-8")
    code, rerun = _req(base, "POST", f"/api/projects/{SNAP_PROJECT}/steps/parse/rerun", {})
    new_task = rerun.get("task") or {}
    snap = new_task.get("snapshot") or {}
    rid = new_task.get("id", "")
    check("重跑前自动备份，并把备份信息随任务返回", code == 200 and snap.get("count", 0) >= 1, str(snap)[:120])
    wait(base, rid, ("awaiting_confirmation", "failed"))
    code, log = _req(base, "GET", f"/api/tasks/{rid}")
    events = " ".join(str(e.get("text") or "") for e in ((log.get("task") or {}).get("events") or []))
    check("运行日志里写明已先备份", "备份" in events, events[-120:])

    code, listed = _req(base, "GET", f"/api/projects/{SNAP_PROJECT}/steps/parse/rerun-snapshots")
    items = listed.get("items") or []
    sid = items[0]["id"] if items else ""
    check("快照可列出（编号 / 时间 / 文件数）",
          code == 200 and bool(items) and bool(items[0].get("created_at")) and items[0].get("count", 0) >= 1,
          str(items)[:140])

    md.write_text(before_text + "\n\n（自检：这段是重跑后才有的内容）\n", encoding="utf-8")
    code, back = _req(base, "POST", f"/api/projects/{SNAP_PROJECT}/rerun-snapshots/{sid}/restore", {})
    check("一键还原成功", code == 200 and back.get("restored", 0) >= 1, str(back)[:120])
    check("还原后内容回到重跑前", md.read_text(encoding="utf-8").strip() == before_text.strip(), "内容不一致")

    code, bad = _req(base, "POST", f"/api/projects/{SNAP_PROJECT}/rerun-snapshots/not-a-snap/restore", {})
    check("非法快照编号直接拒绝", code != 200 and "快照" in str(bad), str(bad)[:100])

    for _ in range(MAX_PER_STEP + 2):
        capture(SNAP_PROJECT, "parse")
    kept = len(list_snapshots(SNAP_PROJECT, "parse"))
    check("同一步只留固定份数，旧的自动清理", kept == MAX_PER_STEP, str(kept))

    code, none_yet = _req(base, "GET", f"/api/projects/{SNAP_PROJECT}/steps/design/rerun-snapshots")
    check("没有成果的步骤不会产生空快照", code == 200 and not (none_yet.get("items") or []), str(none_yet)[:100])

    _req(base, "DELETE", f"/api/projects/{SNAP_PROJECT}")
    check("删项目时快照一起清掉，不留残留", not (PROJECTS_DIR / SNAP_PROJECT).exists(), "")
