// 参考图与草图解读卡：AI 建议、编辑、确认与入库。

import { $, $$, S, api, esc, toast } from "./core.js";
import { renderWorkbench } from "./workbench.js";

async function loadRefcards() {
  if (!S.currentId) { S.refcards = []; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards`);
    S.refcards = data.items || [];
  } catch (e) { S.refcards = []; }
}

function renderRefcardsCard() {
  const cards = S.refcards || [];
  const cardsHtml = cards.length ? cards.map((c) => `
    <div class="kb-draft" data-rf-card="${esc(c.id)}" style="${c.status === "confirmed" ? "border-color:#c5dfc8;background:#f8fcf8" : ""}">
      <div class="btn-row" style="margin-bottom:7px;gap:8px;align-items:flex-start">
        ${c.image_url ? `<a href="${esc(c.image_url)}" target="_blank" rel="noopener"><img src="${esc(c.image_url)}" alt="参考图" style="width:92px;height:66px;object-fit:cover;border-radius:8px;border:1px solid var(--line)" /></a>` : ""}
        <div style="flex:1;min-width:0">
          <div class="btn-row" style="gap:6px">
            <span class="chip ${c.status === "confirmed" ? "green" : "amber"}">${esc(c.label || "AI 建议（待确认）")}</span>
            <span class="hint">${esc(c.kind || "参考图")}${c.edited ? " · 含手动修改" : ""}${c.model_name ? " · 模型 " + esc(c.model_name) : ""}</span>
          </div>
          <input class="input" data-rf="title" value="${esc(c.title || "")}" style="margin-top:6px;padding:6px 8px;font-size:12.5px" />
        </div>
      </div>
      <div class="kb-form">
        <label class="wide">AI 看到了什么<textarea class="textarea" data-rf="seen" style="min-height:56px">${esc(c.seen || "")}</textarea></label>
        <label>可借鉴要点（每行一条）<textarea class="textarea" data-rf="borrow" style="min-height:64px">${esc((c.borrow || []).join("\n"))}</textarea></label>
        <label>不要照搬 / 避免（每行一条）<textarea class="textarea" data-rf="avoid" style="min-height:64px">${esc((c.avoid || []).join("\n"))}</textarea></label>
        <label>如何应用到本项目（每行一条）<textarea class="textarea" data-rf="apply" style="min-height:64px">${esc((c.apply || []).join("\n"))}</textarea></label>
        <label>待您确认的问题（每行一条）<textarea class="textarea" data-rf="questions" style="min-height:64px">${esc((c.questions || []).join("\n"))}</textarea></label>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn" data-rf-save="${esc(c.id)}">保存我的修改</button>
        ${c.status === "confirmed" ? `<span class="chip green">已作为参考依据，AI 对话必须遵守</span>` : `<button class="btn primary" data-rf-confirm="${esc(c.id)}">确认采用这张卡</button>`}
        <button class="btn" data-rf-del="${esc(c.id)}">删除</button>
      </div>
    </div>`).join("") : `<div class="hint">暂无解读卡。上传一张参考图或草图，AI 会先给出“AI 建议”解读卡；您确认后才会作为参考依据。</div>`;
  return `<div class="card" id="refcards-card" style="margin-top:14px">
    <div class="card-head">
      <div><h3 class="card-title">参考图 / 草图解读卡</h3><p class="card-desc">上传参考意向、草图或成果图，AI 拆解为可编辑解读卡；标“AI 建议（待确认）”，确认后才作为参考依据并带入 AI 对话；可随时修改、删除。</p></div>
    </div>
    <div class="kb-form">
      <label>图片类型<select class="select" id="ref-kind"><option>参考图</option><option>草图</option><option>成果图</option></select></label>
      <label>名称（可选）<input class="input" id="ref-title" maxlength="80" placeholder="例如：黄昏幕墙参考意向" /></label>
      <label class="wide">补充说明（可选）<input class="input" id="ref-notes" maxlength="500" placeholder="想重点借鉴什么，或希望 AI 重点看什么" /></label>
    </div>
    <div class="btn-row" style="margin-top:8px">
      <label class="btn primary" style="cursor:pointer">${S.refBusy ? "AI 解读中…" : "选择图片并生成解读卡"}<input type="file" id="ref-file" accept="image/png,image/jpeg,image/webp" style="display:none" ${S.refBusy ? "disabled" : ""} /></label>
      <span class="hint">支持 JPG / PNG / WebP，10MB 以内；需要已配置看图模型。生成的是 AI 建议，不会自动修改成果。</span>
    </div>
    <div style="margin-top:10px;display:flex;flex-direction:column;gap:11px">${cardsHtml}</div>
  </div>`;
}

function bindRefcards() {
  const fileInput = $("#ref-file");
  if (fileInput) fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file || S.refBusy) return;
    if (file.size > 10 * 1024 * 1024) {
      fileInput.value = "";
      return toast("图片太大了，请上传 10MB 以内的图片", "bad");
    }
    const kind = (($("#ref-kind") || {}).value || "参考图");
    const title = (($("#ref-title") || {}).value || "").trim();
    const notes = (($("#ref-notes") || {}).value || "").trim();
    const reader = new FileReader();
    reader.onload = async () => {
      S.refBusy = true;
      renderWorkbench();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards`, {
          method: "POST", body: { image_data: reader.result, filename: file.name, kind, title, notes },
        });
        S.refcards = data.items || [];
        S.refBusy = false;
        renderWorkbench();
        toast("解读卡已生成（AI 建议，待您确认）", "ok");
      } catch (e) {
        S.refBusy = false;
        renderWorkbench();
        toast(e.message, "bad");
      }
    };
    reader.readAsDataURL(file);
  });
  const payload = (card) => {
    const obj = {};
    $$("[data-rf]", card).forEach((el) => { obj[el.dataset.rf] = (el.value || "").trim(); });
    return obj;
  };
  $$("[data-rf-card]").forEach((card) => {
    const cid = card.dataset.rfCard;
    const saveB = card.querySelector("[data-rf-save]");
    const confB = card.querySelector("[data-rf-confirm]");
    const delB = card.querySelector("[data-rf-del]");
    if (saveB) saveB.addEventListener("click", async () => {
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}`, { method: "POST", body: payload(card) });
        S.refcards = data.items || [];
        renderWorkbench();
        toast("解读卡修改已保存", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    if (confB) confB.addEventListener("click", async () => {
      if (!window.confirm("确认采用这张解读卡吗？确认后它会作为参考依据带入 AI 对话。")) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}/confirm`, { method: "POST", body: payload(card) });
        S.refcards = data.items || [];
        renderWorkbench();
        toast("已确认采用，后续 AI 对话会遵守这条参考依据", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    if (delB) delB.addEventListener("click", async () => {
      if (!window.confirm("确认删除这张解读卡吗？")) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}`, { method: "DELETE" });
        S.refcards = data.items || [];
        renderWorkbench();
        toast("解读卡已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
  });
}

export { bindRefcards, loadRefcards, renderRefcardsCard };
