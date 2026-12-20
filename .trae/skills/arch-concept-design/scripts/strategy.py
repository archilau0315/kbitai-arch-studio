"""设计策略生成：把任务书分析 + 知识库转化为有依据的策略框架。"""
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
from kb import load_kb, retrieve_for_project

VISION_BY_TYPE = {
    "creative": "一座向城市开放、以院落与街巷承载创意日常的文化客厅",
    "culture": "一座把展览、公共教育与日常休闲融为一体的城市文化客厅",
    "office": "一座高效、绿色、促进交流与创新的科创园区",
    "residential": "一座日照充足、全龄友好、邻里共享的品质社区",
    "education": "一座安全、开放、支持多元学习方式的成长校园",
    "commercial": "一座可漫步、可停留、全天候有活力的城市街区",
    "mixed": "一座功能复合、步行友好、具有场所精神的城市综合体",
}

DIR_CN = {"north": "北", "south": "南", "east": "东", "west": "西"}


def _pick_refs(selected: list[dict], categories: list[str], keywords: list[str], limit: int = 3) -> list[str]:
    scored = []
    for e in selected:
        score = 0
        if e.get("category") in categories:
            score += 3
        text = e.get("title", "") + e.get("summary", "") + " ".join(e.get("tags", []))
        for kw in keywords:
            if kw and kw in text:
                score += 2
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: (-x[0], x[1].get("id", "")))
    result = [e["id"] for _, e in scored]
    if len(result) < limit:
        for cat in categories:
            for e in selected:
                if e.get("category") == cat and e["id"] not in result:
                    result.append(e["id"])
                    if len(result) >= limit:
                        break
            if len(result) >= limit:
                break
    return result[:limit]


