// 圈选图纸局部批注：在图片卡上拖出矩形，就地写意见；区域随意见卡保存，AI 只针对这一块回应。

import { S, api, toast } from "./core.js";
import { applyBoard } from "./board.js";
import { redrawRegion } from "./board_redraw.js";

let bound = false;

// 把圈住的一块裁出来单独成图（后端生成 SVG，原图不改），可继续在这张放大图上圈选
async function zoomRegion(cardId, region, render) {
  if (!S.currentId || !cardId || !region) return;
  S.boardComposeBusy = true;
  render();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cardId)}/zoom`, {
      method: "POST", body: { region },
    });
    applyBoard(data);
    S.boardComposeBusy = false;
    S.boardCompose = null;
    render();
    toast("已在右侧生成局部放大卡，原图未改动", "ok");
  } catch (e) {
    S.boardComposeBusy = false;
    render();
    toast(e.message, "bad");
  }
}

function enterPick(id, render) {
  const card = (S.board || []).find((c) => c.id === id) || {};
  S.boardRegion = {
    id, title: card.title || card.ref_title || "图片", url: card.image_url || "",
    x: Number(card.x) || 0, y: Number(card.y) || 0, w: Number(card.w) || 420,
  };
  S.boardCompose = null;
  render();
  toast("请在图上拖出要圈的区域", "ok");
}

function leavePick(render) {
  S.boardRegion = null;
  render();
}

function openComposer(region, render) {
  const src = S.boardRegion || {};
  S.boardRegion = null;
  S.boardCompose = {
    x: Math.round((src.x || 0) + (src.w || 420) + 24),
    y: Math.round(src.y || 0),
    text: "", role_id: "",
    region, region_of: src.id, region_title: src.title || "",
  };
  render();
  const box = document.querySelector("[data-bd-compose-text]");
  if (box) box.focus();
}

// 在图片上拖选：直接改小方框的像素位置，松手后换算成 0~1 的相对坐标
function beginDrag(ev, img, render) {
  const rect = img.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const box = img.parentElement.querySelector("[data-bd-pick-box]");
  const startX = Math.max(0, Math.min(rect.width, ev.clientX - rect.left));
  const startY = Math.max(0, Math.min(rect.height, ev.clientY - rect.top));
  let moved = false;
  const clampX = (v) => Math.max(0, Math.min(rect.width, v - rect.left));
  const clampY = (v) => Math.max(0, Math.min(rect.height, v - rect.top));
  const draw = (cx, cy) => {
    const left = Math.min(startX, cx);
    const top = Math.min(startY, cy);
    const w = Math.abs(cx - startX);
    const h = Math.abs(cy - startY);
    if (box) {
      box.style.display = "block";
      box.style.left = left + "px";
      box.style.top = top + "px";
      box.style.width = w + "px";
      box.style.height = h + "px";
    }
    moved = moved || w > 4 || h > 4;
  };
  const move = (e) => draw(clampX(e.clientX), clampY(e.clientY));
  draw(startX, startY);
  const up = (e) => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    if (!moved) {
      if (box) box.style.display = "none";
      return;
    }
    const cx = clampX(e.clientX);
    const cy = clampY(e.clientY);
    const region = {
      x: +(Math.min(startX, cx) / rect.width).toFixed(3),
      y: +(Math.min(startY, cy) / rect.height).toFixed(3),
      w: +(Math.abs(cx - startX) / rect.width).toFixed(3),
      h: +(Math.abs(cy - startY) / rect.height).toFixed(3),
    };
    if (region.w < 0.03 || region.h < 0.03) {
      if (box) box.style.display = "none";
      toast("圈得太小，请拖出稍大一点的区域", "bad");
      return;
    }
    openComposer(region, render);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

function bindRegion(render) {
  const view = document.getElementById("view");
  if (!view || bound) return;
  bound = true;
  view.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-bd-region]");
    if (btn) {
      ev.preventDefault();
      enterPick(btn.dataset.bdRegion, render);
      return;
    }
    if (ev.target.closest("[data-bd-region-cancel]")) {
      ev.preventDefault();
      leavePick(render);
      return;
    }
    const zoomBtn = ev.target.closest("[data-bd-zoom-from]");
    if (zoomBtn) {
      ev.preventDefault();
      const card = (S.board || []).find((c) => c.id === zoomBtn.dataset.bdZoomFrom) || {};
      zoomRegion(card.region_of || card.id, card.region, render);
      return;
    }
    // 圈注卡上直接重绘这一块：用这条意见的正文当“要怎么改”
    const redrawBtn = ev.target.closest("[data-bd-redraw-from]");
    if (redrawBtn) {
      ev.preventDefault();
      const card = (S.board || []).find((c) => c.id === redrawBtn.dataset.bdRedrawFrom) || {};
      redrawRegion(card.region_of || card.id, card.region, card.text || card.redraw_prompt || "", render);
    }
  });
  view.addEventListener("pointerdown", (ev) => {
    const img = ev.target.closest("[data-bd-pick-img]");
    if (!img) return;
    ev.preventDefault();
    beginDrag(ev, img, render);
  });
}

export { bindRegion, zoomRegion };
