# -*- coding: utf-8 -*-
"""自检基础设施：模拟模型服务、请求工具、用例上下文与结果计数。"""
from __future__ import annotations

import base64
import io
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from PIL import Image


TEST_PROJECT = "_selftest-studio"
TEST_SECRET = "sk-selftest-secret-please-do-not-store"
MOCK_MODEL = "__selftest_mock__"
MOCK_VISION_MODEL = "__selftest_mock_vision__"
MOCK_IMAGE_MODEL = "__selftest_mock_image__"


def tiny_png_dataurl() -> str:
    img = Image.new("RGB", (32, 32), (196, 120, 82))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


TINY_PNG_DATAURL = tiny_png_dataurl()


class MockLLM(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8", errors="replace")
        if self.path.endswith("/images/generations") and self.headers.get("Authorization") == f"Bearer {TEST_SECRET}":
            body = {"created": 0, "data": [{
                "b64_json": TINY_PNG_DATAURL.split(",", 1)[1], "url": "", "revised_prompt": "自检用占位图",
            }]}
            data = json.dumps(body).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path.endswith("/chat/completions") and self.headers.get("Authorization") == f"Bearer {TEST_SECRET}":
            content = "连接正常"
            prompt = raw
            try:
                parsed = json.loads(raw)
                parts = []
                for m in parsed.get("messages", []):
                    c = m.get("content")
                    if isinstance(c, str):
                        parts.append(c)
                    elif isinstance(c, list):
                        parts.extend(str(x.get("text", "")) for x in c if isinstance(x, dict))
                prompt = " ".join(parts)
            except Exception:
                pass
            if "画布引用自检标记" in prompt:
                markers = [m for m in ("画布引用自检标记甲", "画布引用自检标记乙") if m in prompt]
                content = "已读取画布参考：" + "、".join(markers)
            elif "知识卡片" in prompt and "JSON" in prompt:
                content = json.dumps([{
                    "category": "regulation",
                    "title": "自检：退线控制要点",
                    "summary": "自检摘要：建筑退线需满足地方规划要求，具体数值待核实。",
                    "tags": ["自检", "退线"],
                    "content": ["自检要点一：按道路等级核对退线", "自检要点二：最终以正式规定为准"],
                    "applicability": "方案设计参考",
                    "confidence": "medium",
                }], ensure_ascii=False)
            elif "技能草案" in prompt and "JSON" in prompt:
                content = json.dumps({
                    "name": "自检：无障碍核对助手",
                    "purpose": "检查方案无障碍通行与设施要点，列出核对清单与修改建议。",
                    "when_to_use": "方案设计自检阶段",
                    "inputs": ["方案图纸或说明", "主要使用人群"],
                    "steps": ["读取方案资料", "找出无障碍关键位置", "列出问题与修改建议"],
                    "outputs": ["无障碍核对清单", "修改建议"],
                    "rules": ["只提建议，不替用户拍板"],
                    "boundaries": ["不替代正式无障碍专项审查"],
                }, ensure_ascii=False)
            elif "参考解读卡" in prompt and "JSON" in prompt:
                content = json.dumps({
                    "seen": "自检：黄昏时分的低层院落意向图，白墙与木格栅，屋顶有绿化。",
                    "borrow": ["灰瓦坡屋顶", "木格栅立面", "屋顶绿化"],
                    "avoid": ["不照搬高层塔楼体量"],
                    "apply": ["用于低层院落式方案的立面与屋顶设计"],
                    "questions": ["入口材质是否采用木格栅？"],
                }, ensure_ascii=False)
            elif "archetype" in prompt and "palette" in prompt and "JSON" in prompt:
                content = json.dumps({
                    "name": "自检：左图右文展板",
                    "kind": "展板版式",
                    "archetype": "left-main",
                    "palette": {"bg": "#F7F3EC", "ink": "#222222", "accent": "#A95B3B", "panel": "#FFFFFF"},
                    "header_style": "band",
                    "density": "balanced",
                    "rules": ["主图占左侧约 2/3", "右侧放说明与要点", "顶部色带标题"],
                    "reuse_notes": ["用项目效果图替换主图", "文字区可放设计策略要点"],
                }, ensure_ascii=False)
            body = {
                "id": "mock-1",
                "model": "mock-model",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
                "usage": {"total_tokens": 8},
            }
            data = json.dumps(body).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            data = b'{"error":{"message":"bad auth"}}'
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def do_GET(self):
        data = b'{"data":[{"id":"mock-model"}]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# 自检只连本机，用裸 socket 发一次 HTTP/1.0 短请求：
# 本机 http.client / urllib 在本机会话量大时会报 WinError 10048（临时端口冲突），
# 裸 socket 实测稳定，所以自检请求单独走这一条路径。
def req(base: str, method: str, path: str, body: dict | None = None):
    host, _, port = base.replace("http://", "").partition(":")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    head = [
        f"{method} {path} HTTP/1.0",
        f"Host: {host}:{port}",
        "Accept: application/json",
        "Content-Type: application/json",
        "Connection: close",
    ]
    if data is not None:
        head.append(f"Content-Length: {len(data)}")
    raw_req = ("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + (data or b"")
    sock = socket.create_connection((host, int(port)), timeout=30)
    chunks: list[bytes] = []
    try:
        sock.sendall(raw_req)
        while True:
            buf = sock.recv(65536)
            if not buf:
                break
            chunks.append(buf)
    finally:
        sock.close()
    head_raw, _, payload = b"".join(chunks).partition(b"\r\n\r\n")
    first = head_raw.decode("latin-1").split("\r\n")[0].split(" ")
    status = int(first[1]) if len(first) > 1 and first[1].isdigit() else 0
    text = payload.decode("utf-8", errors="replace")
    try:
        return status, json.loads(text)
    except Exception:
        return status, {"_raw": text}


def wait(base: str, task_id: str, statuses: tuple[str, ...], timeout: float = 90) -> dict:
    end = time.time() + timeout
    last = {}
    while time.time() < end:
        code, data = req(base, "GET", f"/api/tasks/{task_id}")
        if code != 200:
            raise AssertionError(f"查询任务失败：{code} {data}")
        last = data["task"]
        if last.get("status") in statuses:
            return last
        time.sleep(0.4)
    raise AssertionError(f"等待任务超时，最后状态：{last.get('status')}，日志：{last.get('events', [])[-5:]}")


def jpeg_dataurl() -> str:
    """自检用的小尺寸 JPEG（解读卡、模板拆解、视觉接口共用）。"""
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (210, 190, 170)).save(buf, format="JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@dataclass
class Ctx:
    """一次自检运行的上下文：服务地址、模拟模型端口与各分区的临时对象编号。"""

    base: str
    mock_port: int
    project_dir: Path
    check: Callable[..., None]
    model_id: str = ""
    vision_model_id: str = ""
    kb_entry_id: str = ""
    custom_skill_id: str = ""
    template_id: str = ""
    tpl_app_id: str = ""
    extra_app_ids: list[str] = field(default_factory=list)
