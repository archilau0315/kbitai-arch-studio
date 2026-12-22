"""圈选区域直接局部重绘：只重出圈住的那一块，拼回原图副本，挂成待确认卡片，原图不动。"""
from __future__ import annotations

import base64
import io
import uuid
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw

from . import aigen, board, board_region, board_zoom, gateway, models, projects
from .store import now_text

REDRAW_DIR = "studio/redraws"
MAX_BYTES = 12 * 1024 * 1024  # 单张原图上限，太大先截图
LABEL_AI = "局部重绘（待确认）"
LABEL_OFFLINE = "重绘标注（待确认）"


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _pick_image_model() -> dict:
    candidates = [m for m in models.secret_models_for_role("image") if m.get("enabled", True)]
    if not candidates:
        return {}
    candidates.sort(key=lambda m: (not m.get("is_default", False), m.get("name", "")))
    return candidates[0]


def _patch_from_model(cfg: dict, prompt: str, size: tuple[int, int]) -> Image.Image | None:
    """让生图模型只画这一块，尺寸按区域对齐；失败返回 None 交给离线兜底。"""
    out = gateway.generate_image(cfg, prompt[:1500], size="1024x1024", n=1)
    row = (out.get("images") or [{}])[0]
    raw = b""
    if row.get("b64_json"):
        try:
            raw = base64.b64decode(row["b64_json"])
        except Exception:  # noqa: BLE001
            raw = b""
    elif row.get("url"):
        raw = aigen._download(str(row["url"]))
    if not raw:
        return None
    return Image.open(io.BytesIO(raw)).convert("RGB").resize(size)


def _mark_region(img: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """没配生图模型时：原图不动，只把要重绘的范围框出来，交给用户确认。"""
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(img, "RGBA")
    width = max(3, round((x1 - x0) / 160))
    draw.rectangle([x0, y0, x1, y1], fill=(196, 74, 52, 40), outline=(196, 74, 52, 255), width=width)
    return img


def create_redraw(project_id: str, card_id: str, region, prompt: str = "") -> dict:
    """把圈住的一块重新生成，再拼回原图副本；成果文件与原图都不动。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    norm = board_region.norm_region(region)
    if not norm:
        raise ValueError("请先在图上圈出要重绘的区域")
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("请先写清楚这一块要怎么改，再重绘")
    cards = board.list_cards(project_id)
    src = next((c for c in cards if c.get("id") == card_id), None)
    if not src:
        raise ValueError("要重绘的卡片不存在，可能已被删除")
    if src.get("type") == "opinion" and src.get("region_of"):
        card_id = str(src["region_of"])
        src = next((c for c in cards if c.get("id") == card_id), src)
    rel = board_zoom.card_rel(project_id, src)
    if not rel:
        raise ValueError("这张卡片没有可重绘的图片")
    path = (root / rel).resolve()
    if root.resolve() not in path.parents or not path.exists():
        raise ValueError("原图文件找不到，可能已被移动或清理")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("原图超过 12MB，请先截图再圈选重绘")
    try:
        base = Image.open(path).convert("RGB")
    except Exception:  # noqa: BLE001
        raise ValueError("这张图不是位图，不能直接重绘；请在原图上圈选重绘")

    w, h = base.size
    box = (round(norm["x"] * w), round(norm["y"] * h),
           round((norm["x"] + norm["w"]) * w), round((norm["y"] + norm["h"]) * h))
    box = (max(0, box[0]), max(0, box[1]), min(w, max(box[0] + 8, box[2])), min(h, max(box[1] + 8, box[3])))
    bw, bh = max(1, box[2] - box[0]), max(1, box[3] - box[1])

    out_img, source, model_name = None, "offline", ""
    cfg = _pick_image_model()
    if cfg:
        phrase = board_region.region_phrase(norm).strip("（）")
        full = (f"只重绘这张图的这一块（{phrase}）：{prompt}。"
                f"要求：只改这一块，保持周围材质、灯光、透视与原图衔接自然，不要整幅重画，不要加文字与水印。")
        try:
            patch = _patch_from_model(cfg, full, (bw, bh))
            if patch is not None:
                out_img = base.copy()
                out_img.paste(patch, (box[0], box[1]))
                source, model_name = "ai", str(cfg.get("name") or "")
        except Exception:  # noqa: BLE001
            out_img = None
    if out_img is None:
        out_img = _mark_region(base.copy(), box)

    out_name = f"{card_id}-{uuid.uuid4().hex[:6]}.png"
    out_path = root / REDRAW_DIR / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(out_path, format="PNG")
    rel_out = f"{REDRAW_DIR}/{out_name}"
    base_title = str(src.get("title") or src.get("text") or "原图").strip() or "原图"
    note = (f"按这条要求重绘了《{base_title}》的这一块：{prompt[:80]}；原图与成果文件均未改动"
            if source == "ai" else
            f"暂未配置生成图片模型：只在《{base_title}》上标出要重绘的范围（{prompt[:60]}），原图未改动")
    card = {
        "type": "image",
        "image_url": f"/files/{quote(project_id)}/{quote(rel_out)}",
        "source_rel": rel_out,
        "source_title": base_title,
        "title": f"{base_title} · 局部重绘"[:60],
        "label": LABEL_AI if source == "ai" else LABEL_OFFLINE,
        "status": "pending",
        "pending": True,
        "x": round(_num(src.get("x"))),
        "y": round(_num(src.get("y")) + 760),
        "parent_id": card_id,
        "region": norm,
        "region_of": card_id,
        "redraw_rel": rel_out,
        "redraw_prompt": prompt[:600],
        "redraw_source": source,
        "redraw_model": model_name,
        "note": note,
        "at": now_text(),
    }
    data = board.add_custom_card(project_id, card)
    data["redraw"] = {"rel": rel_out, "source": source, "model": model_name}
    return data


def drop_file(project_id: str, rel: str) -> None:
    """重绘卡被删时清掉自己生成的临时图片，不碰原图。"""
    rel = str(rel or "").strip()
    if not rel.startswith(REDRAW_DIR + "/"):
        return
    root = projects.project_root(project_id)
    path = (root / rel).resolve()
    if root.resolve() in path.parents and path.exists():
        path.unlink()
