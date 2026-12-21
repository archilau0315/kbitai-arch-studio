# -*- coding: utf-8 -*-
"""知识库、技能生成与插件（自检用例分区，由 selftest.py 统一调度）。"""
from __future__ import annotations

import base64
import io
import json
import shutil
import urllib.error
import urllib.request

from .selftest_support import (Ctx, req as _req, TEST_PROJECT, TINY_PNG_DATAURL)
from .paths import WORKSPACE_ROOT
from . import kbdedupe

# 7 与 7b 两个分区共用的导入资料样例
SAMPLE = ("某市规划管理技术规定：建筑退让道路红线距离按道路等级确定，主要道路不少于 10 米；"
          "绿地率按用地面积计算，屋顶绿化折算比例需按地方规定执行，具体条款以正式文件为准。")


def part_kb(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    kbdedupe.forget(kbdedupe.text_hash(SAMPLE))  # 自检资料不受上次运行的重复记录影响
    print("7. 知识库：导入资料生成 AI 建议卡片，可修改、确认后入库、可删")
    code, kb0 = _req(base, "GET", "/api/kb")
    total0 = kb0.get("total", 0)
    check("知识库可读取且带 8 个类别", code == 200 and total0 >= 40 and len(kb0.get("categories", [])) == 8, str(total0))
    code, ext = _req(base, "POST", "/api/kb/drafts/extract", {"text": SAMPLE, "source_name": "自检资料"})
    auto_ids = ext.get("auto_added") or []
    auto_entry = next((e for e in ext.get("entries", []) if e.get("source") == "自检资料"), None)
    check("导入资料够完整的卡片自动入库", code == 200 and bool(auto_ids) and auto_entry is not None
          and ext.get("total", 0) == total0 + len(auto_ids), str(ext)[:160])
    check("自动入库条目标为 AI 建议（待确认）", bool(auto_entry) and "自动入库" in (auto_entry.get("source_type") or "")
          and "待确认" in (auto_entry.get("source_type") or ""), str(auto_entry)[:100])
    code, rv = _req(base, "POST", "/api/kb/entries/revoke", {"ids": auto_ids})
    check("自动入库可一键撤回", code == 200 and rv.get("revoked") == len(auto_ids) and rv.get("total") == total0,
          str(rv.get("revoked")))
    code, ext = _req(base, "POST", "/api/kb/drafts/extract", {"text": SAMPLE, "source_name": "自检资料", "drafts_only": True})
    drafts = ext.get("drafts") or []
    sdraft = next((d for d in drafts if d.get("source") == "自检资料"), None)
    check("谨慎模式（drafts_only）导入只出草稿", code == 200 and sdraft is not None and not ext.get("auto_added"), str(ext)[:160])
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
        ctx.kb_entry_id = new_entry.get("id", "")
        check("入库知识保留修改内容与类别", "主创已修改" in new_entry.get("title", "") and new_entry.get("category") == "regulation", str(new_entry)[:100])
        code, upd_e = _req(base, "POST", f"/api/kb/entries/{ctx.kb_entry_id}", {"summary": "主创二次修改摘要"})
        check("已有知识可修改", code == 200 and any(e.get("id") == ctx.kb_entry_id and e.get("summary") == "主创二次修改摘要" for e in upd_e.get("entries", [])), "")
        code, del_e = _req(base, "DELETE", f"/api/kb/entries/{ctx.kb_entry_id}")
        ctx.kb_entry_id = ""
        check("已有知识可删除", code == 200 and del_e.get("total") == total0, str(del_e.get("total")))


def part_kb_folders(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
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
    code, df = _req(base, "POST", "/api/kb/drafts/extract",
                    {"text": SAMPLE, "source_name": "自检文件夹资料", "folder_id": fid1, "drafts_only": True})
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


def part_kb_images(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    print("7c. 知识库图片：上传参考图生成知识草稿，确认入库后挂缩略图")
    code, pi = _req(base, "POST", "/api/kb/drafts/from-image", {
        "image_data": TINY_PNG_DATAURL, "filename": "参考平面.jpg", "kind": "参考图", "notes": "自检图片", "drafts_only": True,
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
    code, pi3 = _req(base, "POST", "/api/kb/drafts/from-image", {
        "image_data": TINY_PNG_DATAURL, "filename": "自动入库图.jpg", "kind": "参考图", "notes": "自检自动入库",
    })
    auto3 = pi3.get("auto_added") or []
    auto3_entry = next((e for e in pi3.get("entries", []) if e.get("source") == "图片：自动入库图.jpg"), None)
    check("图片够完整时自动入库并挂缩略图", code == 200 and bool(auto3) and auto3_entry is not None
          and bool(auto3_entry.get("image_url")), str(auto3_entry)[:100])
    if auto3:
        code, rv3 = _req(base, "POST", "/api/kb/entries/revoke", {"ids": auto3})
        check("图片自动入库也可一键撤回", code == 200 and rv3.get("revoked") == len(auto3), str(rv3.get("revoked")))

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


def part_skill_factory(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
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
            ctx.custom_skill_id = sk.get("id", "")
            code, sfd = _req(base, "DELETE", f"/api/skill-factory/custom/{ctx.custom_skill_id}")
            ctx.custom_skill_id = ""
            check("自定义技能可删除", code == 200 and all(s.get("id") != sk.get("id") for s in sfd.get("custom", [])), "")


def part_plugins(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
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


def part_board_plugins(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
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
    code, assets = _req(base, "GET", "/api/board-assets")
    plugin_asset = next((p for p in assets.get("plugins", []) if p.get("id") == "drawing-checklist"), None)
    check("统一资产面板包含已启用且健康的插件", code == 200 and plugin_asset is not None, str(assets.get("error", "")))
    code, made = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/reference", {
        "kind": "plugin", "ref_id": "drawing-checklist", "title": "不可信标题", "text": "", "x": 730, "y": 460,
    })
    node = made.get("card") or {}
    node_id = node.get("id", "")
    check("插件可拖入指定位置形成待运行节点，名称取自插件清单",
          code == 200 and node.get("type") == "reference" and node.get("ref_kind") == "plugin"
          and node.get("status") == "ready" and node.get("run_count") == 0
          and node.get("title") == (plugin_asset or {}).get("title") and node.get("x") == 730 and node.get("y") == 460,
          str(made.get("error", "")))
    code, run1 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/plugins/drawing-checklist/run", {"source_id": node_id})
    result1 = run1.get("card") or {}
    source1 = next((c for c in run1.get("cards", []) if c.get("id") == node_id), {})
    check("插件节点运行后来源连线与运行次数完整",
          code == 200 and result1.get("parent_id") == node_id and source1.get("run_count") == 1
          and result1.get("x") == node.get("x", 0) + 340, str(run1.get("error", "")))
    code, run2 = _req(base, "POST", f"/api/projects/{TEST_PROJECT}/board/plugins/drawing-checklist/run", {"source_id": node_id})
    result2 = run2.get("card") or {}
    source2 = next((c for c in run2.get("cards", []) if c.get("id") == node_id), {})
    ids = {c.get("id") for c in run2.get("cards", [])}
    check("重复运行保留两份独立结果，不覆盖旧结果",
          code == 200 and result2.get("id") != result1.get("id") and result1.get("id") in ids
          and result2.get("parent_id") == node_id and source2.get("run_count") == 2, str(run2.get("error", "")))
    if node_id:
        _req(base, "DELETE", f"/api/projects/{TEST_PROJECT}/board/cards/{node_id}")


def part_models_cleanup(ctx: Ctx) -> None:
    base = ctx.base
    check = ctx.check
    code1, _ = _req(base, "DELETE", f"/api/models/{ctx.model_id}")
    ctx.model_id = ""
    code2, _ = _req(base, "DELETE", f"/api/models/{ctx.vision_model_id}")
    ctx.vision_model_id = ""
    check("模型可删除", code1 == 200 and code2 == 200, f"{code1}/{code2}")
