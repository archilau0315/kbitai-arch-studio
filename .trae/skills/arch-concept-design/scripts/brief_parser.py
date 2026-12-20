"""设计任务书解析：读 md/txt/docx/json，抽取指标、功能、场地与目标，计算与校验并列出待确认问题。"""
from __future__ import annotations

import argparse
import json
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from common import (
    fmt_int,
    fmt_num,
    fmt_pct,
    init_project,
    now_iso,
    read_json,
    read_text,
    set_phase,
    write_json,
    write_text,
)
from programs import PROFILES, resolve_profile, role_labels, type_label

GROUND_H = 4.5
UPPER_H = 4.2
PARAPET_H = 0.9


# ---------------------------------------------------------------------------
# 文本读取
# ---------------------------------------------------------------------------
def _docx_text(path: Path) -> str:
    """不依赖 python-docx，直接解析 docx 的 XML 文本（段落与表格单元格均可读出）。"""
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines: list[str] = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [t.text or "" for t in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
        line = "".join(texts).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _flatten_json(data: Any, prefix: str = "") -> list[str]:
    lines: list[str] = []
    if isinstance(data, dict):
        # 兼容 {name, area} 功能列表项
        if "name" in data and ("area" in data or "area_sqm" in data or "面积" in data):
            area = data.get("area", data.get("area_sqm", data.get("面积")))
            extra = ""
            if "ratio" in data or "占比" in data:
                r = data.get("ratio", data.get("占比"))
                try:
                    rv = float(r)
                    if rv <= 1:
                        rv *= 100
                    extra = f"（约占 {rv:g}%）"
                except (TypeError, ValueError):
                    pass
            lines.append(f"{data['name']}：{area} 平方米{extra}")
            return lines
        for k, v in data.items():
            key = str(k)
            if isinstance(v, (dict, list)):
                lines.append(f"{key}：")
                lines.extend(_flatten_json(v, key))
            else:
                lines.append(f"{key}：{v}")
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, (dict, list)):
                lines.extend(_flatten_json(item, prefix))
            else:
                lines.append(f"- {item}")
    else:
        lines.append(str(data))
    return lines


def extract_brief_text(path: str | Path) -> tuple[str, str]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到任务书：{p}")
    suffix = p.suffix.lower()
    if suffix in (".md", ".txt", ".markdown"):
        return read_text(p), suffix.lstrip(".")
    if suffix == ".json":
        data = read_json(p)
        if isinstance(data, dict) and isinstance(data.get("text"), str):
            return data["text"], "json"
        return "\n".join(_flatten_json(data)), "json"
    if suffix == ".docx":
        return _docx_text(p), "docx"
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise ValueError("当前环境不能直接读 PDF，请将任务书另存为 .docx 或 .md/.txt 后再运行。") from exc
        reader = PdfReader(str(p))
        return "\n".join((page.extract_text() or "") for page in reader.pages), "pdf"
    raise ValueError(f"不支持的任务书格式：{suffix}。请使用 .md / .txt / .docx / .json。")


# ---------------------------------------------------------------------------
# 数值抽取小工具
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


