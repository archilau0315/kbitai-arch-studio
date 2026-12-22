// 大画布的易用性：首次引导卡、卡片较多时的性能提示、常用快捷键。

import { S } from "./core.js";
import { boardRedo, boardUndo } from "./board_history.js";

// 空画布时的三步引导：告诉第一次来的人从哪下手
function guideHtml() {
  return `<div class="board-guide">
    <div class="board-guide-h">第一次用画布？三步就够</div>
    <ol>
      <li><b>提意见</b>：双击画布空白处，就地写一条意见。</li>
      <li><b>圈局部</b>：在图片卡上点「圈选批注」拖出一个框，再按「放大这一块」或「重绘这一块」。</li>
      <li><b>先回执再执行</b>：点「先请 AI 回执」，确认要改什么 AI 才动手；每一步都能撤销。</li>
    </ol>
    <div class="hint">快捷键：<span class="kbd">Ctrl + Z</span> 撤销 · <span class="kbd">Ctrl + Shift + Z</span> 重做 · <span class="kbd">Esc</span> 取消圈选或收起面板</div>
    <div class="hint guide-touch">手机：单指横拖移动画布 · 单指竖滑翻页面 · 双指捏合缩放</div>
  </div>`;
}

// 卡片多时说明已经做了什么，避免用户以为卡住
function perfHintHtml(count) {
  if (!count || count < 80) return "";
  return `<div class="board-guide small"><b>卡片较多（${count} 张）</b><span>：图片滚动到位再加载，拖动更顺。</span></div>`;
}

function typing(el) {
  const tag = (el && el.tagName || "").toLowerCase();
  return tag === "input" || tag === "textarea" || tag === "select" || (el && el.isContentEditable);
}

// 快捷键：撤销 / 重做 / 退出当前状态；输入框里不抢键
function bindShortcuts(render) {
  if (bindShortcuts.bound) return;
  bindShortcuts.bound = true;
  document.addEventListener("keydown", (ev) => {
    const key = String(ev.key || "").toLowerCase();
    const cmd = ev.ctrlKey || ev.metaKey;
    if (cmd && !typing(ev.target) && (key === "z" || key === "y")) {
      ev.preventDefault();
      if (key === "y" || ev.shiftKey) boardRedo(render);
      else boardUndo(render);
      return;
    }
    if (key !== "escape" || typing(ev.target)) return;
    let changed = false;
    if (S.boardCompose) { S.boardCompose = null; changed = true; }
    if (S.boardRegion) { S.boardRegion = null; changed = true; }
    if (S.boardArrowFrom) { S.boardArrowFrom = ""; changed = true; }
    if (S.boardTools) { S.boardTools = false; changed = true; }
    if (S.boardHistoryOpen) { S.boardHistoryOpen = false; changed = true; }
    if (changed) render();
  });
}

export { bindShortcuts, guideHtml, perfHintHtml };
