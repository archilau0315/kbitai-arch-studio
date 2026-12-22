﻿// 协作画布：卡片渲染、连线、缩放与提问。

import { $, $$, S, TASK_STATUS, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { bindCollab } from "./board_bind.js";
import { renderBoardCard } from "./board_card.js";
import { bindFlow, boardFlowHtml, boardInspHtml, focusCard } from "./board_flow.js";
import { bindLineage, boardLineageHtml } from "./board_lineage.js";
import { bindAssets, boardAssetsHtml } from "./board_assets.js";
import { bindGroups, boardBatchHtml, groupLayerHtml } from "./board_group.js";
import { bindMini, boardMiniHtml } from "./board_minimap.js";
import { bindCompare, boardCompareHtml, boardMergeHtml } from "./board_compare.js";
import { bindCompose, boardComposeHtml } from "./board_compose.js";
import { bindRegion } from "./board_region.js";
import { bindReceipt } from "./board_receipt.js";
import { historyPanelHtml } from "./board_history.js";
import { bindShortcuts, guideHtml, perfHintHtml } from "./board_ux.js";
import { arrowModeHtml, arrowPaths, bindArrows } from "./board_arrow.js";
import { boardSideHtml, renderZones } from "./board_zone.js";
import { loadStepRuns, selectProject } from "./data.js";
import { createAndStart, renderNewProjectForm, sampleRun } from "./workbench.js";

// ---------- 协作画布视图 ----------
function applyBoard(data) {
  const d = data || {};
  if (Array.isArray(d.cards)) S.board = d.cards;
  if (Array.isArray(d.zones)) S.boardZones = d.zones;
  if (d.flow && Array.isArray(d.flow.nodes)) S.boardFlow = d.flow;
  if (d.links && Array.isArray(d.links.links)) S.boardLinks = d.links;
  if (d.step_notes && typeof d.step_notes === "object") S.stepNotes = d.step_notes;
  if (Array.isArray(d.arrows)) S.boardArrows = d.arrows;
}

async function loadBoard() {
  if (!S.currentId) { S.board = []; S.boardZones = []; S.boardLinks = { nodes: [], links: [], types: {} }; return; }
  try {
    applyBoard(await api(`/api/projects/${encodeURIComponent(S.currentId)}/board`));
  } catch (e) { S.board = []; S.boardZones = []; toast(e.message, "bad"); }
  await loadStepRuns();
}

async function loadBoardProject() {
  if (!S.currentId) { S.boardProject = null; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}`);
    S.boardProject = data.project || null;
  } catch (e) { S.boardProject = null; }
}

async function loadBoardPlugins() {
  try {
    const data = await api("/api/plugins");
    S.boardPlugins = (data.plugins || []).filter((p) => p.healthy && p.enabled);
  } catch (e) { S.boardPlugins = []; }
}

async function loadBoardAssets() {
  if (!S.currentId) { S.boardAssets = []; return; }
  try {
    S.boardAssets = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/visual-assets`)).items || [];
  } catch (e) { S.boardAssets = []; }
}

