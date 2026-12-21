"""画布增强自检分区：版本谱系 + 资产引用及当次 AI 参考快照（本机模拟模型）。"""
from __future__ import annotations

from .selftest_support import Ctx, TEST_PROJECT, req as _req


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
