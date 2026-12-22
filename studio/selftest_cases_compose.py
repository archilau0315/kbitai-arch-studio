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
