"""平面图公共底座：米制坐标到图纸坐标的映射、四至文字缩写与关键公共空间定位。"""
from __future__ import annotations

from svg_kit import rect


# ---------------------------------------------------------------------------
# 坐标映射
# ---------------------------------------------------------------------------
class PlanMap:
    def __init__(self, layout: dict, analysis: dict, context: bool = True, zoom: float = 1.0):
        self.analysis = analysis
        self.site = analysis["site"]
        self.W, self.H = float(self.site["width_m"]), float(self.site["depth_m"])
        has_water = bool(self.site.get("has_water"))
        if context:
            self.xmin = -20.0 if has_water else -14.0
            self.xmax = self.W + 12.0
            self.ymin = -12.0
            self.ymax = self.H + 11.5
        else:
            self.xmin, self.xmax, self.ymin, self.ymax = -2.0, self.W + 2.0, -2.0, self.H + 2.0
        dx, dy, dw, dh = layout["draw"]
        inset = 10
        raw_w, raw_h = self.xmax - self.xmin, self.ymax - self.ymin
        self.s = min((dw - inset * 2) / raw_w, (dh - inset * 2) / raw_h) * zoom
        tw, th = raw_w * self.s, raw_h * self.s
        self.ox = dx + (dw - tw) / 2 - self.xmin * self.s
        self.oy = dy + (dh - th) / 2 + self.ymax * self.s
        self.layout = layout

    def X(self, x: float) -> float:
        return self.ox + x * self.s

    def Y(self, y: float) -> float:
        return self.oy - y * self.s

    def P(self, x: float, y: float) -> tuple[float, float]:
        return self.X(x), self.Y(y)

    def px(self, m: float) -> float:
        return m * self.s

    def rect(self, x: float, y: float, w: float, d: float, **kw) -> str:
        return rect(self.X(x), self.Y(y + d), w * self.s, d * self.s, **kw)

    def scale_label(self) -> str:
        # 96dpi 下 1px≈0.2646mm；反推图纸比例并取整到 50
        denom = 1000.0 / (self.s * 0.2646)
        nice = int(round(denom / 50.0) * 50)
        return f"约 1:{max(100, nice)}"


def short_context(ctx_text: str, default: str) -> str:
    if not ctx_text:
        return default
    s = str(ctx_text).strip()
    # 优先取括号里的道路/地名
    if "（" in s or "(" in s:
        inner = s.replace("(", "（").split("（", 1)[1].split("）", 1)[0]
        for part in inner.replace("，", ",").split(","):
            p = part.strip()
            if any(k in p for k in ("路", "街", "道", "江", "河", "湖", "公园", "绿带", "社区", "站")):
                return p[:14]
    s = s.replace("南侧为", "").replace("北侧为", "").replace("东侧为", "").replace("西侧为", "")
    s = s.replace("南侧", "").replace("北侧", "").replace("东侧", "").replace("西侧", "")
    return (s[:14] or default).strip("，。 ")


def context_texts(analysis: dict) -> dict:
    ctx = analysis["site"].get("context", {})
    return {
        "north": short_context(ctx.get("north", ""), "北侧相邻用地"),
        "south": short_context(ctx.get("south", ""), "城市道路"),
        "east": short_context(ctx.get("east", ""), "城市次干道"),
        "west": short_context(ctx.get("west", ""), "滨水绿带" if analysis["site"].get("has_water") else "相邻用地"),
    }


def block_rects(blocks: list[dict], pad: float = 0.0) -> list[tuple[float, float, float, float]]:
    return [(b["x"] - pad, b["y"] - pad, b["x"] + b["w"] + pad, b["y"] + b["d"] + pad) for b in blocks]


def in_rects(x: float, y: float, rects: list[tuple[float, float, float, float]]) -> bool:
    for x0, y0, x1, y1 in rects:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return True
    return False


