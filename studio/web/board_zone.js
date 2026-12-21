// 画布分区背景 + 右侧「步骤进度 / 待确认事项」面板。

import { $, S, esc } from "./core.js";
import { t, tx } from "./i18n.js";

function toneOf(key) {
  if (key === "A") return "a";
  if (key === "B") return "b";
  if (key === "C") return "c";
  return "misc";
}

function renderZones() {
  const box = $("#board-zones");
  if (!box) return;
  box.innerHTML = tx((S.boardZones || []).map((z) => `<div class="bzone ${toneOf(z.key)}" style="left:${Number(z.x) || 0}px;top:${Number(z.y) || 0}px;width:${Number(z.w) || 0}px;height:${Number(z.h) || 0}px"><span class="bzone-head">${esc(t(z.title))} · ${Number(z.count) || 0} 张</span></div>`).join(""));
}

const STEP_TONE = { confirmed: "ok", pending: "wait", rejected: "bad", failed: "bad", cancelled: "idle", not_started: "idle" };

function stepsHtml(steps) {
  return steps.map((s) => `<li class="${STEP_TONE[s.status] || "idle"}">
      <span class="dot"></span><span class="nm">${esc(s.name)}</span><em>${esc(s.label)}</em>
    </li>`).join("");
}

function todoItem(id, tag, text) {
  const brief = String(text || "").replace(/\s+/g, " ").slice(0, 38);
  return `<li data-bd-jump="${esc(id)}"><b>${esc(tag)}</b><span>${esc(brief)}</span></li>`;
}

function boardSideHtml() {
  const steps = ((S.boardProject || {}).steps) || [];
  const cards = S.board || [];
  const replies = cards.filter((c) => c.type === "reply" && c.status !== "confirmed");
  const opinions = cards.filter((c) => c.type === "opinion" && c.status !== "resolved");
  const waitSteps = steps.filter((s) => s.status === "pending" || s.status === "done");
  const done = steps.filter((s) => s.has_output || s.status === "confirmed").length;
  const confirmed = steps.filter((s) => s.status === "confirmed").length;
  const pct = steps.length ? Math.round((done / steps.length) * 100) : 0;
  const total = replies.length + opinions.length + waitSteps.length;
  const items = [
    ...replies.slice(0, 3).map((c) => todoItem(c.id, "AI 建议待确认", c.text)),
    ...opinions.slice(0, 3).map((c) => todoItem(c.id, "意见卡未解决", c.text)),
  ].join("");
  return `<aside class="board-side">
    <div class="bside">
      <div class="bside-h">项目步骤进度</div>
      <div class="bside-bar"><i style="width:${pct}%"></i></div>
      <div class="bside-sub">已出成果 ${done} / ${steps.length} 步 · 已确认 ${confirmed} 步</div>
      <ul class="bside-steps">${steps.length ? stepsHtml(steps) : `<li class="idle"><span class="dot"></span><span class="nm">暂无步骤</span></li>`}</ul>
    </div>
    <div class="bside">
      <div class="bside-h">待确认事项 <span class="chip ${total ? "amber" : "green"}">${total}</span></div>
      ${waitSteps.length ? `<div class="bside-sub">工作台有 ${waitSteps.length} 个步骤等您确认 <a class="bside-link" href="#workbench">去处理</a></div>` : ""}
      <ul class="bside-todos">${items || `<li class="hint">暂无待确认的 AI 建议或意见卡。</li>`}</ul>
    </div>
    <div class="bside">
      <div class="bside-h">使用顺序</div>
      <p class="hint">看成果 → 提意见 → 请 AI 回应 → 确认采用 → 继续下一步。点待确认条目可定位到对应卡片。</p>
    </div>
  </aside>`;
}

export { boardSideHtml, renderZones };