# ---------------------------------------------------------------------------
# 主解析
# ---------------------------------------------------------------------------
def parse_brief(text: str, input_file: str = "", input_format: str = "", name_override: str = "") -> dict:
    raw_lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [_clean_line(ln) for ln in raw_lines if ln.strip()]
    full_text = "\n".join(lines)

    assumptions: list[str] = []
    sources: dict[str, str] = {}
    derived: list[str] = []
    conflicts: list[str] = []

    # ---- 项目名称 ----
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

    # ---- 类型判断 ----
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

    # ---- 场地条件与周边 ----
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

    # ---- 场地朝向与周边 ----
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

    # ---- 功能构成 ----
    role_keyword = [
        ("residential", ["住宅", "公寓", "宿舍", "人才房", "租赁住房", "安置"]),
        ("office", ["办公", "研发", "总部", "写字楼", "科创", "孵化"]),
        ("commercial", ["商业", "零售", "餐饮", "咖啡", "店铺", "街区", "商铺", "食堂"]),
        ("culture", ["文化", "展览", "展厅", "美术馆", "博物馆", "图书", "剧场", "报告厅", "艺术", "阅览"]),
        ("workshop", ["工坊", "创客", "实验", "制作", "手作", "打样", "工作室"]),
        ("shared", ["共享", "会议", "路演", "服务", "大厅", "配套", "社区活动", "健身", "托育"]),
    ]
    underground_kw = ["地下", "车库", "停车", "设备用房", "人防", "机房", "仓储物流"]

    def classify_role(name: str) -> str:
        for role, kws in role_keyword:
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
            if any(k in name for k in underground_kw):
                underground_program.append({"name": item["name"], "area_sqm": area, "raw": item["raw"]})
            else:
                raw_program.append(item)

    # ---- 核心指标推演与缺口处理 ----
    site_area = raw["site_area"]
    gfa_above = raw["gfa_above"]
    far_max = raw["far_max"]

    if site_area is None and gfa_above is not None and far_max:
        site_area = gfa_above / far_max
        derived.append("site_area_sqm")
        assumptions.append(f"任务书未提供用地面积，按计容面积 ÷ 容积率推算约 {fmt_int(site_area)}㎡，需以红线图为准。")
    if site_area is None:
        # 尝试从 title/正文数字兜底，否则报错让用户补充
        raise ValueError("任务书缺少“用地面积”（或可用“计容面积 + 容积率”推算）。请补充用地面积后重试。")

    if gfa_above is None:
        if far_max is not None:
            gfa_above = site_area * far_max
            derived.append("gfa_above_sqm")
            assumptions.append(f"任务书未提供计容建筑面积，按用地面积 × 容积率上限计算为 {fmt_int(gfa_above)}㎡。")
        else:
            raise ValueError("任务书缺少“计容/地上建筑面积”或“容积率”，无法确定建设规模。请补充后重试。")

    if far_max is None:
        far_max = gfa_above / site_area
        derived.append("far_max")
        assumptions.append(f"任务书未提供容积率，按计容面积 ÷ 用地面积反算为 {far_max:.2f}。")

    cap_gfa = site_area * far_max
    if gfa_above > cap_gfa * 1.001:
        conflicts.append(
            f"任务书要求计容面积 {fmt_int(gfa_above)}㎡，但按容积率上限 {far_max:g} 计算最多 {fmt_int(cap_gfa)}㎡，两者矛盾；方案按更严格的 {fmt_int(cap_gfa)}㎡ 控制。"
        )
        gfa_above = cap_gfa
        derived.append("gfa_above_sqm(capped)")
    gfa_target = min(gfa_above, cap_gfa)

    if raw["site_width"] and raw["site_depth"]:
        site_w, site_d = raw["site_width"], raw["site_depth"]
        if abs(site_w * site_d - site_area) / max(site_area, 1) > 0.05:
            assumptions.append(
                f"任务书给出的东西×南北尺寸（{site_w:g}×{site_d:g}m={fmt_int(site_w * site_d)}㎡）与用地面积 {fmt_int(site_area)}㎡ 有偏差，图形采用面积 {fmt_int(site_area)}㎡ 并按长宽比例近似生成。"
            )
            scale = math.sqrt(site_area / (site_w * site_d))
            site_w *= scale
            site_d *= scale
            derived.append("site_dims")
    else:
        aspect = 1.45
        site_w = math.sqrt(site_area * aspect)
        site_d = site_area / site_w
        derived.append("site_dims")
        assumptions.append(f"任务书未给出场地长宽，按东西:南北 ≈ {aspect}:1 生成近似矩形（约 {site_w:.0f}m × {site_d:.0f}m），仅用于概念示意，须以红线图替换。")

    coverage_max = raw["coverage_max"]
    if coverage_max is None:
        coverage_max = profile["default_coverage"]
        derived.append("coverage_max")
        assumptions.append(f"任务书未明确建筑密度上限，暂按 {fmt_pct(coverage_max, 0)}（{profile['label']}经验值）控制。")
    green_min = raw["green_min"]
    if green_min is None:
        green_min = profile["default_green"]
        derived.append("green_min")
        assumptions.append(f"任务书未明确绿地率下限，暂按 {fmt_pct(green_min, 0)} 控制。")

    height_limit = raw["height_limit"]
    floors_above = raw["floors_above"]
    default_heights = {"creative": 36, "office": 45, "commercial": 36, "residential": 54, "education": 24, "culture": 30}
    if height_limit is None and floors_above is not None:
        height_limit = GROUND_H + max(floors_above - 1, 0) * UPPER_H + PARAPET_H
        derived.append("height_limit_m")
        assumptions.append(f"任务书未给出限高，按地上 {floors_above} 层（首层 4.5m + 标准层 4.2m + 女儿墙 0.9m）推定为约 {height_limit:.1f}m。")
    elif height_limit is None:
        height_limit = float(default_heights.get(profile["key"], 36))
        derived.append("height_limit_m")
        assumptions.append(f"任务书未给出限高，暂按 {height_limit:g}m（经验值）控制，需以规划条件为准。")

    max_floors_by_height = max(1, int(math.floor((height_limit - PARAPET_H - GROUND_H) / UPPER_H + 1e-6)) + 1)
    if floors_above is None:
        floors_above = max_floors_by_height
        derived.append("floors_above_limit")
    else:
        allowed = max(1, int(math.floor((height_limit - PARAPET_H - GROUND_H) / UPPER_H + 1e-6)) + 1)
        if floors_above > allowed:
            conflicts.append(
                f"任务书要求地上 {floors_above} 层，但按限高 {height_limit:g}m 与概念层高（首层 4.5m、标准层 4.2m）最多约 {allowed} 层；方案按 {allowed} 层控制，或需调整层高。"
            )
            floors_above = allowed
            derived.append("floors_above_limit")
    floors_below = raw["floors_below"] or 1
    if raw["floors_below"] is None:
        assumptions.append("任务书未明确地下层数，暂按地下 1 层布置车库与设备用房。")

    # 退线
    default_setback = {"north": 10.0, "south": 10.0, "east": 8.0, "west": 8.0} if height_limit > 24 else {
        "north": 6.0, "south": 6.0, "east": 5.0, "west": 5.0,
    }
    setbacks = {k: float(raw["setbacks"].get(k, default_setback[k])) for k in ("north", "south", "east", "west")}
    missing_sb = [k for k in ("north", "south", "east", "west") if k not in raw["setbacks"]]
    if missing_sb:
        label_cn = {"north": "北", "south": "南", "east": "东", "west": "西"}
        assumptions.append(
            "任务书退线未完整给出，缺项暂按：" + "、".join(f"{label_cn[k]}侧 {setbacks[k]:g}m" for k in missing_sb) + "，需以规划条件为准。"
        )
        derived.append("setbacks_m")

    # 停车
    ratio = raw["parking_ratio"]
    if ratio is None:
        ratio = float(profile["default_parking_ratio"])
        derived.append("parking_ratio_per_100sqm")
        assumptions.append(f"任务书未给出停车配比，暂按 {ratio:g} 车位/100㎡ 估算，需按当地配建标准复核。")
    parking_from_ratio = int(math.ceil(gfa_target / 100.0 * ratio - 1e-9))
    explicit = raw["parking_explicit"]
    demand = max(parking_from_ratio, int(explicit) if explicit else 0)
    if explicit and demand > parking_from_ratio:
        parking_basis = f"任务书要求不少于 {explicit} 辆，且按 {ratio:g} 车位/100㎡ 计算需 {parking_from_ratio} 辆，取较大值 {demand} 辆"
    else:
        parking_basis = f"按 {ratio:g} 车位/100㎡ × 计容面积 {fmt_int(gfa_target)}㎡ 计算，约 {parking_from_ratio} 辆（向上取整），方案取 {demand} 辆"
    underground_gfa = raw["underground_gfa"] or raw["gfa_total"] and max(raw["gfa_total"] - gfa_target, 0) or None
    if underground_gfa and underground_gfa > 0:
        pass
    else:
        underground_gfa = None

    # ---- 功能配比归一化 ----
    role_cn = role_labels(profile["key"])
    if not raw_program:
        raw_program = [
            {"name": nm, "brief_area_sqm": None, "percent": pct, "raw": "按项目类型经验默认配比"}
            for nm, role, pct in profile["default_program"]
        ]
        assumptions.append("任务书未列出功能面积构成，已按项目类型经验配比生成默认功能构成，需与业主确认。")

    known = []
    for item in raw_program:
        area = item.get("brief_area_sqm")
        pct = item.get("percent")
        est = area if area is not None else (gfa_target * pct if pct is not None else None)
        known.append(est)
    known_vals = [v for v in known if v is not None]
    known_sum = sum(known_vals)
    missing_idx = [i for i, v in enumerate(known) if v is None]
    if missing_idx:
        remain = max(gfa_target - known_sum, 0.0)
        each = remain / len(missing_idx) if remain > 0 else gfa_target / len(raw_program)
        for i in missing_idx:
            known[i] = each
    total_est = sum(known) or 1.0
    # 以任务书给出的总量归一化到计容面积
    normalized_areas = [v / total_est * gfa_target for v in known]
    # 四舍五入到 10㎡ 并修正最后一项
    rounded = [round(v / 10.0) * 10 for v in normalized_areas[:-1]]
    rounded.append(round(gfa_target - sum(rounded)))
    program = []
    for item, area in zip(raw_program, rounded):
        role = classify_role(item["name"])
        program.append({
            "name": item["name"],
            "role": role,
            "role_label": role_cn.get(role, role),
            "area_sqm": float(area),
            "ratio": round(area / gfa_target, 4) if gfa_target else 0,
            "brief_area_sqm": item.get("brief_area_sqm"),
            "percent_in_brief": item.get("percent"),
            "raw": item.get("raw", ""),
        })
    if not underground_program:
        underground_program = [{"name": "地下车库及设备用房", "area_sqm": round(demand * 34 + 600, -2), "raw": "按停车需求估算"}]
        assumptions.append("地下功能按停车需求 + 设备用房估算，最终以地下室专项方案为准。")

    if raw["coverage_max"] is not None and raw["green_min"] is not None:
        if raw["coverage_max"] + raw["green_min"] > 0.95:
            conflicts.append("建筑密度上限与绿地率下限之和已接近或超过 100%，道路与广场空间严重不足，需复核指标。")

    open_questions = [
        "请提供正式用地红线图（含坐标、周边道路红线与河道蓝线）及场地现状竖向、市政管线资料，便于总图精确落位。",
        "请确认项目所在地现行规划技术规定：退线、日照、停车配建、绿地率折算、屋顶绿化与地下空间计容口径。",
        "地下车库、人防与设备用房面积目前按经验估算，需按当地人防与配建标准复核。",
        "概念阶段的指标与规范校核用于方向判断，正式报规前须由有资质设计单位完成日照、消防、交通等专项复核。",
    ]
    if assumptions:
        open_questions.insert(0, "任务书存在未明确项，已按下述假设推进，请确认：" + "；".join(assumptions[:4]))

    type_cn = type_label(best_type)
    analysis = {
        "meta": {
            "project_name": project_name,
            "type_key": best_type,
            "type_label": type_cn,
            "profile": profile["key"],
            "profile_label": profile["label"],
            "location": location,
            "climate": climate,
            "parsed_at": now_iso(),
            "input_file": str(input_file),
            "input_format": input_format,
            "floor_height_concept": {"ground": GROUND_H, "upper": UPPER_H, "parapet": PARAPET_H},
        },
        "site": {
            "area_sqm": round(site_area, 1),
            "width_m": round(site_w, 2),
            "depth_m": round(site_d, 2),
            "orientation": "北",
            "context": context_en,
            "waterfront": waterfront,
            "has_water": has_water,
            "site_notes": site_notes,
        },
        "indicators": {
            "site_area_sqm": round(site_area, 1),
            "site_width_m": round(site_w, 2),
            "site_depth_m": round(site_d, 2),
            "far_max": round(far_max, 3),
            "far_target": round(gfa_target / site_area, 3),
            "gfa_above_sqm": round(gfa_target, 1),
            "gfa_target_sqm": round(gfa_target, 1),
            "gfa_total_sqm": round(gfa_target + (underground_gfa or 0), 1) if underground_gfa else None,
            "underground_gfa_sqm": round(underground_gfa, 1) if underground_gfa else None,
            "coverage_max": round(coverage_max, 4),
            "green_min": round(green_min, 4),
            "height_limit_m": round(float(height_limit), 2),
            "floors_above_limit": int(floors_above),
            "floors_below": int(floors_below),
            "setbacks_m": setbacks,
            "parking_ratio_per_100sqm": round(float(ratio), 3),
            "parking_explicit": explicit,
            "parking_stalls_demand": int(demand),
            "parking_basis": parking_basis,
        },
        "program": program,
        "underground_program": underground_program,
        "goals": goals[:8],
        "site_notes": site_notes,
        "assumptions": assumptions,
        "open_questions": open_questions,
        "conflicts": conflicts,
        "derived": sorted(set(derived)),
        "sources": sources,
    }
    return analysis


