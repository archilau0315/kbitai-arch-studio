"""网址导入：把公开网页正文取回为纯文本，交给知识库整理（只读，不落盘、不执行脚本）。"""
from __future__ import annotations

import re
import urllib.error
import urllib.request
from html.parser import HTMLParser

MAX_BYTES = 4 * 1024 * 1024
MAX_CHARS = 40000
TIMEOUT = 20
_SKIP_TAGS = ("script", "style", "noscript", "svg", "iframe", "template")
_BLOCK_TAGS = ("p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "section", "article", "blockquote")


class _TextParser(HTMLParser):
    """只取正文文字：丢掉脚本样式，块级标签换行，顺便记下标题。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip:
            return
        text = (data or "").strip()
        if not text:
            return
        if self._in_title:
            self.title = (self.title + " " + text).strip()
        self.parts.append(text)


def _clean(text: str) -> str:
    text = re.sub(r"[ \t\r\f\v\u00a0]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _decode(raw: bytes, charset: str) -> str:
    for enc in ([charset] if charset else []) + ["utf-8", "gb18030"]:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def fetch(url: str) -> dict:
    """取回网页正文。只接受 http/https；失败时给出能看懂的中文提示。"""
    target = (url or "").strip()
    if not target:
        raise ValueError("请先填写网址")
    if not re.match(r"^https?://", target, re.I):
        raise ValueError("网址要以 http:// 或 https:// 开头")
    req = urllib.request.Request(
        target,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KbitAI-Studio/1.0",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read(MAX_BYTES)
            charset = resp.headers.get_content_charset() or ""
            final_url = resp.geturl() or target
    except urllib.error.HTTPError as exc:
        raise ValueError(f"这个网址打不开（HTTP {exc.code}），请确认链接是否公开可访问") from exc
    except urllib.error.URLError as exc:
        raise ValueError("取不回这个网址：请检查网络，或确认链接是否需要登录") from exc
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"取不回这个网址：{exc}") from exc
    if not raw:
        raise ValueError("这个网址返回了空内容，请换一个网页")

    parser = _TextParser()
    try:
        parser.feed(_decode(raw, charset))
        parser.close()
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"这个网页解析失败：{exc}") from exc

    text = _clean("\n".join(parser.parts))
    if len(text) < 100:
        raise ValueError("这个网页取回的正文太少（可能是图片页或需要登录），请换一个网页或直接粘贴文字")
    return {
        "url": final_url,
        "title": re.sub(r"\s+", " ", parser.title).strip()[:120] or final_url,
        "text": text[:MAX_CHARS],
        "chars": len(text),
        "truncated": len(text) > MAX_CHARS,
    }
