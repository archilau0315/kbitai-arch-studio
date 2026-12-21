// 全局统一输入：一句话自动路由到专业对话、画布意见、确认闸门或 AI 生图。

import { $, S, api, esc, toast } from "./core.js";
import { t, tx } from "./i18n.js";
import { showPage } from "./nav.js";
import { applyBoard, askBoardCard, openCompare, renderCollab } from "./board.js";
import { refreshProject, schedulePoll } from "./data.js";
import { loadInbox } from "./inbox.js";

const ACTION_LABELS = {
  chat: "专业对话",
  opinion: "画布意见",
  image: "AI 生图",
  confirm: "确认当前步骤",
};

// 意图比动作更细一层，用于“意图预览”与低置信澄清按钮
const INTENT_LABELS = { ask: "提问", adjust: "调整", compare: "比较", generate: "生图", confirm: "确认" };
const INTENT_ACTION = { ask: "chat", adjust: "opinion", compare: "chat", generate: "image", confirm: "confirm" };
const CARD_KIND = { image: "图片卡", opinion: "意见卡", reply: "AI 回应", plugin: "插件结果", reference: "参考卡", group: "分组" };
// 路由给的风险代码 → 中文提示（前端统一出词条，后端只给代码）
const RISK_LABELS = {
  cost: "会产生生图费用",
  candidate: "出新的候选，不覆盖正式成果",
  gate: "需要您确认",
  readonly: "只回答，不改任何文件",
  reference: "引用选中对象，不改原图",
};

// 当前选中：框选的卡片优先，其次点选的卡片，最后是流程节点
function selectionOf() {
  if (S.page !== "collab") return null;
  const ids = (S.boardPick || []).slice();
  if (!ids.length && S.boardCtx) ids.push(S.boardCtx);
  const cards = ids.map((id) => (S.board || []).find((c) => c.id === id)).filter(Boolean);
  if (cards.length) {
    const first = cards[0];
    return {
      kind: "card",
      id: cards.length > 1 ? "" : first.id,
      type: first.type || "",
      label: cards.length > 1 ? "" : String(first.title || first.text || "").slice(0, 40),
      role: first.role_id || "",
      count: cards.length,
      ids: cards.map((c) => c.id),
      reference_count: cards.filter((c) => c.type === "reference" && ["knowledge", "template", "skill"].includes(c.ref_kind)).length,
    };
  }
  const node = ((S.boardFlow || {}).nodes || []).find((n) => n.id === S.boardSel);
  if (!node) return null;
  return {
    kind: node.kind === "step" ? "step" : "output",
    id: node.id,
    type: node.file_kind || node.kind || "",
    label: String(node.title || "").slice(0, 40),
    role: "",
    step_id: node.ref || "",
    count: 1,
  };
}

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

// 选中感知的命令条：说清“现在选中了什么”，一键把意图定下来
function selBarHtml(sel) {
  if (!sel) return "";
  const multi = sel.count > 1;
  const kind = multi ? "框选卡片"
    : sel.kind === "step" ? "步骤节点"
      : sel.kind === "output" ? "成果节点" : (CARD_KIND[sel.type] || "画布卡片");
  const name = multi ? `${sel.count} 张卡片` : sel.label;
  const isStep = sel.kind === "step";
  const act = (intent, label) =>
    `<button class="btn${S.askIntent === intent ? " on" : ""}" data-ask-intent="${intent}">${label}</button>`;
  return `<div class="ask-sel">
    <span class="ask-sel-lab">已选中：</span>
    <span class="chip blue">${esc(kind)}</span>
    <b class="ask-sel-name" title="${esc(sel.label)}">${esc(name)}</b>
    <span class="ask-sel-acts">
      ${act("ask", isStep ? "问这一步" : "问这张")}
      ${act("adjust", isStep ? "改这一步" : "改这张")}
      ${multi ? act("compare", "和它比较") : ""}
      <button class="btn ghost" data-ask-clear="1">取消选择</button>
    </span>
  </div>`;
}

