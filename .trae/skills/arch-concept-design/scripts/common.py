"""公共工具：路径、JSON、状态、格式化与错误记录。"""
from __future__ import annotations

import json
import os
import re
import shutil
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KB = SKILL_ROOT / "knowledge" / "kb.json"
TEMPLATES_DIR = SKILL_ROOT / "templates"
SCRIPTS_DIR = SKILL_ROOT / "scripts"
PROJECT_DIRS = [
    "analysis",
    "strategy",
    "workshop",
    "directions",
    "comparison",
    "presentation",
    "canvas",
]

CATEGORY_LABELS = {
    "regulation": "规范标准",
    "principle": "设计原理",
    "typology": "类型策略",
    "case": "案例参考",
    "material": "材料构造",
    "climate": "气候地域",
    "presentation": "表达汇报",
    "lesson": "经验复盘",
}

CATEGORY_PREFIX = {
    "regulation": "REG",
    "principle": "PRI",
    "typology": "TYP",
    "case": "CAS",
    "material": "MAT",
    "climate": "CLI",
    "presentation": "PRE",
    "lesson": "LES",
}

FONT_SANS = '"Microsoft YaHei","PingFang SC","Hiragino Sans GB","Noto Sans SC","SimHei",sans-serif'
FONT_SERIF = '"SimSun","Songti SC","STSong","Noto Serif SC",serif'


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str | Path, data: Any) -> Path:
    p = Path(path)
    ensure_dir(p.parent)
    with p.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return p


def write_text(path: str | Path, text: str) -> Path:
    p = Path(path)
    ensure_dir(p.parent)
    with p.open("w", encoding="utf-8") as f:
        f.write(text)
    return p


def read_text(path: str | Path) -> str:
    p = Path(path)
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            return p.read_text(encoding="gb18030")
        except Exception:
            return p.read_text(encoding="utf-8", errors="ignore")


def init_project(project_dir: str | Path) -> Path:
    root = Path(project_dir).resolve()
    ensure_dir(root)
    for d in PROJECT_DIRS:
        ensure_dir(root / d)
    state_file = root / "state.json"
    if not state_file.exists():
        write_json(
            state_file,
            {
                "project_dir": str(root),
                "created_at": now_iso(),
                "updated_at": now_iso(),
                "phases": {},
            },
        )
    return root


def load_state(project_dir: str | Path) -> dict:
    state = read_json(Path(project_dir) / "state.json", None)
    if not state:
        state = {"phases": {}}
    return state


def set_phase(
    project_dir: str | Path,
    phase: str,
    status: str = "done",
    outputs: list[str] | None = None,
    note: str = "",
) -> dict:
    root = init_project(project_dir)
    state = load_state(root)
    state.setdefault("phases", {})[phase] = {
        "status": status,
        "at": now_iso(),
        "outputs": outputs or [],
        "note": note,
    }
    state["updated_at"] = now_iso()
    write_json(root / "state.json", state)
    return state


def append_debug_log(project_dir: str | Path, title: str, detail: str) -> None:
    """把运行期错误追加到项目目录的 debug_log.md，便于用户和后续维护者定位。"""
    try:
        root = Path(project_dir).resolve()
        ensure_dir(root)
        log_file = root / "debug_log.md"
        stamp = now_iso()
        if not log_file.exists():
            log_file.write_text("# 运行与调试日志\n\n", encoding="utf-8")
        with log_file.open("a", encoding="utf-8") as f:
            f.write(f"## {stamp} · {title}\n\n```text\n{detail.strip()}\n```\n\n")
    except Exception:
        pass


def log_exception(project_dir: str | Path, context: str, exc: BaseException) -> None:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    append_debug_log(project_dir, f"错误：{context}", tb)


def fmt_num(value: Any, digits: int = 1) -> str:
    if value is None:
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(v - round(v)) < 1e-6:
        return f"{int(round(v)):,}"
    return f"{v:,.{digits}f}"


def fmt_int(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return str(value)


def fmt_pct(value: Any, digits: int = 1) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return str(value)


def slug_ascii(text: str, fallback: str = "item") -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return s or fallback


def copy_template(name: str, dest: str | Path) -> Path:
    src = TEMPLATES_DIR / name
    dst = Path(dest)
    ensure_dir(dst.parent)
    if src.exists() and not dst.exists():
        shutil.copyfile(src, dst)
    return dst


def package_root() -> Path:
    return SKILL_ROOT


def env_or_none(name: str) -> str | None:
    val = os.environ.get(name)
    return val if val else None
