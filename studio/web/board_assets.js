// 资产面板：知识/模板/技能/插件/参考图可点击或拖入画布；插件形成可运行节点。

import { $, S, esc } from "./core.js";

const KINDS = [
  { key: "knowledge", label: "知识库", empty: "知识库还没有条目" },
  { key: "templates", label: "模板", empty: "还没有已确认的模板" },
  { key: "skills", label: "技能", empty: "还没有可用技能" },
  { key: "plugins", label: "插件", empty: "还没有已启用且健康的插件" },
  { key: "outputs", label: "成果", empty: "这个项目还没有可挂的成果" },
  { key: "refcards", label: "参考图", empty: "这个项目还没有解读卡，上传一张草图或参考图即可生成" },
  { key: "tpldrafts", label: "模板草案", empty: "没有待确认的模板草案，上传一张图纸或展板参考图即可拆解" },
];
const REF_KINDS = {
  knowledge: "knowledge", templates: "template", skills: "skill",
  plugins: "plugin", outputs: "output", refcards: "refcard", tpldrafts: "tpldraft",
};
const DRAG_TYPE = "application/x-kbitai-asset";

function assetItem(kind, item) {
  const action = kind === "plugins" ? "添加插件节点" : kind === "templates" ? "添加模板节点"
    : kind === "skills" ? "添加技能节点" : kind === "outputs" ? "添加成果节点"
      : kind === "refcards" || kind === "tpldrafts" ? (item.in_board ? "已在画布" : "挂到画布") : "引用到画布";
  const disabled = (kind === "refcards" || kind === "tpldrafts") && item.in_board;
  return `<div class="basset-item" draggable="${disabled ? "false" : "true"}" title="拖到画布，或点击按钮添加"
    data-asset-kind="${esc(kind)}" data-asset-id="${esc(item.id)}"
    data-asset-title="${esc(item.title)}" data-asset-text="${esc(item.summary || item.title)}">
    <b>${esc(item.title)}</b>
    ${item.category ? `<span class="chip slate">${esc(item.category)}</span>` : ""}
    <span class="basset-brief">${esc(item.summary || "")}</span>
    <button class="btn" data-asset-cite="${esc(kind)}" data-asset-cid="${esc(item.id)}" ${disabled ? "disabled" : ""}>${action}</button>
  </div>`;
}

// 参考图上传表单：选图（可多选）→AI 解读→生成待确认节点；无看图模型时退回空白卡手动填写。
function refcardUploadHtml() {
  if (S.boardRefUpload) {
    const p = S.boardRefProgress || { done: 0, total: 0 };
    return `<div class="hint" style="padding:12px 15px">图片解读中…（${p.done}/${p.total}）</div>`;
  }
  return `<div class="kb-form" style="padding:10px 15px;border-bottom:1px solid var(--line)">
    <label class="wide">上传草图 / 参考图（JPG / PNG / WebP，10MB 以内，可多选，一次最多 6 张）
      <input class="input" type="file" id="bd-ref-upload" accept="image/png,image/jpeg,image/webp" multiple />
    </label>
    <label>图片类型
      <select class="select" id="bd-ref-kind">
        <option value="参考图">参考图</option>
        <option value="草图">草图</option>
        <option value="成果图">当前成果图</option>
      </select>
    </label>
    <label>名称（单张，可选）<input class="input" id="bd-ref-title" maxlength="80" placeholder="例如：黄昏院落参考" /></label>
    <label>补充说明（可选）<input class="input" id="bd-ref-notes" maxlength="200" placeholder="例如：只借鉴材质与灯光" /></label>
  </div>`;
}

// 模板草案上传：图纸/展板参考图拆出版式草案后挂成待确认节点（可多选）。
function tpldraftUploadHtml() {
  if (S.boardTplUpload) {
    const p = S.boardTplProgress || { done: 0, total: 0 };
    return `<div class="hint" style="padding:12px 15px">版式拆解中…（${p.done}/${p.total}）</div>`;
  }
  return `<div class="kb-form" style="padding:10px 15px;border-bottom:1px solid var(--line)">
    <label class="wide">上传图纸 / 展板参考图（JPG / PNG / WebP，10MB 以内，可多选，一次最多 4 张）
      <input class="input" type="file" id="bd-tpl-upload" accept="image/png,image/jpeg,image/webp" multiple />
    </label>
    <label>草案名称（单张，可选）<input class="input" id="bd-tpl-name" maxlength="80" placeholder="例如：左图右文展板" /></label>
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
      <span class="hint">拖入知识、模板、模板草案、成果、参考图、技能或插件；模板、技能与插件可手动运行</span>
      <button class="btn ghost" id="btn-bassets-close">关闭</button>
    </header>
    <div class="bassets-tabs">${tabs}</div>
    ${kind === "refcards" ? refcardUploadHtml() : kind === "tpldrafts" ? tpldraftUploadHtml() : ""}
    <div class="bassets-list">${list}</div>
  </section>`;
}

function citeRow(row, onCite, pos) {
  onCite(REF_KINDS[row.dataset.assetKind], row.dataset.assetId, row.dataset.assetTitle, row.dataset.assetText, pos);
}

function bindAssets(onChange, onCite, onUpload, onUploadTpl) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const close = $("#btn-bassets-close");
  if (close) close.addEventListener("click", () => { S.boardAssetsOpen = false; repaint(); });
  const uploadTpl = $("#bd-tpl-upload");
  if (uploadTpl && typeof onUploadTpl === "function") {
    uploadTpl.addEventListener("change", () => {
      const list = uploadTpl.files || [];
      if (!list.length) return;
      const nameEl = $("#bd-tpl-name");
      onUploadTpl(list, nameEl ? nameEl.value.trim() : "");
    });
  }
  const upload = $("#bd-ref-upload");
  if (upload && typeof onUpload === "function") {
    upload.addEventListener("change", () => {
      const list = upload.files || [];
      if (!list.length) return;
      const kindEl = $("#bd-ref-kind");
      const titleEl = $("#bd-ref-title");
      const notesEl = $("#bd-ref-notes");
      onUpload(list, kindEl ? kindEl.value : "参考图", titleEl ? titleEl.value.trim() : "",
        notesEl ? notesEl.value.trim() : "");
    });
  }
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
