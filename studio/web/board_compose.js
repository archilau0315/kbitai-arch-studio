// 画布就地提意见：双击 / 右键空白处，就在鼠标位置写意见；可选 AI 员工、可同时存为长期约束。

import { S, api, esc, toast } from "./core.js";
import { applyBoard, askBoardCard } from "./board.js";
import { regionPhrase } from "./board_card.js";
import { zoomRegion } from "./board_region.js";
import { redrawRegion } from "./board_redraw.js";

const MAX = 1500;
let delegateBound = false;

function stageEl() {
  return document.getElementById("board-stage");
}

// 屏幕坐标 → 画布世界坐标（跟随当前平移与缩放）
function worldPoint(stage, ev) {
  const rect = stage.getBoundingClientRect();
  const v = S.boardView || { tx: 40, ty: 40, z: 1 };
  return {
    x: Math.max(0, Math.round((ev.clientX - rect.left - v.tx) / v.z)),
    y: Math.max(0, Math.round((ev.clientY - rect.top - v.ty) / v.z)),
  };
}

function openAt(point, render) {
  S.boardCompose = { x: point.x, y: point.y, text: "", role_id: "" };
  S.boardDrag = null;
  S.boardDragMoved = 0;
  render();
  const box = document.querySelector("[data-bd-compose-text]");
  if (box) {
    box.focus();
    box.setSelectionRange(0, 0);
  }
}

function close(render) {
  S.boardCompose = null;
  render();
}

function boardComposeHtml() {
  const c = S.boardCompose;
  if (!c) return "";
  const roles = (S.roles || []).map((r) => `<option value="${esc(r.id)}">${esc(r.name)}</option>`).join("");
  const regionLine = c.region
    ? `<div class="bcompose-region"><span>已圈选：</span>《${esc(c.region_title || "")}》 <span>${esc(regionPhrase(c.region))}</span></div>`
    : "";
  return `<div class="bcompose" data-bd-compose style="left:${c.x}px;top:${c.y}px">
    <div class="bcompose-h"><b>在这里提意见</b><span class="hint">${c.x}, ${c.y}</span>
      <button class="btn ghost" data-bd-compose-close="1">取消</button></div>
    ${regionLine}
    <textarea class="textarea" data-bd-compose-text maxlength="${MAX}"
      placeholder="写出您的意见、修改要求或约束…">${esc(c.text || "")}</textarea>
    <div class="bcompose-row">
      <select class="select" data-bd-compose-role><option value="">自动匹配 AI 员工</option>${roles}</select>
      <label class="bcompose-check"><input type="checkbox" data-bd-compose-intent /> 同时存为长期约束</label>
      <label class="bcompose-check"><input type="checkbox" data-bd-compose-ask checked /> 保存后请 AI 回应</label>
    </div>
    <div class="bcompose-foot">
      <span class="hint">AI 回应标为“AI 建议（待确认）”，需您确认后才生效，不会自动改成果。</span>
      ${c.region ? `<button class="btn" data-bd-compose-zoom="1" ${S.boardComposeBusy ? "disabled" : ""}>放大这一块</button>
      <button class="btn" data-bd-compose-redraw="1" ${S.boardComposeBusy ? "disabled" : ""}>重绘这一块</button>` : ""}
      <button class="btn primary" data-bd-compose-save="1" ${S.boardComposeBusy ? "disabled" : ""}>${S.boardComposeBusy ? "保存中…" : "保存意见卡"}</button>
    </div>
  </div>`;
}

