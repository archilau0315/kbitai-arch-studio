"""统一输入的本地智能路由：一句话 → 动作类型 + 专业角色，不依赖模型、离线可用。

动作四类：confirm（确认/否决当前闸门）、image（AI 生图）、opinion（画布意见卡）、chat（专业对话）。
角色与 roles.ROLES 一致；无命中时回退主创助理（总控）。规则只做子串匹配，中文可靠、零依赖。
选中感知：传入选中的卡片 / 步骤节点后，目标绑定选中对象，并给出意图预览、影响范围与低置信澄清候选。
"""
from __future__ import annotations

from .roles import ROLE_MAP

# 强词 3 分（指向明确的专业术语），弱词 1 分（可能跨界）；每个词只计一次。
ROLE_LEXICON: dict[str, dict[str, list[str]]] = {
    "site": {
        "strong": ["退线", "总图", "总平", "出入口", "消防", "环道", "城市界面", "交通组织", "车行", "人行",
                   "容积率", "建筑密度", "限高", "红线", "日照", "停车位", "路网", "场地竖向", "流线"],
        "weak": ["用地", "场地", "道路", "停车", "路口", "沿街", "界面"],
    },
    "space": {
        "strong": ["功能配比", "核心筒", "得房率", "平面效率", "功能布局", "房间", "门厅", "展厅", "公共空间",
                   "面积分配", "使用面积", "平面布置", "功能分区", "空间组织", "院落", "街巷", "多功能厅",
                   "卫生间", "楼梯"],
        "weak": ["功能", "面积", "平面", "空间", "布局", "动线", "层数", "层高"],
    },
    "form": {
        "strong": ["立面", "体量", "形态", "幕墙", "造型", "材料", "材质", "比例", "风格", "色彩", "塔楼",
                   "屋顶形式", "坡屋顶", "平屋顶", "白墙灰瓦", "建筑气质", "地域"],
        "weak": ["颜色", "外观", "形象", "高度", "屋顶", "灯光"],
    },
    "landscape": {
        "strong": ["景观", "绿地", "滨水", "庭院", "海绵", "生态", "植被", "水景", "绿化", "屋顶绿化",
                   "气候适应", "乔木", "灌木", "雨水花园", "下凹绿地", "水岸", "亲水"],
        "weak": ["树", "植物", "花园", "水池", "河道", "湖边"],
    },
    "structure": {
        "strong": ["结构", "跨度", "荷载", "柱网", "悬挑", "桩基", "抗震", "造价", "成本", "预算", "施工难度",
                   "可实施", "大梁", "转换层", "钢结构", "混凝土", "大跨", "桁架", "网架", "太贵"],
        "weak": ["柱子", "梁", "施工", "贵", "省钱", "费用"],
    },
    "present": {
        "strong": ["效果图", "汇报", "PPT", "ppt", "展板", "排版", "模板", "视频", "动画", "图纸", "表达",
                   "渲染", "网页", "成果页", "图册", "版式"],
        "weak": ["图片", "画面", "讲清楚", "展示"],
    },
    "planning": {
        "strong": ["定位", "业态", "运营", "分期", "策划", "客群", "人群", "商业模式", "租售", "市场",
                   "招商", "运营逻辑", "使用人群", "活力"],
        "weak": ["商业", "客流", "消费", "收益"],
    },
    "curator": {
        "strong": ["规范", "条文", "知识库", "资料", "案例", "文献", "导则", "标准图集", "来源", "检索",
                   "知识点", "导入资料", "出处"],
        "weak": ["标准", "规定", "依据", "存档", "材料"],
    },
    "assistant": {
        "strong": ["进度", "纪要", "任务清单", "待确认", "下一步做什么", "汇总", "拆解任务"],
        "weak": ["任务", "安排", "计划"],
    },
}

CONFIRM_WORDS = ["确认", "通过", "没问题", "可以了", "同意", "认可", "就这样", "否决", "不同意", "不通过", "驳回"]
REJECT_WORDS = ["否决", "不同意", "不通过", "驳回"]
IMAGE_WORDS = ["画一张", "画一版", "生成一张", "生成一版", "来一张", "出一张", "生图", "AI 生图", "ai 生图",
               "生成效果图", "画个效果图", "出个效果图", "渲染一张"]
