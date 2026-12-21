// 图纸版式重排：模板识别、字段编辑与重排图应用。

import { $, $$, S, api, esc, toast } from "./core.js";
import { renderWorkbench } from "./workbench.js";

function setTplState(t) {
  S.tpl = {
    drafts: t.drafts || [], confirmed: t.confirmed || [], presets: t.presets || [],
    archetypes: t.archetypes || [], header_styles: t.header_styles || [], densities: t.densities || [],
  };
}

function tplFieldsHtml(x, t, idPrefix) {
  const opts = (list, sel) => (list && list.length ? list : []).map((o) => `<option value="${esc(o.key)}" ${o.key === sel ? "selected" : ""}>${esc(o.label)}</option>`).join("");
  return `<div class="kb-form">
    <label>模板名称<input class="input" data-tf="name" value="${esc(x.name || "")}" /></label>
    <label>版式结构<select class="select" data-tf="archetype">${opts(t.archetypes, x.archetype)}</select></label>
    <label>标题样式<select class="select" data-tf="header_style">${opts(t.header_styles, x.header_style)}</select></label>
    <label>疏密<select class="select" data-tf="density">${opts(t.densities, x.density)}</select></label>
    <label>背景色<input type="color" data-tf-pal="bg" value="${esc((x.palette || {}).bg || "#F6F2EA")}" style="height:34px;padding:2px" /></label>
    <label>文字色<input type="color" data-tf-pal="ink" value="${esc((x.palette || {}).ink || "#1F2933")}" style="height:34px;padding:2px" /></label>
    <label>强调色<input type="color" data-tf-pal="accent" value="${esc((x.palette || {}).accent || "#B45F3C")}" style="height:34px;padding:2px" /></label>
    <label>卡片色<input type="color" data-tf-pal="panel" value="${esc((x.palette || {}).panel || "#FFFFFF")}" style="height:34px;padding:2px" /></label>
    <label class="wide">版式规则（每行一条）<textarea class="textarea" data-tf="rules" style="min-height:70px">${esc((x.rules || []).join("\n"))}</textarea></label>
    <label class="wide">复用提醒（每行一条）<textarea class="textarea" data-tf="reuse_notes" style="min-height:56px">${esc((x.reuse_notes || []).join("\n"))}</textarea></label>
  </div>`;
}

async function loadTemplateExtras() {
  try {
    setTplState(await api("/api/templates"));
  } catch (e) { setTplState({}); }
  if (!S.currentId) { S.tplAssets = []; S.tplApps = []; return; }
  try { S.tplAssets = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/visual-assets`)).items || []; } catch (e) { S.tplAssets = []; }
  try { S.tplApps = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps`)).items || []; } catch (e) { S.tplApps = []; }
}

