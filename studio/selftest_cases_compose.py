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
