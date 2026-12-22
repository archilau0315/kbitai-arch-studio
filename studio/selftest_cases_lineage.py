"""画布增强自检分区：版本谱系 + 资产引用及当次 AI 参考快照（本机模拟模型）。"""
from __future__ import annotations

from .projects import project_root
from .selftest_support import Ctx, TEST_PROJECT, jpeg_dataurl, req as _req, wait as _wait

SKILL_PROJECT = "selftest-skill-node"
OUTPUT_PROJECT = "selftest-output-node"
REFCARD_PROJECT = "selftest-refcard-node"
TPLDRAFT_PROJECT = "selftest-tpldraft-node"


def part_lineage(ctx: Ctx) -> None:
    """同一原件的多版本：可从任意卡或候选继续分支，采纳只有一枚指针，切换不删历史。"""
    base = ctx.base
    check = ctx.check
    print("4b-2. 版本谱系：跨节点分支、采用切换、版本比较与历史")
    root_text = "自检：入口雨棚重做\n版本谱系甲"
    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards",
                      {"text": root_text, "role_id": "form", "x": 600, "y": 640})
    root = (made.get("card") or {}).get("id", "")
    check("谱系前置：建一张意见卡", code == 200 and bool(root), str(made.get("error", "")))
    code, v1r = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{root}/candidates", {})
    v1 = v1r.get("card") or {}
    check("第一版：版本号 1、谱系指向原件、来源是卡片",
          code == 200 and v1.get("version") == 1 and v1.get("lineage") == root
          and v1.get("source_kind") == "card", str(v1r.get("error", "")))
    code, v2r = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{v1.get('id')}/candidates",
                     {"text": "自检：在 v1 上继续\n版本谱系乙"})
    v2 = v2r.get("card") or {}
    check("可从版本继续分支：v2 父版本是 v1",
          code == 200 and v2.get("version") == 2 and v2.get("parent_id") == v1.get("id")
          and v2.get("source_kind") == "candidate" and v2.get("lineage") == root, str(v2r.get("error", "")))
    code, v3r = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{root}/candidates",
                     {"text": "自检：原件另开一支\n版本谱系丙"})
    v3 = v3r.get("card") or {}
    check("原件可另开并列分支：v3 直接挂在原件下",
          code == 200 and v3.get("version") == 3 and v3.get("parent_id") == root, str(v3r.get("error", "")))
    code, lin = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{v2.get('id')}/lineage")
    vers = lin.get("versions") or []
    by_num = {v.get("version"): v for v in vers}
    check("谱系：三版齐全、根正确",
          code == 200 and lin.get("lineage") == root and lin.get("count") == 3
          and (lin.get("root") or {}).get("id") == root, str(lin.get("error", "")))
    check("谱系：父子链与分支点正确",
          by_num.get(2, {}).get("parent_version") == 1 and by_num.get(1, {}).get("children") == [2]
          and by_num.get(3, {}).get("source_kind") == "card" and lin.get("branch_points") == 1,
          str(by_num.get(1, {}).get("children")))
    check("谱系：尚未采纳时没有采用指针",
          lin.get("adopted") == "" and lin.get("adopted_version") == 0, str(lin.get("adopted")))
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{v2.get('id')}/adopt", {})
    code, lin2 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{root}/lineage")
    check("采纳后采用指针指向 v2",
          code == 200 and lin2.get("adopted") == v2.get("id") and lin2.get("adopted_version") == 2,
          str(lin2.get("adopted_version")))
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{v3.get('id')}/adopt", {})
    code, lin3 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{root}/lineage")
    v2_now = {v.get("id"): v for v in (lin3.get("versions") or [])}.get(v2.get("id"), {})
    check("切换采用：v3 成为当前，v2 降为历史但版本仍在",
          code == 200 and lin3.get("adopted_version") == 3 and v2_now.get("status") == "replaced"
          and len(lin3.get("versions") or []) == 3, str(v2_now.get("status")))
    code, cmp3 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/compare",
                      {"ids": [v2.get("id"), v3.get("id")]})
    items = cmp3.get("items") or []
    check("版本比较带版本号、谱系与采用元数据",
          code == 200 and len(items) == 2 and items[0].get("version") == 2 and items[1].get("version") == 3
          and cmp3.get("same_lineage") is True and cmp3.get("adopted_version") == 3, str(cmp3.get("error", "")))
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{v2.get('id')}/adopt", {})
    code, lin4 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{root}/lineage")
    check("历史可回退：重新采纳 v2", code == 200 and lin4.get("adopted_version") == 2,
          str(lin4.get("adopted_version")))
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/candidates/{v2.get('id')}/drop", {})
    code, bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{v2.get('id')}/candidates", {})
    check("已丢弃的版本不能再派生", code == 400, str(bad.get("error", "")))
    code, gone = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/bd-not-exist/lineage")
    check("不存在的卡查谱系给出提示", code == 400, str(gone.get("error", "")))
    for x in (v3.get("id", ""), v2.get("id", ""), v1.get("id", ""), root):
        if x:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{x}")


