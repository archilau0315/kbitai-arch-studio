"""圈选区域局部处理：把图上选中的一块裁出来单独成图（SVG 内嵌原图），挂成待确认卡片。"""
from __future__ import annotations

import base64
import re
import uuid
from pathlib import Path
from urllib.parse import quote, unquote

from . import board, board_region, projects
from .store import now_text

ZOOM_DIR = "studio/zooms"
MAX_BYTES = 8 * 1024 * 1024  # 单张原图上限，超过就请用户先截图
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _image_size(data: bytes) -> tuple[str, int, int]:
    """只解析尺寸，不引入图像库：PNG 读 IHDR，JPG 扫 SOF 段，SVG 读 viewBox。"""
    head = data[:600].decode("utf-8", "ignore")
    if "<svg" in head:
        m = re.search(r'viewBox="([^"]+)"', head)
        parts = m.group(1).replace(",", " ").split() if m else []
        if len(parts) == 4:
            return "svg", max(1, int(float(parts[2]))), max(1, int(float(parts[3])))
        raise ValueError("这张放大图读不出尺寸，无法继续放大")
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24 and data[12:16] == b"IHDR":
        return "png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = int.from_bytes(data[i + 2:i + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return "jpeg", int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
            i += 2 + seg
    raise ValueError("这张图的格式暂不支持自动裁切（目前支持 PNG、JPG），可先截图再上传")


def card_rel(project_id: str, card: dict) -> str:
    """取卡片对应图片在项目内的相对路径，供裁切、重绘等能力复用。"""
    rel = str(card.get("source_rel") or "").strip()
    if rel:
        return rel
    url = str(card.get("image_url") or "")
    for prefix in (f"/files/{project_id}/", f"/files/{quote(project_id)}/"):
        if url.startswith(prefix):
            return unquote(url[len(prefix):])
    return ""


def _zoom_svg(rel: str, data: bytes, region: dict) -> tuple[str, int, int]:
    kind, w, h = _image_size(data)
    suffix = Path(rel).suffix.lower()
    if not w or not h:
        raise ValueError("读不出这张图的尺寸，无法裁切")
    mime = MIME.get(suffix) or ("image/png" if kind == "png" else "image/jpeg")
    b64 = base64.b64encode(data).decode("ascii")
    x0, y0 = region["x"] * w, region["y"] * h
    cw, ch = max(1, round(region["w"] * w)), max(1, round(region["h"] * h))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{cw}" height="{ch}" viewBox="{x0:.2f} {y0:.2f} {cw} {ch}">'
        f'<title>局部放大</title>'
        f'<image x="0" y="0" width="{w}" height="{h}" preserveAspectRatio="none" '
        f'href="data:{mime};base64,{b64}" xlink:href="data:{mime};base64,{b64}"/></svg>'
    )
    return svg, cw, ch


def create_zoom(project_id: str, card_id: str, region, title: str = "") -> dict:
    """把某张图卡上圈出的一块裁成独立 SVG，挂成待确认的“局部放大”卡。"""
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    norm = board_region.norm_region(region)  # 复用画布的区域校验（越界、过小都会拒绝）
    if not norm:
        raise ValueError("请先在图上圈出一块区域")
    cards = board.list_cards(project_id)
    src = next((c for c in cards if c.get("id") == card_id), None)
    if not src:
        raise ValueError("要放大的图片卡不存在，可能已被删除")
    rel = card_rel(project_id, src)
    if not rel:
        raise ValueError("这张卡片没有可裁切的图片")
    path = (root / rel).resolve()
    if root.resolve() not in path.parents or not path.exists():
        raise ValueError("原图文件找不到，可能已被移动或清理")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("原图超过 8MB，请先截图再圈选局部")
    svg, cw, ch = _zoom_svg(rel, path.read_bytes(), norm)

    out_name = f"{card_id}-{uuid.uuid4().hex[:6]}.svg"
    out_path = root / ZOOM_DIR / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    rel_out = f"{ZOOM_DIR}/{out_name}"
    base_title = str(src.get("title") or src.get("text") or "原图").strip() or "原图"
    card = {
        "type": "image",
        "image_url": f"/files/{quote(project_id)}/{quote(rel_out)}",
        "source_rel": rel_out,
        "source_title": base_title,
        "title": (str(title or "").strip() or f"{base_title} · 局部放大")[:60],
        "label": "局部放大（待确认）",
        "status": "pending",
        "pending": True,
        "x": round(_num(src.get("x")) + _num(src.get("w") or 420) + 40),
        "y": round(_num(src.get("y"))),
        "parent_id": card_id,
        "region": norm,
        "region_of": card_id,
        "zoom_rel": rel_out,
        "note": f"从《{base_title}》圈出的区域生成，原图未改动",
        "at": now_text(),
    }
    data = board.add_custom_card(project_id, card)
    data["zoom"] = {"rel": rel_out, "width": cw, "height": ch}
    return data


def drop_file(project_id: str, rel: str) -> None:
    """放大卡被删时清掉自己生成的临时 SVG，不碰任何原图。"""
    rel = str(rel or "").strip()
    if not rel.startswith(ZOOM_DIR + "/"):
        return
    root = projects.project_root(project_id)
    path = (root / rel).resolve()
    if root.resolve() in path.parents and path.exists():
        path.unlink()
