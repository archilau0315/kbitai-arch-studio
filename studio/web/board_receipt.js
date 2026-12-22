// AI 先回执再执行：意见卡上先给出“理解什么 / 准备改什么 / 影响什么 / 不动什么”，确认后才让 AI 执行。

import { S, api, esc, toast } from "./core.js";
import { applyBoard, askBoardCard } from "./board.js";

const FIELDS = [
  ["understand", "我理解您的要求"],
  ["plan", "我准备改什么"],
  ["impact", "会影响什么"],
  ["keep", "不会动什么"],
];

// 回执块：待确认时可改文字，确认后才放行 AI 执行
function receiptHtml(c) {
  const rc = c.receipt || {};
  if (!rc.status) return "";
  const pending = rc.status === "pending";
  const rows = FIELDS.map(([key, label]) => `<div class="bcard-rc-row">
    <span class="bcard-rc-label">${esc(label)}</span>
    ${pending
      ? `<textarea class="textarea bcard-rc-input" data-bd-rc-field="${esc(key)}" maxlength="400">${esc(rc[key] || "")}</textarea>`
      : `<span class="bcard-rc-text">${esc(rc[key] || "")}</span>`}
  </div>`).join("");
  const chip = pending
    ? `<span class="chip amber">回执待确认</span>`
    : `<span class="chip green">${rc.status === "done" ? "已执行（改动见 AI 建议）" : "回执已确认"}</span>`;
  const acts = pending
    ? `<div class="bcard-actions">
        <button class="btn primary" data-bd-rc-confirm="${esc(c.id)}" ${S.boardReceipt[c.id] ? "disabled" : ""}>确认回执并执行</button>
        <button class="btn" data-bd-rc="${esc(c.id)}" ${S.boardReceipt[c.id] ? "disabled" : ""}>重新回执</button>
      </div>`
    : "";
  return `<div class="bcard-rc" data-bd-rc-box="${esc(c.id)}">
    <div class="bcard-rc-head"><span class="hint">AI 执行前回执</span>${chip}</div>
    ${rows}${acts}
  </div>`;
}

// 请 AI 出回执：只写回执，不动任何成果
async function makeReceipt(cardId, render) {
  if (!S.currentId || !cardId || S.boardReceipt[cardId]) return;
  S.boardReceipt[cardId] = true;
  render();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cardId)}/receipt`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    S.boardReceipt[cardId] = false;
    render();
    toast("AI 先给了回执：确认要改什么，才会执行", "ok");
  } catch (e) {
    S.boardReceipt[cardId] = false;
    render();
    toast(e.message, "bad");
  }
}

// 确认回执（可带用户改过的文字），确认后立即请 AI 执行
async function confirmReceipt(cardId, fields, render) {
  if (!S.currentId || !cardId || S.boardReceipt[cardId]) return;
  S.boardReceipt[cardId] = true;
  render();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cardId)}/receipt/confirm`, {
      method: "POST", body: { fields: fields || {} },
    });
    applyBoard(data);
    S.boardReceipt[cardId] = false;
    toast("回执已确认，AI 开始执行", "ok");
    await askBoardCard(cardId);
  } catch (e) {
    S.boardReceipt[cardId] = false;
    render();
    toast(e.message, "bad");
  }
}

function readFields(cardId) {
  const box = document.querySelector(`[data-bd-rc-box="${cardId}"]`);
  const out = {};
  if (!box) return out;
  box.querySelectorAll("[data-bd-rc-field]").forEach((el) => {
    out[el.dataset.bdRcField] = el.value;
  });
  return out;
}

function bindReceipt(render) {
  const view = document.getElementById("view");
  if (!view || bindReceipt.bound) return;
  bindReceipt.bound = true;
  view.addEventListener("click", (ev) => {
    const make = ev.target.closest("[data-bd-rc]");
    if (make) {
      ev.preventDefault();
      makeReceipt(make.dataset.bdRc, render);
      return;
    }
    const ok = ev.target.closest("[data-bd-rc-confirm]");
    if (ok) {
      ev.preventDefault();
      const id = ok.dataset.bdRcConfirm;
      confirmReceipt(id, readFields(id), render);
    }
  });
}

export { bindReceipt, makeReceipt, receiptHtml };