def part_board_assets(ctx: Ctx) -> None:
    """资产面板：知识/模板/技能列表可读取，引用到画布生成 reference 卡片。"""
    base = ctx.base
    check = ctx.check
    print("4b-3. 资产面板：知识/模板/技能引用到画布")
    code, assets = _req(base, "GET", "/api/board-assets")
    check("资产列表接口可读取",
          code == 200 and all(k in assets for k in ("knowledge", "templates", "skills", "plugins")),
          str(assets.get("error", "")))
    kb_count = len(assets.get("knowledge") or [])
    check("知识条目列表非空（前面分区已导入）", kb_count > 0, f"knowledge={kb_count}")
    code, ref = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference",
                     {"kind": "knowledge", "ref_id": "kb-test", "title": "自检：退线控制要点",
                      "text": "建筑退线需满足地方规划要求。画布引用自检标记甲"})
    card = ref.get("card") or {}
    check("引用知识到画布：reference 卡片创建成功",
          code == 200 and card.get("type") == "reference" and card.get("ref_kind") == "knowledge"
          and card.get("title") == "自检：退线控制要点", str(ref.get("error", "")))
    code, ref2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference",
                      {"kind": "skill", "ref_id": "sk-test", "title": "自检：方案体量计算",
                       "text": "自动计算容积率与覆盖率。画布引用自检标记乙"})
    skill_card = ref2.get("card") or {}
    check("引用技能到画布：卡片创建成功",
          code == 200 and skill_card.get("type") == "reference", str(ref2.get("error", "")))
    code, bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference",
                     {"kind": "unknown", "ref_id": "", "title": "bad", "text": ""})
    check("不支持的引用类型被拒绝", code == 400, str(bad.get("error", "")))
    code, empty = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference",
                       {"kind": "knowledge", "ref_id": "", "title": "", "text": ""})
    check("空标题被拒绝", code == 400, str(empty.get("error", "")))

    code, op = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "请结合两条参考给出设计核对建议", "role_id": "curator",
        "reference_ids": [card.get("id"), skill_card.get("id")],
    })
    op_card = op.get("card") or {}
    snapshots = op_card.get("references") or []
    check("发问时保存选中知识/技能参考的当次快照",
          code == 200 and len(snapshots) == 2
          and snapshots[0].get("text", "").endswith("画布引用自检标记甲")
          and snapshots[1].get("text", "").endswith("画布引用自检标记乙"), str(op.get("error", "")))
    if card.get("id"):
        _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{card['id']}", {"text": "原卡后来修改，不应改变既有快照"})
    code, ai = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_card.get('id')}/ask", {})
    reply = ai.get("card") or {}
    check("AI 请求实际带入创建意见时的两条参考快照",
          code == 200 and "画布引用自检标记甲" in reply.get("text", "")
          and "画布引用自检标记乙" in reply.get("text", ""), str(ai.get("error", "")))
    check("AI 回复保留参考来源标题",
          reply.get("reference_titles") == ["自检：退线控制要点", "自检：方案体量计算"],
          str(reply.get("reference_titles")))
    code, missing = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "无效参考", "reference_ids": ["bd-not-exist"],
    })
    check("不存在画布参考会在发问前被拒绝", code == 400 and "参考" in missing.get("error", ""), str(missing.get("error", "")))
    code, wrong = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "错误类型", "reference_ids": [op_card.get("id")],
    })
    check("意见卡不能冒充知识/模板/技能参考", code == 400 and "类型不支持" in wrong.get("error", ""), str(wrong.get("error", "")))
    for cid in (card.get("id", ""), skill_card.get("id", "")):
        if cid:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}")
    code, after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    remaining = {c.get("id") for c in after.get("cards", [])}
    check("删除来源参考卡不会删除既有讨论与 AI 回复",
          op_card.get("id") in remaining and reply.get("id") in remaining, str(after.get("error", "")))
    if op_card.get("id"):
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{op_card['id']}")


