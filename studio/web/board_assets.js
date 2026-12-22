// 资产面板：知识/模板/技能/插件可点击或拖入画布；插件形成可运行节点。

import { $, S, esc } from "./core.js";

const KINDS = [
  { key: "knowledge", label: "知识库", empty: "知识库还没有条目" },
  { key: "templates", label: "模板", empty: "还没有已确认的模板" },
  { key: "skills", label: "技能", empty: "还没有可用技能" },
  { key: "plugins", label: "插件", empty: "还没有已启用且健康的插件" },
  { key: "outputs", label: "成果", empty: "这个项目还没有可挂的成果" },
];
const REF_KINDS = { knowledge: "knowledge", templates: "template", skills: "skill", plugins: "plugin", outputs: "output" };
const DRAG_TYPE = "application/x-kbitai-asset";

function assetItem(kind, item) {
  const action = kind === "plugins" ? "添加插件节点" : kind === "templates" ? "添加模板节点"
    : kind === "skills" ? "添加技能节点" : kind === "outputs" ? "添加成果节点" : "引用到画布";
  return `<div class="basset-item" draggable="true" title="拖到画布，或点击按钮添加"
    data-asset-kind="${esc(kind)}" data-asset-id="${esc(item.id)}"
    data-asset-title="${esc(item.title)}" data-asset-text="${esc(item.summary || item.title)}">
    <b>${esc(item.title)}</b>
    ${item.category ? `<span class="chip slate">${esc(item.category)}</span>` : ""}
    <span class="basset-brief">${esc(item.summary || "")}</span>
    <button class="btn" data-asset-cite="${esc(kind)}" data-asset-cid="${esc(item.id)}">${action}</button>
  </div>`;
}

function boardAssetsHtml() {
  if (!S.boardAssetsOpen) return "";
  const data = S.boardAssetData || {};
  const kind = S.boardAssetKind || "knowledge";
  const tabs = KINDS.map((k) => {
    const count = (data[k.key] || []).length;
    return `<button class="basset-tab ${kind === k.key ? "on" : ""}" data-asset-tab="${k.key}">${k.label}<span class="chip slate">${count}</span></button>`;
  }).join("");
  const items = (data[kind] || []);
  const kindMeta = KINDS.find((k) => k.key === kind) || KINDS[0];
  const list = items.length
    ? items.map((it) => assetItem(kind, it)).join("")
    : `<div class="hint" style="padding:16px;text-align:center">${kindMeta.empty}</div>`;
  return `<section class="bassets" aria-label="资产面板">
    <header class="bassets-bar">
      <b>资产引用</b>
      <span class="hint">拖入知识、模板、成果、技能或插件；模板、技能与插件可手动运行</span>
      <button class="btn ghost" id="btn-bassets-close">关闭</button>
    </header>
    <div class="bassets-tabs">${tabs}</div>
    <div class="bassets-list">${list}</div>
  </section>`;
}

function citeRow(row, onCite, pos) {
  onCite(REF_KINDS[row.dataset.assetKind], row.dataset.assetId, row.dataset.assetTitle, row.dataset.assetText, pos);
}

function bindAssets(onChange, onCite) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const close = $("#btn-bassets-close");
  if (close) close.addEventListener("click", () => { S.boardAssetsOpen = false; repaint(); });
  document.querySelectorAll("[data-asset-tab]").forEach((b) => {
    b.addEventListener("click", () => {
      S.boardAssetKind = b.dataset.assetTab;
      repaint();
    });
  });
  document.querySelectorAll("[data-asset-cite]").forEach((b) => {
    b.addEventListener("click", () => {
      const row = b.closest(".basset-item");
      if (row) citeRow(row, onCite);
    });
  });
  document.querySelectorAll(".basset-item[draggable]").forEach((row) => {
    row.addEventListener("dragstart", (ev) => {
      const payload = {
        kind: REF_KINDS[row.dataset.assetKind], id: row.dataset.assetId,
        title: row.dataset.assetTitle, text: row.dataset.assetText,
      };
      ev.dataTransfer.effectAllowed = "copy";
      ev.dataTransfer.setData(DRAG_TYPE, JSON.stringify(payload));
      row.classList.add("dragging");
    });
    row.addEventListener("dragend", () => row.classList.remove("dragging"));
  });
  const stage = $("#board-stage");
  if (!stage || !S.boardAssetsOpen) return;
  stage.addEventListener("dragover", (ev) => {
    if (ev.target.closest(".bassets") || !Array.from(ev.dataTransfer.types).includes(DRAG_TYPE)) return;
    ev.preventDefault();
    ev.dataTransfer.dropEffect = "copy";
    stage.classList.add("asset-dragover");
  });
  stage.addEventListener("dragleave", (ev) => {
    if (!ev.relatedTarget || !stage.contains(ev.relatedTarget)) stage.classList.remove("asset-dragover");
  });
  stage.addEventListener("drop", (ev) => {
    stage.classList.remove("asset-dragover");
    if (ev.target.closest(".bassets") || !Array.from(ev.dataTransfer.types).includes(DRAG_TYPE)) return;
    ev.preventDefault();
    let item;
    try { item = JSON.parse(ev.dataTransfer.getData(DRAG_TYPE)); } catch (e) { return; }
    const rect = stage.getBoundingClientRect();
    const pos = {
      x: Math.max(0, Math.round((ev.clientX - rect.left - S.boardView.tx) / S.boardView.z - 146)),
      y: Math.max(0, Math.round((ev.clientY - rect.top - S.boardView.ty) / S.boardView.z - 30)),
    };
    onCite(item.kind, item.id, item.title, item.text, pos);
  });
}

export { boardAssetsHtml, bindAssets };
