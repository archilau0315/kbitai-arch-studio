"""知识库图片：本机保存参考图/条文截图，记录知识条目与图片的对应关系（不进 Git）。"""
from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime
from pathlib import Path

from .paths import SETTINGS_DIR
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
IMAGES_DIR = SETTINGS_DIR / "kb_images"
IMAGES_FILE = SETTINGS_DIR / "kb_images.json"
URL_PREFIX = "/kb-images/"


def _load() -> dict:
    data = read_json(IMAGES_FILE, None)
    items = data.get("items") if isinstance(data, dict) else {}
    return {"items": items if isinstance(items, dict) else {}}


def _save(data: dict) -> None:
    write_json(IMAGES_FILE, {"items": data["items"], "updated_at": now_text()})


def save_bytes(jpeg: bytes) -> str:
    if not jpeg:
        raise ValueError("图片是空的，请重新选择")
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    name = f"kb{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}.jpg"
    (IMAGES_DIR / name).write_bytes(jpeg)
    return name


def image_path(name: str) -> Path | None:
    n = Path(str(name or "")).name
    if not n or not re.fullmatch(r"kb[0-9A-Za-z_]+\.jpg", n):
        return None
    p = (IMAGES_DIR / n).resolve()
    if p.parent != IMAGES_DIR.resolve() or not p.exists():
        return None
    return p


def url_for(name: str) -> str:
    return f"{URL_PREFIX}{name}" if name else ""


def snapshot() -> dict:
    with _LOCK:
        return dict(_load()["items"])


def attach(entry_id: str, name: str, kind: str = "") -> None:
    """把图片挂到知识条目上；同一条目换图时清理旧文件。"""
    entry_id = str(entry_id or "").strip()
    name = Path(str(name or "")).name
    if not entry_id or not name:
        return
    with _LOCK:
        data = _load()
        old = data["items"].get(entry_id) or {}
        data["items"][entry_id] = {"file": name, "kind": str(kind or "")[:30], "updated_at": now_text()}
        _save(data)
    if old.get("file") and old.get("file") != name:
        try:
            (IMAGES_DIR / old["file"]).unlink(missing_ok=True)
        except Exception:
            pass


def detach(entry_id: str) -> None:
    entry_id = str(entry_id or "").strip()
    if not entry_id:
        return
    with _LOCK:
        data = _load()
        old = data["items"].pop(entry_id, None)
        if old is not None:
            _save(data)
    if isinstance(old, dict) and old.get("file"):
        try:
            (IMAGES_DIR / old["file"]).unlink(missing_ok=True)
        except Exception:
            pass


def discard_file(name: str) -> None:
    n = Path(str(name or "")).name
    if not n:
        return
    try:
        (IMAGES_DIR / n).unlink(missing_ok=True)
    except Exception:
        pass
