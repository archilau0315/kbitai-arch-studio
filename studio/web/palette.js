// 命令面板：Ctrl/Cmd+K 输入关键词直达页面、项目与常用动作（键盘优先，零依赖）。

import { $, PAGE_META, S, esc, toast } from "./core.js";
import { loadProjects, selectProject } from "./data.js";
import { getLang, setLang, t, tx } from "./i18n.js";
import { gotoInbox, loadInbox, openInbox } from "./inbox.js";
import { showPage } from "./nav.js";
import { resetOnboard } from "./onboard.js";

let commands = [];
let rows = [];
let active = 0;
let query = "";

function goPage(page) {
  if (location.hash === "#" + page) return showPage(page);
  location.hash = "#" + page;
  return Promise.resolve();
}

async function goProject(id) {
  if (location.hash !== "#workbench") location.hash = "#workbench";
  await showPage("workbench");
  await selectProject(id);
}

// 收件箱里最先该处理的那条，直接跳过去。
async function nextConfirm() {
  await loadInbox();
  const box = S.inbox || {};
  const c = (box.confirms || [])[0];
  if (c) return gotoInbox({ kind: "confirm", pid: c.project_id, stepId: c.step_id });
  const o = (box.opinions || [])[0];
  if (o) return gotoInbox({ kind: "opinion", pid: o.project_id });
  const d = box.drafts || {};
  if (d.kb) return gotoInbox({ kind: "kb" });
  if (d.template) return gotoInbox({ kind: "template" });
  if (d.skill) return gotoInbox({ kind: "skill" });
  return toast(t("现在没有等您确认的事"), "ok");
}

function build() {
  const cmds = [];
  Object.keys(PAGE_META).forEach((page) => {
    cmds.push({ label: `打开：${PAGE_META[page][0]}`, hint: "页面", keys: page, run: () => goPage(page) });
  });
  (S.projects || []).forEach((p) => {
    cmds.push({ label: `切换到项目：${p.name}`, hint: "项目", keys: p.id, run: () => goProject(p.id) });
  });
  cmds.push({
    label: "新建项目", hint: "动作",
    run: async () => { S.showNew = true; S.wbTab = "projects"; await goPage("workbench"); },
  });
  cmds.push({
    label: "看 AI 的成果", hint: "动作",
    run: async () => { S.wbTab = "output"; await goPage("workbench"); },
  });
  cmds.push({ label: "处理下一个待确认", hint: "动作", run: nextConfirm });
  cmds.push({ label: "打开待我确认抽屉", hint: "动作", run: () => openInbox() });
  cmds.push({ label: "重看新手引导", hint: "动作", run: () => resetOnboard() });
  cmds.push({
    label: getLang() === "en" ? "切换到中文界面" : "Switch to English",
    hint: "动作",
    run: () => setLang(getLang() === "en" ? "zh" : "en"),
  });
  return cmds;
}

function match(cmd, q) {
  if (!q) return true;
  const s = (cmd.label + " " + cmd.hint + " " + (cmd.keys || "") + " " + t(cmd.label) + " " + t(cmd.hint)).toLowerCase();
  return q.split(/\s+/).every((w) => s.indexOf(w) >= 0);
}

function paint() {
  const list = $("#palette-list");
  if (!list) return;
  const html = rows.length
    ? rows.map((c, i) => `<button class="palette-row${i === active ? " active" : ""}" data-pal="${i}">
        <span class="palette-label">${esc(c.label)}</span><span class="palette-hint">${esc(c.hint)}</span></button>`).join("")
    : `<div class="palette-empty">没有匹配项；试试“工作台”“新建”“待确认”。</div>`;
  list.innerHTML = tx(html);
  const el = list.querySelector(".palette-row.active");
  if (el) el.scrollIntoView({ block: "nearest" });
}

function refilter() {
  const q = query.trim().toLowerCase();
  rows = commands.filter((c) => match(c, q));
  if (active >= rows.length) active = Math.max(0, rows.length - 1);
  paint();
}

function close() {
  const box = $("#palette");
  if (box) box.remove();
}

async function open() {
  if ($("#palette")) return;
  query = "";
  active = 0;
  const mask = document.createElement("div");
  mask.id = "palette";
  mask.className = "palette-mask";
  mask.innerHTML = tx(`<div class="palette-box">
    <input class="palette-input" id="palette-input" autocomplete="off" spellcheck="false"
      placeholder="输入页面名、项目名或动作，例如：工作台 / 新建 / 待确认" />
    <div class="palette-list" id="palette-list"></div>
    <div class="palette-foot">↑↓ 选择 · Enter 执行 · Esc 关闭</div>
  </div>`);
  document.body.appendChild(mask);
  mask.addEventListener("click", (e) => { if (e.target === mask) close(); });
  const input = $("#palette-input");
  input.addEventListener("input", () => { query = input.value; active = 0; refilter(); });
  input.addEventListener("keydown", onKey);
  $("#palette-list").addEventListener("click", (e) => {
    const row = e.target.closest("[data-pal]");
    if (row) run(Number(row.dataset.pal));
  });
  commands = build();
  rows = commands.slice();
  paint();
  input.focus();
  // 项目列表可能还没加载，补一次后再刷新候选
  try {
    await loadProjects();
    commands = build();
    refilter();
  } catch (e) { /* 离线时保留页面与动作命令 */ }
}

function onKey(e) {
  if (e.key === "Escape") { e.preventDefault(); close(); return; }
  if (e.key === "Enter") { e.preventDefault(); run(active); return; }
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if (!rows.length) return;
    active = (active + (e.key === "ArrowDown" ? 1 : rows.length - 1)) % rows.length;
    paint();
  }
}

async function run(i) {
  const cmd = rows[i];
  if (!cmd) return;
  close();
  try { await cmd.run(); } catch (e) { toast(e.message, "bad"); }
}

function bindPalette() {
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      open();
    }
  });
  // 顶栏按钮走事件委托：切语言时外壳会被 innerHTML 重画，直接绑在按钮上会丢监听。
  document.addEventListener("click", (e) => {
    const hit = e.target instanceof Element ? e.target.closest("#btn-palette") : null;
    if (hit) open();
  });
}

export { bindPalette, close as closePalette, open as openPalette };
