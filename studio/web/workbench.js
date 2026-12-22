// 工作台视图：首屏“下一步”条 + 三分区（待办 / 项目 / 成果）+ 工具抽屉；新建一次点击即开跑。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { loadInbox } from "./inbox.js";
import { loadProjects, loadStepNotes, refreshProject, schedulePoll, selectProject } from "./data.js";
import { bindTemplates, renderTemplatesCard } from "./templates.js";
import { bindRefcards, renderRefcardsCard } from "./refcards.js";
import { askRerun } from "./rerun_impact.js";
import { bindAigen, renderAigenCard } from "./aigen.js";
import { renderSteps } from "./workbench_steps.js";
import { renderTaskPanel, scrollLog, stepName } from "./workbench_task.js";
import { openOverrideEditor, renderDeliverables, setWbRerender } from "./workbench_output.js";

const TAB_LABELS = [["todo", "待办"], ["projects", "项目"], ["output", "成果"]];

// ---------- 视图装配 ----------
function renderWorkbench() {
  const view = $("#view");
  view.innerHTML = tx(`
    ${renderNextBar()}
    <div class="work-grid">
      <div>
        <div class="card" style="padding:16px">
          <div class="card-head" style="margin-bottom:10px">
            <h3 class="card-title">项目</h3>
            <button class="btn primary" id="btn-new-project" style="padding:6px 10px;font-size:12px">＋ 新建</button>
          </div>
          ${renderProjectList()}
        </div>
      </div>
      <div>
        ${renderTabs()}
        <div class="wb-pane">${renderPane()}</div>
      </div>
    </div>
    ${S.toolOpen ? renderToolDrawer() : ""}`);
  bindWorkbenchEvents();
  if (S.task && S.task.events) scrollLog();
  // 从画布成果节点跳过来：自动打开该成果的既有覆盖编辑器（编辑与历史都在这里）
  if (S.wbPendingOverride) {
    const key = S.wbPendingOverride;
    S.wbPendingOverride = "";
    setTimeout(() => openOverrideEditor(key), 0);
  }
}

function renderNextBar() {
  const p = S.project;
  const task = S.task;
  if (!p) {
    return `<div class="next-bar"><div class="next-txt"><b>下一步：</b>粘贴任务书就能开始；AI 每完成一步都会停下等您确认。</div>
      <button class="btn primary" id="btn-new-project-top">＋ 新建项目</button></div>`;
  }
  if (task && task.status === "awaiting_confirmation") {
    return `<div class="next-bar attention"><div class="next-txt"><b>等待您确认：</b>${esc(stepName(p, task.pending_step) || "当前步骤")}</div>
      <button class="btn primary" id="btn-next-confirm">去确认这一步</button></div>`;
  }
  if (task && ["queued", "running"].includes(task.status)) {
    return `<div class="next-bar"><div class="next-txt"><b>AI 正在执行：</b>${esc(stepName(p, task.current_step) || "任务进行中")}（跑完会停下等您确认）</div>
      <button class="btn" id="btn-next-stop">停止任务</button></div>`;
  }
  if (task && task.status === "done" && !p.final_confirmed) {
    return `<div class="next-bar attention"><div class="next-txt"><b>全部完成，等待您拍板：</b>确认后成果才正式生效。</div>
      <button class="btn primary" id="btn-final-confirm">确认项目成果（生效）</button></div>`;
  }
  if (p.has_brief) {
    return `<div class="next-bar"><div class="next-txt"><b>下一步：</b>${p.final_confirmed ? "成果已确认；可重新跑一遍再确认一次。" : "开始全流程，AI 跑完关键步骤会停下等您确认。"}</div>
      <button class="btn primary" id="btn-start-flow">${p.final_confirmed ? "重新开始全流程" : "开始全流程"}</button></div>`;
  }
  return `<div class="next-bar"><div class="next-txt"><b>这个项目没有任务书文件</b>，只能查看已有成果；要跑全流程请新建项目。</div></div>`;
}

function renderTabs() {
  return `<div class="wb-tabs">` + TAB_LABELS.map(([key, label]) =>
    `<button class="wb-tab${S.wbTab === key ? " active" : ""}" data-wbtab="${key}">${label}</button>`).join("")
    + `<button class="wb-tab tools${S.toolOpen ? " active" : ""}" id="btn-tools"><span>工具</span><span class="tool-arrow">${S.toolOpen ? "▾" : "▸"}</span></button></div>`;
}