// 资产面板数据：知识/模板/技能/插件 + 当前项目成果 + 参考图解读卡（轻量摘要）
async function loadAssetPanel() {
  const blank = { knowledge: [], templates: [], skills: [], plugins: [], outputs: [], refcards: [], tpldrafts: [] };
  try {
    const data = await api("/api/board-assets");
    S.boardAssetData = { ...blank, ...data };
  } catch (e) {
    toast(e.message, "bad");
    S.boardAssetData = blank;
  }
  if (!S.currentId) return;
  try {
    const items = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/outputs`)).items || [];
    S.boardAssetData = { ...S.boardAssetData, outputs: items };
  } catch (e) { /* 成果列不出不影响其它资产 */ }
  try {
    const items = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/refcards`)).items || [];
    S.boardAssetData = { ...S.boardAssetData, refcards: items };
  } catch (e) { /* 同上 */ }
  try {
    const items = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/tpldrafts`)).items || [];
    S.boardAssetData = { ...S.boardAssetData, tpldrafts: items };
  } catch (e) { /* 同上 */ }
}

async function refreshAssetPanel() {
  if (!S.currentId) return;
  await loadAssetPanel();
  renderCollab();
}

// 成果节点的实时状态：打开地址、是否已由用户覆盖、是否有历史版本
async function loadBoardOutputs() {
  if (!S.currentId) { S.boardOutputs = []; return; }
  try {
    S.boardOutputs = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/outputs`)).items || [];
  } catch (e) { S.boardOutputs = []; }
}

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
    const pids = new Set([el.dataset.parent || "", ...(el.dataset.refs || "").split(",")].filter(Boolean));
    pids.forEach((pid) => {
      if (!byId[pid]) return;
      const p = byId[pid];
      const x1 = p.offsetLeft + p.offsetWidth;
      const y1 = p.offsetTop + 34;
      const x2 = el.offsetLeft;
      const y2 = el.offsetTop + 34;
      const mid = x2 >= x1 ? (x1 + x2) / 2 : x1 + 40;
      lines.push(`<path d="M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}" fill="none" stroke="#c9a786" stroke-width="2" stroke-dasharray="7 6" />`);
    });
  });
  svg.innerHTML = lines.join("") + arrowPaths();
}

// 卡片渲染已拆到 board_card.js（点评模式 / 进阶模式分层）。

function bindProjectEntry() {
  const picker = $("#board-project");
  if (picker) picker.addEventListener("change", () => selectProject(picker.value));
  const newBtn = $("#btn-board-new");
  if (newBtn) newBtn.addEventListener("click", () => { S.showNew = true; renderCollab(); });
  ["#btn-cancel-new", "#btn-cancel-new2"].forEach((sel) => {
    const btn = $(sel);
    if (btn) btn.addEventListener("click", () => { S.showNew = false; renderCollab(); });
  });
  const createBtn = $("#btn-create-project");
  if (createBtn) createBtn.addEventListener("click", () => createAndStart(createBtn, null, renderCollab));
  const sampleBtn = $("#btn-sample-brief");
  if (sampleBtn) sampleBtn.addEventListener("click", () => sampleRun(sampleBtn, renderCollab));
  $$("[data-board-wb]").forEach((btn) => btn.addEventListener("click", () => {
    S.wbTab = btn.dataset.boardWb;
    S.showNew = false;
    location.hash = "#workbench";
  }));
}

