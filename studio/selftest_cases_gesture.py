# -*- coding: utf-8 -*-
"""触屏手势与横屏适配：单指竖滑翻页、单指横拖平移、双指缩放，横屏画布进屏（自检用例分区）。"""
from __future__ import annotations

from .paths import WEB_DIR
from .selftest_support import Ctx


def part_gesture(ctx: Ctx) -> None:
    check = ctx.check
    print("4z. 触屏手势与横屏：单指竖滑翻页、横拖平移、双指缩放，横屏画布进屏")
    board = (WEB_DIR / "board.js").read_text(encoding="utf-8")
    bind = (WEB_DIR / "board_bind.js").read_text(encoding="utf-8")
    mobile_css = (WEB_DIR / "board_mobile.css").read_text(encoding="utf-8")
    ux = (WEB_DIR / "board_ux.js").read_text(encoding="utf-8")

    check("双指捏合缩放已实现", 'mode: "pinch"' in board and "startPinch" in board, "")
    check("捏合以两指中点为锚点缩放", "wx * z" in board or "wx*z" in board, "")
    check("手机上单指竖滑改为翻页面", "window.scrollBy" in board and "d.scroll" in board, "")
    check("手机上单指横拖只平移画布", "S.boardView.tx = d.tx + dx" in board, "")
    check("平移只跟按下的那根手指", "pid: ev.pointerId" in bind and "ev.pointerId !== d.pid" in board, "")
    check("画布保留 touch-action:none，双指才不会被浏览器吞掉",
          "touch-action: none" in mobile_css and ".board-stage" in mobile_css, "")
    check("横屏专项：矮屏压缩占位并给画布定高",
          "@media (max-height: 480px) and (orientation: landscape)" in mobile_css
          and "calc(100vh - 168px)" in mobile_css, "")
    check("窄屏才显示触摸手势提示", ".guide-touch" in mobile_css and "guide-touch" in ux, "")
    check("卡片多时给性能提示", "perfHintHtml" in ux and "80" in ux, "")
