// 步骤内的“内联确认”块：确认 / 否决就在这一步里完成，不用再滚到别处。

import { esc } from "./core.js";

function labelClassFor(status) {
  const map = {
    pending: "lb-pending", awaiting: "lb-awaiting", done: "lb-done", running: "lb-running",
    confirmed: "lb-confirmed", not_started: "lb-not_started", rejected: "lb-rejected",
    failed: "lb-failed", cancelled: "lb-cancelled",
  };
  return map[status] || "lb-not_started";
}

function renderInlineConfirm(notes, prefill) {
  return `<div class="step-confirm">
    <div class="step-confirm-head">
      <b>等待您确认：这一步的建议</b>
      <span class="step-label lb-pending">AI 建议（待确认）</span>
    </div>
    <p class="step-confirm-hint">${notes.length
      ? `确认后才会进入下一步；已把画布上的 ${notes.length} 条意见预填到下面，可改后再确认。`
      : "确认后才会进入下一步；有问题可直接写在下面再确认，或用“否决并停止”终止任务。"}</p>
    <textarea class="textarea" id="confirm-comment" placeholder="可以写您的意见（例如：指标没问题，但希望更强调滨水公共空间）— 确认或否决时都会记录">${esc(prefill)}</textarea>
    <div class="btn-row">
      <button class="btn primary" id="btn-confirm-step">确认并继续</button>
      <button class="btn danger" id="btn-reject-step">否决并停止</button>
    </div>
  </div>`;
}

export { labelClassFor, renderInlineConfirm };
