"""任务书读取：把 md/txt/docx/json/pdf 统一读成纯文本。"""
from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from common import read_json, read_text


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
