# -*- coding: utf-8 -*-
"""解读卡与图纸模板重排（自检用例分区，由 selftest.py 统一调度）。"""
from __future__ import annotations

import base64
import io
import urllib.request

from .selftest_support import (Ctx, req as _req, MOCK_IMAGE_MODEL, TEST_PROJECT, TEST_SECRET, jpeg_dataurl)


def part_refcards(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("3c. 参考图/草图解读卡：AI 建议可编辑，确认后带入 AI 上下文")
    img_url = jpeg_dataurl()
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


def part_aigen(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("3e. AI 生图（试用）：出图存进项目、标 AI 建议，确认后才变已确认")
    code, cur = _req(base, "GET", "/api/models")
    for m in cur.get("models", []):
        if m.get("name") == MOCK_IMAGE_MODEL:
            _req(base, "DELETE", f"/api/models/{m['id']}")
    code, created = _req(base, "POST", "/api/models", {
        "name": MOCK_IMAGE_MODEL, "kind": "image",
        "base_url": f"http://127.0.0.1:{ctx.mock_port}/v1",
        "model": "mock-image", "api_key": TEST_SECRET, "timeout": 20, "is_default": True,
    })
    model_id = (created.get("model") or {}).get("id", "")
    check("可保存“生成图片”模型来源", code == 200 and bool(model_id), str(created)[:120])
    if not model_id:
        return
    code, gen = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/ai-images", {
        "prompt": "自检：江南院落建筑效果图", "size": "1024x1024", "note": "自检用",
    })
    items = gen.get("items") or []
    item = items[0] if items else {}
    check("可用生图模型出图并标“AI 建议（待确认）”",
          code == 200 and bool(item) and item.get("label") == "AI 建议（待确认）" and item.get("status") == "pending",
          str(gen)[:120])
    iid = item.get("id", "")
    disk = ctx.project_dir / "studio" / "ai_images" / str(item.get("file") or "")
    check("生成图片已存进项目目录", bool(iid) and disk.exists() and disk.stat().st_size > 0, str(disk))
    fetched = b""
    if item.get("image_url"):
        with urllib.request.urlopen(base + item["image_url"], timeout=20) as resp:
            fetched = resp.read(64)
    check("生成图片可通过项目文件地址访问", fetched[:8] == b"\x89PNG\r\n\x1a\n", fetched[:8])
    if iid:
        code, conf = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/ai-images/{iid}/confirm", {})
        c2 = next((x for x in conf.get("items", []) if x.get("id") == iid), {})
        check("确认后图片标为“已确认（用户）”", code == 200 and c2.get("status") == "confirmed" and c2.get("label") == "已确认（用户）", str(c2)[:90])
        code, dele = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/ai-images/{iid}")
        check("删除后条目与图片文件一并清理", code == 200 and all(x.get("id") != iid for x in dele.get("items", [])) and not disk.exists(), "")
    if model_id:
        _req(base, "DELETE", f"/api/models/{model_id}")


def part_templates(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    img_url = jpeg_dataurl()
    from PIL import Image as _Image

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
        ctx.template_id = new_tpl.get("id", "")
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
        if assets and ctx.template_id:
            code, applied = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps", {
                "template_id": ctx.template_id, "source_rel": assets[0]["rel"], "title": "自检重排", "subtitle": "版式复用测试",
            })
            aitem = applied.get("item") or {}
            ctx.tpl_app_id = aitem.get("id", "")
            check("可按模板重排生成排版图（标 AI 建议）", code == 200 and ctx.tpl_app_id and aitem.get("label") == "AI 建议（待确认）", str(aitem)[:100])
            if ctx.tpl_app_id:
                code, img_check = _req(base, "GET", aitem.get("image_url", ""))
                check("重排排版图可打开", code == 200 and len(img_check.get("_raw", "")) > 5000, str(code))
                code, appc = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps/{ctx.tpl_app_id}", {})
                citem = appc.get("item") or {}
                check("重排排版图确认后生效", code == 200 and citem.get("status") == "confirmed" and citem.get("label") == "已确认（用户）", str(citem)[:90])
                code, appd = _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/template-apps/{ctx.tpl_app_id}")
                ctx.tpl_app_id = ""
                check("重排排版图可删除", code == 200 and all(x.get("id") != aitem.get("id") for x in appd.get("items", [])), "")

            code, tpl_state = _req(base, "GET", "/api/templates")
            presets = tpl_state.get("presets") or []
            check("内置 3 个常用预置版式（离线可用）", code == 200 and len(presets) == 3, str(len(presets)))
            code, upd_tpl = _req(base, "POST", f"/api/templates/confirmed/{ctx.template_id}", {"name": "自检：左图右文展板（用户改名）"})
            ut = upd_tpl.get("template") or {}
            check("已确认模板可编辑并保持已确认", code == 200 and "用户改名" in ut.get("name", "") and ut.get("label") == "已确认（用户）", str(ut)[:90])
            code, pre_app = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/template-apps", {
                "template_id": "preset-top", "source_rels": [assets[0]["rel"]],
                "title": "自检预置重排", "subtitle": "预置版式与说明要点", "notes": "自检说明要点一\n自检说明要点二",
            })
            pre_item = (pre_app.get("created") or [{}])[0]
            if pre_item.get("id"):
                ctx.extra_app_ids.append(pre_item["id"])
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
                    "template_id": ctx.template_id, "source_rels": rels2,
                    "title": "自检批量重排", "subtitle": "批量测试", "notes": "批量说明要点",
                })
                created = batch.get("created") or []
                ctx.extra_app_ids.extend([c["id"] for c in created if c.get("id")])
                check("可一次选择多张图片批量重排", code == 200 and len(created) == 2 and all(c.get("label") == "AI 建议（待确认）" for c in created), str(len(created)))