async function save(render) {
  if (!S.currentId || S.boardComposeBusy) return;
  const c = S.boardCompose || { x: 120, y: 120 };
  const box = document.querySelector("[data-bd-compose-text]");
  const text = ((box && box.value) || "").trim();
  if (!text) return toast("请先写下您的意见或修改要求", "bad");
  const roleSel = document.querySelector("[data-bd-compose-role]");
  const intentBox = document.querySelector("[data-bd-compose-intent]");
  const askBox = document.querySelector("[data-bd-compose-ask]");
  const asConstraint = !!(intentBox && intentBox.checked);
  const wantAsk = !!(askBox && askBox.checked);
  const ref = S.boardRef || {};
  S.boardComposeBusy = true;
  render();
  try {
    const body = {
      text, role_id: (roleSel && roleSel.value) || "", x: c.x, y: c.y,
      ref_rel: c.region ? "" : ref.rel || "", ref_title: c.region ? "" : ref.title || "",
      as_constraint: asConstraint,
    };
    if (c.region) {
      body.region = c.region;
      body.region_of = c.region_of || "";
    }
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards`, { method: "POST", body });
    applyBoard(data);
    S.boardComposeBusy = false;
    S.boardCompose = null;
    const cardId = (data.card || {}).id || "";
    render();
    toast(c.region ? "已把这条意见圈注到图上的这块区域" : asConstraint
      ? "已在原位置生成意见卡，并记为长期约束（AI 后续必须遵守）" : "已在原位置生成意见卡", "ok");
    if (wantAsk && cardId) await askBoardCard(cardId);
  } catch (e) {
    S.boardComposeBusy = false;
    render();
    toast(e.message, "bad");
  }
}

function bindCompose(render) {
  // 双击 / 右键：绑在稳定的 #view 上，卡片重画后依然有效
  const view = document.getElementById("view");
  if (view && !delegateBound) {
    delegateBound = true;
    const hitBlank = (ev) => {
      if (!ev.target.closest || !ev.target.closest("#board-stage")) return null;
      if (ev.target.closest("[data-bd-card], .bcompose, button, input, textarea, select, a")) return null;
      return stageEl();
    };
    view.addEventListener("dblclick", (ev) => {
      const stage = hitBlank(ev);
      if (!stage) return;
      ev.preventDefault();
      openAt(worldPoint(stage, ev), render);
    });
    view.addEventListener("contextmenu", (ev) => {
      const stage = hitBlank(ev);
      if (!stage) return;
      ev.preventDefault();
      openAt(worldPoint(stage, ev), render);
    });
  }
  const toolsBtn = document.getElementById("btn-bd-compose");
  if (toolsBtn) toolsBtn.addEventListener("click", () => {
    const stage = stageEl();
    if (!stage) return;
    const rect = stage.getBoundingClientRect();
    const v = S.boardView || { tx: 40, ty: 40, z: 1 };
    openAt({
      x: Math.max(0, Math.round((rect.width / 2 - 160 - v.tx) / v.z)),
      y: Math.max(0, Math.round((rect.height / 2 - 120 - v.ty) / v.z)),
    }, render);
  });
  const closeBtn = document.querySelector("[data-bd-compose-close]");
  if (closeBtn) closeBtn.addEventListener("click", () => close(render));
  const saveBtn = document.querySelector("[data-bd-compose-save]");
  if (saveBtn) saveBtn.addEventListener("click", () => save(render));
  const zoomBtn = document.querySelector("[data-bd-compose-zoom]");
  if (zoomBtn) zoomBtn.addEventListener("click", () => {
    const c = S.boardCompose || {};
    if (c.region) zoomRegion(c.region_of, c.region, render);
  });
  // 重绘这一块：直接用气泡里写的意见当“要怎么改”
  const redrawBtn = document.querySelector("[data-bd-compose-redraw]");
  if (redrawBtn) redrawBtn.addEventListener("click", () => {
    const c = S.boardCompose || {};
    const box = document.querySelector("[data-bd-compose-text]");
    if (c.region) redrawRegion(c.region_of, c.region, (box && box.value) || "", render);
  });
  const box = document.querySelector("[data-bd-compose-text]");
  if (box) box.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") close(render);
    if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) save(render);
  });
}

export { bindCompose, boardComposeHtml };
