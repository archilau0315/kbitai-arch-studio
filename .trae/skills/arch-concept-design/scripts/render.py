"""把 SVG/HTML 用本机 Chrome/Edge 无头渲染成 PNG，并查找可用 ffmpeg。"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


class RenderError(RuntimeError):
    pass


def find_browser() -> str | None:
    env = os.environ.get("ARCH_BROWSER") or os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    candidates = []
    if os.name == "nt":
        candidates += [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
    elif os.name == "posix":
        candidates += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/microsoft-edge",
        ]
    for name in ("chrome", "google-chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def find_ffmpeg() -> str | None:
    env = os.environ.get("ARCH_FFMPEG") or os.environ.get("FFMPEG_PATH")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    if os.name == "nt":
        candidates = [
            r"D:\Program Files\Krita (x64)\bin\ffmpeg.exe",
            r"C:\Program Files\Krita (x64)\bin\ffmpeg.exe",
            r"C:\Program Files\Krita (x64)\bin\ffmpeg.exe",
            r"D:\Program Files\D5 Render\D5 Render\ffmpeg.exe",
            r"C:\Program Files\D5 Render\D5 Render\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"C:\ffmpeg\bin\ffmpeg.exe",
        ]
        for c in candidates:
            if Path(c).exists():
                return c
    try:  # 如果安装了 imageio-ffmpeg，也能用
        import imageio_ffmpeg  # type: ignore
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    return None


def _browser_cmd(browser: str) -> list[str]:
    return [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-sandbox",
        "--disable-extensions",
        "--disable-background-networking",
        "--disable-default-apps",
        "--disable-sync",
        "--metrics-recording-only",
        "--no-first-run",
        "--mute-audio",
    ]


def svg_size(svg_text: str) -> tuple[int, int]:
    m = re.search(r"<svg[^>]*\bwidth=\"(\d+(?:\.\d+)?)\"", svg_text)
    h = re.search(r"<svg[^>]*\bheight=\"(\d+(?:\.\d+)?)\"", svg_text)
    if m and h:
        return int(float(m.group(1))), int(float(h.group(1)))
    v = re.search(r"viewBox=\"0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)\"", svg_text)
    if v:
        return int(float(v.group(1))), int(float(v.group(2)))
    return 1600, 1130


def _screenshot(target: Path, out_png: Path, width: int, height: int, scale: float = 1.0,
                browser: str | None = None, timeout: int = 90, extra_args: list[str] | None = None) -> Path:
    browser = browser or find_browser()
    if not browser:
        raise RenderError("找不到 Chrome 或 Edge 浏览器。请安装 Chrome/Edge，或设置环境变量 ARCH_BROWSER 指向浏览器可执行文件。")
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    if out_png.exists():
        try:
            out_png.unlink()
        except OSError:
            pass
    profile = tempfile.mkdtemp(prefix="archrender_")
    cmd = _browser_cmd(browser) + [
        f"--user-data-dir={profile}",
        f"--window-size={width},{height}",
        f"--force-device-scale-factor={scale}",
        f"--screenshot={out_png}",
    ]
    if extra_args:
        cmd += extra_args
    cmd.append(target.resolve().as_uri())
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"无头浏览器渲染超时：{target.name}") from exc
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not out_png.exists() or out_png.stat().st_size < 800:
        err = (proc.stderr or b"").decode("utf-8", errors="ignore")[-500:]
        raise RenderError(f"无头浏览器渲染失败：{target.name}（{err}）")
    return out_png


def render_svg(svg_path: str | Path, png_path: str | Path | None = None, scale: float = 1.5,
               browser: str | None = None, timeout: int = 90) -> Path:
    svg_path = Path(svg_path)
    png_path = Path(png_path) if png_path else svg_path.with_suffix(".png")
    text = svg_path.read_text(encoding="utf-8")
    w, h = svg_size(text)
    return _screenshot(svg_path, png_path, w, h, scale=scale, browser=browser, timeout=timeout)


def html_screenshot(html_path: str | Path, png_path: str | Path, width: int = 1600, height: int = 1000,
                    scale: float = 1.0, browser: str | None = None, timeout: int = 90,
                    extra_args: list[str] | None = None) -> Path:
    return _screenshot(Path(html_path), Path(png_path), width, height, scale=scale, browser=browser,
                       timeout=timeout, extra_args=extra_args or ["--virtual-time-budget=3500"])


def render_many(jobs: list[tuple[Path, Path, float]], workers: int = 4, progress=None) -> list[tuple[Path, str | None]]:
    """并发渲染多张 SVG；返回 [(png_path, error_or_None)]。"""
    browser = find_browser()
    results: list[tuple[Path, str | None]] = []
    if not browser:
        for _, png, _ in jobs:
            results.append((Path(png), "未找到 Chrome/Edge 浏览器"))
        return results

    def _one(job):
        svg, png, scale = job
        try:
            render_svg(svg, png, scale=scale, browser=browser)
            return Path(png), None
        except Exception as exc:  # noqa: BLE001
            return Path(png), str(exc)

    workers = max(1, min(int(workers), 6, len(jobs) or 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_one, j) for j in jobs]
        done = 0
        for fut in as_completed(futs):
            png, err = fut.result()
            results.append((png, err))
            done += 1
            if progress:
                progress(done, len(jobs), png.name, err)
    return results