// 意图预览：发之前就看清目标、专业、动作和影响范围；拿不准时给两个候选
function previewHtml(route) {
  if (!route) return "";
  const target = route.target || {};
  const name = target.label || "";
  let tgt = "新卡片";
  if (target.kind === "step") tgt = name ? `目标：${name}` : "目标：当前步骤";
  else if (target.kind !== "new") tgt = name ? `目标：${name}` : "目标：选中的卡片";
  const risks = (route.risks || []).map((k) => RISK_LABELS[k]).filter(Boolean);
  const clarify = route.clarify || [];
  return `<div class="ask-preview">
      <span class="ask-route"><b>${esc(route.role_name || "")}</b><i>·</i>${esc(INTENT_LABELS[route.intent] || actionLabel(route))}</span>
      <span class="ask-target">${esc(tgt)}</span>
      ${risks.map((x) => `<span class="ask-risk">${esc(x)}</span>`).join("")}
    </div>
    ${clarify.length ? `<div class="ask-clarify"><span>这句有点含糊，先确认一下：</span>
      ${clarify.map((c) => `<button class="btn" data-ask-clarify="${esc(c.action)}">${esc(INTENT_LABELS[c.intent] || actionLabel(c))}</button>`).join("")}
      <button class="btn ghost" data-ask-clarify="keep">按识别结果继续</button>
    </div>` : ""}`;
}