def scheme_spaces(direction: dict, analysis: dict) -> dict:
    """根据真实体量计算庭院/水院/街巷等关键公共空间位置。"""
    blocks = {b["id"]: b for b in direction["blocks"]}
    env = direction["massing"]["envelope"]
    site = analysis["site"]
    W, H = float(site["width_m"]), float(site["depth_m"])
    arch = direction["archetype"]
    out: dict = {"arch": arch, "W": W, "H": H, "env": env}
    if arch == "courtyard" and all(k in blocks for k in ("S", "W", "E", "N")):
        s, w, e, n = blocks["S"], blocks["W"], blocks["E"], blocks["N"]
        cx0, cx1 = w["x"] + w["w"] + 1.5, e["x"] - 1.5
        cy0, cy1 = s["y"] + s["d"] + 1.5, n["y"] - 1.5
        out["court"] = {"x": cx0, "y": cy0, "w": cx1 - cx0, "d": cy1 - cy0}
        ww = min(46.0, (cx1 - cx0) * 0.44)
        wd = min(14.0, (cy1 - cy0) * 0.3)
        out["water"] = {"x": (cx0 + cx1) / 2 - ww / 2, "y": (cy0 + cy1) / 2 - wd / 2 + 1.5, "w": ww, "d": wd}
        out["main_entry"] = (s["x"] + s["w"] * 0.5, s["y"])
        out["public_space"] = "中央水院"
    elif arch == "staggered" and all(k in blocks for k in ("P", "S2", "N2")):
        rows_s = [b for b in direction["blocks"] if b["id"] in ("S1", "S2", "S3")]
        rows_n = [b for b in direction["blocks"] if b["id"] in ("N1", "N2", "N3")]
        conn = blocks.get("C")
        sy1 = max(b["y"] + b["d"] for b in rows_s)
        ny0 = min(b["y"] for b in rows_n)
        cx0 = env["x0"] + 6
        cx1 = (conn["x"] - 2.0) if conn else env["x1"] - 10
        out["court"] = {"x": cx0, "y": sy1 + 2.0, "w": cx1 - cx0, "d": ny0 - sy1 - 4.0}
        c = out["court"]
        out["water"] = {"x": c["x"] + c["w"] * 0.12, "y": c["y"] + c["d"] * 0.62, "w": c["w"] * 0.34, "d": max(5.0, c["d"] * 0.15)}
        out["main_entry"] = (blocks["P"]["x"] + blocks["P"]["w"] * 0.5, blocks["P"]["y"])
        out["public_space"] = "中央下沉花园"
    elif arch == "cluster":
        lane = [b for b in direction["blocks"] if b["id"] == "5"]
        east_lane = [b for b in direction["blocks"] if b["id"] == "6"]
        c2 = blocks.get("2")
        x_lane = ((lane[0]["x"] + lane[0]["w"]) + east_lane[0]["x"]) / 2 if lane and east_lane else W * 0.5
        out["main_lane"] = {"x": x_lane - 4.0, "y": 20.0, "w": 8.0, "d": H * 0.72}
        rows = sorted(direction["blocks"], key=lambda b: b["y"])
        south_row = [b for b in direction["blocks"] if b["id"] in ("1", "2", "3")]
        mid_row = [b for b in direction["blocks"] if b["id"] in ("4", "5", "6", "7")]
        north_row = [b for b in direction["blocks"] if b["id"] in ("8", "9", "10")]
        if south_row and mid_row and north_row:
            y1 = (max(b["y"] + b["d"] for b in south_row) + min(b["y"] for b in mid_row)) / 2
            y2 = (max(b["y"] + b["d"] for b in mid_row) + min(b["y"] for b in north_row)) / 2
            out["lanes_ew"] = [y1, y2]
        out["public_space"] = "创意主街"
        out["main_entry"] = (c2["x"] + c2["w"] * 0.5, c2["y"]) if c2 else (W * 0.5, 12.0)
    else:
        out["court"] = {"x": env["x0"] + 8, "y": env["y0"] + 8, "w": (env["x1"] - env["x0"]) - 16, "d": (env["y1"] - env["y0"]) - 16}
        out["main_entry"] = (W * 0.5, env["y0"])
        out["public_space"] = "中央公共空间"
    return out
