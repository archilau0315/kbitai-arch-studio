// 并排比较 + 新旧合并：比较只读展示；合并按逐行勾选合成一版新候选，两版原文与原件都不动。

import { $, S, api, esc, toast } from "./core.js";
import { applyBoard } from "./board.js";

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
  const canMerge = items.length === 2;
  return `<section class="bcmp" aria-label="并排比较">
    <header class="bcmp-bar">
      <b>并排比较</b><span class="hint">只看不改，不动任何文件</span>
      ${canMerge ? `<button class="btn" id="btn-bcmp-merge">合并这两版</button>` : ""}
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

// 合并面板：一行一个勾选框，标清这行是共有、只有我的、还是只有新建议的
function boardMergeHtml() {
  const m = S.boardMerge;
  if (!m) return "";
  const base = m.base || {};
  const other = m.other || {};
  const rows = (m.lines || []).map((ln, i) => {
    const tag = ln.in_base && ln.in_other ? "共有" : ln.in_base ? "只有我的" : "只有新建议";
    const cls = ln.in_base && ln.in_other ? "both" : ln.in_base ? "mine" : "new";
    return `<li class="bmerge-row ${cls}">
      <label><input type="checkbox" data-bmerge-line="${i}" data-bmerge-text="${esc(ln.text)}" ${ln.keep ? "checked" : ""} />
      <span class="bmerge-tag">${tag}</span><span class="bmerge-txt">${esc(ln.text)}</span></label></li>`;
  }).join("");
  return `<section class="bcmp bmerge" aria-label="新旧合并">
    <header class="bcmp-bar">
      <b>合并这两版</b><span class="hint">逐行勾选，默认保留我的</span>
      <button class="btn ghost" id="btn-bmerge-close">关闭合并</button>
    </header>
    <div class="bmerge-legend">
      <span class="chip blue">我的 ${base.version ? `v${base.version}` : "现用版"}</span>
      <span class="chip amber">新建议 ${other.version ? `v${other.version}` : "另一版"}</span>
      <span class="hint">共 ${m.total || 0} 行${m.truncated ? `（只列前 ${(m.lines || []).length} 行）` : ""}</span>
      <button class="btn ghost" id="btn-bmerge-all">全选</button>
      <button class="btn ghost" id="btn-bmerge-none">只留我的</button>
    </div>
    <ul class="bmerge-list">${rows || `<li class="hint">两版都没有正文，无法合并</li>`}</ul>
    <footer class="bmerge-foot">
      <span class="hint">合并会新建一版候选，原件与两版原文都不动</span>
      <button class="btn primary" id="btn-bmerge-ok">按勾选合并成新版本</button>
    </footer>
  </section>`;
}

function pickedLines() {
  return [...document.querySelectorAll("[data-bmerge-line]")]
    .filter((el) => el.checked)
    .map((el) => el.dataset.bmergeText || "");
}

async function openMerge(repaint) {
  const items = (S.boardCmp || {}).items || [];
  if (!S.currentId || items.length !== 2) return;
  // 已在比较里被采纳的那一版当“我的现用版”，另一版当“新建议”
  const base = items.find((it) => it.adopted) || items[0];
  const other = items.find((it) => it.id !== base.id) || items[1];
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(base.id)}/merge-plan?other=${encodeURIComponent(other.id)}`);
    S.boardMerge = { ...data, base_id: base.id, other_id: other.id };
    repaint();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function doMerge(btn, repaint) {
  const m = S.boardMerge;
  if (!S.currentId || !m) return;
  const lines = pickedLines();
  if (!lines.length) {
    toast("请至少勾选一行再合并", "bad");
    return;
  }
  btn.disabled = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(m.base_id)}/merge`, {
      method: "POST", body: { other_id: m.other_id, lines },
    });
    applyBoard(data);
    S.boardMerge = null;
    S.boardCmp = null;
    repaint();
    toast(`已合并成新的候选版本（${lines.length} 行），原件与两版原文都保留`, "ok");
  } catch (e) {
    btn.disabled = false;
    toast(e.message, "bad");
  }
}

function applyChecks(mineOnly) {
  document.querySelectorAll("[data-bmerge-line]").forEach((el) => {
    const row = el.closest(".bmerge-row");
    el.checked = mineOnly ? !!(row && (row.classList.contains("mine") || row.classList.contains("both"))) : true;
  });
}

function bindCompare(onChange) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const close = $("#btn-bcmp-close");
  if (close) close.addEventListener("click", () => { S.boardCmp = null; S.boardMerge = null; repaint(); });
  const mergeBtn = $("#btn-bcmp-merge");
  if (mergeBtn) mergeBtn.addEventListener("click", () => openMerge(repaint));
  const mergeClose = $("#btn-bmerge-close");
  if (mergeClose) mergeClose.addEventListener("click", () => { S.boardMerge = null; repaint(); });
  const all = $("#btn-bmerge-all");
  if (all) all.addEventListener("click", () => applyChecks(false));
  const none = $("#btn-bmerge-none");
  if (none) none.addEventListener("click", () => applyChecks(true));
  const ok = $("#btn-bmerge-ok");
  if (ok) ok.addEventListener("click", () => doMerge(ok, repaint));
}

export { boardCompareHtml, boardMergeHtml, bindCompare };
