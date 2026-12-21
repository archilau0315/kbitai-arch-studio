// 画布框选与分组：Shift + 拖动（或打开“框选”开关）框住多张卡片，再一键归组。
// 分组只存位置、尺寸和成员 id，卡片内容与坐标仍由卡片自己保存。

import { $, $$, S, api, esc, toast } from "./core.js";

let repaintFn = null;
let marqueeBound = false;

function groups() {
  return (S.board || []).filter((c) => c.type === "group");
}

function groupOf(cardId) {
  return groups().find((g) => (g.members || []).includes(cardId)) || null;
}

function groupLayerHtml() {
  return groups().map((g) => {
    const h = g.collapsed ? 44 : Number(g.h) || 300;
    return `<div class="bgroup${g.collapsed ? " collapsed" : ""}" data-bg="${esc(g.id)}" style="left:${Number(g.x) || 0}px;top:${Number(g.y) || 0}px;width:${Number(g.w) || 400}px;height:${h}px">
      <div class="bgroup-head" data-bg-drag="${esc(g.id)}" title="按住这里可整组拖动">
        <span class="bgroup-name">${esc(g.title)}</span>
        <em>${(g.members || []).length} 张</em>
        <button class="bgroup-btn" data-bg-collapse="${esc(g.id)}">${g.collapsed ? "展开" : "收起"}</button>
        <button class="bgroup-btn" data-bg-del="${esc(g.id)}">解散</button>
      </div>
    </div>`;
  }).join("");
}

function boardBatchHtml() {
  const n = (S.boardPick || []).length;
  if (!n) return "";
  return `<div class="bbatch" id="board-batch">
    <b>已选 ${n} 张卡片</b>
    <button class="btn primary" id="btn-bg-make" ${JOB ? "disabled" : ""}>${JOB ? "处理中…" : "建分组"}</button>
    <button class="btn" id="btn-bg-clear">取消选择</button>
    <span class="hint">Shift + 拖动可框选，点空白处取消</span>
  </div>`;
}

let JOB = false;

// 量出这批卡片在画布世界坐标里的外框（含标题条与内边距）
function boxOf(ids) {
  const els = ids.map((id) => document.querySelector(`[data-bd-card="${id}"]`)).filter(Boolean);
  if (!els.length) return null;
  const x0 = Math.min(...els.map((el) => el.offsetLeft));
  const y0 = Math.min(...els.map((el) => el.offsetTop));
  const x1 = Math.max(...els.map((el) => el.offsetLeft + el.offsetWidth));
  const y1 = Math.max(...els.map((el) => el.offsetTop + el.offsetHeight));
  return { x: Math.max(0, x0 - 16), y: Math.max(0, y0 - 46), w: x1 - x0 + 32, h: y1 - y0 + 62 };
}

function mergeBoard(data) {
  if (!data) return;
  if (Array.isArray(data.cards)) S.board = data.cards;
  if (Array.isArray(data.zones)) S.boardZones = data.zones;
}

function repaint() {
  if (typeof repaintFn === "function") repaintFn();
}

// 框选结果变了要让底部命令条跟着换上下文
function pingSel() {
  window.dispatchEvent(new CustomEvent("kbitai:selchange"));
}

async function call(path, opts, okText) {
  if (!S.currentId || JOB) return null;
  JOB = true;
  repaint();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/${path}`, opts);
    mergeBoard(data);
    if (okText) toast(okText, "ok");
    return data;
  } catch (e) {
    toast(e.message, "bad");
    return null;
  } finally {
    JOB = false;
    repaint();
  }
}

function makeGroup() {
  const ids = S.boardPick || [];
  if (ids.length < 2) { toast("请先框选两张以上卡片", "bad"); return; }
  const box = boxOf(ids);
  if (!box) return;
  call("groups", { method: "POST", body: { ids, title: "", box } }, "已建分组")
    .then((data) => { if (data) S.boardPick = []; repaint(); pingSel(); });
}

// 整组拖动：组框 + 成员卡片一起走，松手一次性存坐标
function dragGroup(gid, ev) {
  const g = groups().find((x) => x.id === gid);
  if (!g) return;
  ev.preventDefault();
  ev.stopPropagation();
  const targets = [{ id: gid, el: document.querySelector(`[data-bg="${gid}"]`), x: Number(g.x) || 0, y: Number(g.y) || 0 }];
  (g.members || []).forEach((mid) => {
    const card = (S.board || []).find((c) => c.id === mid);
    const el = document.querySelector(`[data-bd-card="${mid}"]`);
    if (card && el) targets.push({ id: mid, el, x: Number(card.x) || 0, y: Number(card.y) || 0 });
  });
  const sx = ev.clientX;
  const sy = ev.clientY;
  let dx = 0;
  let dy = 0;
  const onMove = (e) => {
    dx = Math.round((e.clientX - sx) / S.boardView.z);
    dy = Math.round((e.clientY - sy) / S.boardView.z);
    targets.forEach((t) => {
      if (!t.el) return;
      t.el.style.left = `${Math.max(0, t.x + dx)}px`;
      t.el.style.top = `${Math.max(0, t.y + dy)}px`;
    });
  };
  const onUp = async () => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    if (!dx && !dy) return;
    const positions = {};
    targets.forEach((t) => {
      const x = Math.max(0, t.x + dx);
      const y = Math.max(0, t.y + dy);
      positions[t.id] = { x, y };
      const card = (S.board || []).find((c) => c.id === t.id);
      if (card) { card.x = x; card.y = y; }
    });
    try {
      await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/positions`, { method: "POST", body: { positions } });
    } catch (e) { toast(e.message, "bad"); }
    repaint();
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function toggleCollapse(gid, collapsed) {
  call(`groups/${encodeURIComponent(gid)}`, { method: "POST", body: { collapsed } });
}

