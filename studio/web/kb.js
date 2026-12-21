// 知识库视图：分类、文件夹、卡片列表与编辑表单。

import { $, S, api, esc, toast } from "./core.js";
import { bindKb } from "./kb_bind.js";
import { tx } from "./i18n.js";

// ---------- 知识库视图 ----------
async function loadKb() {
  try {
    const data = await api("/api/kb");
    S.kb = data;
  } catch (e) {
    S.kb = { total: 0, categories: [], entries: [], drafts: [] };
    toast(e.message, "bad");
  }
}

function kbCategories() {
  return (S.kb && S.kb.categories) || [
    { key: "regulation", label: "规范标准" }, { key: "principle", label: "设计原理" },
    { key: "typology", label: "类型策略" }, { key: "case", label: "案例参考" },
    { key: "material", label: "材料构造" }, { key: "climate", label: "气候地域" },
    { key: "presentation", label: "表达汇报" }, { key: "lesson", label: "经验复盘" },
  ];
}

function kbCatOptions(selected) {
  return kbCategories().map((c) => `<option value="${esc(c.key)}" ${c.key === selected ? "selected" : ""}>${esc(c.label)}</option>`).join("");
}

function kbFolders() {
  return (S.kb && S.kb.folders) || [];
}

function kbFolderOptions(selected, topOnly) {
  const folders = kbFolders();
  const opts = [`<option value="">${topOnly ? "顶层文件夹" : "未分组（不放进文件夹）"}</option>`];
  const add = (parentId, depth) => {
    folders.filter((f) => (f.parent_id || "") === parentId).forEach((f) => {
      opts.push(`<option value="${esc(f.id)}" ${f.id === selected ? "selected" : ""}>${depth ? "　└ " : ""}${esc(f.name)}</option>`);
      if (!topOnly && !depth) add(f.id, depth + 1);
    });
  };
  add("", 0);
  return opts.join("");
}

function kbFolderTreeIds(folderId) {
  const ids = [folderId];
  kbFolders().forEach((f) => { if ((f.parent_id || "") === folderId) ids.push(f.id); });
  return ids;
}

function renderKbFoldersCard(kb) {
  const folders = kbFolders();
  const tops = folders.filter((f) => !(f.parent_id || ""));
  const chip = (fid, label, count, depth) => `<button class="kb-folder-chip ${S.kbFolder === fid ? "active" : ""}" data-kb-folder="${esc(fid)}" style="${depth ? "margin-left:16px" : ""}">${depth ? "└ " : ""}${esc(label)}（${count || 0}）</button>`;
  const chips = [chip("", "全部", kb.total || 0, 0), chip("__none__", "未分组", kb.ungrouped || 0, 0)];
  tops.forEach((f) => {
    chips.push(chip(f.id, f.name, f.count, 0));
    folders.filter((c) => (c.parent_id || "") === f.id).forEach((c) => chips.push(chip(c.id, c.name, c.count, 1)));
  });
  const selected = folders.find((f) => f.id === S.kbFolder);
  const topOptions = [`<option value="">顶层文件夹</option>`]
    .concat(tops.map((f) => `<option value="${esc(f.id)}">${esc(f.name)}</option>`)).join("");
  return `<div class="card" style="margin-top:14px" id="kb-folders-card">
    <div class="card-head">
      <div><h3 class="card-title">专题文件夹（${folders.length}）</h3><p class="card-desc">用文件夹按专题整理知识（最多两层，例如“本地规范 / 退线”）；点击文件夹可只看这里面的知识，与上方 8 大类别、搜索可同时使用。删除文件夹不会删知识，里面的知识会回到上一级或“未分组”。</p></div>
    </div>
    <div class="kb-folder-bar">${chips.join("")}</div>
    <div class="kb-import-row" style="margin-top:9px">
      <select class="select" id="kb-folder-parent" style="max-width:190px;padding:7px 9px">${topOptions}</select>
      <input class="input" id="kb-folder-name" maxlength="40" placeholder="新文件夹名称，例如：江南建筑 / 屋面做法" style="max-width:300px" />
      <button class="btn primary" id="btn-kb-folder-add">新建文件夹</button>
      <span class="hint">${folders.length >= 60 ? "文件夹已达上限 60 个" : "放在顶层，或选一个顶层文件夹作为上级"}</span>
    </div>
    ${selected ? `<div class="kb-import-row" style="margin-top:8px">
      <span class="hint">当前文件夹：</span>
      <input class="input" id="kb-folder-rename" maxlength="40" value="${esc(selected.name)}" style="max-width:300px" />
      <button class="btn" id="btn-kb-folder-rename">改名</button>
      <button class="btn danger" id="btn-kb-folder-del">删除文件夹</button>
    </div>` : ""}
  </div>`;
}