# ---------------------------------------------------------------------------
# Markdown 输出
# ---------------------------------------------------------------------------
def analysis_to_markdown(a: dict) -> str:
    meta = a["meta"]
    ind = a["indicators"]
    site = a["site"]
    lines = [
        f"# 任务书解析 · {meta['project_name']}",
        "",
        f"- 项目类型：{meta['type_label']}（{meta['profile_label']}）",
        f"- 项目地点：{meta.get('location') or '待确认'}",
        f"- 气候区：{meta.get('climate') or '待确认'}",
        f"- 解析时间：{meta['parsed_at']}",
        f"- 输入文件：{meta.get('input_file') or '（未记录）'}",
        "",
        "## 一、核心指标",
        "",
        "| 指标 | 数值 | 说明 |",
        "|---|---:|---|",
        f"| 用地面积 | {fmt_int(ind['site_area_sqm'])} ㎡ | 约 {ind['site_width_m']:.0f} m × {ind['site_depth_m']:.0f} m（东西×南北） |",
        f"| 容积率上限 | {ind['far_max']:.2f} | 方案目标容积率 {ind['far_target']:.2f} |",
        f"| 计容建筑面积 | {fmt_int(ind['gfa_above_sqm'])} ㎡ | 地上计容控制目标 |",
        f"| 建筑密度上限 | {fmt_pct(ind['coverage_max'])} | 基底投影 / 用地面积 |",
        f"| 绿地率下限 | {fmt_pct(ind['green_min'])} | 地面绿地估算控制 |",
        f"| 建筑限高 | {ind['height_limit_m']:g} m | 概念层高：首层 4.5m、标准层 4.2m、女儿墙 0.9m |",
        f"| 层数 | 地上 ≤{ind['floors_above_limit']} 层 / 地下 {ind['floors_below']} 层 | 按限高与任务书取严 |",
        f"| 建筑退线 | 北 {ind['setbacks_m']['north']:g}m / 南 {ind['setbacks_m']['south']:g}m / 东 {ind['setbacks_m']['east']:g}m / 西 {ind['setbacks_m']['west']:g}m | 退用地红线 |",
        f"| 机动车位 | ≥ {fmt_int(ind['parking_stalls_demand'])} 辆 | {ind['parking_basis']} |",
        "",
        "## 二、功能构成（地上计容）",
        "",
        "| 功能 | 角色 | 计容面积（㎡） | 占比 |",
        "|---|---|---:|---:|",
    ]
    for p in a["program"]:
        lines.append(f"| {p['name']} | {p['role_label']} | {fmt_num(p['area_sqm'], 0)} | {fmt_pct(p['ratio'])} |")
    total = sum(p["area_sqm"] for p in a["program"])
    lines.append(f"| **合计** |  | **{fmt_num(total, 0)}** | **100.0%** |")
    lines += ["", "地下/配套功能：" + "；".join(f"{p['name']}（约 {fmt_int(p.get('area_sqm'))}㎡）" for p in a.get("underground_program", [])), ""]
    lines += ["## 三、场地条件与周边", ""]
    ctx = site.get("context", {})
    if ctx:
        label = {"north": "北侧", "south": "南侧", "east": "东侧", "west": "西侧"}
        lines += [f"- {label[k]}：{v}" for k, v in ctx.items()]
    if site.get("has_water"):
        wf = {"north": "北", "south": "南", "east": "东", "west": "西"}.get(site.get("waterfront"), "西")
        lines.append(f"- 景观资源：场地{wf}侧临水，具备滨水景观界面。")
    if not a.get("site_notes"):
        lines.append("- 任务书未提供更多场地描述。")
    for note in a.get("site_notes", []):
        lines.append(f"- {note}")
    lines += ["", "## 四、设计目标", ""]
    for g in a["goals"]:
        lines.append(f"- {g}")
    lines += ["", "## 五、待确认问题", ""]
    for q in a.get("open_questions", []):
        lines.append(f"- {q}")
    if a.get("conflicts"):
        lines += ["", "## 六、指标冲突提示", ""]
        for c in a["conflicts"]:
            lines.append(f"- ⚠ {c}")
    if a.get("assumptions"):
        lines += ["", "## 七、暂定假设", ""]
        for s in a["assumptions"]:
            lines.append(f"- {s}")
    return "\n".join(lines) + "\n"


