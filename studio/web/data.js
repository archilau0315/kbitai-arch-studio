// 数据加载：项目、模型、技能、角色、对话、纪要与意图，以及环境自检触发。

import { $, S, api, esc, toast } from "./core.js";
import { renderWorkbench } from "./workbench.js";
import { loadTemplateExtras } from "./templates.js";
import { loadRefcards } from "./refcards.js";
import { loadAigen } from "./aigen.js";
import { renderDoctor } from "./plugins.js";
import { loadInbox } from "./inbox.js";

// ---------- 数据加载 ----------
async function loadProjects() {
  try {
    const data = await api("/api/projects");
    S.projects = data.projects || [];
    if (S.currentId && !S.projects.some((p) => p.id === S.currentId)) S.currentId = null;
    if (!S.currentId && S.projects.length && !S.project) {
      // 默认选第一个，但不强制
    }
  } catch (e) { toast(e.message, "bad"); }
}

async function selectProject(id) {
  S.currentId = id;
  S.chatRoleId = "auto";
  S.boardRef = null;
  window.dispatchEvent(new CustomEvent("kbitai:projectchange"));
  try {
    const data = await api("/api/projects/" + encodeURIComponent(id));
    S.project = data.project;
    S.task = S.project.active_task || null;
    S.showNew = false;
    await loadStepNotes();
    await loadStepRuns();
    await loadRefcards();
    await loadAigen();
    await loadTemplateExtras();
    const { showPage } = await import("./nav.js");
    await showPage(S.page);
    if (S.task && ["queued", "running"].includes(S.task.status)) schedulePoll();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function refreshProject(keepTask) {
  if (!S.currentId) return;
  try {
    const data = await api("/api/projects/" + encodeURIComponent(S.currentId));
    S.project = data.project;
    if (!keepTask && data.project.active_task) S.task = data.project.active_task;
    await loadStepNotes();
    await loadStepRuns();
    await loadRefcards();
    await loadAigen();
    await loadTemplateExtras();
  } catch (e) { toast(e.message, "bad"); }
}

async function paintProjectPage(reloadCanvas) {
  if (S.page === "workbench") {
    renderWorkbench();
  } else if (S.page === "collab") {
    const board = await import("./board.js");
    if (reloadCanvas) {
      await board.loadBoard();
      await board.loadBoardAssets();
      await board.loadBoardProject();
    }
    board.renderCollab();
  }
}

function schedulePoll() {
  clearTimeout(S.pollTimer);
  const tid = S.task && S.task.id;
  if (!tid) return;
  S.pollTimer = setTimeout(async () => {
    try {
      const data = await api("/api/tasks/" + encodeURIComponent(tid));
      if (!S.task || S.task.id !== tid) return;
      const prevStatus = S.task.status;
      S.task = data.task;
      if (["queued", "running"].includes(data.task.status)) {
        if (S.page === "workbench" || prevStatus !== data.task.status) await paintProjectPage(false);
        schedulePoll();
      } else {
        await refreshProject(true);
        await paintProjectPage(true);
        loadInbox();
        if (prevStatus !== data.task.status) {
          if (data.task.status === "awaiting_confirmation") toast("AI 建议已生成，等待您确认后才继续", "ok");
          if (data.task.status === "done") toast("全部步骤完成，请确认是否让成果生效", "ok");
          if (data.task.status === "failed") toast("步骤执行失败，请查看日志", "bad");
        }
      }
    } catch (e) {
      S.pollTimer = setTimeout(schedulePoll, 1500);
    }
  }, 1000);
}

async function loadModels() {
  try {
    const data = await api("/api/models");
    S.models = data.models || [];
  } catch (e) { toast(e.message, "bad"); }
}

async function loadSkills() {
  try {
    const data = await api("/api/skills");
    S.skills = data.skills || [];
  } catch (e) { toast(e.message, "bad"); }
}

async function loadRoles() {
  try {
    const data = await api("/api/roles");
    S.roles = data.roles || [];
    if (S.chatRoleId !== "auto" && !S.roles.some((r) => r.id === S.chatRoleId)) S.chatRoleId = "auto";
  } catch (e) { toast(e.message, "bad"); }
}

async function loadChat() {
  if (!S.currentId) { S.chatMessages = []; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/chat`);
    S.chatMessages = data.messages || [];
  } catch (e) { S.chatMessages = []; toast(e.message, "bad"); }
}

async function loadMinutes() {
  if (!S.currentId) { S.minutes = { draft: null, confirmed: [] }; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/minutes`);
    S.minutes = { draft: data.draft || null, confirmed: data.confirmed || [] };
  } catch (e) { S.minutes = { draft: null, confirmed: [] }; }
}

async function loadStepNotes() {
  if (!S.currentId) { S.stepNotes = {}; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/step-notes`);
    S.stepNotes = data.notes || {};
  } catch (e) { S.stepNotes = {}; }
}

async function loadStepRuns() {
  if (!S.currentId) { S.stepRuns = {}; S.stepStale = {}; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/step-runs`);
    S.stepRuns = data.runs || {};
    S.stepStale = data.stale || {};
  } catch (e) { S.stepRuns = {}; S.stepStale = {}; }
}

async function loadIntents() {
  if (!S.currentId) { S.intents = []; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/intents`);
    S.intents = data.items || [];
  } catch (e) { S.intents = []; }
}

function renderIntents() {
  const items = S.intents || [];
  return `<div class="intent-box">
    <div class="intent-head">
      <b>主创已确认约束</b>
      <span class="hint">AI 必须遵守；您可随时补充或删除，立即生效</span>
    </div>
    <div class="intent-list">
      ${items.length ? items.map((it) => `<span class="intent-chip" title="${esc(it.at || "")}">
        <span>${esc(it.text)}</span>
        <button class="intent-del" data-intent-del="${esc(it.id)}" title="删除这条约束">×</button>
      </span>`).join("") : `<span class="hint">暂无约束。写下您的要求，例如：“入口不采用高层塔楼，只借鉴参考图的材质、灯光和屋顶绿化”。</span>`}
    </div>
    <div class="intent-add">
      <input class="input" id="intent-input" maxlength="600" placeholder="补充一条约束 / 修改意见（回车添加）…" />
      <button class="btn" id="btn-intent-add">添加约束</button>
    </div>
  </div>`;
}

async function runDoctor() {
  S.doctorLoading = true;
  renderDoctor();
  try {
    const data = await api("/api/doctor");
    S.doctor = data;
  } catch (e) {
    S.doctor = { ok: false, text: "自检失败：" + e.message };
  }
  S.doctorLoading = false;
  renderDoctor();
}

export { loadChat, loadIntents, loadMinutes, loadModels, loadProjects, loadRoles, loadSkills, loadStepNotes, loadStepRuns, refreshProject, renderIntents, runDoctor, schedulePoll, selectProject };