function projectEntryHtml(project) {
  const status = S.task ? TASK_STATUS[S.task.status] : null;
  const waiting = S.task && S.task.status === "awaiting_confirmation";
  return `<div class="board-entrybar">
    <div class="board-project-picker">
      <span class="board-project-label">当前项目</span>
      <select class="select" id="board-project" aria-label="切换项目">${S.projects.map((p) =>
        `<option value="${esc(p.id)}" ${p.id === project.id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
      <button class="btn primary" id="btn-board-new">＋ 新建项目</button>
    </div>
    <div class="btn-row">
      ${status ? `<span class="chip ${status[1]}">${esc(status[0])}</span>` : ""}
      <button class="btn ${waiting ? "primary" : ""}" data-board-wb="todo">${waiting ? "去确认当前步骤" : "步骤与确认"}</button>
      <button class="btn" data-board-wb="output">成果管理</button>
    </div>
  </div>`;
}

function renderCollab() {
  const view = $("#view");
  if (!S.projects.length) {
    view.innerHTML = tx(`<div class="board-start">
      <div class="next-bar"><div class="next-txt"><b>从一个任务书开始：</b>创建后直接进入项目画布，关键步骤仍由您确认。</div></div>
      ${renderNewProjectForm()}
    </div>`);
    bindProjectEntry();
    return;
  }
  const project = S.projects.find((p) => p.id === S.currentId) || S.projects[0];
  const cards = S.board || [];
  const plain = cards.filter((c) => c.type !== "group");
  const cardsHtml = plain.map(renderBoardCard).join("");
  const assets = S.boardAssets || [];
  const refRel = (S.boardRef || {}).rel || "";
  const refTitle = (S.boardRef || {}).title || refRel;
  const refOpts = assets.map((a) => `<option value="${esc(a.rel)}" ${a.rel === refRel ? "selected" : ""}>${esc(a.label)}</option>`);
  if (refRel && !assets.some((a) => a.rel === refRel)) refOpts.unshift(`<option value="${esc(refRel)}" selected>${esc(refTitle)}</option>`);
  const refOptions = [`<option value="" ${refRel ? "" : "selected"}>不关联（按项目整体回应）</option>`].concat(refOpts).join("");
  const refChip = refRel
    ? `<span class="chip blue">已关联：${esc(refTitle)}</span><button class="btn" data-bd-ref-clear="1">取消关联</button>`
    : "";
  const emptyHtml = plain.length ? "" : guideHtml();
  view.innerHTML = tx(`
    ${projectEntryHtml(project)}
    ${S.showNew ? renderNewProjectForm() : ""}
    <div class="board-toolbar">
      <div class="card-head" style="margin:0;flex:1">
        <div>
          <h3 class="card-title">创作画布（${plain.length}）</h3>
          <div class="board-context"><span>选中图片可关联修改对象</span><i>·</i><span>专业默认自动匹配，也可在上方手动指定</span></div>
        </div>
      </div>
      <div class="btn-row">
        ${refRel ? refChip : `<button class="btn ghost" id="btn-bd-ref-toggle">${S.boardRefOpen ? "收起关联" : "关联图纸 / 成果（可选）"}</button>`}
        <button class="btn" id="btn-bd-compose" title="双击或右键画布空白处，也可以在鼠标位置直接提意见">就地提意见</button>
        <button class="btn" id="btn-bd-tools">${S.boardTools ? "收起画布工具" : "画布工具"}</button>
        <button class="btn" id="btn-bd-select" title="打开后可直接在空白处拖动框选卡片，Shift + 拖动随时可框选">${S.boardSelect ? "框选：开" : "框选"}</button>
        <button class="btn" id="btn-bd-pro" title="打开后每张卡片显示全部按钮">${S.boardPro ? "进阶模式：开" : "进阶模式"}</button>
        <button class="btn" id="btn-bd-undo" title="退回上一步画布改动">撤销</button>
        <button class="btn" id="btn-bd-redo" title="把刚撤销的那一步再做一次">重做</button>
        <button class="btn" id="btn-bd-history">${S.boardHistoryOpen ? "收起历史" : "操作历史"}</button>
      </div>
    </div>
    ${S.boardRefOpen ? `<div class="card board-refbar"><label class="collab-field">关联图纸 / 成果（可选）<select class="select" id="bd-ref">${refOptions}</select></label></div>` : ""}
    ${S.boardTools ? `<aside class="tool-drawer">
      <div class="tool-head"><b>画布工具</b><button class="btn ghost" id="btn-bd-tools-close">收起</button></div>
      <div class="tool-body">
        <div class="bside">
          <div class="bside-h">铺展与整理</div>
          <div class="btn-row" style="margin-top:8px">
            <button class="btn primary" id="btn-bd-layout" ${S.boardLayoutBusy ? "disabled" : ""}>${S.boardLayoutBusy ? "整理中…" : "一键整理（按方案分区）"}</button>
            <button class="btn" id="btn-bd-picker">${S.boardPicker ? "收起图片选择" : "添加项目图纸/效果图"}</button>
            <button class="btn" id="btn-bd-plugins">${S.boardPluginPanel ? "收起插件面板" : "插件面板（" + (S.boardPlugins || []).length + "）"}</button>
            <button class="btn" id="btn-bd-assets">${S.boardAssetsOpen ? "收起资产引用" : "资产引用"}</button>
          </div>
        </div>
        <div class="bside">
          <div class="bside-h">视图</div>
          <div class="btn-row" style="margin-top:8px">
            <button class="btn" data-bd-zoom="in">放大</button>
            <button class="btn" data-bd-zoom="out">缩小</button>
            <button class="btn" data-bd-zoom="reset">复位视图</button>
            <button class="btn" id="btn-bd-mini">${S.boardMini ? "隐藏缩略图" : "缩略图导航"}</button>
          </div>
        </div>
      </div>
    </aside>` : ""}
    ${S.boardHistoryOpen ? historyPanelHtml() : ""}
    ${S.boardPicker ? `<div class="card" style="margin-bottom:10px;padding:12px 15px">
      ${(S.boardAssets || []).length ? `<div class="kb-form">
        <label class="wide">选择图片（可多选，按住 Ctrl 或 Shift，一次最多 12 张）
          <select class="select" id="bd-assets" multiple size="6">${(S.boardAssets || []).map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}</select>
        </label>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn primary" id="btn-bd-add-images" ${S.boardImgBusy ? "disabled" : ""}>${S.boardImgBusy ? "添加中…" : "添加所选图片到画布"}</button>
        <span class="hint">共 ${(S.boardAssets || []).length} 张可选素材。</span>
      </div>` : `<div class="hint">这个项目里还没有可铺展的图纸或效果图。先在“工作台”跑完绘图步骤，或上传图片后再来。</div>`}
    </div>` : ""}
    ${S.boardPluginPanel ? `<div class="card" style="margin-bottom:10px;padding:12px 15px">
      ${(S.boardPlugins || []).length ? `<div class="btn-row">${S.boardPlugins.map((p) => `<button class="btn" data-bd-plugin="${esc(p.id)}" ${S.boardPluginBusy ? "disabled" : ""}>${S.boardPluginBusy === p.id ? "运行中…" : "运行：" + esc(p.name)}</button>`).join("")}</div>
        <div class="hint" style="margin-top:6px">${S.boardPlugins.map((p) => esc(p.name) + "（权限：" + esc((p.permissions || []).join("、") || "未声明") + "）").join("　")}</div>` : `<div class="hint">还没有已启用且健康的插件。可到左侧“插件”页查看示例插件或启用插件。</div>`}
    </div>` : ""}
    <div class="board-wrap">
      ${perfHintHtml(plain.length)}
      ${boardSideHtml()}
      <div class="board-stage" id="board-stage">
        <div class="board-world" id="board-world">
          <div class="board-zones" id="board-zones"></div>
          <div class="board-groups" id="board-groups">${groupLayerHtml()}</div>
          <svg class="board-lines" id="board-lines" width="8000" height="8000"></svg>
          ${boardComposeHtml()}
          ${cardsHtml}
        </div>
        ${emptyHtml}
        ${arrowModeHtml()}
        ${boardFlowHtml()}
        ${boardInspHtml()}
        ${boardBatchHtml()}
        ${boardCompareHtml()}
        ${boardMergeHtml()}
        ${boardAssetsHtml()}
        ${boardLineageHtml()}
        ${boardMiniHtml()}
      </div>
    </div>`);
  applyBoardView();
  renderZones();
  drawBoardLines();
  bindProjectEntry();
  bindCollab();
  bindCompose(renderCollab);
  bindRegion(renderCollab);
  bindReceipt(renderCollab);
  bindShortcuts(renderCollab);
  bindArrows(renderCollab);
  bindFlow(renderCollab);
  bindGroups(renderCollab);
  bindCompare(renderCollab);
  bindAssets(renderCollab, citeAsset, uploadRefcard, uploadTplDraft);
  bindLineage(renderCollab);
  bindMini(renderCollab);
}

// 并排比较：拿 2~3 张卡的字段和行级差异（本地算，不调模型）
async function openCompare(ids) {
  const list = (ids || []).filter(Boolean);
  if (list.length < 2) return toast("请先框选两张以上卡片再比较", "bad");
  if (!S.currentId) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/compare`, {
      method: "POST", body: { ids: list },
    });
    S.boardCmp = {
      items: data.items || [], diff: data.diff || {},
      same_lineage: !!data.same_lineage, adopted_version: data.adopted_version || 0,
    };
    renderCollab();
    toast("已打开并排比较（只读，不改任何文件）", "ok");
  } catch (e) { toast(e.message, "bad"); }
}

