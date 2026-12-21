// 画布流程节点带 + 右侧统一检查器：把工作台步骤与已出成果投影成只读节点。
// 只读投影：这一层只展示现状与跳转入口，不写项目文件（写操作都在原有卡片和工作台）。

import { $, $$, S, esc } from "./core.js";

const STEP_TONE = { confirmed: "ok", pending: "wait", done: "wait", rejected: "bad", failed: "bad", cancelled: "idle", not_started: "idle" };

function nodes() {
  return ((S.boardFlow || {}).nodes) || [];
}

function nodeById(id) {
  return nodes().find((n) => n.id === id) || null;
}

function stepNodes() {
  return nodes().filter((n) => n.kind === "step").sort((a, b) => (a.order || 0) - (b.order || 0));
}

function outputNodes() {
  return nodes().filter((n) => n.kind === "output");
}

// 挂在某一步上的画布意见卡（已交办的那张）
function cardsOfStep(stepId) {
  return (S.board || []).filter((c) => c.type === "opinion" && c.dispatch_step === stepId);
}

function stepChip(n) {
  const ord = String(n.order || 0).padStart(2, "0");
  const tone = STEP_TONE[n.status] || "idle";
  const sel = S.boardSel === n.id ? " sel" : "";
  return `<button class="bflow-node stp ${tone}${sel}" data-bf-node="${esc(n.id)}" title="${esc(n.status_label || n.title)}">
    <b class="bf-ord">${ord}</b><span class="bf-nm">${esc(n.title)}</span>${n.has_output ? `<i class="bf-out"></i>` : ""}
  </button>`;
}

function outChip(n) {
  const sel = S.boardSel === n.id ? " sel" : "";
  return `<button class="bflow-node outp ${esc(n.file_kind || "file")}${sel}" data-bf-node="${esc(n.id)}" title="${esc(n.title)}">${esc(n.title)}</button>`;
}

function boardFlowHtml() {
  const steps = stepNodes();
  if (!steps.length) return "";
  const outs = outputNodes();
  const done = steps.filter((s) => s.status === "confirmed").length;
  const open = S.boardFlowOpen ? "" : " mini";
  return `<div class="bflow${open}" id="board-flow">
    <button class="bflow-tab" id="btn-bflow-toggle" title="${S.boardFlowOpen ? "收起流程节点" : "展开流程节点"}">
      <span>流程</span><em>${done}/${steps.length}</em>
    </button>
    <div class="bflow-body">
      <div class="bflow-row">
        <span class="bflow-lab">步骤</span>
        <div class="bflow-nodes">${steps.map(stepChip).join("")}</div>
      </div>
      ${outs.length ? `<div class="bflow-row">
        <span class="bflow-lab">成果</span>
        <div class="bflow-nodes">${outs.map(outChip).join("")}</div>
      </div>` : ""}
      <div class="bflow-note">只读投影：点节点看来源、状态与关联文件，不改动项目文件。</div>
    </div>
  </div>`;
}

function filesHtml(n) {
  if (!n.files || !n.files.length) return "";
  const pid = encodeURIComponent(S.currentId || "");
  return `<div class="binsp-sec"><div class="binsp-h">这一步产出的文件</div>
    <div class="binsp-files">${n.files.map((f) => `<a class="binsp-file" href="/files/${pid}/${f.rel.split("/").map(encodeURIComponent).join("/")}" target="_blank" rel="noopener">
      <span>${esc(f.name)}</span><em>${esc(f.kb)} KB</em></a>`).join("")}</div></div>`;
}

function cardsHtml(list) {
  if (!list.length) return "";
  return `<div class="binsp-sec"><div class="binsp-h">挂在画布上的意见（${list.length}）</div>
    <div class="btn-row">${list.map((c) => `<button class="btn" data-bf-card="${esc(c.id)}">定位：${esc(String(c.text || "").slice(0, 14))}…</button>`).join("")}</div></div>`;
}

function kv(k, v) {
  return v ? `<div class="binsp-kv"><span>${esc(k)}</span><b>${v}</b></div>` : "";
}

function stepInsp(n) {
  const rel = cardsOfStep(n.ref);
  const origin = n.gate ? `第 ${n.order} 步 · 关键确认节点` : `第 ${n.order} 步`;
  const tone = STEP_TONE[n.status] === "ok" ? "green" : STEP_TONE[n.status] === "bad" ? "red" : STEP_TONE[n.status] === "wait" ? "amber" : "gray";
  return `<div class="binsp-sec">
      ${kv("类型", "工作台步骤（只读投影）")}
      ${kv("来源", esc(origin))}
      ${kv("状态", `<span class="chip ${tone}">${esc(n.status_label)}</span>`)}
      ${kv("产出", n.has_output ? "已出成果" : "还没有成果")}
      ${n.at ? kv("确认时间", esc(n.at)) : ""}
      ${n.comment ? kv("确认备注", esc(n.comment)) : ""}
    </div>
    ${n.desc ? `<div class="binsp-sec"><div class="binsp-h">这一步做什么</div><p class="hint">${esc(n.desc)}</p></div>` : ""}
    ${filesHtml(n)}
    ${cardsHtml(rel)}
    <div class="binsp-sec"><div class="btn-row">
      <a class="btn primary" href="#workbench">去工作台处理这一步</a>
      ${rel.length ? `<button class="btn" data-bf-card="${esc(rel[0].id)}">定位相关意见</button>` : ""}
    </div></div>`;
}

