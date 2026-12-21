// 插件与环境自检视图。

import { $, $$, S, api, esc, toast } from "./core.js";
import { runDoctor } from "./data.js";
import { tx } from "./i18n.js";

// ---------- 环境自检视图 ----------
async function loadPlugins() {
  try {
    const data = await api("/api/plugins");
    S.plugins = data.plugins || [];
  } catch (e) { toast(e.message, "bad"); }
}

function renderPlugins() {
  const list = S.plugins || [];
  const projects = S.projects || [];
  const projectOptions = projects.length
    ? projects.map((p) => `<option value="${esc(p.id)}" ${p.id === S.pluginProjectId ? "selected" : ""}>${esc(p.name)}（${esc(p.id)}）</option>`).join("")
    : `<option value="">还没有项目，请先到工作台新建</option>`;
  const cards = list.length ? list.map((p) => {
    const canRun = p.healthy && p.enabled && projects.length;
    return `<div class="plugin-card ${p.healthy ? "" : "bad"}">
      <div class="btn-row" style="align-items:center;gap:8px">
        <b>${esc(p.name)}</b>
        <span class="chip ${p.enabled ? "green" : "gray"}">${p.enabled ? "已启用" : "已停用"}</span>
        <span class="chip slate">领域：${esc(p.domain || "通用")}</span>
        <span class="hint">v${esc(p.version || "—")}</span>
      </div>
      <p class="card-desc" style="margin-top:6px">${esc(p.description || "（插件未填写说明）")}</p>
      <div class="kb-tags" style="margin-top:6px">
        ${(p.permissions || []).length ? p.permissions.map((x) => `<span class="kb-tag">权限：${esc(x)}</span>`).join("") : `<span class="kb-tag">未声明额外权限</span>`}
      </div>
      ${p.healthy ? "" : `<div class="hint" style="color:#a2442a;margin-top:6px">健康检查未通过：${esc(p.error || "未知原因")}</div>`}
      <div class="btn-row" style="margin-top:10px;align-items:center">
        <button class="btn" data-plugin-toggle="${esc(p.id)}" data-enabled="${p.enabled ? "1" : "0"}" ${p.healthy ? "" : "disabled"}>${p.enabled ? "停用" : "启用"}</button>
        <button class="btn primary" data-plugin-run="${esc(p.id)}" ${canRun ? "" : "disabled"}>${S.pluginRunning === p.id ? "试运行中…" : "在所选项目上试运行"}</button>
        <span class="hint">文件夹：plugins/${esc(p.folder)}${p.author ? " · " + esc(p.author) : ""}</span>
      </div>
    </div>`;
  }).join("") : `<div class="hint">plugins 目录里还没有插件。放入一个带 plugin.json 的插件文件夹后刷新本页即可。</div>`;
  const run = S.pluginRun;
  $("#view").innerHTML = tx(`
    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">已安装插件（${list.length}）</h3>
          <p class="card-desc">把带 plugin.json 和入口文件的插件文件夹放进工作区的 plugins 目录，刷新本页就会出现，不用改主程序。每个插件会写清它能做什么、需要什么权限；停用后不会被调用。插件只做它声明的事，不会替您改动成果或替您拍板。</p>
        </div>
        <button class="btn" id="btn-plugins-refresh">刷新插件列表</button>
      </div>
    </div>
    <div class="plugin-grid" style="margin-top:14px">${cards}</div>
    <div class="card" style="margin-top:14px">
      <div class="card-head">
        <div>
          <h3 class="card-title">试运行</h3>
          <p class="card-desc">选一个项目，再点上面任意插件卡片上的“在所选项目上试运行”；结果只作参考显示，不会改您的成果文件。</p>
        </div>
        <select class="select" id="plugin-project" style="max-width:320px;padding:8px 10px">${projectOptions}</select>
      </div>
      ${run ? `<div class="hint" style="margin-bottom:6px">最近一次：${esc(run.plugin_name)} · 项目 ${esc(run.project_name || run.project_id)} · ${esc(run.at || "")}</div>
        <pre class="plugin-result">${esc(run.result)}</pre>` : `<div class="hint">还没有试运行结果。</div>`}
    </div>`);
  bindPlugins();
}

