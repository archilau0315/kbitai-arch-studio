"""环境自检：把 V1 环境检查与本机加密、模型配置情况汇总给界面。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from . import crypto, models
from .paths import ARCH_SCRIPT, MODELS_FILE, WEB_DIR, WORKSPACE_ROOT


def run_doctor() -> dict:
    lines = []
    ok = True
    try:
        proc = subprocess.run(
            [sys.executable, str(ARCH_SCRIPT), "doctor"],
            cwd=str(WORKSPACE_ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60,
        )
        lines.append(proc.stdout.strip())
        ok = ok and proc.returncode == 0
    except Exception as exc:  # noqa: BLE001
        ok = False
        lines.append(f"V1 环境检查失败：{exc}")

    studio_lines = ["", "—— 工作室自检 ——"]
    try:
        token = "本地密钥自检"
        enc = crypto.protect_text(token)
        dec = crypto.unprotect_text(enc)
        good = dec == token and enc.startswith("dpapi:")
        studio_lines.append(f"本机密钥加密（DPAPI）：{'✓ 可用' if good else '✗ 异常'}")
        ok = ok and good
    except Exception as exc:  # noqa: BLE001
        studio_lines.append(f"本机密钥加密（DPAPI）：✗ {exc}")
        ok = False
    ms = models.list_models()
    studio_lines.append(f"模型来源：{len(ms)} 个" + (f"（{', '.join(m['name'] for m in ms)}）" if ms else "（尚未配置，可先用本地离线引擎）"))
    studio_lines.append(f"模型配置位置：{MODELS_FILE}（密钥已加密保存）")
    studio_lines.append(f"工作台页面：{'✓' if (WEB_DIR / 'index.html').exists() else '✗ 缺失'}")
    ok = ok and (WEB_DIR / "index.html").exists()
    studio_lines.append("说明：无模型或断网时，V1 本地绘图、视频、汇报仍可运行；AI 对话与识图需配置模型。")
    return {"ok": bool(ok), "text": "\n".join(lines + studio_lines), "model_count": len(ms)}