function renderTemplatesCard() {
  const t = S.tpl;
  const draftsHtml = (t.drafts || []).length ? t.drafts.map((d) => `
    <div class="kb-draft" data-tf-card="${esc(d.id)}" style="margin-top:9px">
      <div class="btn-row" style="margin-bottom:7px"><span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span><span class="hint">AI 模板草案，确认后才可复用${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span></div>
      ${tplFieldsHtml(d, t, "draft")}
      <div class="btn-row" style="margin-top:8px">
        <button class="btn" data-tf-save="${esc(d.id)}">保存我的修改</button>
        <button class="btn primary" data-tf-confirm="${esc(d.id)}">确认加入模板库</button>
        <button class="btn" data-tf-del="${esc(d.id)}">删除草稿</button>
      </div>
    </div>`).join("") : `<div class="hint" style="margin-top:8px">暂无模板草案。上传一张图纸/展板参考图，AI 会拆解出版式、配色与规则，供您修改确认。</div>`;
  const confirmed = t.confirmed || [];
  const confirmedHtml = confirmed.length ? confirmed.map((x) => {
    const editing = !!S.tplEdit[x.id];
    return `
    <div class="kb-item" data-tf-confirmed="${esc(x.id)}" style="margin-top:9px">
      <div class="kb-item-head">
        <div class="btn-row" style="gap:6px"><span class="chip green">${esc(x.label || "已确认（用户）")}</span><span class="hint">${esc((t.archetypes.find((a) => a.key === x.archetype) || {}).label || x.archetype || "")} · ${esc(x.kind || "")}${x.edited ? " · 含手动修改" : ""}</span></div>
        <div class="btn-row" style="gap:6px">
          <button class="btn" data-tf-edit="${esc(x.id)}">${editing ? "收起编辑" : "编辑模板"}</button>
          <button class="btn danger" data-tf-confirmed-del="${esc(x.id)}">删除</button>
        </div>
      </div>
      ${editing ? `${tplFieldsHtml(x, t, "confirmed")}<div class="btn-row" style="margin-top:8px"><button class="btn primary" data-tf-confirmed-save="${esc(x.id)}">保存模板修改</button></div>` : `
      <div class="kb-item-title">${esc(x.name)}</div>
      <div class="btn-row" style="gap:6px;margin-top:6px">
        <span class="kb-tag" style="background:${esc((x.palette || {}).bg || "#eee")}">背景</span>
        <span class="kb-tag" style="background:${esc((x.palette || {}).accent || "#eee")};color:#fff">强调</span>
        <span class="hint">${esc((x.rules || []).slice(0, 2).join("；"))}</span>
      </div>`}
    </div>`;
  }).join("") : `<div class="hint" style="margin-top:8px">还没有确认的模板。可从上方上传参考图拆解并确认；也可以直接使用下方的系统预置版式重排。</div>`;
  const presets = t.presets || [];
  const assets = S.tplAssets || [];
  const hasTemplates = confirmed.length + presets.length > 0;
  const applyForm = hasTemplates && assets.length ? `
    <div class="kb-edit-card" style="margin-top:12px">
      <div class="card-desc" style="margin-bottom:7px">用模板重排我的图片（生成的是“AI 建议（待确认）”排版图，不改原图；可以一次选多张批量生成）</div>
      <div class="kb-form">
        <label>选择模板<select class="select" id="tpl-apply-template">
          ${confirmed.length ? `<optgroup label="已确认模板（${confirmed.length}）">${confirmed.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</optgroup>` : ""}
          ${presets.length ? `<optgroup label="系统预置版式（可直接用）">${presets.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</optgroup>` : ""}
        </select></label>
        <label>选择项目里的图纸 / 效果图（可多选，按住 Ctrl 或 Shift）<select class="select" id="tpl-apply-asset" multiple size="5">${assets.map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}</select></label>
        <label>标题（可选；批量时自动加序号）<input class="input" id="tpl-apply-title" maxlength="60" placeholder="例如：方案 A 效果图重排" /></label>
        <label>副标题（可选）<input class="input" id="tpl-apply-subtitle" maxlength="100" placeholder="例如：按参考版式重排，待主创确认" /></label>
        <label class="wide">说明要点（可选，每行一条；不填则显示模板自带规则）<textarea class="textarea" id="tpl-apply-notes" maxlength="2000" style="min-height:64px" placeholder="例如：&#10;方案 A 总平面 · 容积率 1.8 · 限高 36m&#10;中央水院串联各功能体量"></textarea></label>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn primary" id="btn-tpl-apply" ${S.tplBusy ? "disabled" : ""}>${S.tplBusy ? "重排生成中…" : "按模板重排生成排版图"}</button>
        <span class="hint">共 ${assets.length} 张可选图片，一次最多重排 10 张。</span>
      </div>
    </div>` : "";
  const apps = S.tplApps || [];
  const appsHtml = apps.length ? apps.map((a) => `
    <div class="kb-item" style="margin-top:9px">
      <div class="kb-item-head">
        <div class="btn-row" style="gap:6px"><span class="chip ${a.status === "confirmed" ? "green" : "amber"}">${esc(a.label || "AI 建议（待确认）")}</span><span class="hint">模板：${esc(a.template_name || "")}</span></div>
        <div class="btn-row" style="gap:6px">
          <a class="btn" href="${esc(a.image_url)}" target="_blank" rel="noopener">看大图</a>
          ${a.status === "confirmed" ? "" : `<button class="btn primary" data-ta-confirm="${esc(a.id)}">确认采用</button>`}
          <button class="btn danger" data-ta-del="${esc(a.id)}">删除</button>
        </div>
      </div>
      <a href="${esc(a.image_url)}" target="_blank" rel="noopener"><img src="${esc(a.image_url)}" alt="重排预览" style="width:100%;max-width:520px;border:1px solid var(--line);border-radius:10px;margin-top:8px" /></a>
    </div>`).join("") : "";
  return `<div class="card" id="templates-card" style="margin-top:14px">
    <div class="card-head"><div><h3 class="card-title">图纸模板拆解与重排复用</h3><p class="card-desc">上传图纸或展板参考图 → AI 拆出版式、配色、规则（AI 建议，可改）→ 确认入模板库 → 选一张或多张项目里的图纸/效果图按模板重排成新排版图（可填写说明要点；不覆盖原图，需您确认后生效）。没有参考图也可直接用系统预置版式。</p></div></div>
    <div class="btn-row">
      <input class="input" id="tpl-name" maxlength="80" placeholder="模板名称（可选）" style="max-width:280px;padding:7px 9px" />
      <label class="btn primary" style="cursor:pointer">${S.tplBusy ? "处理中…" : "选择图纸/展板参考图并拆解"}<input type="file" id="tpl-file" accept="image/png,image/jpeg,image/webp" style="display:none" /></label>
      <span class="hint">支持 JPG/PNG/WebP，10MB 以内。</span>
    </div>
    ${draftsHtml}
    <div style="margin-top:14px"><div class="card-title" style="font-size:13.5px">已确认模板库（${confirmed.length}）</div>${confirmedHtml}</div>
    ${applyForm}
    ${appsHtml ? `<div style="margin-top:14px"><div class="card-title" style="font-size:13.5px">重排结果（${apps.length}）</div>${appsHtml}</div>` : ""}
  </div>`;
}

function bindTemplates() {
  const fileInput = $("#tpl-file");
  if (fileInput) fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file || S.tplBusy) return;
    if (file.size > 10 * 1024 * 1024) { fileInput.value = ""; return toast("图片太大了，请上传 10MB 以内的图片", "bad"); }
    const name = (($("#tpl-name") || {}).value || "").trim();
    const reader = new FileReader();
    reader.onload = async () => {
      S.tplBusy = true;
      renderWorkbench();
      try {
        const t = await api("/api/templates/analyze", { method: "POST", body: { image_data: reader.result, filename: file.name, name } });
        setTplState(t);
        S.tplBusy = false;
        renderWorkbench();
        toast("模板拆解草案已生成（AI 建议，待您确认）", "ok");
      } catch (e) {
        S.tplBusy = false;
        renderWorkbench();
        toast(e.message, "bad");
      }
    };
    reader.readAsDataURL(file);
  });
  const readTpl = (card) => {
    const obj = { palette: {} };
    $$("[data-tf]", card).forEach((el) => { obj[el.dataset.tf] = (el.value || "").trim(); });
    $$("[data-tf-pal]", card).forEach((el) => { obj.palette[el.dataset.tfPal] = (el.value || "").trim(); });
    return obj;
  };
  $$("[data-tf-card]").forEach((card) => {
    const tid = card.dataset.tfCard;
    const saveB = card.querySelector("[data-tf-save]");
    const confB = card.querySelector("[data-tf-confirm]");
    const delB = card.querySelector("[data-tf-del]");
    const apply = (t) => { setTplState(t); renderWorkbench(); };
    if (saveB) saveB.addEventListener("click", async () => {
      try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}`, { method: "POST", body: readTpl(card) })); toast("模板草案修改已保存", "ok"); } catch (e) { toast(e.message, "bad"); }
    });
    if (confB) confB.addEventListener("click", async () => {
      if (!window.confirm("确认把这个模板加入模板库吗？确认后才可用于重排。")) return;
      try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}/confirm`, { method: "POST", body: readTpl(card) })); toast("已确认加入模板库", "ok"); } catch (e) { toast(e.message, "bad"); }
    });
    if (delB) delB.addEventListener("click", async () => {
      if (!window.confirm("确认删除这份模板草案吗？")) return;
      try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}`, { method: "DELETE" })); toast("模板草案已删除", "ok"); } catch (e) { toast(e.message, "bad"); }
    });
  });
  $$("[data-tf-edit]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.tfEdit;
    if (S.tplEdit[id]) delete S.tplEdit[id]; else S.tplEdit[id] = true;
    renderWorkbench();
  }));
  $$("[data-tf-confirmed-save]").forEach((b) => b.addEventListener("click", async () => {
    const id = b.dataset.tfConfirmedSave;
    const card = b.closest("[data-tf-confirmed]");
    if (!card) return;
    try {
      const t = await api(`/api/templates/confirmed/${encodeURIComponent(id)}`, { method: "POST", body: readTpl(card) });
      delete S.tplEdit[id];
      setTplState(t);
      renderWorkbench();
      toast("模板修改已保存", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-tf-confirmed-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认删除这个模板吗？已用它生成的排版图不会被删。")) return;
    try {
      const t = await api(`/api/templates/confirmed/${encodeURIComponent(b.dataset.tfConfirmedDel)}`, { method: "DELETE" });
      setTplState(t);
      renderWorkbench();
      toast("模板已删除", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  const btnApply = $("#btn-tpl-apply");
  if (btnApply) btnApply.addEventListener("click", async () => {
    const templateId = (($("#tpl-apply-template") || {}).value || "");
    const assetSel = $("#tpl-apply-asset");
    const sourceRels = assetSel ? Array.from(assetSel.selectedOptions).map((o) => o.value) : [];
    const title = (($("#tpl-apply-title") || {}).value || "").trim();
    const subtitle = (($("#tpl-apply-subtitle") || {}).value || "").trim();
    const notes = (($("#tpl-apply-notes") || {}).value || "").trim();
    if (!templateId || !sourceRels.length) return toast("请先选择模板和要重排的图片（可按住 Ctrl 多选）", "bad");
    S.tplBusy = true;
    renderWorkbench();
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps`, {
        method: "POST", body: { template_id: templateId, source_rels: sourceRels, title, subtitle, notes },
      });
      S.tplApps = data.items || [];
      S.tplBusy = false;
      renderWorkbench();
      const n = (data.created || []).length || sourceRels.length;
      toast(`已按模板生成 ${n} 张排版图（AI 建议，待您确认）`, "ok");
    } catch (e) {
      S.tplBusy = false;
      renderWorkbench();
      toast(e.message, "bad");
    }
  });
  $$("[data-ta-confirm]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认采用这张重排排版图吗？")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps/${encodeURIComponent(b.dataset.taConfirm)}`, { method: "POST", body: {} });
      S.tplApps = data.items || [];
      renderWorkbench();
      toast("已确认采用该重排排版图", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-ta-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认删除这张重排排版图吗？")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps/${encodeURIComponent(b.dataset.taDel)}`, { method: "DELETE" });
      S.tplApps = data.items || [];
      renderWorkbench();
      toast("重排排版图已删除", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
}

export { bindTemplates, loadTemplateExtras, renderTemplatesCard, setTplState, tplFieldsHtml };
