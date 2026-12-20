"""纯标准库 PPTX 写入器：生成 16:9 演示文稿（背景、色块、文字、图片），不依赖 python-pptx。"""
from __future__ import annotations

import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

SLIDE_W_PX = 1600
SLIDE_H_PX = 900
EMU_PER_PX = 7620  # 1600px -> 12192000 EMU (13.333 in)
FONT = "Microsoft YaHei"


def E(px: float) -> int:
    return int(round(float(px) * EMU_PER_PX))


def _esc(s: str) -> str:
    return escape(str(s), {'"': "&quot;", "'": "&apos;"})


def _color(hexcol: str, alpha: float | None = None) -> str:
    c = (hexcol or "").lstrip("#").upper()
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    inner = ""
    if alpha is not None and alpha < 0.999:
        inner = f'<a:alpha val="{int(max(0.0, min(1.0, alpha)) * 100000)}"/>'
    return f'<a:srgbClr val="{c}">{inner}</a:srgbClr>' if inner else f'<a:srgbClr val="{c}"/>'


def _fill_xml(fill: str | None, alpha: float | None = None) -> str:
    if not fill or fill == "none":
        return "<a:noFill/>"
    return f"<a:solidFill>{_color(fill, alpha)}</a:solidFill>"


def _ln_xml(line: str | None, line_w: float = 0.75, alpha: float | None = None) -> str:
    if not line:
        return "<a:ln><a:noFill/></a:ln>"
    return f'<a:ln w="{int(max(1, line_w * 12700))}"><a:solidFill>{_color(line, alpha)}</a:solidFill></a:ln>'


