"""工作室统一路径与基础常量。"""
from __future__ import annotations

from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
STUDIO_DIR = Path(__file__).resolve().parent
WEB_DIR = STUDIO_DIR / "web"
SKILL_ROOT = WORKSPACE_ROOT / ".trae" / "skills" / "arch-concept-design"
ARCH_SCRIPT = SKILL_ROOT / "scripts" / "arch.py"
SAMPLE_BRIEF = SKILL_ROOT / "examples" / "riverfront-creative-center" / "brief.md"
PROJECTS_DIR = WORKSPACE_ROOT / "projects"
SETTINGS_DIR = WORKSPACE_ROOT / "settings"
MODELS_FILE = SETTINGS_DIR / "models.json"
STUDIO_META_DIR = "studio"
SESSION_REL = "studio/session.json"
BRIEF_REL = "inputs/brief.md"

MODEL_KINDS = {
    "text": "文本对话",
    "vision": "看图理解",
    "image": "生成图片",
    "video": "生成视频",
    "embedding": "知识检索",
}

DEFAULT_PORT = 8765
HOST = "127.0.0.1"