function outputInsp(n) {
  const pid = encodeURIComponent(S.currentId || "");
  const src = n.step ? nodeById(`step:${n.step}`) : null;
  return `<div class="binsp-sec">
      ${kv("类型", "项目成果（只读投影）")}
      ${kv("来源", src ? esc(src.title) : "项目交付物")}
      ${kv("格式", esc(n.file_kind || ""))}
      ${kv("状态", n.overridden ? "含您的手工版本" : n.editable ? "可手工覆盖" : "由流程生成")}
    </div>
    <div class="binsp-sec"><div class="btn-row">
      <a class="btn primary" href="${esc(n.url || `/files/${pid}/`)}" target="_blank" rel="noopener">打开成果</a>
      ${src ? `<button class="btn" data-bf-node="${esc(src.id)}">看来源步骤</button>` : ""}
      <a class="btn" href="#workbench">去工作台</a>
    </div></div>`;
}

function boardInspHtml() {
  const n = nodeById(S.boardSel);
  if (!n) return "";
  const isStep = n.kind === "step";
  return `<aside class="binsp" id="board-insp" aria-label="节点详情">
    <div class="binsp-head">
      <span class="chip ${isStep ? "blue" : "green"}">${isStep ? "步骤节点" : "成果节点"}</span>
      <b>${esc(n.title)}</b>
      <button class="btn ghost" id="btn-binsp-close">关闭</button>
    </div>
    <div class="binsp-body">${isStep ? stepInsp(n) : outputInsp(n)}</div>
  </aside>`;
}

// 把画布视图挪到某张卡片上并闪一下（与左侧待确认条目的定位行为一致）
function focusCard(id) {
  const stage = $("#board-stage");
  const el = document.querySelector(`[data-bd-card="${id}"]`);
  if (!stage || !el) return;
  const cx = (parseFloat(el.style.left) || 0) + el.offsetWidth / 2;
  const cy = (parseFloat(el.style.top) || 0) + 70;
  S.boardView.tx = Math.round(stage.clientWidth / 2 - cx * S.boardView.z);
  S.boardView.ty = Math.round(stage.clientHeight / 2 - cy * S.boardView.z);
  const world = $("#board-world");
  if (world) world.style.transform = `translate(${S.boardView.tx}px, ${S.boardView.ty}px) scale(${S.boardView.z})`;
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1200);
}

// 窄屏时检查器改成贴在视口底部、浮在固定输入条上方：把输入条实测高度写进 --ask-h
function fitInspector() {
  if (!window.matchMedia("(max-width: 720px)").matches) return;
  const bar = $("#ask-root");
  const h = bar ? Math.round(bar.getBoundingClientRect().height) : 0;
  document.documentElement.style.setProperty("--ask-h", `${Math.max(12, h + 10)}px`);
}

function bindFlow(onChange) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const pingSel = () => window.dispatchEvent(new CustomEvent("kbitai:selchange"));
  const flow = $("#board-flow");
  if (!flow) return;
  // 节点带和检查器在画布上，但自己的点击/拖动不能带动整块画布平移
  ["#board-flow", "#board-insp"].forEach((sel) => {
    const el = $(sel);
    if (el) el.addEventListener("pointerdown", (ev) => ev.stopPropagation());
  });
  const toggle = $("#btn-bflow-toggle");
  if (toggle) toggle.addEventListener("click", () => { S.boardFlowOpen = !S.boardFlowOpen; repaint(); });
  const close = $("#btn-binsp-close");
  if (close) close.addEventListener("click", () => { S.boardSel = ""; repaint(); pingSel(); });
  $$("[data-bf-node]").forEach((b) => b.addEventListener("click", () => {
    S.boardSel = b.dataset.bfNode || "";
    repaint();
    pingSel();
  }));
  $$("[data-bf-card]").forEach((b) => b.addEventListener("click", () => focusCard(b.dataset.bfCard)));
  // 左侧“看节点”：直接选中第一个等您确认的步骤节点
  $$("[data-bf-first]").forEach((b) => b.addEventListener("click", () => {
    const first = stepNodes().find((n) => n.status === "pending" || n.status === "done") || stepNodes()[0];
    if (!first) return;
    S.boardFlowOpen = true;
    S.boardSel = first.id;
    repaint();
    pingSel();
  }));
  fitInspector();
}

export { bindFlow, boardFlowHtml, boardInspHtml };