class Slide:
    def __init__(self, pptx: "Pptx", bg: str, index: int):
        self.pptx = pptx
        self.bg = bg
        self.index = index
        self.shapes: list[str] = []
        self.images: list[tuple[str, str]] = []  # (rId, media_name)
        self._id = 1

    def _nid(self) -> int:
        self._id += 1
        return self._id

    # ------------------------------------------------------------------ 色块
    def rect(self, x, y, w, h, fill=None, line=None, line_w=0.75, radius=None, alpha=None, line_alpha=None) -> None:
        sid = self._nid()
        geom = '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        if radius:
            adj = int(min(50000, max(0, radius / max(1e-6, min(w, h)) * 100000)))
            geom = f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst></a:prstGeom>'
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="Shape {sid}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>{geom}'
            f'{_fill_xml(fill, alpha)}{_ln_xml(line, line_w, line_alpha)}</p:spPr></p:sp>'
        )

    def hline(self, x1, x2, y, color="#CFC7B8", width=1.0, alpha=None) -> None:
        self.rect(x1, y, x2 - x1, max(0.8, width), fill=color, alpha=alpha)

    def vline(self, x, y1, y2, color="#CFC7B8", width=1.0, alpha=None) -> None:
        self.rect(x, y1, max(0.8, width), y2 - y1, fill=color, alpha=alpha)

    # ------------------------------------------------------------------ 文字
    def _run_xml(self, text: str, size: float, color: str, bold: bool, italic: bool, font: str, spacing: float | None) -> str:
        attrs = f'lang="zh-CN" sz="{int(round(size * 100))}" b="{1 if bold else 0}" i="{1 if italic else 0}" dirty="0"'
        if spacing is not None:
            attrs += f' spc="{int(round(spacing * 100))}"'
        return (
            f"<a:r><a:rPr {attrs}><a:solidFill>{_color(color)}</a:solidFill>"
            f'<a:latin typeface="{_esc(font)}"/><a:ea typeface="{_esc(font)}"/><a:cs typeface="{_esc(font)}"/></a:rPr>'
            f"<a:t>{_esc(text)}</a:t></a:r>"
        )

    def paragraphs(self, x, y, w, h, paras: list[dict], align: str = "l", valign: str = "t",
                   line_spacing: float = 1.15, space_after: float = 0, font: str = FONT,
                   margins: tuple[float, float, float, float] = (0, 0, 0, 0)) -> None:
        sid = self._nid()
        anchor = {"t": "t", "ctr": "ctr", "m": "ctr", "b": "b", "bottom": "b"}.get(valign, "t")
        body_ps = []
        for i, p in enumerate(paras):
            if isinstance(p, str):
                p = {"text": p}
            p_align = {"l": "l", "left": "l", "ctr": "ctr", "center": "ctr", "r": "r", "right": "r", "just": "just"}.get(p.get("align", align), "l")
            p_ls = float(p.get("line_spacing", line_spacing))
            p_after = float(p.get("space_after", space_after))
            p_before = float(p.get("space_before", 0))
            ppr = f'<a:pPr algn="{p_align}"><a:lnSpc><a:spcPct val="{int(p_ls * 100000)}"/></a:lnSpc>'
            if p_before:
                ppr += f'<a:spcBef><a:spcPts val="{int(p_before * 100)}"/></a:spcBef>'
            if p_after:
                ppr += f'<a:spcAft><a:spcPts val="{int(p_after * 100)}"/></a:spcAft>'
            ppr += "</a:pPr>"
            size = float(p.get("size", 14))
            color = p.get("color", "#1E2B29")
            bold = bool(p.get("bold", False))
            italic = bool(p.get("italic", False))
            spacing = p.get("char_spacing")
            runs = []
            if p.get("runs"):
                for r in p["runs"]:
                    runs.append(self._run_xml(r["text"], float(r.get("size", size)), r.get("color", color),
                                              bool(r.get("bold", bold)), bool(r.get("italic", italic)),
                                              r.get("font", p.get("font", font)), r.get("char_spacing", spacing)))
            else:
                txt = str(p.get("text", ""))
                if txt == "":
                    runs.append(f'<a:endParaRPr lang="zh-CN" sz="{int(round(size * 100))}" dirty="0"/>')
                else:
                    runs.append(self._run_xml(txt, size, color, bold, italic, p.get("font", font), spacing))
            body_ps.append(f"<a:p>{ppr}{''.join(runs)}</a:p>")
        if not body_ps:
            body_ps.append('<a:p><a:endParaRPr lang="zh-CN"/></a:p>')
        l, t, r, b = margins

        def emu_in(v):
            return int(round(float(v) * 12700))

        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="Text {sid}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" lIns="{emu_in(l)}" tIns="{emu_in(t)}" rIns="{emu_in(r)}" bIns="{emu_in(b)}" '
            f'anchor="{anchor}" anchorCtr="0" rtlCol="0"><a:spAutoFit/></a:bodyPr><a:lstStyle/>{"".join(body_ps)}</p:txBody></p:sp>'
        )

    def text(self, x, y, w, h, text: str, size: float = 14, color: str = "#1E2B29", bold: bool = False,
             align: str = "l", valign: str = "t", line_spacing: float = 1.15, space_after: float = 0,
             font: str = FONT, italic: bool = False, char_spacing: float | None = None,
             margins: tuple[float, float, float, float] = (0, 0, 0, 0)) -> None:
        lines = str(text).split("\n")
        paras = [{"text": ln, "size": size, "color": color, "bold": bold, "italic": italic, "char_spacing": char_spacing} for ln in lines]
        self.paragraphs(x, y, w, h, paras, align=align, valign=valign, line_spacing=line_spacing, space_after=space_after, font=font, margins=margins)

    # ------------------------------------------------------------------ 图片
    def image(self, path: str | Path, x, y, w, h, line: str | None = None, line_w: float = 0.75) -> None:
        sid = self._nid()
        media_name = self.pptx._register_media(Path(path))
        rid = f"rId{len(self.images) + 1}"
        self.images.append((rid, media_name))
        ln = _ln_xml(line, line_w) if line else "<a:ln><a:noFill/></a:ln>"
        self.shapes.append(
            f'<p:pic><p:nvPicPr><p:cNvPr id="{sid}" name="Picture {sid}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{ln}</p:spPr></p:pic>'
        )

    def to_xml(self) -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            f'<p:cSld><p:bg><p:bgPr><a:solidFill>{_color(self.bg)}</a:solidFill><a:effectLst/></p:bgPr></p:bg>'
            '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            f'{"".join(self.shapes)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        )