function renderKbEditForm() {
  const e = S.kbEditing;
  if (!e) return `<button class="btn" id="btn-kb-new">＋ 新增一条知识</button>`;
  return `<div class="kb-edit-card">
    <div class="card-desc" style="margin-bottom:8px">${e.id ? "修改知识：" + esc(e.id) : "新增一条知识（由您直接确认）"}</div>
    <div class="kb-form">
      <label>类别<select class="select" data-ef="category">${kbCatOptions(e.category || "principle")}</select></label>
      <label>标题<input class="input" data-ef="title" maxlength="120" value="${esc(e.title || "")}" /></label>
      <label class="wide">摘要<textarea class="textarea" data-ef="summary" style="min-height:64px">${esc(e.summary || "")}</textarea></label>
      <label>标签（逗号分隔）<input class="input" data-ef="tags" value="${esc(e.tags || "")}" /></label>
      <label>来源<input class="input" data-ef="source" value="${esc(e.source || "主创补充")}" /></label>
      <label>所属文件夹<select class="select" data-ef="folder_id">${kbFolderOptions(e.folder_id || "")}</select></label>
      <label class="wide">要点（每行一条）<textarea class="textarea" data-ef="content" style="min-height:76px">${esc(e.content || "")}</textarea></label>
    </div>
    <div class="btn-row" style="margin-top:9px">
      <button class="btn primary" id="btn-kb-save">${e.id ? "保存修改" : "确认新增"}</button>
      <button class="btn" id="btn-kb-cancel">取消</button>
    </div>
  </div>`;
}

