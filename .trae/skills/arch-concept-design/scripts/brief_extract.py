"""任务书解析：从纯文本里抽取项目名称、硬指标、类型、场地与功能构成。"""
from __future__ import annotations

import re
from typing import Any

from programs import resolve_profile


# ---------------------------------------------------------------------------
# 数值与文本抽取小工具
# ---------------------------------------------------------------------------
def _clean_line(line: str) -> str:
    return re.sub(r"^\s*(?:[-*•·●▪]|\d+[.、)]|[（(]\d+[）)])\s*", "", line.strip())


def _to_float(s: str) -> float:
    return float(str(s).replace(",", "").replace("，", "").strip())


def _extract_area(line: str) -> tuple[float | None, str, str]:
    """返回 (平方米数值, 单位原文, 匹配文本)。"""
    pat = re.compile(
        r"(\d[\d,]*(?:\.\d+)?)\s*(万\s*(?:平方米|平米|㎡|m²|m2)|万平方米|公顷|亩|平方米|平米|㎡|m²|m2)",
        re.IGNORECASE,
    )
    m = pat.search(line)
    if not m:
        return None, "", ""
    raw = _to_float(m.group(1))
    unit = re.sub(r"\s+", "", m.group(2)).lower()
    if unit.startswith("万"):
        val = raw * 10000
    elif unit == "公顷":
        val = raw * 10000
    elif unit == "亩":
        val = raw * 666.6667
    else:
        val = raw
    return val, unit, m.group(0)


