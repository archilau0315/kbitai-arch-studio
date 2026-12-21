"""数据备份与恢复：把项目、设置、自定义技能/模板、插件与知识库打包成 zip，可一键恢复。

设计取舍：
- 图片/视频/PPT/PDF 本身已压缩，直接存储（STORED），备份速度取决于磁盘拷贝；
- 文本类（json/md/html/csv/js/py）才做压缩；
- 恢复只覆盖、不删除，恢复前自动再做一次安全备份，避免误操作丢数据。
"""
from __future__ import annotations

import json
import re
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from .paths import SKILL_ROOT, WORKSPACE_ROOT
from .store import now_text

_LOCK = threading.RLock()
BACKUP_DIR = WORKSPACE_ROOT / "backups"
INCLUDE_DIRS = ("projects", "settings", "custom_skills", "custom_templates", "plugins")
KB_RELS = ("knowledge/kb.json", "knowledge/kb_folders.json")
SKIP_PARTS = {"__pycache__", ".git", "node_modules", "backups", ".screenshots"}
STORE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".webm", ".zip",
    ".pptx", ".docx", ".xlsx", ".pdf", ".mp3", ".wav", ".woff", ".woff2", ".ttf",
}
MAX_BACKUPS = 10
META_NAME = "backup-meta.json"
NAME_RE = re.compile(r"^backup-\d{8}-\d{6}(-\d+)?\.zip$")


def _safe_join(rel: str) -> Path | None:
    target = (WORKSPACE_ROOT / rel).resolve()
    try:
        target.relative_to(WORKSPACE_ROOT.resolve())
    except ValueError:
        return None
    return target


def _iter_files() -> list[tuple[Path, str]]:
    out: list[tuple[Path, str]] = []
    for top in INCLUDE_DIRS:
        base = WORKSPACE_ROOT / top
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            out.append((path, path.relative_to(WORKSPACE_ROOT).as_posix()))
    for rel in KB_RELS:
        path = SKILL_ROOT / rel
        if path.exists() and path.is_file():
            out.append((path, f".trae/skills/arch-concept-design/{rel}"))
    return out


def _meta(name: str) -> dict:
    path = BACKUP_DIR / name
    if not path.exists():
        return {}
    try:
        with zipfile.ZipFile(path) as zf:
            if META_NAME in zf.namelist():
                data = json.loads(zf.read(META_NAME).decode("utf-8"))
                return data if isinstance(data, dict) else {}
    except Exception:
        return {}
    return {}


def _describe(path: Path) -> dict:
    meta = _meta(path.name)
    stat = path.stat()
    return {
        "name": path.name,
        "size": stat.st_size,
        "files": meta.get("files", 0),
        "note": meta.get("note", ""),
        "created_at": meta.get("created_at") or datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    }


def list_backups() -> list[dict]:
    if not BACKUP_DIR.exists():
        return []
    items = [_describe(p) for p in BACKUP_DIR.glob("backup-*.zip") if NAME_RE.match(p.name)]
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return items


def _prune() -> None:
    items = list_backups()
    for old in items[MAX_BACKUPS:]:
        try:
            (BACKUP_DIR / old["name"]).unlink()
        except Exception:
            pass


def create(note: str = "") -> dict:
    """打包当前工作区数据，返回备份信息。"""
    with _LOCK:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"backup-{stamp}.zip"
        target = BACKUP_DIR / name
        n = 2
        while target.exists():
            target = BACKUP_DIR / f"backup-{stamp}-{n}.zip"
            n += 1
        files = _iter_files()
        with zipfile.ZipFile(target, "w") as zf:
            for path, rel in files:
                comp = zipfile.ZIP_STORED if path.suffix.lower() in STORE_SUFFIXES else zipfile.ZIP_DEFLATED
                zf.write(path, rel, compress_type=comp)
            zf.writestr(META_NAME, json.dumps({
                "files": len(files),
                "note": (note or "").strip()[:200],
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "items": list(INCLUDE_DIRS),
            }, ensure_ascii=False, indent=2))
        _prune()
        return _describe(target)


def restore(name: str) -> dict:
    """把某个备份覆盖回工作区（不删除备份里没有的文件），恢复前先自动安全备份。"""
    name = (name or "").strip()
    if not NAME_RE.match(name):
        raise ValueError("备份文件名不正确")
    path = BACKUP_DIR / name
    if not path.exists():
        raise FileNotFoundError("备份文件不存在，可能已被清理")
    safety = create(note=f"恢复 {name} 前的自动备份")
    restored = 0
    skipped = 0
    with _LOCK:
        with zipfile.ZipFile(path) as zf:
            for member in zf.namelist():
                if member == META_NAME:
                    continue
                if any(part in SKIP_PARTS for part in Path(member).parts):
                    skipped += 1
                    continue
                dest = _safe_join(member)
                if not dest:
                    skipped += 1
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(dest, "wb") as out:
                    out.write(src.read())
                restored += 1
    return {
        "name": name,
        "restored": restored,
        "skipped": skipped,
        "safety": safety.get("name", ""),
        "at": now_text(),
        "items": list_backups(),
    }


def delete(name: str) -> dict:
    name = (name or "").strip()
    if not NAME_RE.match(name):
        raise ValueError("备份文件名不正确")
    path = BACKUP_DIR / name
    if path.exists():
        path.unlink()
    return {"deleted": True, "items": list_backups()}
