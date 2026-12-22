// 重跑前先给影响范围：会重新生成什么、你自己的东西保留多少；确认后才真正重跑。

import { S, api, esc, toast } from "./core.js";
import { getLang, t } from "./i18n.js";

let onOk = null;

function li(text, cls) {
  return `<li class="${cls}">${esc(text)}</li>`;
}

function askHtml(d) {
  const c = d.counts || {};
  const b = d.backup || {};
  const keep = [];
  if (c.outputs_manual) keep.push(t("你手动改过的 {n} 项成果保存在覆盖区，重跑只重新生成原文件，不会冲掉你的版本", { n: c.outputs_manual }));
  if (c.cards_edited) keep.push(t("画布上你手改过的 {n} 张卡片不会被改动", { n: c.cards_edited }));
  if (c.cards_merged) keep.push(t("你合并出来的 {n} 个版本原样保留", { n: c.cards_merged }));
  if (c.candidates_pending) keep.push(t("{n} 个待采纳的候选版本不会被自动采纳", { n: c.candidates_pending }));
  if (!keep.length) keep.push(t("画布与成果里没有你手动改过的内容，这次重跑只会重新生成 AI 产出"));
  const sep = getLang() === "en" ? ", " : "、";
  const names = (d.keep_names || []).filter(Boolean).join(sep);
  return `<div class="modal-mask rerun-ask" id="rerun-mask">
  <div class="modal-card rerun-card" role="dialog" aria-modal="true" aria-labelledby="rerun-title">
    <h3 class="rerun-title" id="rerun-title">${esc(t("重跑「{name}」前，先看清影响范围", { name: (d.step || {}).name || "" }))}</h3>
    <p class="rerun-lead">${esc(t("会重新生成这一步的 AI 产出（覆盖原文件）；下面这些是你自己的东西，重跑不会动。"))}</p>
    <ul class="rerun-list">
      ${li(t("重跑范围只有这一步，其它步骤和已确认成果不动"), "keep")}
      ${keep.map((x) => li(x, "keep")).join("")}
      ${c.outputs ? li(t("这一步的成果文件共 {n} 项，重新生成后可在成果历史里回看旧版", { n: c.outputs }), "hint") : ""}
      ${names ? li(t("你改过的成果：{names}", { names }), "hint") : ""}
      ${b.will_backup ? li(t("重跑开始前会先把这一步现有 {n} 个成果文件备份一份，跑完不满意可一键还原", { n: b.will_backup }), "keep") : ""}
    </ul>
    ${b.latest ? `<div class="rerun-backup">
      <span class="rerun-backup-txt">${esc(t("上次重跑前的备份：{time} · {n} 个文件", { time: b.latest.created_at, n: b.latest.count }))}</span>
      <button class="btn ghost" id="rerun-restore" data-snap="${esc(b.latest.id)}">${esc(t("还原到那一版"))}</button>
    </div>` : ""}
    <div class="rerun-foot">
      <button class="btn" id="rerun-cancel">${esc(t("先不重跑"))}</button>
      <button class="btn primary" id="rerun-ok">${esc(t("确认重跑这一步"))}</button>
    </div>
  </div>
</div>`;
}

function closeAsk() {
  const mask = document.getElementById("rerun-mask");
  if (mask) mask.remove();
  onOk = null;
}

function bindAsk() {
  const mask = document.getElementById("rerun-mask");
  if (!mask) return;
  mask.addEventListener("click", (ev) => { if (ev.target === mask) closeAsk(); });
  const cancel = document.getElementById("rerun-cancel");
  if (cancel) cancel.addEventListener("click", closeAsk);
  const ok = document.getElementById("rerun-ok");
  if (ok) ok.addEventListener("click", async () => {
    const run = onOk;
    closeAsk();
    if (run) await run();
  });
  const back = document.getElementById("rerun-restore");
  if (back) back.addEventListener("click", async () => {
    const snapId = back.dataset.snap || "";
    if (!snapId || !S.currentId) return;
    back.disabled = true;
    try {
      const r = await api(`/api/projects/${encodeURIComponent(S.currentId)}/rerun-snapshots/${encodeURIComponent(snapId)}/restore`, { method: "POST", body: {} });
      toast(t("已还原 {n} 个成果文件，页面将刷新", { n: r.restored }), "ok");
      closeAsk();
      setTimeout(() => location.reload(), 700);
    } catch (e) {
      back.disabled = false;
      toast(e.message, "bad");
    }
  });
}

// 重跑入口统一走这里：先要影响范围，被拦住或用户取消都不会发出重跑请求
async function askRerun(stepId, run) {
  if (!S.currentId) return;
  try {
    const d = await api(`/api/projects/${encodeURIComponent(S.currentId)}/steps/${encodeURIComponent(stepId)}/rerun-impact`);
    if (d.blocked) {
      toast(d.blocked, "bad");
      return;
    }
    closeAsk();
    onOk = run;
    document.body.insertAdjacentHTML("beforeend", askHtml(d));
    bindAsk();
  } catch (e) {
    toast(e.message, "bad");
  }
}

export { askRerun, closeAsk };
