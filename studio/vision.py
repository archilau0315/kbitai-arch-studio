"""看图提建议：用户上传草图/参考图/成果图，AI 用视觉模型解读，只输出 AI 建议（不自动改成果）。"""
from __future__ import annotations

import base64
import io
import re
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from . import chat, gateway, models, projects, roles
from .store import now_text, write_json

_LOCK = threading.RLock()
UPLOADS_REL = "studio/uploads"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_HISTORY = 60


def _safe_stem(name: str) -> str:
    stem = Path(name or "image").stem
    stem = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_-]+", "_", stem).strip("_")
    return (stem or "image")[:24]


def _decode_image(data_url: str) -> tuple[bytes, str]:
    """校验并压缩上传图片，返回 JPEG 字节与扩展名。"""
    data = (data_url or "").strip()
    if not data.startswith("data:image/"):
        raise ValueError("请选择一张图片文件（支持 JPG / PNG / WebP）")
    try:
        head, b64 = data.split(",", 1)
        raw = base64.b64decode(b64, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("图片读取失败，请重新选择文件") from exc
    if not raw:
        raise ValueError("图片是空的，请重新选择")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("图片太大了，请上传 10MB 以内的图片")
    try:
        img = Image.open(io.BytesIO(raw))
        img = img.convert("RGB")
        img.thumbnail((1280, 1280))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=82)
        return buf.getvalue(), "jpg"
    except Exception as exc:  # noqa: BLE001
        raise ValueError("无法识别这张图片，请换一张清晰的 JPG / PNG 图片") from exc


def analyze_image(project_id: str, role_id: str, data_url: str, filename: str = "", question: str = "") -> dict:
    root = projects.project_root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    role = roles.get_role(role_id)
    jpeg_bytes, _ = _decode_image(data_url)
    question = (question or "").strip()[:2000] or (
        "请先客观描述你看到的画面，再从建筑专业角度给出 3~5 条具体、可执行的修改建议，并列出需要主创确认的事项。"
    )
    candidates = models.secret_models_for_role("vision")
    if not candidates:
        raise ValueError("尚未配置“看图理解”模型。请先到“模型设置”添加并测试连接。")

    folder = root / UPLOADS_REL
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_stem(filename)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    saved = folder / f"{stamp}_{safe_name}.jpg"
    n = 2
    while saved.exists():
        saved = folder / f"{stamp}_{safe_name}_{n}.jpg"
        n += 1
    saved.write_bytes(jpeg_bytes)
    image_url = f"/files/{quote(project_id)}/{UPLOADS_REL}/{quote(saved.name)}"

    context = chat.build_context(project_id)
    system = roles.system_prompt(role["id"], context) + (
        "\n这次用户上传了一张图片（可能是草图、参考图或当前成果图）。"
        "请先说明你看到了什么，再给出分点的专业建议；"
        "所有内容都只是 AI 建议，需主创确认后才可采纳，不要替用户做最终决定。"
    )
    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    api_messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": f"图片文件：{saved.name}\n我的问题或要求：{question}"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
        ]},
    ]
    out = gateway.chat_with_fallback("vision", api_messages, candidates, max_tokens=2048)

    user_msg = {
        "id": "u" + datetime.now().strftime("%Y%m%d%H%M%S%f")[-12:] + "u",
        "role": "user",
        "content": f"【上传图片：{filename or saved.name}】\n{question}",
        "image_url": image_url,
        "at": now_text(),
        "label": "用户输入",
    }
    ai_msg = {
        "id": "a" + datetime.now().strftime("%Y%m%d%H%M%S%f")[-12:] + "a",
        "role": "assistant",
        "content": out.get("content") or "（模型返回了空内容，请重试或换一个模型）",
        "at": now_text(),
        "label": "AI 建议（待确认）",
        "role_id": role["id"],
        "role_name": role["name"],
        "model_name": out.get("model_name") or out.get("model") or "",
        "image_ref": image_url,
    }
    chat_path = root / chat.CHAT_REL
    with _LOCK:
        data = chat._load(root)
        msgs = list(data.get("messages", []))
        msgs.extend([user_msg, ai_msg])
        data["messages"] = msgs[-MAX_HISTORY:]
        data["updated_at"] = now_text()
        write_json(chat_path, data)
        return {"messages": data["messages"], "reply": ai_msg, "context_used": context, "image_url": image_url}
