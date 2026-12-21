// 统一工作空间：无限画布为主视图（左：项目轨道；中：画布与意见；右：检查器负责状态与拍板）。
// 原则：画布装“对象与关系”，面板装“表单与确认”；两者共用同一份 S 数据，切项目只换数据不换页面。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { applyBoardView, canvasHtml, drawBoardLines } from "./board.js";
import { bindCollab } from "./board_bind.js";
import { renderZones } from "./board_zone.js";
import { bindInspector, cancelTask, deleteProject, inspectorHtml } from "./inspector.js";
import { stepName } from "./workbench_task.js";
import { loadProjects, selectProject, schedulePoll } from "./data.js";
import { loadInbox } from "./inbox.js";
import { bindAigen, renderAigenCard } from "./aigen.js";
import { bindRefcards, renderRefcardsCard } from "./refcards.js";
import { bindTemplates, renderTemplatesCard } from "./templates.js";
import { setWbRerender } from "./workbench_output.js";

// ---------- 顶部“下一步”条 ----------
function nextBarHtml() {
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

// ---------- 左：项目轨道 ----------
function projectListHtml() {
  if (!S.projects.length) return `<div class="empty">还没有项目，点“新建”开始第一个方案。</div>`;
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

function railHtml() {
  return tx(`<div class="ws-rail-head">
      <b>项目</b>
      <button class="btn primary" id="btn-new-project" style="padding:5px 9px;font-size:12px">＋ 新建</button>
    </div>
    ${projectListHtml()}`);
}

function newProjectHtml() {
  return tx(`<div class="card" id="new-project-card">
    <div class="card-head">
      <div><h3 class="card-title">新建项目</h3><p class="card-desc">粘贴任务书，点一下“创建并开始”就开跑；项目名称留空会自动取任务书首行。任务书会保存在项目目录 inputs/brief.md。</p></div>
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
  </div>`);
}

// ---------- 中：画布内的关卡轨道（屏幕空间浮层，不写进画布坐标） ----------
function trackHtml() {
  const steps = (S.project && S.project.steps) || [];
  if (!steps.length) return "";
  if (!S.wsTrack) return `<button class="ws-track-mini" id="btn-ws-track">关卡轨道 · ${steps.length} 步</button>`;
  const items = steps.map((s) => {
    const tone = (s.status === "confirmed" || s.has_output) ? "ok"
      : s.status === "awaiting_confirmation" ? "wait"
        : ["running", "queued"].includes(s.status) ? "run"
          : ["rejected", "failed"].includes(s.status) ? "bad" : "";
    return `<li class="${tone}${s.gate ? " gate" : ""}" data-ws-goto="${esc(s.id)}" title="${esc(s.desc || s.name)}">
      <span class="no">${String(s.order).padStart(2, "0")}</span>
      <span class="nm">${esc(s.name)}</span>
      <span class="st"></span>
    </li>`;
  }).join("");
  return tx(`<nav class="ws-track" id="ws-track">
    <div class="ws-track-h"><span>关卡轨道</span><button class="btn ghost" id="btn-ws-track">收起</button></div>
    <ol>${items}</ol>
  </nav>`);
}

function toolsHtml() {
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

// ---------- 装配 ----------
function renderWorkspace() {
  const view = $("#view");
  if (!view) return;
  view.innerHTML = tx(`
    ${nextBarHtml()}
    ${S.showNew ? newProjectHtml() : ""}
    <div class="ws-shell">
      <aside class="ws-rail">${railHtml()}</aside>
      <section class="ws-canvas">${canvasHtml(trackHtml())}</section>
      <aside class="ws-insp" id="ws-insp">${inspectorHtml()}</aside>
    </div>
    ${S.toolOpen ? toolsHtml() : ""}`);
  bindWorkspace();
  applyBoardView();
  renderZones();
  drawBoardLines();
}

function bindTrack() {
  const btn = $("#btn-ws-track");
  if (btn) btn.addEventListener("click", () => { S.wsTrack = !S.wsTrack; renderWorkspace(); });
  $$("[data-ws-goto]").forEach((li) => li.addEventListener("click", () => {
    const el = document.querySelector(`#ws-insp [data-step="${li.dataset.wsGoto}"]`);
    if (!el) return;
    el.open = true;
    el.scrollIntoView({ block: "center", behavior: "smooth" });
    el.classList.add("flash");
    setTimeout(() => el.classList.remove("flash"), 1200);
  }));
}

function scrollToPending() {
  const sid = (S.task || {}).pending_step;
  const el = sid ? document.querySelector(`#ws-insp [data-step="${sid}"]`) : null;
  if (el) { el.open = true; el.scrollIntoView({ block: "center", behavior: "smooth" }); }
  const ta = $("#confirm-comment");
  if (ta) ta.focus();
}

// ---------- 交互 ----------
function inferName(text) {
  const line = String(text || "").split(/\r?\n/).map((s) => s.trim()).find((s) => s && !/^[#\-*=]+$/.test(s)) || "";
  return line.replace(/^#+\s*/, "").replace(/^(项目名称|项目名|工程名称|名称)\s*[:：]\s*/, "").trim().slice(0, 40);
}

async function startFlow() {
  if (!S.currentId) return;
  const btn = $("#btn-start-flow");
  if (btn) { btn.disabled = true; btn.textContent = "正在启动…"; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/start`, { method: "POST", body: { workers: 3 } });
    S.task = data.task;
    renderWorkspace();
    toast("已开始：AI 完成关键步骤后会停下等您确认", "ok");
    schedulePoll();
    loadInbox();
  } catch (e) {
    toast(e.message, "bad");
    renderWorkspace();
  }
}

async function createAndStart(btn, briefText) {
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
  toast("项目已创建，正在开始执行…", "ok");
  await startFlow();
}

async function sampleRun(btn) {
  if (btn) { btn.disabled = true; btn.textContent = "载入示例…"; }
  try {
    const data = await api("/api/sample-brief");
    const text = data.text || "";
    const ta = $("#new-brief"); if (ta) ta.value = text;
    const nameEl = $("#new-name");
    if (nameEl && !nameEl.value.trim()) nameEl.value = "滨江创意文化中心（示例）";
    await createAndStart(btn, text);
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = "用示例任务书跑一遍"; }
    toast(e.message, "bad");
  }
}

async function saveFinal(btn) {
  btn.disabled = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/confirm-final`, { method: "POST", body: {} });
    S.project = data.project;
    S.task = S.project.active_task || S.task;
    renderWorkspace();
    toast("已确认：成果正式生效，状态为“已确认（用户）”", "ok");
    loadInbox();
  } catch (e) { toast(e.message, "bad"); renderWorkspace(); }
}

function bindWorkspace() {
  $$("[data-pid]").forEach((el) => el.addEventListener("click", () => selectProject(el.dataset.pid)));
  $$("[data-del-pid]").forEach((el) => el.addEventListener("click", (e) => {
    e.stopPropagation();
    deleteProject(el.dataset.delPid, el.dataset.delName, el);
  }));
  const openNew = () => { S.showNew = true; renderWorkspace(); };
  ["#btn-new-project", "#btn-new-project-top"].forEach((sel) => {
    const el = $(sel); if (el) el.addEventListener("click", openNew);
  });
  ["#btn-cancel-new", "#btn-cancel-new2"].forEach((sel) => {
    const el = $(sel); if (el) el.addEventListener("click", () => { S.showNew = false; renderWorkspace(); });
  });
  const btnSample = $("#btn-sample-brief");
  if (btnSample) btnSample.addEventListener("click", () => sampleRun(btnSample));
  const btnCreate = $("#btn-create-project");
  if (btnCreate) btnCreate.addEventListener("click", () => createAndStart(btnCreate));
  const btnStart = $("#btn-start-flow");
  if (btnStart) btnStart.addEventListener("click", () => startFlow());
  const btnNextConfirm = $("#btn-next-confirm");
  if (btnNextConfirm) btnNextConfirm.addEventListener("click", scrollToPending);
  const btnNextStop = $("#btn-next-stop");
  if (btnNextStop) btnNextStop.addEventListener("click", cancelTask);
  const btnFinal = $("#btn-final-confirm");
  if (btnFinal) btnFinal.addEventListener("click", () => saveFinal(btnFinal));
  const btnToolsClose = $("#btn-tools-close");
  if (btnToolsClose) btnToolsClose.addEventListener("click", () => { S.toolOpen = false; renderWorkspace(); });
  bindInspector();
  bindTrack();
  bindCollab();
  bindRefcards();
  bindTemplates();
  bindAigen();
}

setWbRerender(renderWorkspace);

export { renderWorkspace };
