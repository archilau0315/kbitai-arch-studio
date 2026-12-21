// 工作台 9 步状态卡：等待确认的那一步直接在卡片里给出“确认 / 否决”，不用再滚到任务面板。

import { S, STEP_LABEL_CLASS, esc } from "./core.js";

function labelClassFor(status) {
  return STEP_LABEL_CLASS[status] || "lb-not_started";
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

function renderSteps(project) {
  return `<div class="steps">` + project.steps.map((s) => {
    const activeCls = ["running", "awaiting_confirmation", "done", "confirmed", "rejected", "failed"].includes(s.status)
      ? (s.status === "awaiting_confirmation" ? "awaiting" : s.status) : "";
    const notes = (S.stepNotes || {})[s.id] || [];
    const awaiting = !!S.task && S.task.status === "awaiting_confirmation" && S.task.pending_step === s.id;
    const prefill = notes.map((n) => n.text).join("；");
    return `<div class="step ${activeCls}" data-step="${esc(s.id)}">
      <div class="step-top">
        <span class="step-num">${String(s.order).padStart(2, "0")}</span>
        <span class="step-label ${labelClassFor(s.status)}">${esc(s.label)}</span>
      </div>
      <div class="step-name">${esc(s.name)} ${s.gate ? '<span title="关键确认点" style="color:#c2571a">◆</span>' : ""}</div>
      <div class="step-desc">${esc(s.desc)}</div>
      ${s.comment ? `<div class="step-desc" style="color:#7a4a26">您的意见：${esc(s.comment)}</div>` : ""}
      ${notes.length ? `<div class="step-notes"><b>来自画布的意见 ${notes.length} 条</b>${notes.map((n) => `<div>· ${esc(n.text)}${n.ref_title ? `<i>（关联：${esc(n.ref_title)}）</i>` : ""}</div>`).join("")}</div>` : ""}
      ${awaiting ? renderInlineConfirm(notes, prefill) : ""}
    </div>`;
  }).join("") + `</div>`;
}

export { labelClassFor, renderSteps };
