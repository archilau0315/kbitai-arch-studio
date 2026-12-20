"""轻量 SVG 工具箱：基础图元、文字换行、渐变与转义。"""
from __future__ import annotations

import html
import re
from typing import Iterable

from common import FONT_SANS, FONT_SERIF


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _attrs(**kw) -> str:
    out = []
    for k, v in kw.items():
        if v is None:
            continue
        k = k.rstrip("_").replace("_", "-")
        if k == "class":
            k = "class"
        out.append(f'{k}="{esc(_fmt(v))}"')
    return (" " + " ".join(out)) if out else ""


class SVG:
    def __init__(self, width: int = 1600, height: int = 1130, bg: str | None = None):
        self.width = width
        self.height = height
        self.defs: list[str] = []
        self.body: list[str] = []
        self._uid = 0
        self._def_ids: set[str] = set()
        if bg:
            self.body.append(rect(0, 0, width, height, fill=bg))

    def uid(self, prefix: str = "u") -> str:
        self._uid += 1
        return f"{prefix}{self._uid}"

    def add(self, s: str) -> None:
        self.body.append(s)

    def add_def(self, s: str) -> None:
        self.defs.append(s)

    def linear(self, stops: Iterable[tuple], x1="0%", y1="0%", x2="0%", y2="100%", gid: str | None = None) -> str:
        gid = gid or self.uid("lg")
        if gid in self._def_ids:
            return f"url(#{gid})"
        self._def_ids.add(gid)
        parts = []
        for st in stops:
            off, color = st[0], st[1]
            op = st[2] if len(st) > 2 else None
            parts.append(f'<stop offset="{esc(off)}" stop-color="{esc(color)}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>")
        self.defs.append(f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{"".join(parts)}</linearGradient>')
        return f"url(#{gid})"

    def radial(self, stops: Iterable[tuple], cx="50%", cy="50%", r="50%", gid: str | None = None) -> str:
        gid = gid or self.uid("rg")
        if gid in self._def_ids:
            return f"url(#{gid})"
        self._def_ids.add(gid)
        parts = []
        for st in stops:
            off, color = st[0], st[1]
            op = st[2] if len(st) > 2 else None
            parts.append(f'<stop offset="{esc(off)}" stop-color="{esc(color)}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>")
        self.defs.append(f'<radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}">{"".join(parts)}</radialGradient>')
        return f"url(#{gid})"

    def filter_blur(self, gid: str, sd: float) -> str:
        if gid in self._def_ids:
            return f"url(#{gid})"
        self._def_ids.add(gid)
        self.defs.append(
            f'<filter id="{gid}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{sd}"/></filter>'
        )
        return f"url(#{gid})"

    def filter_shadow(self, gid: str, dx: float, dy: float, sd: float, opacity: float = 0.25) -> str:
        if gid in self._def_ids:
            return f"url(#{gid})"
        self._def_ids.add(gid)
        self.defs.append(
            f'<filter id="{gid}" x="-40%" y="-40%" width="180%" height="180%">'
            f'<feDropShadow dx="{dx}" dy="{dy}" stdDeviation="{sd}" flood-color="#1b1b18" flood-opacity="{opacity}"/>'
            "</filter>"
        )
        return f"url(#{gid})"

    def path(self, d: str, fill="none", stroke=None, sw=1, opacity=None, dash=None, extra="") -> str:
        return (
            f'<path d="{d}" fill="{fill}"'
            + (f' stroke="{stroke}" stroke-width="{_fmt(sw)}"' if stroke else "")
            + (f' opacity="{opacity}"' if opacity is not None else "")
            + (f' stroke-dasharray="{dash}"' if dash else "")
            + (" " + extra if extra else "")
            + "/>"
        )

    def render(self, extra_attrs: str = "") -> str:
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" font-family=\'{FONT_SANS}\' {extra_attrs}>'
            f"{defs}{''.join(self.body)}</svg>"
        )

    def save(self, path) -> None:
        from pathlib import Path
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.render(), encoding="utf-8")


# ---------------------------------------------------------------------------
# 图元函数
# ---------------------------------------------------------------------------
def rect(x, y, w, h, fill="none", stroke=None, sw=1, rx=None, opacity=None, dash=None, extra="", extra_attrs=None) -> str:
    a = _attrs(x=round(x, 2), y=round(y, 2), width=round(max(w, 0), 2), height=round(max(h, 0), 2), fill=fill, stroke=stroke,
               stroke_width=sw if stroke else None, rx=rx, opacity=opacity, stroke_dasharray=dash)
    if extra_attrs:
        a = _attrs(x=round(x, 2), y=round(y, 2), width=round(max(w, 0), 2), height=round(max(h, 0), 2), **extra_attrs)
    return f"<rect{a}{(' ' + extra) if extra else ''}/>"


def line(x1, y1, x2, y2, stroke="#000", sw=1, opacity=None, dash=None, cap=None, extra="") -> str:
    a = _attrs(x1=round(x1, 2), y1=round(y1, 2), x2=round(x2, 2), y2=round(y2, 2), stroke=stroke, stroke_width=sw,
               opacity=opacity, stroke_dasharray=dash, stroke_linecap=cap)
    return f"<line{a}{(' ' + extra) if extra else ''}/>"


def polygon(points: list[tuple[float, float]], fill="none", stroke=None, sw=1, opacity=None, dash=None, extra="") -> str:
    pts = " ".join(f"{round(x, 2)},{round(y, 2)}" for x, y in points)
    a = _attrs(points=pts, fill=fill, stroke=stroke, stroke_width=sw if stroke else None, opacity=opacity, stroke_dasharray=dash,
               stroke_linejoin="round")
    return f"<polygon{a}{(' ' + extra) if extra else ''}/>"


def polyline(points: list[tuple[float, float]], fill="none", stroke="#000", sw=1, opacity=None, dash=None, extra="") -> str:
    pts = " ".join(f"{round(x, 2)},{round(y, 2)}" for x, y in points)
    a = _attrs(points=pts, fill=fill, stroke=stroke, stroke_width=sw, opacity=opacity, stroke_dasharray=dash,
               stroke_linejoin="round", stroke_linecap="round")
    return f"<polyline{a}{(' ' + extra) if extra else ''}/>"


def circle(cx, cy, r, fill="none", stroke=None, sw=1, opacity=None, extra="") -> str:
    a = _attrs(cx=round(cx, 2), cy=round(cy, 2), r=round(r, 2), fill=fill, stroke=stroke, stroke_width=sw if stroke else None, opacity=opacity)
    return f"<circle{a}{(' ' + extra) if extra else ''}/>"


def ellipse(cx, cy, rx, ry, fill="none", stroke=None, sw=1, opacity=None, extra="") -> str:
    a = _attrs(cx=round(cx, 2), cy=round(cy, 2), rx=round(rx, 2), ry=round(ry, 2), fill=fill, stroke=stroke,
               stroke_width=sw if stroke else None, opacity=opacity)
    return f"<ellipse{a}{(' ' + extra) if extra else ''}/>"


def path(d, fill="none", stroke=None, sw=1, opacity=None, dash=None, extra="", fill_opacity=None, stroke_opacity=None) -> str:
    a = _attrs(d=d, fill=fill, stroke=stroke, stroke_width=sw if stroke else None, opacity=opacity,
               stroke_dasharray=dash, fill_opacity=fill_opacity, stroke_opacity=stroke_opacity)
    return f"<path{a}{(' ' + extra) if extra else ''}/>"


def text(x, y, s, size=12, fill="#1f2b28", weight=None, anchor="start", family=None, spacing=None, opacity=None,
         baseline=None, stroke=None, sw=None, extra="") -> str:
    f = family or FONT_SANS
    a = _attrs(x=round(x, 2), y=round(y, 2), font_size=size, fill=fill, font_weight=weight, text_anchor=anchor,
               font_family=f, letter_spacing=spacing, opacity=opacity, dominant_baseline=baseline,
               stroke=stroke, stroke_width=sw)
    return f"<text{a}{(' ' + extra) if extra else ''}>{esc(s)}</text>"


# ---------------------------------------------------------------------------
# 文本换行
# ---------------------------------------------------------------------------
def _char_width(ch: str, size: float) -> float:
    o = ord(ch)
    if o >= 0x2E80 or ch in "，。、；：？！“”‘’（）《》【】—…·":
        return size * 1.0
    if ch == " ":
        return size * 0.32
    if ch.isupper():
        return size * 0.66
    return size * 0.56


def wrap_text(s: str, max_width: float, size: float) -> list[str]:
    lines: list[str] = []
    for para in str(s).split("\n"):
        cur = ""
        cur_w = 0.0
        for ch in para:
            w = _char_width(ch, size)
            if cur and cur_w + w > max_width:
                lines.append(cur)
                cur, cur_w = "", 0.0
            cur += ch
            cur_w += w
        lines.append(cur)
    return lines


def multiline(svg: SVG, x: float, y: float, s: str, size: float, fill: str, max_width: float, line_h: float | None = None,
              weight=None, anchor="start", opacity=None, family=None) -> float:
    lh = line_h if line_h is not None else size * 1.5
    lines = wrap_text(s, max_width, size)
    for i, ln in enumerate(lines):
        svg.add(text(x, y + i * lh, ln, size=size, fill=fill, weight=weight, anchor=anchor, opacity=opacity, family=family))
    return y + len(lines) * lh


def fit_text(s: str, max_width: float, size: float, min_size: float = 6.5) -> float:
    """如果文字放不下，返回缩小后的字号。"""
    w = sum(_char_width(ch, 1) for ch in str(s)) * size
    if w <= max_width or w <= 0:
        return size
    return max(min_size, size * max_width / w)
