"""知识库：复用 V1 知识库数据，提供查询/增删改，以及导入资料 → AI 建议卡片 → 用户确认入库。"""
from __future__ import annotations

import base64
import json
import re
import sys
import threading
import uuid
from datetime import datetime
from pathlib import Path

from . import gateway, kbimages, kbfolders, models
from .paths import SETTINGS_DIR, SKILL_ROOT
from .store import now_text, read_json, write_json

_SCRIPTS = str(SKILL_ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

import common as v1_common  # noqa: E402
import kb as v1_kb  # noqa: E402

_LOCK = threading.RLock()
DRAFTS_FILE = SETTINGS_DIR / "kb_drafts.json"
LABEL_PENDING = "AI 建议（待确认）"
MAX_TEXT = 12000
MAX_DRAFTS = 30


def _norm_tags(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [s.strip() for s in re.split(r"[,，;；\n]+", str(value)) if s.strip()]


def _norm_lines(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [s.strip(" -•\t") for s in str(value).splitlines() if s.strip(" -•\t")]


def _public_entry(e: dict, snap: dict | None = None, imgs: dict | None = None) -> dict:
    if snap is None:
        snap = kbfolders.snapshot()
    if imgs is None:
        imgs = kbimages.snapshot()
    fid = snap["assignments"].get(e.get("id", ""), "")
    fmap = {f.get("id"): f for f in snap["folders"]}
    img = imgs.get(e.get("id", "")) or {}
    return {
        "id": e.get("id", ""),
        "category": e.get("category", ""),
        "category_label": v1_common.CATEGORY_LABELS.get(e.get("category", ""), e.get("category", "")),
        "title": e.get("title", ""),
        "summary": e.get("summary", ""),
        "tags": e.get("tags") or [],
        "content": e.get("content") or [],
        "source": e.get("source", ""),
        "source_type": e.get("source_type", ""),
        "status": e.get("status", ""),
        "confidence": e.get("confidence", ""),
        "updated_at": e.get("updated_at", ""),
        "folder_id": fid,
        "folder_name": (fmap.get(fid) or {}).get("name", ""),
        "image_url": kbimages.url_for(img.get("file", "")),
        "image_kind": img.get("kind", ""),
    }


def _load_drafts() -> list[dict]:
    data = read_json(DRAFTS_FILE, None)
    if isinstance(data, dict):
        items = data.get("drafts")
        if isinstance(items, list):
            return items
    return []


def _save_drafts(drafts: list[dict]) -> None:
    write_json(DRAFTS_FILE, {"drafts": drafts, "updated_at": now_text()})


def get_state(query: str = "", category: str = "") -> dict:
    query = (query or "").strip()
    category = (category or "").strip()
    snap = kbfolders.snapshot()
    imgs = kbimages.snapshot()
    assigns = snap["assignments"]
    with _LOCK:
        kb = v1_kb.load_kb()
        entries = kb.get("entries", [])
        if query or category:
            found = v1_kb.search_entries(kb, query=query, category=category, limit=200)
        else:
            found = entries
        counts = {k: 0 for k in v1_common.CATEGORY_LABELS}
        folder_counts: dict[str, int] = {}
        for e in entries:
            if e.get("category") in counts:
                counts[e["category"]] += 1
            fid = assigns.get(e.get("id", ""), "") or ""
            folder_counts[fid] = folder_counts.get(fid, 0) + 1
        drafts = _load_drafts()
    folders = [
        {**f, "parent_id": f.get("parent_id") or "", "count": folder_counts.get(f.get("id"), 0)}
        for f in snap["folders"]
    ]
    return {
        "total": len(entries),
        "categories": [
            {"key": k, "label": label, "count": counts.get(k, 0)}
            for k, label in v1_common.CATEGORY_LABELS.items()
        ],
        "entries": [_public_entry(e, snap, imgs) for e in found],
        "shown": len(found),
        "drafts": drafts,
        "query": query,
        "category": category,
        "folders": folders,
        "ungrouped": folder_counts.get("", 0),
    }


def add_entry(payload: dict) -> dict:
    payload = dict(payload or {})
    fid = str(payload.get("folder_id") or "").strip()
    if fid and not kbfolders.folder_id_valid(fid):
        raise ValueError("所选文件夹不存在，请刷新后重试")
    with _LOCK:
        kb = v1_kb.load_kb()
        p = {
            "category": str(payload.get("category") or "").strip(),
            "title": str(payload.get("title") or "").strip(),
            "summary": str(payload.get("summary") or "").strip(),
            "tags": _norm_tags(payload.get("tags")),
            "content": _norm_lines(payload.get("content")),
            "source": str(payload.get("source") or "主创补充").strip() or "主创补充",
            "source_type": str(payload.get("source_type") or "设计知识").strip() or "设计知识",
            "status": "reference",
            "confidence": str(payload.get("confidence") or "medium"),
        }
        entry = v1_kb.add_entry(kb, p)
        v1_kb.save_kb(kb)
    if fid:
        kbfolders.set_entry_folder(entry.get("id", ""), fid)
    return {"entry": _public_entry(entry), **get_state()}


def update_entry(entry_id: str, payload: dict) -> dict:
    payload = dict(payload or {})
    with _LOCK:
        kb = v1_kb.load_kb()
        p = {}
        for key in ("category", "title", "summary", "source", "source_type"):
            if payload.get(key) is not None:
                p[key] = str(payload.get(key)).strip()
        if payload.get("tags") is not None:
            p["tags"] = _norm_tags(payload.get("tags"))
        if payload.get("content") is not None:
            p["content"] = _norm_lines(payload.get("content"))
        entry = v1_kb.update_entry(kb, entry_id, p)
        v1_kb.save_kb(kb)
    if payload.get("folder_id") is not None:
        kbfolders.set_entry_folder(entry.get("id", entry_id), str(payload.get("folder_id") or "").strip())
    return {"entry": _public_entry(entry), **get_state()}


def delete_entry(entry_id: str) -> dict:
    with _LOCK:
        kb = v1_kb.load_kb()
        removed = v1_kb.delete_entry(kb, entry_id)
        v1_kb.save_kb(kb)
    kbfolders.remove_entry_assign(removed.get("id", entry_id))
    kbimages.detach(removed.get("id", entry_id))
    return {"removed": removed.get("id", entry_id), **get_state()}


def parse_file(filename: str, data_url: str) -> dict:
    """解析上传的资料文件为纯文本：支持 .docx / .pdf / .md / .txt。"""
    import io

    name = Path(str(filename or "")).name
    suffix = Path(name).suffix.lower()
    data = (data_url or "").strip()
    if "," not in data:
        raise ValueError("文件读取失败，请重新选择文件")
    try:
        raw = base64.b64decode(data.split(",", 1)[1])
    except Exception as exc:  # noqa: BLE001
        raise ValueError("文件读取失败，请重新选择文件") from exc
    if not raw:
        raise ValueError("文件内容为空")
    if len(raw) > 10 * 1024 * 1024:
        raise ValueError("文件太大了，请上传 10MB 以内的资料")
    if suffix == ".docx":
        try:
            from docx import Document  # type: ignore

            doc = Document(io.BytesIO(raw))
        except Exception as exc:  # noqa: BLE001
            raise ValueError("无法读取这个 Word 文件，请确认是 .docx 格式（不是旧版 .doc）") from exc
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        text = "\n".join(parts)
    elif suffix in (".md", ".markdown", ".txt"):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw.decode("gb18030")
            except UnicodeDecodeError as exc:
                raise ValueError("文本文件编码无法识别，请另存为 UTF-8 后再试") from exc
    elif suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except Exception as exc:  # noqa: BLE001
            raise ValueError("本机缺少 PDF 解析组件，请先运行 pip install pypdf，或把 PDF 另存为 .docx 后再导入") from exc
        try:
            reader = PdfReader(io.BytesIO(raw))
            pages = []
            for page in reader.pages[:40]:
                pages.append((page.extract_text() or "").strip())
            text = "\n".join(p for p in pages if p)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("无法读取这个 PDF，可能是扫描件；请改用“上传图片生成知识草稿”") from exc
        if len(text) < 20:
            raise ValueError("这个 PDF 里可读文字太少（可能是扫描件）；请改用“上传图片生成知识草稿”")
    else:
        raise ValueError("暂不支持这种文件格式，请使用 .md / .txt / .docx")
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    if len(text) < 20:
        raise ValueError("资料里可读文字太少（至少 20 字），请换一份内容更完整的文件")
    return {"filename": name, "text": text[:MAX_TEXT], "chars": len(text), "truncated": len(text) > MAX_TEXT}


def _extract_cards(raw: str) -> list[dict]:
    text = (raw or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    data = None
    try:
        data = json.loads(text)
    except Exception:
        pass
    if data is None:
        for open_ch, close_ch in (("[", "]"), ("{", "}")):
            i, j = text.find(open_ch), text.rfind(close_ch)
            if i >= 0 and j > i:
                try:
                    data = json.loads(text[i:j + 1])
                    break
                except Exception:
                    continue
    if isinstance(data, dict):
        data = data.get("cards") or data.get("entries") or data.get("items") or []
    if not isinstance(data, list):
        raise ValueError("AI 返回的内容不是可识别的知识卡片格式，请重试或换一个模型")
    out = []
    label_to_key = {v: k for k, v in v1_common.CATEGORY_LABELS.items()}
    for item in data[:5]:
        if not isinstance(item, dict):
            continue
        cat = str(item.get("category") or "").strip()
        cat = label_to_key.get(cat, cat)
        if cat not in v1_common.CATEGORY_LABELS:
            cat = "lesson"
        title = str(item.get("title") or "").strip()[:120]
        summary = str(item.get("summary") or "").strip()[:1000]
        if not title or not summary:
            continue
        out.append({
            "category": cat,
            "title": title,
            "summary": summary,
            "tags": _norm_tags(item.get("tags"))[:10],
            "content": _norm_lines(item.get("content"))[:12],
            "applicability": str(item.get("applicability") or "方案设计参考")[:80],
            "confidence": str(item.get("confidence") or "medium")[:20],
        })
    if not out:
        raise ValueError("AI 没有整理出有效的知识卡片，请补充资料文字后重试")
    return out


def extract_drafts(text: str, source_name: str = "", folder_id: str = "") -> dict:
    text = (text or "").strip()
    if len(text) < 20:
        raise ValueError("请先提供至少 20 字的资料内容（可粘贴文字或选择 .md / .txt 文件）")
    if len(text) > MAX_TEXT:
        raise ValueError(f"资料单次请控制在 {MAX_TEXT} 字以内，可分段整理")
    source_name = (source_name or "").strip() or "导入资料"
    fid = kbfolders.folder_id_valid(folder_id)
    candidates = models.secret_models_for_role("text")
    if not candidates:
        raise ValueError("尚未配置文本模型，请先到“模型设置”添加并测试连接")
    system = (
        "你是建筑知识库整理助手。请把用户提供的资料拆成 1~5 张可复用的知识卡片，只输出 JSON 数组，不要输出 Markdown 代码块或解释文字。\n"
        "每张卡片字段：category、title、summary、tags（字符串数组）、content（字符串数组，2~6 条要点）、applicability、confidence。\n"
        "category 必须是以下英文键之一：regulation（规范标准）、principle（设计原理）、typology（类型策略）、"
        "case（案例参考）、material（材料构造）、climate（气候地域）、presentation（表达汇报）、lesson（经验复盘）。\n"
        "要求：忠于资料、不编造数字；资料没写清楚的写“待核实”；这些只是给用户的 AI 建议，最终由用户确认后才入库。"
    )
    out = gateway.chat_with_fallback(
        "text",
        [{"role": "system", "content": system},
         {"role": "user", "content": f"资料名称：{source_name}\n资料内容：\n{text}"}],
        candidates, max_tokens=4096,
    )
    cards = _extract_cards(out.get("content") or "")
    with _LOCK:
        drafts = _load_drafts()
        if len(drafts) + len(cards) > MAX_DRAFTS:
            raise ValueError("待确认草稿太多，请先处理已有草稿再导入")
        stamp = now_text()
        model_name = out.get("model_name") or out.get("model") or ""
        for c in cards:
            drafts.append({
                "id": "d" + uuid.uuid4().hex[:8],
                "category": c["category"],
                "title": c["title"],
                "summary": c["summary"],
                "tags": c["tags"],
                "content": c["content"],
                "source": source_name,
                "source_type": "导入资料",
                "folder_id": fid,
                "applicability": c["applicability"],
                "confidence": c["confidence"],
                "label": LABEL_PENDING,
                "edited": False,
                "model_name": model_name,
                "created_at": stamp,
                "updated_at": stamp,
            })
        _save_drafts(drafts)
    return get_state()


def extract_draft_from_image(image_data: str, filename: str = "", kind: str = "参考图",
                             notes: str = "", folder_id: str = "") -> dict:
    """上传图片（参考图/意向图/规范条文截图），由看图模型整理成“AI 建议（待确认）”知识草稿。"""
    from . import vision

    kind = (kind or "参考图").strip()
    if kind not in ("参考图", "意向图", "规范条文截图"):
        kind = "参考图"
    jpeg_bytes, _ = vision._decode_image(image_data)
    candidates = models.secret_models_for_role("vision")
    if not candidates:
        raise ValueError("尚未配置“看图理解”模型。请先到“模型设置”添加并测试连接。")
    fid = kbfolders.folder_id_valid(folder_id)
    safe_name = Path(str(filename or "资料图.jpg")).name[:80]
    system = (
        "你是建筑知识库整理助手。用户上传了一张图片（可能是参考图、意向图或规范条文截图），"
        "请提炼成 1~2 张可复用的知识卡片，只输出 JSON 数组，不要 Markdown 代码块或解释文字。\n"
        "每张卡片字段：category、title、summary、tags（字符串数组）、content（字符串数组，2~6 条要点）、applicability、confidence。\n"
        "category 必须是以下英文键之一：regulation（规范标准）、principle（设计原理）、typology（类型策略）、"
        "case（案例参考）、material（材料构造）、climate（气候地域）、presentation（表达汇报）、lesson（经验复盘）。\n"
        "要求：只写图片里看得到的内容，不编造数字或条文；看不清的写“待核实”。"
        "如果图片是规范/条文截图：逐条转写看到的条文要点，但数字与条件必须提示“请与规范原文核对，正式条款以规范原文为准”，confidence 填 low。"
        "这些只是给用户的 AI 建议，最终由用户确认后才入库。"
    )
    user_text = f"图片类型：{kind}\n文件名：{safe_name}"
    if (notes or "").strip():
        user_text += f"\n补充说明：{notes.strip()[:300]}"
    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
        ]},
    ]
    out = gateway.chat_with_fallback("vision", messages, candidates, max_tokens=4096)
    cards = _extract_cards(out.get("content") or "")
    if kind == "规范条文截图":
        for c in cards:
            tip = "（提示：条文截图由 AI 初读，数字与条件请与规范原文核对，正式条款以原文为准）"
            if "核对" not in c["summary"]:
                c["summary"] = (c["summary"] + tip)[:1000]
            c["confidence"] = "low"
    with _LOCK:
        drafts = _load_drafts()
        if len(drafts) + len(cards) > MAX_DRAFTS:
            raise ValueError("待确认草稿太多，请先处理已有草稿再导入")
        image_file = kbimages.save_bytes(jpeg_bytes)
        stamp = now_text()
        model_name = out.get("model_name") or out.get("model") or ""
        source_name = f"图片：{safe_name}"[:120]
        for c in cards:
            drafts.append({
                "id": "d" + uuid.uuid4().hex[:8],
                "category": c["category"],
                "title": c["title"],
                "summary": c["summary"],
                "tags": c["tags"],
                "content": c["content"],
                "source": source_name,
                "source_type": "上传图片",
                "folder_id": fid,
                "image_file": image_file,
                "image_url": kbimages.url_for(image_file),
                "image_kind": kind,
                "image_name": safe_name,
                "applicability": c["applicability"],
                "confidence": c["confidence"],
                "label": LABEL_PENDING,
                "edited": False,
                "model_name": model_name,
                "created_at": stamp,
                "updated_at": stamp,
            })
        _save_drafts(drafts)
    return get_state()


def update_draft(draft_id: str, payload: dict) -> dict:
    payload = dict(payload or {})
    with _LOCK:
        drafts = _load_drafts()
        target = next((d for d in drafts if d.get("id") == draft_id), None)
        if not target:
            raise ValueError("知识草稿不存在，可能已经被确认或删除")
        if payload.get("category") and payload["category"] in v1_common.CATEGORY_LABELS:
            target["category"] = payload["category"]
        if payload.get("title") is not None:
            title = str(payload.get("title")).strip()
            if title:
                target["title"] = title[:120]
        if payload.get("summary") is not None:
            summary = str(payload.get("summary")).strip()
            if summary:
                target["summary"] = summary[:1000]
        if payload.get("tags") is not None:
            target["tags"] = _norm_tags(payload.get("tags"))[:10]
        if payload.get("content") is not None:
            target["content"] = _norm_lines(payload.get("content"))[:12]
        if payload.get("source") is not None:
            target["source"] = str(payload.get("source")).strip()[:120] or target.get("source", "")
        if payload.get("folder_id") is not None:
            fid = str(payload.get("folder_id") or "").strip()
            if fid and not kbfolders.folder_id_valid(fid):
                raise ValueError("所选文件夹不存在，请刷新后重试")
            target["folder_id"] = fid
        target["edited"] = True
        target["updated_at"] = now_text()
        _save_drafts(drafts)
    return get_state()


def discard_draft(draft_id: str) -> dict:
    with _LOCK:
        drafts = _load_drafts()
        target = next((d for d in drafts if d.get("id") == draft_id), None)
        drafts = [d for d in drafts if d.get("id") != draft_id]
        _save_drafts(drafts)
    if target and target.get("image_file"):
        kbimages.discard_file(target["image_file"])
    return get_state()


def confirm_draft(draft_id: str, payload: dict | None = None,
                  source_type: str = "导入资料（经用户确认）") -> dict:
    payload = dict(payload or {})
    with _LOCK:
        drafts = _load_drafts()
        target = next((d for d in drafts if d.get("id") == draft_id), None)
        if not target:
            raise ValueError("知识草稿不存在，可能已经被确认或删除")
        merged = {**target, **{k: v for k, v in payload.items() if v is not None}}
        if merged.get("category") not in v1_common.CATEGORY_LABELS:
            raise ValueError("请先选择正确的知识类别")
        if not str(merged.get("title") or "").strip() or not str(merged.get("summary") or "").strip():
            raise ValueError("标题和摘要不能为空")
        kb = v1_kb.load_kb()
        entry = v1_kb.add_entry(kb, {
            "category": merged["category"],
            "title": str(merged["title"]).strip()[:120],
            "summary": str(merged["summary"]).strip()[:1000],
            "tags": _norm_tags(merged.get("tags")),
            "content": _norm_lines(merged.get("content")),
            "source": str(merged.get("source") or "导入资料")[:120],
            "source_type": source_type,
            "applicability": merged.get("applicability") or "方案设计参考",
            "confidence": merged.get("confidence") or "medium",
            "status": "reference",
        })
        v1_kb.save_kb(kb)
        fid = kbfolders.folder_id_valid(merged.get("folder_id"))
        if fid:
            kbfolders.set_entry_folder(entry.get("id", ""), fid)
        if merged.get("image_file"):
            kbimages.attach(entry.get("id", ""), str(merged.get("image_file") or ""), str(merged.get("image_kind") or ""))
        drafts = [d for d in drafts if d.get("id") != draft_id]
        _save_drafts(drafts)
    return {"entry": _public_entry(entry), **get_state()}
