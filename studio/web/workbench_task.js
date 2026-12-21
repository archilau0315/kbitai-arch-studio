// 工作台“执行与确认”面板：只放状态、停止与折叠的运行日志；确认动作已移到步骤卡里。

import { S, TASK_STATUS, esc } from "./core.js";
import { tx } from "./i18n.js";

function stepName(project, sid) {
  const s = ((project || {}).steps || []).find((x) => x.id === sid);
  return s ? s.name : sid;
}

function renderTaskPanel(project) {
  const task = S.task;
  if (!task) return "";
  const meta = TASK_STATUS[task.status] || [task.status, "gray"];
  const events = (task.events || []).slice(-140);
  const logText = events.map((e) => `[${e.t}] ${e.text}`).join("\n");
  const live = ["queued", "running"].includes(task.status);
  let body = "";
  if (task.status === "awaiting_confirmation") {
    body = `<div class="hint" style="margin-top:8px;color:#8a531b">确认 / 否决按钮就在上面那一步的卡片里；这里可以看日志、或直接停止任务。</div>
      <div class="btn-row" style="margin-top:8px"><button class="btn danger" id="btn-cancel-task">停止任务</button></div>`;
  } else if (live) {
    body = `<div class="btn-row" style="margin-top:11px">
      <span class="hint">AI 正在按步骤执行，请稍候；结果仍为“AI 建议（待确认）”。</span>
      <button class="btn danger" id="btn-cancel-task" style="margin-left:auto">停止任务</button>
    </div>`;
  } else if (task.status === "rejected") {
    body = `<div class="hint" style="margin-top:10px;color:#8c2b22">任务已被否决${task.error ? "：" + esc(task.error) : ""}。您可以调整要求后重新开始。</div>`;
  } else if (task.status === "failed") {
    body = `<div class="hint" style="margin-top:10px;color:#8c2b22">执行失败：${esc(task.error || "请查看日志")}</div>`;
  }
  return tx(`<div class="card" style="margin-top:16px" id="task-card">
    <div class="card-head">
      <div>
        <h3 class="card-title">执行与确认</h3>
        <p class="card-desc">交互闭环：您提要求 → AI 执行并反馈 → 您确认 / 修改 / 否决；AI 不会替您拍板。</p>
      </div>
      <span class="dot ${task.status}" title="${esc(meta[0])}"></span>
    </div>
    <div class="task-box">
      <div class="task-line">
        <span class="dot ${task.status}"></span>
        <span class="task-status">${esc(meta[0])}</span>
        ${task.current_step ? `<span class="chip gray">当前：${esc(stepName(project, task.current_step))}</span>` : ""}
        <span class="chip amber" style="margin-left:auto">AI 建议（待确认）</span>
      </div>
      ${body}
      ${logText ? `<details class="task-log-wrap" id="task-log-wrap"${live ? " open" : ""}>
        <summary>运行日志（${events.length} 行）</summary>
        <pre class="task-log" id="task-log">${esc(logText)}</pre>
      </details>` : ""}
    </div>
  </div>`);
}

function scrollLog() {
  const log = document.getElementById("task-log");
  if (log) log.scrollTop = log.scrollHeight;
}

export { renderTaskPanel, scrollLog, stepName };