def build_strategy(analysis: dict, kb: dict) -> tuple[dict, list[dict]]:
    meta = analysis["meta"]
    ind = analysis["indicators"]
    site = analysis["site"]
    selected = retrieve_for_project(kb, analysis, limit=14)
    kb_by_id = {e["id"]: e for e in selected}
    kb_all = {e["id"]: e for e in kb.get("entries", [])}
    project_name = meta["project_name"]
    type_key = meta["type_key"]
    type_label = meta["type_label"]
    profile = meta.get("profile", "creative")
    program_names = "、".join(p["name"] for p in analysis["program"][:5])
    avg_floors = ind["far_target"] / ind["coverage_max"] if ind["coverage_max"] else 0
    ctx = site.get("context", {})
    south_ctx = ctx.get("south") or "南侧城市道路"
    east_ctx = ctx.get("east") or "东侧次干道"
    north_ctx = ctx.get("north") or "北侧相邻用地"
    west_ctx = ctx.get("west") or "西侧相邻用地"
    wf = site.get("waterfront")
    wf_dir = DIR_CN.get(wf, "西") if wf else ""
    has_water = bool(site.get("has_water"))
    landscape_phrase = f"{wf_dir}侧滨水绿带" if has_water else "场地外侧景观界面"

    # ---- 设计愿景与定位 ----
    vision_core = VISION_BY_TYPE.get(type_key, VISION_BY_TYPE["mixed"])
    if has_water:
        vision = f"立足{meta.get('location') or '场地'}，借{wf_dir}侧滨水景观与南侧城市界面，把{project_name}打造为{vision_core}——让公共生活沿水岸展开，让创意发生在院落与街巷之间。"
    else:
        vision = f"立足{meta.get('location') or '场地'}，回应城市界面与任务书目标，把{project_name}打造为{vision_core}——既有清晰的秩序，也有可停留、可交流的公共空间。"
    positioning = f"{type_label} · {meta.get('profile_label', '')} · 开放共享的城市界面"

    # ---- 核心矛盾 ----
    tensions = [
        {
            "title": "建设强度与空间体验",
            "tension": f"计容 {fmt_int(ind['gfa_above_sqm'])}㎡、容积率 {ind['far_target']:.2f}、密度不超过 {fmt_pct(ind['coverage_max'])}，若满铺基底平均约 {avg_floors:.1f} 层；在 {ind['height_limit_m']:g}m 限高内既要装下指标，又要避免均质“排排坐”。",
            "response": "用三种不同原型（围合院落、板式退台、街巷聚落）探索强度与体验的平衡；高层部分收在北部或端部，临水与沿街压低体量，形成起伏的天际线和可进入的庭院。",
        },
        {
            "title": "城市开放与运营边界",
            "tension": "任务书希望项目成为城市客厅（{goals}），但文化、商业、办公与后勤混合后，安全、保洁、夜间管理与开放时段会产生矛盾。".replace("{goals}", analysis["goals"][0][:36] if analysis.get("goals") else "公共性"),
            "response": "首层设置可独立开放的公共客厅、展览、咖啡与共享大厅；通过门禁分区、可移动隔断和独立出入口，实现“白天全开放、夜间局部开放”的分时运营。",
        },
        {
            "title": "场所气质与建造经济",
            "tension": "项目需要可识别的文化气质，但高标准材料（清水混凝土、木构、幕墙）会抬高造价与维护成本；同时还要满足消防、无障碍与节能要求。",
            "response": "把“贵材料”用在入口、檐下、庭院等人能触摸到的关键界面，大面积采用涂料、陶土板、木纹铝板与标准玻璃分格；用构造和比例而非堆料形成气质。",
        },
        {
            "title": "滨水景观与场地约束" if has_water else "景观资源与场地约束",
            "tension": f"{south_ctx}带来人流也带来噪声；{east_ctx}适合车行；{north_ctx}需控制视线干扰；{west_ctx}是最好的景观面，但需要兼顾防洪、防潮与步行可达。",
            "response": "南侧退让主入口广场，东侧集中车行与地库出入口，北侧布置办公与后勤，西侧降低体量并设置通向水岸的视线通廊和公共步道。",
        },
    ]

    # ---- 空间结构 ----
    structure_title = "一核 · 两轴 · 多院 · 多点"
    spatial_framework = {
        "title": structure_title,
        "items": [
            {"name": "一核", "desc": "以共享大厅 + 中央庭院组成公共活力核，串联展览、文创商业与共享服务，形成可停留的城市客厅。"},
            {"name": "两轴", "desc": f"南北向“城市—庭院—水岸”公共活力轴，东西向“创意共享”交流轴；后者结合架空层、连廊与街巷展开。" if has_water else "南北向城市公共活力轴与东西向共享交流轴，串联主入口、庭院与各功能组团。"},
            {"name": "多院", "desc": "入口前院、中央大院、主题小院与屋顶露台花园，形成大小交替、室内外渗透的空间序列。"},
            {"name": "多点", "desc": "在入口、庭院转角、滨水步道、屋顶露台设置咖啡、展亭、书吧与活动场地等活力节点。"},
        ],
    }

    # ---- 六大策略 ----
    refs_city = _pick_refs(selected, ["principle", "case", "climate"], ["总图", "退线", "滨水", "城市界面", "案例"], 3)
    refs_program = _pick_refs(selected, ["typology", "principle"], ["文化", "商业", "流线", "功能", "首层"], 3)
    refs_space = _pick_refs(selected, ["principle", "typology", "case"], ["院落", "立面", "空间", "剖面", "尺度", "中庭"], 3)
    refs_mobility = _pick_refs(selected, ["regulation", "lesson"], ["车库", "停车", "消防", "坡道"], 3)
    refs_ecology = _pick_refs(selected, ["climate", "material", "regulation"], ["绿色", "海绵", "屋顶", "气候", "通风", "滨水"], 3)
    refs_facade = _pick_refs(selected, ["principle", "material", "case"], ["立面", "材料", "木", "砖", "玻璃", "混凝"], 3)
    program_mix = "；".join("{} {}".format(p["name"], fmt_pct(p["ratio"], 0)) for p in analysis["program"][:6])

    pillars = [
        {
            "key": "city",
            "title": "城市界面与场地策略",
            "issue": "如何回应南侧城市干道、东侧次干道、北侧社区与西侧景观资源，形成清晰的城市界面与内部秩序？",
            "evidence": f"场地东西约 {site['width_m']:.0f}m、南北约 {site['depth_m']:.0f}m；南侧：{south_ctx}；东侧：{east_ctx}；北侧：{north_ctx}；西侧：{west_ctx}。",
            "actions": [
                "南侧退让 20~30m 主入口前场，首层公共功能沿街展开，形成可渗透的城市客厅界面。",
                "东侧或北侧集中设置机动车与后勤出入口，减少车行对主广场和滨水步道的干扰。",
                f"{wf_dir + '侧降低体量并局部退台，' if has_water else '景观一侧降低体量并局部退台，'}留出通向景观面的视线通廊与步行通道。",
                "建筑严格落在退线控制包络内，主要体量错动布置，避免对北侧相邻用地造成压迫。",
            ],
            "outcome": "南动北静、东车西景：城市展示面完整，后勤隐蔽高效，景观资源被最大化共享。",
            "indicators": [f"退线：北{ind['setbacks_m']['north']:g}m / 南{ind['setbacks_m']['south']:g}m / 东{ind['setbacks_m']['east']:g}m / 西{ind['setbacks_m']['west']:g}m", "主入口广场 1 处 + 次入口 1 处", "沿街公共界面长度 ≥ 100m"],
            "kb_refs": refs_city,
        },
        {
            "key": "program",
            "title": "功能组织与流线策略",
            "issue": f"如何在 {fmt_int(ind['gfa_above_sqm'])}㎡ 内容纳 {program_names}，并让公共人流、内部办公、货运后勤与车行互不打架？",
            "evidence": f"任务书功能配比：{program_mix}；需兼顾首层公共性与上部效率。",
            "actions": [
                "首层（及局部二层）布置公共客厅、展览、文创商业与咖啡，形成连续开放的“公共底盘”。",
                "二层以上布置创意办公、创意工坊与共享服务，核心筒上下对齐，标准层采用规整柱网便于灵活分隔。",
                "公共流线：南入口 → 共享大厅 → 中央庭院 → 滨水步道；内部/货运流线靠东侧与北侧，独立成环。",
                "通过分时门禁与可移动隔断，让首层公共功能在夜间可局部开放，兼顾运营与安全。",
            ],
            "outcome": "首层有城市烟火气，上层安静高效；四条流线清晰分离，运营可分可合。",
            "indicators": ["首层公共功能占比 ≥ 60%", "核心筒上下贯通", "货运/后勤独立入口 1 处", "主要房间南向或景观朝向"],
            "kb_refs": refs_program,
        },
        {
            "key": "space",
            "title": "空间原型与形态策略",
            "issue": "如何在同一块地上产生真正不同的空间体验，而不是同一体量换三种立面？",
            "evidence": f"由容积率 {ind['far_target']:.2f} 与密度 {fmt_pct(ind['coverage_max'])} 推算平均约 {avg_floors:.1f} 层，限高 {ind['height_limit_m']:g}m；具备形成 3~8 层丰富体量的条件。",
            "actions": [
                "方向 A 围合院落式：四组体量围合中央大院，南侧公共客厅作为基座，向北与向东逐级升高，内聚安静。",
                "方向 B 板式退台式：两条东西向板楼错动布置，端部与上部退台形成空中花园，最大化南向采光与景观视野。",
                "方向 C 街巷聚落式：十个小体量沿南北街巷错落排布，尺度亲切，适合分期建设与独立运营。",
                "三案均设置可进入的中央公共空间、屋顶花园/露台与首层架空灰空间，强化室内外渗透。",
            ],
            "outcome": "三种原型分别对应“内聚院落 / 开放退台 / 街巷聚落”的差异化空间体验，便于业主按运营与气质偏好决策。",
            "indicators": ["3 个差异化方向", "每案至少 1 个中央公共空间", "屋顶绿化/露台面积 ≥ 800㎡", "建筑高度 ≤ 限高"],
            "kb_refs": refs_space,
        },
        {
            "key": "mobility",
            "title": "交通、停车与地下策略",
            "issue": f"停车需求至少 {fmt_int(ind['parking_stalls_demand'])} 辆，如何把地库、坡道与消防组织藏好，不破坏地面公共空间？",
            "evidence": f"{ind['parking_basis']}；按每车位约 34㎡ 估算，地库及设备约需 {fmt_int(ind['parking_stalls_demand'] * 34 + 600)}㎡；地下 {ind['floors_below']} 层。",
            "actions": [
                "地库轮廓规整集中，布置在场地中部及北侧，避开西侧滨水绿化与南侧主入口广场。" if has_water else "地库轮廓规整集中，布置在场地中部及北侧，避开南侧主入口广场。",
                "车库坡道设于东侧次干道，右进右出，入口后退形成缓冲；地库人员经核心筒电梯厅进入各功能。",
                "地面设置消防环道（可结合景观铺装），高层体量沿长边设置消防登高操作场地，严禁被树木、景墙、水景占用。",
                "无障碍机动车位靠近主入口与电梯厅，非机动车停车结合入口与街角布置。",
            ],
            "outcome": "车行快进快出、地面基本无车；消防与无障碍底线被锁定，景观只在底线之上叠加。",
            "indicators": [f"机动车位 ≥ {fmt_int(ind['parking_stalls_demand'])} 辆", f"地下 {ind['floors_below']} 层", "2 个车库坡道/出入口", "消防车道净宽 ≥ 4m"],
            "kb_refs": refs_mobility,
        },
        {
            "key": "ecology",
            "title": "生态、景观与微气候策略",
            "issue": f"如何达到绿地率 ≥ {fmt_pct(ind['green_min'], 0)}，并让庭院、屋顶与滨水界面真正好用、节能？",
            "evidence": f"任务书绿地率下限 {fmt_pct(ind['green_min'], 0)}；气候区：{meta.get('climate', '夏热冬冷')}；{'场地有滨水界面；' if has_water else ''}建筑以 3~8 层多层为主，具备屋顶绿化与退台条件。",
            "actions": [
                "以中央庭院/街巷绿核为骨架，结合入口广场树阵、宅旁绿地与滨水缓冲带，形成连续绿色网络。",
                "采用乡土乔木 + 雨水花园 + 透水铺装 + 下凹绿地，控制雨水径流；滨水侧设生态缓冲与无障碍步道。" if has_water else "采用乡土乔木 + 雨水花园 + 透水铺装 + 下凹绿地，控制雨水径流。",
                "在屋顶与退台设置种植屋面、花园露台与遮阳格栅，降低屋面热负荷，改善第五立面。",
                "顺应夏季主导风向留出通风廊道，西向设置遮阳格栅或阳台，减少西晒。",
            ],
            "outcome": "地面绿地率达标并高于下限，中央庭院与屋顶露台成为可进入、可停留的生态公共空间。",
            "indicators": [f"绿地率估算 ≥ {fmt_pct(ind['green_min'], 0)}", "屋顶绿化/露台 ≥ 800㎡", "透水铺装比例 ≥ 40%", "夏季通风廊道 1 条"],
            "kb_refs": refs_ecology,
        },
        {
            "key": "facade",
            "title": "立面、材料与建造策略",
            "issue": "三种气质如何通过不同材料与立面逻辑表达，同时控制造价并保证可实施？",
            "evidence": f"项目定位：{positioning}；需在统一“基座—标准段—冠部”逻辑下，让三案形成可辨识的立面性格。",
            "actions": [
                "方向 A：白墙 + 木色格栅 + 灰瓦屋面 + 深灰窗框，入口设深檐与木构雨棚，表达新江南院落气质。",
                "方向 B：云白铝板 + 连续横向玻璃带 + 深灰竖向百叶，端部与退台露出木色露台，表达轻盈现代的科技感。",
                "方向 C：红砖 + 耐候钢 + 深色钢框 + 大面积工业玻璃，保留“厂房/仓库”的粗粝记忆，表达创意聚落气质。",
                "三案均将屋顶设备、电梯机房藏于女儿墙或构架内；基座三层重点处理入口、檐下与夜景照明。",
            ],
            "outcome": "三案在材料语言与立面秩序上清晰区分，关键界面有温度、有细节，同时采用可采购的常规材料控制造价。",
            "indicators": ["基座 / 标准段 / 冠部 三段式", "屋顶设备内藏率 100%", "主要材料 ≤ 4 种/案", "窗墙比 35%~65%"],
            "kb_refs": refs_facade,
        },
    ]

    # 用知识库条目替换/补充引用（防止引用不存在）
    for p in pillars:
        p["kb_refs"] = [rid for rid in p["kb_refs"] if rid in kb_all][:3]

    design_rules = [
        "主入口设于南侧，面向城市主界面退让不小于 18m 的入口前场；机动车与后勤出入口设于东侧次干道。",
        f"所有建筑体量必须落在退线包络内，建筑高度不超过 {ind['height_limit_m']:g}m，计容面积不超过 {fmt_int(ind['gfa_above_sqm'])}㎡。",
        "首层公共性最强的功能沿南侧界面展开，并设置连续檐下灰空间或外摆区，形成友好的城市界面。",
        "核心筒从首层到屋顶上下对齐，标准层主要使用空间优先争取南向或景观面；走廊净宽不小于 2.4m。",
        f"{'西侧滨水界面应采用退台或低层体量，预留至少 2 条通向水岸的视线/步行通廊。' if has_water else '景观界面一侧应采用退台或低层体量，预留通向场地的视线通廊。'}",
        "地面设置连续消防车道与登高操作场地，消防车道净宽、净高不小于 4m，不得被景观占用。",
        f"地面绿地率估算不低于 {fmt_pct(ind['green_min'], 0)}；屋顶绿化不计入强制绿地率，仅作为品质加分项。",
        "立面遵循“基座—标准段—冠部”三段式逻辑，屋顶设备、电梯机房须内藏，不得突出天际线。",
        "地下车库轮廓规整，坡道避开主入口广场；地库人员经核心筒或下沉庭院进入地面，避免穿越景观庭院。",
    ]

    target_matrix = [
        {"item": "用地面积", "target": f"{fmt_int(ind['site_area_sqm'])}㎡", "strategy": "规则矩形示意，落实退线与城市界面"},
        {"item": "计容建筑面积", "target": f"≤ {fmt_int(ind['gfa_above_sqm'])}㎡", "strategy": "以计容上限为控制目标，三案均控制在 95%~100%"},
        {"item": "容积率", "target": f"≤ {ind['far_max']:.2f}", "strategy": "以地上计容面积 / 用地面积核算"},
        {"item": "建筑密度", "target": f"≤ {fmt_pct(ind['coverage_max'])}", "strategy": "控制基底投影，留出中央庭院与广场"},
        {"item": "绿地率", "target": f"≥ {fmt_pct(ind['green_min'])}", "strategy": "地面绿地 + 庭院 + 滨水绿带（不含屋顶）"},
        {"item": "建筑高度", "target": f"≤ {ind['height_limit_m']:g}m", "strategy": "首层 4.5m + 标准层 4.2m + 女儿墙 0.9m"},
        {"item": "机动车停车", "target": f"≥ {fmt_int(ind['parking_stalls_demand'])} 辆", "strategy": "地下车库集中布置，东侧坡道进出"},
        {"item": "公共空间", "target": "每案 ≥ 1 个中央公共空间", "strategy": "中央庭院 / 下沉广场 / 创意街巷 + 屋顶露台"},
    ]

    strategy = {
        "meta": {
            "project_name": project_name,
            "type_label": type_label,
            "generated_at": now_iso(),
            "knowledge_version": kb.get("meta", {}).get("version", "1.0"),
        },
        "vision": vision,
        "positioning": positioning,
        "core_tensions": tensions,
        "spatial_framework": spatial_framework,
        "pillars": pillars,
        "design_rules": design_rules,
        "target_matrix": target_matrix,
        "kb_refs": [e["id"] for e in selected],
        "knowledge_used": [
            {"id": e["id"], "title": e["title"], "category": e["category"], "summary": e.get("summary", ""), "source": e.get("source", "")}
            for e in selected
        ],
    }
    return strategy, selected


