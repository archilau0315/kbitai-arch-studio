// 待我确认收件箱：顶栏铃铛 + 抽屉，聚合工作台待确认、画布未解决意见与三类 AI 草稿。

import { $, $$, S, api, esc } from "./core.js";
import { t, tx } from "./i18n.js";

let goto = () => {};
let keyBound = false;

function setInboxGoto(fn) { goto = fn; }

// 供命令面板等外部入口复用同一套跳转逻辑。
function gotoInbox(item) { return goto(item || {}); }

async function loadInbox() {
  try {
    const data = await api("/api/inbox");
    S.inbox = {
      confirms: data.confirms || [],
      opinions: data.opinions || [],
      replies: data.replies || [],
      finals: data.finals || [],
      drafts: data.drafts || {},
      total: data.total || 0,
    };
  } catch (e) {
    S.inbox = { confirms: [], opinions: [], replies: [], finals: [], drafts: {}, total: 0 };
  }
  renderInboxBadge();
  if (S.inboxOpen) renderInboxDrawer();
  return S.inbox;
}

function renderInboxBadge() {
  const badge = $("#inbox-count");
  const btn = $("#btn-inbox");
  const n = (S.inbox && S.inbox.total) || 0;
  if (badge) {
    badge.textContent = n > 99 ? "99+" : String(n);
    badge.style.display = n ? "inline-flex" : "none";
  }
  if (btn) btn.classList.toggle("has-items", !!n);
}

function closeInbox() {
  S.inboxOpen = false;
  const box = $("#inbox-drawer");
  if (box) box.remove();
}

function openInbox() {
  S.inboxOpen = true;
  renderInboxDrawer();
}

function groupHtml(title, rows, emptyText) {
  return `<div class="inbox-group">
    <div class="inbox-group-title">${esc(title)}</div>
    ${rows || `<div class="inbox-empty">${esc(emptyText)}</div>`}
  </div>`;
}

function itemHtml(kind, pid, label, sub, stepId, cardId) {
  return `<button class="inbox-item" data-inbox-goto="${esc(kind)}" data-pid="${esc(pid || "")}" data-step="${esc(stepId || "")}" data-card="${esc(cardId || "")}">
    <span class="inbox-item-label">${esc(label)}</span>
    <span class="inbox-item-sub">${esc(sub)}</span>
    <span class="inbox-item-arrow">→</span>
  </button>`;
}

function renderInboxDrawer() {
  const box = (() => {
    let el = $("#inbox-drawer");
    if (!el) {
      el = document.createElement("div");
      el.id = "inbox-drawer";
      el.className = "inbox-mask";
      document.body.appendChild(el);
    }
    return el;
  })();
  const data = S.inbox || { confirms: [], opinions: [], replies: [], finals: [], drafts: {} };
  const confirms = data.confirms || [];
  const opinions = data.opinions || [];
  const replies = data.replies || [];
  const finals = data.finals || [];
  const drafts = data.drafts || {};
  const confirmRows = confirms.map((c) => itemHtml("confirm", c.project_id, `${c.project_name} · ${t(c.step_name || "等待确认")}`, "工作台等你确认这一步", c.step_id)).join("");
  const replyRows = replies.map((r) => itemHtml("reply", r.project_id, `${r.project_name} · ${r.count} 条`, "画布上 AI 已回复，等您确认", "", r.card)).join("");
  const opinionRows = opinions.map((o) => itemHtml("opinion", o.project_id, `${o.project_name} · ${o.count} 条`, "画布上还没标为已解决", "", o.card)).join("");
  const finalRows = finals.map((f) => itemHtml("final", f.project_id, f.project_name, "全部步骤已跑完，等您确认成果")).join("");
  const draftRows = [
    drafts.kb ? itemHtml("kb", "", `知识库草稿 ${drafts.kb} 条`, "确认后才入库") : "",
    drafts.template ? itemHtml("template", "", `模板草稿 ${drafts.template} 条`, "确认后才可复用") : "",
    drafts.skill ? itemHtml("skill", "", `技能草稿 ${drafts.skill} 条`, "确认后才启用") : "",
  ].join("");
  const replyTotal = replies.reduce((n, r) => n + (r.count || 0), 0);
  const opinionTotal = opinions.reduce((n, o) => n + (o.count || 0), 0);
  box.innerHTML = tx(`<div class="inbox-panel">
    <div class="inbox-head">
      <div>
        <h3 class="card-title">待我确认</h3>
      </div>
      <button class="btn ghost" id="inbox-close">关闭</button>
    </div>
    <div class="inbox-body">
      ${groupHtml(`工作台等待确认（${confirms.length}）`, confirmRows, "没有等你确认的步骤")}
      ${groupHtml(`画布 AI 回复待确认（${replyTotal} 条）`, replyRows, "没有等您确认的 AI 回复")}
      ${groupHtml(`画布未解决意见（${opinionTotal} 条）`, opinionRows, "没有未解决的意见")}
      ${groupHtml(`全部完成待终审（${finals.length}）`, finalRows, "没有等您终审的项目")}
      ${groupHtml("AI 草稿（确认后生效）", draftRows, "没有待确认的草稿")}
    </div>
  </div>`);
  box.onclick = (e) => { if (e.target === box) closeInbox(); };
  const btnClose = $("#inbox-close");
  if (btnClose) btnClose.addEventListener("click", closeInbox);
  $$("[data-inbox-goto]", box).forEach((btn) => btn.addEventListener("click", () => {
    goto({ kind: btn.dataset.inboxGoto, pid: btn.dataset.pid, stepId: btn.dataset.step, card: btn.dataset.card });
  }));
}

function bindInbox() {
  const btn = $("#btn-inbox");
  if (btn) {
    btn.title = t("待我确认");
    btn.addEventListener("click", () => { if (S.inboxOpen) closeInbox(); else openInbox(); });
  }
  if (keyBound) return;
  keyBound = true;
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.inboxOpen) closeInbox(); });
}

export { bindInbox, closeInbox, gotoInbox, loadInbox, openInbox, renderInboxBadge, setInboxGoto };
