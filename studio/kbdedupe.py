"""导入去重：同一份资料重复导入时不再生成卡片，避免知识库里堆一堆意思一样的条目。"""
from __future__ import annotations

import hashlib
import re

from .paths import SETTINGS_DIR
from .store import now_text, read_json, write_json

IMPORT_LOG = SETTINGS_DIR / "kb_imports.json"
MAX_ITEMS = 200


def text_hash(text: str) -> str:
    """去掉空白与标点后再算哈希，换行、空格不同也认作同一份资料。"""
    clean = re.sub(r"[\s\u3000\W_]+", "", text or "").lower()
    return hashlib.md5(clean.encode("utf-8")).hexdigest()


def find(hash_value: str) -> dict | None:
    data = read_json(IMPORT_LOG, {"items": []}) or {}
    for item in data.get("items", []):
        if item.get("hash") == hash_value:
            return item
    return None


def mark(hash_value: str, source_name: str, cards: int) -> None:
    data = read_json(IMPORT_LOG, {"items": []}) or {}
    items = [i for i in data.get("items", []) if i.get("hash") != hash_value]
    items.append({"hash": hash_value, "source": source_name, "cards": cards, "at": now_text()})
    write_json(IMPORT_LOG, {"items": items[-MAX_ITEMS:]})


def message(item: dict) -> str:
    return (f"同一份资料已经导入过（{item.get('cards')} 张卡片，{item.get('at')}），本次不重复入库；"
            "如需重新整理，请先删除原有卡片或改动资料内容")


def forget(hash_value: str) -> int:
    """忘记某一份资料的重复记录（自检与“重新整理”场景使用）。"""
    data = read_json(IMPORT_LOG, {"items": []}) or {}
    items = data.get("items", [])
    left = [i for i in items if i.get("hash") != hash_value]
    removed = len(items) - len(left)
    if removed:
        write_json(IMPORT_LOG, {"items": left})
    return removed
