"""知识库专题文件夹：用户自建文件夹（最多两层）与知识条目归属，不改动原有知识条目结构。"""
from __future__ import annotations

import threading
import uuid

from .paths import SKILL_ROOT
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
FOLDERS_FILE = SKILL_ROOT / "knowledge" / "kb_folders.json"
MAX_FOLDERS = 60


def _load() -> dict:
    data = read_json(FOLDERS_FILE, None)
    if not isinstance(data, dict):
        data = {}
    folders = data.get("folders") if isinstance(data.get("folders"), list) else []
    assigns = data.get("assignments") if isinstance(data.get("assignments"), dict) else {}
    return {"folders": folders, "assignments": assigns}


def _save(data: dict) -> None:
    write_json(FOLDERS_FILE, {
        "folders": data["folders"],
        "assignments": data["assignments"],
        "updated_at": now_text(),
    })


def _clean_name(value) -> str:
    name = str(value or "").strip()
    if not name:
        raise ValueError("请填写文件夹名称")
    if len(name) > 40:
        raise ValueError("文件夹名称请控制在 40 字以内")
    return name


def snapshot() -> dict:
    """一次性读取文件夹与归属关系，供知识库组装展示数据。"""
    with _LOCK:
        data = _load()
    return {"folders": [dict(f) for f in data["folders"]], "assignments": dict(data["assignments"])}


def folder_id_valid(folder_id) -> str:
    """规范化文件夹编号：为空或不存在都返回空字符串；存在则返回原编号。"""
    fid = str(folder_id or "").strip()
    if not fid:
        return ""
    with _LOCK:
        ok = any(f.get("id") == fid for f in _load()["folders"])
    return fid if ok else ""


def folder_and_descendants(folder_id: str) -> set[str]:
    """某文件夹自身及其下一层子文件夹的编号集合。"""
    fid = (folder_id or "").strip()
    if not fid:
        return set()
    with _LOCK:
        folders = _load()["folders"]
    ids = {fid}
    for f in folders:
        if (f.get("parent_id") or "") == fid:
            ids.add(f.get("id"))
    return ids


def create_folder(name: str, parent_id: str = "") -> dict:
    name = _clean_name(name)
    parent_id = (parent_id or "").strip()
    with _LOCK:
        data = _load()
        folders = data["folders"]
        if len(folders) >= MAX_FOLDERS:
            raise ValueError("文件夹太多了，请先整理或删除一些")
        if any(f.get("name") == name and (f.get("parent_id") or "") == parent_id for f in folders):
            raise ValueError("同一位置已经有同名文件夹了")
        if parent_id:
            parent = next((f for f in folders if f.get("id") == parent_id), None)
            if not parent:
                raise ValueError("上级文件夹不存在，请刷新后重试")
            if parent.get("parent_id"):
                raise ValueError("最多两层文件夹，不能在子文件夹里再建文件夹")
        folder = {
            "id": "fd" + uuid.uuid4().hex[:6],
            "name": name,
            "parent_id": parent_id,
            "created_at": now_text(),
            "updated_at": now_text(),
        }
        folders.append(folder)
        _save(data)
        return folder


def rename_folder(folder_id: str, name: str) -> dict:
    name = _clean_name(name)
    with _LOCK:
        data = _load()
        target = next((f for f in data["folders"] if f.get("id") == folder_id), None)
        if not target:
            raise ValueError("文件夹不存在，可能已被删除")
        same_parent = target.get("parent_id") or ""
        if any(
            f.get("name") == name and (f.get("parent_id") or "") == same_parent and f.get("id") != folder_id
            for f in data["folders"]
        ):
            raise ValueError("同一位置已经有同名文件夹了")
        target["name"] = name
        target["updated_at"] = now_text()
        _save(data)
        return target


def delete_folder(folder_id: str) -> dict:
    """删除文件夹：不删知识；里面的知识移到上一级文件夹，没有上一级则回到“未分组”。"""
    with _LOCK:
        data = _load()
        target = next((f for f in data["folders"] if f.get("id") == folder_id), None)
        if not target:
            raise ValueError("文件夹不存在，可能已被删除")
        if any((f.get("parent_id") or "") == folder_id for f in data["folders"]):
            raise ValueError("请先删除或移走里面的子文件夹")
        parent_id = target.get("parent_id") or ""
        data["folders"] = [f for f in data["folders"] if f.get("id") != folder_id]
        assigns = data["assignments"]
        for eid, fid in list(assigns.items()):
            if fid == folder_id:
                if parent_id and any(f.get("id") == parent_id for f in data["folders"]):
                    assigns[eid] = parent_id
                else:
                    assigns.pop(eid, None)
        _save(data)
        return {"removed": folder_id, "moved_to": parent_id}


def set_entry_folder(entry_id: str, folder_id: str) -> None:
    entry_id = str(entry_id or "").strip()
    folder_id = (folder_id or "").strip()
    if not entry_id:
        return
    with _LOCK:
        data = _load()
        if folder_id:
            if not any(f.get("id") == folder_id for f in data["folders"]):
                raise ValueError("所选文件夹不存在，请刷新后重试")
            data["assignments"][entry_id] = folder_id
        else:
            data["assignments"].pop(entry_id, None)
        _save(data)


def remove_entry_assign(entry_id: str) -> None:
    entry_id = str(entry_id or "").strip()
    if not entry_id:
        return
    with _LOCK:
        data = _load()
        if data["assignments"].pop(entry_id, None) is not None:
            _save(data)
