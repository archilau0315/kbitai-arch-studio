"""本机密钥加解密：Windows 用系统 DPAPI，绝不以明文写入文件。"""
from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wt
import sys

PREFIX = "dpapi:"


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes):
    buf = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _dpapi(data: bytes, protect: bool) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("当前系统不支持 Windows DPAPI")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    blob_in, _keep = _blob(data)
    blob_out = _DataBlob()
    flags = 0x01  # CRYPTPROTECT_UI_FORBIDDEN
    if protect:
        ok = crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, flags, ctypes.byref(blob_out)
        )
    else:
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, flags, ctypes.byref(blob_out)
        )
    if not ok:
        raise RuntimeError("系统加密/解密失败")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def protect_text(text: str) -> str:
    if not text:
        return ""
    enc = _dpapi(text.encode("utf-8"), True)
    return PREFIX + base64.b64encode(enc).decode("ascii")


def unprotect_text(stored: str) -> str:
    if not stored:
        return ""
    if not stored.startswith(PREFIX):
        # 兼容旧数据：非加密内容不当作密钥使用
        raise RuntimeError("密钥格式不正确")
    raw = base64.b64decode(stored[len(PREFIX):])
    return _dpapi(raw, False).decode("utf-8")
