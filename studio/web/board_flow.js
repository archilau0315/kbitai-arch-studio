// 画布流程节点带 + 右侧统一检查器：把工作台步骤与已出成果投影成只读节点。
// 只读投影：这一层只展示现状与跳转入口，不写项目文件（写操作都在原有卡片和工作台）。

import { $, $$, S, api, esc, toast } from "./core.js";
import { schedulePoll } from "./data.js";
import { t } from "./i18n.js";
import { askRerun } from "./rerun_impact.js";

const STEP_TONE = { confirmed: "ok", pending: "wait", done: "wait", rejected: "bad", failed: "bad", cancelled: "idle", not_started: "idle" };

// 该步最近一次运行的执行对账（工作台写入，画布只读）
function runOf(stepId) {
  return (S.stepRuns || {})[stepId] || null;
}

function runBadge(n) {
  const run = runOf(n.ref);
  if (!run || !run.started_at) return "";
  const req = run.requirement_count || 0;
  const chg = (run.added || 0) + (run.updated || 0);
  return `<i class="bf-run">${req}/${chg}</i>`;
}

// ---------- 依赖连线（类型化端口） ----------
function linkData() {
  const d = S.boardLinks || {};
  return { nodes: d.nodes || [], links: d.links || [], types: d.types || {} };
}

function portsOf(nodeId) {
  return (linkData().nodes.find((n) => n.id === nodeId) || {}).ports || null;
}

function upstreamOf(nodeId) {
  return linkData().links.filter((l) => l.to === nodeId);
}

function extraBadge(n) {
  const extra = (linkData().nodes.find((x) => x.id === n.id) || {}).extra || 0;
  return extra ? `<i class="bf-dep" title="您额外加的依赖">＋${extra}</i>` : "";
}

// 从这一步沿连线往下能走到哪些步骤（含自己），按流程顺序排；与后端 board_links.downstream 同一套图
function downstreamOf(ref) {
  const { links, nodes } = linkData();
  const seen = new Set([ref]);
  const queue = ["step:" + ref];
  while (queue.length) {
    const cur = queue.shift();
    links.filter((l) => l.from === cur).forEach((l) => {
      const sid = String(l.to).slice(5);
      if (!seen.has(sid)) { seen.add(sid); queue.push(l.to); }
    });
  }
  return nodes.filter((n) => seen.has(n.ref)).sort((a, b) => (a.order || 0) - (b.order || 0));
}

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
  const stale = (S.stepStale || {})[n.ref];
  const tone = (STEP_TONE[n.status] || "idle") + (stale ? " stale" : "");
  const sel = S.boardSel === n.id ? " sel" : "";
  return `<button class="bflow-node stp ${tone}${sel}" data-bf-node="${esc(n.id)}" title="${esc(n.status_label || n.title)}">
    ${runBadge(n)}${extraBadge(n)}${stale ? `<i class="bf-stale">待更新</i>` : ""}<b class="bf-ord">${ord}</b><span class="bf-nm">${esc(n.title)}</span>${n.has_output ? `<i class="bf-out"></i>` : ""}
  </button>`;
}

