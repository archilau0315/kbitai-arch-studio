"""画布成果节点：把项目已有成果挂成只读节点，打开即看原始文件。"""
from __future__ import annotations

import re
import uuid
from html import escape as html_escape

from . import board, overrides, projects
from .store import now_text

OUTPUT_LABEL = "成果节点"
KIND_LABEL = {"html": "网页", "pptx": "汇报文件", "md": "文字成果", "img": "图片"}


def _history_count(project_id: str, key: str, editable: bool) -> int:
    """文字成果才统计历史版本；读取失败按 0 处理，不影响列出成果。"""
    if not editable:
        return 0
    try:
        return len(overrides.list_history(project_id, key))
    except (ValueError, OSError):
        return 0


def list_outputs(project_id: str) -> dict:
    """列出当前项目已经存在的成果，只读摘要，不读文件正文。"""
    if not board._root(project_id).exists():
        raise ValueError("项目不存在")
    items = []
    for d in projects.deliverables(project_id):
        kind = str(d.get("kind") or "")
        label = KIND_LABEL.get(kind, "成果")
        editable = bool(d.get("editable"))
        overridden = bool(d.get("overridden"))
        tail = "已确认（用户）" if overridden else "只读，画布不修改原文件"
        items.append({
            "id": d.get("key", ""),
            "title": d.get("label", ""),
            "summary": f"{label} · {tail}",
            "category": label,
            "kind": kind,
            "url": d.get("url", ""),
            "editable": editable,
            "overridden": overridden,
            "history_count": _history_count(project_id, str(d.get("key") or ""), editable),
        })
    return {"items": items}


def add_output_card(project_id: str, key: str, x=None, y=None) -> dict:
    """同一份成果在画布上只保留一个只读节点，重复添加直接复用。"""
    key = str(key or "").strip()
    root = board._root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    item = next((i for i in list_outputs(project_id)["items"] if i["id"] == key), None)
    if not item:
        raise ValueError("成果不存在，请先在工作台生成后再试")
    with board._LOCK:
        cards = board._load(root)
        exist = next((c for c in cards if c.get("type") == "reference"
                      and c.get("ref_kind") == "output" and c.get("ref_id") == key), None)
        if exist:
            return board._result(cards, card=exist, existed=True)
        if x is None:
            x = 120
        if y is None:
            bottoms = [float(c.get("y", 0)) + 280 for c in cards]
            y = (max(bottoms) + 60) if cards else 120
        card = {
            "id": "bd" + uuid.uuid4().hex[:8],
            "type": "reference",
            "ref_kind": "output",
            "ref_id": key,
            "title": item["title"],
            "text": item["summary"],
            "url": item["url"],
            "file_kind": item["kind"],
            "editable": item["editable"],
            "label": OUTPUT_LABEL,
            "status": "done",
            "x": board._clamp(x), "y": board._clamp(y),
            "at": now_text(),
            "updated_at": now_text(),
        }
        cards.append(card)
        board._save(root, cards)
    return board._result(cards, card=card, existed=False)


def _inline(text: str) -> str:
    """极简行内标记：粗体与行内代码，先转义再加标签。"""
    out = html_escape(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)


def md_to_html(text: str) -> str:
    """只把文字成果里常见的标题、列表、引用与段落转成 HTML，够看够存档。"""
    blocks, items, quote = [], [], []

    def flush() -> None:
        if items:
            blocks.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()
        if quote:
            blocks.append("<blockquote>" + "<br />".join(_inline(q) for q in quote) + "</blockquote>")
            quote.clear()

    for raw in (text or "").replace("\r\n", "\n").split("\n"):
        line = raw.rstrip()
        stripped = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if not stripped:
            flush()
        elif heading:
            flush()
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
        elif bullet:
            items.append(bullet.group(1))
        elif stripped.startswith(">"):
            quote.append(stripped.lstrip("> ").strip())
        elif re.match(r"^-{3,}$", stripped):
            flush()
            blocks.append("<hr />")
        else:
            flush()
            blocks.append(f"<p>{_inline(stripped)}</p>")
    flush()
    return "\n".join(blocks)


def export_html(project_id: str, key: str, name: str = "") -> dict:
    """把当前版本或指定历史版本导出成自带样式的单文件 HTML。"""
    key = str(key or "").strip()
    if not board._root(project_id).exists():
        raise ValueError("项目不存在")
    if key not in overrides.SOURCES:
        raise ValueError("这个成果不支持导出")
    name = str(name or "").strip()
    if name:
        if not re.match(r"^[0-9a-zA-Z\-]+$", name):
            raise ValueError("版本号不正确")
        content = overrides.read_history(project_id, key, name)
        source = "history"
    else:
        item = overrides.get_item(project_id, key)
        content = str(item.get("content") or "")
        source = "user" if item.get("has_override") else "ai"
    if not str(content).strip():
        raise ValueError("成果内容为空，暂不能导出")
    title = overrides.SOURCES[key][0]
    body = md_to_html(content)
    doc = (
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\" />"
        f"<title>{html_escape(title)}</title><style>"
        "body{max-width:820px;margin:48px auto;padding:0 24px;font:16px/1.75 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;color:#23201c;background:#fbf9f6}"
        "h1,h2,h3{line-height:1.35;color:#1b1916}h1{font-size:28px}h2{font-size:22px;margin-top:32px}"
        "hr{border:0;border-top:1px solid #e2dbd2;margin:28px 0}"
        "blockquote{margin:18px 0;padding:10px 16px;border-left:3px solid #c9a786;background:#f6efe7;color:#5a5248}"
        "code{background:#f0eae2;padding:1px 5px;border-radius:4px;font-size:14px}"
        "li{margin:6px 0}footer{margin-top:40px;color:#8b8177;font-size:13px}"
        f"</style></head><body><h1>{html_escape(title)}</h1>{body}"
        f"<footer>导出时间 {now_text()} · 项目 {html_escape(project_id)}"
        + (f" · 历史版本 {html_escape(name)}" if name else "")
        + "</footer></body></html>"
    )
    suffix = f"-{name}" if name else ""
    return {"filename": f"{key}{suffix}.html", "title": title, "source": source, "html": doc}