// 版本谱系：同一原件的全部版本、分支与采用指针（只读，不动文件）
async function openLineage(cid) {
  if (!S.currentId) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/lineage`);
    S.boardLine = data;
    S.boardCmp = null;
    renderCollab();
    toast(`已打开版本谱系：共 ${data.count || 0} 版（只读）`, "ok");
  } catch (e) { toast(e.message, "bad"); }
}

// 在此版本继续：以候选为源再分一版，原件与历史版本都不动
async function branchCandidate(cid) {
  if (!S.currentId) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/candidates`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    S.boardLine = null;
    S.boardCmp = null;
    renderCollab();
    const id = (data.card || {}).id || "";
    if (id) focusCard(id);
    toast("已从这一版分出新的候选版本（原件与历史都不动）", "ok");
  } catch (e) { toast(e.message, "bad"); }
}

// 资产面板：加载知识/模板/技能/插件与当前项目成果、参考图解读卡（轻量摘要）
async function openAssets() {
  if (S.boardAssetsOpen) { S.boardAssetsOpen = false; renderCollab(); return; }
  S.boardAssetsOpen = true;
  await loadAssetPanel();
  renderCollab();
}

// 引用资产到画布；成果与解读卡走各自节点接口，拖入时按画布缩放与平移换算落点。
async function citeAsset(kind, refId, title, text, pos) {
  if (!S.currentId) return;
  try {
    const base = `/api/projects/${encodeURIComponent(S.currentId)}/board`;
    const data = kind === "output"
      ? await api(`${base}/outputs`, { method: "POST", body: { key: refId, ...(pos || {}) } })
      : kind === "refcard"
        ? await api(`${base}/refcards/${encodeURIComponent(refId)}/attach`, { method: "POST", body: { ...(pos || {}) } })
        : kind === "tpldraft"
          ? await api(`${base}/tpldrafts/${encodeURIComponent(refId)}/attach`, { method: "POST", body: { ...(pos || {}) } })
          : await api(`${base}/reference`, {
            method: "POST", body: { kind, ref_id: refId, title, text, ...(pos || {}) },
          });
    applyBoard(data);
    renderCollab();
    const cardId = (data.card || {}).id || "";
    if (pos && cardId) focusCard(cardId);
    if (kind === "output") {
      toast(data.existed ? "这个成果已在画布上，直接打开即可" : "成果节点已添加，点击“打开成果”查看原始文件", "ok");
      return;
    }
    if (kind === "refcard") {
      toast(data.existed ? "这张解读卡已在画布上" : "解读卡已挂到画布，确认前只是 AI 建议", "ok");
      await refreshAssetPanel();
      return;
    }
    if (kind === "tpldraft") {
      toast(data.existed ? "这份模板草案已在画布上" : "模板草案已挂到画布，确认后才进模板库", "ok");
      await refreshAssetPanel();
      return;
    }
    toast(kind === "plugin" ? "插件节点已添加，点击“运行插件”执行"
      : kind === "template" ? "模板节点已添加，选择项目图片后可生成待确认排版图"
        : kind === "skill" ? "技能节点已添加，点击“运行此技能”手动执行"
          : `已引用「${title}」到画布`, "ok");
  } catch (e) { toast(e.message, "bad"); }
}

