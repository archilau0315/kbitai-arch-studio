// 工作台成果预览与“编辑 / 覆盖”：用户改动单独保存，AI 重跑不静默覆盖。

import { $, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { refreshProject } from "./data.js";

let rerender = () => {};

function setWbRerender(fn) { rerender = fn; }

function renderDeliverables(project) {
  const list = project.deliverables || [];
  if (!list.length) {
    return `<div class="card"><div class="empty">还没有成果：点顶部“下一步”条里的“开始全流程”，跑完后这里会出现图纸、汇报与画布入口。</div></div>`;
  }
  return `<div class="card">
    <div class="card-head">
      <div><h3 class="card-title">成果预览</h3><p class="card-desc">点击在新窗口打开；文字成果可点“编辑/覆盖”手动修改，保存后以您的版本为准，AI 重跑不会静默覆盖。您确认成果前，其余内容仍属“AI 建议（待确认）”。</p></div>
    </div>
    <div class="deliverables">` + list.map((d) => `
      <div class="deliv-cell">
        <a class="deliv" href="${esc(d.url)}" target="_blank" rel="noopener">
          <span class="deliv-key">${esc(d.key)}${d.overridden ? " · 已覆盖" : ""}</span>
          <span class="deliv-label">${esc(d.label)}</span>
          <span class="deliv-open">点击打开 ↗</span>
        </a>
        ${d.editable ? `<div class="deliv-ov">
          <button class="btn" data-ov-key="${esc(d.key)}">${d.overridden ? "修改我的覆盖" : "编辑 / 覆盖"}</button>
          ${d.overridden ? `<span class="chip green">已确认（用户）</span>` : ""}
        </div>` : ""}
      </div>`).join("") + `</div>
  </div>`;
}

async function paintHistory(key) {
  const box = $("#ov-history");
  if (!box || !S.currentId) return;
  let items = [];
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}/history`);
    items = data.items || [];
  } catch (e) { items = []; }
  box.innerHTML = items.length
    ? tx(`<span class="hint">版本回看（共 ${items.length} 个旧版本，点一下载入编辑框，确认无误再保存）：</span>`) + items.map((h) =>
        `<button class="btn" data-ov-hist="${esc(h.name)}">${esc(h.at)}</button>`).join("")
    : tx(`<span class="hint">还没有历史版本：每次保存都会把上一版存进历史，可随时回看与恢复。</span>`);
  box.querySelectorAll("[data-ov-hist]").forEach((btn) => btn.addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}/history/${encodeURIComponent(btn.dataset.ovHist)}`);
      const editor = $("#ov-editor");
      if (editor) editor.value = data.content || "";
      toast("已载入这个历史版本，点“保存我的修改”即可用它覆盖当前版本", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
}

async function openOverrideEditor(key) {
  if (!S.currentId) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`);
    const it = data.item || {};
    let modal = $("#ov-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "ov-modal";
      modal.className = "modal-mask";
      document.body.appendChild(modal);
    }
    modal.innerHTML = tx(`<div class="modal-card">
      <div class="card-head">
        <div>
          <h3 class="card-title">编辑 / 覆盖：${esc(it.title || key)}</h3>
          <p class="card-desc">${it.has_override ? "当前显示的是您修改后的版本（已确认·用户）。" : "当前是 AI 原版（AI 建议·待确认）。"}保存后以您的修改版为准，AI 重跑不会静默覆盖；原始 AI 版本仍保留，可随时恢复。</p>
        </div>
        <button class="btn" id="ov-close">关闭</button>
      </div>
      <textarea class="textarea" id="ov-editor" style="min-height:420px;font-family:ui-monospace,Consolas,monospace;font-size:12.5px;line-height:1.55">${esc(it.content || "")}</textarea>
      <div class="btn-row" id="ov-history" style="margin-top:8px;flex-wrap:wrap"></div>
      <div class="btn-row" style="margin-top:10px">
        <button class="btn primary" id="ov-save">保存我的修改（覆盖 AI 版本）</button>
        ${it.has_override ? `<button class="btn" id="ov-revert">恢复 AI 原版</button>` : ""}
        <span class="hint">保存后状态变为“已确认（用户）”，成果预览会优先打开您的版本。</span>
      </div>
    </div>`);
    modal.style.display = "flex";
    const close = () => { modal.style.display = "none"; };
    const btnClose = $("#ov-close"); if (btnClose) btnClose.addEventListener("click", close);
    modal.onclick = (e) => { if (e.target === modal) close(); };
    paintHistory(key);
    const btnSave = $("#ov-save");
    if (btnSave) btnSave.addEventListener("click", async () => {
      const content = (($("#ov-editor") || {}).value || "").trim();
      if (!content) return toast("修改后的内容不能为空", "bad");
      btnSave.disabled = true;
      try {
        await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`, {
          method: "POST", body: { content },
        });
        close();
        await refreshProject(false);
        rerender();
        toast("已保存您的修改，成果预览现在优先显示您的版本", "ok");
      } catch (e) { btnSave.disabled = false; toast(e.message, "bad"); }
    });
    const btnRevert = $("#ov-revert");
    if (btnRevert) btnRevert.addEventListener("click", async () => {
      if (!window.confirm("确认恢复 AI 原版吗？您的手动修改版本将被删除。")) return;
      try {
        await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`, { method: "DELETE" });
        close();
        await refreshProject(false);
        rerender();
        toast("已恢复 AI 原版", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
  } catch (e) { toast(e.message, "bad"); }
}

export { openOverrideEditor, renderDeliverables, setWbRerender };
