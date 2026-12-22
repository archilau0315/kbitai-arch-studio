# -*- coding: utf-8 -*-
"""画布就地提意见：按点击位置落卡、一次保存即为主创约束、超长拒绝（自检用例分区）。"""
from __future__ import annotations

from .selftest_support import Ctx, req as _req, TEST_PROJECT


def part_board_compose(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("4d. 就地提意见：意见卡落在点击位置，可同时存为长期约束")
    code, added = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检就地意见：这一版入口只保留一个，入口广场向东移。", "x": 640, "y": 420,
    })
    card = added.get("card") or {}
    cid = card.get("id", "")
    check("意见卡落在点击位置", code == 200 and card.get("x") == 640 and card.get("y") == 420, str(card)[:100])
    check("就地意见默认只是意见、不带约束标记", card.get("intent_at") is None, str(card.get("intent_at")))

    code, with_intent = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检就地约束：屋顶绿化只做北侧，南侧让给光伏。", "x": 300, "y": 260, "as_constraint": True,
    })
    c2 = with_intent.get("card") or {}
    c2id = c2.get("id", "")
    check("勾选长期约束时一次保存即生效", code == 200 and bool(c2.get("intent_at")), str(c2)[:100])
    code, intents = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/intents")
    texts = [str(i.get("text") or "") for i in (intents.get("items") or [])]
    check("约束已写入主创约束清单", any("屋顶绿化只做北侧" in x for x in texts), str(texts)[:120])

    code, dup = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{c2id}/to-intent", {})
    check("已是约束的意见不会重复添加", code != 200 and "已经加为主创约束" in str(dup), str(dup)[:100])

    code, too_long = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检超长约束" + "长" * 640, "x": 120, "y": 120, "as_constraint": True,
    })
    check("勾选长期约束时超长直接拒绝", code != 200 and "600" in str(too_long), str(too_long)[:100])
    code, after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    left = [c for c in (after.get("cards") or []) if c.get("id") in (cid, c2id)]
    check("被拒绝的请求不会留下卡片", len(left) == 2, str(len(left)))

    # 收尾：清掉本分区产生的卡片与约束，避免影响后续分区
    for card_id in (cid, c2id):
        if card_id:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{card_id}")
    for item in (intents.get("items") or []):
        if str(item.get("text") or "").startswith("自检就地约束"):
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/intents/{item.get('id')}")


def part_board_region(ctx: Ctx) -> None:
    """圈选图纸局部批注：区域随意见卡保存，约束与交办都带上位置说明。"""
    base = ctx.base
    check = ctx.check
    print("4e. 圈选图纸局部批注：区域随卡片保存，AI 只针对这一块")
    code, va = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
    assets = va.get("items") or []
    if not assets:
        check("圈选批注需要一张项目图片", False, "项目里没有可圈选的图片")
        return
    code, img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
        "source_rels": [assets[0]["rel"]], "title": "自检圈注图",
    })
    pic = (img.get("created") or [{}])[0]
    pic_id = pic.get("id", "")
    check("圈注用图片卡已就位", code == 200 and bool(pic.get("image_url")), str(pic)[:100])

    code, circled = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检圈注：这块窗墙比太大，建议压到 40% 以下。", "x": 900, "y": 200,
        "region": {"x": 0.5, "y": 0.2, "w": 0.3, "h": 0.2}, "region_of": pic_id,
    })
    rc = circled.get("card") or {}
    rcid = rc.get("id", "")
    check("圈注区域随意见卡保存", code == 200 and rc.get("region", {}).get("w") == 0.3 and rc.get("region_of") == pic_id, str(rc)[:120])
    check("圈注自动带上原图标题与预览地址", rc.get("ref_title") == "自检圈注图" and bool(rc.get("region_url")), str(rc.get("ref_title")))

    code, out = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检越界圈注", "region": {"x": 0.9, "y": 0.1, "w": 0.3, "h": 0.2}, "region_of": pic_id,
    })
    check("圈注区域超出图片会被拒绝", code != 200 and "超出" in str(out), str(out)[:100])
    code, tiny = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检过小圈注", "region": {"x": 0.1, "y": 0.1, "w": 0.01, "h": 0.2}, "region_of": pic_id,
    })
    check("圈注区域过小会被拒绝", code != 200 and "太小" in str(tiny), str(tiny)[:100])
    code, orphan = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检无源圈注", "region": {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2},
    })
    check("圈注必须指定图片卡", code != 200 and "圈注" in str(orphan), str(orphan)[:100])
    code, missing = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检源卡不存在", "region": {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2}, "region_of": "bdnotexist",
    })
    check("圈注来源卡不存在会被拒绝", code != 200 and "不存在" in str(missing), str(missing)[:100])

    code, constrained = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检圈注约束：这块立面材质换成哑光。", "x": 900, "y": 420, "as_constraint": True,
        "region": {"x": 0.6, "y": 0.6, "w": 0.2, "h": 0.2}, "region_of": pic_id,
    })
    rid2 = (constrained.get("card") or {}).get("id", "")
    code, intents = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/intents")
    hit = [str(i.get("text") or "") for i in (intents.get("items") or []) if "自检圈注约束" in str(i.get("text") or "")]
    check("圈注写成长约束时带上区域方位", bool(hit) and "区域" in hit[0] and "右下" in hit[0], str(hit)[:120])

    # 收尾：删掉本分区卡片、约束与图片卡
    for card_id in (rcid, rid2, pic_id):
        if card_id:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{card_id}")
    for item in (intents.get("items") or []):
        if str(item.get("text") or "").startswith("关于《自检圈注图》"):
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/intents/{item.get('id')}")


