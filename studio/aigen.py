"""AI 生图（试用）：调用“生成图片”模型出图，存进项目并标 AI 建议（待确认）。

规则与其它 AI 功能一致：只给建议、不自动改动正式成果；用户确认后才变为“已确认（用户）”。
"""
from __future__ import annotations

import base64
import threading
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from . import gateway, models, projects
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
AIIMG_DIR_REL = "studio/ai_images"
AIIMG_JSON_REL = "studio/ai_images.json"
LABEL_PENDING = "AI 建议（待确认）"
LABEL_CONFIRMED = "已确认（用户）"
SIZES = ("1024x1024", "1536x1024", "1024x1536", "1344x768")
MAX_BYTES = 24 * 1024 * 1024
MAX_ITEMS = 40


def _root(project_id: str) -> Path:
    return projects.project_root(project_id)


def _load(root: Path) -> list[dict]:
    data = read_json(root / AIIMG_JSON_REL, None)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    return []


def _save(root: Path, items: list[dict]) -> None:
    write_json(root / AIIMG_JSON_REL, {"items": items, "updated_at": now_text()})


def _suffix(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:2] == b"\xff\xd8":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ".png"


def _download(url: str, timeout: float = 180) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "KbitAI-Studio/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("生成的图片太大，已停止保存")
    return data


def _public(item: dict) -> dict:
    out = dict(item)
    out["image_url"] = f"/files/{quote(str(out.get('project_id') or ''))}/{AIIMG_DIR_REL}/{quote(str(out.get('file') or ''))}"
    out.pop("project_id", None)
    return out


def list_images(project_id: str) -> list[dict]:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    with _LOCK:
        items = _load(root)
    for it in items:
        it.setdefault("project_id", project_id)
    return [_public(it) for it in items]


def _pick_model() -> dict:
    candidates = [m for m in models.secret_models_for_role("image") if m.get("enabled", True)]
    if not candidates:
        raise ValueError("尚未配置“生成图片”模型。请先到“模型设置”添加并测试连接。")
    candidates.sort(key=lambda m: (not m.get("is_default", False), m.get("name", "")))
    return candidates[0]


def generate(project_id: str, prompt: str, size: str = "1024x1024", note: str = "") -> dict:
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("请先写清楚要画什么（提示词不能为空）")
    size = size if size in SIZES else SIZES[0]
    cfg = _pick_model()
    out = gateway.generate_image(cfg, prompt[:1500], size=size, n=1)
    folder = root / AIIMG_DIR_REL
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    made = []
    with _LOCK:
        items = _load(root)
        for idx, row in enumerate(out["images"]):
            raw = b""
            if row.get("b64_json"):
                try:
                    raw = base64.b64decode(row["b64_json"])
                except Exception:
                    raw = b""
            elif row.get("url"):
                raw = _download(row["url"])
            if not raw:
                continue
            name = f"aiimg_{stamp}_{uuid.uuid4().hex[:5]}{_suffix(raw)}"
            (folder / name).write_bytes(raw)
            item = {
                "project_id": project_id,
                "id": "ai" + uuid.uuid4().hex[:8],
                "prompt": prompt[:1500],
                "note": (note or "").strip()[:300],
                "size": size,
                "file": name,
                "revised_prompt": row.get("revised_prompt", "")[:600],
                "model_name": out.get("model") or cfg.get("name", ""),
                "latency_ms": out.get("latency_ms", 0),
                "status": "pending",
                "label": LABEL_PENDING,
                "created_at": now_text(),
            }
            items.append(item)
            made.append(_public(item))
        _save(root, items[-MAX_ITEMS:])
    if not made:
        raise ValueError("模型返回了空图片，请换个提示词或稍后重试")
    return {"items": [_public(it) for it in _load(root)], "made": made}


def confirm_image(project_id: str, image_id: str) -> dict:
    root = _root(project_id)
    with _LOCK:
        items = _load(root)
        target = next((it for it in items if it.get("id") == image_id), None)
        if not target:
            raise ValueError("这张图不存在，可能已被删除")
        target["status"] = "confirmed"
        target["label"] = LABEL_CONFIRMED
        target["confirmed_at"] = now_text()
        target.setdefault("project_id", project_id)
        _save(root, items)
    return {"items": list_images(project_id)}


def delete_image(project_id: str, image_id: str) -> dict:
    root = _root(project_id)
    with _LOCK:
        items = _load(root)
        target = next((it for it in items if it.get("id") == image_id), None)
        keep = [it for it in items if it.get("id") != image_id]
        _save(root, keep)
    if target and target.get("file"):
        try:
            (root / AIIMG_DIR_REL / str(target["file"])).unlink(missing_ok=True)
        except Exception:
            pass
    return {"items": list_images(project_id)}