function renderPane() {
  const p = S.project;
  if (!p) return renderProjectsTab();
  if (S.wbTab === "projects") return renderProjectsTab();
  if (S.wbTab === "output") return renderDeliverables(p);
  return `${renderTodoTab(p)}`;
}

function renderTodoTab(p) {
  return `<div class="card" id="project-detail">
    <div class="card-head">
      <div>
        <h3 class="card-title">${esc(p.name)}</h3>
      </div>
      <div class="btn-row">
        <span class="chip ${p.final_confirmed ? "green" : "amber"}">${esc(p.final_label)}</span>
        <button class="btn" id="btn-refresh-project">刷新</button>
        <button class="btn danger" id="btn-del-project">删除项目</button>
      </div>
    </div>
    ${renderSteps(p)}
    ${finalNote(p)}
  </div>
  ${renderTaskPanel(p)}`;
}

function renderProjectsTab() {
  const p = S.project;
  const showNew = S.showNew || !S.projects.length;
  const summary = p ? `<div class="card" style="margin-top:16px">
    <div class="card-head">
      <div>
        <h3 class="card-title">${esc(p.name)}</h3>
      </div>
      <button class="btn" id="btn-refresh-project">刷新</button>
      <button class="btn danger" id="btn-del-project">删除项目</button>
    </div>
    <div class="chips">
      <span class="chip ${p.final_confirmed ? "green" : "amber"}">${esc(p.final_label)}</span>
      <span class="chip gray">${p.has_brief ? "已有任务书" : "未带任务书文件"}</span>
      <span class="chip gray">项目目录：${esc(p.id)}</span>
    </div>
  </div>` : `<div class="card" style="margin-top:16px"><div class="empty">还没有项目：粘贴任务书后一次点击就会开始；也可以直接用示例跑一遍。</div></div>`;
  return `${showNew ? renderNewProjectForm() : ""}${summary}`;
}

function renderToolDrawer() {
  if (!S.project) return "";
  return tx(`<aside class="tool-drawer">
    <div class="tool-head"><b>工具</b><button class="btn ghost" id="btn-tools-close">收起</button></div>
    <div class="tool-body">
      ${renderRefcardsCard()}
      ${renderTemplatesCard()}
      ${renderAigenCard()}
    </div>
  </aside>`);
}

function finalNote(p) {
  if (S.task && S.task.status === "done" && !p.final_confirmed) {
    return `<div class="final-confirm"><div class="txt"><b>全部步骤已完成，等待您拍板：</b>核对图纸、汇报与指标后，点上方的“确认项目成果”即可生效（标记为“已确认（用户）”）</div></div>`;
  }
  if (p.final_confirmed) {
    return `<div class="final-confirm done"><div class="txt"><b>成果已由您确认生效</b>（${esc(p.final_confirmed_at || "")}）。如重新运行，需再次确认。</div><span class="chip green">已确认（用户）</span></div>`;
  }
  if (!p.deliverables || !p.deliverables.length) {
    return `<div class="final-confirm" style="background:#fffaf2;border-color:#f0d8ba"><div class="txt" style="color:#8a531b"><b>还没有生成成果。</b>点上方的“开始全流程”，AI 每完成一个关键步骤都会停下来等您确认。</div></div>`;
  }
  return "";
}

function renderProjectList() {
  if (!S.projects.length) return `<div class="empty">还没有项目，点击“新建”开始第一个方案。</div>`;
  return `<div class="project-list">` + S.projects.map((p) => {
    const active = p.id === S.currentId ? " active" : "";
    return `<div class="project-item${active}" data-pid="${esc(p.id)}" role="button" tabindex="0">
      <button class="proj-del" data-del-pid="${esc(p.id)}" data-del-name="${esc(p.name)}" title="删除这个项目">删除</button>
      <div class="name">${esc(p.name)}</div>
      <div class="project-meta">
        <span>${p.steps_with_output} / ${p.total_steps} 步有成果</span>
        <span class="chip ${p.final_confirmed ? "green" : "amber"}" style="padding:2px 7px;font-size:10px">${p.final_confirmed ? "已确认" : "AI 建议"}</span>
      </div>
    </div>`;
  }).join("") + `</div>`;
}

