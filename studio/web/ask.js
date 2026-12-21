// 全局统一输入：一句话自动路由到专业对话、画布意见、确认闸门或 AI 生图。

import { $, S, api, esc, toast } from "./core.js";
import { t, tx } from "./i18n.js";
import { showPage } from "./nav.js";
import { applyBoard, askBoardCard } from "./board.js";
import { refreshProject, schedulePoll } from "./data.js";
import { loadInbox } from "./inbox.js";

const ACTION_LABELS = {
  chat: "专业对话",
  opinion: "画布意见",
  image: "AI 生图",
  confirm: "确认当前步骤",
};

function currentProject() {
  return S.projects.find((p) => p.id === S.currentId) || S.project || null;
}

function manualRole() {
  if (S.chatRoleId === "auto") return null;
  return S.roles.find((r) => r.id === S.chatRoleId) || null;
}

function actionLabel(route) {
  if (route.action === "confirm" && route.decision === "reject") return "否决当前步骤";
  return ACTION_LABELS[route.action] || route.action;
}

function renderAsk() {
  const root = $("#ask-root");
  if (!root) return;
  const project = currentProject();
  const manual = manualRole();
  const route = S.askRoute;
  const roleControl = S.page === "collab"
    ? `<label class="ask-role">专业<select class="select" id="ask-role" ${S.askBusy ? "disabled" : ""}>
        <option value="auto">自动匹配（默认）</option>
        ${S.roles.map((r) => `<option value="${esc(r.id)}" ${r.id === S.chatRoleId ? "selected" : ""}>${esc(r.name)}</option>`).join("")}
      </select></label>`
    : `<span class="ask-mode ${manual ? "manual" : ""}">${manual ? `<span>手动指定：</span>${esc(manual.name)}` : "自动匹配专业与动作"}</span>`;
  root.innerHTML = tx(`<section class="ask-dock" aria-label="统一 AI 输入">
    <div class="ask-line">
      <span class="ask-mark">AI</span>
      <textarea class="ask-input" id="ask-input" rows="1" maxlength="1500"
        placeholder="直接说问题或修改要求，Enter 发送，Shift+Enter 换行"
        ${S.askBusy || !project ? "disabled" : ""}>${esc(S.askDraft || "")}</textarea>
      <button class="btn primary ask-send" id="ask-send" ${S.askBusy || !project ? "disabled" : ""}>
        ${S.askBusy ? "处理中…" : "发送"}
      </button>
    </div>
    <div class="ask-meta">
      <span class="ask-project">${project ? `<span>当前项目：</span>${esc(project.name)}` : "请先在项目画布新建或选择项目"}</span>
      ${roleControl}
      ${S.askBusy && !route ? `<span class="ask-working">正在识别意图…</span>` : ""}
      ${route ? `<span class="ask-route"><b>${esc(route.role_name)}</b><i>·</i>${esc(actionLabel(route))}</span>` : ""}
    </div>
  </section>`);
  const input = $("#ask-input");
  if (input) {
    input.style.height = "auto";
    input.style.height = Math.min(112, Math.max(38, input.scrollHeight)) + "px";
  }
}

async function openPage(page) {
  if (location.hash !== "#" + page) history.pushState(null, "", "#" + page);
  await showPage(page);
}

async function runChat(route, text) {
  await runOpinion(route, text);
}

async function runOpinion(route, text) {
  const ref = S.page === "collab" ? (S.boardRef || {}) : {};
  const n = (S.board || []).length;
  const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards`, {
    method: "POST",
    body: {
      text, role_id: route.role, x: 120 + (n % 4) * 28, y: 120 + (n % 4) * 24,
      ref_rel: ref.rel || "", ref_title: ref.title || "",
    },
  });
  applyBoard(data);
  const cid = (data.card || {}).id;
  await openPage("collab");
  if (cid) await askBoardCard(cid);
}

async function runImage(text) {
  const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/ai-images`, {
    method: "POST", body: { prompt: text, size: "1024x1024", note: "" },
  });
  S.aiimgs = data.items || [];
  const rels = (data.made || []).filter((it) => it.file).map((it) => `studio/ai_images/${it.file}`);
  if (rels.length) {
    const boardData = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/images`, {
      method: "POST", body: { source_rels: rels, title: "" },
    });
    applyBoard(boardData);
  }
  await openPage("collab");
  toast("已生成图片并铺到项目画布（AI 建议，待您确认）", "ok");
}

async function runConfirm(route, text) {
  const task = S.task;
  if (!task || task.status !== "awaiting_confirmation") throw new Error("当前没有等待确认的步骤");
  const reject = route.decision === "reject";
  const data = await api(`/api/tasks/${encodeURIComponent(task.id)}/${reject ? "reject" : "confirm"}`, {
    method: "POST", body: { comment: text },
  });
  S.task = data.task;
  await refreshProject(true);
  await openPage("collab");
  if (!reject) schedulePoll();
  loadInbox();
  toast(reject ? "已否决本步，任务已停止" : "已确认，继续下一步", "ok");
}

async function sendAsk() {
  const text = (S.askDraft || "").trim();
  if (S.askBusy) return;
  if (!text) return toast("请先写下问题或修改要求", "bad");
  if (!S.currentId) return toast("请先选择项目", "bad");
  S.askBusy = true;
  S.askRoute = null;
  renderAsk();
  try {
    const detail = await api(`/api/projects/${encodeURIComponent(S.currentId)}`);
    S.project = detail.project;
    S.task = detail.project.active_task || null;
    const pending = !!(S.task && S.task.status === "awaiting_confirmation");
    const data = await api("/api/route", { method: "POST", body: { text, pending } });
    const route = Object.assign({}, data.route);
    const manual = manualRole();
    if (manual && ["chat", "opinion"].includes(route.action)) {
      route.role = manual.id;
      route.role_name = manual.name;
      route.manual = true;
    }
    S.askRoute = route;
    renderAsk();
    if (route.action === "chat") await runChat(route, text);
    else if (route.action === "opinion") await runOpinion(route, text);
    else if (route.action === "image") await runImage(text);
    else if (route.action === "confirm") await runConfirm(route, text);
    S.askDraft = "";
    S.boardRef = null;
  } catch (e) {
    toast(e.message, "bad");
  } finally {
    S.askBusy = false;
    renderAsk();
  }
}

let askEventsBound = false;

function mountAsk() {
  const root = $("#ask-root");
  if (!root || askEventsBound) return;
  askEventsBound = true;
  document.addEventListener("input", (e) => {
    if (e.target.id !== "ask-input") return;
    S.askDraft = e.target.value;
    e.target.style.height = "auto";
    e.target.style.height = Math.min(112, Math.max(38, e.target.scrollHeight)) + "px";
  });
  document.addEventListener("change", (e) => {
    if (e.target.id !== "ask-role") return;
    S.chatRoleId = e.target.value;
    S.askRoute = null;
    renderAsk();
  });
  document.addEventListener("keydown", (e) => {
    if (e.target.id === "ask-input" && e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendAsk();
    }
  });
  document.addEventListener("click", (e) => {
    if (e.target.closest("#ask-send")) sendAsk();
  });
  window.addEventListener("kbitai:lang", renderAsk);
  window.addEventListener("kbitai:rolemode", renderAsk);
  window.addEventListener("kbitai:projectchange", () => {
    S.askDraft = "";
    S.askRoute = null;
    renderAsk();
  });
  window.addEventListener("kbitai:askdraft", () => {
    renderAsk();
    const input = $("#ask-input");
    if (input) {
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
      input.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  });
  renderAsk();
}

export { mountAsk, renderAsk, sendAsk };