// 读图工具：批量上传时逐张转成 dataURL，读不出来就整批中止
function readImageFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("图片读取失败，请重新选择文件"));
    reader.readAsDataURL(file);
  });
}

function pickImages(files) {
  const list = Array.from(files || []).filter((f) => f && /^image\//.test(f.type || ""));
  if (!list.length) return { list, error: "请选择图片文件（JPG / PNG / WebP）" };
  if (list.length > 6) return { list, error: "一次最多 6 张，请分批上传" };
  return { list, error: "" };
}

// 上传草图/参考图：单张或批量解读后挂成待确认节点；无看图模型时退回空白卡
async function uploadRefcard(files, kind, title, notes) {
  if (!S.currentId) return;
  if (S.boardRefUpload) return;
  const { list, error } = pickImages(files);
  if (error) return toast(error, "bad");
  S.boardRefUpload = true;
  S.boardRefProgress = { done: 0, total: list.length };
  renderCollab();
  try {
    const images = [];
    for (const file of list) {
      images.push({ image_data: await readImageFile(file), filename: file.name });
      S.boardRefProgress = { done: images.length, total: list.length };
      renderCollab();
    }
    const body = images.length === 1
      ? { image_data: images[0].image_data, filename: images[0].filename, kind, title, notes }
      : { images, kind, notes };
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/refcards`, { method: "POST", body });
    applyBoard(data);
    S.boardRefUpload = false;
    S.boardRefProgress = null;
    await refreshAssetPanel();
    if (data.batch) {
      const fallbackCount = (data.items || []).filter((x) => x.fallback).length;
      toast(`已生成 ${data.ok_count} 张解读卡（AI 建议，待确认）`, "ok");
      if (fallbackCount) toast(`其中 ${fallbackCount} 张未配置看图模型，可手动填写`, "ok");
      if (data.fail_count) toast(`有 ${data.fail_count} 张失败：${data.errors[0].filename}`, "bad");
      return;
    }
    const cardId = (data.card || {}).id || "";
    if (cardId) focusCard(cardId);
    toast(data.fallback
      ? "未配置看图模型：已生成空白解读卡，可手动填写"
      : "已上传并生成解读卡（AI 建议，待确认）", "ok");
  } catch (e) {
    S.boardRefUpload = false;
    S.boardRefProgress = null;
    renderCollab();
    toast(e.message, "bad");
  }
}

// 上传图纸/展板参考图：单张或批量拆出版式草案后挂成待确认节点，确认后才进模板库
async function uploadTplDraft(files, name) {
  if (!S.currentId) return;
  if (S.boardTplUpload) return;
  const { list, error } = pickImages(files);
  if (error) return toast(error, "bad");
  if (list.length > 4) return toast("模板草案一次最多 4 张，请分批上传", "bad");
  S.boardTplUpload = true;
  S.boardTplProgress = { done: 0, total: list.length };
  renderCollab();
  try {
    const images = [];
    for (const file of list) {
      images.push({ image_data: await readImageFile(file), filename: file.name });
      S.boardTplProgress = { done: images.length, total: list.length };
      renderCollab();
    }
    const body = images.length === 1
      ? { image_data: images[0].image_data, filename: images[0].filename, name }
      : { images, name };
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/tpldrafts`, { method: "POST", body });
    applyBoard(data);
    S.boardTplUpload = false;
    S.boardTplProgress = null;
    await refreshAssetPanel();
    if (data.batch) {
      toast(`已拆出 ${data.ok_count} 份模板草案（AI 建议，待确认）`, "ok");
      if (data.fail_count) toast(`有 ${data.fail_count} 张失败：${data.errors[0].filename}`, "bad");
      return;
    }
    const cardId = (data.card || {}).id || "";
    if (cardId) focusCard(cardId);
    toast("已拆出模板草案（AI 建议，待确认）", "ok");
  } catch (e) {
    S.boardTplUpload = false;
    S.boardTplProgress = null;
    renderCollab();
    toast(e.message, "bad");
  }
}

