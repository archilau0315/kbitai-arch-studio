// 知识库交互：导入资料、批量确认、拖拽与删除。

import { $, $$, S, api, toast } from "./core.js";
import { t } from "./i18n.js";
import { loadKb, renderKb } from "./kb.js";

function bindKb() {
  $$("[data-kb-cat]").forEach((b) => b.addEventListener("click", () => {
    S.kbCategory = S.kbCategory === b.dataset.kbCat ? "" : b.dataset.kbCat;
    renderKb();
  }));
  const search = $("#kb-search-input");
  const doSearch = () => { S.kbQuery = (search && search.value || "").trim(); renderKb(); };
  const btnSearch = $("#btn-kb-search");
  if (btnSearch) btnSearch.addEventListener("click", doSearch);
  if (search) search.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doSearch(); } });
  const btnClear = $("#btn-kb-clear");
  if (btnClear) btnClear.addEventListener("click", () => {
    S.kbQuery = ""; S.kbCategory = ""; S.kbFolder = ""; S.kbEditing = null; renderKb();
  });

  $$("[data-kb-folder]").forEach((b) => b.addEventListener("click", () => {
    S.kbFolder = b.dataset.kbFolder || "";
    renderKb();
  }));
  const btnFolderAdd = $("#btn-kb-folder-add");
  if (btnFolderAdd) btnFolderAdd.addEventListener("click", async () => {
    const name = (($("#kb-folder-name") || {}).value || "").trim();
    const parentId = (($("#kb-folder-parent") || {}).value || "");
    if (!name) return toast("请先填写文件夹名称", "bad");
    try {
      const data = await api("/api/kb/folders", { method: "POST", body: { name, parent_id: parentId } });
      S.kb = data;
      S.kbFolder = (data.folder || {}).id || S.kbFolder;
      renderKb();
      toast("文件夹已新建", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });
  const btnFolderRename = $("#btn-kb-folder-rename");
  if (btnFolderRename) btnFolderRename.addEventListener("click", async () => {
    const name = (($("#kb-folder-rename") || {}).value || "").trim();
    if (!name) return toast("请填写文件夹名称", "bad");
    try {
      const data = await api(`/api/kb/folders/${encodeURIComponent(S.kbFolder)}`, { method: "POST", body: { name } });
      S.kb = data;
      renderKb();
      toast("文件夹已改名", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });
  const btnFolderDel = $("#btn-kb-folder-del");
  if (btnFolderDel) btnFolderDel.addEventListener("click", async () => {
    if (!window.confirm("确认删除这个文件夹吗？里面的知识不会删除，会回到上一级或“未分组”。")) return;
    try {
      const data = await api(`/api/kb/folders/${encodeURIComponent(S.kbFolder)}`, { method: "DELETE" });
      S.kb = data;
      S.kbFolder = "";
      renderKb();
      toast("文件夹已删除，知识本身都保留", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });

  const imgInput = $("#kb-import-image");
  if (imgInput) imgInput.addEventListener("change", () => {
    const file = imgInput.files && imgInput.files[0];
    if (!file || S.kbExtractBusy) return;
    if (file.size > 10 * 1024 * 1024) {
      imgInput.value = "";
      return toast("图片太大了，请上传 10MB 以内的图片", "bad");
    }
    const kind = (($("#kb-img-kind") || {}).value || "参考图");
    const notes = (($("#kb-img-notes") || {}).value || "").trim();
    const folderId = (($("#kb-import-folder") || {}).value || "");
    const reader = new FileReader();
    reader.onload = async () => {
      S.kbExtractBusy = true;
      S.kbImportMsg = t(`AI 正在看图整理：${file.name}`);
      renderKb();
      try {
        const data = await api("/api/kb/drafts/from-image", {
          method: "POST",
          body: { image_data: reader.result, filename: file.name, kind, notes, folder_id: folderId },
        });
        S.kb = data;
        S.kbAuto = data.auto_added || [];
        S.kbExtractBusy = false;
        const autoN = S.kbAuto.length;
        S.kbImportMsg = autoN
          ? t(`已为图片“${file.name}”自动入库 ${autoN} 条（AI 建议，待确认）`)
          : t(`已为图片“${file.name}”生成知识草稿（内容需先核对，留作草稿）`);
        renderKb();
        toast(autoN
          ? t(`已为图片自动入库 ${autoN} 条知识（AI 建议，待确认，可一键撤回）`)
          : "已生成图片知识草稿（AI 建议，待您确认）", "ok");
      } catch (e) {
        S.kbExtractBusy = false;
        S.kbImportMsg = "";
        renderKb();
        toast(e.message, "bad");
      }
    };
    reader.readAsDataURL(file);
  });

  const dirInput = $("#kb-import-dir");
  if (dirInput) dirInput.addEventListener("change", async () => {
    if (S.kbExtractBusy) return;
    const picked = Array.from(dirInput.files || []);
    const files = picked.filter((f) => /\.(md|markdown|txt|docx|pdf)$/i.test(f.name));
    const skipped = picked.length - files.length;
    if (!files.length) {
      dirInput.value = "";
      return toast("所选文件夹里没有可读的 .md / .txt / .docx / .pdf 文件", "bad");
    }
    if (files.length > 20) {
      dirInput.value = "";
      return toast("一次最多导入 20 个文件，请分批选择", "bad");
    }
    const folderId = (($("#kb-import-folder") || {}).value || "");
    S.kbExtractBusy = true;
    S.kbImportMsg = t(`准备导入 ${files.length} 个文件…`);
    renderKb();
    const readDataUrl = (file) => new Promise((res, rej) => {
      const r = new FileReader();
      r.onload = () => res(r.result);
      r.onerror = () => rej(new Error("文件读取失败"));
      r.readAsDataURL(file);
    });
    const readText = (file) => new Promise((res, rej) => {
      const r = new FileReader();
      r.onload = () => res(String(r.result || ""));
      r.onerror = () => rej(new Error("文件读取失败"));
      r.readAsText(file, "utf-8");
    });
    let okCount = 0;
    const autoIds = [];
    let keptTotal = 0;
    let lastState = null;
    const fails = [];
    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      S.kbImportMsg = t(`正在处理 ${i + 1}/${files.length}：${f.name}`);
      const st = $("#kb-import-status");
      if (st) st.textContent = S.kbImportMsg;
      try {
        let text = "";
        if (/\.(docx|pdf)$/i.test(f.name)) {
          const parsed = await api("/api/kb/parse-file", { method: "POST", body: { filename: f.name, file_data: await readDataUrl(f) } });
          text = parsed.text || "";
        } else {
          text = await readText(f);
        }
        if (!text || text.trim().length < 20) { fails.push(f.name + "（可读文字太少）"); continue; }
        const data = await api("/api/kb/drafts/extract", {
          method: "POST",
          body: { text: text.slice(0, 12000), source_name: f.name.replace(/\.[^.]+$/, ""), folder_id: folderId },
        });
        lastState = data;
        if (data.duplicate) { fails.push(f.name + "（这份资料已经导入过）"); continue; }
        autoIds.push(...(data.auto_added || []));
        keptTotal += data.auto_kept || 0;
        okCount += 1;
      } catch (e) {
        fails.push(f.name + "（" + e.message + "）");
      }
    }
    if (lastState) S.kb = lastState; else await loadKb();
    S.kbAuto = autoIds;
    S.kbExtractBusy = false;
    S.kbImportMsg = t("文件夹导入完成：成功 {ok} 份，自动入库 {auto} 条{draft}{fails}{skipped}。可直接用，也可一键撤回。", {
      ok: okCount,
      auto: autoIds.length,
      draft: keptTotal ? t("，留作草稿 {n} 条待您确认", { n: keptTotal }) : "",
      fails: fails.length ? t("，未处理 {n} 份（{list}）", { n: fails.length, list: fails.slice(0, 3).join("；") }) : "",
      skipped: skipped ? t("；跳过不支持格式 {n} 个", { n: skipped }) : "",
    });
    dirInput.value = "";
    renderKb();
    toast(okCount
      ? t("已整理 {ok} 份资料：自动入库 {n} 条（AI 建议，待确认）", { ok: okCount, n: autoIds.length })
      : "没有成功整理出草稿，请看看提示", okCount ? "ok" : "bad");
  });

  const fileInput = $("#kb-import-file");
  if (fileInput) fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file) return;
    const reader = new FileReader();
    const stem = file.name.replace(/\.[^.]+$/, "");
    const fill = (text, note) => {
      const ta = $("#kb-import-text"); if (ta) ta.value = text;
      const src = $("#kb-import-source"); if (src && !src.value.trim()) src.value = stem;
      fileInput.value = "";
      toast(note || "已读入文件内容，点右侧按钮让 AI 整理", "ok");
    };
    if (/\.(docx|pdf)$/i.test(file.name)) {
      const isPdf = /\.pdf$/i.test(file.name);
      reader.onload = async () => {
        try {
          const data = await api("/api/kb/parse-file", { method: "POST", body: { filename: file.name, file_data: reader.result } });
          const name = isPdf ? "PDF" : "Word";
          fill(data.text || "", data.truncated
            ? `已读入 ${name} 内容（超出部分已截断），可点右侧按钮让 AI 整理`
            : `已读入 ${name} 内容，点右侧按钮让 AI 整理`);
        } catch (e) {
          fileInput.value = "";
          toast(e.message, "bad");
        }
      };
      reader.readAsDataURL(file);
    } else if (/\.(md|markdown|txt)$/i.test(file.name)) {
      reader.onload = () => fill(String(reader.result || ""));
      reader.readAsText(file, "utf-8");
    } else {
      fileInput.value = "";
      toast("目前支持 .md / .txt / .docx / .pdf；扫描版 PDF 请改用图片导入", "bad");
    }
  });

  const btnUrl = $("#btn-kb-url");
  if (btnUrl) btnUrl.addEventListener("click", async () => {
    const url = ((($("#kb-import-url") || {}).value) || "").trim();
    if (!url) return toast("请先粘贴网址", "bad");
    S.kbUrlBusy = true;
    renderKb();
    const inputAfter = $("#kb-import-url"); if (inputAfter) inputAfter.value = url;
    try {
      const data = await api("/api/kb/from-url", { method: "POST", body: { url } });
      S.kbUrlBusy = false;
      renderKb();
      const ta = $("#kb-import-text"); if (ta) ta.value = data.text || "";
      const src = $("#kb-import-source"); if (src && !src.value.trim()) src.value = data.title || data.url || "";
      const urlAfter = $("#kb-import-url"); if (urlAfter) urlAfter.value = url;
      toast(data.truncated
        ? "已取回网页正文（超出部分已截断），点“AI 整理为知识卡片”继续"
        : "已取回网页正文，点“AI 整理为知识卡片”继续", "ok");
    } catch (e) {
      S.kbUrlBusy = false;
      renderKb();
      toast(e.message, "bad");
    }
  });

  const btnExtract = $("#btn-kb-extract");
  if (btnExtract) btnExtract.addEventListener("click", async () => {
    const text = (($("#kb-import-text") || {}).value || "").trim();
    const sourceName = (($("#kb-import-source") || {}).value || "").trim();
    const folderId = (($("#kb-import-folder") || {}).value || "");
    if (!text) return toast("请先粘贴资料文字或选择 .md / .txt 文件", "bad");
    S.kbExtractBusy = true;
    renderKb();
    const taAfter = $("#kb-import-text"); if (taAfter) taAfter.value = text;
    const srcAfter = $("#kb-import-source"); if (srcAfter) srcAfter.value = sourceName;
    try {
      const data = await api("/api/kb/drafts/extract", { method: "POST", body: { text, source_name: sourceName, folder_id: folderId } });
      S.kb = data;
      S.kbAuto = data.auto_added || [];
      S.kbExtractBusy = false;
      renderKb();
      if (data.duplicate) return toast(data.message || "同一份资料已经导入过，本次不重复入库");
      const n = S.kbAuto.length;
      toast(n
        ? t("AI 已整理并自动入库 {n} 条（AI 建议，待确认，可一键撤回）", { n })
        : "AI 已整理出知识草稿（内容不够完整，留作草稿待您确认）", "ok");
    } catch (e) {
      S.kbExtractBusy = false;
      renderKb();
      toast(e.message, "bad");
    }
  });

  const readForm = (scope, attr) => {
    const obj = {};
    $$(`[data-${attr}]`, scope).forEach((el) => {
      const key = el.dataset[attr];
      if (key) obj[key] = (el.value || "").trim();
    });
    return obj;
  };

  const btnNew = $("#btn-kb-new");
  if (btnNew) btnNew.addEventListener("click", () => {
    const defaultFolder = S.kbFolder && S.kbFolder !== "__none__" ? S.kbFolder : "";
    S.kbEditing = { id: "", category: "principle", title: "", summary: "", tags: "", content: "", source: "主创补充", folder_id: defaultFolder };
    renderKb();
  });
  const btnCancel = $("#btn-kb-cancel");
  if (btnCancel) btnCancel.addEventListener("click", () => { S.kbEditing = null; renderKb(); });
  const btnSave = $("#btn-kb-save");
  if (btnSave) btnSave.addEventListener("click", async () => {
    const form = $(".kb-edit-card");
    const payload = readForm(form, "ef");
    if (!payload.title || !payload.summary) return toast("标题和摘要不能为空", "bad");
    try {
      const editing = S.kbEditing || {};
      const path = editing.id ? `/api/kb/entries/${encodeURIComponent(editing.id)}` : "/api/kb/entries";
      const data = await api(path, { method: "POST", body: payload });
      S.kb = data;
      S.kbEditing = null;
      renderKb();
      toast(editing.id ? "知识已修改并生效" : "新知识已添加并生效", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });

  $$("[data-kb-edit]").forEach((b) => b.addEventListener("click", () => {
    const e = (S.kb.entries || []).find((x) => x.id === b.dataset.kbEdit);
    if (!e) return;
    S.kbEditing = {
      id: e.id, category: e.category, title: e.title, summary: e.summary,
      tags: (e.tags || []).join(", "), content: (e.content || []).join("\n"), source: e.source || "",
      folder_id: e.folder_id || "",
    };
    renderKb();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  $$("[data-kb-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认删除这条知识吗？删除后会立即从知识库移除。")) return;
    try {
      const data = await api(`/api/kb/entries/${encodeURIComponent(b.dataset.kbDel)}`, { method: "DELETE" });
      S.kb = data;
      renderKb();
      toast("知识已删除", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));

  $$("[data-draft-card]").forEach((card) => {
    const did = card.dataset.draftCard;
    const payload = () => readForm(card, "df");
    const saveBtn = card.querySelector("[data-draft-save]");
    const confBtn = card.querySelector("[data-draft-confirm]");
    const delBtn = card.querySelector("[data-draft-del]");
    if (saveBtn) saveBtn.addEventListener("click", async () => {
      try {
        const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}`, { method: "POST", body: payload() });
        S.kb = data;
        renderKb();
        toast("草稿修改已保存；确认后才入库", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    if (confBtn) confBtn.addEventListener("click", async () => {
      if (!window.confirm("确认把这张知识卡片写入正式知识库吗？")) return;
      try {
        const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}/confirm`, { method: "POST", body: payload() });
        S.kb = data;
        renderKb();
        toast("已确认入库，知识库已更新", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    if (delBtn) delBtn.addEventListener("click", async () => {
      if (!window.confirm("确认删除这张 AI 草稿吗？")) return;
      try {
        const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}`, { method: "DELETE" });
        S.kb = data;
        renderKb();
        toast("草稿已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
  });
  // 草稿勾选与批量处理：省掉逐条点五次
  $$("[data-draft-pick]").forEach((box) => box.addEventListener("change", () => {
    const id = box.dataset.draftPick;
    if (box.checked) S.kbPick[id] = true;
    else delete S.kbPick[id];
    renderKb();
  }));
  const allBox = $("[data-draft-all]");
  if (allBox) allBox.addEventListener("change", () => {
    const drafts = (S.kb || {}).drafts || [];
    S.kbPick = {};
    if (allBox.checked) drafts.forEach((d) => { S.kbPick[d.id] = true; });
    renderKb();
  });
  $$("[data-draft-batch]").forEach((btn) => btn.addEventListener("click", async () => {
    const ids = Object.keys(S.kbPick).filter((id) => S.kbPick[id]);
    if (!ids.length) return toast("请先勾选草稿", "bad");
    const mode = btn.dataset.draftBatch;
    const word = t(mode === "del" ? "删除" : "确认入库");
    if (!window.confirm(t(`确认对已勾选的 ${ids.length} 条草稿执行“${word}”吗？`))) return;
    S.kbBatchBusy = true;
    renderKb();
    try {
      const url = mode === "del" ? "/api/kb/drafts/discard-batch" : "/api/kb/drafts/confirm-batch";
      const data = await api(url, { method: "POST", body: { ids } });
      S.kb = data;
      S.kbPick = {};
      S.kbBatchBusy = false;
      renderKb();
      if (mode === "del") {
        toast(`已删除 ${data.discarded || 0} 条草稿`, "ok");
      } else {
        const failed = (data.failed || []).length;
        toast(failed
          ? `已确认 ${data.confirmed || 0} 条；${failed} 条失败（多为类别或标题为空，请单独处理）`
          : `已确认 ${data.confirmed || 0} 条知识卡片入库`, failed ? "bad" : "ok");
      }
    } catch (e) {
      S.kbBatchBusy = false;
      renderKb();
      toast(e.message, "bad");
    }
  }));

  // 自动入库后的一键撤回
  const btnUndo = $("[data-kb-auto-undo]");
  if (btnUndo) btnUndo.addEventListener("click", async () => {
    const ids = S.kbAuto || [];
    if (!ids.length) return;
    if (!window.confirm(t(`确认撤回本次自动入库的 ${ids.length} 条知识吗？撤回后需要重新导入。`))) return;
    try {
      const data = await api("/api/kb/entries/revoke", { method: "POST", body: { ids } });
      S.kb = data;
      S.kbAuto = [];
      renderKb();
      toast(t("已撤回 {n} 条自动入库的知识", { n: data.revoked || 0 }), "ok");
    } catch (e) { toast(e.message, "bad"); }
  });
}

export { bindKb };