def part_board_template(ctx: Ctx) -> None:
    """模板节点真实离线排版：重复运行、双端确认/删除对账、来源卡不级联。"""
    from PIL import Image

    base = ctx.base
    check = ctx.check
    print("4b-4. 模板节点：真实待确认排版图与来源追踪")
    _, assets = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
    source_rel = ((assets.get("items") or [{}])[0]).get("rel", "")
    _, catalog = _req(base, "GET", "/api/board-assets")
    preset = next((x for x in catalog.get("templates", []) if x.get("id") == "preset-top"), {})
    check("资产面板提供可运行的系统预置模板", bool(preset.get("title")) and bool(preset.get("summary")), str(preset))
    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference", {
        "kind": "template", "ref_id": "preset-top", "title": "上图下文（图纸说明）",
        "text": "主图在上方，下方为设计说明。",
    })
    node = made.get("card") or {}
    node_id = node.get("id", "")
    check("预置模板可拖入画布形成待运行节点",
          code == 200 and node.get("ref_kind") == "template" and node.get("run_count") == 0,
          str(made.get("error", "")))
    code, empty = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}/template-run", {})
    check("模板节点未选图片时拒绝运行", code == 400 and "项目图片" in empty.get("error", ""), str(empty.get("error", "")))
    code, bad_source = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}/template-run",
                            {"source_rel": "missing/outside.png"})
    check("模板节点拒绝项目外或不存在的图片", code == 400, str(bad_source.get("error", "")))
    _, opinion = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": "错误节点类型"})
    wrong_id = (opinion.get("card") or {}).get("id", "")
    code, wrong = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{wrong_id}/template-run",
                       {"source_rel": source_rel})
    check("非模板节点不能运行模板排版", code == 400 and "模板节点" in wrong.get("error", ""), str(wrong.get("error", "")))
    if wrong_id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{wrong_id}")

    code, first = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}/template-run",
                       {"source_rel": source_rel})
    card1 = first.get("card") or {}
    item1 = first.get("item") or {}
    app1 = item1.get("id", "")
    output1 = ctx.project_dir / str(item1.get("output_rel") or "")
    size = None
    if item1.get("output_rel") and output1.exists():
        with Image.open(output1) as im:
            size = im.size
    check("模板节点生成真实 1600×1130 PNG 与待确认结果卡",
          code == 200 and size == (1600, 1130) and card1.get("status") == "pending"
          and card1.get("template_app_id") == app1 and not card1.get("parent_id"), str(first.get("error", "")))
    check("结果卡保留模板来源和原图路径",
          node_id in (card1.get("ref_ids") or []) and card1.get("source_rel") == source_rel
          and card1.get("output_rel") != source_rel, str(card1.get("ref_ids")))
    _, board1 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    source1 = next((c for c in board1.get("cards", []) if c.get("id") == node_id), {})
    check("首次运行后模板节点计数为 1", source1.get("run_count") == 1, str(source1.get("run_count")))

    code, second = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}/template-run",
                        {"source_rel": source_rel})
    card2 = second.get("card") or {}
    app2 = (second.get("item") or {}).get("id", "")
    _, board2 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    source2 = next((c for c in board2.get("cards", []) if c.get("id") == node_id), {})
    check("重复运行新增独立结果且计数为 2",
          code == 200 and app2 and app2 != app1 and card2.get("id") != card1.get("id")
          and source2.get("run_count") == 2, str(second.get("error", "")))

    code, confirmed = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{card1.get('id')}/template-confirm", {})
    _, apps_after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/template-apps")
    app1_after = next((x for x in apps_after.get("items", []) if x.get("id") == app1), {})
    check("画布确认同步真实排版记录",
          code == 200 and (confirmed.get("card") or {}).get("status") == "confirmed"
          and app1_after.get("status") == "confirmed", str(confirmed.get("error", "")))
    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps/{app2}", {})
    _, board_external = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    card2_external = next((c for c in board_external.get("cards", []) if c.get("id") == card2.get("id")), {})
    check("工作台确认后画布加载自动对账", card2_external.get("status") == "confirmed", str(card2_external.get("status")))

    _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}")
    _, after_source = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    remaining = {c.get("id") for c in after_source.get("cards", [])}
    check("删除模板来源卡不级联删除已生成结果",
          card1.get("id") in remaining and card2.get("id") in remaining, str(after_source.get("error", "")))
    _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{app2}")
    _, after_external_delete = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    remaining = {c.get("id") for c in after_external_delete.get("cards", [])}
    check("工作台删除排版后画布移除失效结果卡",
          card2.get("id") not in remaining and card1.get("id") in remaining, str(after_external_delete.get("error", "")))
    code, deleted = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{card1.get('id')}")
    _, apps_final = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/template-apps")
    check("画布删除结果同步删除排版记录和 PNG，原图保留",
          code == 200 and all(x.get("id") != app1 for x in apps_final.get("items", []))
          and not output1.exists() and (ctx.project_dir / source_rel).exists(), str(deleted.get("error", "")))