function renderNewProjectForm() {
  return `<div class="card" id="new-project-card">
    <div class="card-head">
      <div><h3 class="card-title">新建项目</h3></div>
      <button class="btn ghost" id="btn-cancel-new">收起</button>
    </div>
    <div class="field"><label>设计任务书 / 场地条件</label>
      <textarea class="textarea" id="new-brief" placeholder="把任务书内容粘贴到这里…"></textarea>
    </div>
    <div class="field" style="margin-top:10px"><label>项目名称（可留空，自动取任务书首行）</label>
      <input class="input" id="new-name" placeholder="留空自动命名，例如：滨江创意文化中心" />
    </div>
    <div class="form-actions">
      <button class="btn" id="btn-sample-brief">用示例任务书跑一遍</button>
      <div class="btn-row">
        <button class="btn ghost" id="btn-cancel-new2">取消</button>
        <button class="btn primary" id="btn-create-project">创建并开始</button>
      </div>
    </div>
  </div>`;
}

// ---------- 交互 ----------
function inferName(text) {
  const line = String(text || "").split(/\r?\n/).map((s) => s.trim()).find((s) => s && !/^[#\-*=]+$/.test(s)) || "";
  return line.replace(/^#+\s*/, "").replace(/^(项目名称|项目名|工程名称|名称)\s*[:：]\s*/, "").trim().slice(0, 40);
}

async function startFlow(paint) {
  if (!S.currentId) return;
  const rerender = paint || renderWorkbench;
  const btn = $("#btn-start-flow");
  if (btn) { btn.disabled = true; btn.textContent = "正在启动…"; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/start`, { method: "POST", body: { workers: 3 } });
    S.task = data.task;
    rerender();
    toast("已开始：AI 完成关键步骤后会停下等您确认", "ok");
    schedulePoll();
    loadInbox();
  } catch (e) {
    toast(e.message, "bad");
    rerender();
  }
}

async function createAndStart(btn, briefText, paint) {
  const rerender = paint || renderWorkbench;
  const brief = briefText != null ? briefText : (($("#new-brief") || {}).value || "");
  const typed = (($("#new-name") || {}).value || "").trim();
  if (!brief.trim()) return toast("请粘贴任务书，或点“用示例任务书跑一遍”", "bad");
  const name = typed || inferName(brief) || "未命名项目";
  if (btn) { btn.disabled = true; btn.textContent = "创建中…"; }
  let pid = "";
  try {
    const data = await api("/api/projects", { method: "POST", body: { name, brief_text: brief } });
    pid = data.project.id;
    S.showNew = false;
    await loadProjects();
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = "创建并开始"; }
    return toast(e.message, "bad");
  }
  await selectProject(pid);
  S.wbTab = "todo";
  rerender();
  toast("项目已创建，正在开始执行…", "ok");
  await startFlow(rerender);
}

async function sampleRun(btn, paint) {
  if (btn) { btn.disabled = true; btn.textContent = "载入示例…"; }
  try {
    const data = await api("/api/sample-brief");
    const text = data.text || "";
    const ta = $("#new-brief"); if (ta) ta.value = text;
    const nameEl = $("#new-name");
    if (nameEl && !nameEl.value.trim()) nameEl.value = "滨江创意文化中心（示例）";
    await createAndStart(btn, text, paint);
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = "用示例任务书跑一遍"; }
    toast(e.message, "bad");
  }
}

function scrollToPending() {
  const task = S.task || {};
  const el = task.pending_step ? $(`[data-step="${task.pending_step}"]`) : null;
  if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
  const ta = $("#confirm-comment");
  if (ta) ta.focus();
}

async function cancelTask() {
  if (!S.task) return;
  try {
    const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/cancel`, { method: "POST", body: {} });
    S.task = data.task;
    await refreshProject(true);
    renderWorkbench();
    toast("已停止任务", "ok");
    loadInbox();
  } catch (e) { toast(e.message, "bad"); }
}

async function resumeTask(btn) {
  if (!S.task) return;
  const rest = (S.task.steps || []).slice(S.task.step_index || 0);
  const scope = rest.map((sid) => stepName(S.project, sid)).join(" → ");
  if (!rest.length) return toast("这次任务已经没有剩余步骤了", "bad");
  if (!window.confirm(`确认从断点接着跑吗？本次补跑 ${rest.length} 步：${scope}。已完成的步骤不会重跑，确认点照常停下。`)) return;
  if (btn) btn.disabled = true;
  try {
    const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/resume`, { method: "POST", body: {} });
    S.task = data.task;
    await refreshProject(true);
    renderWorkbench();
    toast("已从断点接着跑，确认点照常停下", "ok");
    schedulePoll();
    loadInbox();
  } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
}

async function deleteProject(pid, name, btn) {
  if (!pid) return;
  const tip = `确认删除项目「${name || pid}」吗？项目目录、图纸、汇报、对话与画布记录会一起删除，无法恢复；如要留底，请先到「更多 → 环境自检 → 数据备份与恢复」备份一份。`;
  if (!window.confirm(tip)) return;
  if (btn) btn.disabled = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(pid)}`, { method: "DELETE" });
    S.projects = data.projects || [];
    if (S.currentId === pid) { S.currentId = null; S.project = null; S.task = null; }
    S.showNew = false;
    renderWorkbench();
    const stopped = data.stopped_tasks ? `，并停止了 ${data.stopped_tasks} 个进行中的任务` : "";
    toast(`已删除项目「${data.name || name}」${stopped}`, "ok");
    loadInbox();
  } catch (e) {
    if (btn) btn.disabled = false;
    toast(e.message, "bad");
  }
}

function bindWorkbenchEvents() {
  $$(".project-item").forEach((el) => el.addEventListener("click", () => selectProject(el.dataset.pid)));
  $$("[data-del-pid]").forEach((el) => el.addEventListener("click", (e) => {
    e.stopPropagation();
    deleteProject(el.dataset.delPid, el.dataset.delName, el);
  }));
  const btnDelProject = $("#btn-del-project");
  if (btnDelProject && S.project) {
    btnDelProject.addEventListener("click", () => deleteProject(S.project.id, S.project.name, btnDelProject));
  }
  $$("[data-wbtab]").forEach((el) => el.addEventListener("click", () => {
    S.wbTab = el.dataset.wbtab; S.showNew = false; renderWorkbench();
  }));
  const btnTools = $("#btn-tools");
  if (btnTools) btnTools.addEventListener("click", () => { S.toolOpen = !S.toolOpen; renderWorkbench(); });
  const btnToolsClose = $("#btn-tools-close");
  if (btnToolsClose) btnToolsClose.addEventListener("click", () => { S.toolOpen = false; renderWorkbench(); });
  const openNew = () => { S.showNew = true; S.wbTab = "projects"; renderWorkbench(); };
  ["#btn-new-project", "#btn-new-project-top"].forEach((sel) => {
    const el = $(sel); if (el) el.addEventListener("click", openNew);
  });
  ["#btn-cancel-new", "#btn-cancel-new2"].forEach((sel) => {
    const el = $(sel); if (el) el.addEventListener("click", () => { S.showNew = false; renderWorkbench(); });
  });
  const btnSample = $("#btn-sample-brief");
  if (btnSample) btnSample.addEventListener("click", () => sampleRun(btnSample));
  const btnCreate = $("#btn-create-project");
  if (btnCreate) btnCreate.addEventListener("click", () => createAndStart(btnCreate));
  const btnRefresh = $("#btn-refresh-project");
  if (btnRefresh) btnRefresh.addEventListener("click", async () => { await refreshProject(false); renderWorkbench(); });
  $$("[data-ov-key]").forEach((b) => b.addEventListener("click", (e) => {
    e.preventDefault();
    openOverrideEditor(b.dataset.ovKey);
  }));
  const btnStart = $("#btn-start-flow");
  if (btnStart) btnStart.addEventListener("click", () => startFlow());
  const btnNextConfirm = $("#btn-next-confirm");
  if (btnNextConfirm) btnNextConfirm.addEventListener("click", scrollToPending);
  const btnNextStop = $("#btn-next-stop");
  if (btnNextStop) btnNextStop.addEventListener("click", cancelTask);
  const btnCancel = $("#btn-cancel-task");
  if (btnCancel) btnCancel.addEventListener("click", cancelTask);
  const btnResume = $("#btn-resume-task");
  if (btnResume) btnResume.addEventListener("click", () => resumeTask(btnResume));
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
      loadInbox();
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
      loadInbox();
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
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
      loadInbox();
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
  });
  $$(".step-rerun").forEach((el) => el.addEventListener("click", () => askRerun(el.dataset.rerun, async () => {
    const sid = el.dataset.rerun;
    el.disabled = true;
    el.textContent = "正在重跑…";
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/steps/${encodeURIComponent(sid)}/rerun`, { method: "POST", body: {} });
      S.task = data.task;
      renderWorkbench();
      toast("已重跑这一步：画布意见会带上，跑完会停下来等你确认", "ok");
      schedulePoll();
      loadInbox();
    } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
  })));
  bindRefcards();
  bindTemplates();
  bindAigen();
}

setWbRerender(renderWorkbench);

export { createAndStart, renderNewProjectForm, renderWorkbench, sampleRun };
