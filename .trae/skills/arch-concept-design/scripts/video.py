"""方案演示视频：用 Pillow 合成画面与字幕，调用本机 ffmpeg 输出 1920×1080 MP4；失败时降级为 GIF + HTML。"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path

from common import fmt_int, fmt_pct, init_project, now_iso, read_json, set_phase, write_json, write_text
from palettes import get_palette
from render import find_ffmpeg

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except Exception:  # pragma: no cover
    Image = None

VW, VH = 1920, 1080
FPS = 24
SRC_W, SRC_H = 2112, 1188


def _find_font(bold: bool = False) -> str | None:
    names = ["msyhbd.ttc", "msyh.ttc", "simhei.ttf", "simsun.ttc", "Deng.ttf"] if bold else ["msyh.ttc", "simhei.ttf", "simsun.ttc", "Deng.ttf"]
    for n in names:
        for base in (Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts"), Path("/System/Library/Fonts")):
            p = base / n
            if p.exists():
                return str(p)
    return None


_FONT_CACHE: dict[tuple[int, bool], object] = {}


def font(size: int, bold: bool = False):
    key = (int(size), bool(bold))
    if key not in _FONT_CACHE:
        path = _find_font(bold)
        if path:
            try:
                _FONT_CACHE[key] = ImageFont.truetype(path, int(size))
            except Exception:
                _FONT_CACHE[key] = ImageFont.load_default()
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    iw, ih = img.size
    sc = max(w / iw, h / ih)
    nw, nh = int(iw * sc + 0.5), int(ih * sc + 0.5)
    im = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - w) // 2
    top = (nh - h) // 2
    return im.crop((left, top, left + w, top + h))


def _fit_contain(img: Image.Image, w: int, h: int, bg: tuple[int, int, int]) -> Image.Image:
    canvas = Image.new("RGB", (w, h), bg)
    iw, ih = img.size
    sc = min((w - 48) / iw, (h - 48) / ih)
    nw, nh = max(1, int(iw * sc)), max(1, int(ih * sc))
    im = img.resize((nw, nh), Image.LANCZOS)
    canvas.paste(im, ((w - nw) // 2, (h - nh) // 2))
    return canvas


def _wrap(draw, text: str, f, maxw: int) -> list[str]:
    out, cur = [], ""
    for ch in str(text):
        if ch == "\n":
            out.append(cur)
            cur = ""
            continue
        if cur and draw.textlength(cur + ch, font=f) > maxw:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _dark_gradient(w: int, h: int, top=(16, 22, 21), bottom=(28, 38, 36)) -> Image.Image:
    base = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(base)
    t = _hex("#%02X%02X%02X" % top)
    b = _hex("#%02X%02X%02X" % bottom)
    for y in range(h):
        f = y / max(1, h - 1)
        col = tuple(int(t[i] + (b[i] - t[i]) * f) for i in range(3))
        d.line([(0, y), (w, y)], fill=col)
    return base


def _draw_chip(draw, x, y, label, fill, text_col="#FFFFFF", size=24, pad=18):
    f = font(size, True)
    tw = draw.textlength(label, font=f)
    h = size + 22
    draw.rounded_rectangle([x, y, x + tw + pad * 2, y + h], radius=h / 2, fill=fill)
    draw.text((x + pad, y + 8), label, font=f, fill=text_col)
    return tw + pad * 2


# ---------------------------------------------------------------------------
# 片头 / 数据卡 / 片尾
# ---------------------------------------------------------------------------
def title_card(project: str, d: dict, pal: dict) -> Image.Image:
    bg = _dark_gradient(VW, VH, (20, 28, 27), (32, 44, 42))
    img = bg.copy()
    dr = ImageDraw.Draw(img, "RGBA")
    accent = _hex(pal["accent"])
    soft = _hex(pal["accent2"])
    # 装饰几何
    dr.ellipse([1280, -260, 2210, 670], fill=(*accent, 36))
    dr.ellipse([1480, 280, 2080, 880], outline=(*soft, 70), width=3)
    dr.rectangle([110, 116, 122, 820], fill=accent)
    dr.text((156, 128), f"{project} ｜ 概念方案设计", font=font(30), fill=(196, 205, 198))
    dr.text((156, 212), f"方案 {d['id']}", font=font(46, True), fill=_hex(pal["accent_soft"]))
    dr.text((156, 280), d["name"], font=font(132, True), fill=(247, 243, 234))
    dr.text((160, 448), d.get("subtitle", ""), font=font(42, True), fill=_hex(pal["accent_soft"]))
    tag = d.get("tagline", "")
    lines = _wrap(dr, tag, font(32), 1180)
    for i, ln in enumerate(lines[:2]):
        dr.text((160, 528 + i * 46), ln, font=font(32), fill=(208, 214, 206))
    # 右侧大字水印
    dr.text((1548, 296), d["id"], font=font(356, True), fill=(*accent, 58))
    # 底部指标
    st = d["stats"]
    y = 840
    dr.line([(160, y - 26), (VW - 160, y - 26)], fill=(90, 104, 98), width=2)
    items = [(fmt_int(st["gfa_above_sqm"]) + " ㎡", "地上计容"), (f"{st['far_actual']:.2f}", "容积率"),
             (fmt_pct(st["coverage_ratio"]), "建筑密度"), (fmt_pct(st["green_ratio_est"]), "绿地率"),
             (f"{st['max_height_m']:.1f}m / {st['max_floors']}F", "高度 / 层数"), (str(st["parking_provided"]), "机动车位")]
    x = 160
    for val, lab in items:
        dr.text((x, y), val, font=font(34, True), fill=(247, 243, 234))
        dr.text((x, y + 48), lab, font=font(22), fill=(158, 170, 163))
        x += 260
    dr.text((VW - 160, 1012), "概念方案 · 动画演示", font=font(24), fill=(150, 164, 156), anchor="ra")
    return img


def kpi_card(project: str, d: dict, pal: dict) -> Image.Image:
    img = _dark_gradient(VW, VH, (22, 30, 29), (33, 45, 43))
    dr = ImageDraw.Draw(img, "RGBA")
    accent = _hex(pal["accent"])
    st = d["stats"]
    comp = d.get("compliance", {})
    dr.rectangle([100, 96, 110, 220], fill=accent)
    dr.text((134, 100), "指标与合规校核", font=font(66, True), fill=(247, 243, 234))
    dr.text((136, 190), f"方案 {d['id']} · {d['name']} ｜ {project}", font=font(27), fill=(176, 188, 180))
    # KPI 网格
    cards = [
        ("地上计容面积", fmt_int(st["gfa_above_sqm"]) + " ㎡", "≤ " + fmt_int(d.get("_gfa_target", st["gfa_above_sqm"])) + " ㎡"),
        ("容积率", f"{st['far_actual']:.2f}", "≤ " + str(d.get("_far_max", st["far_actual"]))),
        ("建筑密度", fmt_pct(st["coverage_ratio"]), "≤ " + fmt_pct(d.get("_coverage_max", st["coverage_ratio"]))),
        ("绿地率（估算）", fmt_pct(st["green_ratio_est"]), "≥ " + fmt_pct(d.get("_green_min", 0.32))),
        ("建筑高度 / 层数", f"{st['max_height_m']:.1f}m / {st['max_floors']}F", "≤ " + str(d.get("_height_limit", 36)) + "m"),
        ("机动车位", f"{st['parking_provided']} 辆", "需求 " + str(st["parking_demand"]) + " 辆"),
    ]
    gx, gy, cw, ch, gap = 100, 270, 552, 172, 26
    for i, (lab, val, tgt) in enumerate(cards):
        cx = gx + (i % 3) * (cw + gap)
        cy = gy + (i // 3) * (ch + 22)
        dr.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=12, fill=(38, 51, 48, 255), outline=(70, 86, 81, 255), width=2)
        dr.text((cx + 26, cy + 22), lab, font=font(24), fill=(166, 180, 172))
        dr.text((cx + 26, cy + 62), val, font=font(46, True), fill=(247, 243, 234))
        dr.text((cx + 26, cy + 126), tgt, font=font(21), fill=_hex(pal["accent_soft"]))
    # 合规条
    by = 690
    dr.rounded_rectangle([100, by, VW - 100, by + 132], radius=12, fill=(36, 49, 46, 255), outline=(76, 94, 88, 255), width=2)
    overall = comp.get("overall_label", "通过（含提示项）")
    dr.text((130, by + 24), "合规校核", font=font(24), fill=(166, 180, 172))
    dr.text((130, by + 62), overall, font=font(40, True), fill=(247, 243, 234))
    cnt = comp.get("counts", {})
    dr.text((640, by + 70), f"通过 {cnt.get('pass', 0)} 项 ｜ 提示 {cnt.get('warn', 0)} 项 ｜ 不满足 {cnt.get('fail', 0)} 项", font=font(27), fill=(196, 208, 200))
    score = comp.get("score_10", 0)
    dr.text((VW - 150, by + 30), f"{score:.2f}", font=font(58, True), fill=_hex(pal["accent"]), anchor="ra")
    dr.text((VW - 150, by + 96), "合规得分 / 10", font=font(20), fill=(166, 180, 172), anchor="ra")
    # 底部小字
    dr.text((100, 858), "· 首层 4.5m + 标准层 4.2m + 女儿墙 0.9m ｜ 地下车库按 34㎡/车位估算 ｜ 绿地率不含屋顶绿化", font=font(22), fill=(150, 164, 156))
    for i, p in enumerate(d.get("program_allocation", [])[:5]):
        x = 100 + i * 350
        dr.text((x, 904), p["name"], font=font(22), fill=(190, 202, 194))
        dr.text((x, 936), f"{fmt_int(p['area_sqm'])}㎡ · {p['ratio'] * 100:.0f}%", font=font(20), fill=(140, 154, 147))
    return img


def end_card(project: str, d: dict, pal: dict, index_text: str = "") -> Image.Image:
    img = _dark_gradient(VW, VH, (20, 27, 26), (31, 42, 40))
    dr = ImageDraw.Draw(img, "RGBA")
    accent = _hex(pal["accent"])
    dr.rectangle([110, 152, 124, 640], fill=accent)
    dr.text((170, 150), project, font=font(38), fill=(182, 194, 186))
    dr.text((166, 230), "让设计回到生活", font=font(104, True), fill=(247, 243, 234))
    dr.text((170, 386), f"方案 {d['id']} · {d['name']} — {d.get('subtitle', '')}", font=font(44), fill=_hex(pal["accent_soft"]))
    lines = _wrap(dr, d.get("recommendation", ""), font(28), 1420)
    for i, ln in enumerate(lines[:2]):
        dr.text((170, 480 + i * 44), ln, font=font(28), fill=(196, 206, 198))
    dr.line([(170, 760), (VW - 170, 760)], fill=(90, 104, 98), width=2)
    dr.text((170, 800), "本片为建筑概念方案阶段的程序化示意动画，体量、立面、景观与效果均为概念表达。", font=font(27), fill=(160, 173, 166))
    dr.text((170, 848), "不替代正式报规、消防审查、日照分析、交通评估与施工图设计。", font=font(27), fill=(160, 173, 166))
    dr.text((VW - 170, 990), "ARCH CONCEPT DESIGN · 概念方案演示", font=font(22), fill=(128, 142, 135), anchor="ra")
    if index_text:
        dr.text((170, 990), index_text, font=font(22), fill=(128, 142, 135))
    return img


# ---------------------------------------------------------------------------
# 图像页与叠加层
# ---------------------------------------------------------------------------
def _prepare_source(path: Path, mode: str, pal: dict) -> Image.Image:
    src = Image.open(path).convert("RGB")
    bg = _hex(pal["paper"])
    if mode == "contain":
        return _fit_contain(src, SRC_W, SRC_H, bg)
    return _cover(src, SRC_W, SRC_H)


_OVERLAY_CACHE: dict[tuple, Image.Image] = {}


def _overlay(tag: str, title: str, sub: str, pal: dict, brand: str) -> Image.Image:
    key = (tag, title, sub, pal["accent"], brand)
    if key in _OVERLAY_CACHE:
        return _OVERLAY_CACHE[key]
    ov = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    # 底部渐变遮罩
    for y in range(760, VH):
        t = (y - 760) / (VH - 760)
        a = int(215 * (t ** 1.55))
        dr.line([(0, y), (VW, y)], fill=(16, 21, 20, a))
    # 顶部品牌
    dr.rectangle([56, 42, 64, 78], fill=_hex(pal["accent"]))
    dr.text((78, 44), brand, font=font(24), fill=(245, 241, 232))
    # 左下文字
    accent = _hex(pal["accent"])
    cw = _draw_chip(dr, 68, 902, tag, accent, "#FFFFFF", 21, 16)
    dr.text((68, 962), title, font=font(50, True), fill=(250, 247, 240))
    dr.text((70, 1028), sub, font=font(23), fill=(210, 219, 212))
    dr.text((VW - 64, 1028), "概念方案效果示意 · 非实景表现", font=font(20), fill=(184, 196, 188), anchor="ra")
    _OVERLAY_CACHE[key] = ov
    return ov


def _compose_frame(src: Image.Image, progress_local: float, zoom0: float, zoom1: float, pan_x: float, pan_y: float, overlay: Image.Image) -> Image.Image:
    p = max(0.0, min(1.0, progress_local))
    # 平滑缓动
    e = p * p * (3 - 2 * p)
    z = zoom0 + (zoom1 - zoom0) * e
    cw, ch = SRC_W / z, SRC_H / z
    cx = SRC_W / 2 + pan_x * SRC_W * (e - 0.5) * 0.035
    cy = SRC_H / 2 + pan_y * SRC_H * (e - 0.5) * 0.035
    x0 = max(0.0, min(SRC_W - cw, cx - cw / 2))
    y0 = max(0.0, min(SRC_H - ch, cy - ch / 2))
    frame = src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((VW, VH), Image.BICUBIC).convert("RGBA")
    frame.alpha_composite(overlay)
    return frame.convert("RGB")


def _draw_progress(img: Image.Image, global_p: float, accent: str) -> Image.Image:
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, VH - 5, VW, VH], fill=(214, 210, 202))
    dr.rectangle([0, VH - 5, int(VW * max(0.0, min(1.0, global_p))), VH], fill=_hex(accent))
    return img


# ---------------------------------------------------------------------------
# 视频合成
# ---------------------------------------------------------------------------
def _build_slides(root: Path, analysis: dict, d: dict, pal: dict) -> list[dict]:
    did = d["id"]
    base = root / "directions" / did
    man = read_json(base / "manifest.json") if (base / "manifest.json").exists() else {}
    sheets = {s["key"]: base / s["file_png"] for s in man.get("sheets", [])}
    renders = {r["key"]: base / r["file_png"] for r in man.get("renderings", [])}
    diag = root / "directions" / did / "diagrams" / "concept_generation.png"
    proj = analysis["meta"]["project_name"]
    arch_pal = pal
    dd = dict(d)
    dd["_gfa_target"] = analysis["indicators"]["gfa_target_sqm"]
    dd["_far_max"] = analysis["indicators"]["far_max"]
    dd["_coverage_max"] = analysis["indicators"]["coverage_max"]
    dd["_green_min"] = analysis["indicators"]["green_min"]
    dd["_height_limit"] = analysis["indicators"]["height_limit_m"]

    slides: list[dict] = []
    slides.append({"kind": "card", "image": title_card(proj, d, pal), "duration": 3.2, "label": "片头"})
    if diag.exists():
        slides.append({"kind": "image", "path": diag, "mode": "contain", "duration": 4.4,
                       "tag": f"方案 {did} · 设计生成", "title": f"{did} {d['name']}：从条件到空间", "sub": d.get("tagline", ""),
                       "zoom": (1.0, 1.035), "pan": (0, 0)})
    specs = [
        (renders.get("axo_01_se"), "cover", 4.2, "场地鸟瞰 · 东南视角", "体量、景观与城市界面整体关系", (1.03, 1.11), (0.2, -0.2)),
        (sheets.get("site_plan"), "contain", 4.0, "总平面图", "总图布局 · 交通组织 · 景观结构 · 技术指标", (1.0, 1.035), (0, 0)),
        (sheets.get("floor_1"), "contain", 3.8, "首层平面图", "城市客厅 · 公共功能 · 入口与庭院渗透", (1.0, 1.04), (0, 0)),
        (sheets.get("elevation_south"), "contain", 3.6, "南立面图", "城市主界面 · 基座—标准段—冠部", (1.0, 1.035), (0, 0)),
        (sheets.get("section_1-1"), "contain", 3.6, "1-1 剖面图", "地上地下空间关系 · 庭院尺度 · 地下车库", (1.0, 1.035), (0, 0)),
        (renders.get("rendering_01_entrance"), "cover", 3.8, "主入口广场 · 人视", "城市界面与公共客厅", (1.03, 1.11), (0.15, -0.15)),
        (renders.get("rendering_02_courtyard"), "cover", 3.8, "中央庭院 · 人视", "院落 / 街巷中的日常", (1.04, 1.12), (-0.1, -0.1)),
        (renders.get("rendering_03_signature"), "cover", 4.0, "标志场景 · 人视", "滨水 / 露台 / 夜市的场所时刻", (1.03, 1.11), (0.15, 0.1)),
    ]
    for i, (path, mode, dur, title, sub, zoom, pan) in enumerate(specs):
        if path and Path(path).exists():
            slides.append({"kind": "image", "path": Path(path), "mode": mode, "duration": dur,
                           "tag": f"方案 {did} · {title.split(' · ')[0]}", "title": title, "sub": sub, "zoom": zoom, "pan": pan})
    slides.append({"kind": "card", "image": kpi_card(proj, dd, arch_pal), "duration": 4.0, "label": "指标与合规"})
    slides.append({"kind": "card", "image": end_card(proj, d, pal, f"{proj} · 方案 {did}"), "duration": 2.8, "label": "片尾"})
    return slides


def encode_film(slides: list[dict], out_mp4: Path, fps: int = FPS, progress=None) -> dict:
    if Image is None:
        raise RuntimeError("未安装 Pillow，无法合成视频帧。")
    ffmpeg = find_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    prepared = []
    for s in slides:
        item = dict(s)
        if s["kind"] == "image":
            item["src"] = _prepare_source(Path(s["path"]), s.get("mode", "cover"), {"paper": s.get("paper_bg", "#F5F0E6")})
            item["overlay"] = _overlay(s["tag"], s["title"], s["sub"], {"accent": s.get("accent", "#B9643C")}, s.get("brand", ""))
        prepared.append(item)
    total_frames = int(round(sum(s["duration"] for s in slides) * fps))
    info = {"fps": fps, "duration": round(total_frames / fps, 2), "frames": total_frames, "codec": None, "format": "mp4"}

    def frames():
        idx = 0
        for s in prepared:
            n = max(1, int(round(s["duration"] * fps)))
            for k in range(n):
                lp = k / max(1, n - 1)
                gp = idx / max(1, total_frames - 1)
                if s["kind"] == "card":
                    img = s["image"].copy()
                else:
                    ac = s.get("accent", "#B9643C")
                    img = _compose_frame(s["src"], lp, s["zoom"][0], s["zoom"][1], s["pan"][0], s["pan"][1], s["overlay"])
                img = _draw_progress(img, gp, s.get("progress_color", "#B9643C"))
                yield img
                idx += 1

    def run_ffmpeg(codec: str, extra: list[str]) -> bool:
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VW}x{VH}", "-r", str(fps), "-i", "-",
               "-c:v", codec, *extra, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except Exception:
            return False
        try:
            for i, im in enumerate(frames()):
                proc.stdin.write(im.tobytes())
                if progress and i % 120 == 0:
                    progress(i, total_frames)
            proc.stdin.close()
            _, err = proc.communicate(timeout=120)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
            return False
        if proc.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 5000:
            return False
        return True

    ok = False
    if ffmpeg:
        for codec, extra in (("libopenh264", ["-b:v", "6000000", "-maxrate", "8000000", "-bufsize", "10000000"]),
                             ("mpeg4", ["-q:v", "3", "-b:v", "7000000"])):
            if run_ffmpeg(codec, extra):
                info["codec"] = codec
                ok = True
                break
    if ok:
        return info

    # 降级：GIF
    gif_path = out_mp4.with_suffix(".gif")
    gif_frames = []
    step = max(1, int(round(fps / 10)))
    for i, im in enumerate(frames()):
        if i % step == 0:
            gif_frames.append(im.resize((960, 540), Image.LANCZOS))
    if gif_frames:
        gif_frames[0].save(gif_path, save_all=True, append_images=gif_frames[1:], duration=int(1000 * step / fps), loop=0)
    info["codec"] = None
    info["format"] = "gif"
    return info


def generate_film(project_dir: str | Path, only: list[str] | None = None, progress=None) -> dict:
    root = init_project(project_dir)
    a_file = root / "analysis" / "brief_analysis.json"
    if not a_file.exists():
        raise FileNotFoundError("缺少任务书解析结果，请先完成 parse/design/draw。")
    analysis = read_json(a_file)
    out = {}
    for dfile in sorted((root / "directions").glob("*/direction.json")):
        did = dfile.parent.name
        if only and did not in only:
            continue
        d = read_json(dfile)
        pal = get_palette(d["archetype"])
        if progress:
            progress(f"开始合成方案 {did} 演示视频")
        slides = _build_slides(root, analysis, d, pal)
        # 给叠加层传入方案强调色与项目名
        brand = analysis["meta"]["project_name"] + " ｜ 概念方案设计"
        for s in slides:
            if s["kind"] == "image":
                s["accent"] = pal["accent"]
                s["progress_color"] = pal["accent"]
                s["brand"] = brand
                s["paper_bg"] = pal["paper"]
        # 为避免叠加层缓存错色，提前注册
        film_dir = root / "directions" / did / "film"
        film_dir.mkdir(parents=True, exist_ok=True)
        mp4 = film_dir / "design_film.mp4"
        info = encode_film(slides, mp4, fps=FPS, progress=None)
        actual = mp4 if info["format"] == "mp4" else mp4.with_suffix(".gif")
        # 封面
        poster = film_dir / "poster.jpg"
        try:
            if slides[0]["kind"] == "card":
                slides[0]["image"].save(poster, quality=90)
            elif "src" in slides[0]:
                slides[0]["src"].save(poster, quality=90)
        except Exception:
            pass
        meta = {
            "direction_id": did,
            "name": d["name"],
            "generated_at": now_iso(),
            "duration": info["duration"],
            "fps": info["fps"],
            "codec": info["codec"],
            "format": info["format"],
            "file": f"film/{actual.name}",
            "file_mp4": f"film/design_film.mp4" if actual.exists() else "",
            "poster": "film/poster.jpg",
            "slides": [{"label": s.get("label") or s.get("title"), "duration": s["duration"]} for s in slides],
            "fallback_html": "film/film.html",
            "note": "无音轨；程序化概念示意动画，正式汇报可替换配音/配乐。",
        }
        write_json(film_dir / "film.json", meta)
        # 简易 HTML 播放页
        if actual.suffix == ".mp4":
            body = f'<video src="{actual.name}" poster="poster.jpg" controls autoplay loop playsinline style="width:100%;border-radius:12px"></video>'
        else:
            body = f'<img src="{actual.name}" alt="设计演示动画" style="width:100%;border-radius:12px">'
        write_text(film_dir / "film.html", f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{d['id']} {d['name']} · 设计演示视频</title>
<style>body{{margin:0;background:#1c2422;color:#f4f0e8;font-family:"Microsoft YaHei",sans-serif}}main{{max-width:1100px;margin:0 auto;padding:36px 20px}}h1{{font-size:26px;font-weight:600}}small{{color:#a9b6ae}}</style></head>
<body><main><h1>{analysis['meta']['project_name']} · 方案 {did} {d['name']} · 设计演示视频</h1><p><small>时长约 {info['duration']:.0f} 秒 · {info['format'].upper()} · 概念方案示意</small></p>{body}</main></body></html>""")
        out[did] = meta
        if progress:
            progress(f"方案 {did} 视频完成：{info['duration']:.1f}s, {info['format']}, codec={info['codec']}, {actual.name}")
    set_phase(root, "film", "done", [str(root / "directions" / k / "film" / "film.json") for k in out], f"生成 {len(out)} 个方案演示视频")
    return out


def film_command(args: argparse.Namespace) -> int:
    only = [x.strip().upper() for x in args.directions.split(",")] if getattr(args, "directions", "") else None
    out = generate_film(args.project_dir, only=only, progress=print)
    for did, meta in out.items():
        print(f"方案 {did} {meta['name']}：{meta['duration']:.1f}s · {meta['format']} · {meta['file']}")
    return 0