def part_board_arrows(ctx: Ctx) -> None:
    """画布箭头：两张卡连一条指向，重复不加、删卡自动清理。"""
    base = ctx.base
    check = ctx.check
    print("4f. 画布箭头：指向另一张卡，重复不加、删卡自动清理")
    code, a1 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检箭头起点卡", "x": 120, "y": 640,
    })
    code, a2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检箭头终点卡", "x": 620, "y": 640,
    })
    from_id = (a1.get("card") or {}).get("id", "")
    to_id = (a2.get("card") or {}).get("id", "")
    check("箭头两端卡片就位", bool(from_id) and bool(to_id) and from_id != to_id, f"{from_id}/{to_id}")

    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/arrows", {
        "from_id": from_id, "to_id": to_id,
    })
    arrow = made.get("arrow") or {}
    arrow_id = arrow.get("id", "")
    check("箭头已保存并能回读端点", code == 200 and arrow.get("from_id") == from_id and arrow.get("to_id") == to_id, str(arrow)[:100])
    check("新箭头不算重复", made.get("existed") is False, str(made.get("existed")))
    code, again = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/arrows", {
        "from_id": from_id, "to_id": to_id,
    })
    check("同一对卡片重复连箭头只保留一条", again.get("existed") is True and len(again.get("arrows") or []) == 1, str(len(again.get("arrows") or [])))

    code, self_ref = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/arrows", {
        "from_id": from_id, "to_id": from_id,
    })
    check("箭头不能指向自己", code != 200 and "指向自己" in str(self_ref), str(self_ref)[:100])
    code, ghost = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/arrows", {
        "from_id": from_id, "to_id": "bdnotexist",
    })
    check("端点卡片不存在会被拒绝", code != 200 and "不存在" in str(ghost), str(ghost)[:100])

    code, view = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    check("画布视图一并返回箭头", len(view.get("arrows") or []) == 1, str(len(view.get("arrows") or [])))

    code, removed = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{to_id}")
    view_after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")[1]
    check("删掉端点卡片后箭头自动清理", code == 200 and not (view_after.get("arrows") or []), str(view_after.get("arrows")))

    code, missing = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/arrows/{arrow_id}")
    check("删除已不存在的箭头会被拒绝", code != 200 and "不存在" in str(missing), str(missing)[:100])

    # 再连一条，专门验证删除箭头的接口本身
    code, a3 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检箭头终点卡二", "x": 620, "y": 780,
    })
    to2 = (a3.get("card") or {}).get("id", "")
    made2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/arrows", {"from_id": from_id, "to_id": to2})[1]
    code, gone = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/arrows/{(made2.get('arrow') or {}).get('id', '')}")
    check("箭头可单独删除", code == 200 and not (gone.get("arrows") or []), str(gone.get("arrows")))

    for card_id in (from_id, to2):
        if card_id:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{card_id}")


