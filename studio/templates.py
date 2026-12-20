"""图纸模板拆解与重排复用：AI 拆解参考图纸/展板的版式规则，确认后可用于重排项目图片。"""
from __future__ import annotations

import base64
import io
import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

from . import gateway, models, projects, vision
from .paths import SETTINGS_DIR
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
DRAFTS_FILE = SETTINGS_DIR / "template_drafts.json"
CONFIRMED_FILE = SETTINGS_DIR.parent / "custom_templates" / "templates.json"
LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"
ARCHETYPES = {
    "left-main": "左侧主图 + 右侧说明",
    "right-main": "右侧主图 + 左侧说明",
    "top-main": "上方主图 + 下方说明",
    "bottom-main": "下方主图 + 上方说明",
    "split-2col": "左右各半（主图与说明）",
}
HEADER_STYLES = {"band": "色带标题", "minimal": "简洁留白"}
DENSITIES = {"compact": "紧凑", "balanced": "均衡", "airy": "留白"}
DEFAULT_COLORS = {"bg": "#F6F2EA", "ink": "#1F2933", "accent": "#B45F3C", "panel": "#FFFFFF"}
LABEL_PRESET = "系统预置版式（可直接用）"
# 内置常用版式：不依赖模型识图，离线也能直接套用；只是排版样式，不是 AI 结论
PRESETS = [
    {
        "id": "preset-left", "name": "左图右文（常用展板）", "kind": "系统预置",
        "archetype": "left-main", "header_style": "band", "density": "balanced",
        "palette": {"bg": "#F6F2EA", "ink": "#1F2933", "accent": "#B45F3C", "panel": "#FFFFFF"},
        "rules": ["主图占左侧约三分之二", "右侧为说明栏，标题用强调色", "顶部色带放图名与副标题", "页脚注明模板与确认状态"],
        "reuse_notes": ["适合单张效果图或总平面图配文字说明", "说明要点可自行填写，不填则显示本模板规则"],
        "label": LABEL_PRESET, "builtin": True,
    },
    {
        "id": "preset-top", "name": "上图下文（图纸说明）", "kind": "系统预置",
        "archetype": "top-main", "header_style": "minimal", "density": "balanced",
        "palette": {"bg": "#F7F5F0", "ink": "#222A33", "accent": "#3F6B5B", "panel": "#FFFFFF"},
        "rules": ["主图横向铺在上方约六成高度", "下方为两栏说明区", "标题简洁留白、细线分隔", "页脚注明模板与确认状态"],
        "reuse_notes": ["适合总平面图、立面图配多条设计要点", "说明要点填写后会自动分两栏排版"],
        "label": LABEL_PRESET, "builtin": True,
    },
    {
        "id": "preset-split", "name": "左右各半（图文并重）", "kind": "系统预置",
        "archetype": "split-2col", "header_style": "minimal", "density": "airy",
        "palette": {"bg": "#FAF7F2", "ink": "#26221E", "accent": "#8A5A3B", "panel": "#FFFFFF"},
        "rules": ["左图右文各占一半", "标题与副标题置于顶部", "说明区留白充足、层次清晰", "页脚注明模板与确认状态"],
        "reuse_notes": ["适合分析图、剖立面图配简明说明", "说明要点建议控制在 6 条以内"],
        "label": LABEL_PRESET, "builtin": True,
    },
]


def _load(path: Path, key: str) -> list[dict]:
    data = read_json(path, None)
    if isinstance(data, dict) and isinstance(data.get(key), list):
        return data[key]
    return []


def _save(path: Path, key: str, items: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {key: items, "updated_at": now_text()})


def _lines(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x).strip(" -•\t") for x in v if str(x).strip(" -•\t")]
    return [s.strip(" -•\t0123456789.、") for s in str(v).splitlines() if s.strip(" -•\t0123456789.、")]