def open_questions_markdown(a: dict) -> str:
    lines = [f"# 待确认清单 · {a['meta']['project_name']}", ""]
    for i, q in enumerate(a.get("open_questions", []), 1):
        lines.append(f"{i}. {q}")
    lines.append("")
    if a.get("conflicts"):
        lines += ["## 指标冲突", ""]
        for c in a["conflicts"]:
            lines.append(f"- {c}")
        lines.append("")
    return "\n".join(lines)


def run_parse(project_dir: str | Path, brief: str | Path | None = None, name: str = "") -> dict:
    root = init_project(project_dir)
    brief_path = Path(brief) if brief else None
    if brief_path is None:
        for cand in ("brief.md", "brief.txt", "brief.docx", "brief.json", "brief.pdf"):
            p = root / cand
            if p.exists():
                brief_path = p
                break
    if brief_path is None or not brief_path.exists():
        raise FileNotFoundError(f"在 {root} 中找不到任务书（brief.md/txt/docx/json），请用 --brief 指定。")
    text, fmt = extract_brief_text(brief_path)
    analysis = parse_brief(text, input_file=str(brief_path), input_format=fmt, name_override=name)
    analysis["meta"]["project_dir"] = str(root)
    out_json = root / "analysis" / "brief_analysis.json"
    out_md = root / "analysis" / "brief_analysis.md"
    out_q = root / "analysis" / "open_questions.md"
    write_json(out_json, analysis)
    write_text(out_md, analysis_to_markdown(analysis))
    write_text(out_q, open_questions_markdown(analysis))
    set_phase(root, "parse", "done", [str(out_json), str(out_md), str(out_q)], "任务书解析完成")
    return analysis


def parse_command(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    analysis = run_parse(root, brief=args.brief, name=args.name or "")
    ind = analysis["indicators"]
    print(f"已解析任务书：{analysis['meta']['project_name']}（{analysis['meta']['type_label']}）")
    print(f"  用地 {fmt_int(ind['site_area_sqm'])}㎡｜容积率≤{ind['far_max']:.2f}｜计容 {fmt_int(ind['gfa_above_sqm'])}㎡｜限高 {ind['height_limit_m']:g}m｜密度≤{fmt_pct(ind['coverage_max'])}｜绿地≥{fmt_pct(ind['green_min'])}｜车位≥{ind['parking_stalls_demand']}")
    print(f"  识别功能 {len(analysis['program'])} 项；暂定假设 {len(analysis['assumptions'])} 条；待确认 {len(analysis['open_questions'])} 条")
    if analysis.get("conflicts"):
        print("  指标冲突：")
        for c in analysis["conflicts"]:
            print(f"    - {c}")
    print(f"  详见：{root / 'analysis' / 'brief_analysis.md'}")
    return 0