def part_board_zoom(ctx: Ctx) -> None:
    """圈选区域局部处理：圈出的一块裁成独立卡片，原图不动，还能继续放大。"""
    base = ctx.base
    check = ctx.check
    print("4g. 圈选区域局部处理：裁出这一块单独成图，原图不动、可继续放大")
    assets = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")[1].get("items") or []
    if not assets:
        check("局部放大需要一张项目图片", False, "项目里没有可圈选的图片")
        return
    code, img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
        "source_rels": [assets[0]["rel"]], "title": "自检放大图",
    })
    pic = (img.get("created") or [{}])[0]
    pic_id = pic.get("id", "")
    check("待放大的图片卡已就位", code == 200 and bool(pic.get("image_url")), str(pic)[:100])

    region = {"x": 0.4, "y": 0.3, "w": 0.3, "h": 0.25}
    code, zoomed = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/zoom", {"region": region})
    zc = zoomed.get("card") or {}
    zid = zc.get("id", "")
    check("圈出的区域已单独成图并挂成卡片", code == 200 and bool(zc.get("zoom_rel")) and zc.get("region_of") == pic_id, str(zc)[:140])
    check("局部放大卡默认待确认、不改原图", zc.get("status") == "pending" and zc.get("parent_id") == pic_id, f"{zc.get('status')}/{zc.get('parent_id')}")
    check("放大图带上裁切后的实际像素尺寸", (zoomed.get("zoom") or {}).get("width", 0) > 0, str(zoomed.get("zoom")))

    code, svg = _req(base, "GET", f"/files/{TEST_PROJECT}/{zc.get('zoom_rel', '')}")
    check("放大图能直接打开（自包含 SVG）", code == 200 and "<svg" in str(svg.get("_raw", "")), str(code))
    code, origin = _req(base, "GET", pic.get("image_url", ""))
    check("原图仍然完好、未被裁改", code == 200, str(code))

    code, again = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{zid}/zoom", {
        "region": {"x": 0.2, "y": 0.2, "w": 0.4, "h": 0.4},
    })
    z2 = again.get("card") or {}
    z2id = z2.get("id", "")
    check("放大图上还能继续圈选放大（越看越细）", code == 200 and z2.get("region_of") == zid, str(z2)[:140])

    code, empty = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/zoom", {})
    check("没圈区域时直接拒绝", code != 200 and "圈出" in str(empty), str(empty)[:100])
    code, ghost = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/bdnotexist/zoom", {"region": region})
    check("源卡不存在会被拒绝", code != 200 and "不存在" in str(ghost), str(ghost)[:100])

    # 收尾：删掉放大卡应连带清掉临时 SVG，且不影响原图卡
    if z2id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{z2id}")
    code, _ = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{zid}")
    gone = _req(base, "GET", f"/files/{TEST_PROJECT}/{zc.get('zoom_rel', '')}")[0]
    check("删掉放大卡会清掉临时裁图", code == 200 and gone != 200, str(gone))
    code, origin = _req(base, "GET", pic.get("image_url", ""))
    check("清掉放大卡后原图仍在", code == 200, str(code))
    if pic_id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}")