function bindPlugins() {
  const refresh = $("#btn-plugins-refresh");
  if (refresh) refresh.addEventListener("click", async () => {
    await loadPlugins();
    renderPlugins();
    toast("插件列表已刷新", "ok");
  });
  const sel = $("#plugin-project");
  if (sel) sel.addEventListener("change", () => { S.pluginProjectId = sel.value || ""; });
  $$("[data-plugin-toggle]").forEach((btn) => btn.addEventListener("click", async () => {
    const id = btn.dataset.pluginToggle;
    const enable = btn.dataset.enabled !== "1";
    try {
      const data = await api(`/api/plugins/${encodeURIComponent(id)}/toggle`, { method: "POST", body: { enabled: enable } });
      S.plugins = data.plugins || [];
      renderPlugins();
      toast(enable ? "插件已启用" : "插件已停用", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-plugin-run]").forEach((btn) => btn.addEventListener("click", async () => {
    const id = btn.dataset.pluginRun;
    const pid = (($("#plugin-project") || {}).value || S.pluginProjectId || "");
    if (!pid) return toast("请先选择一个项目", "bad");
    if (S.pluginRunning) return;
    S.pluginRunning = id;
    S.pluginProjectId = pid;
    renderPlugins();
    try {
      const data = await api(`/api/plugins/${encodeURIComponent(id)}/run`, { method: "POST", body: { project_id: pid } });
      S.pluginRun = data.run || null;
      S.pluginRunning = "";
      renderPlugins();
      toast("插件试运行完成，结果见下方", "ok");
    } catch (e) {
      S.pluginRunning = "";
      renderPlugins();
      toast(e.message, "bad");
    }
  }));
}

function renderDoctor() {
  const view = $("#view");
  const d = S.doctor;
  const backups = S.backups || [];
  const rows = backups.length ? backups.map((b) => `<div class="model-item">
      <div class="model-top">
        <div>
          <span class="model-name">${esc(b.name)}</span>
          <span class="chip gray" style="margin-left:6px">${esc(b.created_at)}</span>
          <span class="chip slate" style="margin-left:4px">${Math.round((b.size || 0) / 1048576)} MB</span>
          ${b.note ? `<span class="hint" style="margin-left:6px">${esc(b.note)}</span>` : ""}
        </div>
        <div class="btn-row">
          <button class="btn" data-bk-restore="${esc(b.name)}">恢复到这一份</button>
          <button class="btn danger" data-bk-del="${esc(b.name)}">删除</button>
        </div>
      </div>
    </div>`).join("") : `<div class="empty">还没有备份。建议每次大改前先点一次“立即备份”。</div>`;
  view.innerHTML = tx(`<div class="card">
    <div class="card-head">
      <div><h3 class="card-title">环境自检</h3><p class="card-desc">检查 Python、绘图组件、浏览器、视频工具、知识库与本机加密是否可用。</p></div>
      <button class="btn primary" id="btn-run-doctor" ${S.doctorLoading ? "disabled" : ""}>${S.doctorLoading ? "检查中…" : "重新检查"}</button>
    </div>
    <div class="doctor-pre" id="doctor-output">${d ? esc(d.text) : (S.doctorLoading ? "正在检查…" : "点击“重新检查”开始。")}</div>
    <p class="hint" style="margin-top:12px">说明：没有模型或断网时，本地绘图、视频、汇报仍可运行；AI 对话与识图需要配置模型。所有 AI 结论仍需您确认后才生效。</p>
  </div>
  <div class="card">
    <div class="card-head">
      <div><h3 class="card-title">数据备份与恢复（${backups.length}）</h3><p class="card-desc">把项目、模型设置、自定义技能与模板、插件、知识库打包成一份 zip，存在本机 backups 目录；恢复只覆盖不删除，且恢复前会自动再做一份安全备份。密钥在备份里是加密状态。</p></div>
      <button class="btn primary" id="btn-bk-create" ${S.backupBusy ? "disabled" : ""}>${S.backupBusy ? "备份中…" : "立即备份"}</button>
    </div>
    <div class="model-list">${rows}</div>
  </div>`);
  const btn = $("#btn-run-doctor");
  if (btn) btn.addEventListener("click", runDoctor);
  bindBackupEvents();
}

async function loadBackups() {
  try {
    const data = await api("/api/backups");
    S.backups = data.items || [];
  } catch (e) { S.backups = []; }
}

function bindBackupEvents() {
  const create = $("#btn-bk-create");
  if (create) create.addEventListener("click", async () => {
    S.backupBusy = true;
    renderDoctor();
    try {
      await api("/api/backups", { method: "POST", body: { note: "手动备份" } });
      await loadBackups();
      toast("备份已完成，文件在工作区 backups 目录", "ok");
    } catch (e) { toast(e.message, "bad"); }
    S.backupBusy = false;
    renderDoctor();
  });
  $$("[data-bk-restore]").forEach((btn) => btn.addEventListener("click", async () => {
    const name = btn.dataset.bkRestore;
    if (!window.confirm(`确认用「${name}」覆盖当前数据吗？恢复前会先自动备份当前数据。`)) return;
    btn.disabled = true;
    try {
      const data = await api(`/api/backups/${encodeURIComponent(name)}/restore`, { method: "POST", body: {} });
      await loadBackups();
      toast(`已恢复 ${data.restored} 个文件（恢复前的数据已自动备份为 ${data.safety}）`, "ok");
    } catch (e) { toast(e.message, "bad"); }
    btn.disabled = false;
    renderDoctor();
  }));
  $$("[data-bk-del]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!window.confirm("确认删除这份备份吗？")) return;
    try {
      await api(`/api/backups/${encodeURIComponent(btn.dataset.bkDel)}`, { method: "DELETE" });
      await loadBackups();
      renderDoctor();
      toast("已删除备份", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
}

export { bindPlugins, loadBackups, loadPlugins, renderDoctor, renderPlugins };
