"""侧栏 Logo 自定义：把用户上传的图片存到本机 settings/brand，换机重装才需重设。"""
from __future__ import annotations

import base64
import binascii
import re
from pathlib import Path

from .paths import SETTINGS_DIR

BRAND_DIR = SETTINGS_DIR / "brand"
MAX_BYTES = 512 * 1024
TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
_DATA_URL = re.compile(r"^data:image/(png|jpe?g|webp);base64,", re.I)


def logo_path() -> Path | None:
    for ext in TYPES:
        path = BRAND_DIR / ("logo." + ext)
        if path.exists() and path.stat().st_size:
            return path
    return None


def get_state() -> dict:
    path = logo_path()
    if not path:
        return {"has_logo": False, "logo_url": ""}
    return {"has_logo": True, "logo_url": "/brand/logo?v=" + str(int(path.stat().st_mtime))}


def save_logo(data_url: str) -> dict:
    raw = str(data_url or "").strip()
    matched = _DATA_URL.match(raw)
    if not matched:
        raise ValueError("请上传 PNG、JPG 或 WebP 图片")
    ext = matched.group(1).lower()
    if ext == "jpeg":
        ext = "jpg"
    try:
        blob = base64.b64decode(raw[matched.end():], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("图片数据不完整，请重新上传") from None
    if not blob:
        raise ValueError("图片内容为空，请重新上传")
    if len(blob) > MAX_BYTES:
        raise ValueError("图片请控制在 512KB 以内")
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    _clear()
    (BRAND_DIR / ("logo." + ext)).write_bytes(blob)
    return get_state()


def reset_logo() -> dict:
    _clear()
    return get_state()


def mime_of(path: Path) -> str:
    return TYPES.get(path.suffix.lstrip(".").lower(), "application/octet-stream")


def _clear():
    if not BRAND_DIR.exists():
        return
    for old in BRAND_DIR.glob("logo.*"):
        old.unlink(missing_ok=True)