def part_board_receipt(ctx: Ctx) -> None:
    """AI 先回执再执行：先给“理解/改什么/影响/不动”，确认后才允许执行。"""
    base = ctx.base
    check = ctx.check
    print("4h. AI 先回执再执行：确认要改什么，AI 才动手")
    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检回执：入口雨棚出挑太长，收到 1.5 米以内。", "x": 760, "y": 520,
    })
    cid = (made.get("card") or {}).get("id", "")
    check("回执用意见卡已就位", code == 200 and bool(cid), str(made)[:100])

    code, rc = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/receipt", {})
    card = rc.get("card") or {}
    receipt = card.get("receipt") or {}
    filled = all(str(receipt.get(k) or "").strip() for k in ("understand", "plan", "impact", "keep"))
    check("AI 先只给回执：四行都写清楚", code == 200 and filled and receipt.get("status") == "pending", str(receipt)[:140])
    code, board_now = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    replies = [c for c in (board_now.get("cards") or []) if c.get("type") == "reply" and c.get("parent_id") == cid]
    check("还没确认时 AI 不执行、不产生回应", not replies, str(len(replies)))

    code, blocked = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/ask", {})
    check("回执未确认就执行会被拒绝", code != 200 and "回执" in str(blocked), str(blocked)[:100])

    code, edited = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/receipt/confirm", {
        "fields": {"plan": "自检改写：只调整入口雨棚出挑，不改立面其它部分。"},
    })
    rc2 = (edited.get("card") or {}).get("receipt") or {}
    check("确认时可先改回执文字", code == 200 and "自检改写" in str(rc2.get("plan") or ""), str(rc2)[:120])
    check("回执确认后标记已改并记时间", rc2.get("edited") is True and rc2.get("status") == "confirmed", str(rc2.get("status")))

    code, again = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/receipt/confirm", {})
    check("同一条回执不能重复确认", code != 200 and "确认" in str(again), str(again)[:100])

    code, asked = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/ask", {})
    check("回执确认后 AI 才执行（生成待确认建议）", code == 200 and (asked.get("card") or {}).get("type") == "reply", str(asked)[:100])
    code, after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    me = next((c for c in (after.get("cards") or []) if c.get("id") == cid), {})
    check("执行完回执标为已执行", (me.get("receipt") or {}).get("status") == "done", str((me.get("receipt") or {}).get("status")))

    code, redo = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}/receipt", {})
    check("可以重新回执（回到待确认）", code == 200 and (redo.get("card") or {}).get("receipt", {}).get("status") == "pending", str(code))

    assets = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")[1].get("items") or []
    pic_id = ""
    if assets:
        img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
            "source_rels": [assets[0]["rel"]], "title": "自检回执图",
        })[1]
        pic_id = (img.get("created") or [{}])[0].get("id", "")
    if pic_id:
        code, wrong = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/receipt", {})
        check("只有意见卡能先看回执", code != 200 and "意见卡" in str(wrong), str(wrong)[:100])
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}")
    code, ghost = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/bdnotexist/receipt", {})
    check("意见卡不存在会被拒绝", code != 200 and "不存在" in str(ghost), str(ghost)[:100])

    if cid:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}")


def part_board_redraw(ctx: Ctx) -> None:
    """圈选区域直接局部重绘：只重出圈住的那一块，拼回副本，原图不动。"""
    base = ctx.base
    check = ctx.check
    print("4i. 圈选区域直接局部重绘：只重出这一块，原图不动")
    assets = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")[1].get("items") or []
    if not assets:
        check("局部重绘需要一张项目图片", False, "项目里没有可重绘的图片")
        return
    code, img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
        "source_rels": [assets[0]["rel"]], "title": "自检重绘图",
    })
    pic = (img.get("created") or [{}])[0]
    pic_id = pic.get("id", "")
    check("待重绘的图片卡已就位", code == 200 and bool(pic.get("image_url")), str(pic)[:100])

    region = {"x": 0.45, "y": 0.35, "w": 0.25, "h": 0.2}
    code, red = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/redraw", {
        "region": region, "prompt": "自检重绘：雨棚改成更轻的悬挑，材质保持木色。",
    })
    rc = red.get("card") or {}
    rid = rc.get("id", "")
    check("圈住的这一块已重出并挂成卡片", code == 200 and bool(rc.get("redraw_rel")) and rc.get("region_of") == pic_id, str(rc)[:140])
    check("重绘卡默认待确认、不覆盖原图", rc.get("status") == "pending" and rc.get("parent_id") == pic_id, f"{rc.get('status')}/{rc.get('parent_id')}")
    check("重绘来源与要求都记在卡上", rc.get("redraw_source") in ("ai", "offline") and "自检重绘" in str(rc.get("redraw_prompt") or ""), str(rc.get("redraw_source")))

    code, png = _req(base, "GET", f"/files/{TEST_PROJECT}/{rc.get('redraw_rel', '')}")
    check("重绘结果是可直接打开的图片", code == 200 and "PNG" in str(png.get("_raw", ""))[:8], str(code))
    code, origin = _req(base, "GET", pic.get("image_url", ""))
    check("原图仍然完好、未被改写", code == 200, str(code))

    code, empty = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/redraw", {"prompt": "随便改"})
    check("没圈区域时直接拒绝", code != 200 and "圈出" in str(empty), str(empty)[:100])
    code, noask = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}/redraw", {"region": region})
    check("没写要怎么改时直接拒绝", code != 200 and "写清楚" in str(noask), str(noask)[:100])
    code, ghost = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/bdnotexist/redraw", {"region": region, "prompt": "改一下"})
    check("源卡不存在会被拒绝", code != 200 and "不存在" in str(ghost), str(ghost)[:100])

    if rid:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{rid}")
    gone = _req(base, "GET", f"/files/{TEST_PROJECT}/{rc.get('redraw_rel', '')}")[0]
    check("删掉重绘卡会清掉临时图片", gone != 200, str(gone))
    if pic_id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{pic_id}")


