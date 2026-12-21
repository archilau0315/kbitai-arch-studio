// 缩略图导航：画布左下角一张小地图，画出所有卡片与当前视口框，点击/拖动即可跳转。

import { $, S } from "./core.js";

const MINI_W = 196;
const TONE = { image: "img", opinion: "op", reply: "rp", plugin: "pl", group: "grp" };

function stageOf() {
  return $("#board-stage");
}

// 卡片在小地图里的矩形（世界坐标 + 颜色分类）
function rects() {
  const stage = stageOf();
  if (!stage) return [];
  const out = [];
  stage.querySelectorAll("[data-bd-card]").forEach((el) => {
    if (el.offsetParent === null) return;
    const kind = (el.className.match(/\b(image|opinion|reply|plugin)\b/) || [])[1] || "other";
    out.push({ x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight, t: TONE[kind] || "ot" });
  });
  stage.querySelectorAll("[data-bg]").forEach((el) => {
    out.push({ x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight, t: "grp" });
  });
  return out;
}

function bounds(list) {
  const x0 = Math.min(...list.map((r) => r.x));
  const y0 = Math.min(...list.map((r) => r.y));
  const x1 = Math.max(...list.map((r) => r.x + r.w));
  const y1 = Math.max(...list.map((r) => r.y + r.h));
  return { x: x0, y: y0, w: Math.max(240, x1 - x0), h: Math.max(160, y1 - y0) };
}

// 内容范围与当前视口合并，保证视口框始终落在小地图里
function union(a, b) {
  const x0 = Math.min(a.x, b.x);
  const y0 = Math.min(a.y, b.y);
  const x1 = Math.max(a.x + a.w, b.x + b.w);
  const y1 = Math.max(a.y + a.h, b.y + b.h);
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}

function boardMiniHtml() {
  if (!S.boardMini) return "";
  return `<div class="bmini" id="board-mini" aria-label="缩略图导航">
    <div class="bmini-head"><span>缩略图</span><em>点或拖动可跳转</em><button class="bmini-btn" id="btn-bmini-close">隐藏</button></div>
    <div class="bmini-body" id="board-mini-body"></div>
  </div>`;
}

// 当前视口对应的世界矩形
function viewportWorld() {
  const stage = stageOf();
  const z = S.boardView.z || 1;
  return { x: -S.boardView.tx / z, y: -S.boardView.ty / z, w: (stage ? stage.clientWidth : 800) / z, h: (stage ? stage.clientHeight : 600) / z };
}

function paint() {
  const body = $("#board-mini-body");
  const stage = stageOf();
  if (!body || !stage) return;
  const list = rects();
  if (!list.length) {
    body.style.height = "64px";
    body.innerHTML = `<span class="bmini-empty">画布还没有卡片</span>`;
    return;
  }
  const v = viewportWorld();
  const b = union(bounds(list), v);
  const h = Math.max(70, Math.min(MINI_W, Math.round(MINI_W * (b.h / b.w))));
  const s = Math.min((MINI_W - 8) / b.w, (h - 8) / b.h);
  body.style.height = `${h}px`;
  const px = (v2) => Math.round((v2 - b.x) * s) + 4;
  const size = (v2) => Math.max(3, Math.round(v2 * s));
  const cards = list.map((r) => `<i class="bmini-card ${r.t}" style="left:${px(r.x)}px;top:${px(r.y)}px;width:${size(r.w)}px;height:${size(r.h)}px"></i>`).join("");
  const vp = `<b class="bmini-vp" id="bmini-vp" style="left:${px(v.x)}px;top:${px(v.y)}px;width:${size(v.w)}px;height:${size(v.h)}px"></b>`;
  S.boardMiniMap = { b, s, h, w: MINI_W };
  body.innerHTML = cards + vp;
}

// 原地更新视口框（不重画小地图，避免拖动时比例来回跳）
function syncVp() {
  const vp = $("#bmini-vp");
  const m = S.boardMiniMap;
  if (!vp || !m) return;
  const v = viewportWorld();
  vp.style.left = `${Math.round((v.x - m.b.x) * m.s) + 4}px`;
  vp.style.top = `${Math.round((v.y - m.b.y) * m.s) + 4}px`;
  vp.style.width = `${Math.max(6, Math.round(v.w * m.s))}px`;
  vp.style.height = `${Math.max(6, Math.round(v.h * m.s))}px`;
}

// 平移画布：把某个世界坐标点放到视口中心
function jumpTo(wx, wy) {
  const stage = stageOf();
  if (!stage) return;
  const z = S.boardView.z || 1;
  S.boardView.tx = Math.round(stage.clientWidth / 2 - wx * z);
  S.boardView.ty = Math.round(stage.clientHeight / 2 - wy * z);
  const world = $("#board-world");
  if (world) world.style.transform = `translate(${S.boardView.tx}px, ${S.boardView.ty}px) scale(${z})`;
  syncVp();
}

function toWorld(ev, body) {
  const m = S.boardMiniMap;
  if (!m) return null;
  const r = body.getBoundingClientRect();
  return { x: m.b.x + (ev.clientX - r.left - 4) / m.s, y: m.b.y + (ev.clientY - r.top - 4) / m.s };
}

function bindDrag(body) {
  body.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    ev.stopPropagation();
    ev.preventDefault();
    const move = (e) => {
      const p = toWorld(e, body);
      if (p) jumpTo(p.x, p.y);
    };
    move(ev);
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      paint(); // 松手后重算地图范围，让视口框回到可见区域
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
}

// 画布平移/缩放后只更新视口框，不重画整张缩略图
let syncBound = false;
function bindSync() {
  if (syncBound) return;
  syncBound = true;
  window.addEventListener("wheel", syncVp, { passive: true });
  window.addEventListener("pointermove", syncVp, { passive: true });
  window.addEventListener("pointerup", syncVp, { passive: true });
}

// 底部固定输入条会浮在画布上方：把小地图抬到它上面，避免被遮住点不到
function fitBottom() {
  const box = $("#board-mini");
  const stage = stageOf();
  if (!box || !stage) return;
  const sr = stage.getBoundingClientRect();
  const dock = document.querySelector(".ask-dock");
  const limit = dock ? dock.getBoundingClientRect().top - 8 : window.innerHeight - 8;
  const over = Math.round(sr.bottom - limit);
  const maxShift = Math.max(10, Math.round(sr.height * 0.35));
  box.style.bottom = `${Math.max(10, Math.min(maxShift, over + 8))}px`;
}

function bindMini(onChange) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const btn = $("#btn-bd-mini");
  if (btn) btn.addEventListener("click", () => { S.boardMini = !S.boardMini; repaint(); });
  const close = $("#btn-bmini-close");
  if (close) close.addEventListener("click", () => { S.boardMini = false; repaint(); });
  bindSync();
  const body = $("#board-mini-body");
  if (!body) return;
  bindDrag(body);
  paint();
  fitBottom();
  window.addEventListener("resize", fitBottom, { passive: true });
  window.addEventListener("scroll", fitBottom, { passive: true });
}

export { bindMini, boardMiniHtml };