def part_board_skill(ctx: Ctx) -> None:
    """技能节点只启动选中的一步，复用确认门、运行记录与画布流程状态。"""
    base = ctx.base
    check = ctx.check
    print("4b-5. 技能节点：手动单步运行、确认门与运行计数")
    _req(base, "DELETE", f"/api/projects/{SKILL_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检技能节点", "use_sample": True, "folder": SKILL_PROJECT,
    })
    check("可创建技能节点独立验收项目",
          code == 200 and (created.get("project") or {}).get("id") == SKILL_PROJECT, str(created.get("error", "")))
    _, catalog = _req(base, "GET", "/api/board-assets")
    parse_asset = next((x for x in catalog.get("skills", []) if x.get("id") == "parse"), {})
    code, made = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/reference", {
        "kind": "skill", "ref_id": "parse", "title": parse_asset.get("title") or "解读任务书",
        "text": parse_asset.get("summary") or "解析项目任务书。",
    })
    node = made.get("card") or {}
    node_id = node.get("id", "")
    check("真实技能可添加为待运行节点",
          code == 200 and node.get("ref_kind") == "skill" and node.get("label") == "技能节点"
          and node.get("status") == "ready" and node.get("run_count") == 0, str(made.get("error", "")))

    _, missing_node = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/reference", {
        "kind": "skill", "ref_id": "sk-not-exist", "title": "不存在技能", "text": "错误节点",
    })
    missing_id = (missing_node.get("card") or {}).get("id", "")
    code, missing = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/cards/{missing_id}/skill-run", {})
    check("不存在的技能不能启动", code == 400 and "没有可运行的技能" in missing.get("error", ""),
          str(missing.get("error", "")))
    _, opinion = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/cards", {"text": "错误节点类型"})
    wrong_id = (opinion.get("card") or {}).get("id", "")
    code, wrong = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/cards/{wrong_id}/skill-run", {})
    check("非技能节点不能启动技能", code == 400 and "技能节点" in wrong.get("error", ""), str(wrong.get("error", "")))

    code, started = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/cards/{node_id}/skill-run", {})
    task = started.get("task") or {}
    task_id = task.get("id", "")
    source = started.get("card") or {}
    check("点击后只创建当前技能的单步任务并累计次数",
          code == 200 and task.get("steps") == ["parse"] and source.get("id") == node_id
          and source.get("run_count") == 1 and source.get("last_task_id") == task_id
          and bool(source.get("last_run_at")), str(started.get("error", "")))
    waiting = _wait(base, task_id, ("awaiting_confirmation", "failed"))
    check("技能执行完仍停在原确认门",
          waiting.get("status") == "awaiting_confirmation" and waiting.get("pending_step") == "parse",
          str(waiting.get("status")))
    code, blocked = _req(base, "POST", f"/api/projects/{SKILL_PROJECT}/board/cards/{node_id}/skill-run", {})
    check("等待确认时禁止重复启动技能", code == 400 and "确认" in blocked.get("error", ""), str(blocked.get("error", "")))
    _, board_waiting = _req(base, "GET", f"/api/projects/{SKILL_PROJECT}/board")
    persisted = next((c for c in board_waiting.get("cards", []) if c.get("id") == node_id), {})
    _, runs = _req(base, "GET", f"/api/projects/{SKILL_PROJECT}/step-runs")
    record = (runs.get("runs") or {}).get("parse") or {}
    check("节点运行元数据与既有步骤对账均已持久化",
          persisted.get("run_count") == 1 and persisted.get("last_task_id") == task_id
          and record.get("task_id") == task_id and record.get("status") == "done", str(record)[:120])

    _req(base, "POST", f"/api/tasks/{task_id}/confirm", {"comment": "自检确认技能节点"})
    finished = _wait(base, task_id, ("done", "failed"))
    check("确认后单步任务正常完成", finished.get("status") == "done", str(finished.get("status")))
    _, board_done = _req(base, "GET", f"/api/projects/{SKILL_PROJECT}/board")
    flow_nodes = ((board_done.get("flow") or {}).get("nodes") or [])
    parse_node = next((n for n in flow_nodes if n.get("kind") == "step" and n.get("ref") == "parse"), {})
    strategy_node = next((n for n in flow_nodes if n.get("kind") == "step" and n.get("ref") == "strategy"), {})
    check("确认同步流程节点且不会自动执行下游",
          parse_node.get("status") == "confirmed" and strategy_node.get("status") != "confirmed",
          f"parse={parse_node.get('status')} strategy={strategy_node.get('status')}")
    _req(base, "DELETE", f"/api/projects/{SKILL_PROJECT}")