function renderKb() {
  const view = $("#view");
  const kb = S.kb || { total: 0, categories: [], entries: [], drafts: [] };
  const cats = kbCategories();
  const q = (S.kbQuery || "").trim().toLowerCase();
  const folderFilter = S.kbFolder || "";
  const folderIds = folderFilter && folderFilter !== "__none__" ? kbFolderTreeIds(folderFilter) : [];
  const entries = (kb.entries || []).filter((e) => {
    if (S.kbCategory && e.category !== S.kbCategory) return false;
    if (folderFilter === "__none__") { if (e.folder_id) return false; }
    else if (folderFilter) { if (!folderIds.includes(e.folder_id || "")) return false; }
    if (!q) return true;
    return [e.id, e.title, e.summary, (e.tags || []).join(" "), e.source, (e.content || []).join(" ")]
      .join(" ").toLowerCase().includes(q);
  });
  const folderNow = (kb.folders || []).find((f) => f.id === folderFilter);
  const drafts = kb.drafts || [];
  const picked = drafts.filter((d) => S.kbPick[d.id]).map((d) => d.id);
  const draftHtml = drafts.length ? drafts.map((d) => `
    <div class="kb-draft${S.kbPick[d.id] ? " picked" : ""}" data-draft-card="${esc(d.id)}">
      ${d.image_url ? `<div class="kb-draft-img"><a href="${esc(d.image_url)}" target="_blank" rel="noopener"><img src="${esc(d.image_url)}" alt="知识图片" /></a><span class="hint">来自图片：${esc(d.image_kind || "参考图")}${d.image_name ? " · " + esc(d.image_name) : ""}；确认入库后会挂在知识条目上</span></div>` : ""}
      <div class="btn-row" style="margin-bottom:7px">
        <label class="kb-pick"><input type="checkbox" data-draft-pick="${esc(d.id)}" ${S.kbPick[d.id] ? "checked" : ""} /> 勾选</label>
        <span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span>
        <span class="hint">${d.edited ? "已包含您的手动修改" : "AI 草稿，尚未入库"} · 来源 ${esc(d.source || "导入资料")}${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span>
      </div>
      <div class="kb-form">
        <label>类别<select class="select" data-df="category">${kbCatOptions(d.category)}</select></label>
        <label>标题<input class="input" data-df="title" maxlength="120" value="${esc(d.title || "")}" /></label>
        <label class="wide">摘要<textarea class="textarea" data-df="summary" style="min-height:62px">${esc(d.summary || "")}</textarea></label>
        <label>标签（逗号分隔）<input class="input" data-df="tags" value="${esc((d.tags || []).join(", "))}" /></label>
        <label>来源<input class="input" data-df="source" value="${esc(d.source || "")}" /></label>
        <label>确认后放入文件夹<select class="select" data-df="folder_id">${kbFolderOptions(d.folder_id || "")}</select></label>
        <label class="wide">要点（每行一条）<textarea class="textarea" data-df="content" style="min-height:72px">${esc((d.content || []).join("\n"))}</textarea></label>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn" data-draft-save="${esc(d.id)}">保存我的修改</button>
        <button class="btn primary" data-draft-confirm="${esc(d.id)}">确认入库</button>
        <button class="btn" data-draft-del="${esc(d.id)}">删除草稿</button>
      </div>
    </div>`).join("") : `<div class="hint">暂无待确认草稿。导入资料时够完整的卡片会直接入库，只有不够完整的才会留在这里等您确认。</div>`;

  const batchHtml = drafts.length ? `<div class="kb-batch">
    <label class="kb-pick"><input type="checkbox" data-draft-all="1" ${picked.length && picked.length === drafts.length ? "checked" : ""} /> 全选</label>
    <span class="hint">已勾选 ${picked.length} / ${drafts.length} 条；勾选后一次确认入库或删除，不用逐条点。</span>
    <div class="btn-row">
      <button class="btn primary" data-draft-batch="confirm" ${S.kbBatchBusy || !picked.length ? "disabled" : ""}>${S.kbBatchBusy ? "处理中…" : "确认所选入库"}</button>
      <button class="btn" data-draft-batch="del" ${S.kbBatchBusy || !picked.length ? "disabled" : ""}>删除所选</button>
    </div>
  </div>` : "";

  const autoIds = S.kbAuto || [];
  const autoHtml = autoIds.length ? `<div class="kb-auto-bar">
    <span>本次已自动入库 ${autoIds.length} 条（标“AI 建议（待确认）”，可直接使用，也可撤回）</span>
    <button class="btn" data-kb-auto-undo>撤销本次入库</button>
  </div>` : "";

  const entriesHtml = entries.length ? entries.map((e) => `
    <div class="kb-item">
      <div class="kb-item-head">
        <div class="btn-row" style="gap:6px">
          <span class="chip">${esc(e.category_label || e.category)}</span>
          ${(e.source_type || "").includes("自动入库") ? `<span class="chip amber">AI 建议（待确认）</span>` : ""}
          <span class="hint">${esc(e.id)} · 来源：${esc(e.source || "—")}${e.source_type ? "（" + esc(e.source_type) + "）" : ""}</span>
        </div>
        <div class="btn-row" style="gap:6px">
          <button class="btn" data-kb-edit="${esc(e.id)}">编辑</button>
          <button class="btn danger" data-kb-del="${esc(e.id)}">删除</button>
        </div>
      </div>
      <div class="kb-item-body">
        ${e.image_url ? `<a href="${esc(e.image_url)}" target="_blank" rel="noopener" title="查看大图"><img class="kb-item-thumb" src="${esc(e.image_url)}" alt="知识配图" /></a>` : ""}
        <div style="flex:1;min-width:0">
          <div class="kb-item-title">${esc(e.title)}${e.folder_name ? ` <span class="kb-tag folder">文件夹：${esc(e.folder_name)}</span>` : ""}</div>
          <div class="kb-item-summary">${esc(e.summary)}</div>
          ${(e.content || []).length ? `<ul class="kb-item-points">${e.content.slice(0, 6).map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
          ${(e.tags || []).length ? `<div class="kb-tags">${e.tags.map((t) => `<span class="kb-tag">#${esc(t)}</span>`).join("")}</div>` : ""}
        </div>
      </div>
    </div>`).join("") : `<div class="empty">没有匹配的知识条目。可以换个关键词，或点“清除筛选”。</div>`;

  view.innerHTML = tx(`
    <div class="principle-banner" style="margin-top:0">
      <span>◆</span>
      <div><b>知识库是设计依据：</b>您可随时新增、修改、删除知识；导入资料时够完整的卡片会直接入库并标“AI 建议（待确认）”，可一键撤回，不够完整的留作草稿等您确认。</div>
    </div>
    <div class="kb-stats">
      <div class="kb-stat"><b>${kb.total || 0}</b><span>知识条目</span></div>
      ${cats.map((c) => `<button class="kb-stat cat ${S.kbCategory === c.key ? "active" : ""}" data-kb-cat="${esc(c.key)}" title="只看该类知识"><b>${c.count || 0}</b><span>${esc(c.label)}</span></button>`).join("")}
      <div class="kb-stat"><b>${drafts.length}</b><span>待确认草稿</span></div>
    </div>

    ${renderKbFoldersCard(kb)}

    <div class="card" style="margin-top:14px">
      <div class="card-head">
        <div>
          <h3 class="card-title">导入资料，让 AI 整理成知识卡片</h3>
          <p class="card-desc">支持粘贴文字、选择文件、选择整个资料文件夹，或直接粘贴网址导入（.md / .txt / .docx / .pdf，一次最多 20 份）；扫描版 PDF 与图片请用“上传图片生成知识草稿”。整理后够完整的卡片会直接入库并标“AI 建议（待确认）”，可一键撤回；不够完整的留作草稿等您确认。</p>
        </div>
        <div class="btn-row">
          <label class="btn" style="cursor:pointer">选择资料文件<input type="file" id="kb-import-file" accept=".md,.txt,.markdown,.docx,.pdf,text/plain,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" style="display:none" /></label>
          <label class="btn" style="cursor:pointer">选择文件夹导入<input type="file" id="kb-import-dir" webkitdirectory multiple style="display:none" /></label>
        </div>
      </div>
      <div class="kb-import-row">
        <input class="input" id="kb-import-source" placeholder="资料名称（例如：某市规划技术规定 / 案例文章标题）" style="max-width:360px" />
        <select class="select" id="kb-import-folder" style="max-width:210px;padding:7px 9px" title="导入的知识草稿默认放在哪个文件夹">${kbFolderOptions(folderNow ? folderNow.id : "")}</select>
        <button class="btn primary" id="btn-kb-extract" ${S.kbExtractBusy ? "disabled" : ""}>${S.kbExtractBusy ? "AI 整理中…" : "AI 整理为知识卡片（AI 建议）"}</button>
      </div>
      ${S.kbImportMsg ? `<div class="hint" id="kb-import-status" style="margin-top:7px">${esc(S.kbImportMsg)}</div>` : `<div class="hint" id="kb-import-status" style="margin-top:7px"></div>`}
      <div class="kb-import-row" style="margin-top:9px">
        <select class="select" id="kb-img-kind" style="max-width:170px;padding:7px 9px" title="图片类型">
          <option>参考图</option><option>意向图</option><option>规范条文截图</option>
        </select>
        <input class="input" id="kb-img-notes" maxlength="300" placeholder="图片补充说明（可选）：想重点记录什么" style="max-width:320px" />
        <label class="btn" style="cursor:pointer">${S.kbExtractBusy ? "AI 整理中…" : "上传图片生成知识草稿"}<input type="file" id="kb-import-image" accept="image/png,image/jpeg,image/webp" style="display:none" /></label>
        <span class="hint">支持 JPG / PNG / WebP（10MB 内）；图片只存本机、不进 Git；规范条文截图请务必核对原文。</span>
      </div>
      <textarea class="textarea" id="kb-import-text" placeholder="把资料文字粘贴到这里（至少 20 字；单次建议不超过 12000 字）…" style="min-height:110px;margin-top:8px"></textarea>
      <div class="kb-import-row" style="margin-top:9px">
        <input class="input" id="kb-import-url" placeholder="粘贴网址（http / https），自动取回网页正文" style="max-width:400px" />
        <button class="btn" id="btn-kb-url" ${S.kbUrlBusy ? "disabled" : ""}>${S.kbUrlBusy ? "取回中…" : "从网址取回正文"}</button>
        <span class="hint">只取网页里的文字，图片和脚本不会导入；需要登录的页面请直接粘贴文字。</span>
      </div>
      <div class="kb-draft-list" style="margin-top:12px">${autoHtml}${batchHtml}${draftHtml}</div>
    </div>

    <div class="kb-columns" style="margin-top:14px">
      <div class="card">
        <div class="card-head">
          <div><h3 class="card-title">新增 / 修改知识</h3><p class="card-desc">直接编辑即生效（属于您确认的知识）；也可以先点右侧条目里的“编辑”，在“所属文件夹”里改归属。</p></div>
        </div>
        ${renderKbEditForm()}
      </div>
      <div class="card">
        <div class="card-head">
          <div><h3 class="card-title">现有知识（${entries.length} / ${kb.total || 0}）</h3><p class="card-desc">${[
            S.kbCategory ? "只看类别：" + esc((cats.find((c) => c.key === S.kbCategory) || {}).label || S.kbCategory) : "",
            folderFilter === "__none__" ? "只看未分组" : (folderNow ? "只看文件夹：" + esc(folderNow.name) : ""),
          ].filter(Boolean).join(" · ") || "显示全部类别"}</p></div>
          <div class="btn-row">
            <input class="input" id="kb-search-input" value="${esc(S.kbQuery || "")}" placeholder="搜索标题 / 摘要 / 标签…" style="width:210px;padding:7px 9px" />
            <button class="btn" id="btn-kb-search">搜索</button>
            <button class="btn" id="btn-kb-clear">清除筛选</button>
          </div>
        </div>
        <div class="kb-list">${entriesHtml}</div>
      </div>
    </div>`);
  bindKb();
}

export { kbCatOptions, kbCategories, kbFolderOptions, kbFolderTreeIds, kbFolders, loadKb, renderKb, renderKbEditForm, renderKbFoldersCard };
