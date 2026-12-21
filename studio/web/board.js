// 无限画布本体：意见框、卡片、连线与缩放。只产出“中间列”HTML，由 workspace.js 装配成统一工作空间。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { renderBoardCard } from "./board_card.js";
import { renderZones } from "./board_zone.js";

// ---------- 数据 ----------
function applyBoard(data) {
  const d = data || {};
  if (Array.isArray(d.cards)) S.board = d.cards;
  if (Array.isArray(d.zones)) S.boardZones = d.zones;
  if (d.step_notes && typeof d.step_notes === "object") S.stepNotes = d.step_notes;
}

async function loadBoard() {
  if (!S.currentId) { S.board = []; S.boardZones = []; return; }
  try {
    applyBoard(await api(`/api/projects/${encodeURIComponent(S.currentId)}/board`));
  } catch (e) { S.board = []; S.boardZones = []; toast(e.message, "bad"); }
}

async function loadBoardProject() {
  if (!S.currentId) { S.boardProject = null; return; }
  try {
    S.boardProject = (await api(`/api/projects/${encodeURIComponent(S.currentId)}`)).project || null;
  } catch (e) { S.boardProject = null; }
}

async function loadBoardPlugins() {
  try {
    S.boardPlugins = ((await api("/api/plugins")).plugins || []).filter((p) => p.healthy && p.enabled);
  } catch (e) { S.boardPlugins = []; }
}