def part_board_output(ctx: Ctx) -> None:
    """成果只读挂到画布：同一成果只保留一个节点，且不改动原文件。"""
    base = ctx.base
    check = ctx.check
    print("4b-6. 成果节点：只读挂载、重复复用与非法成果拒绝")
    _req(base, "DELETE", f"/api/projects/{OUTPUT_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检成果节点", "use_sample": True, "folder": OUTPUT_PROJECT,
    })
    check("可创建成果节点独立验收项目",
          code == 200 and (created.get("project") or {}).get("id") == OUTPUT_PROJECT, str(created.get("error", "")))
    root = project_root(OUTPUT_PROJECT)
    (root / "strategy").mkdir(parents=True, exist_ok=True)
    (root / "strategy" / "strategy.md").write_text("# 自检成果\n只读成果节点自检内容。\n", encoding="utf-8")

    code, listed = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board/outputs")
    item = next((i for i in (listed.get("items") or []) if i.get("id") == "strategy_md"), {})
    check("已有成果可列出并标明只读",
          code == 200 and bool(item.get("title")) and "/files/" in str(item.get("url") or "")
          and "只读" in str(item.get("summary") or ""), str(listed.get("error", "")))

    code, made = _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/board/outputs", {"key": "strategy_md"})
    card = made.get("card") or {}
    card_id = card.get("id", "")
    check("成果可挂成只读节点",
          code == 200 and card.get("ref_kind") == "output" and card.get("label") == "成果节点"
          and card.get("status") == "done" and str(card.get("url", "")).endswith("strategy.md"),
          str(made.get("error", "")))

    code, again = _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/board/outputs", {"key": "strategy_md"})
    _, board_now = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board")
    output_cards = [c for c in board_now.get("cards", []) if c.get("ref_kind") == "output"]
    check("同一成果重复添加复用同一节点",
          code == 200 and again.get("existed") is True
          and (again.get("card") or {}).get("id") == card_id and len(output_cards) == 1,
          f"existed={again.get('existed')} cards={len(output_cards)}")

    code, bad = _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/board/outputs", {"key": "not-exist"})
    check("不存在的成果拒绝挂载", code == 400 and "成果不存在" in bad.get("error", ""), str(bad.get("error", "")))
    code, wrong = _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/board/cards/{card_id}/skill-run", {})
    check("成果节点不能当技能运行", code == 400 and "技能节点" in wrong.get("error", ""), str(wrong.get("error", "")))

    check("文字成果标明可编辑且初始无历史",
          item.get("editable") is True and item.get("history_count") == 0,
          f"editable={item.get('editable')} history={item.get('history_count')}")
    check("成果节点保存编辑入口标记", card.get("editable") is True, str(card.get("editable")))
    _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/overrides/strategy_md", {"content": "# 覆盖第一版\n"})
    _req(base, "POST", f"/api/projects/{OUTPUT_PROJECT}/overrides/strategy_md", {"content": "# 覆盖第二版\n"})
    _, relisted = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board/outputs")
    live = next((i for i in (relisted.get("items") or []) if i.get("id") == "strategy_md"), {})
    check("覆盖后成果标记用户版本并累计历史",
          live.get("overridden") is True and live.get("history_count") == 1
          and "/studio/overrides/" in str(live.get("url") or ""),
          f"overridden={live.get('overridden')} history={live.get('history_count')} url={live.get('url')}")

    code, exported = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board/outputs/strategy_md/export")
    page = str(exported.get("html") or "")
    check("成果可导出为单文件 HTML",
          code == 200 and exported.get("filename") == "strategy_md.html"
          and exported.get("source") == "user" and "<h1>" in page and "覆盖第二版" in page,
          f"filename={exported.get('filename')} source={exported.get('source')}")

    _, hist = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/overrides/strategy_md/history")
    name = ((hist.get("items") or [{}])[0] or {}).get("name", "")
    code, hist_export = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board/outputs/strategy_md/export?name={name}")
    check("历史版本可单独导出",
          code == 200 and "覆盖第一版" in str(hist_export.get("html") or "")
          and name and name in str(hist_export.get("filename") or ""),
          f"name={name} filename={hist_export.get('filename')}")

    code, noexp = _req(base, "GET", f"/api/projects/{OUTPUT_PROJECT}/board/outputs/not-exist/export")
    check("不支持的成果拒绝导出", code == 400 and "不支持导出" in noexp.get("error", ""), str(noexp.get("error", "")))
    _req(base, "DELETE", f"/api/projects/{OUTPUT_PROJECT}")