OPINION_WORDS = ["不要", "不希望", "别用", "去掉", "取消", "改成", "改为", "调整", "换掉", "保留", "强调",
                 "增加", "减少", "放大", "缩小", "修改", "优化一下", "再大一点", "再小一点", "压低", "抬高",
                 "压缩", "拓宽", "最好", "想做成", "想要", "希望", "要考虑"]
CHAT_WORDS = ["吗", "？", "?", "为什么", "怎么", "如何", "是否", "分析一下", "评估", "怎么看", "哪个好",
              "介绍一下", "解释", "对比", "建议我", "帮我看", "帮我分析", "合理", "行不行", "好不好",
              "是不是", "能不能", "对不对", "会不会", "有没有", "够不够", "顺不顺", "多少", "多久",
              "还是", "哪些", "什么", "核对", "找几个", "几根", "几个", "几间", "几条", "可以吗"]
COMPARE_WORDS = ["比较", "对比", "差异", "区别", "哪个好", "哪个更好", "哪个更合适", "并排看看"]

# 动作 → 意图（意图更细，供命令条预览与低置信澄清使用）
INTENTS = {"chat": "ask", "opinion": "adjust", "image": "generate", "confirm": "confirm"}
# 选中对象类型 → 风险提示代码；前端按代码出中英文，不在此拼中文长句
RISK_COST, RISK_CANDIDATE, RISK_GATE, RISK_READONLY, RISK_REFERENCE = "cost", "candidate", "gate", "readonly", "reference"


def _selection(selection) -> dict:
    """把前端传来的选中上下文整理成固定形状，任何脏数据都退化为“没有选中”。"""
    sel = selection if isinstance(selection, dict) else {}
    kind = str(sel.get("kind") or "")
    try:
        count = int(sel.get("count") or 0)
    except (TypeError, ValueError):
        count = 0
    if kind and count < 1:
        count = 1
    return {
        "kind": kind if kind in ("card", "step", "output") else "",
        "id": str(sel.get("id") or ""),
        "type": str(sel.get("type") or ""),
        "label": str(sel.get("label") or "")[:60],
        "role": str(sel.get("role") or ""),
        "step_id": str(sel.get("step_id") or ""),
        "count": max(0, count),
    }