function dissolve(gid) {
  call(`groups/${encodeURIComponent(gid)}`, { method: "DELETE", body: {} }, "已解散分组");
}

// Shift + 拖动（或“框选”开关打开时）在空白画布上拉框选卡片
function startMarquee(ev, stage) {
  const rect = stage.getBoundingClientRect();
  const box = document.createElement("div");
  box.className = "bmarq";
  stage.appendChild(box);
  const sx = ev.clientX;
  const sy = ev.clientY;
  const onMove = (e) => {
    box.style.left = `${Math.min(sx, e.clientX) - rect.left}px`;
    box.style.top = `${Math.min(sy, e.clientY) - rect.top}px`;
    box.style.width = `${Math.abs(e.clientX - sx)}px`;
    box.style.height = `${Math.abs(e.clientY - sy)}px`;
  };
  const onUp = (e) => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    box.remove();
    const x1 = Math.min(sx, e.clientX);
    const x2 = Math.max(sx, e.clientX);
    const y1 = Math.min(sy, e.clientY);
    const y2 = Math.max(sy, e.clientY);
    if (Math.abs(x2 - x1) < 8 || Math.abs(y2 - y1) < 8) { S.boardPick = []; repaint(); pingSel(); return; }
    const picked = [];
    $$("[data-bd-card]", stage).forEach((el) => {
      if (el.offsetParent === null) return;
      const r = el.getBoundingClientRect();
      if (r.right < x1 || r.left > x2 || r.bottom < y1 || r.top > y2) return;
      picked.push(el.dataset.bdCard);
    });
    S.boardPick = picked;
    repaint();
    pingSel();
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function bindMarquee() {
  if (marqueeBound) return;
  marqueeBound = true;
  document.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0 || !ev.isPrimary) return;
    const stage = ev.target.closest ? ev.target.closest("#board-stage") : null;
    if (!stage) return;
    if (ev.target.closest("[data-bd-card], .bgroup, .bflow, .binsp, .bbatch, .board-empty, button, a, input, select, textarea")) return;
    if (!(ev.shiftKey || S.boardSelect)) return;
    ev.stopPropagation();
    ev.preventDefault();
    startMarquee(ev, stage);
  }, true);
}

function bindGroups(onChange) {
  repaintFn = onChange;
  bindMarquee();
  const make = $("#btn-bg-make");
  if (make) make.addEventListener("click", makeGroup);
  const selBtn = $("#btn-bd-select");
  if (selBtn) selBtn.addEventListener("click", () => { S.boardSelect = !S.boardSelect; repaint(); });
  const clear = $("#btn-bg-clear");
  if (clear) clear.addEventListener("click", () => { S.boardPick = []; repaint(); pingSel(); });
  $$("[data-bg-drag]").forEach((head) => head.addEventListener("pointerdown", (ev) => {
    if (ev.target.closest("button")) return;
    dragGroup(head.dataset.bgDrag, ev);
  }));
  $$("[data-bg-collapse]").forEach((b) => b.addEventListener("click", () => {
    const g = groups().find((x) => x.id === b.dataset.bgCollapse);
    if (g) toggleCollapse(g.id, !g.collapsed);
  }));
  $$("[data-bg-del]").forEach((b) => b.addEventListener("click", () => dissolve(b.dataset.bgDel)));
  // 收起的组：成员卡片先藏起来，组框只留标题条
  groups().forEach((g) => {
    if (!g.collapsed) return;
    (g.members || []).forEach((mid) => {
      const el = document.querySelector(`[data-bd-card="${mid}"]`);
      if (el) el.style.display = "none";
    });
  });
  // 选中的卡片加一圈描边，方便确认框选结果
  (S.boardPick || []).forEach((id) => {
    const el = document.querySelector(`[data-bd-card="${id}"]`);
    if (el) el.classList.add("picked");
  });
}

export { bindGroups, boardBatchHtml, groupLayerHtml, groupOf };
