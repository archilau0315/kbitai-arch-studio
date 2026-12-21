// 并排比较：只读展示两张（最多三张）卡片的关键字段与行级差异，不调用模型、不改任何东西。

import { $, S, esc } from "./core.js";

function boardCompareHtml() {
  const d = S.boardCmp;
  if (!d) return "";
  const items = d.items || [];
  const diff = d.diff || {};
  const cols = items.map((it) => `<div class="bcmp-col">
      <div class="bcmp-head"><span class="chip blue">${esc(it.label || it.type)}</span>${it.version ? `<span class="chip slate">v${it.version}</span>` : ""}${it.adopted ? `<span class="chip green">当前采用</span>` : ""}</div>
      <div class="bcmp-title">${esc(it.title || it.type || "")}</div>
      <div class="bcmp-row"><span>专业</span><b>${esc(it.role_name || "—")}</b></div>
      <div class="bcmp-row"><span>状态</span><b>${esc(it.status || "—")}</b></div>
      <div class="bcmp-row"><span>字数</span><b>${it.chars || 0}</b></div>
      <div class="bcmp-row"><span>关联</span><b>${esc(it.ref_title || "—")}</b></div>
    </div>`).join("");
  return `<section class="bcmp" aria-label="并排比较">
    <header class="bcmp-bar">
      <b>并排比较</b><span class="hint">只看不改，不动任何文件</span>
      <button class="btn ghost" id="btn-bcmp-close">关闭比较</button>
    </header>
    <div class="bcmp-grid">${cols}</div>
    <div class="bcmp-diff">
      <span>相同行<b>${diff.same || 0}</b></span>
      <span>只在左<b>${diff.only_a || 0}</b></span>
      <span>只在右<b>${diff.only_b || 0}</b></span>
      ${diff.sample_a ? `<i><span>只在左：</span>${esc(diff.sample_a)}</i>` : ""}
      ${diff.sample_b ? `<i><span>只在右：</span>${esc(diff.sample_b)}</i>` : ""}
      <span>${d.same_lineage ? `同一谱系${d.adopted_version ? `，当前采用 v${d.adopted_version}` : "，尚未采纳任何版本"}` : "不同卡片，只比内容"}</span>
    </div>
  </section>`;
}

function bindCompare(onChange) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const close = $("#btn-bcmp-close");
  if (close) close.addEventListener("click", () => { S.boardCmp = null; repaint(); });
}

export { boardCompareHtml, bindCompare };
