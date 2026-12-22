// 画布撤销 / 重做与操作历史：每次改动由服务端记快照，撤销整份还原卡片与箭头。

import { S, api, esc, toast } from "./core.js";
import { applyBoard } from "./board.js";

let busy = false;

async function historyStep(kind, render) {
  if (!S.currentId || busy) return;
  busy = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board-history/${kind}`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    S.boardHistory = data.history || S.boardHistory;
    const label = (data.history || {})[kind === "undo" ? "undone" : "redone"] || "";
    toast(`${kind === "undo" ? "已撤销" : "已重做"}：${label}`, "ok");
  } catch (e) {
    toast(e.message, "bad");
  }
  busy = false;
  render();
}

function boardUndo(render) {
  return historyStep("undo", render);
}

function boardRedo(render) {
  return historyStep("redo", render);
}

async function toggleHistory(render) {
  S.boardHistoryOpen = !S.boardHistoryOpen;
  render();
  if (!S.boardHistoryOpen || !S.currentId) return;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board-history`);
    S.boardHistory = data.history || null;
  } catch (e) {
    S.boardHistory = null;
  }
  render();
}

// 历史面板：最近 12 步，最新在最上面，只做展示（撤销仍走按钮）
function historyPanelHtml() {
  const h = S.boardHistory || {};
  const items = (h.items || []).map((it) => `<li class="history-item">
    <span class="history-label">${esc(it.label || "画布改动")}</span>
    <span class="hint">${esc(it.at || "")}</span></li>`).join("");
  return `<aside class="tool-drawer board-history-drawer">
    <div class="tool-head"><b>操作历史</b><button class="btn ghost" id="btn-bd-history-close">收起</button></div>
    <div class="tool-body">
      <div class="hint">最近 12 步；点「撤销」退回上一步，点「重做」再做回来。</div>
      <ul class="history-list">${items || `<li class="hint">还没有记录</li>`}</ul>
    </div>
  </aside>`;
}

export { boardRedo, boardUndo, historyPanelHtml, toggleHistory };