def part_board_refcard(ctx: Ctx) -> None:
    """参考图解读卡挂上画布：上传即生成待确认节点，确认后带入 AI 上下文。"""
    base = ctx.base
    check = ctx.check
    print("4b-7. 参考图解读卡：上传成节点、重复复用、就地编辑、确认与兜底")
    _req(base, "DELETE", f"/api/projects/{REFCARD_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检解读卡节点", "use_sample": True, "folder": REFCARD_PROJECT,
    })
    check("可创建解读卡独立验收项目",
          code == 200 and (created.get("project") or {}).get("id") == REFCARD_PROJECT, str(created.get("error", "")))

    code, empty = _req(base, "GET", f"/api/projects/{REFCARD_PROJECT}/board/refcards")
    check("新项目解读卡清单为空", code == 200 and (empty.get("items") or []) == [], str(empty.get("error", "")))

    code, made = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards", {
        "image_data": jpeg_dataurl(), "filename": "自检参考图.jpg", "kind": "参考图",
        "title": "自检：黄昏院落参考", "notes": "只借鉴材质与灯光",
    })
    node = made.get("card") or {}
    refcard = made.get("refcard") or {}
    rid = refcard.get("id", "")
    check("上传草图/参考图即生成待确认解读节点",
          code == 200 and node.get("ref_kind") == "refcard" and node.get("label") == "参考解读"
          and node.get("status") == "pending" and bool(rid) and "/files/" in str(node.get("image_url") or "")
          and len(node.get("borrow") or []) > 0 and bool(node.get("seen")), str(made.get("error", "")))

    _, listed = _req(base, "GET", f"/api/projects/{REFCARD_PROJECT}/board/refcards")
    item = next((i for i in (listed.get("items") or []) if i.get("id") == rid), {})
    check("解读卡列出时标明已在画布并带摘要",
          bool(item) and item.get("in_board") is True and "可借鉴" in str(item.get("summary") or ""), str(item)[:120])

    code, again = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards/{rid}/attach", {})
    _, board_now = _req(base, "GET", f"/api/projects/{REFCARD_PROJECT}/board")
    ref_nodes = [c for c in board_now.get("cards", []) if c.get("ref_kind") == "refcard"]
    check("同一张解读卡重复挂载复用节点",
          code == 200 and again.get("existed") is True and len(ref_nodes) == 1,
          f"existed={again.get('existed')} nodes={len(ref_nodes)}")

    code, edited = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards/{rid}/update", {
        "seen": "主创手改：只借鉴灰瓦与木格栅", "borrow": "灰瓦坡屋顶\n木格栅立面", "avoid": "不照搬高层塔楼",
    })
    node2 = edited.get("card") or {}
    check("画布编辑解读内容写回同一张卡",
          code == 200 and "主创手改" in str(node2.get("seen") or "")
          and "可借鉴：灰瓦坡屋顶" in str(node2.get("text") or ""), str(node2.get("text", ""))[:120])

    code, confirmed = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards/{rid}/confirm", {})
    node3 = confirmed.get("card") or {}
    card3 = confirmed.get("refcard") or {}
    check("画布确认后节点与解读卡同步为已确认",
          code == 200 and node3.get("status") == "confirmed" and node3.get("label") == "参考解读（已确认）"
          and card3.get("status") == "confirmed", f"node={node3.get('status')} card={card3.get('status')}")

    code, chat = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/chat", {"role_id": "assistant", "text": "参考依据是什么？"})
    check("已确认解读自动进入 AI 上下文",
          code == 200 and "主创已确认的参考解读" in str(chat.get("context_used") or ""), str(chat.get("context_used"))[-120:])

    code, manual = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards", {
        "image_data": jpeg_dataurl(), "filename": "自检手填.jpg", "title": "自检：手填参考", "manual": True,
    })
    mnode = manual.get("card") or {}
    check("无看图模型时兜底生成空白解读卡",
          code == 200 and manual.get("fallback") is True and mnode.get("status") == "pending"
          and not (mnode.get("borrow") or []) and bool(mnode.get("image_url")), str(manual.get("error", "")))

    code, bad = _req(base, "POST", f"/api/projects/{REFCARD_PROJECT}/board/refcards/not-exist/attach", {})
    check("不存在的解读卡拒绝挂载", code == 400 and "解读卡不存在" in bad.get("error", ""), str(bad.get("error", "")))

    node_id = node.get("id", "")
    _req(base, "DELETE", f"/api/projects/{REFCARD_PROJECT}/board/cards/{node_id}")
    _, still = _req(base, "GET", f"/api/projects/{REFCARD_PROJECT}/board/refcards")
    check("删除节点不会删除解读卡本身",
          any(i.get("id") == rid for i in (still.get("items") or [])), str(len(still.get("items") or [])))
    _req(base, "DELETE", f"/api/projects/{REFCARD_PROJECT}")


