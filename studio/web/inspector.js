// 右侧检查器：项目状态、9 个步骤（紧凑列表 + 内联确认）、执行日志与成果。
// 画布负责“看对象与关系”，这里负责“看状态与拍板”，两边共用同一份 S 数据。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { refreshProject, loadStepNotes, schedulePoll } from "./data.js";
import { loadInbox } from "./inbox.js";
import { openOverrideEditor, renderDeliverables } from "./workbench_output.js";
import { renderTaskPanel } from "./workbench_task.js";
import { labelClassFor, renderInlineConfirm } from "./workbench_steps.js";
import { renderWorkspace } from "./workspace.js";

function stepRow(s) {
  const notes = (S.stepNotes || {})[s.id] || [];
  const awaiting = !!S.task && S.task.status === "awaiting_confirmation" && S.task.pending_step === s.id;
  const tone = s.status === "awaiting_confirmation" ? "awaiting" : s.status;
  const prefill = notes.map((n) => n.text).join("；");
  return `<details class="ws-step ${esc(tone)}" data-step="${esc(s.id)}"${awaiting ? " open" : ""}>
    <summary>
      <span class="ws-no">${String(s.order).padStart(2, "0")}</span>
      <span class="ws-nm">${esc(s.name)}${s.gate ? `<i class="ws-gate" title="关键确认点">◆</i>` : ""}</span>
      ${notes.length ? `<span class="ws-badge" title="来自画布的意见">${notes.length}</span>` : ""}
      <span class="step-label ${labelClassFor(s.status)}">${esc(s.label)}</span>
    </summary>
    <div class="ws-step-body">
      <p class="ws-desc">${esc(s.desc)}</p>
      ${s.comment ? `<p class="ws-desc ws-own">您的意见：${esc(s.comment)}</p>` : ""}
      ${notes.length ? `<div class="step-notes"><b>来自画布的意见 ${notes.length} 条</b>${notes.map((n) => `<div>· ${esc(n.text)}${n.ref_title ? `<i>（关联：${esc(n.ref_title)}）</i>` : ""}</div>`).join("")}</div>` : ""}
      ${awaiting ? renderInlineConfirm(notes, prefill) : ""}
    </div>
  </details>`;
}

function progressHtml(p) {
  const steps = p.steps || [];
  const done = steps.filter((s) => s.has_output || s.status === "confirmed").length;
  const confirmed = steps.filter((s) => s.status === "confirmed").length;
  const pct = steps.length ? Math.round((done / steps.length) * 100) : 0;
  return `<div class="ws-prog">
    <div class="bside-bar"><i style="width:${pct}%"></i></div>
    <div class="ws-sub">已出成果 ${done} / ${steps.length} 步 · 已确认 ${confirmed} 步</div>
  </div>`;
}

function emptyHtml() {
  return tx(`<div class="ws-insp-empty">
    <p>还没有项目。点上方“新建项目”，粘贴任务书后一次点击就能开跑；跑完每一步都会停下等您确认。</p>
    <p class="hint">也可以直接用示例任务书跑一遍，先看整个流程长什么样。</p>
  </div>`);
}

function inspectorHtml() {
  const p = S.project;
  if (!p) return emptyHtml();
  const list = p.deliverables || [];
  return tx(`
    <div class="ws-insp-head">
      <div class="ws-insp-title" title="${esc(p.name)}">${esc(p.name)}</div>
      <div class="btn-row">
        <span class="chip ${p.final_confirmed ? "green" : "amber"}">${esc(p.final_label)}</span>
        <button class="btn" id="btn-refresh-project">刷新</button>
        <button class="btn" id="btn-tools">工具</button>
        <button class="btn danger" id="btn-del-project">删除项目</button>
      </div>
    </div>
    ${progressHtml(p)}
    <details class="ws-fold" open>
      <summary>步骤与确认（◆ 为关键确认点）</summary>
      <div class="ws-steps">${(p.steps || []).map(stepRow).join("")}</div>
    </details>
    ${renderTaskPanel(p)}
    <details class="ws-fold" id="ws-deliv"${S.wsDeliv ? " open" : ""}>
      <summary>成果与编辑（${list.length}）</summary>
      <div class="ws-fold-body">${renderDeliverables(p)}</div>
    </details>`);
}