def _hex(v, fallback: str) -> str:
    s = str(v or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s.upper()
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return "#" + s.upper()
    return fallback


def _public_tpl(t: dict) -> dict:
    out = dict(t)
    pal = out.get("palette") if isinstance(out.get("palette"), dict) else {}
    out["palette"] = {k: _hex(pal.get(k), DEFAULT_COLORS[k]) for k in DEFAULT_COLORS}
    out["rules"] = out.get("rules") or []
    out["reuse_notes"] = out.get("reuse_notes") or []
    return out


def get_state() -> dict:
    with _LOCK:
        return {
            "drafts": [_public_tpl(t) for t in _load(DRAFTS_FILE, "drafts")],
            "confirmed": [_public_tpl(t) for t in _load(CONFIRMED_FILE, "templates")],
            "presets": [_public_tpl(t) for t in PRESETS],
            "archetypes": [{"key": k, "label": v} for k, v in ARCHETYPES.items()],
            "header_styles": [{"key": k, "label": v} for k, v in HEADER_STYLES.items()],
            "densities": [{"key": k, "label": v} for k, v in DENSITIES.items()],
        }


def _parse_tpl(raw: str) -> dict:
    text = (raw or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    data = None
    try:
        data = json.loads(text)
    except Exception:
        pass
    if data is None:
        i, j = text.find("{"), text.rfind("}")
        if i >= 0 and j > i:
            try:
                data = json.loads(text[i:j + 1])
            except Exception:
                data = None
    if not isinstance(data, dict):
        raise ValueError("AI 返回的内容不是可识别的模板拆解格式，请重试")
    pal = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    name = str(data.get("name") or "").strip()[:80] or "图纸版式模板"
    arch = str(data.get("archetype") or "left-main").strip()
    if arch not in ARCHETYPES:
        arch = "left-main"
    hs = str(data.get("header_style") or "band").strip()
    if hs not in HEADER_STYLES:
        hs = "band"
    den = str(data.get("density") or "balanced").strip()
    if den not in DENSITIES:
        den = "balanced"
    return {
        "name": name,
        "kind": str(data.get("kind") or "图纸版式").strip()[:30],
        "archetype": arch,
        "header_style": hs,
        "density": den,
        "palette": {k: _hex(pal.get(k), DEFAULT_COLORS[k]) for k in DEFAULT_COLORS},
        "rules": _lines(data.get("rules"))[:10],
        "reuse_notes": _lines(data.get("reuse_notes"))[:8],
    }


def analyze_template(data_url: str, filename: str = "", name: str = "") -> dict:
    jpeg_bytes, _ = vision._decode_image(data_url)
    candidates = models.secret_models_for_role("vision")
    if not candidates:
        raise ValueError("尚未配置“看图理解”模型。请先到“模型设置”添加并测试连接。")
    system = (
        "你是建筑图纸版式拆解助手。请把用户上传的图纸/展板/参考排版拆解为可复用的模板规则。只输出 JSON 对象，不要 Markdown 代码块或解释。\n"
        "字段：name（模板名）、kind（图纸版式/展板版式/汇报版式）、"
        "archetype（必须是 left-main/right-main/top-main/bottom-main/split-2col 之一，表示主图与说明区的位置）、"
        "palette（背景 bg、文字 ink、强调色 accent、卡片 panel 四个 #RRGGBB 颜色，按图片主色估算）、"
        "header_style（band 色带标题 或 minimal 简洁留白）、density（compact 紧凑 / balanced 均衡 / airy 留白）、"
        "rules（从图中总结的版式规则：分区比例、标题层级、对齐、图例/指标/标题栏位置等，字符串数组 4~8 条）、"
        "reuse_notes（如何复用到我们自己的图纸上，字符串数组 2~5 条）。\n"
        "要求：忠于图片、不编造信息；这只是 AI 建议的模板草案，需主创确认后才可作为模板复用。"
    )
    user_text = f"图片文件：{filename or 'reference.jpg'}"
    if (name or "").strip():
        user_text += f"\n希望模板名称：{name.strip()}"
    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
        ]},
    ]
    out = gateway.chat_with_fallback("vision", messages, candidates, max_tokens=2048)
    parsed = _parse_tpl(out.get("content") or "")
    if (name or "").strip():
        parsed["name"] = name.strip()[:80]
    draft = {
        "id": "tp" + uuid.uuid4().hex[:8],
        **parsed,
        "label": LABEL_PENDING,
        "edited": False,
        "model_name": out.get("model_name") or out.get("model") or "",
        "created_at": now_text(),
        "updated_at": now_text(),
    }
    with _LOCK:
        drafts = _load(DRAFTS_FILE, "drafts")
        drafts.append(draft)
        _save(DRAFTS_FILE, "drafts", drafts[-20:])
    return get_state()