def part_board_tpldraft(ctx: Ctx) -> None:
    """模板草案挂上画布：参考图拆草案、重复复用、确认进模板库、放弃移除节点。"""
    base = ctx.base
    check = ctx.check
    print("4b-8. 模板草案：上传拆解、重复复用、确认进库与放弃清理")
    _req(base, "DELETE", f"/api/projects/{TPLDRAFT_PROJECT}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检模板草案节点", "use_sample": True, "folder": TPLDRAFT_PROJECT,
    })
    check("可创建模板草案独立验收项目",
          code == 200 and (created.get("project") or {}).get("id") == TPLDRAFT_PROJECT, str(created.get("error", "")))

    code, made = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts", {
        "image_data": jpeg_dataurl(), "filename": "自检展板.jpg", "name": "自检：画布草案一",
    })
    node = made.get("card") or {}
    draft = made.get("draft") or {}
    tid = draft.get("id", "")
    check("上传参考图拆出草案并挂成待确认节点",
          code == 200 and node.get("ref_kind") == "tpldraft" and node.get("label") == "模板草案"
          and node.get("status") == "pending" and bool(tid) and bool(node.get("rules"))
          and bool(node.get("archetype")), str(made.get("error", "")))

    _, listed = _req(base, "GET", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts")
    item = next((i for i in (listed.get("items") or []) if i.get("id") == tid), {})
    check("草案清单标明已在画布并带摘要",
          bool(item) and item.get("in_board") is True and "主图区" in str(item.get("summary") or ""), str(item)[:120])

    code, again = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts/{tid}/attach", {})
    _, board_now = _req(base, "GET", f"/api/projects/{TPLDRAFT_PROJECT}/board")
    tpl_nodes = [c for c in board_now.get("cards", []) if c.get("ref_kind") == "tpldraft"]
    check("同一份草案重复挂载复用节点",
          code == 200 and again.get("existed") is True and len(tpl_nodes) == 1,
          f"existed={again.get('existed')} nodes={len(tpl_nodes)}")

    code, confirmed = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts/{tid}/confirm", {})
    node2 = confirmed.get("card") or {}
    tpl2 = confirmed.get("template") or {}
    _, tstate = _req(base, "GET", "/api/templates")
    check("确认后节点标为已确认且草案移出清单",
          code == 200 and node2.get("status") == "confirmed" and node2.get("label") == "模板草案（已确认）"
          and not any(d.get("id") == tid for d in (tstate.get("drafts") or [])), f"node={node2.get('status')}")
    check("确认后模板进入模板库",
          bool(tpl2.get("id")) and any(t.get("id") == tpl2.get("id") for t in (tstate.get("confirmed") or [])),
          str(tpl2.get("name", "")))
    if tpl2.get("id"):
        _req(base, "DELETE", f"/api/templates/confirmed/{tpl2.get('id')}")

    code, made2 = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts", {
        "image_data": jpeg_dataurl(), "filename": "自检展板2.jpg", "name": "自检：画布草案二",
    })
    tid2 = (made2.get("draft") or {}).get("id", "")
    code, dropped = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts/{tid2}/discard", {})
    left = [c for c in (dropped.get("cards") or []) if c.get("ref_id") == tid2 and c.get("ref_kind") == "tpldraft"]
    _, tstate2 = _req(base, "GET", "/api/templates")
    check("放弃草案后草案与画布节点一并移除",
          code == 200 and not left and all(d.get("id") != tid2 for d in (tstate2.get("drafts") or [])),
          f"nodes={len(left)}")

    code, bad = _req(base, "POST", f"/api/projects/{TPLDRAFT_PROJECT}/board/tpldrafts/not-exist/attach", {})
    check("不存在的草案拒绝挂载", code == 400 and "模板草案不存在" in bad.get("error", ""), str(bad.get("error", "")))
    _req(base, "DELETE", f"/api/projects/{TPLDRAFT_PROJECT}")