// 上游有更新时只提示、不覆盖：旧成果仍在，由用户决定要不要往下跑
function staleHtml(n) {
  const s = (S.stepStale || {})[n.ref];
  if (!s) return "";
  const tpl = t("上游 {names} 在这之后又有新版本。旧成果保留、不会被覆盖；要跟上就点下方「从这一步往下跑」。");
  const msg = tpl.replace("{names}", (s.reasons || []).map(t).join("、"));
  return `<div class="binsp-stale"><b>${esc(t("待更新"))}</b><p>${esc(msg)}</p></div>`;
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

function runHtml(n) {
  const run = runOf(n.ref);
  if (!run || !run.started_at) {
    return `<div class="binsp-sec"><div class="binsp-h">运行对账</div><p class="hint">这一步还没跑过；跑到它之后，这里会显示本次带上几条画布要求、产出变了什么。</p></div>`;
  }
  const req = run.requirement_count || 0;
  const changed = run.changed || [];
  const summary = run.status === "running" ? "正在执行，产出待核对" : changed.length ? `产出变化 ${changed.length} 个文件` : "产出未见变化";
  const reqLines = (run.requirements || []).slice(0, 3).map((r) => `<div>· ${esc(r.text)}</div>`).join("");
  const fileLines = changed.slice(0, 5).map((c) => `<div>· ${esc(c.path)}<em>${c.kind === "added" ? "新增" : "更新"}</em></div>`).join("");
  return `<div class="binsp-sec"><div class="binsp-h">运行对账</div>
      ${kv("本次要求", `共 ${req} 条`)}
      ${kv("产出变化", esc(summary))}
      ${run.started_at ? kv("最近一次运行", esc(run.started_at)) : ""}
      ${reqLines ? `<div class="binsp-run">${reqLines}</div>` : ""}
      ${fileLines ? `<div class="binsp-run">${fileLines}</div>` : ""}
      <div class="btn-row"><button class="btn" data-bf-canvas="${esc(n.ref)}">把本次变化放到画布</button></div>
    </div>`;
}

function portsHtml(n) {
  const p = portsOf(n.id);
  if (!p) return "";
  const ins = (p.in || []).map((t) => esc(t.label)).join("、") || "（不接受上游成果）";
  return `<div class="binsp-sec"><div class="binsp-h">接口（端口）</div>
      ${kv("可以接", ins)}
      ${kv("产出", p.out ? esc(p.out.label) : "没有成果往下传")}
    </div>`;
}

function depsHtml(n) {
  const ups = upstreamOf(n.id);
  const all = linkData().nodes;
  const titleOf = (id) => (all.find((x) => x.id === id) || {}).title || id;
  const rows = ups.map((l) => `<div class="binsp-link">
      <span>${esc(titleOf(l.from))}</span><em>${esc(l.type_label || "")}</em>
      ${l.fixed ? `<b class="chip gray">流程自带</b>` : `<button class="btn ghost" data-bf-unlink="${esc(l.id)}">断开</button>`}
    </div>`).join("");
  const taken = new Set(ups.map((l) => l.from));
  const opts = all.filter((x) => x.id !== n.id && !taken.has(x.id))
    .map((x) => `<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("");
  const add = opts ? `<div class="binsp-add">
      <select class="select" aria-label="选择要依赖的步骤">${opts}</select>
      <button class="btn" data-bf-link-add="${esc(n.id)}">加一条依赖</button></div>` : "";
  return `<div class="binsp-sec"><div class="binsp-h">上游依赖（${ups.length}）</div>
      ${rows ? `<div class="binsp-links">${rows}</div>` : `<p class="hint">还没有上游。</p>`}
      ${add}
      <p class="hint">只接类型对得上的成果；会让流程绕回去的连接会被直接挡下。</p>
    </div>`;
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
    ${portsHtml(n)}
    ${depsHtml(n)}
    ${staleHtml(n)}
    ${runHtml(n)}
    ${filesHtml(n)}
    ${cardsHtml(rel)}
    <div class="binsp-sec"><div class="btn-row">
      <a class="btn primary" href="#workbench">去工作台处理这一步</a>
      <button class="btn" data-bf-rerun="${esc(n.ref)}">重跑这一步</button>
      <button class="btn" data-bf-downstream="${esc(n.ref)}">从这一步往下跑</button>
      ${rel.length ? `<button class="btn" data-bf-card="${esc(rel[0].id)}">定位相关意见</button>` : ""}
    </div>
    <p class="hint">从这一步往下跑共 ${downstreamOf(n.ref).length} 步，确认点照常停下。</p></div>`;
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
  // 检查器里直接重跑这一步（带上画布意见；接口会拒绝“任务在跑 / 等确认”的情况）
  $$("[data-bf-rerun]").forEach((b) => b.addEventListener("click", () => askRerun(b.dataset.bfRerun, async () => {
    const sid = b.dataset.bfRerun;
    b.disabled = true;
    b.textContent = "正在重跑…";
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId || "")}/steps/${encodeURIComponent(sid)}/rerun`, { method: "POST", body: {} });
      S.task = data.task;
      toast("已重跑这一步：画布意见会带上，跑完会停下来等你确认", "ok");
      repaint();
      schedulePoll();
    } catch (e) {
      toast(e.message, "bad");
      repaint();
    }
  })));
  // 把这次运行的对账摘要贴成一张记录卡（用户点一下才生成）
  $$("[data-bf-canvas]").forEach((b) => b.addEventListener("click", async () => {
    const sid = b.dataset.bfCanvas;
    b.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId || "")}/steps/${encodeURIComponent(sid)}/to-canvas`, { method: "POST", body: {} });
      if (data.card) S.board = [...(S.board || []), data.card];
      toast("已把这次变化放到画布上", "ok");
      repaint();
      if (data.card) setTimeout(() => focusCard(data.card.id), 80);
    } catch (e) {
      toast(e.message, "bad");
      repaint();
    }
  }));
  // 加一条依赖：先交给后端校验类型与环，不合法就把原因原话提示出来
  $$("[data-bf-link-add]").forEach((b) => b.addEventListener("click", async () => {
    const sel = b.parentElement.querySelector("select");
    if (!sel || !sel.value) return;
    b.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId || "")}/links`,
        { method: "POST", body: { from: sel.value, to: b.dataset.bfLinkAdd } });
      S.boardLinks = { nodes: data.nodes || [], links: data.links || [], types: data.types || {} };
      toast("已加上这条依赖", "ok");
      repaint();
    } catch (e) {
      toast(e.message, "bad");
      repaint();
    }
  }));
  // 断开自己加的依赖（流程自带的会被后端拒绝）
  $$("[data-bf-unlink]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId || "")}/links/${encodeURIComponent(b.dataset.bfUnlink)}`,
        { method: "DELETE" });
      S.boardLinks = { nodes: data.nodes || [], links: data.links || [], types: data.types || {} };
      toast("已断开这条依赖", "ok");
      repaint();
    } catch (e) {
      toast(e.message, "bad");
      repaint();
    }
  }));
  // 下游范围执行：先让用户看清会跑哪几步，再交给后端按依赖图执行
  $$("[data-bf-downstream]").forEach((b) => b.addEventListener("click", async () => {
    const scope = downstreamOf(b.dataset.bfDownstream);
    if (!scope.length) return;
    const names = scope.map((n) => n.title);
    const tpl = t("将从「{first}」往下跑 {n} 步：{names}。\n每到一个确认点会停下来等您确认。要开始吗？");
    const msg = tpl.replace("{first}", t(names[0]))
      .replace("{n}", String(names.length))
      .replace("{names}", names.map(t).join(" → "));
    if (!window.confirm(msg)) return;
    b.disabled = true;
    b.textContent = "正在往下跑…";
    try {
      await api(`/api/projects/${encodeURIComponent(S.currentId || "")}/steps/${encodeURIComponent(b.dataset.bfDownstream)}/downstream`,
        { method: "POST", body: {} });
      toast("已开始往下跑，确认点会停下来等您", "ok");
      schedulePoll();
    } catch (e) {
      toast(e.message, "bad");
    }
    repaint();
  }));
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

export { bindFlow, boardFlowHtml, boardInspHtml, focusCard };