async function askBoardCard(cid) {
  if (S.boardAsk[cid]) return;
  S.boardAsk[cid] = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/ask`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    S.boardAsk[cid] = false;
    renderCollab();
    const cardEl = document.querySelector(`[data-bd-card="${cid}"]`);
    if (cardEl) cardEl.scrollIntoView({ block: "nearest", inline: "nearest" });
    const refCount = ((data.card || {}).reference_titles || []).length;
    toast(refCount ? `AI 已回应，已带入 ${refCount} 条参考（待您确认）` : "AI 已回应（AI 建议，待您确认）", "ok");
  } catch (e) {
    S.boardAsk[cid] = false;
    renderCollab();
    toast(e.message, "bad");
  }
}

function bindBoardPointer() {
  // 触屏：两指捏合缩放、两指一起移动画布；单指上下滑交给页面滚动（见 board_mobile.css 的 touch-action）
  const pts = new Map();

  const startPinch = () => {
    const p = [...pts.values()];
    const d0 = Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) || 1;
    S.boardDrag = {
      mode: "pinch", d0,
      cx: (p[0].x + p[1].x) / 2, cy: (p[0].y + p[1].y) / 2,
      z0: S.boardView.z, tx0: S.boardView.tx, ty0: S.boardView.ty,
    };
    const stageEl = $("#board-stage");
    if (stageEl) stageEl.classList.add("panning");
  };

  window.addEventListener("pointerdown", (ev) => {
    if (ev.pointerType === "mouse") return;
    const stageEl = $("#board-stage");
    if (!stageEl || !stageEl.contains(ev.target)) return;
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (pts.size >= 2) startPinch();
  });

  window.addEventListener("pointermove", (ev) => {
    if (!pts.has(ev.pointerId)) return;
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const d = S.boardDrag;
    if (!d || d.mode !== "pinch" || pts.size < 2) return;
    const p = [...pts.values()];
    const dist = Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) || 1;
    const stageEl = $("#board-stage");
    const rect = stageEl ? stageEl.getBoundingClientRect() : { left: 0, top: 0 };
    const z = Math.max(0.4, Math.min(2.2, Math.round(d.z0 * (dist / d.d0) * 100) / 100));
    const wx = (d.cx - rect.left - d.tx0) / d.z0;  // 起始中点下的世界坐标，缩放时钉住它
    const wy = (d.cy - rect.top - d.ty0) / d.z0;
    S.boardView.z = z;
    S.boardView.tx = (p[0].x + p[1].x) / 2 - rect.left - wx * z;
    S.boardView.ty = (p[0].y + p[1].y) / 2 - rect.top - wy * z;
    applyBoardView();
  });

  const endPointer = (ev) => {
    if (!pts.has(ev.pointerId)) return;
    pts.delete(ev.pointerId);
    const d = S.boardDrag;
    if (!d || d.mode !== "pinch") return;
    if (pts.size) {
      // 抬起一根手指：剩下的那根接着平移，画面不会突然卡住
      const p = [...pts.values()][0];
      S.boardDrag = { mode: "pan", sx: p.x, sy: p.y, tx: S.boardView.tx, ty: S.boardView.ty };
    } else {
      S.boardDrag = null;
      const stageEl = $("#board-stage");
      if (stageEl) stageEl.classList.remove("panning");
    }
  };
  window.addEventListener("pointerup", endPointer);
  window.addEventListener("pointercancel", endPointer);

  window.addEventListener("pointermove", (ev) => {
    const d = S.boardDrag;
    if (!d) return;
    const dx = ev.clientX - d.sx;
    const dy = ev.clientY - d.sy;
    if (d.mode === "pan") {
      if (d.pid != null && ev.pointerId !== d.pid) return;  // 只跟按下的那根手指，别被第二根手指带跑
      if (d.narrow) {
        // 手机上：竖向为主 → 滚页面；横向为主 → 只平移画布；双指仍是缩放 + 自由移动
        if (!d.scroll && Math.abs(dy) < 10 && Math.abs(dx) < 10) return;
        if (!d.scroll && Math.abs(dy) > Math.abs(dx)) d.scroll = true;
        if (d.scroll) {
          window.scrollBy(0, -(ev.clientY - d.ly));
          d.ly = ev.clientY;
          return;
        }
        S.boardView.tx = d.tx + dx;
        applyBoardView();
        return;
      }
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
    if (Math.abs(d.nx - d.x) > 3 || Math.abs(d.ny - d.y) > 3) S.boardDragMoved = Date.now();
    if (d.el) { d.el.dataset.x = String(d.nx); d.el.dataset.y = String(d.ny); }
    if (!S.currentId) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/positions`, {
        method: "POST", body: { positions: { [d.id]: { x: d.nx, y: d.ny } } },
      });
      if (Array.isArray(data.cards)) {
        const moved = data.cards;
        // 只同步坐标，避免覆盖正在编辑的内容
        moved.forEach((mc) => {
          const cur = (S.board || []).find((c) => c.id === mc.id);
          if (cur) { cur.x = mc.x; cur.y = mc.y; }
        });
      }
      if (Array.isArray(data.zones)) { S.boardZones = data.zones; renderZones(); }
    } catch (e) { toast(e.message, "bad"); }
  });
}

export { applyBoard, applyBoardView, askBoardCard, bindBoardPointer, branchCandidate, citeAsset, drawBoardLines, loadBoard, loadBoardAssets, loadBoardOutputs, loadBoardPlugins, loadBoardProject, openAssets, openCompare, openLineage, renderBoardCard, renderCollab };
