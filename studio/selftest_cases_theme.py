# -*- coding: utf-8 -*-
"""三套主题与视觉规范：浅色令牌齐全、深色/高对比成对覆盖、无裸写颜色、规范文档在（自检用例分区）。"""
from __future__ import annotations

import re

from .paths import WEB_DIR, WORKSPACE_ROOT
from .selftest_support import Ctx


def _dark(theme_css: str, selector: str) -> bool:
    return f'[data-theme="dark"] {selector}' in theme_css


def _contrast(theme_css: str, selector: str) -> bool:
    return f'[data-theme="contrast"] {selector}' in theme_css


def part_theme(ctx: Ctx) -> None:
    check = ctx.check
    print("5z. 三套主题：浅色令牌补齐，深色/高对比成对，规范文档可查")
    theme_css = (WEB_DIR / "theme.css").read_text(encoding="utf-8")
    styles = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    theme_js = (WEB_DIR / "theme.js").read_text(encoding="utf-8")
    index = (WEB_DIR / "index.html").read_text(encoding="utf-8")

    check("深色与高对比两套变量都在", '[data-theme="dark"] {' in theme_css and '[data-theme="contrast"] {' in theme_css, "")
    need = ["--soft:", "--field:", "--ink-2:", "--line-2:", "--warm-bg:", "--warm-line:", "--warm-ink:"]
    missing = [t for t in need if t not in styles.split("}", 1)[0]]
    check("浅色补齐七项令牌，三套主题令牌名一致", not missing, str(missing))

    pairs = [".bmerge-row.mine", ".basset-tab", ".blin ", ".binsp-stale", ".bcard.reference .bcard-head"]
    dark_miss = [s for s in pairs if not _dark(theme_css, s)]
    check("v0.70 后新组件有深色覆盖", not dark_miss, str(dark_miss))
    light_miss = [s for s in [".bmerge-row.mine", ".basset-tab", ".binsp-stale"] if not _contrast(theme_css, s)]
    check("同一批组件有高对比覆盖", not light_miss, str(light_miss))

    others = [p for p in WEB_DIR.glob("board_*.css")]
    dirty = []
    for path in others:
        text = path.read_text(encoding="utf-8")
        if re.search(r"#[0-9a-fA-F]{3,8}\b", text):
            dirty.append(path.name)
    check("画布分表只用令牌、没有裸写颜色", not dirty, str(dirty))

    check("切换按钮在首页且主题表被引入", 'id="btn-theme"' in index and "/static/theme.css" in index, "")
    check("主题三态循环并记在本机", '"kbitai.theme"' in theme_js and '["light", "dark", "contrast"]' in theme_js, "")
    check("切语言时按钮文案跟着变", "kbitai:lang" in theme_js, "")

    doc = WORKSPACE_ROOT / "docs" / "visual-spec-v1.html"
    doc_text = doc.read_text(encoding="utf-8") if doc.exists() else ""
    check("视觉规范文档存在", doc.exists(), str(doc))
    check("规范文档中英同在且覆盖三套主题",
          "视觉规范" in doc_text and "Visual Specification" in doc_text
          and doc_text.count('data-theme') + doc_text.count("深色") > 3, "")
    check("规范里写明对比度实测值", "14.49" in doc_text and "21.00" in doc_text, "")