def strategy_to_markdown(s: dict, analysis: dict) -> str:
    ind = analysis["indicators"]
    lines = [
        f"# 设计策略 · {s['meta']['project_name']}",
        "",
        "## 一、设计愿景",
        "",
        f"> {s['vision']}",
        "",
        f"**项目定位**：{s['positioning']}",
        "",
        "## 二、核心矛盾与回应",
        "",
    ]
    for i, t in enumerate(s["core_tensions"], 1):
        lines += [f"### {i}. {t['title']}", "", f"- **矛盾**：{t['tension']}", f"- **回应**：{t['response']}", ""]

    lines += ["## 三、空间结构", "", f"**{s['spatial_framework']['title']}**", ""]
    for item in s["spatial_framework"]["items"]:
        lines.append(f"- **{item['name']}**：{item['desc']}")

    lines += ["", "## 四、六大设计策略", ""]
    for p in s["pillars"]:
        lines += [f"### {p['title']}", "", f"- **问题**：{p['issue']}", f"- **依据**：{p['evidence']}", "- **动作**："]
        for a in p["actions"]:
            lines.append(f"  - {a}")
        lines += [f"- **结果**：{p['outcome']}", f"- **指标/控制**：{'；'.join(p['indicators'])}", f"- **知识库引用**：{', '.join(p['kb_refs']) or '—'}", ""]

    lines += ["## 五、设计控制规则（用于总图/体量与图纸自检）", ""]
    for i, r in enumerate(s["design_rules"], 1):
        lines.append(f"{i}. {r}")

    lines += ["", "## 六、目标控制矩阵", "", "| 控制项 | 目标 | 策略动作 |", "|---|---|---|"]
    for row in s["target_matrix"]:
        lines.append(f"| {row['item']} | {row['target']} | {row['strategy']} |")

    lines += ["", "## 七、知识库依据", "", "| 编号 | 类别 | 标题 | 摘要 |", "|---|---|---|---|"]
    cat_cn = {
        "regulation": "规范", "principle": "原理", "typology": "类型", "case": "案例",
        "material": "材料", "climate": "气候", "presentation": "汇报", "lesson": "复盘",
    }
    for k in s["knowledge_used"]:
        lines.append(f"| {k['id']} | {cat_cn.get(k['category'], k['category'])} | {k['title']} | {k['summary']} |")
    lines.append("")
    return "\n".join(lines)