def part_board_history(ctx: Ctx) -> None:
    """画布撤销/重做与操作历史：每次改动留一步，可整份退回再重做。"""
    base = ctx.base
    check = ctx.check
    print("4j. 画布撤销 / 重做与操作历史：改动可退可回")
    code, mk = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检历史：这张卡会被撤销再重做。", "x": 980, "y": 640,
    })
    cid = (mk.get("card") or {}).get("id", "")
    check("历史用意见卡已就位", code == 200 and bool(cid), str(mk)[:100])

    code, st = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board-history")
    hist = st.get("history") or {}
    first = (hist.get("items") or [{}])[0]
    check("画布改动会自动记一步历史", code == 200 and hist.get("can_undo") is True, str(hist)[:120])
    check("历史上记的是人话标签与时间", "卡片" in str(first.get("label")) and bool(first.get("at")), str(first)[:100])

    code, un = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board-history/undo", {})
    gone = not any(c.get("id") == cid for c in (un.get("cards") or []))
    check("撤销后退回上一步（卡片消失）", code == 200 and gone, str(code))
    check("撤销后可以重做", (un.get("history") or {}).get("can_redo") is True, str(un.get("history"))[:110])

    code, redone = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board-history/redo", {})
    back = any(c.get("id") == cid for c in (redone.get("cards") or []))
    check("重做后卡片又回来了", code == 200 and back, str(code))

    _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board-history/undo", {})
    code, mk2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
        "text": "自检历史：新的改动会清掉重做分支。", "x": 1020, "y": 680,
    })
    cid2 = (mk2.get("card") or {}).get("id", "")
    code, bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board-history/redo", {})
    check("有新改动后旧的“重做”失效", code != 200 and "重做" in str(bad), str(bad)[:100])

    _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{cid2}")
    code, un2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board-history/undo", {})
    check("删掉的卡片可以撤销回来", code == 200 and any(c.get("id") == cid2 for c in (un2.get("cards") or [])), str(code))

    for card_id in (cid2, cid):
        if card_id:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{card_id}")


def part_board_ux(ctx: Ctx) -> None:
    """性能与易用性：图片懒加载、卡片隔离重绘、空画布引导与快捷键。"""
    base = ctx.base
    check = ctx.check
    print("4k. 性能与易用性：懒加载图片、引导卡与快捷键")
    for name, must in (
        ("board_ux.js", "bindShortcuts"),
        ("board_ux.css", "contain: layout style"),
        ("board_card.js", 'loading="lazy"'),
        ("board.js", "perfHintHtml"),
        ("board_history.js", "boardUndo"),
    ):
        code, page = _req(base, "GET", f"/static/{name}")
        raw = str(page.get("_raw") or "")
        check(f"{name} 已带本轮优化", code == 200 and must in raw, f"{code}/{must}")
    code, home = _req(base, "GET", "/")
    raw = str(home.get("_raw") or "")
    check("首页已引入性能与引导样式", code == 200 and "board_ux.css" in raw, str(code))
    code, ux = _req(base, "GET", "/static/board_ux.js")
    raw = str(ux.get("_raw") or "")
    check("空画布有三步引导，并写明撤销/重做快捷键",
          code == 200 and "三步就够" in raw and "Ctrl + Z" in raw and "escape" in raw, str(code))

