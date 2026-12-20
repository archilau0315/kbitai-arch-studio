"""PPT 排版小工具：页眉页脚、图片适配、卡片、标签与页码登记。"""
from __future__ import annotations

from pathlib import Path

from palettes import REPORT_THEME as T
from pptx_native import Pptx, Slide
from pres_common import crop_cover

ACCENT = T["accent"]
SAGE = T["sage"]
OCHRE = T["ochre"]
INK = T["ink"]
PAPER = T["paper"]
WHITE = T["white"]
MUTED = T["muted"]
LINE = T["line"]
FONT = "Microsoft YaHei"


class Deck:
    """封装 Pptx，记录每页页脚信息，统一添加页码。"""

    def __init__(self, data: dict, title: str):
        self.data = data
        self.pptx = Pptx(title=title)
        self.meta: list[dict] = []
        self._crop_dir = data["root"] / "presentation" / "assets" / "_crops"

    def add(self, bg: str = PAPER, section: str = "", dark: bool = False, footer: bool = True) -> Slide:
        s = self.pptx.add_slide(bg)
        self.meta.append({"slide": s, "section": section, "dark": dark, "footer": footer})
        return s

    def base(self, chapter: str, title: str, subtitle: str = "", accent: str = ACCENT) -> Slide:
        s = self.add(PAPER, section=chapter, dark=False)
        s.rect(0, 0, 1600, 7, fill=accent)
        s.text(64, 32, 860, 22, chapter, size=10.5, color=accent, bold=True, char_spacing=1.4)
        s.text(64, 54, 1060, 46, title, size=25, color=INK, bold=True, char_spacing=0.6)
        if subtitle:
            s.text(980, 66, 556, 24, subtitle, size=10, color=MUTED, align="r")
        s.hline(64, 1536, 114, LINE, 0.8)
        return s

    def finalize_footers(self, project: str):
        total = len(self.pptx.slides)
        # 页码按最终顺序
        page_of = {id(m["slide"]): i + 1 for i, m in enumerate(self.meta)}
        for m in self.meta:
            if not m["footer"]:
                continue
            s: Slide = m["slide"]
            pg = page_of[id(s)]
            col = "#C4CEC6" if m["dark"] else MUTED
            line_col = "#3C4C47" if m["dark"] else LINE
            s.hline(64, 1536, 866, line_col, 0.7)
            s.text(64, 874, 700, 20, f"{project} ｜ 建筑概念方案设计", size=8.2, color=col)
            if m["section"]:
                s.text(520, 874, 560, 20, m["section"], size=8.2, color=col, align="ctr")
            s.text(1200, 874, 336, 20, f"{pg:02d} / {total:02d}", size=8.2, color=col, align="r")

    def img(self, slide: Slide, key: str, x, y, w, h, mode: str = "cover", placeholder: str = "") -> None:
        src = self.data["assets"].get(key)
        if not src or not Path(src).exists():
            slide.rect(x, y, w, h, fill="#E6DFCF", line=LINE, line_w=0.75)
            slide.text(x + 16, y + h / 2 - 12, w - 32, 30, placeholder or f"（缺少图片：{key}）", size=11, color=MUTED, align="ctr")
            return
        if mode == "cover":
            cp = crop_cover(Path(src), w / h, self._crop_dir)
            slide.image(cp, x, y, w, h)
        else:
            from PIL import Image
            with Image.open(src) as im:
                iw, ih = im.size
            sc = min(w / iw, h / ih)
            nw, nh = iw * sc, ih * sc
            slide.image(src, x + (w - nw) / 2, y + (h - nh) / 2, nw, nh)

    def card(self, slide: Slide, x, y, w, h, fill=WHITE, line=LINE, bar: str | None = None, bar_w: float = 4) -> None:
        slide.rect(x, y, w, h, fill=fill, line=line, line_w=0.75)
        if bar:
            slide.rect(x, y, bar_w, h, fill=bar)

    def chip(self, slide: Slide, x, y, label: str, fill: str = ACCENT, color: str = "#FFFFFF", size: float = 9, pad: float = 12, h: float | None = None) -> float:
        hh = h or (size * 1.35 + 10)
        ww = sum(1.0 if ord(c) > 255 else 0.56 for c in label) * size * 1.35 + pad * 2
        slide.rect(x, y, ww, hh, fill=fill, radius=hh / 2)
        slide.text(x + pad, y + (hh - size * 1.35) / 2 - 0.5, ww - pad * 2, hh, label, size=size, color=color, bold=True, valign="ctr")
        return ww
