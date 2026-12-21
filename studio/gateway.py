"""模型网关：统一走 OpenAI 兼容接口，支持文本/视觉，失败时可切换备用模型。"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any


def _endpoint(base_url: str, suffix: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise ValueError("模型地址不能为空")
    if base.endswith("/chat/completions") and suffix == "/chat/completions":
        return base
    if base.endswith("/models") and suffix == "/models":
        return base
    return base + suffix


def _headers(api_key: str, base_url: str) -> dict:
    headers = {"Content-Type": "application/json", "User-Agent": "KbitAI-Studio/0.1"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if "openrouter.ai" in base_url:
        headers.setdefault("HTTP-Referer", "http://localhost")
        headers.setdefault("X-Title", "KbitAI Studio")
    return headers


def _sanitize(text: str, api_key: str) -> str:
    if api_key and api_key in (text or ""):
        text = text.replace(api_key, "***")
    return text[:500]


def chat_completion(
    cfg: dict,
    messages: list[dict],
    max_tokens: int = 32,
    temperature: float = 0.2,
    timeout: float | None = None,
) -> dict:
    """调用 OpenAI 兼容的 /chat/completions，返回 content/usage/latency_ms。"""
    base_url = cfg.get("base_url", "")
    api_key = cfg.get("api_key", "")
    model = cfg.get("model", "")
    if not model:
        raise ValueError("模型名称不能为空")
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    req = urllib.request.Request(
        _endpoint(base_url, "/chat/completions"),
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=_headers(api_key, base_url),
    )
    started = time.time()
    to = timeout or float(cfg.get("timeout") or 60)
    with urllib.request.urlopen(req, timeout=to) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    latency = int((time.time() - started) * 1000)
    choices = data.get("choices") or []
    content = ""
    if choices:
        content = (choices[0].get("message") or {}).get("content") or ""
        if isinstance(content, list):
            content = "".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
    return {
        "content": str(content).strip(),
        "usage": data.get("usage") or {},
        "latency_ms": latency,
        "model": data.get("model") or model,
    }


def generate_image(cfg: dict, prompt: str, size: str = "1024x1024", n: int = 1,
                   timeout: float | None = None) -> dict:
    """调用 OpenAI 兼容的 /images/generations，返回图片直链或 base64。"""
    base_url = cfg.get("base_url", "")
    api_key = cfg.get("api_key", "")
    model = cfg.get("model", "")
    if not model:
        raise ValueError("模型名称不能为空")
    payload = {
        "model": model,
        "prompt": prompt,
        "n": max(1, min(int(n or 1), 4)),
        "size": size or "1024x1024",
    }
    req = urllib.request.Request(
        _endpoint(base_url, "/images/generations"),
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=_headers(api_key, base_url),
    )
    started = time.time()
    to = timeout or float(cfg.get("timeout") or 180)
    with urllib.request.urlopen(req, timeout=to) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    items = []
    for row in data.get("data") or []:
        if not isinstance(row, dict):
            continue
        items.append({
            "url": str(row.get("url") or ""),
            "b64_json": str(row.get("b64_json") or ""),
            "revised_prompt": str(row.get("revised_prompt") or ""),
        })
    if not items:
        raise ValueError("模型没有返回图片，请换个提示词或稍后重试")
    return {
        "images": items,
        "latency_ms": int((time.time() - started) * 1000),
        "model": data.get("model") or model,
    }


def _list_models_ok(cfg: dict) -> dict:
    base_url = cfg.get("base_url", "")
    api_key = cfg.get("api_key", "")
    req = urllib.request.Request(
        _endpoint(base_url, "/models"), method="GET", headers=_headers(api_key, base_url)
    )
    started = time.time()
    with urllib.request.urlopen(req, timeout=float(cfg.get("timeout") or 30)) as resp:
        raw = resp.read(200000).decode("utf-8", errors="replace")
    return {
        "content": "服务可连接（模型列表接口正常）",
        "latency_ms": int((time.time() - started) * 1000),
        "model": cfg.get("model", ""),
        "raw_len": len(raw),
    }


def test_model(cfg: dict) -> dict:
    """连通测试：文本/视觉发一条短消息；图片/视频/向量先测模型列表接口。"""
    key = cfg.get("api_key", "")
    kind = cfg.get("kind", "text")
    try:
        if kind in ("text", "vision"):
            out = chat_completion(
                cfg,
                [{"role": "user", "content": "这是一次连接测试，请只回复：连接正常"}],
                max_tokens=256,
                temperature=0,
                timeout=float(cfg.get("timeout") or 30),
            )
            if not out["content"]:
                return {
                    "ok": False, "latency_ms": out["latency_ms"], "reply": "",
                    "error": "模型返回了空正文（可能是推理模型 token 预算不足或上游限流，请重试或换模型）",
                }
            return {"ok": True, "latency_ms": out["latency_ms"], "reply": out["content"][:80], "error": ""}
        out = _list_models_ok(cfg)
        return {"ok": True, "latency_ms": out["latency_ms"], "reply": out["content"], "error": ""}
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        msg = _sanitize(f"HTTP {exc.code}：{body or exc.reason}", key)
        return {"ok": False, "latency_ms": 0, "reply": "", "error": msg}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "latency_ms": 0, "reply": "", "error": _sanitize(str(exc), key)}


def chat_with_fallback(role: str, messages: list[dict], models: list[dict], max_tokens: int = 64) -> dict:
    """按默认优先、逐个尝试启用中的同类模型；全部失败抛出汇总错误。"""
    allowed = ("text", "vision") if role == "text" else (role,)
    candidates = [m for m in models if m.get("enabled", True) and m.get("kind") in allowed]
    # 同类模型优先（文本优先于看图备用），同类内默认优先，再按名称稳定排序
    candidates.sort(key=lambda m: (m.get("kind") != role, not m.get("is_default", False), m.get("name", "")))
    errors = []
    for cfg in candidates:
        try:
            out = chat_completion(cfg, messages, max_tokens=max_tokens)
            if not (out.get("content") or "").strip():
                errors.append(f"{cfg.get('name')}: 模型返回空正文（可能是推理模型 token 预算不足或上游限流）")
                continue
            return {"ok": True, "model_id": cfg.get("id"), "model_name": cfg.get("name"), **out}
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cfg.get('name')}: {_sanitize(str(exc), cfg.get('api_key', ''))}")
    raise RuntimeError("所有模型均不可用：" + ("；".join(errors) if errors else "尚未配置可用模型"))