def _extract_percent(line: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*[%％]", line)
    if m:
        return _to_float(m.group(1)) / 100.0
    return None


def _clip(text: str, n: int = 90) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def _strip_bullet(text: str) -> str:
    return re.sub(r"^[#\-\s\d、.）)（(]+", "", text).strip()


ROLE_KEYWORD = [
    ("residential", ["住宅", "公寓", "宿舍", "人才房", "租赁住房", "安置"]),
    ("office", ["办公", "研发", "总部", "写字楼", "科创", "孵化"]),
    ("commercial", ["商业", "零售", "餐饮", "咖啡", "店铺", "街区", "商铺", "食堂"]),
    ("culture", ["文化", "展览", "展厅", "美术馆", "博物馆", "图书", "剧场", "报告厅", "艺术", "阅览"]),
    ("workshop", ["工坊", "创客", "实验", "制作", "手作", "打样", "工作室"]),
    ("shared", ["共享", "会议", "路演", "服务", "大厅", "配套", "社区活动", "健身", "托育"]),
]
UNDERGROUND_KW = ["地下", "车库", "停车", "设备用房", "人防", "机房", "仓储物流"]


def classify_role(name: str) -> str:
    """按功能名称猜角色（住宅/办公/商业/文化/工坊/共享）。"""
    for role, kws in ROLE_KEYWORD:
        if any(k in name for k in kws):
            return role
    return "shared"



def parse_project_name(raw_lines: list[str], full_text: str, name_override: str, assumptions: list[str]) -> str:
    """取项目名称：优先任务书显式声明，其次一级标题，最后给默认名并记假设。"""
    project_name = name_override.strip()
    if not project_name:
        m = re.search(r"(?:项目名称|工程名称|项目名)[：:]\s*([^\n，。；]{2,40})", full_text)
        if m:
            project_name = m.group(1).strip()
    if not project_name:
        for raw in raw_lines:
            s = raw.strip()
            if s.startswith("#"):
                candidate = s.lstrip("#").strip()
                candidate = re.sub(r"^(?:设计任务书|项目任务书|任务书)[：:｜|\-—\s]*", "", candidate).strip()
                if candidate and not re.fullmatch(r"(设计任务书|项目任务书|任务书|方案设计任务书)", candidate):
                    project_name = candidate
                    break
    if not project_name:
        project_name = "建筑概念方案设计项目"
        assumptions.append("任务书未提供项目名称，暂用“建筑概念方案设计项目”。")
    return project_name


def extract_raw_indicators(lines: list[str], sources: dict[str, str], derived: list[str], assumptions: list[str]) -> dict:
    """逐行抽取硬指标原值（面积、容积率、密度、绿地、限高、层数、车位、退线、场地尺寸）。"""
    raw: dict[str, Any] = {
        "site_area": None, "gfa_above": None, "gfa_total": None, "underground_gfa": None,
        "far_max": None, "far_values": [], "coverage_max": None, "green_min": None,
        "height_limit": None, "floors_above": None, "floors_below": None,
        "parking_explicit": None, "parking_ratio": None,
        "setbacks": {}, "site_width": None, "site_depth": None,
    }

    # ---- 逐行抽取硬指标 ----
    for ln in lines:
        if any(k in ln for k in ("容积率",)):
            m = re.search(r"容积率[^0-9]{0,18}(\d+(?:\.\d+)?(?:\s*[~～\-—至]\s*\d+(?:\.\d+)?)?)", ln)
            if m:
                nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", m.group(1))]
                if nums:
                    raw["far_values"] = nums
                    raw["far_max"] = max(nums)
                    sources["far_max"] = _clip(ln)

        if any(k in ln for k in ("建筑密度", "建筑覆盖率", "覆盖率")) and "绿地" not in ln:
            p = _extract_percent(ln)
            if p is None:
                m = re.search(r"(?:建筑密度|覆盖率)[^0-9]{0,10}(0?\.\d+)", ln)
                if m:
                    p = float(m.group(1))
            if p is not None:
                raw["coverage_max"] = p
                sources["coverage_max"] = _clip(ln)

        if "绿地率" in ln or "绿化率" in ln:
            p = _extract_percent(ln)
            if p is not None:
                raw["green_min"] = p
                sources["green_min"] = _clip(ln)

        if ("限高" in ln or "建筑限高" in ln or ("建筑高度" in ln and "不超过" in ln)) and "层高" not in ln:
            m = re.search(r"(?:限高|建筑高度|高度)[^0-9]{0,10}(\d+(?:\.\d+)?)\s*(?:米|m|M)?", ln)
            if m:
                raw["height_limit"] = float(m.group(1))
                sources["height_limit"] = _clip(ln)
        elif "建筑高度" in ln and "层高" not in ln and raw["height_limit"] is None:
            m = re.search(r"建筑高度[^0-9]{0,10}(\d+(?:\.\d+)?)\s*(?:米|m|M)", ln)
            if m:
                raw["height_limit"] = float(m.group(1))
                sources["height_limit"] = _clip(ln)

        m = re.search(r"地上[^0-9]{0,10}(\d+)\s*层", ln)
        if m:
            raw["floors_above"] = int(m.group(1))
            sources["floors_above"] = _clip(ln)
        m = re.search(r"地下[^0-9]{0,10}(\d+)\s*层", ln)
        if m:
            raw["floors_below"] = int(m.group(1))
            sources["floors_below"] = _clip(ln)

        if "车位" in ln or "停车位" in ln:
            ratio = None
            mr = re.search(r"(\d+(?:\.\d+)?)\s*(?:辆|个|车位)?\s*/\s*100\s*(?:平方米|平米|㎡|m²|m2)", ln, re.IGNORECASE)
            if mr:
                ratio = float(mr.group(1))
            else:
                mr2 = re.search(r"每\s*100\s*(?:平方米|平米|㎡|m²|m2)[^0-9]{0,6}(\d+(?:\.\d+)?)\s*(?:辆|个)?", ln, re.IGNORECASE)
                if mr2:
                    ratio = float(mr2.group(1))
            if ratio is not None:
                raw["parking_ratio"] = ratio
                sources["parking_ratio"] = _clip(ln)
            cleaned = re.sub(r"\d+(?:\.\d+)?\s*(?:辆|个|车位)?\s*/\s*100\s*(?:平方米|平米|㎡|m²|m2)", "", ln, flags=re.IGNORECASE)
            cleaned = re.sub(r"每\s*100\s*(?:平方米|平米|㎡|m²|m2)[^0-9]{0,6}\d+(?:\.\d+)?", "", cleaned)
            mt = re.search(r"(\d[\d,]*)\s*(?:辆|个)", cleaned)
            if mt:
                val = int(_to_float(mt.group(1)))
                if val >= 5:
                    raw["parking_explicit"] = val
                    sources["parking_explicit"] = _clip(ln)

        if any(k in ln for k in ("退线", "退让", "退用地红线", "建筑退让")) and not ln.startswith("#"):
            for d, num in re.findall(r"(北|南|东|西)(?:侧|面)?[^0-9，,。；;]{0,10}(\d+(?:\.\d+)?)\s*(?:米|m|M)", ln):
                raw["setbacks"][{"北": "north", "南": "south", "东": "east", "西": "west"}[d]] = float(num)
            if raw["setbacks"]:
                sources["setbacks"] = _clip(ln)
            else:
                mg = re.search(r"(?:不小于|不少于|≥|大于)?\s*(\d+(?:\.\d+)?)\s*(?:米|m|M)", ln)
                if mg and ("红线" in ln or "退线" in ln or "退让" in ln):
                    v = float(mg.group(1))
                    raw["setbacks"] = {"north": v, "south": v, "east": v, "west": v}
                    sources["setbacks"] = _clip(ln)

        if "东西" in ln and "南北" in ln and ("米" in ln or "m" in ln.lower()):
            mw = re.search(r"东西[^0-9]{0,8}(\d+(?:\.\d+)?)\s*(?:米|m|M)", ln)
            md = re.search(r"南北[^0-9]{0,8}(\d+(?:\.\d+)?)\s*(?:米|m|M)", ln)
            if mw and md:
                raw["site_width"] = float(mw.group(1))
                raw["site_depth"] = float(md.group(1))
                sources["site_dims"] = _clip(ln)

        # 用地面积
        if ("用地面积" in ln or "建设用地面积" in ln) and "建筑" not in ln and "绿" not in ln:
            val, _, _ = _extract_area(ln)
            if val is not None:
                raw["site_area"] = val
                sources["site_area"] = _clip(ln)

        # 建筑面积（区分地上/地下/总）
        if "建筑面积" in ln:
            val, _, _ = _extract_area(ln)
            if val is not None:
                is_underground = ("地下" in ln) and ("地上" not in ln)
                if is_underground:
                    raw["underground_gfa"] = val
                    sources["underground_gfa"] = _clip(ln)
                elif "计容" in ln or "地上" in ln:
                    raw["gfa_above"] = val
                    sources["gfa_above"] = _clip(ln)
                elif "总建筑面积" in ln:
                    raw["gfa_total"] = val
                    sources["gfa_total"] = _clip(ln)

    # 合并“总建筑面积”兜底
    if raw["gfa_above"] is None and raw["gfa_total"] is not None:
        raw["gfa_above"] = raw["gfa_total"] - (raw["underground_gfa"] or 0.0)
        derived.append("gfa_above_sqm")
        assumptions.append("任务书未单列地上计容面积，按“总建筑面积 − 地下建筑面积”推算。")
    return raw


def detect_type(project_name: str, full_text: str) -> tuple[str, dict]:
    """按关键词打分判断项目类型，返回类型键与对应经验档案。"""
    type_scores = {"cultural_creative": 0, "culture": 0, "office": 0, "commercial": 0, "residential": 0, "education": 0}
    name_and_goals_guess = project_name + "\n" + full_text[:2000]
    keywords = {
        "cultural_creative": ["创意", "文创", "文化创意", "创意园", "艺术社区", "文化综合体"],
        "culture": ["文化中心", "文化馆", "美术馆", "博物馆", "展览馆", "艺术中心", "剧院", "图书馆", "文化建筑"],
        "office": ["办公", "研发", "总部", "科创", "软件园", "产业园", "写字楼", "孵化"],
        "commercial": ["商业", "购物中心", "街区", "零售", "综合体", "mall", "商场"],
        "residential": ["住宅", "居住", "公寓", "人才社区", "小区", "安置房", "租赁住房"],
        "education": ["学校", "小学", "中学", "幼儿园", "学院", "校园", "教学楼", "教育"],
    }
    for key, kws in keywords.items():
        for kw in kws:
            type_scores[key] += name_and_goals_guess.count(kw) * 2
            if kw in project_name:
                type_scores[key] += 5
    best_type = max(type_scores, key=lambda k: type_scores[k])
    if type_scores[best_type] == 0:
        best_type = "mixed"
    profile = resolve_profile(best_type)
    return best_type, profile


def collect_sections(raw_lines: list[str], best_type: str, lines: list[str], assumptions: list[str]) -> tuple[list[str], list[str], list[str]]:
    """按标题切分设计目标、场地条件与功能构成三类文字段落，缺失时给默认值。"""
    site_notes: list[str] = []
    goals: list[str] = []
    program_lines: list[str] = []
    underway: str | None = None
    for idx, raw_line in enumerate(raw_lines):
        s = raw_line.strip()
        if not s:
            continue
        is_heading = s.startswith("#") or bool(re.match(r"^[一二三四五六七八九十]+[、.．]", s))
        heading_text = re.sub(r"^[#\s一二三四五六七八九十、.．]+", "", s)
        if is_heading:
            underway = None
            if re.search(r"设计目标|设计愿景|愿景|目标与定位|设计定位|设计理念|定位", heading_text):
                underway = "goals"
                continue
            if re.search(r"场地条件|场地概况|周边环境|区位|现状条件|限制条件|场地现状|周边条件", heading_text):
                underway = "site"
                continue
            if re.search(r"功能|业态|建设内容|项目组成|面积构成|功能构成|功能要求", heading_text):
                underway = "program"
                continue
            continue
        if underway == "goals":
            goals.append(_strip_bullet(s))
        elif underway == "site":
            site_notes.append(_strip_bullet(s))
        elif underway == "program":
            program_lines.append(_strip_bullet(s))

    if not goals:
        prefix_map = {
            "cultural_creative": "打造兼具文化展示、创意办公与公共生活的城市文化客厅",
            "culture": "打造开放、亲民、具有地域识别度的城市文化客厅",
            "office": "打造高效、绿色、促进交流的科创办公园区",
            "commercial": "打造全天候、可漫步、有活力的城市商业街区",
            "residential": "打造全龄友好、日照充足、邻里共享的品质社区",
            "education": "打造安全、开放、支持多元学习方式的成长校园",
            "mixed": "打造功能复合、步行友好、具有场所精神的城市综合体",
        }
        goals = [prefix_map.get(best_type, prefix_map["mixed"])]
        assumptions.append("任务书未单列设计目标，已结合项目类型给出默认目标。")

    # 补充非标题下的场地线索
    if not site_notes:
        for ln in lines:
            if re.search(r"(东|南|西|北)(侧|面|临|紧邻|为)", ln) and re.search(r"路|江|河|湖|公园|绿|地铁|社区", ln):
                site_notes.append(ln)
    if not site_notes:
        site_notes = ["场地周边条件未在任务书中明确，暂按南侧城市道路、东侧次干道、北侧相邻用地、西侧景观界面考虑。"]
        assumptions.append("场地周边道路与景观界面未明确，按常规布局暂定，需现场踏勘与红线图复核。")
    return goals, site_notes, program_lines


def parse_site_context(site_notes: list[str], full_text: str, assumptions: list[str]) -> dict:
    """解析四至方位描述、临水界面、气候区与项目地点。"""
    context: dict[str, str] = {}
    def _clauses(line: str) -> list[str]:
        out, buf, depth = [], "", 0
        for ch in line:
            if ch in "（(":
                depth += 1
            elif ch in "）)":
                depth = max(0, depth - 1)
            if ch in "，," and depth == 0:
                out.append(buf)
                buf = ""
            elif ch in "。":
                out.append(buf)
                buf = ""
            else:
                buf += ch
        if buf.strip():
            out.append(buf)
        return [x.strip() for x in out if x.strip()]

    for ln in site_notes:
        for d in ("北", "南", "东", "西"):
            for clause in _clauses(ln):
                if clause.startswith(d) and len(clause) >= 2 and clause[1] in "侧面":
                    phrase = clause[:60].strip()
                    if d not in context or len(phrase) > len(context[d]):
                        context[d] = phrase
                    break
    dir_keys = {"北": "north", "南": "south", "东": "east", "西": "west"}
    context_en = {dir_keys[k]: v for k, v in context.items()}
    has_water = bool(re.search(r"江|河|湖|海|水岸|滨水|水库|溪", full_text))
    waterfront = None
    if has_water:
        m = re.search(r"(东|南|西|北)(?:侧|面|临|紧邻)?[^，。；\n]{0,14}(?:江|河|湖|海|水岸|滨水)", full_text)
        if m:
            waterfront = dir_keys[m.group(1)]
        else:
            for d, k in dir_keys.items():
                if d in context and re.search(r"江|河|湖|海|水", context[d]):
                    waterfront = k
                    break
        if not waterfront:
            waterfront = "west"
    climate = "夏热冬冷"
    for c in ("夏热冬冷", "夏热冬暖", "严寒", "寒冷", "温和"):
        if c in full_text:
            climate = c
            break
    else:
        assumptions.append("任务书未明确气候区，暂按“夏热冬冷”地区考虑，需以项目所在地为准。")
    location = ""
    mloc = re.search(r"(?:项目位置|项目地点|建设地点|区位|位于)[：:]\s*([^\n。；]{2,40})", full_text)
    if mloc:
        location = mloc.group(1).strip()
    return {"context_en": context_en, "waterfront": waterfront, "has_water": has_water,
            "climate": climate, "location": location}


def parse_program(program_lines: list[str]) -> tuple[list[dict], list[dict]]:
    """把功能构成段落拆成地上功能项与地下/配套功能项。"""
    ROLE_KEYWORD = [
        ("residential", ["住宅", "公寓", "宿舍", "人才房", "租赁住房", "安置"]),
        ("office", ["办公", "研发", "总部", "写字楼", "科创", "孵化"]),
        ("commercial", ["商业", "零售", "餐饮", "咖啡", "店铺", "街区", "商铺", "食堂"]),
        ("culture", ["文化", "展览", "展厅", "美术馆", "博物馆", "图书", "剧场", "报告厅", "艺术", "阅览"]),
        ("workshop", ["工坊", "创客", "实验", "制作", "手作", "打样", "工作室"]),
        ("shared", ["共享", "会议", "路演", "服务", "大厅", "配套", "社区活动", "健身", "托育"]),
    ]
    UNDERGROUND_KW = ["地下", "车库", "停车", "设备用房", "人防", "机房", "仓储物流"]

    def classify_role(name: str) -> str:
        for role, kws in ROLE_KEYWORD:
            if any(k in name for k in kws):
                return role
        return "shared"

    raw_program: list[dict] = []
    underground_program: list[dict] = []
    if program_lines:
        for ln in program_lines:
            if any(k in ln for k in ("合计", "总计", "小计")) or re.search(r"总建筑面积|计容建筑面积|用地面积", ln):
                continue
            pct = _extract_percent(ln)
            area, _, _ = _extract_area(ln)
            if area is None and pct is None:
                continue
            # 名称：第一个冒号/破折号之前，或去掉数量后的文字
            sep = re.split(r"[：:｜|—\-–]{1,2}", ln, maxsplit=1)
            if len(sep) == 2 and sep[0].strip():
                name = sep[0].strip()
            else:
                name = re.sub(r"\d[\d,]*(?:\.\d+)?\s*(?:万\s*(?:平方米|平米|㎡|m²|m2)|平方米|平米|㎡|m²|m2)", "", ln)
                name = re.sub(r"[（(][^）)]*[）)]", "", name)
                name = re.sub(r"占.{0,8}\d+(?:\.\d+)?\s*[%％]", "", name)
                name = name.strip(" ，,。；;：:-—")
            name = re.sub(r"^[（(]?[一二三四五六七八九十\d]+[）)、.]\s*", "", name).strip()
            if not name:
                continue
            item = {"name": name[:18], "brief_area_sqm": area, "percent": pct, "raw": _clip(ln, 120)}
            if any(k in name for k in UNDERGROUND_KW):
                underground_program.append({"name": item["name"], "area_sqm": area, "raw": item["raw"]})
            else:
                raw_program.append(item)
    return raw_program, underground_program