async function loadBoardAssets() {
  if (!S.currentId) { S.boardAssets = []; return; }
  try {
    S.boardAssets = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/visual-assets`)).items || [];
  } catch (e) { S.boardAssets = []; }
}

// ---------- 视图工具 ----------
function applyBoardView() {
  const world = $("#board-world");
  if (world) world.style.transform = `translate(${S.boardView.tx}px, ${S.boardView.ty}px) scale(${S.boardView.z})`;
}

function drawBoardLines() {
  const svg = $("#board-lines");
  if (!svg) return;
  const stage = $("#board-stage");
  const byId = {};
  $$("[data-bd-card]", stage).forEach((el) => { byId[el.dataset.bdCard] = el; });
  const lines = [];
  Object.keys(byId).forEach((id) => {
    const el = byId[id];
    const pid = el.dataset.parent || "";
    if (!pid || !byId[pid]) return;
    const p = byId[pid];
    const x1 = p.offsetLeft + p.offsetWidth;
    const y1 = p.offsetTop + 34;
    const x2 = el.offsetLeft;
    const y2 = el.offsetTop + 34;
    const mid = x2 >= x1 ? (x1 + x2) / 2 : x1 + 40;
    lines.push(`<path d="M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}" fill="none" stroke="#c9a786" stroke-width="2" stroke-dasharray="7 6" />`);
  });
  svg.innerHTML = lines.join("");
}

// ---------- 组装片段 ----------
function composerHtml() {
  const roles = S.roles.length ? S.roles : [{ id: "assistant", name: "主创助理" }];
  if (!roles.some((r) => r.id === S.boardRole)) S.boardRole = roles[0].id;
  const roleOptions = roles.map((r) => `<option value="${esc(r.id)}" ${r.id === S.boardRole ? "selected" : ""}>${esc(r.name)}</option>`).join("");
  const assets = S.boardAssets || [];
  const refRel = (S.boardRef || {}).rel || "";
  const refTitle = (S.boardRef || {}).title || refRel;
  const refOpts = assets.map((a) => `<option value="${esc(a.rel)}" ${a.rel === refRel ? "selected" : ""}>${esc(a.label)}</option>`);
  if (refRel && !assets.some((a) => a.rel === refRel)) refOpts.unshift(`<option value="${esc(refRel)}" selected>${esc(refTitle)}</option>`);
  const refOptions = [`<option value="" ${refRel ? "" : "selected"}>不关联（按项目整体回应）</option>`].concat(refOpts).join("");
  return tx(`<div class="card collab-top ws-composer">
    <div class="collab-row">
      <label class="collab-field">回应您的 AI 员工<select class="select" id="bd-role">${roleOptions}</select></label>
      <div class="ws-composer-tip">画布由您主导：意见写在这里，AI 只回应对策，确认后才生效。</div>
    </div>
    <div class="collab-row" style="margin-top:8px">
      <textarea class="textarea" id="bd-text" maxlength="1500" placeholder="写下您的意见或修改要求，例如：入口不要高层塔楼，只借鉴参考图的材质、灯光和屋顶绿化…">${esc(S.boardDraft || "")}</textarea>
    </div>
    <div class="btn-row" style="margin-top:8px">
      <button class="btn primary" data-bd-add="ask" ${S.boardBusy ? "disabled" : ""}>${S.boardBusy ? "添加中…" : "添加意见卡并请 AI 回应"}</button>
      <button class="btn" data-bd-add="only" ${S.boardBusy ? "disabled" : ""}>只添加意见卡</button>
      ${refRel
        ? `<span class="chip blue">已关联：${esc(refTitle)}</span><button class="btn" data-bd-ref-clear="1">取消关联</button>`
        : `<button class="btn ghost" id="btn-bd-ref-toggle">${S.boardRefOpen ? "收起关联" : "关联图纸 / 成果（可选）"}</button>`}
    </div>
    ${S.boardRefOpen && !refRel ? `<label class="collab-field" style="margin-top:7px">关联图纸 / 成果（可选）<select class="select" id="bd-ref">${refOptions}</select></label>` : ""}
  </div>`);
}

function toolbarHtml() {
  const cards = S.board || [];
  return tx(`<div class="board-toolbar">
    <div class="card-head" style="margin:0;flex:1">
      <div><h3 class="card-title">无限协作画布</h3><p class="card-desc">共 ${cards.length} 张卡片。拖动空白处平移画布，滚轮缩放；拖动卡片顶部标题栏可移动卡片，位置会自动保存。</p></div>
    </div>
    <div class="btn-row">
      <button class="btn" id="btn-bd-tools">${S.boardTools ? "收起画布工具" : "画布工具"}</button>
      <button class="btn" id="btn-bd-pro" title="打开后每张卡片显示全部按钮">${S.boardPro ? "进阶模式：开" : "进阶模式"}</button>
    </div>
  </div>`);
}

function drawerHtml() {
  if (!S.boardTools) return "";
  return tx(`<aside class="tool-drawer">
    <div class="tool-head"><b>画布工具</b><button class="btn ghost" id="btn-bd-tools-close">收起</button></div>
    <div class="tool-body">
      <div class="bside">
        <div class="bside-h">铺展与整理</div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn primary" id="btn-bd-layout" ${S.boardLayoutBusy ? "disabled" : ""}>${S.boardLayoutBusy ? "整理中…" : "一键整理（按方案分区）"}</button>
          <button class="btn" id="btn-bd-picker">${S.boardPicker ? "收起图片选择" : "添加项目图纸/效果图"}</button>
          <button class="btn" id="btn-bd-plugins">${S.boardPluginPanel ? "收起插件面板" : "插件面板（" + (S.boardPlugins || []).length + "）"}</button>
        </div>
      </div>
      <div class="bside">
        <div class="bside-h">视图</div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn" data-bd-zoom="in">放大</button>
          <button class="btn" data-bd-zoom="out">缩小</button>
          <button class="btn" data-bd-zoom="reset">复位视图</button>
        </div>
        <p class="hint">拖动空白处平移，滚轮缩放；卡片位置自动保存。</p>
      </div>
    </div>
  </aside>`);
}

function pickerHtml() {
  if (!S.boardPicker) return "";
  const assets = S.boardAssets || [];
  return tx(`<div class="card" style="margin-bottom:10px;padding:12px 15px">
    <div class="card-desc" style="margin-bottom:7px">把项目里已有的图纸 / 效果图铺到画布上，和意见卡、AI 回应一起并排查看与讨论（只展示，不改原图）</div>
    ${assets.length ? `<div class="kb-form">
      <label class="wide">选择图片（可多选，按住 Ctrl 或 Shift，一次最多 12 张）
        <select class="select" id="bd-assets" multiple size="6">${assets.map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}</select>
      </label>
    </div>
    <div class="btn-row" style="margin-top:8px">
      <button class="btn primary" id="btn-bd-add-images" ${S.boardImgBusy ? "disabled" : ""}>${S.boardImgBusy ? "添加中…" : "添加所选图片到画布"}</button>
      <span class="hint">共 ${assets.length} 张可选素材。</span>
    </div>` : `<div class="hint">这个项目里还没有可铺展的图纸或效果图。先在画布右侧跑完绘图步骤，或上传图片后再来。</div>`}
  </div>`);
}

function pluginHtml() {
  if (!S.boardPluginPanel) return "";
  const plugins = S.boardPlugins || [];
  return tx(`<div class="card" style="margin-bottom:10px;padding:12px 15px">
    <div class="card-desc" style="margin-bottom:7px">点一个已启用的插件，在当前项目上试运行，结果会作为一张“插件结果（仅供参考）”卡片放到画布下方；只作参考，不改动项目成果文件。插件管理请到左侧“插件”页。</div>
    ${plugins.length ? `<div class="btn-row">${plugins.map((p) => `<button class="btn" data-bd-plugin="${esc(p.id)}" ${S.boardPluginBusy ? "disabled" : ""}>${S.boardPluginBusy === p.id ? "运行中…" : "运行：" + esc(p.name)}</button>`).join("")}</div>
      <div class="hint" style="margin-top:6px">${plugins.map((p) => esc(p.name) + "（权限：" + esc((p.permissions || []).join("、") || "未声明") + "）").join("　")}</div>` : `<div class="hint">还没有已启用且健康的插件。可到左侧“插件”页查看示例插件或启用插件。</div>`}
  </div>`);
}

// overlay：画布内的浮层（关卡轨道），由 workspace.js 传入，保证不写入画布坐标。
function stageHtml(overlay) {
  const cards = S.board || [];
  const emptyHtml = cards.length ? "" : `<div class="board-empty">画布还是空的。<br/>在上方写下一条意见或修改要求，添加后会生成一张“用户提出”意见卡；<br/>再点卡片上的“请 AI 回应”，AI 员工会按项目背景给出“AI 建议（待确认）”，您可随时修改、确认或删除。</div>`;
  return `<div class="board-stage" id="board-stage">
    <div class="board-world" id="board-world">
      <div class="board-zones" id="board-zones"></div>
      <svg class="board-lines" id="board-lines" width="8000" height="8000"></svg>
      ${cards.map(renderBoardCard).join("")}
    </div>
    ${emptyHtml}
    ${overlay || ""}
  </div>`;
}

function canvasHtml(overlay) {
  return composerHtml() + toolbarHtml() + drawerHtml() + pickerHtml() + pluginHtml() + stageHtml(overlay);
}

async function askBoardCard(cid) {
  if (S.boardAsk[cid]) return;
  S.boardAsk[cid] = true;
  // 动态引入装配层，避免 board ↔ workspace 的静态循环依赖。
  const { renderWorkspace } = await import("./workspace.js");
  try {
    applyBoard(await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/ask`, {
      method: "POST", body: {},
    }));
    S.boardAsk[cid] = false;
    renderWorkspace();
    const cardEl = document.querySelector(`[data-bd-card="${cid}"]`);
    if (cardEl) cardEl.scrollIntoView({ block: "nearest", inline: "nearest" });
    toast("AI 已回应（AI 建议，待您确认）", "ok");
  } catch (e) {
    S.boardAsk[cid] = false;
    renderWorkspace();
    toast(e.message, "bad");
  }
}

