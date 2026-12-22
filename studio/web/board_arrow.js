// 画布箭头：从一张卡拉一条箭头指向另一张卡，只表达关系，不改任何卡片内容。

import { S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";

let bound = false;

function cardBox(id) {
  const el = document.querySelector(`[data-bd-card="${id}"]`);
  if (!el) return null;
  return { x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight };
}

function arrowPath(a) {
  const from = cardBox(a.from_id);
  const to = cardBox(a.to_id);
  if (!from || !to) return "";
  const rightward = to.x + to.w / 2 >= from.x + from.w / 2;
  const x1 = rightward ? from.x + from.w : from.x;
  const x2 = rightward ? to.x : to.x + to.w;
  const y1 = from.y + 34;
  const y2 = to.y + 34;
  const mid = (x1 + x2) / 2;
  return `<path d="M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}" fill="none"
    stroke="#8a6f52" stroke-width="2.2" marker-end="url(#bd-arrow-head)"
    data-bd-arrow="${esc(a.id)}"><title>${esc(a.label || "箭头指向")}</title></path>`;
}

function arrowPaths() {
  const arrows = S.boardArrows || [];
  if (!arrows.length) return "";
  const defs = `<defs><marker id="bd-arrow-head" viewBox="0 0 10 10" refX="9" refY="5"
    markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M 0 0 L 10 5 L 0 10 z" fill="#8a6f52" /></marker></defs>`;
  return defs + arrows.map(arrowPath).join("");
}

function arrowModeHtml() {
  const fromId = S.boardArrowFrom;
  if (!fromId) return "";
  const card = (S.board || []).find((c) => c.id === fromId) || {};
  const name = String(card.title || card.text || "当前卡片").slice(0, 24);
  return `<div class="board-arrow-mode">
    <span>箭头模式：点击要指向的卡片</span>
    <span class="hint">起点：${esc(name)}</span>
    <button class="btn ghost" data-bd-arrow-cancel="1">取消</button>
  </div>`;
}

async function connect(fromId, toId, render) {
  if (!S.currentId) return;
  if (!toId || toId === fromId) {
    toast("不能指向自己", "bad");
    return;
  }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/arrows`, {
      method: "POST", body: { from_id: fromId, to_id: toId },
    });
    S.boardArrows = data.arrows || S.boardArrows;
    S.boardArrowFrom = "";
    render();
    toast(data.existed ? "这条箭头已存在" : "箭头已连到这张卡", data.existed ? "bad" : "ok");
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function removeArrow(arrowId, render) {
  if (!S.currentId) return;
  if (!window.confirm(tx("删除这条箭头？只移除这条连线，不改任何卡片内容。"))) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/arrows/${encodeURIComponent(arrowId)}`, {
      method: "DELETE",
    });
    S.boardArrows = data.arrows || [];
    render();
    toast("箭头已删除", "ok");
  } catch (e) {
    toast(e.message, "bad");
  }
}

function cancelMode(render) {
  S.boardArrowFrom = "";
  render();
}

function bindArrows(render) {
  const view = document.getElementById("view");
  if (!view || bound) return;
  bound = true;
  view.addEventListener("click", (ev) => {
    const startBtn = ev.target.closest("[data-bd-arrow-from]");
    if (startBtn) {
      ev.preventDefault();
      S.boardArrowFrom = startBtn.dataset.bdArrowFrom;
      S.boardCtx = S.boardArrowFrom;
      render();
      toast("请点击要指向的卡片", "ok");
      return;
    }
    if (ev.target.closest("[data-bd-arrow-cancel]")) {
      ev.preventDefault();
      cancelMode(render);
      return;
    }
    const path = ev.target.closest("[data-bd-arrow]");
    if (path) {
      ev.preventDefault();
      removeArrow(path.dataset.bdArrow, render);
      return;
    }
    if (!S.boardArrowFrom) return;
    const cardEl = ev.target.closest("[data-bd-card]");
    if (!cardEl) return;
    ev.preventDefault();
    connect(S.boardArrowFrom, cardEl.dataset.bdCard, render);
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && S.boardArrowFrom) cancelMode(render);
  });
}

export { arrowModeHtml, arrowPaths, bindArrows };