def run_strategy(project_dir: str | Path, kb_path: str | Path | None = None) -> dict:
    root = init_project(project_dir)
    analysis_file = root / "analysis" / "brief_analysis.json"
    if not analysis_file.exists():
        raise FileNotFoundError("还没有任务书解析结果，请先运行 parse 命令。")
    analysis = read_json(analysis_file)
    kb = load_kb(kb_path)
    strategy, selected = build_strategy(analysis, kb)
    out_s = root / "strategy" / "strategy.json"
    out_md = root / "strategy" / "strategy.md"
    out_k = root / "strategy" / "selected_knowledge.json"
    write_json(out_s, strategy)
    write_text(out_md, strategy_to_markdown(strategy, analysis))
    write_json(out_k, selected)
    set_phase(root, "strategy", "done", [str(out_s), str(out_md), str(out_k)], "策略框架完成")
    return strategy


def strategy_command(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    s = run_strategy(root, kb_path=getattr(args, "kb", None))
    print(f"已生成设计策略：{s['meta']['project_name']}")
    print(f"  愿景：{s['vision'][:80]}…")
    print(f"  空间结构：{s['spatial_framework']['title']}｜6 大策略｜{len(s['design_rules'])} 条设计规则｜引用知识 {len(s['kb_refs'])} 条")
    print(f"  详见：{root / 'strategy' / 'strategy.md'}")
    return 0
