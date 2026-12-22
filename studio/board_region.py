"""圈注区域：图片内相对坐标的校验与人话位置说明，供画布、约束、AI 上下文与局部放大共用。"""
from __future__ import annotations


def norm_region(region) -> dict | None:
    """圈注区域：图片内的相对坐标（0~1），四舍五入到三位小数。"""
    if region in (None, "", {}):
        return None
    if not isinstance(region, dict):
        raise ValueError("圈注区域格式不正确")
    vals = {}
    for key in ("x", "y", "w", "h"):
        try:
            vals[key] = round(float(region.get(key)), 3)
        except (TypeError, ValueError):
            raise ValueError("圈注区域需要左上角位置与宽高四个数值")
    if vals["w"] < 0.03 or vals["h"] < 0.03:
        raise ValueError("圈注区域太小，请在图上拖出稍大一点的范围")
    if (vals["x"] < 0 or vals["y"] < 0
            or vals["x"] + vals["w"] > 1.01 or vals["y"] + vals["h"] > 1.01):
        raise ValueError("圈注区域超出图片范围，请重新圈选")
    return vals


def region_phrase(region) -> str:
    """把圈注区域说成人能读的位置，供意见文本、约束与 AI 上下文复用。"""
    r = region if isinstance(region, dict) else {}
    try:
        cx = float(r.get("x", 0)) + float(r.get("w", 0)) / 2
        cy = float(r.get("y", 0)) + float(r.get("h", 0)) / 2
        w, h = float(r.get("w", 0)), float(r.get("h", 0))
    except (TypeError, ValueError):
        return ""
    if w <= 0 or h <= 0:
        return ""
    hx = "左" if cx < 0.34 else ("右" if cx > 0.66 else "中")
    vy = "上" if cy < 0.34 else ("下" if cy > 0.66 else "中")
    return f"（图上的{hx}{vy}区域，约占整幅图宽 {round(w * 100)}%、高 {round(h * 100)}%）"


def region_brief(card: dict) -> str:
    """把圈注区域整理成 AI 回应里的限定说明。"""
    phrase = region_phrase(card.get("region") or {})
    if not phrase:
        return ""
    title = str(card.get("ref_title") or "这张图")
    return (f"用户在这张图上圈选了一块区域：{phrase.strip('（）')}。"
            f"请只针对这块区域说明具体改什么、怎么改，不要扩大到整幅《{title}》。")
