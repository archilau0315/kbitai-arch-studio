"""模拟主创讨论：破题发散 → 质询碰撞 → 收敛定调，输出讨论纪要与 2~3 个设计方向。"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import (
    fmt_int,
    fmt_pct,
    init_project,
    now_iso,
    read_json,
    set_phase,
    write_json,
    write_text,
)
from direction_seeds import DIRECTION_SEEDS, SCORE_DIMENSIONS, fill_tokens
from kb import load_kb

ROLE_SPEAKER = {
    "主创建筑师": "林工",
    "城市设计与总图": "周工",
    "空间与功能": "沈工",
    "形态与立面": "顾工",
    "景观与生态": "许工",
    "结构与成本": "陈工",
    "运营与策划": "苏工",
}


def _speech(role: str, text: str, topic: str = "") -> dict:
    return {"role": role, "speaker": ROLE_SPEAKER.get(role, role), "text": text, "topic": topic}


CHALLENGES = {
    "courtyard": [
        ("城市设计与总图", "A 的中央水院被三翼围住，消防车道和登高场地怎么进？会不会为了景观把消防堵死？",
         "城市设计与总图", "南侧公共客厅与庭院之间留 6m 宽硬质铺装，平时是步行与市集，消防时可通行；北翼沿北侧支路设登高面。水院里不布置阻碍登高的乔木、廊桥和景墙，景观只在消防底线之上叠加。", "消防与总图"),
        ("结构与成本", "白墙、木格栅全做真材料，造价压得住吗？水院后期换水维护谁买单？",
         "形态与立面", "白墙用耐污肌理涂料，只在入口 15m 范围和檐下用木纹铝板；水院采用 150mm 浅水盘加循环净化，局部做旱溪，旱季可关闭，维护成本可控。", "造价与维护"),
        ("运营与策划", "院子会不会好看不好用，下雨天没人愿意待？",
         "运营与策划", "南侧公共客厅与东翼设置连续檐廊，水院周边做 2.5m 挑檐；首层咖啡、书店、文创晚上可独立开放，院子不设门禁，变成全天候的城市客厅。", "运营与体验"),
    ],
    "staggered": [
        ("结构与成本", "B 的退台、露台、下沉花园全是防水风险点，造价会不会失控？",
         "形态与立面", "退台集中在 4 处，每处做双层防水、耐根穿刺和可检修木平台；标准段用涂料加局部铝板线条，只有入口和转角用真铝板幕墙，把钱花在看得见的地方。", "退台防水与造价"),
        ("城市设计与总图", "北翼贴着北侧支路，办公会不会很吵？两翼之间冬天风太大怎么办？",
         "景观与生态", "北翼北侧设 8m 绿化缓冲和隔声窗，主要办公面全部朝南或朝下沉花园；下沉花园东侧用连廊挡风，西侧留通风口，夏季引风、冬季收口。", "噪声与风环境"),
        ("空间与功能", "标准层除了办公还能干什么？招商不好会不会空？",
         "空间与功能", "柱网按 8.4m 左右控制，一翼可分层或半层出租，也能切换成展厅与共享办公；3 层公共基座独立运营，不依赖塔楼入驻率。", "弹性与招商"),
    ],
    "cluster": [
        ("结构与成本", "10 栋楼就是 10 套核心筒和结构，成本怎么控制？",
         "结构与成本", "统一 8.4m 柱网与 3 种标准体量模块，核心筒标准化，外墙用同模数砖墙和钢框窗；南侧 3 栋先建，其余按运营情况二期投入，初投资压力反而最小。", "模块与成本"),
        ("城市设计与总图", "街巷只有 9m 宽，消防车进得来吗？尽端怎么办？",
         "城市设计与总图", "主街净宽 12m、次街 9m，主街兼作消防车道，南北两端接城市道路，东侧设回车场；尽端支巷长度控制在规范允许范围内，并设置连接口。", "街巷消防"),
        ("运营与策划", "多栋多业主，公共街巷谁管理？下雨天逛街体验会不会差？",
         "运营与策划", "成立统一运营平台负责街巷、广场和停车；首层设置连续 2m 挑檐和可收放雨棚，主街可挂串灯、周末做市集，夜间主街独立开放。", "统一运营"),
    ],
}


def _primary_goal(analysis: dict) -> str:
    goals = analysis.get("goals") or []
    return goals[0] if goals else "打造开放共享、具有场所精神的城市公共空间"


def build_workshop(analysis: dict, strategy: dict, directions_count: int = 3, rounds: int = 3) -> dict:
    meta = analysis["meta"]
    ind = analysis["indicators"]
    site = analysis["site"]
    project = meta["project_name"]
    type_label = meta["type_label"]
    goals = _primary_goal(analysis)
    selected = DIRECTION_SEEDS[: max(2, min(3, directions_count))]
    ctx = site.get("context", {})
    south_ctx = ctx.get("south") or "南侧城市道路"
    east_ctx = ctx.get("east") or "东侧次干道"
    north_ctx = ctx.get("north") or "北侧相邻用地"
    west_ctx = ctx.get("west") or "西侧相邻用地"
    has_water = bool(site.get("has_water"))
    avg_floors = ind["far_target"] / ind["coverage_max"] if ind["coverage_max"] else 0
    parking = fmt_int(ind["parking_stalls_demand"])
    gfa = fmt_int(ind["gfa_above_sqm"])
    far = f"{ind['far_target']:.2f}"
    cov = fmt_pct(ind["coverage_max"], 0)
    green = fmt_pct(ind["green_min"], 0)
    h = f"{ind['height_limit_m']:g}"
    floors = ind["floors_above_limit"]
    names = "、".join(f"{s['id']} {s['name']}" for s in selected)
    seed_names = [s["name"] for s in selected]

    # ---------------- 第 1 轮：破题发散 ----------------
    speech_lead_1 = (
        f"先对齐条件：{project}用地 {fmt_int(ind['site_area_sqm'])}㎡，计容不超过 {gfa}㎡，容积率 {far}，密度不超过 {cov}，"
        f"绿地率不低于 {green}，限高 {h}m，地上不超过 {floors} 层、地下 {ind['floors_below']} 层，停车至少 {parking} 辆。"
        f"南侧是城市主界面，东侧适合车行，{west_ctx}；按指标粗算，满铺基底平均也要约 {avg_floors:.1f} 层。"
        f"所以今天先不谈贴什么表皮，先回答一个问题：在 {h}m 限高内，怎么让建筑真正有场所感，而且每个方向都能算得过指标？"
    )
    speech_planner_1 = (
        f"总图先摆 {len(selected)} 个原型：A 围合院落式，三翼围合中央水院，南侧公共客厅贴城市、面向主入口；"
        f"B 板式退台式，南北双翼错动，中间下沉花园；C 街巷聚落式，十个小体量沿三排街巷展开。"
        if len(selected) == 3 else
        "总图先摆 2 个原型：A 围合院落式，三翼围合中央水院，南侧公共客厅贴城市、面向主入口；"
        "B 板式退台式，南北双翼错动，中间下沉花园，采光通风和指标余量都更好。"
    ) + " 三者都把主入口放南侧、车行靠东侧，但空间体验完全不是一回事。"
    speech_program_1 = (
        "功能上我建议统一策略：首层和局部二层放公共客厅、展览、文创商业与咖啡，二层以上放创意办公、工坊和共享服务。"
        "区别在体验：A 的展览围绕水院展开，像逛园子；B 的公共基座和下沉花园叠在一起，效率最高；C 每个体量独立成单元，小团队可以拎包入住。"
        if len(selected) == 3 else
        "功能上建议统一策略：首层和局部二层放公共客厅、展览、文创商业与咖啡，二层以上放创意办公、工坊和共享服务。"
        "A 围绕水院组织展览，B 用公共基座和下沉花园组织，效率更高。"
    )
    speech_facade_1 = (
        "立面给三个明确方向：A 白墙、深檐、木格栅、灰瓦屋面，做新江南；B 云白铝板、横向玻璃带、竖向百叶，做轻盈现代；"
        "C 红砖、耐候钢、深色钢框大玻璃，做工业记忆。每案主要材料不超过四种，统一按基座—标准段—冠部控制，屋顶设备全部藏起来。"
        if len(selected) == 3 else
        "立面给两个明确方向：A 白墙、深檐、木格栅、灰瓦屋面，做新江南；B 云白铝板、横向玻璃带、竖向百叶，做轻盈现代。"
        "每案主要材料不超过四种，统一按基座—标准段—冠部控制，屋顶设备全部藏起来。"
    )
    speech_landscape_1 = (
        "景观不是种树填空。A 做“四院一水”，中央浅水院是核心；B 做下沉花园加层层退台花园；C 把街巷当展厅，配口袋庭院。"
        "三案都用乡土乔木、雨水花园和透水铺装；屋顶绿化是品质加分，不能拿来凑强制绿地率。"
        if len(selected) == 3 else
        "景观不是种树填空。A 做“四院一水”，中央浅水院是核心；B 做下沉花园加层层退台花园。"
        "两案都用乡土乔木、雨水花园和透水铺装；屋顶绿化是品质加分，不能拿来凑强制绿地率。"
    )
    speech_cost_1 = (
        "我先把风险说在前面：A 的白墙、木格栅、水景维护不便宜；B 的退台防水和幕墙面积大；C 十栋独立结构、外墙面积多，但可以分期投入。"
        "请三位在方案里控制：A 水景做浅水盘、木构只用在人靠近的地方；B 标准段用涂料加局部铝板；C 统一柱网和预制外墙。"
        if len(selected) == 3 else
        "我先把风险说在前面：A 的白墙、木格栅、水景维护不便宜；B 的退台防水和幕墙面积大。"
        "请两位在方案里控制：A 水景做浅水盘、木构只用在人靠近的地方；B 标准段用涂料加局部铝板。"
    )
    speech_lead_1b = (
        f"{len(selected)} 个原型都保留，但每个只能有一个最狠的记忆点：A 是“院子”，B 是“叠台”"
        + ("，C 是“街巷”" if len(selected) == 3 else "") +
        "。下一轮大家专门挑毛病，挑不出问题的方向不允许进入汇报。"
    )

    round1 = {
        "no": 1,
        "title": "破题发散",
        "goal": "对齐任务书条件，提出差异化原型，明确每个方向只保留一个核心记忆点。",
        "speeches": [
            _speech("主创建筑师", speech_lead_1, "对齐条件"),
            _speech("城市设计与总图", speech_planner_1, "三种总图原型" if len(selected) == 3 else "两种总图原型"),
            _speech("空间与功能", speech_program_1, "公共底盘与上部效率"),
            _speech("形态与立面", speech_facade_1, "三套立面性格" if len(selected) == 3 else "两套立面性格"),
            _speech("景观与生态", speech_landscape_1, "景观结构"),
            _speech("结构与成本", speech_cost_1, "成本预警"),
            _speech("主创建筑师", speech_lead_1b, "本轮收口"),
        ],
        "summary": (
            f"形成 {names} 共 {len(selected)} 个方向；统一策略为首层公共底盘、上部创意办公/工坊、"
            "南主入口、东车行、核心筒上下对齐；每个方向只保留一个核心记忆点。"
        ),
    }

    # ---------------- 第 2 轮：质询碰撞 ----------------
    round2_speeches = [
        _speech("主创建筑师",
                f"每个方向都别护短。先从最容易被否掉的地方问：消防、防水、成本、运营。问题回答不上来的，说明方案还没想透。",
                "开轮定调"),
    ]
    for seed in selected:
        for critic_role, question, answer_role, answer, topic in CHALLENGES[seed["archetype"]]:
            round2_speeches.append(_speech(critic_role, question, f"{seed['id']} {topic} · 质询"))
            round2_speeches.append(_speech(answer_role, answer, f"{seed['id']} {topic} · 回应"))
    round2_speeches.append(
        _speech("景观与生态",
                f"补一条共同底线：三案地面绿地率都不能低于 {green}，B 的屋顶绿化最多，但不能拿屋顶面积去抵地面绿地；"
                "A 的水院和 C 的口袋庭院要算清楚绿地边界。",
                "共同底线") if len(selected) == 3 else
        _speech("景观与生态",
                f"补一条共同底线：两案地面绿地率都不能低于 {green}，B 的屋顶绿化最多，但不能拿屋顶面积去抵地面绿地；"
                "A 的水院要算清楚绿地边界。",
                "共同底线")
    )
    round2_speeches.append(
        _speech("主创建筑师",
                ("这一轮把最关键的坑都翻出来了：A 守内院消防和水景成本，B 守退台防水和北侧噪声，C 守街巷消防和统一运营。"
                 if len(selected) == 3 else
                 "这一轮把最关键的坑都翻出来了：A 守内院消防和水景成本，B 守退台防水和北侧噪声。") +
                "下一轮收口，定名字、定取舍、定推荐顺序，不再反复改原型。",
                "本轮收口")
    )
    round2 = {
        "no": 2,
        "title": "质询碰撞",
        "goal": "逐案挑毛病，给出可执行的风险应对，守住消防、指标、成本与运营底线。",
        "speeches": round2_speeches,
        "summary": "每个方向形成 3 条关键风险与对策；共同底线：退线、限高、消防车道与登高场地、地面绿地率、停车配建不得突破。",
    }

    # ---------------- 第 3 轮：收敛定调 ----------------
    rec_lines = []
    for s in selected:
        rec_lines.append(f"{s['id']} {s['name']}：{s.get('recommendation', '')}")
    lead_3a = (
        f"回到任务书目标：{goals}。{len(selected)} 个方向都能装下 {gfa}㎡，接下来的关键不是选美，而是讲清楚各自适合什么、牺牲什么。"
    )
    planner_3 = (
        f"从总图看，A 的城市界面最完整，B 的采光通风最好、指标余量最大，C 的街巷最亲人。"
        f"合规上 B 最稳，A 密度接近上限要盯紧内院消防，C 要处理好多栋施工与运营交叉。"
        if len(selected) == 3 else
        "从总图看，A 的城市界面最完整，B 的采光通风最好、指标余量最大。A 密度接近上限，要盯紧内院消防。"
    )
    program_3 = (
        "如果目标是文化品牌和城市形象，A 更有记忆点；如果以招商和效率为先，B 更稳；如果希望先开南街、滚动开发，C 最灵活。"
        if len(selected) == 3 else
        "如果目标是文化品牌和城市形象，A 更有记忆点；如果以招商和效率为先，B 更稳。"
    )
    cost_3 = (
        "概算倾向：A 中高，B 中高，C 中等但分三期投入压力小。三案都在可控范围，前提是按刚才的限额材料策略执行，不能中途加码。"
        if len(selected) == 3 else
        "概算倾向：A 中高，B 中高，两案都在可控范围，前提是按刚才的限额材料策略执行，不能中途加码。"
    )
    names_cn = "、".join(f"{s['id']} {s['name']}" for s in selected)
    if len(selected) == 3:
        rec_order = "A 作为深化首选，B 作为效率与生态优先的稳健备选，C 作为运营与分期导向的备选。"
    else:
        rec_order = "A 作为深化首选，B 作为效率与生态优先的稳健备选。"
    lead_3b = (
        f"拍板：保留 {names_cn} 共 {len(selected)} 个方向进入同深度推演，推荐顺序为——{rec_order}"
        " 三案必须继续拉开差异：A 守住院子，B 守住叠台，C 守住街巷" + ("。" if len(selected) == 3 else "。") +
        " 所有方向用同一套体量数据算指标、出图、做视频；任何方向指标不达标就回炉，不进汇报。"
    )
    round3_speeches = [
        _speech("主创建筑师", lead_3a, "回到任务书"),
        _speech("城市设计与总图", planner_3, "总图比较"),
        _speech("空间与功能", program_3, "定位与取舍"),
        _speech("结构与成本", cost_3, "成本判断"),
        _speech("主创建筑师", lead_3b, "拍板定调"),
    ]
    for s in selected:
        round3_speeches.append(_speech("主创建筑师", f"{s['id']} {s['name']}：{s['concept'][:110]}……", f"方向定名 · {s['name']}"))

    round3 = {
        "no": 3,
        "title": "收敛定调",
        "goal": "确定方向命名、推荐顺序、底线规则与下一步动作。",
        "speeches": round3_speeches,
        "summary": f"保留 {names_cn}；{rec_order} 所有方向转入统一体量核算、指标校核与出图。",
    }

    round_list = [round1, round2, round3]
    if rounds == 2:
        round_list = [round1, round3]
        round3["no"] = 2
        round3["title"] = "质询与收敛定调"
        round3["goal"] = "在破题基础上直接回应关键风险，确定方向命名、推荐顺序与下一步动作。"
    elif rounds > 3:
        extras = [
            ("专项复核 · 消防与无障碍",
             "复核消防车道、登高场地、安全出口与无障碍路径，确认没有被景观或造型占掉。",
             [
                 _speech("城市设计与总图", "三案主入口均设无障碍坡道与电梯，场地高差控制在 1:20 缓坡；消防车道净宽净高不小于 4m，沿北侧或主街设置登高面。", "无障碍与消防车道"),
                 _speech("主创建筑师", "把这几条写进统一设计规则，出图时在总图与首层平面中校核，问题记录在合规表里。", "复核要求"),
             ]),
            ("专项复核 · 成本与运营",
             "按限额材料与分期策略再检查一次，确保推荐结论可执行。",
             [
                 _speech("结构与成本", "三案均按限额材料控制：A 木格栅限入口与檐下，B 铝板限入口转角，C 统一柱网与外墙模块；后续深化不再增加材料种类。", "限额设计"),
                 _speech("运营与策划", "A、B 首层公共功能整体运营，C 由统一平台管理并允许分栋租赁；三案均预留分时开放与活动外摆条件。", "运营机制"),
             ]),
        ]
        for i in range(rounds - 3):
            title, goal, speeches = extras[i % len(extras)]
            round_list.append({
                "no": len(round_list) + 1,
                "title": title,
                "goal": goal,
                "speeches": speeches,
                "summary": "专项检查完成，相关要求纳入统一设计规则与合规校核。",
            })

    decisions = [
        {
            "id": "D1",
            "title": "保留方向",
            "text": f"保留 {names_cn} 共 {len(selected)} 个差异化方向进入同深度推演，不用同一体量换皮。",
        },
        {
            "id": "D2",
            "title": "推荐顺序",
            "text": rec_order,
        },
        {
            "id": "D3",
            "title": "共同底线",
            "text": f"所有方向必须满足：建筑落在退线内、高度 ≤ {h}m、计容 ≤ {gfa}㎡、密度 ≤ {cov}、地面绿地率 ≥ {green}、机动车位 ≥ {parking} 辆、消防车道净宽 ≥ 4m、主入口无障碍。",
        },
        {
            "id": "D4",
            "title": "下一步",
            "text": "把方向转成统一体量数据，完成指标与规范校核、总平/各层平面/四向立面/剖面/鸟瞰/效果图/演示视频，最后整合为 PPTX 与 HTML 汇报。",
        },
    ]

    directions = []
    for seed in selected:
        d = fill_tokens(seed, project=project, type_label=type_label)
        d["status"] = "retained"
        d["recommended_rank"] = {"A": 1, "B": 2, "C": 3}.get(seed["id"], 9) if len(selected) == 3 else {"A": 1, "B": 2}.get(seed["id"], 9)
        directions.append(d)

    workshop = {
        "meta": {
            "project_name": project,
            "generated_at": now_iso(),
            "rounds": len(round_list),
            "directions_count": len(directions),
            "scoring_dimensions": SCORE_DIMENSIONS,
            "roles": list(ROLE_SPEAKER.keys()),
        },
        "brief_summary": {
            "goal": goals,
            "gfa_above_sqm": gfa,
            "far": far,
            "coverage_max": cov,
            "green_min": green,
            "height_limit_m": h,
            "parking": parking,
            "south_context": south_ctx,
            "east_context": east_ctx,
            "north_context": north_ctx,
            "west_context": west_ctx,
            "has_water": has_water,
        },
        "rounds": round_list,
        "decisions": decisions,
        "directions": directions,
        "open_questions": analysis.get("open_questions", []),
        "strategy_vision": strategy.get("vision", ""),
    }
    return workshop


def workshop_to_markdown(w: dict) -> str:
    meta = w["meta"]
    lines = [
        f"# 模拟主创讨论纪要 · {meta['project_name']}",
        "",
        f"- 讨论轮数：{meta['rounds']} 轮",
        f"- 参会角色：{'、'.join(f'{r}（{ROLE_SPEAKER.get(r, r)}）' for r in meta['roles'])}",
        f"- 输出方向：{len(w['directions'])} 个",
        "",
        "## 会前共识",
        "",
        f"> {w.get('strategy_vision', '')}",
        "",
        "## 讨论过程",
        "",
    ]
    for rnd in w["rounds"]:
        lines += [f"### 第 {rnd['no']} 轮 · {rnd['title']}", "", f"*本轮目标：{rnd['goal']}*", ""]
        for sp in rnd["speeches"]:
            topic = f"｜{sp['topic']}" if sp.get("topic") else ""
            lines += [f"**{sp['speaker']}（{sp['role']}{topic}）**", "", f"> {sp['text']}", ""]
        lines += [f"**本轮小结**：{rnd.get('summary', '')}", ""]

    lines += ["## 主创拍板", ""]
    for d in w["decisions"]:
        lines.append(f"- **{d['id']} {d['title']}**：{d['text']}")

    lines += ["", "## 方向档案", ""]
    for d in w["directions"]:
        lines += [
            f"### {d['id']} · {d['name']} — {d['subtitle']}",
            "",
            f"- **一句话**：{d.get('tagline', '')}",
            f"- **定位**：{d.get('positioning', '')}",
            f"- **概念**：{d.get('concept', '')}",
            f"- **立面**：{d['facade']['style']}（{'、'.join(d['facade']['materials'])}）",
            f"- **景观**：{d['landscape']['concept']}（{'、'.join(d['landscape']['key_spaces'])}）",
            f"- **优势**：{'；'.join(d['pros'])}",
            f"- **代价**：{'；'.join(d['cons'])}",
            f"- **推荐语**：{d.get('recommendation', '')}",
            "",
        ]
    if w.get("open_questions"):
        lines += ["## 待确认事项", ""]
        for q in w["open_questions"]:
            lines.append(f"- {q}")
        lines.append("")
    return "\n".join(lines)


def run_workshop(project_dir: str | Path, rounds: int = 3, directions: int = 3) -> dict:
    root = init_project(project_dir)
    a_file = root / "analysis" / "brief_analysis.json"
    s_file = root / "strategy" / "strategy.json"
    if not a_file.exists():
        raise FileNotFoundError("缺少任务书解析结果，请先运行 parse。")
    if not s_file.exists():
        raise FileNotFoundError("缺少设计策略，请先运行 strategy。")
    analysis = read_json(a_file)
    strategy = read_json(s_file)
    w = build_workshop(analysis, strategy, directions_count=directions, rounds=rounds)
    out_json = root / "workshop" / "workshop.json"
    out_md = root / "workshop" / "discussion.md"
    write_json(out_json, w)
    write_text(out_md, workshop_to_markdown(w))
    set_phase(root, "workshop", "done", [str(out_json), str(out_md)], f"{len(w['rounds'])} 轮讨论，产出 {len(w['directions'])} 个方向")
    return w


def workshop_command(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    w = run_workshop(root, rounds=args.rounds, directions=args.directions)
    print(f"已模拟 {w['meta']['rounds']} 轮主创讨论，形成 {len(w['directions'])} 个方向：")
    for d in w["directions"]:
        print(f"  {d['id']} {d['name']}｜{d['subtitle']}")
    print(f"  推荐顺序：" + "；".join(f"{d['id']} {d['name']}" for d in sorted(w["directions"], key=lambda x: x.get("recommended_rank", 9))))
    print(f"  详见：{root / 'workshop' / 'discussion.md'}")
    return 0
