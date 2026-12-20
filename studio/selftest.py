# -*- coding: utf-8 -*-
"""阶段 1 自检：验证本地工作室接口、模型加密、分步确认闸门与“AI 建议”标识。

运行：python -m studio.selftest
"""
from __future__ import annotations

import base64
import io
import json
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

from .paths import MODELS_FILE, PROJECTS_DIR, WORKSPACE_ROOT
from .server import create_server

TEST_PROJECT = "_selftest-studio"
TEST_SECRET = "sk-selftest-secret-please-do-not-store"
MOCK_MODEL = "__selftest_mock__"
MOCK_VISION_MODEL = "__selftest_mock_vision__"


def _tiny_png_dataurl() -> str:
    img = Image.new("RGB", (32, 32), (196, 120, 82))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


TINY_PNG_DATAURL = _tiny_png_dataurl()


class _MockLLM(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8", errors="replace")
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
            if "知识卡片" in prompt and "JSON" in prompt:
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


def _req(base: str, method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        base + path, data=data, method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, {"_raw": raw}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"_raw": raw}


def _wait(base: str, task_id: str, statuses: tuple[str, ...], timeout: float = 90) -> dict:
    end = time.time() + timeout
    last = {}
    while time.time() < end:
        code, data = _req(base, "GET", f"/api/tasks/{task_id}")
        if code != 200:
            raise AssertionError(f"查询任务失败：{code} {data}")
        last = data["task"]
        if last.get("status") in statuses:
            return last
        time.sleep(0.4)
    raise AssertionError(f"等待任务超时，最后状态：{last.get('status')}，日志：{last.get('events', [])[-5:]}")


def run() -> int:
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            passed.append(name)
            print(f"  ✓ {name}")
        else:
            failed.append((name, detail))
            print(f"  ✗ {name} {detail}")

    mock = ThreadingHTTPServer(("127.0.0.1", 0), _MockLLM)
    mock_port = mock.server_address[1]
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    server = create_server("127.0.0.1", 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    project_dir = PROJECTS_DIR / TEST_PROJECT
    added_model_id = ""
    added_vision_model_id = ""
    added_kb_entry_id = ""
    added_custom_skill_id = ""
    added_template_id = ""
    added_tpl_app_id = ""
    extra_app_ids: list[str] = []

    try:
        print("1. 基础页面与技能清单")
        code, health = _req(base, "GET", "/api/health")
        check("健康检查", code == 200 and health.get("ok"), str(health))
        code, skills = _req(base, "GET", "/api/skills")
        check("技能清单为 9 个小步骤", code == 200 and len(skills.get("skills", [])) == 9, str(len(skills.get("skills", []))))
        check("关键确认步骤已标记", sum(1 for s in skills.get("skills", []) if s.get("gate")) == 5)
        code, brief = _req(base, "GET", "/api/sample-brief")
        check("示例任务书可读取", code == 200 and "滨江" in brief.get("text", ""), str(brief)[:80])
        code, html = _req(base, "GET", "/")
        check("工作台页面可打开且带 AI 建议标识", code == 200 and "AI 建议（待确认）" in html.get("_raw", ""), "")
        code, js = _req(base, "GET", "/static/app.js")
        check("前端包含确认/否决交互", code == 200 and "确认并继续" in js.get("_raw", ""), "")

        print("2. 模型设置：密钥只加密保存、测试连接")
        if project_dir.exists():
            shutil.rmtree(project_dir)
        # 清理同名自检模型
        code, old_models = _req(base, "GET", "/api/models")
        for m in old_models.get("models", []):
            if m.get("name") in (MOCK_MODEL, MOCK_VISION_MODEL):
                _req(base, "DELETE", f"/api/models/{m['id']}")
        code, created = _req(base, "POST", "/api/models", {
            "name": MOCK_MODEL, "kind": "text",
            "base_url": f"http://127.0.0.1:{mock_port}/v1",
            "model": "mock-model", "api_key": TEST_SECRET, "timeout": 15, "is_default": True,
        })
        added_model_id = (created.get("model") or {}).get("id", "")
        check("模型可保存", code == 200 and bool(added_model_id), str(created))
        pub_text = json.dumps(created, ensure_ascii=False)
        check("接口返回不含明文密钥", TEST_SECRET not in pub_text and created.get("model", {}).get("has_key") is True, "")
        raw_file = MODELS_FILE.read_text(encoding="utf-8") if MODELS_FILE.exists() else ""
        check("配置文件不含明文密钥", TEST_SECRET not in raw_file and "dpapi:" in raw_file, "")
        code, tested = _req(base, "POST", f"/api/models/{added_model_id}/test", {})
        res = tested.get("result") or {}
        check("模型连通测试通过", code == 200 and res.get("ok") is True and "连接正常" in res.get("reply", ""), str(tested))
        code, created_v = _req(base, "POST", "/api/models", {
            "name": MOCK_VISION_MODEL, "kind": "vision",
            "base_url": f"http://127.0.0.1:{mock_port}/v1",
            "model": "mock-vision", "api_key": TEST_SECRET, "timeout": 15, "is_default": True,
        })
        added_vision_model_id = (created_v.get("model") or {}).get("id", "")
        check("可保存看图模型（自检用）", code == 200 and bool(added_vision_model_id), str(created_v)[:100])
        print("3. 项目与分步确认闸门（解析 → 确认 → 策略 → 确认 → 收尾）")
        code, created_p = _req(base, "POST", "/api/projects", {
            "name": "工作室自检项目", "use_sample": True, "folder": TEST_PROJECT,
        })
        check("可用示例任务书创建项目", code == 200 and created_p.get("project", {}).get("id") == TEST_PROJECT, str(created_p)[:120])
        check("初始成果标注为 AI 建议（待确认）", created_p.get("project", {}).get("final_label") == "AI 建议（待确认）", "")
        code, started = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/start", {"steps": ["parse", "strategy"], "workers": 2})
        task = started.get("task") or {}
        tid = task.get("id", "")
        check("任务可启动", code == 200 and bool(tid), str(started)[:120])
        task = _wait(base, tid, ("awaiting_confirmation", "failed"))
        check("解析完成后停下等确认（不自动进入下一步）", task.get("status") == "awaiting_confirmation" and task.get("pending_step") == "parse", f"{task.get('status')} / {task.get('pending_step')}")
        code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
        parse_step = next((s for s in detail["project"]["steps"] if s["id"] == "parse"), {})
        check("解析结果带“AI 建议（待确认）”标签", parse_step.get("label") == "AI 建议（待确认）", str(parse_step.get("label")))
        code, approved = _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": "自检：同意解析结果"})
        check("确认接口可用", code == 200 and approved.get("task", {}).get("status") == "running", str(approved)[:120])
        task = _wait(base, tid, ("awaiting_confirmation", "failed"))
        check("仅推进到下一步并再次停下", task.get("status") == "awaiting_confirmation" and task.get("pending_step") == "strategy", f"{task.get('status')} / {task.get('pending_step')}")
        code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
        steps_map = {s["id"]: s for s in detail["project"]["steps"]}
        check("已确认步骤变为“已确认（用户）”", steps_map["parse"]["label"] == "已确认（用户）", str(steps_map["parse"]["label"]))
        check("未确认的策略仍标“AI 建议（待确认）”", steps_map["strategy"]["label"] == "AI 建议（待确认）", str(steps_map["strategy"]["label"]))
        check("确认意见已留痕", "自检：同意解析结果" in steps_map["parse"].get("comment", ""), "")
        code, approved = _req(base, "POST", f"/api/tasks/{tid}/confirm", {"comment": ""})
        task = _wait(base, tid, ("done", "failed"))
        check("全部完成后任务结束", task.get("status") == "done", str(task.get("status")))
        code, detail = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
        check("全部完成但未最终确认时仍为 AI 建议", detail["project"]["final_label"] == "AI 建议（待确认）", "")
        code, final = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/confirm-final", {})
        check("用户确认后成果生效", code == 200 and final["project"]["final_label"] == "已确认（用户）", str(final)[:100])
        deliv_keys = [d["key"] for d in final["project"].get("deliverables", [])]
        check("成果预览链接已生成", "brief_md" in deliv_keys, str(deliv_keys))

        # 静态文件接口可访问成果
        if deliv_keys:
            url = next(d["url"] for d in final["project"]["deliverables"] if d["key"] == "brief_md")
            code, txt = _req(base, "GET", url)
            check("成果文件可通过工作台打开", code == 200 and len(txt.get("_raw", "")) > 20, str(code))

        print("3b. 文字成果可人工修改/覆盖，AI 重跑不静默覆盖，且可恢复原版")
        code, ovlist = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/overrides")
        ov_items = ovlist.get("items") or []
        brief_item = next((x for x in ov_items if x.get("key") == "brief_md"), None)
        check("文字成果列表可读取", code == 200 and brief_item is not None and brief_item.get("has_original"), str(ovlist)[:100])
        code, orig = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/overrides/brief_md")
        orig_text = (orig.get("item") or {}).get("content", "")
        check("可读取 AI 原版内容", code == 200 and len(orig_text) > 20, str(len(orig_text)))
        manual_text = "主创手动修改：优先核对退线与限高（自检）。\n" + orig_text[:40]
        code, saved_ov = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/overrides/brief_md", {"content": manual_text})
        sitem = saved_ov.get("item") or {}
        check("可保存人工修改并标为已确认（用户）", code == 200 and sitem.get("has_override") and sitem.get("label") == "已确认（用户）", str(saved_ov)[:100])
        code, detail2 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
        dm = next((d for d in detail2.get("project", {}).get("deliverables", []) if d.get("key") == "brief_md"), {})
        check("成果预览优先指向用户覆盖版本", dm.get("overridden") is True and "/studio/overrides/brief_md.md" in dm.get("url", ""), str(dm)[:100])
        code, ov_file = _req(base, "GET", dm.get("url", ""))
        check("覆盖文件可打开且包含用户修改", code == 200 and "主创手动修改" in ov_file.get("_raw", ""), str(code))
        code, reverted = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/overrides/brief_md")
        ritem = reverted.get("item") or {}
        check("可恢复 AI 原版", code == 200 and ritem.get("has_override") is False and ritem.get("original_url", "").endswith("analysis/brief_analysis.md"), str(ritem)[:100])
        code, detail3 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}")
        dm3 = next((d for d in detail3.get("project", {}).get("deliverables", []) if d.get("key") == "brief_md"), {})
        check("恢复后预览回到 AI 原版", dm3.get("overridden") is False and "/analysis/brief_analysis.md" in dm3.get("url", ""), str(dm3)[:100])

        print("3c. 参考图/草图解读卡：AI 建议可编辑，确认后带入 AI 上下文")
        from PIL import Image as _Image
        ibuf = io.BytesIO()
        _Image.new("RGB", (64, 48), (210, 190, 170)).save(ibuf, format="JPEG")
        img_url = "data:image/jpeg;base64," + base64.b64encode(ibuf.getvalue()).decode("ascii")
        code, rc = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/refcards", {
            "image_data": img_url, "filename": "参考图.jpg", "kind": "参考图",
            "title": "自检：黄昏院落参考", "notes": "只借鉴材质、灯光和屋顶绿化",
        })
        rc_items = rc.get("items") or []
        rcard = next((x for x in rc_items if str(x.get("title", "")).startswith("自检")), None)
        check("可上传图片生成 AI 解读卡", code == 200 and rcard is not None and rcard.get("label") == "AI 建议（待确认）" and len(rcard.get("borrow") or []) > 0, str(rc)[:120])
        rcid = rcard.get("id", "") if rcard else ""
        if rcid:
            code, rcu = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/refcards/{rcid}", {
                "seen": "主创已手改：只借鉴材质灯光与屋顶绿化", "borrow": "灰瓦坡屋顶\n木格栅立面",
            })
            c2 = next((x for x in rcu.get("items", []) if x.get("id") == rcid), {})
            check("解读卡可手动修改", code == 200 and "主创已手改" in c2.get("seen", ""), str(c2)[:90])
            code, rcc = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/refcards/{rcid}/confirm", {"seen": "主创已手改：只借鉴材质灯光与屋顶绿化"})
            c3 = next((x for x in rcc.get("items", []) if x.get("id") == rcid), {})
            check("确认后解读卡标为已确认（用户）", code == 200 and c3.get("status") == "confirmed" and c3.get("label") == "已确认（用户）", str(c3)[:90])
            code, chat3 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "参考依据是什么？"})
            ctx3 = chat3.get("context_used") or ""
            check("已确认解读卡自动带入 AI 上下文", "主创已确认的参考解读" in ctx3 and "黄昏院落参考" in ctx3, ctx3[-100:])
            code, rcd = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/refcards/{rcid}")
            check("解读卡可删除", code == 200 and all(x.get("id") != rcid for x in rcd.get("items", [])), "")

        print("3d. 图纸模板拆解与重排复用：AI 草案可编辑，确认后套用生成排版图")
        code, tpa = _req(base, "POST", "/api/templates/analyze", {
            "image_data": img_url, "filename": "参考展板.jpg", "name": "自检：左图右文展板",
        })
        tpl_drafts = tpa.get("drafts") or []
        tdraft = next((x for x in tpl_drafts if str(x.get("name", "")).startswith("自检")), None)
        check("可上传图纸/展板生成模板草案", code == 200 and tdraft is not None and tdraft.get("label") == "AI 建议（待确认）" and tdraft.get("archetype") == "left-main", str(tpa)[:100])
        tpid = tdraft.get("id", "") if tdraft else ""
        if tpid:
            code, tpu = _req(base, "POST", f"/api/templates/drafts/{tpid}", {"name": "自检：左图右文展板（已改）", "rules": "左图占三分之二\n右侧为说明区"})
            d2 = next((x for x in tpu.get("drafts", []) if x.get("id") == tpid), {})
            check("模板草案可手动修改", code == 200 and "已改" in d2.get("name", "") and len(d2.get("rules") or []) == 2, str(d2)[:90])
            code, tpc = _req(base, "POST", f"/api/templates/drafts/{tpid}/confirm", {"name": "自检：左图右文展板（已改）"})
            new_tpl = tpc.get("template") or {}
            added_template_id = new_tpl.get("id", "")
            check("确认后模板进入模板库并移除草案", code == 200 and new_tpl.get("label") == "已确认（用户）" and not any(x.get("id") == tpid for x in tpc.get("drafts", [])), str(new_tpl)[:100])
            vbuf = io.BytesIO()
            _Image.effect_noise((480, 360), 64).convert("RGB").save(vbuf, format="JPEG", quality=85)
            vurl = "data:image/jpeg;base64," + base64.b64encode(vbuf.getvalue()).decode("ascii")
            _req(base, "POST", f"/api/projects/{TEST_PROJECT}/vision", {
                "role_id": "assistant", "image_data": vurl, "filename": "重排素材.jpg", "question": "描述这张图",
            })
            code, assets_res = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
            assets = assets_res.get("items") or []
            check("可列出项目可重排的图片", code == 200 and len(assets) >= 1, str(len(assets)))
            if assets and added_template_id:
                code, applied = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps", {
                    "template_id": added_template_id, "source_rel": assets[0]["rel"], "title": "自检重排", "subtitle": "版式复用测试",
                })
                aitem = applied.get("item") or {}
                added_tpl_app_id = aitem.get("id", "")
                check("可按模板重排生成排版图（标 AI 建议）", code == 200 and added_tpl_app_id and aitem.get("label") == "AI 建议（待确认）", str(aitem)[:100])
                if added_tpl_app_id:
                    code, img_check = _req(base, "GET", aitem.get("image_url", ""))
                    check("重排排版图可打开", code == 200 and len(img_check.get("_raw", "")) > 5000, str(code))
                    code, appc = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps/{added_tpl_app_id}", {})
                    citem = appc.get("item") or {}
                    check("重排排版图确认后生效", code == 200 and citem.get("status") == "confirmed" and citem.get("label") == "已确认（用户）", str(citem)[:90])
                    code, appd = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{added_tpl_app_id}")
                    added_tpl_app_id = ""
                    check("重排排版图可删除", code == 200 and all(x.get("id") != aitem.get("id") for x in appd.get("items", [])), "")

                code, tpl_state = _req(base, "GET", "/api/templates")
                presets = tpl_state.get("presets") or []
                check("内置 3 个常用预置版式（离线可用）", code == 200 and len(presets) == 3, str(len(presets)))
                code, upd_tpl = _req(base, "POST", f"/api/templates/confirmed/{added_template_id}", {"name": "自检：左图右文展板（用户改名）"})
                ut = upd_tpl.get("template") or {}
                check("已确认模板可编辑并保持已确认", code == 200 and "用户改名" in ut.get("name", "") and ut.get("label") == "已确认（用户）", str(ut)[:90])
                code, pre_app = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps", {
                    "template_id": "preset-top", "source_rels": [assets[0]["rel"]],
                    "title": "自检预置重排", "subtitle": "预置版式与说明要点", "notes": "自检说明要点一\n自检说明要点二",
                })
                pre_item = (pre_app.get("created") or [{}])[0]
                if pre_item.get("id"):
                    extra_app_ids.append(pre_item["id"])
                check("可直接用系统预置版式并填写说明要点", code == 200 and pre_item.get("label") == "AI 建议（待确认）" and len(pre_item.get("notes") or []) == 2 and pre_item.get("template_id") == "preset-top", str(pre_item)[:100])
                if pre_item.get("id"):
                    code, pimg = _req(base, "GET", pre_item.get("image_url", ""))
                    check("预置版式排版图可打开", code == 200 and len(pimg.get("_raw", "")) > 5000, str(code))
                _req(base, "POST", f"/api/projects/{TEST_PROJECT}/vision", {
                    "role_id": "assistant", "image_data": vurl, "filename": "重排素材2.jpg", "question": "描述这张图",
                })
                code, assets2_res = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
                rels2 = [a["rel"] for a in (assets2_res.get("items") or [])][:2]
                check("素材可多选用于批量重排", code == 200 and len(rels2) == 2, str(len(rels2)))
                if len(rels2) == 2:
                    code, batch = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps", {
                        "template_id": added_template_id, "source_rels": rels2,
                        "title": "自检批量重排", "subtitle": "批量测试", "notes": "批量说明要点",
                    })
                    created = batch.get("created") or []
                    extra_app_ids.extend([c["id"] for c in created if c.get("id")])
                    check("可一次选择多张图片批量重排", code == 200 and len(created) == 2 and all(c.get("label") == "AI 建议（待确认）" for c in created), str(len(created)))

        print("4. AI 员工角色卡与对话（只提建议，并自动带项目上下文）")
        code, roles_data = _req(base, "GET", "/api/roles")
        role_list = roles_data.get("roles", [])
        check("AI 员工岗位为 9 个", code == 200 and len(role_list) == 9, str(len(role_list)))
        check("角色卡写明不替用户拍板边界", all(r.get("boundary") for r in role_list), "")
        code, chat_data = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {
            "role_id": "assistant", "text": "请用一句话总结任务书要点",
        })
        reply = chat_data.get("reply") or {}
        check("对话可调用文本模型并回复", code == 200 and reply.get("content") == "连接正常",
              f"content={reply.get('content')!r} model={reply.get('model_name')!r}")
        check("AI 回复统一标为“AI 建议（待确认）”", reply.get("label") == "AI 建议（待确认）", str(reply.get("label")))
        check("对话自动带入项目上下文", "项目名称" in (chat_data.get("context_used") or ""), "")
        code, chat_load = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/chat")
        check("对话记录已保存并可读取", code == 200 and len(chat_load.get("messages", [])) >= 2, str(len(chat_load.get("messages", []))))

        print("4b. 主创约束：可随时补充/删除，并自动带入 AI 上下文")
        intent_text = "参考图只借鉴材质、灯光和屋顶绿化，不采用高层塔楼。"
        code, added_intent = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/intents", {"text": intent_text})
        intent_items = added_intent.get("items") or []
        check("可添加主创已确认约束", code == 200 and len(intent_items) == 1 and intent_items[0].get("label") == "已确认（用户）", str(added_intent)[:100])
        code, chat_ctx = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "我补充的约束是什么？"})
        ctx_text = chat_ctx.get("context_used") or ""
        check("AI 对话上下文自动带入主创约束", code == 200 and "主创已确认的约束" in ctx_text and "不采用高层塔楼" in ctx_text, ctx_text[-80:])
        iid = intent_items[0]["id"] if intent_items else ""
        code, del_intent = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/intents/{iid}")
        check("主创约束可删除", code == 200 and len(del_intent.get("items", [])) == 0, str(del_intent)[:80])

        print("4c. 协作画布：用户意见卡可拖拽定位，AI 回应标“AI 建议”，用户可改/确认/删除")
        code, bd0 = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
        check("协作画布初始为空", code == 200 and bd0.get("cards") == [], str(bd0)[:80])
        code, bd_add = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards", {
            "text": "自检：入口不要高层塔楼，只借鉴材质灯光和屋顶绿化", "role_id": "form", "x": 160, "y": 180,
        })
        op_card = bd_add.get("card") or {}
        op_id = op_card.get("id", "")
        check("可添加用户意见卡（标“用户提出”）", code == 200 and op_id and op_card.get("type") == "opinion" and op_card.get("label") == "用户提出", str(op_card)[:100])
        code, bd_ask = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}/ask", {})
        rp_card = bd_ask.get("card") or {}
        rp_id = rp_card.get("id", "")
        check("可请 AI 回应意见卡", code == 200 and rp_card.get("type") == "reply" and rp_card.get("content") is None and rp_card.get("text") == "连接正常", str(rp_card)[:100])
        check("AI 回应卡标“AI 建议（待确认）”", rp_card.get("label") == "AI 建议（待确认）" and rp_card.get("status") == "pending", str(rp_card.get("label")))
        if rp_id:
            code, bd_edit = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{rp_id}", {
                "text": "主创已手改：先出两版入口意向，不动指标。", "x": 520, "y": 210,
            })
            ed_card = bd_edit.get("card") or {}
            check("AI 回应卡可手动修改", code == 200 and "主创已手改" in ed_card.get("text", "") and ed_card.get("edited") is True and ed_card.get("x") == 520, str(ed_card)[:90])
            code, bd_conf = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{rp_id}", {"status": "confirmed"})
            cf_card = bd_conf.get("card") or {}
            check("用户确认后回应卡标“已确认（用户）”", code == 200 and cf_card.get("status") == "confirmed" and cf_card.get("label") == "已确认（用户）", str(cf_card)[:90])
            code, bd_ctx = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "画布上已确认的要求是什么？"})
            bd_ctx_text = bd_ctx.get("context_used") or ""
            check("画布已确认的 AI 建议自动带入后续对话", "主创在协作画布上已确认的 AI 建议" in bd_ctx_text and "主创已手改" in bd_ctx_text, bd_ctx_text[-100:])
            code, bd_pos = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/positions", {
                "positions": {op_id: {"x": 300, "y": 320}, rp_id: {"x": 760, "y": 330}},
            })
            pos_map = {c.get("id"): c for c in bd_pos.get("cards", [])}
            check("卡片位置可拖动保存", code == 200 and pos_map.get(op_id, {}).get("x") == 300 and pos_map.get(rp_id, {}).get("y") == 330, str(pos_map.get(op_id))[:80])
            code, bd_res = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}", {"status": "resolved"})
            rs_card = bd_res.get("card") or {}
            check("意见卡可标为已解决", code == 200 and rs_card.get("status") == "resolved", str(rs_card.get("status")))
            code, bd_del = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{op_id}")
            left_ids = [c.get("id") for c in bd_del.get("cards", [])]
            check("删除意见卡会同时删除它的 AI 回应", code == 200 and op_id not in left_ids and rp_id not in left_ids, str(left_ids)[:80])
            code, bd_ctx2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/chat", {"role_id": "assistant", "text": "还有画布确认要求吗？"})
            check("删除后不再带入已删的画布建议", "主创在协作画布上已确认的 AI 建议" not in (bd_ctx2.get("context_used") or ""), "")

        code, va_bd = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/visual-assets")
        bd_assets = va_bd.get("items") or []
        if bd_assets:
            code, bd_img = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {
                "source_rels": [bd_assets[0]["rel"]], "title": "自检图纸",
            })
            ic = (bd_img.get("created") or [{}])[0]
            img_card_id = ic.get("id", "")
            check("可把项目图纸/效果图铺到画布", code == 200 and ic.get("type") == "image" and ic.get("label") == "项目成果图" and ic.get("image_url"), str(ic)[:110])
            if img_card_id:
                code, ic_img = _req(base, "GET", ic.get("image_url", ""))
                check("画布图片可打开", code == 200 and len(ic_img.get("_raw", "")) > 1000, str(code))
                code, ic_pos = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/positions", {"positions": {img_card_id: {"x": 480, "y": 520}}})
                ic_after = next((c for c in ic_pos.get("cards", []) if c.get("id") == img_card_id), {})
                check("图片卡片可拖动保存位置", code == 200 and ic_after.get("x") == 480 and ic_after.get("y") == 520, str(ic_after)[:80])
                code, ic_del = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{img_card_id}")
                check("图片卡片可删除", code == 200 and all(c.get("id") != img_card_id for c in ic_del.get("cards", [])), "")
        code, bd_bad = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/images", {"source_rels": ["../evil.png"]})
        check("画布图片校验素材来源", code == 400 and "素材" in bd_bad.get("error", ""), str(bd_bad)[:80])

        print("5. 讨论纪要：AI 草稿可编辑，用户确认后才写入正式文件")
        code, gen = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/generate", {})
        draft = (gen.get("state") or {}).get("draft") or {}
        check("可生成 AI 纪要草稿", code == 200 and bool(draft.get("content")), str(gen)[:120])
        check("草稿标注 AI 建议（待确认）", draft.get("label") == "AI 建议（待确认）", str(draft.get("label")))
        edited_text = str(draft.get("content") or "") + "\n\n主创补充：优先确认总平面与退线。"
        code, saved = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/draft", {"content": edited_text})
        saved_draft = (saved.get("state") or {}).get("draft") or {}
        check("可保存用户的手动修改", code == 200 and saved_draft.get("edited") is True and "主创补充" in saved_draft.get("content", ""), "")
        check("确认前不写入正式纪要", not (saved.get("state") or {}).get("confirmed"), "")
        code, confirmed = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/minutes/confirm", {"content": edited_text})
        state = confirmed.get("state") or {}
        check("用户确认后写入正纪要并清除草稿", code == 200 and state.get("draft") is None and len(state.get("confirmed", [])) == 1, str(state)[:100])
        if state.get("confirmed"):
            url = state["confirmed"][0]["url"]
            code, md = _req(base, "GET", url)
            check("正式纪要带“已确认（用户）”并保留用户修改", code == 200 and "已确认（用户）" in md.get("_raw", "") and "主创补充" in md.get("_raw", ""), "")

        print("6. 看图提建议：上传图片只生成 AI 建议，不自动改成果")
        code, vis = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/vision", {
            "role_id": "form", "filename": "草图.png", "question": "这张图有什么可借鉴？",
            "image_data": TINY_PNG_DATAURL,
        })
        vreply = vis.get("reply") or {}
        check("可上传图片并调用视觉模型", code == 200 and vreply.get("content") == "连接正常",
              f"code={code} content={vreply.get('content')!r} err={vis.get('error')}")
        check("看图回复标为“AI 建议（待确认）”", vreply.get("label") == "AI 建议（待确认）", str(vreply.get("label")))
        img_url = vis.get("image_url") or ""
        code_img, _blob = _req(base, "GET", img_url) if img_url else (0, {})
        check("上传图片已保存并可打开", code_img == 200, str(img_url)[:80])
        user_with_img = next((m for m in vis.get("messages", []) if m.get("role") == "user" and m.get("image_url")), {})
        check("对话记录保留上传图片入口", bool(user_with_img.get("image_url")), "")

        print("7. 知识库：导入资料生成 AI 建议卡片，可修改、确认后入库、可删")
        code, kb0 = _req(base, "GET", "/api/kb")
        total0 = kb0.get("total", 0)
        check("知识库可读取且带 8 个类别", code == 200 and total0 >= 40 and len(kb0.get("categories", [])) == 8, str(total0))
        sample = ("某市规划管理技术规定：建筑退让道路红线距离按道路等级确定，主要道路不少于 10 米；"
                  "绿地率按用地面积计算，屋顶绿化折算比例需按地方规定执行，具体条款以正式文件为准。")
        code, ext = _req(base, "POST", "/api/kb/drafts/extract", {"text": sample, "source_name": "自检资料"})
        drafts = ext.get("drafts") or []
        sdraft = next((d for d in drafts if d.get("source") == "自检资料"), None)
        check("导入资料可生成 AI 建议知识草稿", code == 200 and sdraft is not None, str(ext)[:160])
        check("知识草稿标为 AI 建议（待确认）", bool(sdraft) and sdraft.get("label") == "AI 建议（待确认）", "")
        did = sdraft.get("id", "") if sdraft else ""
        if did:
            code, upd = _req(base, "POST", f"/api/kb/drafts/{did}", {
                "title": "自检：退线控制要点（主创已修改）",
                "summary": "我方补充：主要道路退线不少于 10 米，最终以正式规定为准。",
            })
            d2 = next((d for d in upd.get("drafts", []) if d.get("id") == did), {})
            check("AI 草稿可手动修改", code == 200 and "主创已修改" in d2.get("title", ""), str(d2)[:90])
            check("确认前不会进入正式知识库", all(e.get("title") != "自检：退线控制要点（主创已修改）" for e in upd.get("entries", [])), "")
            code, conf = _req(base, "POST", f"/api/kb/drafts/{did}/confirm", {
                "title": "自检：退线控制要点（主创已修改）",
                "summary": "我方补充：主要道路退线不少于 10 米，最终以正式规定为准。",
            })
            check("用户确认后入库并移除草稿", code == 200 and conf.get("total") == total0 + 1 and not any(d.get("id") == did for d in conf.get("drafts", [])), str(conf.get("total")))
            new_entry = conf.get("entry") or {}
            added_kb_entry_id = new_entry.get("id", "")
            check("入库知识保留修改内容与类别", "主创已修改" in new_entry.get("title", "") and new_entry.get("category") == "regulation", str(new_entry)[:100])
            code, upd_e = _req(base, "POST", f"/api/kb/entries/{added_kb_entry_id}", {"summary": "主创二次修改摘要"})
            check("已有知识可修改", code == 200 and any(e.get("id") == added_kb_entry_id and e.get("summary") == "主创二次修改摘要" for e in upd_e.get("entries", [])), "")
            code, del_e = _req(base, "DELETE", f"/api/kb/entries/{added_kb_entry_id}")
            added_kb_entry_id = ""
            check("已有知识可删除", code == 200 and del_e.get("total") == total0, str(del_e.get("total")))

        print("7b. 知识库专题文件夹：可新建/改名/归类/删除，导入草稿可归属文件夹")
        code, kb_f0 = _req(base, "GET", "/api/kb")
        check("知识库接口带文件夹信息", code == 200 and isinstance(kb_f0.get("folders"), list) and "ungrouped" in kb_f0, str(kb_f0.get("folders"))[:80])
        code, f1r = _req(base, "POST", "/api/kb/folders", {"name": "自检文件夹-规范"})
        fid1 = (f1r.get("folder") or {}).get("id", "")
        check("可新建知识文件夹", code == 200 and fid1 and any(x.get("id") == fid1 for x in f1r.get("folders", [])), str(f1r.get("folder"))[:80])
        code, f2r = _req(base, "POST", "/api/kb/folders", {"name": "自检子文件夹-退线", "parent_id": fid1})
        f2 = f2r.get("folder") or {}
        fid2 = f2.get("id", "")
        check("可新建第二层文件夹", code == 200 and fid2 and f2.get("parent_id") == fid1, str(f2)[:80])
        code, f3r = _req(base, "POST", "/api/kb/folders", {"name": "自检第三层", "parent_id": fid2})
        check("最多两层文件夹（第三层会提示）", code == 400 and "两层" in f3r.get("error", ""), str(f3r)[:80])
        code, f1u = _req(base, "POST", f"/api/kb/folders/{fid1}", {"name": "自检文件夹-规范（改名）"})
        check("知识文件夹可改名", code == 200 and any(x.get("id") == fid1 and "改名" in x.get("name", "") for x in f1u.get("folders", [])), "")
        code, ae = _req(base, "POST", "/api/kb/entries", {
            "category": "regulation", "title": "自检：文件夹归属测试", "summary": "验证知识条目可放入文件夹并显示文件夹名。",
            "folder_id": fid2,
        })
        ae_entry = ae.get("entry") or {}
        fid_entry = ae_entry.get("id", "")
        check("新增知识可直接放入文件夹", code == 200 and ae_entry.get("folder_id") == fid2 and "自检子文件夹" in ae_entry.get("folder_name", ""), str(ae_entry)[:100])
        check("文件夹统计已更新", any(x.get("id") == fid2 and x.get("count") == 1 for x in ae.get("folders", [])), "")
        code, ue = _req(base, "POST", f"/api/kb/entries/{fid_entry}", {"folder_id": fid1})
        check("已有知识可移动到其他文件夹", code == 200 and any(e.get("id") == fid_entry and e.get("folder_id") == fid1 for e in ue.get("entries", [])), "")
        code, cd = _req(base, "DELETE", f"/api/kb/folders/{fid1}")
        check("有子文件夹时不能直接删除", code == 400 and "子文件夹" in cd.get("error", ""), str(cd)[:80])
        code, cd2 = _req(base, "DELETE", f"/api/kb/folders/{fid2}")
        check("删除空子文件夹成功", code == 200 and all(x.get("id") != fid2 for x in cd2.get("folders", [])), "")
        code, df = _req(base, "POST", "/api/kb/drafts/extract", {"text": sample, "source_name": "自检文件夹资料", "folder_id": fid1})
        df_draft = next((d for d in df.get("drafts", []) if d.get("source") == "自检文件夹资料"), None)
        check("文件夹导入的草稿带归属文件夹", code == 200 and df_draft is not None and df_draft.get("folder_id") == fid1, str(df_draft)[:80])
        if df_draft:
            code, cf2 = _req(base, "POST", f"/api/kb/drafts/{df_draft['id']}/confirm", {"folder_id": fid1})
            ce = cf2.get("entry") or {}
            check("草稿确认入库后保留文件夹归属", code == 200 and ce.get("folder_id") == fid1, str(ce)[:90])
            if ce.get("id"):
                _req(base, "DELETE", f"/api/kb/entries/{ce['id']}")
        code, del_f1 = _req(base, "DELETE", f"/api/kb/folders/{fid1}")
        moved = next((e for e in del_f1.get("entries", []) if e.get("id") == fid_entry), {})
        check("删除文件夹不删知识，条目回到未分组", code == 200 and moved.get("folder_id") == "" and any(e.get("id") == fid_entry for e in del_f1.get("entries", [])), str(moved)[:90])
        if fid_entry:
            _req(base, "DELETE", f"/api/kb/entries/{fid_entry}")

        print("7c. 知识库图片：上传参考图生成知识草稿，确认入库后挂缩略图")
        code, pi = _req(base, "POST", "/api/kb/drafts/from-image", {
            "image_data": TINY_PNG_DATAURL, "filename": "参考平面.jpg", "kind": "参考图", "notes": "自检图片",
        })
        pi_draft = next((d for d in pi.get("drafts", []) if d.get("source") == "图片：参考平面.jpg"), None)
        check("上传参考图可生成知识草稿（AI 建议）", code == 200 and pi_draft is not None and pi_draft.get("image_kind") == "参考图" and "待确认" in (pi_draft.get("label") or ""), str(pi_draft)[:100])
        img_url = (pi_draft or {}).get("image_url", "")
        ok_img = False
        if img_url:
            try:
                with urllib.request.urlopen(base + img_url, timeout=10) as r:
                    ok_img = r.status == 200 and len(r.read()) > 100
            except Exception:
                ok_img = False
        check("知识图片可在页面打开（本机保存）", ok_img, img_url)
        pi_entry_id = ""
        if pi_draft:
            code, pc = _req(base, "POST", f"/api/kb/drafts/{pi_draft['id']}/confirm", {})
            pe = pc.get("entry") or {}
            pi_entry_id = pe.get("id", "")
            check("图片草稿确认入库后挂着缩略图", code == 200 and pe.get("image_url") == img_url and pe.get("image_kind") == "参考图", str(pe)[:100])
        if pi_entry_id:
            code, pd = _req(base, "DELETE", f"/api/kb/entries/{pi_entry_id}")
            gone = False
            if img_url:
                try:
                    urllib.request.urlopen(base + img_url, timeout=10)
                    gone = False
                except urllib.error.HTTPError as exc:
                    gone = exc.code == 404
                except Exception:
                    gone = False
            check("删除知识后对应图片一并清理", code == 200 and gone, img_url)
        code, pi2 = _req(base, "POST", "/api/kb/drafts/from-image", {
            "image_data": TINY_PNG_DATAURL, "filename": "条文截图.png", "kind": "规范条文截图", "notes": "自检条文",
        })
        pi2_draft = next((d for d in pi2.get("drafts", []) if d.get("source") == "图片：条文截图.png"), None)
        check("条文截图草稿会提示核对原文", code == 200 and pi2_draft is not None and "核对" in (pi2_draft.get("summary") or ""), str(pi2_draft)[:80])
        if pi2_draft:
            _req(base, "DELETE", f"/api/kb/drafts/{pi2_draft['id']}")

        # Word 资料解析
        from docx import Document
        doc = Document()
        doc.add_paragraph("某市文化设施设计导则：文化设施应设置连续无障碍通道，主要入口应设置无障碍坡道，具体坡度与宽度按现行规范执行。")
        table = doc.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "退线要求"
        table.rows[0].cells[1].text = "按道路等级核定，具体数值以正式文件为准"
        wbuf = io.BytesIO()
        doc.save(wbuf)
        w_url = "data:application/vnd.openxmlformats-officedocument.wordprocessingml.document;base64," + base64.b64encode(wbuf.getvalue()).decode("ascii")
        code, parsed_doc = _req(base, "POST", "/api/kb/parse-file", {"filename": "导则.docx", "file_data": w_url})
        check("可解析 Word 资料为文本（含表格）", code == 200 and "无障碍通道" in parsed_doc.get("text", "") and "退线要求" in parsed_doc.get("text", ""), str(parsed_doc)[:100])
        code, pdf_err = _req(base, "POST", "/api/kb/parse-file", {"filename": "资料.pdf", "file_data": "data:application/pdf;base64,JVBERi0xLjQ="})
        check("PDF 会给出明确提示", code == 400 and "PDF" in pdf_err.get("error", ""), str(pdf_err)[:80])

        print("8. 技能生成：AI 技能草案可编辑，用户确认后加入自定义技能")
        code, sf0 = _req(base, "GET", "/api/skill-factory")
        check("技能生成接口可读取", code == 200 and isinstance(sf0.get("drafts"), list), "")
        code, sfg = _req(base, "POST", "/api/skill-factory/generate", {"idea": "帮我检查无障碍设计要点并输出清单与修改建议"})
        sdrafts = sfg.get("drafts") or []
        sdraft = next((d for d in sdrafts if "自检" in str(d.get("name", ""))), None)
        check("可生成 AI 技能草案", code == 200 and sdraft is not None and sdraft.get("label") == "AI 建议（待确认）", str(sfg)[:100])
        sid = sdraft.get("id", "") if sdraft else ""
        if sid:
            code, sfu = _req(base, "POST", f"/api/skill-factory/drafts/{sid}", {"name": "自检：无障碍核对助手（已改）"})
            d2 = next((d for d in sfu.get("drafts", []) if d.get("id") == sid), {})
            check("技能草案可手动修改", code == 200 and "已改" in d2.get("name", ""), str(d2)[:80])
            check("确认前不加入自定义技能", all(s.get("name") != "自检：无障碍核对助手（已改）" for s in sfu.get("custom", [])), "")
            code, sfc = _req(base, "POST", f"/api/skill-factory/drafts/{sid}/confirm", {
                "name": "自检：无障碍核对助手（已改）", "purpose": "检查无障碍要点并给出建议清单",
            })
            custom = sfc.get("custom") or []
            sk = next((s for s in custom if s.get("name") == "自检：无障碍核对助手（已改）"), None)
            check("用户确认后加入自定义技能并移除草稿", code == 200 and sk is not None and sk.get("label") == "已确认（用户）" and not any(d.get("id") == sid for d in sfc.get("drafts", [])), str(sfc)[:100])
            if sk:
                added_custom_skill_id = sk.get("id", "")
                code, sfd = _req(base, "DELETE", f"/api/skill-factory/custom/{added_custom_skill_id}")
                added_custom_skill_id = ""
                check("自定义技能可删除", code == 200 and all(s.get("id") != sk.get("id") for s in sfd.get("custom", [])), "")

        print("8b. 插件化：不改主程序即可发现/停用/启用/试运行插件")
        code, pl0 = _req(base, "GET", "/api/plugins")
        ex = next((p for p in pl0.get("plugins", []) if p.get("id") == "drawing-checklist"), None)
        check("示例插件可被发现且健康", code == 200 and ex is not None and ex.get("healthy") and ex.get("enabled") and len(ex.get("permissions") or []) >= 1, str(ex)[:100])
        code, pt = _req(base, "POST", "/api/plugins/drawing-checklist/toggle", {"enabled": False})
        ex2 = next((p for p in pt.get("plugins", []) if p.get("id") == "drawing-checklist"), {})
        check("插件可停用", code == 200 and ex2.get("enabled") is False, str(ex2)[:80])
        code, pr_off = _req(base, "POST", "/api/plugins/drawing-checklist/run", {"project_id": TEST_PROJECT})
        check("停用后的插件不会执行并给出提示", code == 400 and "停用" in pr_off.get("error", ""), str(pr_off)[:80])
        _req(base, "POST", "/api/plugins/drawing-checklist/toggle", {"enabled": True})
        code, pr = _req(base, "POST", "/api/plugins/drawing-checklist/run", {"project_id": TEST_PROJECT})
        pr_run = pr.get("run") or {}
        check("启用后的插件可试运行并返回清单", code == 200 and "交付自检清单" in pr_run.get("result", "") and pr_run.get("project_id") == TEST_PROJECT, str(pr_run)[:90])
        pdir = WORKSPACE_ROOT / "plugins" / "selftest-plugin"
        try:
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / "plugin.json").write_text(json.dumps({
                "id": "selftest-plugin", "name": "自检插件", "version": "0.0.1",
                "description": "自检临时插件：回显项目名", "domain": "通用", "permissions": ["读取项目名称"],
                "entry": "main.py",
            }, ensure_ascii=False), encoding="utf-8")
            (pdir / "main.py").write_text(
                "def run(context):\n    return '自检插件收到项目：' + str(context.get('project_name') or '')\n",
                encoding="utf-8",
            )
            code, pl1 = _req(base, "GET", "/api/plugins")
            newp = next((p for p in pl1.get("plugins", []) if p.get("id") == "selftest-plugin"), None)
            check("放入插件文件夹即可被发现（不改主程序）", code == 200 and newp is not None and newp.get("healthy"), str(newp)[:90])
            code, pr_new = _req(base, "POST", "/api/plugins/selftest-plugin/run", {"project_id": TEST_PROJECT})
            check("新插件可直接试运行", code == 200 and "自检插件收到项目：" in (pr_new.get("run") or {}).get("result", ""), str(pr_new)[:100])
            (pdir / "plugin.json").write_text("{bad json", encoding="utf-8")
            code, pl_bad = _req(base, "GET", "/api/plugins")
            badp = next((p for p in pl_bad.get("plugins", []) if p.get("folder") == "selftest-plugin"), None)
            check("插件清单损坏时标为不健康并说明原因", code == 200 and badp is not None and badp.get("healthy") is False and bool(badp.get("error")), str(badp)[:90])
        finally:
            shutil.rmtree(pdir, ignore_errors=True)

        print("8c. 协作画布插件面板：插件结果作为参考卡片放到画布，可改可删")
        code, bd_before = _req(base, "GET", f"/api/projects/{TEST_PROJECT}/board")
        n_before = len(bd_before.get("cards", []))
        code, bpr = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/plugins/drawing-checklist/run", {})
        bcard = bpr.get("card") or {}
        check("画布上运行插件生成“插件结果”卡片", code == 200 and bcard.get("type") == "plugin" and "仅供参考" in (bcard.get("label") or "") and "交付自检清单" in (bcard.get("text") or "") and len(bpr.get("cards", [])) == n_before + 1, str(bcard)[:100])
        bcid = bcard.get("id", "")
        if bcid:
            code, bu = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/cards/{bcid}", {"text": "自检：主创手动修改插件结果"})
            check("插件结果卡片可手动编辑", code == 200 and any(c.get("id") == bcid and "主创手动修改" in (c.get("text") or "") for c in bu.get("cards", [])), "")
        _req(base, "POST", "/api/plugins/drawing-checklist/toggle", {"enabled": False})
        code, bpr_off = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/plugins/drawing-checklist/run", {})
        check("插件停用后画布面板不能运行它", code == 400 and "停用" in bpr_off.get("error", ""), str(bpr_off)[:80])
        _req(base, "POST", "/api/plugins/drawing-checklist/toggle", {"enabled": True})
        if bcid:
            code, bd_del = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{bcid}")
            check("插件结果卡片可删除", code == 200 and all(c.get("id") != bcid for c in bd_del.get("cards", [])), "")

        code1, _ = _req(base, "DELETE", f"/api/models/{added_model_id}")
        added_model_id = ""
        code2, _ = _req(base, "DELETE", f"/api/models/{added_vision_model_id}")
        added_vision_model_id = ""
        check("模型可删除", code1 == 200 and code2 == 200, f"{code1}/{code2}")
    except Exception as exc:  # noqa: BLE001
        failed.append(("自检异常", repr(exc)))
        print(f"  ✗ 自检异常：{exc}")
    finally:
        try:
            if added_model_id:
                _req(base, "DELETE", f"/api/models/{added_model_id}")
            if added_vision_model_id:
                _req(base, "DELETE", f"/api/models/{added_vision_model_id}")
            cur_models = _req(base, "GET", "/api/models")[1].get("models", [])
            for m in cur_models:
                if m.get("name") in (MOCK_MODEL, MOCK_VISION_MODEL):
                    _req(base, "DELETE", f"/api/models/{m['id']}")
            if added_kb_entry_id:
                _req(base, "DELETE", f"/api/kb/entries/{added_kb_entry_id}")
            kb_cur = _req(base, "GET", "/api/kb")[1]
            for e in kb_cur.get("entries", []):
                if str(e.get("title", "")).startswith("自检"):
                    _req(base, "DELETE", f"/api/kb/entries/{e['id']}")
            for f in sorted(kb_cur.get("folders", []), key=lambda x: 1 if x.get("parent_id") else 0, reverse=True):
                if str(f.get("name", "")).startswith("自检"):
                    _req(base, "DELETE", f"/api/kb/folders/{f['id']}")
            for d in kb_cur.get("drafts", []):
                if d.get("source") == "自检资料" or str(d.get("title", "")).startswith("自检"):
                    _req(base, "DELETE", f"/api/kb/drafts/{d['id']}")
            if added_custom_skill_id:
                _req(base, "DELETE", f"/api/skill-factory/custom/{added_custom_skill_id}")
            sf_cur = _req(base, "GET", "/api/skill-factory")[1]
            for d in sf_cur.get("drafts", []):
                if "自检" in str(d.get("name", "")):
                    _req(base, "DELETE", f"/api/skill-factory/drafts/{d['id']}")
            for s in sf_cur.get("custom", []):
                if "自检" in str(s.get("name", "")):
                    _req(base, "DELETE", f"/api/skill-factory/custom/{s['id']}")
            if added_template_id:
                _req(base, "DELETE", f"/api/templates/confirmed/{added_template_id}")
            if added_tpl_app_id:
                _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{added_tpl_app_id}")
            for _aid in extra_app_ids:
                _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{_aid}")
            tpl_cur = _req(base, "GET", "/api/templates")[1]
            for d in tpl_cur.get("drafts", []):
                if "自检" in str(d.get("name", "")):
                    _req(base, "DELETE", f"/api/templates/drafts/{d['id']}")
            for c in tpl_cur.get("confirmed", []):
                if "自检" in str(c.get("name", "")):
                    _req(base, "DELETE", f"/api/templates/confirmed/{c['id']}")
        except Exception:
            pass
        server.shutdown()
        server.server_close()
        mock.shutdown()
        mock.server_close()
        if project_dir.exists():
            shutil.rmtree(project_dir, ignore_errors=True)

    print(f"\n阶段 1 自检：通过 {len(passed)} 项，失败 {len(failed)} 项")
    if failed:
        for name, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print("阶段 1 自检通过 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