def _merge_fields(target: dict, payload: dict) -> None:
    payload = dict(payload or {})
    if payload.get("name") is not None and str(payload.get("name")).strip():
        target["name"] = str(payload["name"]).strip()[:80]
    if payload.get("kind") is not None and str(payload.get("kind")).strip():
        target["kind"] = str(payload["kind"]).strip()[:30]
    if payload.get("archetype") in ARCHETYPES:
        target["archetype"] = payload["archetype"]
    if payload.get("header_style") in HEADER_STYLES:
        target["header_style"] = payload["header_style"]
    if payload.get("density") in DENSITIES:
        target["density"] = payload["density"]
    pal = payload.get("palette")
    if isinstance(pal, dict):
        base = target.get("palette") if isinstance(target.get("palette"), dict) else {}
        target["palette"] = {k: _hex(pal.get(k, base.get(k)), base.get(k, DEFAULT_COLORS[k])) for k in DEFAULT_COLORS}
    if payload.get("rules") is not None:
        target["rules"] = _lines(payload.get("rules"))[:10]
    if payload.get("reuse_notes") is not None:
        target["reuse_notes"] = _lines(payload.get("reuse_notes"))[:8]


def update_draft(template_id: str, payload: dict) -> dict:
    with _LOCK:
        drafts = _load(DRAFTS_FILE, "drafts")
        target = next((t for t in drafts if t.get("id") == template_id), None)
        if not target:
            raise ValueError("模板草案不存在，可能已经确认或删除")
        _merge_fields(target, payload)
        target["edited"] = True
        target["updated_at"] = now_text()
        _save(DRAFTS_FILE, "drafts", drafts)
    return get_state()


def discard_draft(template_id: str) -> dict:
    with _LOCK:
        drafts = [t for t in _load(DRAFTS_FILE, "drafts") if t.get("id") != template_id]
        _save(DRAFTS_FILE, "drafts", drafts)
    return get_state()


def confirm_draft(template_id: str, payload: dict | None = None) -> dict:
    with _LOCK:
        drafts = _load(DRAFTS_FILE, "drafts")
        target = next((t for t in drafts if t.get("id") == template_id), None)
        if not target:
            raise ValueError("模板草案不存在，可能已经确认或删除")
        merged = {**target}
        _merge_fields(merged, payload or {})
        if not str(merged.get("name") or "").strip():
            raise ValueError("模板名称不能为空")
        confirmed = _load(CONFIRMED_FILE, "templates")
        item = {
            "id": "tc" + uuid.uuid4().hex[:8],
            **{k: merged[k] for k in ("name", "kind", "archetype", "header_style", "density", "palette", "rules", "reuse_notes")},
            "label": LABEL_CONFIRMED,
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        confirmed.append(item)
        _save(CONFIRMED_FILE, "templates", confirmed)
        drafts = [t for t in drafts if t.get("id") != template_id]
        _save(DRAFTS_FILE, "drafts", drafts)
    return {"template": _public_tpl(item), **get_state()}


def delete_confirmed(template_id: str) -> dict:
    with _LOCK:
        confirmed = [t for t in _load(CONFIRMED_FILE, "templates") if t.get("id") != template_id]
        _save(CONFIRMED_FILE, "templates", confirmed)
    return get_state()


def update_confirmed(template_id: str, payload: dict) -> dict:
    """编辑已确认模板：仍保持“已确认（用户）”，修改立即生效。"""
    with _LOCK:
        confirmed = _load(CONFIRMED_FILE, "templates")
        target = next((t for t in confirmed if t.get("id") == template_id), None)
        if not target:
            raise ValueError("模板不存在，可能已经被删除")
        _merge_fields(target, payload or {})
        target["edited"] = True
        target["updated_at"] = now_text()
        _save(CONFIRMED_FILE, "templates", confirmed)
    return {"template": _public_tpl(target), **get_state()}


def list_visual_assets(project_id: str) -> list[dict]:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    out = []
    for ext in ("*.png", "*.jpg", "*.jpeg"):
        for p in root.rglob(ext):
            rel = p.relative_to(root).as_posix()
            if rel.startswith("studio/template_apps/") or rel.startswith("presentation/assets/"):
                continue
            try:
                if p.stat().st_size < 2000:
                    continue
            except OSError:
                continue
            rel_parts = rel.split("/")
            label = " / ".join(rel_parts[-3:]) if len(rel_parts) >= 3 else rel
            out.append({"rel": rel, "label": label, "url": f"/files/{quote(project_id)}/{quote(rel)}"})
            if len(out) >= 160:
                break
    out.sort(key=lambda x: x["rel"])
    return out


def _font(size: int, bold: bool = False):
    names = ["msyhbd.ttc" if bold else "msyh.ttc", "simhei.ttf", "simsun.ttc", "arial.ttf"]
    base = Path("C:/Windows/Fonts")
    for n in names:
        try:
            return ImageFont.truetype(str(base / n), size)
        except Exception:
            continue
    return ImageFont.load_default()


def _rgb(hexv: str) -> tuple[int, int, int]:
    h = _hex(hexv, "#000000").lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in str(text):
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=font) <= max_w:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines or [""]


