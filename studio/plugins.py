"""插件化：扫描 plugins 目录里的插件文件夹，支持健康检查、启停与试运行，不改主程序即可扩展。"""
from __future__ import annotations

import importlib.util
import json
import re
import threading
import uuid
from pathlib import Path

from . import projects
from .paths import SETTINGS_DIR, WORKSPACE_ROOT
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
PLUGINS_DIR = WORKSPACE_ROOT / "plugins"
STATE_FILE = SETTINGS_DIR / "plugin_state.json"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,40}$")


def _load_state() -> dict:
    data = read_json(STATE_FILE, None)
    disabled = data.get("disabled") if isinstance(data, dict) else []
    return {"disabled": [str(x) for x in disabled] if isinstance(disabled, list) else []}


def _save_state(state: dict) -> None:
    write_json(STATE_FILE, {"disabled": state["disabled"], "updated_at": now_text()})


def _scan() -> list[dict]:
    PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    disabled = set(_load_state()["disabled"])
    items: list[dict] = []
    for folder in sorted(PLUGINS_DIR.iterdir(), key=lambda p: p.name.lower()):
        if not folder.is_dir() or folder.name.startswith(".") or folder.name.startswith("_"):
            continue
        manifest = read_json(folder / "plugin.json", None)
        base = {
            "id": folder.name, "folder": folder.name, "name": folder.name, "version": "",
            "description": "", "domain": "通用", "permissions": [], "entry": "main.py",
            "author": "", "enabled": folder.name not in disabled, "healthy": False, "error": "",
        }
        if not isinstance(manifest, dict):
            base["error"] = "缺少 plugin.json，或文件内容不是有效对象"
            items.append(base)
            continue
        pid = str(manifest.get("id") or folder.name).strip()
        base.update({
            "id": pid,
            "name": str(manifest.get("name") or folder.name).strip() or folder.name,
            "version": str(manifest.get("version") or "").strip(),
            "description": str(manifest.get("description") or "").strip(),
            "domain": str(manifest.get("domain") or "通用").strip() or "通用",
            "author": str(manifest.get("author") or "").strip(),
            "entry": str(manifest.get("entry") or "main.py").strip() or "main.py",
        })
        perms = manifest.get("permissions")
        base["permissions"] = [str(p) for p in perms] if isinstance(perms, list) else []
        errs = []
        if not _ID_RE.match(pid):
            errs.append("插件编号只能用小写字母、数字、短横线或下划线")
        if pid != folder.name:
            errs.append("plugin.json 里的 id 要和文件夹名一致")
        for key, label in (("name", "名称"), ("version", "版本"), ("description", "说明")):
            if not str(manifest.get(key) or "").strip():
                errs.append(f"plugin.json 缺少{label}")
        entry_path = (folder / base["entry"]).resolve()
        if folder.resolve() not in entry_path.parents or not entry_path.is_file():
            errs.append(f"入口文件不存在：{base['entry']}")
        base["healthy"] = not errs
        base["error"] = "；".join(errs)
        items.append(base)
    return items


def list_plugins() -> list[dict]:
    with _LOCK:
        return _scan()


def set_enabled(plugin_id: str, enabled: bool) -> dict:
    pid = str(plugin_id or "").strip()
    with _LOCK:
        found = any(p.get("id") == pid for p in _scan())
        if not found:
            raise ValueError("插件不存在，请刷新后重试")
        state = _load_state()
        disabled = set(state["disabled"])
        if enabled:
            disabled.discard(pid)
        else:
            disabled.add(pid)
        state["disabled"] = sorted(disabled)
        _save_state(state)
        items = _scan()
    current = next((p for p in items if p.get("id") == pid), {})
    return {"plugin": current, "plugins": items}


def run_plugin(plugin_id: str, project_id: str) -> dict:
    pid = str(plugin_id or "").strip()
    with _LOCK:
        items = _scan()
    item = next((p for p in items if p.get("id") == pid), None)
    if not item:
        raise ValueError("插件不存在，请刷新后重试")
    if not item.get("healthy"):
        raise ValueError("插件健康检查未通过：" + (item.get("error") or "未知原因"))
    if not item.get("enabled"):
        raise ValueError("这个插件已停用，请先启用后再试运行")
    proj = projects.get_project(str(project_id or "").strip())
    entry = (PLUGINS_DIR / item["folder"] / item["entry"]).resolve()
    try:
        spec = importlib.util.spec_from_file_location(f"kbitai_plugin_{item['folder']}_{uuid.uuid4().hex[:6]}", entry)
        if spec is None or spec.loader is None:
            raise ValueError("入口文件无法加载")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn = getattr(mod, "run", None)
        if not callable(fn):
            raise ValueError("入口文件里需要有一个 run(context) 函数")
        ctx = {
            "project_id": proj.get("id", ""),
            "project_name": proj.get("name", ""),
            "project_root": proj.get("folder", ""),
            "deliverables": [
                {"key": d.get("key", ""), "label": d.get("label", ""), "kind": d.get("kind", ""), "url": d.get("url", "")}
                for d in proj.get("deliverables", [])
            ],
        }
        result = fn(ctx)
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"插件运行出错：{exc}") from exc
    if isinstance(result, dict):
        result = result.get("text") or json.dumps(result, ensure_ascii=False)
    if not isinstance(result, str):
        result = str(result)
    return {
        "plugin_id": item["id"],
        "plugin_name": item["name"],
        "project_id": proj.get("id", ""),
        "project_name": proj.get("name", ""),
        "result": result.strip()[:20000],
        "at": now_text(),
    }
