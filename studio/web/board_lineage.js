// 版本谱系面板：一棵树看清同一原件的全部版本、分支与当前采用的是第几版；只读，不改任何文件。

import { $, S, esc } from "./core.js";

function statusChip(v) {
  if (v.status === "adopted") return `<span class="chip green">当前采用</span>`;
  if (v.status === "replaced") return `<span class="chip slate">历史版本</span>`;
  if (v.status === "dropped") return `<span class="chip slate">已丢弃</span>`;
  return `<span class="chip amber">待采纳</span>`;
}

function depthMap(versions) {
  const byId = {};
  versions.forEach((v) => { byId[v.id] = v; });
  const out = {};
  versions.forEach((v) => {
    let n = 0;
    let cur = v;
    while (cur && cur.parent_id && byId[cur.parent_id] && n < 50) {
      n += 1;
      cur = byId[cur.parent_id];
    }
    out[v.id] = n;
  });
  return out;
}

function versionRow(v, depth) {
  const src = v.source_kind === "candidate" ? `从 v${v.parent_version} 再分支` : "从原件出发";
  const kids = v.children && v.children.length ? `<span>分出 v${v.children.join("、v")}</span>` : "";
  return `<div class="blin-row" style="padding-left:${8 + depth * 16}px" data-bd-vrow="${esc(v.id)}">
    <b class="blin-v">v${v.version}</b>
    ${statusChip(v)}
    <span class="blin-meta"><span>${esc(src)}</span><span>${v.chars} 字</span>${kids}${v.applied_step ? "<span>已交办</span>" : ""}</span>
    <span class="hint">${esc(v.at)}</span>
    <span class="blin-acts">
      <button class="btn" data-bd-locate="${esc(v.id)}">定位</button>
      ${v.status === "dropped" ? "" : `<button class="btn" data-bd-branch="${esc(v.id)}">在此版本继续</button>`}
    </span>
  </div>`;
}

function boardLineageHtml() {
  const d = S.boardLine;
  if (!d) return "";
  const versions = d.versions || [];
  const depths = depthMap(versions);
  const root = d.root || {};
  const rows = versions.length
    ? versions.map((v) => versionRow(v, depths[v.id] || 0)).join("")
    : `<div class="hint">这条谱系还没有任何版本，可先建一版候选。</div>`;
  const adopt = d.adopted_version ? `当前采用 v${d.adopted_version}` : "尚未采纳任何版本";
  return `<section class="blin" aria-label="版本谱系">
    <header class="blin-bar">
      <b>版本谱系</b>
      <span class="hint">共 ${d.count || 0} 版 · 分支点 ${d.branch_points || 0} 处 · ${adopt}</span>
      <button class="btn ghost" id="btn-blin-close">关闭谱系</button>
    </header>
    <div class="blin-root">
      <span class="chip blue">原件</span>
      <b>${esc(root.title || root.label || "（原件已删除）")}</b>
      <span class="hint">${root.chars || 0} 字${root.exists ? "" : " · 原件已删除，历史版本仍在"}</span>
      ${root.exists ? `<button class="btn" data-bd-locate="${esc(root.id || "")}">定位原件</button>` : ""}
    </div>
    <div class="blin-list">${rows}</div>
  </section>`;
}

function bindLineage(onChange) {
  const repaint = typeof onChange === "function" ? onChange : () => {};
  const close = $("#btn-blin-close");
  if (close) close.addEventListener("click", () => { S.boardLine = null; repaint(); });
}

export { boardLineageHtml, bindLineage };