def _fit_image(canvas: Image.Image, src_path: Path, box: tuple[int, int, int, int], radius: int = 14) -> None:
    x, y, w, h = box
    try:
        im = Image.open(src_path).convert("RGB")
    except Exception:
        return
    scale = min(w / im.width, h / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    try:
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    except Exception:
        im = im.resize((nw, nh))
    px, py = x + (w - nw) // 2, y + (h - nh) // 2
    mask = Image.new("L", (nw, nh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, nw - 1, nh - 1], radius=radius, fill=255)
    canvas.paste(im, (px, py), mask)


def _draw_rules(draw: ImageDraw.ImageDraw, rules: list[str], x: int, y: int, w: int, h: int,
                ink: tuple[int, int, int], accent: tuple[int, int, int], size: int, heading: str = "模板拆解要点") -> None:
    d = ImageDraw.Draw(draw._image) if not isinstance(draw, ImageDraw.ImageDraw) else draw
    f_head = _font(size + 4, True)
    f_body = _font(size)
    cy = y
    d.text((x, cy), heading, font=f_head, fill=accent)
    cy += size + 16
    for i, r in enumerate(rules[:8], 1):
        for ln in _wrap(d, f"{i}. {r}", f_body, w - 8):
            if cy + size + 4 > y + h:
                return
            d.text((x, cy), ln, font=f_body, fill=ink)
            cy += size + 7
        cy += 4


def _find_template(template_id: str) -> dict | None:
    with _LOCK:
        tpl = next((t for t in _load(CONFIRMED_FILE, "templates") if t.get("id") == template_id), None)
    if tpl:
        return tpl
    return next((t for t in PRESETS if t.get("id") == template_id), None)


def _append_app(root: Path, record: dict) -> list[dict]:
    apps_path = root / "studio" / "template_apps.json"
    with _LOCK:
        data = read_json(apps_path, None)
        items = data.get("items", []) if isinstance(data, dict) else []
        items.append(record)
        items = items[-30:]
        write_json(apps_path, {"items": items, "updated_at": now_text()})
    return items


def apply_template(project_id: str, template_id: str, source_rel: str, title: str = "",
                   subtitle: str = "", notes="") -> dict:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    tpl = _find_template(template_id)
    if not tpl:
        raise ValueError("请选择已确认的模板或系统预置版式")
    tpl = _public_tpl(tpl)
    assets = {a["rel"]: a for a in list_visual_assets(project_id)}
    if source_rel not in assets:
        raise ValueError("请选择项目里已有的图纸或效果图")
    src_path = root / source_rel
    pal = tpl["palette"]
    bg, ink, accent, panel = _rgb(pal["bg"]), _rgb(pal["ink"]), _rgb(pal["accent"]), _rgb(pal["panel"])
    W, H = 1600, 1130
    canvas = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(canvas)
    title = (title or "").strip()[:60] or tpl.get("name") or "图纸排版"
    subtitle = (subtitle or "").strip()[:100] or "模板重排 · AI 辅助排版建议（待主创确认）"
    margin = 44 if tpl["density"] != "compact" else 30
    f_title = _font(34, True)
    f_sub = _font(16)
    content_top = 150
    if tpl["header_style"] == "band":
        d.rectangle([0, 0, W, 118], fill=accent)
        d.text((margin, 24), title, font=f_title, fill=(255, 255, 255))
        d.text((margin, 74), subtitle, font=f_sub, fill=(255, 245, 235))
        d.text((W - margin - 210, 84), "AI 建议（待确认）", font=f_sub, fill=(255, 245, 235))
        content_top = 150
    else:
        d.text((margin, 32), title, font=f_title, fill=ink)
        d.text((margin, 80), subtitle, font=f_sub, fill=(110, 104, 96))
        d.line([(margin, 116), (W - margin, 116)], fill=accent, width=4)
        content_top = 138
    footer_y = H - 46
    d.line([(margin, footer_y - 14), (W - margin, footer_y - 14)], fill=(210, 202, 190), width=1)
    d.text((margin, footer_y), f"模板：{tpl.get('name', '')} · {ARCHETYPES.get(tpl['archetype'], '')}", font=_font(13), fill=(120, 112, 102))
    d.text((W - margin - 330, footer_y), "AI 辅助排版建议 · 由主创确认后生效", font=_font(13), fill=(120, 112, 102))

    gap = 28
    avail_top, avail_bottom = content_top, footer_y - 22
    avail_h = avail_bottom - avail_top
    img_box = (0, 0, 0, 0)
    rule_panel = (0, 0, 0, 0)
    arch = tpl["archetype"]
    if arch in ("left-main", "right-main", "split-2col"):
        ratio = 0.64 if arch == "left-main" else (0.36 if arch == "right-main" else 0.52)
        left_w = int((W - 2 * margin - gap) * ratio)
        if arch == "right-main":
            img_box = (margin + (W - 2 * margin - gap - left_w) + gap, avail_top, left_w if False else (W - 2 * margin - gap - left_w), avail_h)
            rule_panel = (margin, avail_top, left_w, avail_h)
        elif arch == "left-main":
            img_box = (margin, avail_top, left_w, avail_h)
            rule_panel = (margin + left_w + gap, avail_top, W - 2 * margin - left_w - gap, avail_h)
        else:
            img_box = (margin, avail_top, left_w, avail_h)
            rule_panel = (margin + left_w + gap, avail_top, W - 2 * margin - left_w - gap, avail_h)
    elif arch == "top-main":
        main_h = int(avail_h * 0.62)
        img_box = (margin, avail_top, W - 2 * margin, main_h)
        rule_panel = (margin, avail_top + main_h + gap, W - 2 * margin, avail_h - main_h - gap)
    else:
        panel_h = int(avail_h * 0.28)
        rule_panel = (margin, avail_top, W - 2 * margin, panel_h)
        img_box = (margin, avail_top + panel_h + gap, W - 2 * margin, avail_h - panel_h - gap)

    ix, iy, iw, ih = img_box
    d.rounded_rectangle([ix - 6, iy - 6, ix + iw + 6, iy + ih + 6], radius=18, fill=panel)
    _fit_image(canvas, src_path, img_box)
    rx, ry, rw, rh = rule_panel
    d.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=16, fill=panel)
    d = ImageDraw.Draw(canvas)
    inner_pad = 22 if rw > 420 else 16
    note_lines = _lines(notes)[:8]
    panel_rules = note_lines or tpl["rules"]
    panel_heading = "设计说明" if note_lines else "模板拆解要点"
    if arch in ("top-main", "bottom-main"):
        rules = panel_rules[:6]
        half = (len(rules) + 1) // 2
        col_w = (rw - inner_pad * 2 - 24) // 2
        _draw_rules(d, rules[:half], rx + inner_pad, ry + inner_pad, col_w, rh - inner_pad * 2, ink, accent, 15, panel_heading)
        if rules[half:]:
            second_heading = (panel_heading + "（续）") if note_lines else "复用提醒"
            _draw_rules(d, rules[half:], rx + inner_pad + col_w + 24, ry + inner_pad, col_w, rh - inner_pad * 2, ink, accent, 15, second_heading)
    else:
        _draw_rules(d, panel_rules, rx + inner_pad, ry + inner_pad, rw - inner_pad * 2, rh - inner_pad * 2 - 120, ink, accent, 15, panel_heading)
        if tpl["reuse_notes"] and not note_lines:
            d.text((rx + inner_pad, ry + rh - 112), "复用提醒", font=_font(15, True), fill=accent)
            yy = ry + rh - 86
            for note in tpl["reuse_notes"][:3]:
                for ln in _wrap(d, "· " + note, _font(13), rw - inner_pad * 2)[:2]:
                    if yy > ry + rh - 20:
                        break
                    d.text((rx + inner_pad, yy), ln, font=_font(13), fill=ink)
                    yy += 20

    out_dir = root / "studio" / "template_apps"
    out_dir.mkdir(parents=True, exist_ok=True)
    app_id = "ta" + uuid.uuid4().hex[:8]
    out_name = f"{app_id}.png"
    out_path = out_dir / out_name
    canvas.save(out_path, format="PNG")
    record = {
        "id": app_id, "template_id": template_id, "template_name": tpl.get("name", ""),
        "source_rel": source_rel, "title": title, "subtitle": subtitle,
        "notes": note_lines,
        "output_rel": f"studio/template_apps/{out_name}",
        "image_url": f"/files/{quote(project_id)}/studio/template_apps/{out_name}",
        "label": LABEL_PENDING, "status": "pending", "created_at": now_text(),
    }
    items = _append_app(root, record)
    return {"item": record, "items": items}