def part_board_batch(ctx: Ctx) -> None:
    """多图批量解读与模板批量拆解：并排建节点、单张失败不拖累、超限拒绝。"""
    base = ctx.base
    check = ctx.check
    print("4b-9. 批量上传：多图解读、模板批量拆解、部分失败与超限")
    project = "selftest-batch-node"
    _req(base, "DELETE", f"/api/projects/{project}")
    code, created = _req(base, "POST", "/api/projects", {
        "name": "自检批量节点", "use_sample": True, "folder": project,
    })
    check("可创建批量验收项目",
          code == 200 and (created.get("project") or {}).get("id") == project, str(created.get("error", "")))

    imgs = [{"image_data": jpeg_dataurl(), "filename": f"批量{i}.jpg"} for i in (1, 2, 3)]
    code, batch = _req(base, "POST", f"/api/projects/{project}/board/refcards", {"images": imgs, "kind": "参考图"})
    nodes = [c for c in (batch.get("cards") or []) if c.get("ref_kind") == "refcard"]
    xs = [float(c.get("x", 0)) for c in nodes]
    ys = {float(c.get("y", 0)) for c in nodes}
    check("多图解读一次生成并排节点",
          code == 200 and batch.get("batch") is True and batch.get("ok_count") == 3
          and len(nodes) == 3 and len(set(xs)) == 3 and len(ys) == 1, f"ok={batch.get('ok_count')} nodes={len(nodes)}")

    code, partial = _req(base, "POST", f"/api/projects/{project}/board/refcards", {"images": [
        {"image_data": jpeg_dataurl(), "filename": "可用.jpg"},
        {"image_data": "data:image/png;base64,bm90LWFuLWltYWdl", "filename": "坏图.png"},
    ]})
    check("单张图片失败不拖累其它张",
          code == 200 and partial.get("ok_count") == 1 and partial.get("fail_count") == 1
          and partial.get("errors", [{}])[0].get("filename") == "坏图.png", str(partial.get("errors"))[:120])

    too_many = [{"image_data": jpeg_dataurl(), "filename": f"超限{i}.jpg"} for i in range(7)]
    code, over = _req(base, "POST", f"/api/projects/{project}/board/refcards", {"images": too_many})
    check("超过批量上限被拒绝", code == 400 and "一次最多 6 张" in over.get("error", ""), str(over.get("error"))[:80])

    code, tbatch = _req(base, "POST", f"/api/projects/{project}/board/tpldrafts", {"images": [
        {"image_data": jpeg_dataurl(), "filename": "展板甲.jpg"},
        {"image_data": jpeg_dataurl(), "filename": "展板乙.jpg"},
    ], "name": "自检批量草案"})
    tnodes = [c for c in (tbatch.get("cards") or []) if c.get("ref_kind") == "tpldraft"]
    tx = [float(c.get("x", 0)) for c in tnodes]
    check("模板参考图批量拆解并排成节点",
          code == 200 and tbatch.get("ok_count") == 2 and len(tnodes) == 2 and len(set(tx)) == 2,
          f"ok={tbatch.get('ok_count')} nodes={len(tnodes)}")

    code, tpart = _req(base, "POST", f"/api/projects/{project}/board/tpldrafts", {"images": [
        {"image_data": jpeg_dataurl(), "filename": "展板丙.jpg"},
        {"image_data": "data:image/png;base64,bm90LWFuLWltYWdl", "filename": "坏展板.png"},
    ]})
    check("模板拆解单张失败时保留成功项",
          code == 200 and tpart.get("ok_count") == 1 and tpart.get("fail_count") == 1, str(tpart.get("errors"))[:120])

    for item in (tbatch.get("items") or []) + (tpart.get("items") or []):
        if item.get("draft_id"):
            _req(base, "POST", f"/api/projects/{project}/board/tpldrafts/{item['draft_id']}/discard", {})
    _req(base, "DELETE", f"/api/projects/{project}")
