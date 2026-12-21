// 工作台视图：项目列表、任务进度、9 步确认、成果清单与主创修改。

import { $, $$, S, STEP_LABEL_CLASS, TASK_STATUS, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { loadProjects, loadStepNotes, refreshProject, schedulePoll, selectProject } from "./data.js";
import { bindTemplates, renderTemplatesCard } from "./templates.js";
import { bindRefcards, renderRefcardsCard } from "./refcards.js";
import { bindAigen, renderAigenCard } from "./aigen.js";

// ---------- 工作台视图 ----------
function renderWorkbench() {
  const view = $("#view");
  const projectsHtml = renderProjectList();
  const newHtml = S.showNew ? renderNewProjectForm() : "";
  const detailHtml = S.project ? renderProjectDetail() : `<div class="card"><div class="empty">从左侧选择一个项目，或点击“新建项目”开始。<br/>项目里的每一步关键结论都会标为“AI 建议（待确认）”，需要您确认后才继续。</div></div>`;
  view.innerHTML = tx(`
    <div class="work-grid">
      <div>
        <div class="card" style="padding:16px">
          <div class="card-head" style="margin-bottom:10px">
            <h3 class="card-title">项目</h3>
            <button class="btn primary" id="btn-new-project" style="padding:6px 10px;font-size:12px">＋ 新建</button>
          </div>
          ${projectsHtml}
        </div>
      </div>
      <div>
        ${newHtml}
        ${detailHtml}
        ${S.project ? renderRefcardsCard() : ""}
        ${S.project ? renderTemplatesCard() : ""}
        ${S.project ? renderAigenCard() : ""}
      </div>
    </div>`);
  bindWorkbenchEvents();
  if (S.task && S.task.events) scrollLog();
}

function renderProjectList() {
  if (!S.projects.length) return `<div class="empty">还没有项目，点击“新建”开始第一个方案。</div>`;
  return `<div class="project-list">` + S.projects.map((p) => {
    const active = p.id === S.currentId ? " active" : "";
    return `<button class="project-item${active}" data-pid="${esc(p.id)}">
      <div class="name">${esc(p.name)}</div>
      <div class="project-meta">
        <span>${p.steps_with_output} / ${p.total_steps} 步有成果</span>
        <span class="chip ${p.final_confirmed ? "green" : "amber"}" style="padding:2px 7px;font-size:10px">${p.final_confirmed ? "已确认" : "AI 建议"}</span>
      </div>
    </button>`;
  }).join("") + `</div>`;
}

function renderNewProjectForm() {
  return `<div class="card" id="new-project-card">
    <div class="card-head">
      <div><h3 class="card-title">新建项目</h3><p class="card-desc">粘贴任务书，或先用“滨江创意文化中心”示例任务书试用。任务书会保存在项目目录 inputs/brief.md。</p></div>
      <button class="btn ghost" id="btn-cancel-new">收起</button>
    </div>
    <div class="form-grid">
      <div class="field"><label>项目名称</label><input class="input" id="new-name" placeholder="例如：滨江创意文化中心" /></div>
      <div class="field"><label>方案方向数</label><input class="input" value="3 个方向（默认）" disabled /></div>
    </div>
    <div class="field" style="margin-top:11px"><label>设计任务书 / 场地条件</label>
      <textarea class="textarea" id="new-brief" placeholder="把任务书内容粘贴到这里…"></textarea>
    </div>
    <div class="form-actions">
      <button class="btn" id="btn-sample-brief">载入示例任务书</button>
      <div class="btn-row">
        <button class="btn ghost" id="btn-cancel-new2">取消</button>
        <button class="btn primary" id="btn-create-project">创建项目</button>
      </div>
    </div>
  </div>`;
}

function labelClassFor(status) {
  return STEP_LABEL_CLASS[status] || "lb-not_started";
}

function renderSteps(project) {
  return `<div class="steps">` + project.steps.map((s) => {
    const activeCls = ["running", "awaiting_confirmation", "done", "confirmed", "rejected", "failed"].includes(s.status)
      ? (s.status === "awaiting_confirmation" ? "awaiting" : s.status) : "";
    const notes = (S.stepNotes || {})[s.id] || [];
    return `<div class="step ${activeCls}" data-step="${esc(s.id)}">
      <div class="step-top">
        <span class="step-num">${String(s.order).padStart(2, "0")}</span>
        <span class="step-label ${labelClassFor(s.status)}">${esc(s.label)}</span>
      </div>
      <div class="step-name">${esc(s.name)} ${s.gate ? '<span title="关键确认点" style="color:#c2571a">◆</span>' : ""}</div>
      <div class="step-desc">${esc(s.desc)}</div>
      ${s.comment ? `<div class="step-desc" style="color:#7a4a26">您的意见：${esc(s.comment)}</div>` : ""}
      ${notes.length ? `<div class="step-notes"><b>来自画布的意见 ${notes.length} 条</b>${notes.map((n) => `<div>· ${esc(n.text)}${n.ref_title ? `<i>（关联：${esc(n.ref_title)}）</i>` : ""}</div>`).join("")}</div>` : ""}
    </div>`;
  }).join("") + `</div>`;
}

function renderTaskPanel(project) {
  const task = S.task;
  if (!task) return "";
  const meta = TASK_STATUS[task.status] || [task.status, "gray"];
  const events = (task.events || []).slice(-140);
  const logText = events.map((e) => `[${e.t}] ${e.text}`).join("\n");
  let body = "";
  if (task.status === "awaiting_confirmation") {
    const pending = (project.steps || []).find((s) => s.id === task.pending_step) || { name: task.pending_step };
    const notes = (S.stepNotes || {})[task.pending_step] || [];
    const prefill = notes.map((n) => n.text).join("；");
    body += `<div class="confirm-panel">
      <h4>等待您确认：${esc(pending.name)} <span class="step-label lb-pending">AI 建议（待确认）</span></h4>
      <p>这一步是 AI 给出的建议，<b>需要您确认后才会进入下一步</b>。您可以确认、留言补充意见，或否决并停止任务。</p>
      ${notes.length ? `<p class="step-desc" style="color:#7a4a26">已把画布上的 ${notes.length} 条意见预填到下面，您可以修改后再确认。</p>` : ""}
      <textarea class="textarea" id="confirm-comment" placeholder="可以写您的意见（例如：指标没问题，但希望更强调滨水公共空间）— 确认或否决时都会记录">${esc(prefill)}</textarea>
      <div class="btn-row">
        <button class="btn primary" id="btn-confirm-step">确认并继续</button>
        <button class="btn danger" id="btn-reject-step">否决并停止</button>
      </div>
    </div>`;
  } else if (["queued", "running"].includes(task.status)) {
    body += `<div class="btn-row" style="margin-top:11px">
      <span class="hint">AI 正在按步骤执行，请稍候；结果仍为“AI 建议（待确认）”。</span>
      <button class="btn danger" id="btn-cancel-task" style="margin-left:auto">停止任务</button>
    </div>`;
  } else if (task.status === "rejected") {
    body += `<div class="hint" style="margin-top:10px;color:#8c2b22">任务已被否决${task.error ? "：" + esc(task.error) : ""}。您可以调整要求后重新开始。</div>`;
  } else if (task.status === "failed") {
    body += `<div class="hint" style="margin-top:10px;color:#8c2b22">执行失败：${esc(task.error || "请查看日志")}</div>`;
  }
  return `<div class="card" style="margin-top:16px" id="task-card">
    <div class="card-head">
      <div>
        <h3 class="card-title">执行与确认</h3>
        <p class="card-desc">交互闭环：您提要求 → AI 执行并反馈 → 您确认 / 修改 / 否决；AI 不会替您拍板。</p>
      </div>
      <span class="dot ${task.status}" title="${esc(meta[0])}"></span>
    </div>
    <div class="task-box">
      <div class="task-line">
        <span class="dot ${task.status}"></span>
        <span class="task-status">${esc(meta[0])}</span>
        ${task.current_step ? `<span class="chip gray">当前：${esc(stepName(project, task.current_step))}</span>` : ""}
        <span class="chip amber" style="margin-left:auto">AI 建议（待确认）</span>
      </div>
      ${body}
      ${logText ? `<pre class="task-log" id="task-log">${esc(logText)}</pre>` : ""}
    </div>
  </div>`;
}

function stepName(project, sid) {
  const s = (project.steps || []).find((x) => x.id === sid);
  return s ? s.name : sid;
}

function renderDeliverables(project) {
  const list = project.deliverables || [];
  if (!list.length) return "";
  return `<div class="card" style="margin-top:16px">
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
        renderWorkbench();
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
        renderWorkbench();
        toast("已恢复 AI 原版", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
  } catch (e) { toast(e.message, "bad"); }
}

function renderProjectDetail() {
  const p = S.project;
  const runningOrWaiting = S.task && ["queued", "running", "awaiting_confirmation"].includes(S.task.status);
  const canStart = p.has_brief && !runningOrWaiting;
  const finalDone = !!p.final_confirmed;
  let finalHtml = "";
  if (S.task && S.task.status === "done" && !finalDone) {
    finalHtml = `<div class="final-confirm">
      <div class="txt"><b>全部步骤已完成，等待您拍板：</b>请您核对图纸、汇报与指标，确认后成果才正式生效（标记为“已确认（用户）”）。</div>
      <button class="btn primary" id="btn-final-confirm">确认项目成果（生效）</button>
    </div>`;
  } else if (finalDone) {
    finalHtml = `<div class="final-confirm done">
      <div class="txt"><b>成果已由您确认生效</b>（${esc(p.final_confirmed_at || "")}）。如重新运行，需再次确认。</div>
      <span class="chip green">已确认（用户）</span>
    </div>`;
  } else if (!p.deliverables || !p.deliverables.length) {
    finalHtml = `<div class="final-confirm" style="background:#fffaf2;border-color:#f0d8ba">
      <div class="txt" style="color:#8a531b"><b>还没有生成成果。</b>点击“开始全流程”，AI 每完成一个关键步骤都会停下来等您确认。</div>
    </div>`;
  }
  return `<div class="card" id="project-detail">
    <div class="project-head">
      <div>
        <h2 class="project-title">${esc(p.name)}</h2>
        <div class="chips">
          <span class="chip ${finalDone ? "green" : "amber"}">${esc(p.final_label)}</span>
          <span class="chip gray">${p.has_brief ? "已有任务书" : "未带任务书文件"}</span>
          <span class="chip gray">项目目录：${esc(p.id)}</span>
        </div>
      </div>
      <div class="btn-row">
        <button class="btn" id="btn-refresh-project">刷新</button>
        ${canStart ? `<button class="btn primary" id="btn-start-flow">${finalDone ? "重新开始全流程" : "开始全流程"}</button>` : ""}
        ${runningOrWaiting ? `<button class="btn primary" disabled>${S.task && S.task.status === "awaiting_confirmation" ? "等待您确认…" : "AI 执行中…"}</button>` : ""}
      </div>
    </div>
    <div class="principle-banner">
      <span>◆</span>
      <div><b>AI 仅作辅助：</b>下方全部结论与方案均为 AI 建议，带“◆”的关键步骤必须在您点击确认后才能继续；未确认前不导出为最终成果。您可以先看日志和成果，再决定确认、修改或否决。</div>
    </div>
    ${!p.has_brief ? `<div class="hint" style="margin-bottom:12px">该项目目录里没有任务书文件（例如早期示例），可查看已有成果；若想重新跑全流程，请新建项目并载入任务书。</div>` : ""}
    ${renderSteps(p)}
    ${finalHtml}
  </div>
  ${renderTaskPanel(p)}
  ${renderDeliverables(p)}`;
}

function bindWorkbenchEvents() {
  $$(".project-item").forEach((el) => el.addEventListener("click", () => selectProject(el.dataset.pid)));
  const btnNew = $("#btn-new-project");
  if (btnNew) btnNew.addEventListener("click", () => { S.showNew = !S.showNew; renderWorkbench(); });
  ["#btn-cancel-new", "#btn-cancel-new2"].forEach((sel) => {
    const el = $(sel); if (el) el.addEventListener("click", () => { S.showNew = false; renderWorkbench(); });
  });
  const btnSample = $("#btn-sample-brief");
  if (btnSample) btnSample.addEventListener("click", async () => {
    try {
      const data = await api("/api/sample-brief");
      const ta = $("#new-brief"); if (ta) ta.value = data.text || "";
      const name = $("#new-name"); if (name && !name.value.trim()) name.value = "滨江创意文化中心（示例）";
      toast("已载入示例任务书，可直接创建项目", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });
  const btnCreate = $("#btn-create-project");
  if (btnCreate) btnCreate.addEventListener("click", async () => {
    const name = ($("#new-name") || {}).value || "";
    const brief = ($("#new-brief") || {}).value || "";
    if (!name.trim()) return toast("请填写项目名称", "bad");
    if (!brief.trim()) return toast("请粘贴任务书，或点“载入示例任务书”", "bad");
    btnCreate.disabled = true; btnCreate.textContent = "创建中…";
    try {
      const data = await api("/api/projects", { method: "POST", body: { name: name.trim(), brief_text: brief } });
      S.showNew = false;
      await loadProjects();
      toast("项目已创建，点击“开始全流程”即可启动", "ok");
      await selectProject(data.project.id);
    } catch (e) {
      toast(e.message, "bad");
      btnCreate.disabled = false; btnCreate.textContent = "创建项目";
    }
  });
  const btnRefresh = $("#btn-refresh-project");
  if (btnRefresh) btnRefresh.addEventListener("click", async () => { await refreshProject(false); renderWorkbench(); });
  $$("[data-ov-key]").forEach((b) => b.addEventListener("click", (e) => {
    e.preventDefault();
    openOverrideEditor(b.dataset.ovKey);
  }));
  const btnStart = $("#btn-start-flow");
  if (btnStart) btnStart.addEventListener("click", async () => {
    btnStart.disabled = true; btnStart.textContent = "正在启动…";
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/start`, { method: "POST", body: { workers: 3 } });
      S.task = data.task;
      renderWorkbench();
      toast("已开始：AI 完成关键步骤后会停下等您确认", "ok");
      schedulePoll();
    } catch (e) {
      toast(e.message, "bad");
      btnStart.disabled = false; btnStart.textContent = "开始全流程";
    }
  });
  const btnConfirm = $("#btn-confirm-step");
  if (btnConfirm) btnConfirm.addEventListener("click", async () => {
    const comment = (($("#confirm-comment") || {}).value || "").trim();
    btnConfirm.disabled = true;
    try {
      const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/confirm`, { method: "POST", body: { comment } });
      S.task = data.task;
      await refreshProject(true);
      await loadStepNotes();
      renderWorkbench();
      toast("已确认，继续下一步；AI 仍只提建议，下一步完成后还需您确认", "ok");
      schedulePoll();
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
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
      renderWorkbench();
      toast("已否决本步，任务已停止", "bad");
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
  });
  const btnCancel = $("#btn-cancel-task");
  if (btnCancel) btnCancel.addEventListener("click", async () => {
    btnCancel.disabled = true;
    try {
      const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/cancel`, { method: "POST", body: {} });
      S.task = data.task;
      await refreshProject(true);
      renderWorkbench();
      toast("已停止任务", "ok");
    } catch (e) { toast(e.message, "bad"); }
  });
  const btnFinal = $("#btn-final-confirm");
  if (btnFinal) btnFinal.addEventListener("click", async () => {
    btnFinal.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/confirm-final`, { method: "POST", body: {} });
      S.project = data.project;
      S.task = S.project.active_task || S.task;
      renderWorkbench();
      toast("已确认：成果正式生效，状态为“已确认（用户）”", "ok");
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
  });
  bindRefcards();
  bindTemplates();
  bindAigen();
}

function scrollLog() {
  const el = $("#task-log");
  if (el) el.scrollTop = el.scrollHeight;
}

export { bindWorkbenchEvents, labelClassFor, openOverrideEditor, renderDeliverables, renderNewProjectForm, renderProjectDetail, renderProjectList, renderSteps, renderTaskPanel, renderWorkbench, scrollLog, stepName };