def apply_batch(project_id: str, template_id: str, source_rels, title: str = "", subtitle: str = "",
                notes="") -> dict:
    """一次选多张图片，按同一模板各生成一张排版图。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    rels: list[str] = []
    for r in (source_rels or []):
        s = str(r or "").strip()
        if s and s not in rels:
            rels.append(s)
    if len(rels) > 10:
        raise ValueError("一次最多重排 10 张图片，请分批进行")
    if not rels:
        raise ValueError("请至少选择一张要重排的图片")
    assets = {a["rel"]: a for a in list_visual_assets(project_id)}
    if any(r not in assets for r in rels):
        raise ValueError("有图片不在项目素材里，请刷新后重新选择")
    created, items = [], []
    for i, rel in enumerate(rels):
        t = title
        if t and len(rels) > 1:
            t = f"{t}（{i + 1}）"
        out = apply_template(project_id, template_id, rel, t, subtitle, notes)
        created.append(out["item"])
        items = out["items"]
    return {"created": created, "items": items}


def list_apps(project_id: str) -> list[dict]:
    root = projects.project_root(project_id)
    data = read_json(root / "studio" / "template_apps.json", None)
    return data.get("items", []) if isinstance(data, dict) else []


def confirm_app(project_id: str, app_id: str) -> dict:
    root = projects.project_root(project_id)
    apps_path = root / "studio" / "template_apps.json"
    with _LOCK:
        data = read_json(apps_path, None)
        items = data.get("items", []) if isinstance(data, dict) else []
        target = next((x for x in items if x.get("id") == app_id), None)
        if not target:
            raise ValueError("重排成果不存在，可能已经删除")
        target["status"] = "confirmed"
        target["label"] = LABEL_CONFIRMED
        target["confirmed_at"] = now_text()
        write_json(apps_path, {"items": items, "updated_at": now_text()})
    return {"item": target, "items": items}


def delete_app(project_id: str, app_id: str) -> dict:
    root = projects.project_root(project_id)
    apps_path = root / "studio" / "template_apps.json"
    with _LOCK:
        data = read_json(apps_path, None)
        items = data.get("items", []) if isinstance(data, dict) else []
        keep, target = [], None
        for x in items:
            if x.get("id") == app_id:
                target = x
            else:
                keep.append(x)
        if target:
            try:
                (root / target.get("output_rel", "")).unlink(missing_ok=True)
            except Exception:
                pass
        write_json(apps_path, {"items": keep, "updated_at": now_text()})
    return {"items": keep}