function renderAsk() {
  const root = $("#ask-root");
  if (!root) return;
  const project = currentProject();
  const manual = manualRole();
  const route = S.askClarify ? null : S.askRoute;
  const sel = selectionOf();
  const roleControl = S.page === "collab"
    ? `<label class="ask-role">专业<select class="select" id="ask-role" ${S.askBusy ? "disabled" : ""}>
        <option value="auto">自动匹配（默认）</option>
        ${S.roles.map((r) => `<option value="${esc(r.id)}" ${r.id === S.chatRoleId ? "selected" : ""}>${esc(r.name)}</option>`).join("")}
      </select></label>`
    : `<span class="ask-mode ${manual ? "manual" : ""}">${manual ? `<span>手动指定：</span>${esc(manual.name)}` : "自动匹配专业与动作"}</span>`;
  root.innerHTML = tx(`<section class="ask-dock" aria-label="统一 AI 输入">
    ${selBarHtml(sel)}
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
      ${sel ? `<span class="ask-sel-hint">${sel.reference_count ? `发送时带入 ${sel.reference_count} 条参考（仅当次）` : "发送时自动带上选中对象"}</span>` : ""}
    </div>
    ${previewHtml(route || (S.askClarify || {}).route)}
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
  const sel = selectionOf();
  const refCards = sel && sel.kind === "card"
    ? (sel.ids || []).map((id) => (S.board || []).find((c) => c.id === id))
      .filter((c) => c && c.type === "reference" && ["knowledge", "template", "skill"].includes(c.ref_kind))
    : [];
  const firstRef = refCards[0];
  const n = (S.board || []).length;
  const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards`, {
    method: "POST",
    body: {
      text, role_id: route.role,
      x: firstRef ? Number(firstRef.x || 0) + 360 : 120 + (n % 4) * 28,
      y: firstRef ? Number(firstRef.y || 0) : 120 + (n % 4) * 24,
      ref_rel: ref.rel || "", ref_title: ref.title || "",
      reference_ids: refCards.map((c) => c.id),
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

// 命令条按钮给的是“意图”，路由接口要的是“动作”：两种写法都接住
function actionOf(hint) {
  if (!hint) return "";
  return INTENT_ACTION[hint] || (ACTION_LABELS[hint] ? hint : "");
}

// “改这张”没写要求时：并排复制出一版候选草稿，直接改右边，不覆盖原件
let candBusy = false;

async function makeCandidate(cardId) {
  if (!S.currentId || candBusy) return;
  candBusy = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cardId)}/candidates`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    const cid = (data.card || {}).id;
    if (cid) { S.boardCtx = cid; S.boardEditing[cid] = true; }
    renderCollab();
    window.dispatchEvent(new CustomEvent("kbitai:selchange"));
    toast("已并排生成候选版本：直接改右侧这张，改完点“采纳这一版”", "ok");
  } catch (e) {
    toast(e.message, "bad");
  } finally {
    candBusy = false;
  }
}

async function sendAsk(actionHint) {
  const text = (S.askDraft || "").trim();
  if (S.askBusy) return;
  if (!text) return toast("请先写下问题或修改要求", "bad");
  if (!S.currentId) return toast("请先选择项目", "bad");
  const forced = actionOf(actionHint);
  S.askBusy = true;
  S.askRoute = null;
  S.askClarify = null;
  renderAsk();
  try {
    const detail = await api(`/api/projects/${encodeURIComponent(S.currentId)}`);
    S.project = detail.project;
    S.task = detail.project.active_task || null;
    const pending = !!(S.task && S.task.status === "awaiting_confirmation");
    const sel = selectionOf();
    const data = await api("/api/route", { method: "POST", body: { text, pending, selection: sel, action: forced } });
    const route = Object.assign({}, data.route);
    const manual = manualRole();
    if (manual && ["chat", "opinion"].includes(route.action)) {
      route.role = manual.id;
      route.role_name = manual.name;
      route.manual = true;
    }
    // 低置信：先给两个意图候选，不擅自执行（高成本动作尤其如此）
    if ((route.clarify || []).length) {
      S.askClarify = { text, route };
      toast("这句有点含糊，先点一下您要做什么", "");
      return;
    }
    S.askRoute = route;
    renderAsk();
    if (route.action === "chat") await runChat(route, text);
    else if (route.action === "opinion") await runOpinion(route, text);
    else if (route.action === "image") await runImage(text);
    else if (route.action === "confirm") await runConfirm(route, text);
    S.askDraft = "";
    if (!sel) S.boardRef = null;
  } catch (e) {
    toast(e.message, "bad");
  } finally {
    S.askBusy = false;
    renderAsk();
  }
}

// 澄清按钮：按用户点的意图重发同一句话（keep = 按原识别结果继续）
async function runClarify(action) {
  const c = S.askClarify;
  if (!c || S.askBusy) return;
  const hint = action === "keep" ? c.route.action : action;
  S.askDraft = c.text;
  S.askClarify = null;
  renderAsk();
  await sendAsk(hint);
}

let askEventsBound = false;

function focusAsk() {
  const input = $("#ask-input");
  if (!input) return;
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  input.scrollIntoView({ block: "center", behavior: "smooth" });
}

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
      sendAsk(S.askIntent);
    }
  });
  document.addEventListener("click", (e) => {
    const ib = e.target.closest ? e.target.closest("[data-ask-intent]") : null;
    if (ib) {
      const intent = ib.dataset.askIntent;
      const sel = selectionOf();
      const has = (S.askDraft || "").trim();
      // 改这张：没写要求时并排出一版候选草稿；写了要求就按“调整”发出去
      if (intent === "adjust" && !has && sel && sel.kind === "card" && sel.id && sel.type !== "candidate") {
        makeCandidate(sel.id);
        return;
      }
      // 和它比较：只读面板，不动任何卡片
      if (intent === "compare") {
        const ids = (S.boardPick || []).slice();
        if (!ids.length && S.boardCtx) ids.push(S.boardCtx);
        if (ids.length < 2) return toast("请先框选两张以上卡片再比较", "bad");
        openCompare(ids);
        return;
      }
      S.askIntent = S.askIntent === intent ? "" : intent;
      renderAsk();
      if (has) sendAsk(S.askIntent);
      else focusAsk();
      return;
    }
    if (e.target.closest("[data-ask-clear]")) {
      S.boardCtx = "";
      S.boardPick = [];
      S.askIntent = "";
      S.askRoute = null;
      S.askClarify = null;
      window.dispatchEvent(new CustomEvent("kbitai:selclear"));
      renderAsk();
      return;
    }
    const cb = e.target.closest("[data-ask-clarify]");
    if (cb) { runClarify(cb.dataset.askClarify); return; }
    if (e.target.closest("#ask-send")) sendAsk(S.askIntent);
  });
  // 画布上选中/取消选中卡片或步骤节点后，命令条跟着换上下文
  window.addEventListener("kbitai:selchange", () => {
    S.askIntent = "";
    S.askRoute = null;
    S.askClarify = null;
    renderAsk();
  });
  window.addEventListener("kbitai:lang", renderAsk);
  window.addEventListener("kbitai:rolemode", renderAsk);
  window.addEventListener("kbitai:pagechange", renderAsk);
  window.addEventListener("kbitai:projectchange", () => {
    S.askDraft = "";
    S.askRoute = null;
    S.askClarify = null;
    S.askIntent = "";
    renderAsk();
  });
  window.addEventListener("kbitai:askdraft", () => {
    renderAsk();
    focusAsk();
  });
  renderAsk();
}

export { mountAsk, renderAsk, sendAsk };
