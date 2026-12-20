"""模型来源管理：本机加密保存 Key，前端只看到掩码。"""
from __future__ import annotations

import threading
import uuid
from typing import Any

from . import crypto, gateway
from .paths import MODEL_KINDS, MODELS_FILE
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()


def _load_raw() -> dict:
    data = read_json(MODELS_FILE, None)
    if not isinstance(data, dict):
        data = {"models": [], "updated_at": now_text()}
    data.setdefault("models", [])
    return data


def _save_raw(data: dict) -> None:
    data["updated_at"] = now_text()
    write_json(MODELS_FILE, data)


def _mask_hint(key: str) -> str:
    if not key:
        return ""
    return "••••" + key[-4:] if len(key) >= 8 else "••••"


def _public(cfg: dict) -> dict:
    key = ""
    if cfg.get("api_key_enc"):
        try:
            key = crypto.unprotect_text(cfg["api_key_enc"])
        except Exception:
            key = ""
    return {
        "id": cfg.get("id"),
        "name": cfg.get("name", ""),
        "kind": cfg.get("kind", "text"),
        "kind_label": MODEL_KINDS.get(cfg.get("kind", "text"), cfg.get("kind", "")),
        "base_url": cfg.get("base_url", ""),
        "model": cfg.get("model", ""),
        "enabled": bool(cfg.get("enabled", True)),
        "is_default": bool(cfg.get("is_default", False)),
        "has_key": bool(cfg.get("api_key_enc")),
        "key_hint": _mask_hint(key),
        "timeout": int(cfg.get("timeout") or 60),
        "created_at": cfg.get("created_at", ""),
    }


def list_models() -> list[dict]:
    with _LOCK:
        return [_public(m) for m in _load_raw()["models"]]


def add_model(payload: dict) -> dict:
    """新增模型来源；同一个用途的第一个来源自动设为默认。"""
    name = str(payload.get("name") or "").strip()
    base_url = str(payload.get("base_url") or "").strip()
    model = str(payload.get("model") or "").strip()
    kind = str(payload.get("kind") or "text").strip()
    api_key = str(payload.get("api_key") or "").strip()
    if not name or not base_url or not model:
        raise ValueError("名称、接口地址和模型名都必须填写")
    if kind not in MODEL_KINDS:
        raise ValueError("不支持的模型类型")
    timeout = int(payload.get("timeout") or 60)
    with _LOCK:
        data = _load_raw()
        if any(m.get("name") == name for m in data["models"]):
            raise ValueError("已有同名模型来源，请换个名称")
        cfg = {
            "id": "m" + uuid.uuid4().hex[:8],
            "name": name,
            "kind": kind,
            "base_url": base_url,
            "model": model,
            "api_key_enc": crypto.protect_text(api_key) if api_key else "",
            "enabled": bool(payload.get("enabled", True)),
            "is_default": False,
            "timeout": max(5, min(timeout, 600)),
            "created_at": now_text(),
        }
        same_kind = [m for m in data["models"] if m.get("kind") == kind]
        if not same_kind or payload.get("is_default"):
            for m in data["models"]:
                if m.get("kind") == kind:
                    m["is_default"] = False
            cfg["is_default"] = True
        data["models"].append(cfg)
        _save_raw(data)
        return _public(cfg)


def delete_model(model_id: str) -> bool:
    with _LOCK:
        data = _load_raw()
        before = len(data["models"])
        removed = [m for m in data["models"] if m.get("id") == model_id]
        data["models"] = [m for m in data["models"] if m.get("id") != model_id]
        if len(data["models"]) == before:
            return False
        # 若删掉默认项，把同类型第一个补为默认
        for kind in {m.get("kind") for m in removed}:
            same = [m for m in data["models"] if m.get("kind") == kind]
            if same and not any(m.get("is_default") for m in same):
                same[0]["is_default"] = True
        _save_raw(data)
        return True


def set_default_model(model_id: str) -> dict:
    with _LOCK:
        data = _load_raw()
        target = next((m for m in data["models"] if m.get("id") == model_id), None)
        if not target:
            raise ValueError("模型不存在")
        for m in data["models"]:
            if m.get("kind") == target.get("kind"):
                m["is_default"] = m.get("id") == model_id
        _save_raw(data)
        return _public(target)


def _secret_cfg(model_id: str) -> dict:
    with _LOCK:
        data = _load_raw()
        target = next((m for m in data["models"] if m.get("id") == model_id), None)
        if not target:
            raise ValueError("模型不存在")
        cfg = dict(target)
    cfg["api_key"] = crypto.unprotect_text(cfg.pop("api_key_enc", "")) if target.get("api_key_enc") else ""
    return cfg


def test_model_by_id(model_id: str) -> dict:
    """测试连通性；错误信息不会包含密钥。"""
    cfg = _secret_cfg(model_id)
    return gateway.test_model(cfg)


def secret_models_for_role(role: str = "text") -> list[dict]:
    """供未来 AI 员工调用：返回解密后的候选模型（仅进程内使用，不返回前端）。"""
    out = []
    with _LOCK:
        data = _load_raw()
    allowed = ("text", "vision") if role == "text" else (role,)
    for m in data["models"]:
        if m.get("kind") in allowed:
            cfg = dict(m)
            cfg["api_key"] = crypto.unprotect_text(cfg.pop("api_key_enc", "")) if m.get("api_key_enc") else ""
            out.append(cfg)
    return out