def part_board_mobile(ctx: Ctx) -> None:
    """移动端适配：窄屏首屏让给画布、触摸可圈选、按钮够大好点。"""
    base = ctx.base
    check = ctx.check
    print("4l. 移动端适配：窄屏布局、触摸圈选与按钮尺寸")
    code, css = _req(base, "GET", "/static/board_mobile.css")
    raw = str(css.get("_raw") or "")
    check("移动端样式表可访问", code == 200 and len(raw) > 300, f"{code}/{len(raw)}")
    for label, must in (
        ("平板断点", "@media (max-width: 820px)"),
        ("手机断点", "@media (max-width: 520px)"),
        ("触摸圈选不滚页面", "touch-action: none"),
        ("窄屏侧栏横向滑动", "overflow-x: auto"),
        ("手指可点的按钮高度", "min-height: 40px"),
        ("底部输入条收紧", "#ask-root"),
    ):
        check(f"移动端：{label}", must in raw, must)
    code, home = _req(base, "GET", "/")
    check("首页已引入移动端样式", code == 200 and "board_mobile.css" in str(home.get("_raw") or ""), str(code))

def part_board_merge(ctx: Ctx) -> None:
    """新旧差异对比与合并：逐行挑选合成新版本，默认保留我的，两版原文都不动。"""
    base = ctx.base
    check = ctx.check
    print("4m. 新旧差异对比与合并：逐行挑选、默认保留我的")
    mine = "自检合并：入口雨棚太重\n希望更轻\n保留檐口比例"
    other = "自检合并：入口雨棚太重\n希望更轻\n改成木格栅雨棚"
    code, a = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": mine, "role_id": "form", "x": 240, "y": 640})
    aid = (a.get("card") or {}).get("id", "")
    code2, b = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {"text": other, "role_id": "form", "x": 640, "y": 640})
    bid = (b.get("card") or {}).get("id", "")
    check("合并前置：两张内容不同的卡片", code == 200 and code2 == 200 and bool(aid) and bool(bid), str(a.get("error", "")))
    code, plan = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{aid}/merge-plan?other={bid}")
    rows = plan.get("lines") or []
    keep = [r for r in rows if r.get("keep")]
    check("合并计划：逐行给出，我的行默认勾上、新建议独有的默认不勾",
          code == 200 and len(rows) == 4 and len(keep) == 3 and len([r for r in rows if not r.get("in_base")]) == 1,
          f"{len(rows)}/{len(keep)}")
    check("合并计划：标清每行来源", code == 200 and len([r for r in rows if r.get("in_base") and r.get("in_other")]) == 2, str(len(rows)))
    code, m1 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{aid}/merge",
                    {"other_id": bid, "lines": [r["text"] for r in keep]})
    card = m1.get("card") or {}
    check("按勾选合并：生成一版新候选",
          code == 200 and card.get("type") == "candidate" and str(card.get("text") or "").count("\n") == 2,
          str(m1.get("error", "")))
    check("合并卡记下两个来源与说明",
          sorted(card.get("merged_from") or []) == sorted([aid, bid]) and "手工合并" in str(card.get("merged_note") or ""),
          str(card.get("merged_note") or ""))
    cards = {c.get("id"): c for c in (m1.get("cards") or [])}
    check("合并后原件与另一版原文都没被改",
          (cards.get(aid) or {}).get("text") == mine and (cards.get(bid) or {}).get("text") == other, "原文被改动")
    code, m2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{aid}/merge",
                    {"other_id": bid, "lines": [r["text"] for r in rows]})
    check("再合并一次：版本号递增", code == 200 and int((m2.get("card") or {}).get("version") or 0) == 2,
          str((m2.get("card") or {}).get("version")))
    code, empty = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{aid}/merge", {"other_id": bid, "lines": []})
    check("不勾任何行不给合并", code == 400, str(empty.get("error", "")))
    code, same = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board/cards/{aid}/merge-plan?other={aid}")
    check("同一张卡不能与自己合并", code == 400, str(same.get("error", "")))
    code, js = _req(base, "GET", "/static/board_compare.js")
    raw = str(js.get("_raw") or "")
    check("画布有逐行合并面板与三选入口",
          code == 200 and "boardMergeHtml" in raw and "btn-bmerge-ok" in raw and "只留我的" in raw, str(code))
    for cid in [aid, bid, str(card.get("id") or ""), str((m2.get("card") or {}).get("id") or "")]:
        if cid:
            _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{cid}")
    code, after = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
    left = [c.get("id") for c in (after.get("cards") or [])]
    check("合并自检不留痕迹", aid not in left and bid not in left, "仍有测试卡残留")