// ---------- 交互 ----------
async function deleteProject(pid, name, btn) {
  if (!pid) return;
  const tip = `确认删除项目「${name || pid}」吗？项目目录、图纸、汇报、对话与画布记录会一起删除，无法恢复；如要留底，请先到「更多 → 环境自检 → 数据备份与恢复」备份一份。`;
  if (!window.confirm(tip)) return;
  if (btn) btn.disabled = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(pid)}`, { method: "DELETE" });
    S.projects = data.projects || [];
    if (S.currentId === pid) {
      S.currentId = null; S.project = null; S.task = null;
      S.board = []; S.boardZones = []; S.stepNotes = {};
    }
    S.showNew = false;
    renderWorkspace();
    const stopped = data.stopped_tasks ? `，并停止了 ${data.stopped_tasks} 个进行中的任务` : "";
    toast(`已删除项目「${data.name || name}」${stopped}`, "ok");
    loadInbox();
  } catch (e) {
    if (btn) btn.disabled = false;
    toast(e.message, "bad");
  }
}

async function cancelTask() {
  if (!S.task) return;
  try {
    const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/cancel`, { method: "POST", body: {} });
    S.task = data.task;
    await refreshProject(true);
    renderWorkspace();
    toast("已停止任务", "ok");
    loadInbox();
  } catch (e) { toast(e.message, "bad"); }
}

function bindConfirmButtons() {
  const btnConfirm = $("#btn-confirm-step");
  if (btnConfirm) btnConfirm.addEventListener("click", async () => {
    const comment = (($("#confirm-comment") || {}).value || "").trim();
    btnConfirm.disabled = true;
    try {
      const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/confirm`, { method: "POST", body: { comment } });
      S.task = data.task;
      await refreshProject(true);
      await loadStepNotes();
      renderWorkspace();
      toast("已确认，继续下一步；AI 仍只提建议，下一步完成后还需您确认", "ok");
      schedulePoll();
      loadInbox();
    } catch (e) { toast(e.message, "bad"); renderWorkspace(); }
  });
  const btnReject = $("#btn-reject-step");
  if (btnReject) btnReject.addEventListener("click", async () => {
    const comment = (($("#confirm-comment") || {}).value || "").trim();
    if (!comment) return toast("请先写下否决原因，方便后续调整", "bad");
    btnReject.disabled = true;
    try {
      const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/reject`, { method: "POST", body: { comment } });
      S.task = data.task;
      await refreshProject(true);
      renderWorkspace();
      toast("已否决本步，任务已停止", "bad");
      loadInbox();
    } catch (e) { toast(e.message, "bad"); renderWorkspace(); }
  });
}

function bindInspector() {
  const btnRefresh = $("#btn-refresh-project");
  if (btnRefresh) btnRefresh.addEventListener("click", async () => {
    await refreshProject(false);
    const { loadBoard, loadBoardAssets } = await import("./board.js");
    await loadBoard(); await loadBoardAssets();
    renderWorkspace();
  });
  const btnDel = $("#btn-del-project");
  if (btnDel && S.project) btnDel.addEventListener("click", () => deleteProject(S.project.id, S.project.name, btnDel));
  const btnTools = $("#btn-tools");
  if (btnTools) btnTools.addEventListener("click", () => { S.toolOpen = !S.toolOpen; renderWorkspace(); });
  const btnCancel = $("#btn-cancel-task");
  if (btnCancel) btnCancel.addEventListener("click", cancelTask);
  const fold = $("#ws-deliv");
  if (fold) fold.addEventListener("toggle", () => { S.wsDeliv = fold.open; });
  $$("[data-ov-key]").forEach((b) => b.addEventListener("click", (e) => {
    e.preventDefault();
    openOverrideEditor(b.dataset.ovKey);
  }));
  bindConfirmButtons();
}

export { bindInspector, cancelTask, deleteProject, inspectorHtml };