// 全局指针：平移画布、拖动卡片并把新坐标写回服务端。
function bindBoardPointer() {
  window.addEventListener("pointermove", (ev) => {
    const d = S.boardDrag;
    if (!d) return;
    const dx = ev.clientX - d.sx;
    const dy = ev.clientY - d.sy;
    if (d.mode === "pan") {
      S.boardView.tx = d.tx + dx;
      S.boardView.ty = d.ty + dy;
      applyBoardView();
    } else if (d.mode === "card") {
      const nx = Math.max(0, Math.round(d.x + dx / S.boardView.z));
      const ny = Math.max(0, Math.round(d.y + dy / S.boardView.z));
      d.el.style.left = nx + "px";
      d.el.style.top = ny + "px";
      d.nx = nx;
      d.ny = ny;
      drawBoardLines();
    }
  });
  window.addEventListener("pointerup", async () => {
    const d = S.boardDrag;
    S.boardDrag = null;
    const stageEl = $("#board-stage");
    if (stageEl) stageEl.classList.remove("panning");
    if (!d || d.mode !== "card" || d.nx == null) return;
    const card = (S.board || []).find((c) => c.id === d.id);
    if (card) { card.x = d.nx; card.y = d.ny; }
    if (d.el) { d.el.dataset.x = String(d.nx); d.el.dataset.y = String(d.ny); }
    if (!S.currentId) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/positions`, {
        method: "POST", body: { positions: { [d.id]: { x: d.nx, y: d.ny } } },
      });
      if (Array.isArray(data.cards)) {
        // 只同步坐标，避免覆盖正在编辑的内容
        data.cards.forEach((mc) => {
          const cur = (S.board || []).find((c) => c.id === mc.id);
          if (cur) { cur.x = mc.x; cur.y = mc.y; }
        });
      }
      if (Array.isArray(data.zones)) { S.boardZones = data.zones; renderZones(); }
    } catch (e) { toast(e.message, "bad"); }
  });
}

export { applyBoard, applyBoardView, askBoardCard, bindBoardPointer, canvasHtml, drawBoardLines, loadBoard, loadBoardAssets, loadBoardPlugins, loadBoardProject };