def route(text: str, pending: bool = False, selection=None, action: str = "") -> dict:
    """返回 {action, intent, role, role_name, confidence, scores, reason, target, scope, risks, clarify}。

    pending=当前有待确认闸门；selection=选中的卡片/步骤（含条数）；action=用户明确指定的动作（跳过澄清）。
    """
    t = (text or "").strip()
    sel = _selection(selection)
    is_output = sel["kind"] in ("card", "output") and sel["type"] in ("image", "output")
    scores = {rid: 0 for rid in ROLE_LEXICON}
    hits: dict[str, list[str]] = {rid: [] for rid in ROLE_LEXICON}
    for rid, lex in ROLE_LEXICON.items():
        for w in lex["strong"]:
            if w in t:
                scores[rid] += 3
                hits[rid].append(w)
        for w in lex["weak"]:
            if w in t:
                scores[rid] += 1
                hits[rid].append(w)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_id, top_score = ranked[0]
    second_score = ranked[1][1]
    role = top_id if top_score > 0 else "assistant"
    confidence = round(top_score / (top_score + second_score + 1), 2) if top_score else 0.3
    # 选中对象补专业：文本没命中关键词时沿用选中卡片的专业，避免重复指定
    role_from_sel = False
    if top_score == 0 and sel["role"] in ROLE_MAP and sel["role"] != "assistant":
        role = sel["role"]
        role_from_sel = True

    question = any(w in t for w in CHAT_WORDS)
    forced = action if action in INTENTS else ""

    # ---- 动作判定：确认 > 生图 > 提问 > 意见 > 默认（疑问优先，避免“能不能改”被当成直接修改） ----
    if forced:
        action = forced
    elif pending and any(w in t for w in CONFIRM_WORDS) and len(t) <= 120:
        action = "confirm"
    elif any(w in t for w in IMAGE_WORDS):
        action = "image"
        role = "present"
    elif question:
        action = "chat"
    elif any(w in t for w in OPINION_WORDS):
        action = "opinion"
    else:
        # 陈述句默认视为提要求（设计场景主诉是“我要改什么”），纯短问句已在上面拦截。
        action = "opinion" if top_score >= 3 else "chat"
    # 选中对象优先：选中图纸/成果后说“再简洁一些”，按调整处理，出新的候选卡片而不是改原图
    if sel["kind"] and action == "chat" and not question:
        action = "opinion"
    intent = INTENTS.get(action, "ask")
    # 比较必须有两个候选：框选两张以上，或文本里点名了方案/版本/候选
    if action in ("chat", "opinion") and any(w in t for w in COMPARE_WORDS):
        if sel["count"] >= 2 or any(w in t for w in ("方案", "版本", "候选")):
            intent = "compare"

    decision = ""
    if action == "confirm":
        role = "assistant"
        role_from_sel = False
        decision = "reject" if any(w in t for w in REJECT_WORDS) else "approve"

    # ---- 目标 / 范围 / 风险：供命令条“意图预览”，让用户发之前就看清会动到什么 ----
    if action == "confirm":
        target = {"kind": "step", "id": sel["step_id"], "type": "step", "label": sel["label"]}
        scope = "step"
    elif sel["kind"]:
        target = {"kind": sel["kind"], "id": sel["id"], "type": sel["type"], "label": sel["label"]}
        scope = "selection" if sel["count"] >= 2 else "card"
    else:
        target = {"kind": "new", "id": "", "type": "", "label": ""}
        scope = "new"
    risks = [RISK_COST, RISK_CANDIDATE] if action == "image" else \
        [RISK_CANDIDATE] if action == "opinion" else \
        [RISK_GATE] if action == "confirm" else [RISK_READONLY]
    if is_output:
        risks.append(RISK_REFERENCE)

    # ---- 低置信处理：高成本动作拿不准时先问一句，最多给两个意图候选，不擅自执行 ----
    clarify: list[dict] = []
    if not forced and action in ("image", "confirm") and confidence < 0.5:
        alt = "opinion" if action == "image" else "chat"
        clarify = [
            {"action": action, "intent": intent, "role": role if action == "image" else "assistant"},
            {"action": alt, "intent": INTENTS[alt], "role": role if action == "image" else "assistant"},
        ]
    elif not forced and is_output and action == "chat" and top_score == 0 and len(t) <= 24:
        # 选中一张图后一句“再简洁一些”：既可能是改图，也可能是在问，先让用户点一下
        clarify = [
            {"action": "opinion", "intent": "adjust", "role": role},
            {"action": "chat", "intent": "ask", "role": role},
        ]

    r = ROLE_MAP[role]
    if role_from_sel:
        reason = f"沿用选中对象的专业：{r['name']}"
    elif hits[role]:
        reason = f"命中 {r['name']} 关键词：" + "、".join(hits[role][:4])
    else:
        reason = "无专业关键词，交总控处理"
    return {
        "action": action,
        "intent": intent,
        "role": role,
        "role_name": r["name"],
        "decision": decision,
        "confidence": confidence,
        "scores": scores,
        "reason": reason,
        "target": target,
        "scope": scope,
        "risks": risks,
        "clarify": clarify,
    }


def main() -> None:
    """python -m studio.router：用语料回归路由准确率（训练语料 + 独立验证集两组）。"""
    from .router_corpus import CORPUS, HOLDOUT

    for name, cases in (("训练语料", CORPUS), ("独立验证集", HOLDOUT)):
        total = len(cases)
        role_ok = action_ok = both_ok = 0
        misses = []
        for case in cases:
            r = route(case["text"], case.get("pending", False))
            ro = r["role"] == case["role"]
            ao = r["action"] == case["action"]
            role_ok += ro
            action_ok += ao
            both_ok += ro and ao
            if not (ro and ao):
                misses.append(f"  [{case['text'][:38]}] 期望 {case['action']}/{case['role']}，实际 {r['action']}/{r['role']}")
        print(f"{name} {total} 条：角色 {role_ok}/{total} = {role_ok / total:.1%}，"
              f"动作 {action_ok}/{total} = {action_ok / total:.1%}，双对 {both_ok}/{total} = {both_ok / total:.1%}")
        if misses:
            print("\n".join(misses))


if __name__ == "__main__":
    main()