class Pptx:
    def __init__(self, title: str = "建筑概念方案设计", author: str = "ARCH Concept Design", subject: str = ""):
        self.title = title
        self.author = author
        self.subject = subject
        self.slides: list[Slide] = []
        self.media: dict[str, str] = {}  # source path -> media name
        self.media_files: list[tuple[str, Path]] = []

    def _register_media(self, path: Path) -> str:
        key = str(path.resolve())
        if key not in self.media:
            ext = path.suffix.lower().lstrip(".")
            if ext == "jpg":
                ext = "jpeg"
            name = f"image{len(self.media) + 1}.{ext}"
            self.media[key] = name
            self.media_files.append((name, path))
        return self.media[key]

    def add_slide(self, bg: str = "#F4F0E8") -> Slide:
        s = Slide(self, bg, len(self.slides) + 1)
        self.slides.append(s)
        return s

    # ------------------------------------------------------------------ 打包
    def _theme_xml(self) -> str:
        accents = ["B65C38", "5F7F72", "C29A58", "5E8094", "8A7650", "7E93A6"]
        clr = (
            '<a:clrScheme name="ArchConcept">'
            '<a:dk1><a:srgbClr val="1E2B29"/></a:dk1><a:lt1><a:srgbClr val="FDFBF7"/></a:lt1>'
            '<a:dk2><a:srgbClr val="34433F"/></a:dk2><a:lt2><a:srgbClr val="F4F0E8"/></a:lt2>'
            + "".join(f'<a:accent{i + 1}><a:srgbClr val="{c}"/></a:accent{i + 1}>' for i, c in enumerate(accents))
            + '<a:hlink><a:srgbClr val="5E8094"/></a:hlink><a:folHlink><a:srgbClr val="8A7650"/></a:folHlink></a:clrScheme>'
        )
        font = (
            f'<a:fontScheme name="ArchConcept"><a:majorFont><a:latin typeface="{FONT}"/><a:ea typeface="{FONT}"/><a:cs typeface="{FONT}"/></a:majorFont>'
            f'<a:minorFont><a:latin typeface="{FONT}"/><a:ea typeface="{FONT}"/><a:cs typeface="{FONT}"/></a:minorFont></a:fontScheme>'
        )
        fill = '<a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        ln = (
            '<a:lnStyleLst>'
            '<a:ln w="6350" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>'
            '<a:ln w="12700" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>'
            '<a:ln w="19050" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>'
            '</a:lnStyleLst>'
        )
        eff = '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        bg = '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>'
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="ArchConcept">'
            f'<a:themeElements>{clr}{font}<a:fmtScheme name="ArchConcept">{fill}{ln}{eff}{bg}</a:fmtScheme></a:themeElements>'
            '<a:objectDefaults/><a:extraClrSchemeLst/></a:theme>'
        )

    def _master_xml(self) -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="F4F0E8"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
            '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            '</p:spTree></p:cSld>'
            '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
            'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
            '<p:txStyles>'
            '<p:titleStyle><a:lvl1pPr algn="l"><a:defRPr sz="2400"><a:solidFill><a:srgbClr val="1E2B29"/></a:solidFill></a:defRPr></a:lvl1pPr></p:titleStyle>'
            '<p:bodyStyle><a:lvl1pPr algn="l"><a:defRPr sz="1400"><a:solidFill><a:srgbClr val="34433F"/></a:solidFill></a:defRPr></a:lvl1pPr></p:bodyStyle>'
            '<p:otherStyle><a:lvl1pPr algn="l"><a:defRPr sz="1200"><a:solidFill><a:srgbClr val="34433F"/></a:solidFill></a:defRPr></a:lvl1pPr></p:otherStyle>'
            '</p:txStyles></p:sldMaster>'
        )

    def _layout_xml(self) -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
            '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
        )

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        n = len(self.slides)
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        content = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
            '<Default Extension="xml" ContentType="application/xml"/>',
            '<Default Extension="png" ContentType="image/png"/>',
            '<Default Extension="jpeg" ContentType="image/jpeg"/>',
            '<Default Extension="jpg" ContentType="image/jpeg"/>',
            '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
            '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
            '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
            '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
            '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
            '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
        ]
        for i in range(1, n + 1):
            content.append(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
        content.append("</Types>")

        pres_sld_ids = "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, n + 1))
        presentation = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            f'<p:sldIdLst>{pres_sld_ids}</p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000" type="screen16x9"/>'
            '<p:notesSz cx="6858000" cy="9144000"/>'
            '<p:defaultTextStyle><a:defPPr><a:defRPr lang="zh-CN"/></a:defPPr></p:defaultTextStyle>'
            '</p:presentation>'
        )
        pres_rels = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        ]
        for i in range(1, n + 1):
            pres_rels.append(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>')
        pres_rels.append(
            f'<Relationship Id="rId{n + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>'
            f'<Relationship Id="rId{n + 3}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>'
            f'<Relationship Id="rId{n + 4}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>'
            "</Relationships>"
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            "</Relationships>"
        )
        master_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
            "</Relationships>"
        )
        layout_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
            "</Relationships>"
        )
        core = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{_esc(self.title)}</dc:title><dc:subject>{_esc(self.subject)}</dc:subject>'
            f'<dc:creator>{_esc(self.author)}</dc:creator><cp:lastModifiedBy>{_esc(self.author)}</cp:lastModifiedBy>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified></cp:coreProperties>'
        )
        app = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
            'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
            f'<Application>ARCH Concept Design Skill</Application><PresentationFormat>宽屏</PresentationFormat>'
            f'<Slides>{n}</Slides><Company>{_esc(self.author)}</Company><AppVersion>16.0000</AppVersion></Properties>'
        )
        pres_props = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:presentationPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>'
        )
        view_props = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:viewPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:normalViewPr><p:restoredLeft sz="15620"/><p:restoredTop sz="94660"/></p:normalViewPr>'
            '<p:slideViewPr><p:cSldViewPr><p:cViewPr varScale="1"><p:scale><a:sx n="100" d="100"/><a:sy n="100" d="100"/></p:scale>'
            '<p:origin x="0" y="0"/></p:cViewPr><p:guideLst/></p:cSldViewPr></p:slideViewPr></p:viewPr>'
        )
        table_styles = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'
        )

        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            def put(name: str, data: str | bytes):
                if isinstance(data, str):
                    data = data.encode("utf-8")
                z.writestr(name, data)

            put("[Content_Types].xml", "".join(content))
            put("_rels/.rels", root_rels)
            put("docProps/core.xml", core)
            put("docProps/app.xml", app)
            put("ppt/presentation.xml", presentation)
            put("ppt/_rels/presentation.xml.rels", "".join(pres_rels))
            put("ppt/presProps.xml", pres_props)
            put("ppt/viewProps.xml", view_props)
            put("ppt/tableStyles.xml", table_styles)
            put("ppt/theme/theme1.xml", self._theme_xml())
            put("ppt/slideMasters/slideMaster1.xml", self._master_xml())
            put("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
            put("ppt/slideLayouts/slideLayout1.xml", self._layout_xml())
            put("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
            for i, slide in enumerate(self.slides, start=1):
                put(f"ppt/slides/slide{i}.xml", slide.to_xml())
                rels = [
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
                    '<Relationship Id="rIdLayout" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
                ]
                for rid, mname in slide.images:
                    rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{mname}"/>')
                rels.append("</Relationships>")
                put(f"ppt/slides/_rels/slide{i}.xml.rels", "".join(rels))
            for name, src in self.media_files:
                z.write(src, f"ppt/media/{name}")
        return path


def validate_pptx(path: str | Path) -> dict:
    """基础校验：ZIP 完整性、XML 可解析、关键部件存在、每页至少 1 个形状。"""
    import xml.etree.ElementTree as ET
    path = Path(path)
    report = {"ok": True, "slides": 0, "media": 0, "errors": []}
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            if bad:
                report["errors"].append(f"ZIP 损坏：{bad}")
            names = set(z.namelist())
            required = ["[Content_Types].xml", "_rels/.rels", "ppt/presentation.xml", "ppt/slideMasters/slideMaster1.xml",
                        "ppt/slideLayouts/slideLayout1.xml", "ppt/theme/theme1.xml"]
            for req in required:
                if req not in names:
                    report["errors"].append(f"缺少部件：{req}")
            for name in names:
                if name.endswith(".xml") or name.endswith(".rels"):
                    try:
                        ET.fromstring(z.read(name))
                    except Exception as exc:
                        report["errors"].append(f"XML 解析失败 {name}: {exc}")
            slides = [n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
            report["slides"] = len(slides)
            report["media"] = len([n for n in names if n.startswith("ppt/media/")])
            for i in range(1, len(slides) + 1):
                root = ET.fromstring(z.read(f"ppt/slides/slide{i}.xml"))
                sp = root.findall(".//{http://schemas.openxmlformats.org/presentationml/2006/main}sp")
                pic = root.findall(".//{http://schemas.openxmlformats.org/presentationml/2006/main}pic")
                if not sp and not pic:
                    report["errors"].append(f"第 {i} 页为空")
    except Exception as exc:
        report["errors"].append(f"无法读取 PPTX：{exc}")
    report["ok"] = not report["errors"]
    return report
