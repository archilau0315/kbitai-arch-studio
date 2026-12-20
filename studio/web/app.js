/* KbitAI Studio 工作台前端（原生 JS，无外部依赖） */
(function () {
  "use strict";

  const S = {
    page: "workbench",
    projects: [],
    currentId: null,
    project: null,
    task: null,
    showNew: false,
    models: [],
    modelTest: {},
    modelBusy: {},
    skills: [],
    roles: [],
    chatMessages: [],
    chatRoleId: "assistant",
    chatBusy: false,
    minutes: { draft: null, confirmed: [] },
    minutesBusy: false,
    visionBusy: false,
    intents: [],
    kb: null,
    kbQuery: "",
    kbCategory: "",
    kbFolder: "",
    kbEditing: null,
    kbExtractBusy: false,
    kbImportMsg: "",
    sf: { drafts: [], custom: [] },
    sfBusy: false,
    refcards: [],
    refBusy: false,
    tpl: { drafts: [], confirmed: [], presets: [], archetypes: [], header_styles: [], densities: [] },
    tplEdit: {},
    tplAssets: [],
    tplApps: [],
    tplBusy: false,
    boardPlugins: [],
    boardPluginPanel: false,
    boardPluginBusy: "",
    plugins: [],
    pluginsBusy: false,
    pluginRun: null,
    pluginRunning: "",
    pluginProjectId: "",
    board: [],
    boardBusy: false,
    boardAsk: {},
    boardEditing: {},
    boardView: { tx: 40, ty: 40, z: 1 },
    boardDrag: null,
    boardRole: "assistant",
    boardDraft: "",
    boardAssets: [],
    boardPicker: false,
    boardImgBusy: false,
    doctor: null,
    doctorLoading: false,
    pollTimer: null,
  };

  const PAGE_META = {
    workbench: ["工作台", "AI 提建议、做执行；您来确认、修改与拍板。"],
    team: ["AI 员工", "和 AI 员工讨论方案：它们只提建议，最终由您拍板。"],
    collab: ["协作画布", "在画布任意位置写下意见，AI 员工按您的指令回应；您可随时改、确认或删除。"],
    models: ["模型设置", "用您自己的模型账号；密钥只在本机加密保存。"],
    kb: ["知识库", "随时增删改查设计知识；导入资料由 AI 整理为建议卡片，您确认后才入库。"],
    skills: ["技能清单", "把大流程拆成 9 个小步骤，可单独执行、单独确认。"],
    plugins: ["插件", "不改主程序也能扩展：把插件文件夹放进工作区 plugins 目录即可出现，可随时启用、停用或试运行。"],
    doctor: ["环境自检", "检查绘图、浏览器、视频与加密环境是否就绪。"],
  };

  const TASK_STATUS = {
    queued: ["排队中", "gray"],
    running: ["AI 正在执行", "blue"],
    awaiting_confirmation: ["等待您确认", "amber"],
    done: ["全部完成 · 待确认成果", "green"],
    failed: ["执行失败", "red"],
    rejected: ["已被您否决", "red"],
    cancelled: ["已停止", "gray"],
  };

  const STEP_LABEL_CLASS = {
    pending: "lb-pending", awaiting: "lb-awaiting", done: "lb-done", running: "lb-running",
    confirmed: "lb-confirmed", not_started: "lb-not_started", rejected: "lb-rejected",
    failed: "lb-failed", cancelled: "lb-cancelled",
  };

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function formatChat(value) {
    // 先转义再处理加粗与行内代码，避免任何 HTML 注入
    return esc(value)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  async function api(path, options) {
    const opt = Object.assign({ headers: {} }, options || {});
    if (opt.body && !(opt.body instanceof FormData)) {
      opt.headers["Content-Type"] = "application/json";
      if (typeof opt.body !== "string") opt.body = JSON.stringify(opt.body);
    }
    const resp = await fetch(path, opt);
    let data = null;
    try { data = await resp.json(); } catch (e) { data = { ok: false, error: "返回内容无法解析" }; }
    if (!resp.ok || data.ok === false) {
      throw new Error((data && data.error) || ("请求失败：" + resp.status));
    }
    return data;
  }

  function toast(msg, type) {
    const box = $("#toasts");
    const el = document.createElement("div");
    el.className = "toast" + (type ? " " + type : "");
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => { el.remove(); }, 3600);
  }

  function setTitle() {
    const meta = PAGE_META[S.page] || PAGE_META.workbench;
    $("#page-title").textContent = meta[0];
    $("#page-subtitle").textContent = meta[1];
    $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === S.page));
  }

  // ---------- 导航 ----------
  function bindNav() {
    $$(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        const page = btn.dataset.page;
        if (location.hash === "#" + page) showPage(page);
        else location.hash = "#" + page;
      });
    });
    window.addEventListener("hashchange", () => {
      const page = location.hash.replace(/^#\/?/, "");
      showPage(page);
    });
  }

  async function showPage(page) {
    S.page = PAGE_META[page] ? page : "workbench";
    setTitle();
    if (S.page === "workbench") {
      await loadProjects();
      if (!S.currentId && S.projects.length) {
        await selectProject(S.projects[0].id);
        return;
      }
      renderWorkbench();
    } else if (S.page === "team") {
      await loadProjects();
      await loadRoles();
      await loadModels();
      if (!S.currentId && S.projects.length) S.currentId = S.projects[0].id;
      await loadChat();
      await loadMinutes();
      await loadIntents();
      renderTeam();
    } else if (S.page === "collab") {
      await loadProjects();
      await loadRoles();
      await loadModels();
      if (!S.currentId && S.projects.length) S.currentId = S.projects[0].id;
      await loadBoard();
      await loadBoardAssets();
      await loadBoardPlugins();
      renderCollab();
    } else if (S.page === "models") {
      await loadModels();
      renderModels();
    } else if (S.page === "kb") {
      await loadKb();
      renderKb();
    } else if (S.page === "skills") {
      await loadSkills();
      await loadSkillFactory();
      renderSkills();
    } else if (S.page === "plugins") {
      await loadProjects();
      await loadPlugins();
      if (!S.pluginProjectId) S.pluginProjectId = S.currentId || ((S.projects[0] || {}).id || "");
      renderPlugins();
    } else if (S.page === "doctor") {
      renderDoctor();
      runDoctor();
    }
  }

  // ---------- 数据加载 ----------
  async function loadProjects() {
    try {
      const data = await api("/api/projects");
      S.projects = data.projects || [];
      if (S.currentId && !S.projects.some((p) => p.id === S.currentId)) S.currentId = null;
      if (!S.currentId && S.projects.length && !S.project) {
        // 默认选第一个，但不强制
      }
    } catch (e) { toast(e.message, "bad"); }
  }

  async function selectProject(id) {
    S.currentId = id;
    try {
      const data = await api("/api/projects/" + encodeURIComponent(id));
      S.project = data.project;
      S.task = S.project.active_task || null;
      S.showNew = false;
      await loadRefcards();
      await loadTemplateExtras();
      renderWorkbench();
      if (S.task && ["queued", "running"].includes(S.task.status)) schedulePoll();
    } catch (e) {
      toast(e.message, "bad");
    }
  }

  async function refreshProject(keepTask) {
    if (!S.currentId) return;
    try {
      const data = await api("/api/projects/" + encodeURIComponent(S.currentId));
      S.project = data.project;
      if (!keepTask && data.project.active_task) S.task = data.project.active_task;
      await loadRefcards();
      await loadTemplateExtras();
    } catch (e) { toast(e.message, "bad"); }
  }

  function schedulePoll() {
    clearTimeout(S.pollTimer);
    const tid = S.task && S.task.id;
    if (!tid) return;
    S.pollTimer = setTimeout(async () => {
      try {
        const data = await api("/api/tasks/" + encodeURIComponent(tid));
        if (!S.task || S.task.id !== tid) return;
        const prevStatus = S.task.status;
        S.task = data.task;
        if (["queued", "running"].includes(data.task.status)) {
          renderWorkbench();
          schedulePoll();
        } else {
          await refreshProject(true);
          renderWorkbench();
          if (prevStatus !== data.task.status) {
            if (data.task.status === "awaiting_confirmation") toast("AI 建议已生成，等待您确认后才继续", "ok");
            if (data.task.status === "done") toast("全部步骤完成，请确认是否让成果生效", "ok");
            if (data.task.status === "failed") toast("步骤执行失败，请查看日志", "bad");
          }
        }
      } catch (e) {
        S.pollTimer = setTimeout(schedulePoll, 1500);
      }
    }, 1000);
  }

  async function loadModels() {
    try {
      const data = await api("/api/models");
      S.models = data.models || [];
    } catch (e) { toast(e.message, "bad"); }
  }

  async function loadSkills() {
    try {
      const data = await api("/api/skills");
      S.skills = data.skills || [];
    } catch (e) { toast(e.message, "bad"); }
  }

  async function loadRoles() {
    try {
      const data = await api("/api/roles");
      S.roles = data.roles || [];
      if (!S.roles.some((r) => r.id === S.chatRoleId) && S.roles.length) S.chatRoleId = S.roles[0].id;
    } catch (e) { toast(e.message, "bad"); }
  }

  async function loadChat() {
    if (!S.currentId) { S.chatMessages = []; return; }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/chat`);
      S.chatMessages = data.messages || [];
    } catch (e) { S.chatMessages = []; toast(e.message, "bad"); }
  }

  async function loadMinutes() {
    if (!S.currentId) { S.minutes = { draft: null, confirmed: [] }; return; }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/minutes`);
      S.minutes = { draft: data.draft || null, confirmed: data.confirmed || [] };
    } catch (e) { S.minutes = { draft: null, confirmed: [] }; }
  }

  async function loadIntents() {
    if (!S.currentId) { S.intents = []; return; }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/intents`);
      S.intents = data.items || [];
    } catch (e) { S.intents = []; }
  }

  function renderIntents() {
    const items = S.intents || [];
    return `<div class="intent-box">
      <div class="intent-head">
        <b>主创已确认约束</b>
        <span class="hint">AI 必须遵守；您可随时补充或删除，立即生效</span>
      </div>
      <div class="intent-list">
        ${items.length ? items.map((it) => `<span class="intent-chip" title="${esc(it.at || "")}">
          <span>${esc(it.text)}</span>
          <button class="intent-del" data-intent-del="${esc(it.id)}" title="删除这条约束">×</button>
        </span>`).join("") : `<span class="hint">暂无约束。写下您的要求，例如：“入口不采用高层塔楼，只借鉴参考图的材质、灯光和屋顶绿化”。</span>`}
      </div>
      <div class="intent-add">
        <input class="input" id="intent-input" maxlength="600" placeholder="补充一条约束 / 修改意见（回车添加）…" />
        <button class="btn" id="btn-intent-add">添加约束</button>
      </div>
    </div>`;
  }

  async function runDoctor() {
    S.doctorLoading = true;
    renderDoctor();
    try {
      const data = await api("/api/doctor");
      S.doctor = data;
    } catch (e) {
      S.doctor = { ok: false, text: "自检失败：" + e.message };
    }
    S.doctorLoading = false;
    renderDoctor();
  }

  // ---------- 工作台视图 ----------
  function renderWorkbench() {
    const view = $("#view");
    const projectsHtml = renderProjectList();
    const newHtml = S.showNew ? renderNewProjectForm() : "";
    const detailHtml = S.project ? renderProjectDetail() : `<div class="card"><div class="empty">从左侧选择一个项目，或点击“新建项目”开始。<br/>项目里的每一步关键结论都会标为“AI 建议（待确认）”，需要您确认后才继续。</div></div>`;
    view.innerHTML = `
      <div class="work-grid">
        <div>
          <div class="card" style="padding:16px">
            <div class="card-head" style="margin-bottom:10px">
              <h3 class="card-title">项目</h3>
              <button class="btn primary" id="btn-new-project" style="padding:6px 10px;font-size:12px">＋ 新建</button>
            </div>
            ${projectsHtml}
          </div>
        </div>
        <div>
          ${newHtml}
          ${detailHtml}
          ${S.project ? renderRefcardsCard() : ""}
          ${S.project ? renderTemplatesCard() : ""}
        </div>
      </div>`;
    bindWorkbenchEvents();
    if (S.task && S.task.events) scrollLog();
  }

  function renderProjectList() {
    if (!S.projects.length) return `<div class="empty">还没有项目，点击“新建”开始第一个方案。</div>`;
    return `<div class="project-list">` + S.projects.map((p) => {
      const active = p.id === S.currentId ? " active" : "";
      return `<button class="project-item${active}" data-pid="${esc(p.id)}">
        <div class="name">${esc(p.name)}</div>
        <div class="project-meta">
          <span>${p.steps_with_output} / ${p.total_steps} 步有成果</span>
          <span class="chip ${p.final_confirmed ? "green" : "amber"}" style="padding:2px 7px;font-size:10px">${p.final_confirmed ? "已确认" : "AI 建议"}</span>
        </div>
      </button>`;
    }).join("") + `</div>`;
  }

  function renderNewProjectForm() {
    return `<div class="card" id="new-project-card">
      <div class="card-head">
        <div><h3 class="card-title">新建项目</h3><p class="card-desc">粘贴任务书，或先用“滨江创意文化中心”示例任务书试用。任务书会保存在项目目录 inputs/brief.md。</p></div>
        <button class="btn ghost" id="btn-cancel-new">收起</button>
      </div>
      <div class="form-grid">
        <div class="field"><label>项目名称</label><input class="input" id="new-name" placeholder="例如：滨江创意文化中心" /></div>
        <div class="field"><label>方案方向数</label><input class="input" value="3 个方向（默认）" disabled /></div>
      </div>
      <div class="field" style="margin-top:11px"><label>设计任务书 / 场地条件</label>
        <textarea class="textarea" id="new-brief" placeholder="把任务书内容粘贴到这里…"></textarea>
      </div>
      <div class="form-actions">
        <button class="btn" id="btn-sample-brief">载入示例任务书</button>
        <div class="btn-row">
          <button class="btn ghost" id="btn-cancel-new2">取消</button>
          <button class="btn primary" id="btn-create-project">创建项目</button>
        </div>
      </div>
    </div>`;
  }

  function labelClassFor(status) {
    return STEP_LABEL_CLASS[status] || "lb-not_started";
  }

  function renderSteps(project) {
    return `<div class="steps">` + project.steps.map((s) => {
      const activeCls = ["running", "awaiting_confirmation", "done", "confirmed", "rejected", "failed"].includes(s.status)
        ? (s.status === "awaiting_confirmation" ? "awaiting" : s.status) : "";
      return `<div class="step ${activeCls}" data-step="${esc(s.id)}">
        <div class="step-top">
          <span class="step-num">${String(s.order).padStart(2, "0")}</span>
          <span class="step-label ${labelClassFor(s.status)}">${esc(s.label)}</span>
        </div>
        <div class="step-name">${esc(s.name)} ${s.gate ? '<span title="关键确认点" style="color:#c2571a">◆</span>' : ""}</div>
        <div class="step-desc">${esc(s.desc)}</div>
        ${s.comment ? `<div class="step-desc" style="color:#7a4a26">您的意见：${esc(s.comment)}</div>` : ""}
      </div>`;
    }).join("") + `</div>`;
  }

  function renderTaskPanel(project) {
    const task = S.task;
    if (!task) return "";
    const meta = TASK_STATUS[task.status] || [task.status, "gray"];
    const events = (task.events || []).slice(-140);
    const logText = events.map((e) => `[${e.t}] ${e.text}`).join("\n");
    let body = "";
    if (task.status === "awaiting_confirmation") {
      const pending = (project.steps || []).find((s) => s.id === task.pending_step) || { name: task.pending_step };
      body += `<div class="confirm-panel">
        <h4>等待您确认：${esc(pending.name)} <span class="step-label lb-pending">AI 建议（待确认）</span></h4>
        <p>这一步是 AI 给出的建议，<b>需要您确认后才会进入下一步</b>。您可以确认、留言补充意见，或否决并停止任务。</p>
        <textarea class="textarea" id="confirm-comment" placeholder="可以写您的意见（例如：指标没问题，但希望更强调滨水公共空间）— 确认或否决时都会记录"></textarea>
        <div class="btn-row">
          <button class="btn primary" id="btn-confirm-step">确认并继续</button>
          <button class="btn danger" id="btn-reject-step">否决并停止</button>
        </div>
      </div>`;
    } else if (["queued", "running"].includes(task.status)) {
      body += `<div class="btn-row" style="margin-top:11px">
        <span class="hint">AI 正在按步骤执行，请稍候；结果仍为“AI 建议（待确认）”。</span>
        <button class="btn danger" id="btn-cancel-task" style="margin-left:auto">停止任务</button>
      </div>`;
    } else if (task.status === "rejected") {
      body += `<div class="hint" style="margin-top:10px;color:#8c2b22">任务已被否决${task.error ? "：" + esc(task.error) : ""}。您可以调整要求后重新开始。</div>`;
    } else if (task.status === "failed") {
      body += `<div class="hint" style="margin-top:10px;color:#8c2b22">执行失败：${esc(task.error || "请查看日志")}</div>`;
    }
    return `<div class="card" style="margin-top:16px" id="task-card">
      <div class="card-head">
        <div>
          <h3 class="card-title">执行与确认</h3>
          <p class="card-desc">交互闭环：您提要求 → AI 执行并反馈 → 您确认 / 修改 / 否决；AI 不会替您拍板。</p>
        </div>
        <span class="dot ${task.status}" title="${esc(meta[0])}"></span>
      </div>
      <div class="task-box">
        <div class="task-line">
          <span class="dot ${task.status}"></span>
          <span class="task-status">${esc(meta[0])}</span>
          ${task.current_step ? `<span class="chip gray">当前：${esc(stepName(project, task.current_step))}</span>` : ""}
          <span class="chip amber" style="margin-left:auto">AI 建议（待确认）</span>
        </div>
        ${body}
        ${logText ? `<pre class="task-log" id="task-log">${esc(logText)}</pre>` : ""}
      </div>
    </div>`;
  }

  function stepName(project, sid) {
    const s = (project.steps || []).find((x) => x.id === sid);
    return s ? s.name : sid;
  }

  function renderDeliverables(project) {
    const list = project.deliverables || [];
    if (!list.length) return "";
    return `<div class="card" style="margin-top:16px">
      <div class="card-head">
        <div><h3 class="card-title">成果预览</h3><p class="card-desc">点击在新窗口打开；文字成果可点“编辑/覆盖”手动修改，保存后以您的版本为准，AI 重跑不会静默覆盖。您确认成果前，其余内容仍属“AI 建议（待确认）”。</p></div>
      </div>
      <div class="deliverables">` + list.map((d) => `
        <div class="deliv-cell">
          <a class="deliv" href="${esc(d.url)}" target="_blank" rel="noopener">
            <span class="deliv-key">${esc(d.key)}${d.overridden ? " · 已覆盖" : ""}</span>
            <span class="deliv-label">${esc(d.label)}</span>
            <span class="deliv-open">点击打开 ↗</span>
          </a>
          ${d.editable ? `<div class="deliv-ov">
            <button class="btn" data-ov-key="${esc(d.key)}">${d.overridden ? "修改我的覆盖" : "编辑 / 覆盖"}</button>
            ${d.overridden ? `<span class="chip green">已确认（用户）</span>` : ""}
          </div>` : ""}
        </div>`).join("") + `</div>
    </div>`;
  }

  async function openOverrideEditor(key) {
    if (!S.currentId) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`);
      const it = data.item || {};
      let modal = $("#ov-modal");
      if (!modal) {
        modal = document.createElement("div");
        modal.id = "ov-modal";
        modal.className = "modal-mask";
        document.body.appendChild(modal);
      }
      modal.innerHTML = `<div class="modal-card">
        <div class="card-head">
          <div>
            <h3 class="card-title">编辑 / 覆盖：${esc(it.title || key)}</h3>
            <p class="card-desc">${it.has_override ? "当前显示的是您修改后的版本（已确认·用户）。" : "当前是 AI 原版（AI 建议·待确认）。"}保存后以您的修改版为准，AI 重跑不会静默覆盖；原始 AI 版本仍保留，可随时恢复。</p>
          </div>
          <button class="btn" id="ov-close">关闭</button>
        </div>
        <textarea class="textarea" id="ov-editor" style="min-height:420px;font-family:ui-monospace,Consolas,monospace;font-size:12.5px;line-height:1.55">${esc(it.content || "")}</textarea>
        <div class="btn-row" style="margin-top:10px">
          <button class="btn primary" id="ov-save">保存我的修改（覆盖 AI 版本）</button>
          ${it.has_override ? `<button class="btn" id="ov-revert">恢复 AI 原版</button>` : ""}
          <span class="hint">保存后状态变为“已确认（用户）”，成果预览会优先打开您的版本。</span>
        </div>
      </div>`;
      modal.style.display = "flex";
      const close = () => { modal.style.display = "none"; };
      const btnClose = $("#ov-close"); if (btnClose) btnClose.addEventListener("click", close);
      modal.onclick = (e) => { if (e.target === modal) close(); };
      const btnSave = $("#ov-save");
      if (btnSave) btnSave.addEventListener("click", async () => {
        const content = (($("#ov-editor") || {}).value || "").trim();
        if (!content) return toast("修改后的内容不能为空", "bad");
        btnSave.disabled = true;
        try {
          await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`, {
            method: "POST", body: { content },
          });
          close();
          await refreshProject(false);
          renderWorkbench();
          toast("已保存您的修改，成果预览现在优先显示您的版本", "ok");
        } catch (e) { btnSave.disabled = false; toast(e.message, "bad"); }
      });
      const btnRevert = $("#ov-revert");
      if (btnRevert) btnRevert.addEventListener("click", async () => {
        if (!window.confirm("确认恢复 AI 原版吗？您的手动修改版本将被删除。")) return;
        try {
          await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(key)}`, { method: "DELETE" });
          close();
          await refreshProject(false);
          renderWorkbench();
          toast("已恢复 AI 原版", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
    } catch (e) { toast(e.message, "bad"); }
  }

  function renderProjectDetail() {
    const p = S.project;
    const runningOrWaiting = S.task && ["queued", "running", "awaiting_confirmation"].includes(S.task.status);
    const canStart = p.has_brief && !runningOrWaiting;
    const finalDone = !!p.final_confirmed;
    let finalHtml = "";
    if (S.task && S.task.status === "done" && !finalDone) {
      finalHtml = `<div class="final-confirm">
        <div class="txt"><b>全部步骤已完成，等待您拍板：</b>请您核对图纸、汇报与指标，确认后成果才正式生效（标记为“已确认（用户）”）。</div>
        <button class="btn primary" id="btn-final-confirm">确认项目成果（生效）</button>
      </div>`;
    } else if (finalDone) {
      finalHtml = `<div class="final-confirm done">
        <div class="txt"><b>成果已由您确认生效</b>（${esc(p.final_confirmed_at || "")}）。如重新运行，需再次确认。</div>
        <span class="chip green">已确认（用户）</span>
      </div>`;
    } else if (!p.deliverables || !p.deliverables.length) {
      finalHtml = `<div class="final-confirm" style="background:#fffaf2;border-color:#f0d8ba">
        <div class="txt" style="color:#8a531b"><b>还没有生成成果。</b>点击“开始全流程”，AI 每完成一个关键步骤都会停下来等您确认。</div>
      </div>`;
    }
    return `<div class="card" id="project-detail">
      <div class="project-head">
        <div>
          <h2 class="project-title">${esc(p.name)}</h2>
          <div class="chips">
            <span class="chip ${finalDone ? "green" : "amber"}">${esc(p.final_label)}</span>
            <span class="chip gray">${p.has_brief ? "已有任务书" : "未带任务书文件"}</span>
            <span class="chip gray">项目目录：${esc(p.id)}</span>
          </div>
        </div>
        <div class="btn-row">
          <button class="btn" id="btn-refresh-project">刷新</button>
          ${canStart ? `<button class="btn primary" id="btn-start-flow">${finalDone ? "重新开始全流程" : "开始全流程"}</button>` : ""}
          ${runningOrWaiting ? `<button class="btn primary" disabled>${S.task && S.task.status === "awaiting_confirmation" ? "等待您确认…" : "AI 执行中…"}</button>` : ""}
        </div>
      </div>
      <div class="principle-banner">
        <span>◆</span>
        <div><b>AI 仅作辅助：</b>下方全部结论与方案均为 AI 建议，带“◆”的关键步骤必须在您点击确认后才能继续；未确认前不导出为最终成果。您可以先看日志和成果，再决定确认、修改或否决。</div>
      </div>
      ${!p.has_brief ? `<div class="hint" style="margin-bottom:12px">该项目目录里没有任务书文件（例如早期示例），可查看已有成果；若想重新跑全流程，请新建项目并载入任务书。</div>` : ""}
      ${renderSteps(p)}
      ${finalHtml}
    </div>
    ${renderTaskPanel(p)}
    ${renderDeliverables(p)}`;
  }

  function bindWorkbenchEvents() {
    $$(".project-item").forEach((el) => el.addEventListener("click", () => selectProject(el.dataset.pid)));
    const btnNew = $("#btn-new-project");
    if (btnNew) btnNew.addEventListener("click", () => { S.showNew = !S.showNew; renderWorkbench(); });
    ["#btn-cancel-new", "#btn-cancel-new2"].forEach((sel) => {
      const el = $(sel); if (el) el.addEventListener("click", () => { S.showNew = false; renderWorkbench(); });
    });
    const btnSample = $("#btn-sample-brief");
    if (btnSample) btnSample.addEventListener("click", async () => {
      try {
        const data = await api("/api/sample-brief");
        const ta = $("#new-brief"); if (ta) ta.value = data.text || "";
        const name = $("#new-name"); if (name && !name.value.trim()) name.value = "滨江创意文化中心（示例）";
        toast("已载入示例任务书，可直接创建项目", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    const btnCreate = $("#btn-create-project");
    if (btnCreate) btnCreate.addEventListener("click", async () => {
      const name = ($("#new-name") || {}).value || "";
      const brief = ($("#new-brief") || {}).value || "";
      if (!name.trim()) return toast("请填写项目名称", "bad");
      if (!brief.trim()) return toast("请粘贴任务书，或点“载入示例任务书”", "bad");
      btnCreate.disabled = true; btnCreate.textContent = "创建中…";
      try {
        const data = await api("/api/projects", { method: "POST", body: { name: name.trim(), brief_text: brief } });
        S.showNew = false;
        await loadProjects();
        toast("项目已创建，点击“开始全流程”即可启动", "ok");
        await selectProject(data.project.id);
      } catch (e) {
        toast(e.message, "bad");
        btnCreate.disabled = false; btnCreate.textContent = "创建项目";
      }
    });
    const btnRefresh = $("#btn-refresh-project");
    if (btnRefresh) btnRefresh.addEventListener("click", async () => { await refreshProject(false); renderWorkbench(); });
    $$("[data-ov-key]").forEach((b) => b.addEventListener("click", (e) => {
      e.preventDefault();
      openOverrideEditor(b.dataset.ovKey);
    }));
    const btnStart = $("#btn-start-flow");
    if (btnStart) btnStart.addEventListener("click", async () => {
      btnStart.disabled = true; btnStart.textContent = "正在启动…";
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/start`, { method: "POST", body: { workers: 3 } });
        S.task = data.task;
        renderWorkbench();
        toast("已开始：AI 完成关键步骤后会停下等您确认", "ok");
        schedulePoll();
      } catch (e) {
        toast(e.message, "bad");
        btnStart.disabled = false; btnStart.textContent = "开始全流程";
      }
    });
    const btnConfirm = $("#btn-confirm-step");
    if (btnConfirm) btnConfirm.addEventListener("click", async () => {
      const comment = (($("#confirm-comment") || {}).value || "").trim();
      btnConfirm.disabled = true;
      try {
        const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/confirm`, { method: "POST", body: { comment } });
        S.task = data.task;
        await refreshProject(true);
        renderWorkbench();
        toast("已确认，继续下一步；AI 仍只提建议，下一步完成后还需您确认", "ok");
        schedulePoll();
      } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
    });
    const btnReject = $("#btn-reject-step");
    if (btnReject) btnReject.addEventListener("click", async () => {
      const comment = (($("#confirm-comment") || {}).value || "").trim();
      if (!comment) return toast("请先写下否决原因，方便后续调整", "bad");
      btnReject.disabled = true;
      try {
        const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/reject`, { method: "POST", body: { comment } });
        S.task = data.task;
        await refreshProject(true);
        renderWorkbench();
        toast("已否决本步，任务已停止", "bad");
      } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
    });
    const btnCancel = $("#btn-cancel-task");
    if (btnCancel) btnCancel.addEventListener("click", async () => {
      btnCancel.disabled = true;
      try {
        const data = await api(`/api/tasks/${encodeURIComponent(S.task.id)}/cancel`, { method: "POST", body: {} });
        S.task = data.task;
        await refreshProject(true);
        renderWorkbench();
        toast("已停止任务", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    const btnFinal = $("#btn-final-confirm");
    if (btnFinal) btnFinal.addEventListener("click", async () => {
      btnFinal.disabled = true;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/confirm-final`, { method: "POST", body: {} });
        S.project = data.project;
        S.task = S.project.active_task || S.task;
        renderWorkbench();
        toast("已确认：成果正式生效，状态为“已确认（用户）”", "ok");
      } catch (e) { toast(e.message, "bad"); renderWorkbench(); }
    });
    bindRefcards();
    bindTemplates();
  }

  function setTplState(t) {
    S.tpl = {
      drafts: t.drafts || [], confirmed: t.confirmed || [], presets: t.presets || [],
      archetypes: t.archetypes || [], header_styles: t.header_styles || [], densities: t.densities || [],
    };
  }

  function tplFieldsHtml(x, t, idPrefix) {
    const opts = (list, sel) => (list && list.length ? list : []).map((o) => `<option value="${esc(o.key)}" ${o.key === sel ? "selected" : ""}>${esc(o.label)}</option>`).join("");
    return `<div class="kb-form">
      <label>模板名称<input class="input" data-tf="name" value="${esc(x.name || "")}" /></label>
      <label>版式结构<select class="select" data-tf="archetype">${opts(t.archetypes, x.archetype)}</select></label>
      <label>标题样式<select class="select" data-tf="header_style">${opts(t.header_styles, x.header_style)}</select></label>
      <label>疏密<select class="select" data-tf="density">${opts(t.densities, x.density)}</select></label>
      <label>背景色<input type="color" data-tf-pal="bg" value="${esc((x.palette || {}).bg || "#F6F2EA")}" style="height:34px;padding:2px" /></label>
      <label>文字色<input type="color" data-tf-pal="ink" value="${esc((x.palette || {}).ink || "#1F2933")}" style="height:34px;padding:2px" /></label>
      <label>强调色<input type="color" data-tf-pal="accent" value="${esc((x.palette || {}).accent || "#B45F3C")}" style="height:34px;padding:2px" /></label>
      <label>卡片色<input type="color" data-tf-pal="panel" value="${esc((x.palette || {}).panel || "#FFFFFF")}" style="height:34px;padding:2px" /></label>
      <label class="wide">版式规则（每行一条）<textarea class="textarea" data-tf="rules" style="min-height:70px">${esc((x.rules || []).join("\n"))}</textarea></label>
      <label class="wide">复用提醒（每行一条）<textarea class="textarea" data-tf="reuse_notes" style="min-height:56px">${esc((x.reuse_notes || []).join("\n"))}</textarea></label>
    </div>`;
  }

  async function loadTemplateExtras() {
    try {
      setTplState(await api("/api/templates"));
    } catch (e) { setTplState({}); }
    if (!S.currentId) { S.tplAssets = []; S.tplApps = []; return; }
    try { S.tplAssets = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/visual-assets`)).items || []; } catch (e) { S.tplAssets = []; }
    try { S.tplApps = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps`)).items || []; } catch (e) { S.tplApps = []; }
  }

  function renderTemplatesCard() {
    const t = S.tpl;
    const draftsHtml = (t.drafts || []).length ? t.drafts.map((d) => `
      <div class="kb-draft" data-tf-card="${esc(d.id)}" style="margin-top:9px">
        <div class="btn-row" style="margin-bottom:7px"><span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span><span class="hint">AI 模板草案，确认后才可复用${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span></div>
        ${tplFieldsHtml(d, t, "draft")}
        <div class="btn-row" style="margin-top:8px">
          <button class="btn" data-tf-save="${esc(d.id)}">保存我的修改</button>
          <button class="btn primary" data-tf-confirm="${esc(d.id)}">确认加入模板库</button>
          <button class="btn" data-tf-del="${esc(d.id)}">删除草稿</button>
        </div>
      </div>`).join("") : `<div class="hint" style="margin-top:8px">暂无模板草案。上传一张图纸/展板参考图，AI 会拆解出版式、配色与规则，供您修改确认。</div>`;
    const confirmed = t.confirmed || [];
    const confirmedHtml = confirmed.length ? confirmed.map((x) => {
      const editing = !!S.tplEdit[x.id];
      return `
      <div class="kb-item" data-tf-confirmed="${esc(x.id)}" style="margin-top:9px">
        <div class="kb-item-head">
          <div class="btn-row" style="gap:6px"><span class="chip green">${esc(x.label || "已确认（用户）")}</span><span class="hint">${esc((t.archetypes.find((a) => a.key === x.archetype) || {}).label || x.archetype || "")} · ${esc(x.kind || "")}${x.edited ? " · 含手动修改" : ""}</span></div>
          <div class="btn-row" style="gap:6px">
            <button class="btn" data-tf-edit="${esc(x.id)}">${editing ? "收起编辑" : "编辑模板"}</button>
            <button class="btn danger" data-tf-confirmed-del="${esc(x.id)}">删除</button>
          </div>
        </div>
        ${editing ? `${tplFieldsHtml(x, t, "confirmed")}<div class="btn-row" style="margin-top:8px"><button class="btn primary" data-tf-confirmed-save="${esc(x.id)}">保存模板修改</button></div>` : `
        <div class="kb-item-title">${esc(x.name)}</div>
        <div class="btn-row" style="gap:6px;margin-top:6px">
          <span class="kb-tag" style="background:${esc((x.palette || {}).bg || "#eee")}">背景</span>
          <span class="kb-tag" style="background:${esc((x.palette || {}).accent || "#eee")};color:#fff">强调</span>
          <span class="hint">${esc((x.rules || []).slice(0, 2).join("；"))}</span>
        </div>`}
      </div>`;
    }).join("") : `<div class="hint" style="margin-top:8px">还没有确认的模板。可从上方上传参考图拆解并确认；也可以直接使用下方的系统预置版式重排。</div>`;
    const presets = t.presets || [];
    const assets = S.tplAssets || [];
    const hasTemplates = confirmed.length + presets.length > 0;
    const applyForm = hasTemplates && assets.length ? `
      <div class="kb-edit-card" style="margin-top:12px">
        <div class="card-desc" style="margin-bottom:7px">用模板重排我的图片（生成的是“AI 建议（待确认）”排版图，不改原图；可以一次选多张批量生成）</div>
        <div class="kb-form">
          <label>选择模板<select class="select" id="tpl-apply-template">
            ${confirmed.length ? `<optgroup label="已确认模板（${confirmed.length}）">${confirmed.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</optgroup>` : ""}
            ${presets.length ? `<optgroup label="系统预置版式（可直接用）">${presets.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</optgroup>` : ""}
          </select></label>
          <label>选择项目里的图纸 / 效果图（可多选，按住 Ctrl 或 Shift）<select class="select" id="tpl-apply-asset" multiple size="5">${assets.map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}</select></label>
          <label>标题（可选；批量时自动加序号）<input class="input" id="tpl-apply-title" maxlength="60" placeholder="例如：方案 A 效果图重排" /></label>
          <label>副标题（可选）<input class="input" id="tpl-apply-subtitle" maxlength="100" placeholder="例如：按参考版式重排，待主创确认" /></label>
          <label class="wide">说明要点（可选，每行一条；不填则显示模板自带规则）<textarea class="textarea" id="tpl-apply-notes" maxlength="2000" style="min-height:64px" placeholder="例如：&#10;方案 A 总平面 · 容积率 1.8 · 限高 36m&#10;中央水院串联各功能体量"></textarea></label>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn primary" id="btn-tpl-apply" ${S.tplBusy ? "disabled" : ""}>${S.tplBusy ? "重排生成中…" : "按模板重排生成排版图"}</button>
          <span class="hint">共 ${assets.length} 张可选图片，一次最多重排 10 张。</span>
        </div>
      </div>` : "";
    const apps = S.tplApps || [];
    const appsHtml = apps.length ? apps.map((a) => `
      <div class="kb-item" style="margin-top:9px">
        <div class="kb-item-head">
          <div class="btn-row" style="gap:6px"><span class="chip ${a.status === "confirmed" ? "green" : "amber"}">${esc(a.label || "AI 建议（待确认）")}</span><span class="hint">模板：${esc(a.template_name || "")}</span></div>
          <div class="btn-row" style="gap:6px">
            <a class="btn" href="${esc(a.image_url)}" target="_blank" rel="noopener">看大图</a>
            ${a.status === "confirmed" ? "" : `<button class="btn primary" data-ta-confirm="${esc(a.id)}">确认采用</button>`}
            <button class="btn danger" data-ta-del="${esc(a.id)}">删除</button>
          </div>
        </div>
        <a href="${esc(a.image_url)}" target="_blank" rel="noopener"><img src="${esc(a.image_url)}" alt="重排预览" style="width:100%;max-width:520px;border:1px solid var(--line);border-radius:10px;margin-top:8px" /></a>
      </div>`).join("") : "";
    return `<div class="card" id="templates-card" style="margin-top:14px">
      <div class="card-head"><div><h3 class="card-title">图纸模板拆解与重排复用</h3><p class="card-desc">上传图纸或展板参考图 → AI 拆出版式、配色、规则（AI 建议，可改）→ 确认入模板库 → 选一张或多张项目里的图纸/效果图按模板重排成新排版图（可填写说明要点；不覆盖原图，需您确认后生效）。没有参考图也可直接用系统预置版式。</p></div></div>
      <div class="btn-row">
        <input class="input" id="tpl-name" maxlength="80" placeholder="模板名称（可选）" style="max-width:280px;padding:7px 9px" />
        <label class="btn primary" style="cursor:pointer">${S.tplBusy ? "处理中…" : "选择图纸/展板参考图并拆解"}<input type="file" id="tpl-file" accept="image/png,image/jpeg,image/webp" style="display:none" /></label>
        <span class="hint">支持 JPG/PNG/WebP，10MB 以内。</span>
      </div>
      ${draftsHtml}
      <div style="margin-top:14px"><div class="card-title" style="font-size:13.5px">已确认模板库（${confirmed.length}）</div>${confirmedHtml}</div>
      ${applyForm}
      ${appsHtml ? `<div style="margin-top:14px"><div class="card-title" style="font-size:13.5px">重排结果（${apps.length}）</div>${appsHtml}</div>` : ""}
    </div>`;
  }

  function bindTemplates() {
    const fileInput = $("#tpl-file");
    if (fileInput) fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file || S.tplBusy) return;
      if (file.size > 10 * 1024 * 1024) { fileInput.value = ""; return toast("图片太大了，请上传 10MB 以内的图片", "bad"); }
      const name = (($("#tpl-name") || {}).value || "").trim();
      const reader = new FileReader();
      reader.onload = async () => {
        S.tplBusy = true;
        renderWorkbench();
        try {
          const t = await api("/api/templates/analyze", { method: "POST", body: { image_data: reader.result, filename: file.name, name } });
          setTplState(t);
          S.tplBusy = false;
          renderWorkbench();
          toast("模板拆解草案已生成（AI 建议，待您确认）", "ok");
        } catch (e) {
          S.tplBusy = false;
          renderWorkbench();
          toast(e.message, "bad");
        }
      };
      reader.readAsDataURL(file);
    });
    const readTpl = (card) => {
      const obj = { palette: {} };
      $$("[data-tf]", card).forEach((el) => { obj[el.dataset.tf] = (el.value || "").trim(); });
      $$("[data-tf-pal]", card).forEach((el) => { obj.palette[el.dataset.tfPal] = (el.value || "").trim(); });
      return obj;
    };
    $$("[data-tf-card]").forEach((card) => {
      const tid = card.dataset.tfCard;
      const saveB = card.querySelector("[data-tf-save]");
      const confB = card.querySelector("[data-tf-confirm]");
      const delB = card.querySelector("[data-tf-del]");
      const apply = (t) => { setTplState(t); renderWorkbench(); };
      if (saveB) saveB.addEventListener("click", async () => {
        try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}`, { method: "POST", body: readTpl(card) })); toast("模板草案修改已保存", "ok"); } catch (e) { toast(e.message, "bad"); }
      });
      if (confB) confB.addEventListener("click", async () => {
        if (!window.confirm("确认把这个模板加入模板库吗？确认后才可用于重排。")) return;
        try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}/confirm`, { method: "POST", body: readTpl(card) })); toast("已确认加入模板库", "ok"); } catch (e) { toast(e.message, "bad"); }
      });
      if (delB) delB.addEventListener("click", async () => {
        if (!window.confirm("确认删除这份模板草案吗？")) return;
        try { apply(await api(`/api/templates/drafts/${encodeURIComponent(tid)}`, { method: "DELETE" })); toast("模板草案已删除", "ok"); } catch (e) { toast(e.message, "bad"); }
      });
    });
    $$("[data-tf-edit]").forEach((b) => b.addEventListener("click", () => {
      const id = b.dataset.tfEdit;
      if (S.tplEdit[id]) delete S.tplEdit[id]; else S.tplEdit[id] = true;
      renderWorkbench();
    }));
    $$("[data-tf-confirmed-save]").forEach((b) => b.addEventListener("click", async () => {
      const id = b.dataset.tfConfirmedSave;
      const card = b.closest("[data-tf-confirmed]");
      if (!card) return;
      try {
        const t = await api(`/api/templates/confirmed/${encodeURIComponent(id)}`, { method: "POST", body: readTpl(card) });
        delete S.tplEdit[id];
        setTplState(t);
        renderWorkbench();
        toast("模板修改已保存", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
    $$("[data-tf-confirmed-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!window.confirm("确认删除这个模板吗？已用它生成的排版图不会被删。")) return;
      try {
        const t = await api(`/api/templates/confirmed/${encodeURIComponent(b.dataset.tfConfirmedDel)}`, { method: "DELETE" });
        setTplState(t);
        renderWorkbench();
        toast("模板已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
    const btnApply = $("#btn-tpl-apply");
    if (btnApply) btnApply.addEventListener("click", async () => {
      const templateId = (($("#tpl-apply-template") || {}).value || "");
      const assetSel = $("#tpl-apply-asset");
      const sourceRels = assetSel ? Array.from(assetSel.selectedOptions).map((o) => o.value) : [];
      const title = (($("#tpl-apply-title") || {}).value || "").trim();
      const subtitle = (($("#tpl-apply-subtitle") || {}).value || "").trim();
      const notes = (($("#tpl-apply-notes") || {}).value || "").trim();
      if (!templateId || !sourceRels.length) return toast("请先选择模板和要重排的图片（可按住 Ctrl 多选）", "bad");
      S.tplBusy = true;
      renderWorkbench();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps`, {
          method: "POST", body: { template_id: templateId, source_rels: sourceRels, title, subtitle, notes },
        });
        S.tplApps = data.items || [];
        S.tplBusy = false;
        renderWorkbench();
        const n = (data.created || []).length || sourceRels.length;
        toast(`已按模板生成 ${n} 张排版图（AI 建议，待您确认）`, "ok");
      } catch (e) {
        S.tplBusy = false;
        renderWorkbench();
        toast(e.message, "bad");
      }
    });
    $$("[data-ta-confirm]").forEach((b) => b.addEventListener("click", async () => {
      if (!window.confirm("确认采用这张重排排版图吗？")) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps/${encodeURIComponent(b.dataset.taConfirm)}`, { method: "POST", body: {} });
        S.tplApps = data.items || [];
        renderWorkbench();
        toast("已确认采用该重排排版图", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
    $$("[data-ta-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!window.confirm("确认删除这张重排排版图吗？")) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/template-apps/${encodeURIComponent(b.dataset.taDel)}`, { method: "DELETE" });
        S.tplApps = data.items || [];
        renderWorkbench();
        toast("重排排版图已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
  }

  async function loadRefcards() {
    if (!S.currentId) { S.refcards = []; return; }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards`);
      S.refcards = data.items || [];
    } catch (e) { S.refcards = []; }
  }

  function renderRefcardsCard() {
    const cards = S.refcards || [];
    const cardsHtml = cards.length ? cards.map((c) => `
      <div class="kb-draft" data-rf-card="${esc(c.id)}" style="${c.status === "confirmed" ? "border-color:#c5dfc8;background:#f8fcf8" : ""}">
        <div class="btn-row" style="margin-bottom:7px;gap:8px;align-items:flex-start">
          ${c.image_url ? `<a href="${esc(c.image_url)}" target="_blank" rel="noopener"><img src="${esc(c.image_url)}" alt="参考图" style="width:92px;height:66px;object-fit:cover;border-radius:8px;border:1px solid var(--line)" /></a>` : ""}
          <div style="flex:1;min-width:0">
            <div class="btn-row" style="gap:6px">
              <span class="chip ${c.status === "confirmed" ? "green" : "amber"}">${esc(c.label || "AI 建议（待确认）")}</span>
              <span class="hint">${esc(c.kind || "参考图")}${c.edited ? " · 含手动修改" : ""}${c.model_name ? " · 模型 " + esc(c.model_name) : ""}</span>
            </div>
            <input class="input" data-rf="title" value="${esc(c.title || "")}" style="margin-top:6px;padding:6px 8px;font-size:12.5px" />
          </div>
        </div>
        <div class="kb-form">
          <label class="wide">AI 看到了什么<textarea class="textarea" data-rf="seen" style="min-height:56px">${esc(c.seen || "")}</textarea></label>
          <label>可借鉴要点（每行一条）<textarea class="textarea" data-rf="borrow" style="min-height:64px">${esc((c.borrow || []).join("\n"))}</textarea></label>
          <label>不要照搬 / 避免（每行一条）<textarea class="textarea" data-rf="avoid" style="min-height:64px">${esc((c.avoid || []).join("\n"))}</textarea></label>
          <label>如何应用到本项目（每行一条）<textarea class="textarea" data-rf="apply" style="min-height:64px">${esc((c.apply || []).join("\n"))}</textarea></label>
          <label>待您确认的问题（每行一条）<textarea class="textarea" data-rf="questions" style="min-height:64px">${esc((c.questions || []).join("\n"))}</textarea></label>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn" data-rf-save="${esc(c.id)}">保存我的修改</button>
          ${c.status === "confirmed" ? `<span class="chip green">已作为参考依据，AI 对话必须遵守</span>` : `<button class="btn primary" data-rf-confirm="${esc(c.id)}">确认采用这张卡</button>`}
          <button class="btn" data-rf-del="${esc(c.id)}">删除</button>
        </div>
      </div>`).join("") : `<div class="hint">暂无解读卡。上传一张参考图或草图，AI 会先给出“AI 建议”解读卡；您确认后才会作为参考依据。</div>`;
    return `<div class="card" id="refcards-card" style="margin-top:14px">
      <div class="card-head">
        <div><h3 class="card-title">参考图 / 草图解读卡</h3><p class="card-desc">上传参考意向、草图或成果图，AI 拆解为可编辑解读卡；标“AI 建议（待确认）”，确认后才作为参考依据并带入 AI 对话；可随时修改、删除。</p></div>
      </div>
      <div class="kb-form">
        <label>图片类型<select class="select" id="ref-kind"><option>参考图</option><option>草图</option><option>成果图</option></select></label>
        <label>名称（可选）<input class="input" id="ref-title" maxlength="80" placeholder="例如：黄昏幕墙参考意向" /></label>
        <label class="wide">补充说明（可选）<input class="input" id="ref-notes" maxlength="500" placeholder="想重点借鉴什么，或希望 AI 重点看什么" /></label>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <label class="btn primary" style="cursor:pointer">${S.refBusy ? "AI 解读中…" : "选择图片并生成解读卡"}<input type="file" id="ref-file" accept="image/png,image/jpeg,image/webp" style="display:none" ${S.refBusy ? "disabled" : ""} /></label>
        <span class="hint">支持 JPG / PNG / WebP，10MB 以内；需要已配置看图模型。生成的是 AI 建议，不会自动修改成果。</span>
      </div>
      <div style="margin-top:10px;display:flex;flex-direction:column;gap:11px">${cardsHtml}</div>
    </div>`;
  }

  function bindRefcards() {
    const fileInput = $("#ref-file");
    if (fileInput) fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file || S.refBusy) return;
      if (file.size > 10 * 1024 * 1024) {
        fileInput.value = "";
        return toast("图片太大了，请上传 10MB 以内的图片", "bad");
      }
      const kind = (($("#ref-kind") || {}).value || "参考图");
      const title = (($("#ref-title") || {}).value || "").trim();
      const notes = (($("#ref-notes") || {}).value || "").trim();
      const reader = new FileReader();
      reader.onload = async () => {
        S.refBusy = true;
        renderWorkbench();
        try {
          const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards`, {
            method: "POST", body: { image_data: reader.result, filename: file.name, kind, title, notes },
          });
          S.refcards = data.items || [];
          S.refBusy = false;
          renderWorkbench();
          toast("解读卡已生成（AI 建议，待您确认）", "ok");
        } catch (e) {
          S.refBusy = false;
          renderWorkbench();
          toast(e.message, "bad");
        }
      };
      reader.readAsDataURL(file);
    });
    const payload = (card) => {
      const obj = {};
      $$("[data-rf]", card).forEach((el) => { obj[el.dataset.rf] = (el.value || "").trim(); });
      return obj;
    };
    $$("[data-rf-card]").forEach((card) => {
      const cid = card.dataset.rfCard;
      const saveB = card.querySelector("[data-rf-save]");
      const confB = card.querySelector("[data-rf-confirm]");
      const delB = card.querySelector("[data-rf-del]");
      if (saveB) saveB.addEventListener("click", async () => {
        try {
          const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}`, { method: "POST", body: payload(card) });
          S.refcards = data.items || [];
          renderWorkbench();
          toast("解读卡修改已保存", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (confB) confB.addEventListener("click", async () => {
        if (!window.confirm("确认采用这张解读卡吗？确认后它会作为参考依据带入 AI 对话。")) return;
        try {
          const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}/confirm`, { method: "POST", body: payload(card) });
          S.refcards = data.items || [];
          renderWorkbench();
          toast("已确认采用，后续 AI 对话会遵守这条参考依据", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (delB) delB.addEventListener("click", async () => {
        if (!window.confirm("确认删除这张解读卡吗？")) return;
        try {
          const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/refcards/${encodeURIComponent(cid)}`, { method: "DELETE" });
          S.refcards = data.items || [];
          renderWorkbench();
          toast("解读卡已删除", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
    });
  }

  function scrollLog() {
    const el = $("#task-log");
    if (el) el.scrollTop = el.scrollHeight;
  }

  // ---------- 模型设置视图 ----------
  function renderModels() {
    const view = $("#view");
    const kindOptions = [
      ["text", "文本对话"], ["vision", "看图理解"], ["image", "生成图片"],
      ["video", "生成视频"], ["embedding", "知识检索"],
    ].map(([v, l]) => `<option value="${v}">${l}</option>`).join("");
    const listHtml = S.models.length ? S.models.map((m) => {
      const res = S.modelTest[m.id];
      const busy = !!S.modelBusy[m.id];
      return `<div class="model-item">
        <div class="model-top">
          <div>
            <span class="model-name">${esc(m.name)}</span>
            <span class="chip gray" style="margin-left:6px">${esc(m.kind_label)}</span>
            ${m.is_default ? `<span class="chip green" style="margin-left:4px">该用途默认</span>` : ""}
            ${m.has_key ? `<span class="chip gray" style="margin-left:4px">密钥 ${esc(m.key_hint)}</span>` : `<span class="chip gray" style="margin-left:4px">无密钥（本地模型）</span>`}
          </div>
          <div class="btn-row">
            <button class="btn" data-mtest="${esc(m.id)}" ${busy ? "disabled" : ""}>${busy ? "测试中…" : "测试连接"}</button>
            ${m.is_default ? "" : `<button class="btn" data-mdefault="${esc(m.id)}">设为默认</button>`}
            <button class="btn danger" data-mdel="${esc(m.id)}">删除</button>
          </div>
        </div>
        <div class="model-info">接口地址：${esc(m.base_url)} ｜ 模型名：${esc(m.model)} ｜ 超时：${esc(m.timeout)} 秒</div>
        ${res ? `<div class="model-result ${res.ok ? "ok" : "bad"}">${res.ok ? `连接成功（${res.latency_ms} ms）· 回复：${esc(res.reply || "—")}` : `连接失败：${esc(res.error)}`}</div>` : ""}
      </div>`;
    }).join("") : `<div class="empty">还没有配置模型。开发期可以先使用免费模型或本地模型（如 Ollama）；不配置也能用本地离线引擎出图，只是暂时没有 AI 对话与识图。</div>`;
    view.innerHTML = `
      <div class="card">
        <div class="card-head">
          <div><h3 class="card-title">添加模型来源</h3><p class="card-desc">支持 OpenAI 兼容接口：OpenRouter、各主流厂商的兼容地址、本地 Ollama（如 http://localhost:11434/v1）等。</p></div>
        </div>
        <div class="model-form">
          <div class="field"><label>显示名称</label><input class="input" id="m-name" placeholder="例如：OpenRouter 免费文本" /></div>
          <div class="field"><label>用途</label><select class="select" id="m-kind">${kindOptions}</select></div>
          <div class="field"><label>接口地址（Base URL）</label><input class="input" id="m-base" placeholder="https://openrouter.ai/api/v1" /></div>
          <div class="field"><label>模型名</label><input class="input" id="m-model" placeholder="供应商提供的模型 ID" /></div>
          <div class="field full"><label>API Key（可留空用于本地模型）</label><input class="input" id="m-key" type="password" autocomplete="off" placeholder="只在本机用 Windows 系统加密保存，界面只显示尾号" /></div>
          <div class="field full"><label>超时（秒）</label><input class="input" id="m-timeout" type="number" min="5" max="600" value="60" style="max-width:160px" /></div>
        </div>
        <div class="form-actions">
          <div class="hint">安全说明：密钥不会写入项目、日志或 Git；删除模型会同时删除本机保存的密钥。开发期建议先用免费额度跑通。</div>
          <button class="btn primary" id="btn-add-model">保存模型</button>
        </div>
      </div>
      <div class="card">
        <div class="card-head">
          <div><h3 class="card-title">已配置的模型（${S.models.length}）</h3><p class="card-desc">测试只发送一条“连接测试”短消息；若失败会显示原因，不会显示您的密钥。</p></div>
          <button class="btn" id="btn-reload-models">刷新</button>
        </div>
        <div class="model-list">${listHtml}</div>
      </div>`;
    bindModelEvents();
  }

  function bindModelEvents() {
    const btnAdd = $("#btn-add-model");
    if (btnAdd) btnAdd.addEventListener("click", async () => {
      const payload = {
        name: (($("#m-name") || {}).value || "").trim(),
        kind: (($("#m-kind") || {}).value || "text"),
        base_url: (($("#m-base") || {}).value || "").trim(),
        model: (($("#m-model") || {}).value || "").trim(),
        api_key: (($("#m-key") || {}).value || "").trim(),
        timeout: Number((($("#m-timeout") || {}).value || 60)),
      };
      btnAdd.disabled = true;
      try {
        await api("/api/models", { method: "POST", body: payload });
        toast("模型已保存，密钥已本机加密", "ok");
        await loadModels();
        renderModels();
      } catch (e) { toast(e.message, "bad"); btnAdd.disabled = false; }
    });
    const btnReload = $("#btn-reload-models");
    if (btnReload) btnReload.addEventListener("click", async () => { await loadModels(); renderModels(); });
    $$("[data-mtest]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.dataset.mtest;
      S.modelBusy[id] = true; renderModels();
      try {
        const data = await api(`/api/models/${encodeURIComponent(id)}/test`, { method: "POST", body: {} });
        S.modelTest[id] = data.result;
      } catch (e) {
        S.modelTest[id] = { ok: false, error: e.message };
      }
      S.modelBusy[id] = false;
      renderModels();
    }));
    $$("[data-mdefault]").forEach((btn) => btn.addEventListener("click", async () => {
      try {
        await api(`/api/models/${encodeURIComponent(btn.dataset.mdefault)}/default`, { method: "POST", body: {} });
        await loadModels(); renderModels();
        toast("已设为该用途的默认模型", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
    $$("[data-mdel]").forEach((btn) => btn.addEventListener("click", async () => {
      if (!window.confirm("确定删除这个模型来源吗？本机保存的密钥也会一起删除。")) return;
      try {
        await api(`/api/models/${encodeURIComponent(btn.dataset.mdel)}`, { method: "DELETE" });
        await loadModels(); renderModels();
        toast("已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
  }

  // ---------- AI 员工与对话视图 ----------
  function renderMinutes() {
    const d = S.minutes.draft;
    const confirmed = S.minutes.confirmed || [];
    const confirmedHtml = confirmed.length ? `<div class="minutes-confirmed">
      <div class="card-desc" style="margin-bottom:6px">已确认写入项目的纪要（正式文件）：</div>
      ${confirmed.map((m) => `<a class="minutes-link" href="${esc(m.url)}" target="_blank" rel="noopener">
        <span class="chip green">已确认（用户）</span>
        <span>${esc(m.title)} · ${esc(m.at)}</span>
        <span style="color:var(--accent)">打开 ↗</span>
      </a>`).join("")}
    </div>` : "";
    return `<div class="card" style="margin-top:16px" id="minutes-card">
      <div class="card-head">
        <div>
          <h3 class="card-title">主创讨论纪要</h3>
          <p class="card-desc">把上面的讨论整理成纪要草稿（AI 建议）→ 您可以直接修改 → 点确认后才写入项目正式文件。</p>
        </div>
        <button class="btn" id="btn-minutes-gen" ${S.minutesBusy ? "disabled" : ""}>${S.minutesBusy ? "整理中…" : (d ? "重新生成纪要（AI 建议）" : "整理成纪要（AI 建议）")}</button>
      </div>
      ${d ? `
        <div class="minutes-draft">
          <div class="btn-row" style="margin-bottom:8px">
            <span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span>
            <span class="hint">${d.edited ? "已包含您的手动修改" : "AI 草稿尚未确认"}${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span>
          </div>
          <textarea class="textarea" id="minutes-editor" style="min-height:230px">${esc(d.content)}</textarea>
          <div class="btn-row" style="margin-top:10px">
            <button class="btn" id="btn-minutes-save">保存我的修改</button>
            <button class="btn primary" id="btn-minutes-confirm">确认并写入项目</button>
            <span class="hint">确认前只保存在草稿区，不进入正式成果。</span>
          </div>
        </div>` : `<div class="hint" style="padding:6px 0 2px">${S.chatMessages.length ? "讨论已就绪，点击右上角按钮即可生成纪要草稿（需要文本模型）。" : "先在右侧和 AI 员工讨论，再回来整理纪要。"}</div>`}
      ${confirmedHtml}
    </div>`;
  }

  function renderTeam() {
    const view = $("#view");
    if (!S.projects.length) {
      view.innerHTML = `<div class="card"><div class="empty">还没有项目。请先到“工作台”新建项目（可载入示例任务书），再和 AI 员工讨论。</div></div>`;
      return;
    }
    const project = S.projects.find((p) => p.id === S.currentId) || S.projects[0];
    const activeRole = S.roles.find((r) => r.id === S.chatRoleId) || { id: "", name: "AI 员工", duty: "", boundary: "", strengths: "" };
    const roleCards = S.roles.map((r) => `
      <button class="role-card ${r.id === S.chatRoleId ? "active" : ""}" data-role="${esc(r.id)}">
        <div class="role-head">
          <span class="role-avatar">${esc(r.short || r.name.slice(0, 2))}</span>
          <span class="role-name">${esc(r.name)}</span>
        </div>
        <div class="role-duty">${esc(r.duty)}</div>
        <div class="role-boundary">边界：${esc(r.boundary)}</div>
      </button>`).join("");
    const msgs = S.chatMessages.length ? S.chatMessages.map((m) => {
      if (m.role === "user") {
        return `<div class="msg user">
          <div class="msg-meta">${esc(m.at || "")}</div>
          <div class="msg-bubble">${esc(m.content)}</div>
          ${m.image_url ? `<img class="msg-image" src="${esc(m.image_url)}" alt="用户上传的图片" />` : ""}
        </div>`;
      }
      return `<div class="msg assistant">
        <div class="msg-meta">
          <span>${esc(m.role_name || activeRole.name)}</span>
          ${m.model_name ? `<span>· 模型 ${esc(m.model_name)}</span>` : ""}
          <span class="msg-label">${esc(m.label || "AI 建议（待确认）")}</span>
          <span>${esc(m.at || "")}</span>
        </div>
        <div class="msg-bubble">${formatChat(m.content)}</div>
      </div>`;
    }).join("") : `<div class="chat-empty">这是您和「${esc(activeRole.name)}」的讨论区。<br/>AI 会自动读取项目任务书要点和当前确认状态作为背景，只提建议；<b>是否采纳、是否修改，都由您决定。</b><br/>试试问：“结合当前指标，你建议我优先确认哪一步？”</div>`;
    const projOptions = S.projects.map((p) => `<option value="${esc(p.id)}" ${p.id === project.id ? "selected" : ""}>${esc(p.name)}</option>`).join("");
    view.innerHTML = `
      <div class="principle-banner" style="margin-top:0">
        <span>◆</span>
        <div><b>AI 员工只做辅助：</b>它们可以帮您分析、写建议、整理要点，但<b>不能替您做决定</b>。每条 AI 回复均标为“AI 建议（待确认）”；您认可后才可落实到项目中。</div>
      </div>
      <div class="team-layout">
        <div class="card" style="padding:15px">
          <div class="card-head" style="margin-bottom:10px">
            <div><h3 class="card-title">AI 员工团队</h3><p class="card-desc">点击选择一位员工对话（${S.roles.length} 个岗位）</p></div>
          </div>
          <div class="role-grid">${roleCards}</div>
        </div>
        <div>
        <div class="card chat-panel">
          <div class="chat-top">
            <div>
              <h3 class="card-title">与「${esc(activeRole.name)}」讨论</h3>
              <p class="card-desc">${esc(activeRole.duty || "")}</p>
            </div>
            <div class="btn-row">
              <span class="hint">项目：</span>
              <select class="select" id="chat-project" style="max-width:230px;padding:6px 9px">${projOptions}</select>
            </div>
          </div>
          ${renderIntents()}
          ${S.models.length ? "" : `<div class="principle-banner" style="margin:8px 0 10px"><span>!</span><div>尚未配置文本模型，暂时不能对话。请先到 <a href="#models" style="color:#9a4312;font-weight:700">模型设置</a> 添加并测试连接；不配置模型仍可使用工作台的本地离线出图。</div></div>`}
          <div class="chat-messages" id="chat-messages">${msgs}</div>
          <div class="chat-compose">
            <textarea class="textarea" id="chat-input" placeholder="向 ${esc(activeRole.name)} 提问或提出您的想法…（Ctrl+Enter 发送）"></textarea>
            <div class="compose-actions">
              <button class="btn" id="btn-vision" ${S.visionBusy ? "disabled" : ""} title="上传草图、参考图或成果图，让 AI 看图提建议">${S.visionBusy ? "看图分析中…" : "看图提建议"}</button>
              <button class="btn primary" id="chat-send" ${S.chatBusy ? "disabled" : ""}>${S.chatBusy ? "思考中…" : "发送"}</button>
            </div>
          </div>
          <input type="file" id="vision-file" accept="image/*" style="display:none" />
          <div class="hint" style="margin-top:7px">AI 会带入任务书要点、成果状态与确认状态；回复仅作建议，不会自动改动任何成果。点“看图提建议”可上传草图 / 参考图 / 效果图，让 AI 解读后给您建议（同样只算 AI 建议）。</div>
        </div>
        ${renderMinutes()}
        </div>
      </div>`;
    bindTeam();
    const box = $("#chat-messages");
    if (box) box.scrollTop = box.scrollHeight;
  }

  async function sendChat() {
    const ta = $("#chat-input");
    const text = ((ta && ta.value) || "").trim();
    if (!text) return toast("请先写下您的问题或想法", "bad");
    if (!S.currentId) return toast("请先选择项目", "bad");
    S.chatBusy = true;
    renderTeam();
    const ta2 = $("#chat-input"); if (ta2) ta2.value = text;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/chat`, {
        method: "POST", body: { role_id: S.chatRoleId, text },
      });
      S.chatMessages = data.messages || [];
      S.chatBusy = false;
      renderTeam();
    } catch (e) {
      S.chatBusy = false;
      renderTeam();
      const ta3 = $("#chat-input"); if (ta3) ta3.value = text;
      toast(e.message, "bad");
    }
  }

  function bindTeam() {
    $$("[data-role]").forEach((btn) => btn.addEventListener("click", () => {
      S.chatRoleId = btn.dataset.role;
      renderTeam();
    }));
    const sel = $("#chat-project");
    if (sel) sel.addEventListener("change", async () => {
      S.currentId = sel.value;
      await loadChat();
      await loadMinutes();
      await loadIntents();
      renderTeam();
    });
    const intentInput = $("#intent-input");
    const addIntent = async () => {
      const text = ((intentInput && intentInput.value) || "").trim();
      if (!text) return toast("请先写下您的约束或修改意见", "bad");
      if (!S.currentId) return toast("请先选择项目", "bad");
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/intents`, {
          method: "POST", body: { text },
        });
        S.intents = data.items || [];
        renderTeam();
        toast("约束已记录（已确认·用户），AI 后续会遵守", "ok");
      } catch (e) { toast(e.message, "bad"); }
    };
    const btnIntent = $("#btn-intent-add");
    if (btnIntent) btnIntent.addEventListener("click", addIntent);
    if (intentInput) intentInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); addIntent(); }
    });
    $$("[data-intent-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!S.currentId) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/intents/${encodeURIComponent(b.dataset.intentDel)}`, { method: "DELETE" });
        S.intents = data.items || [];
        renderTeam();
        toast("约束已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
    const btn = $("#chat-send");
    if (btn) btn.addEventListener("click", sendChat);
    const btnVision = $("#btn-vision");
    const fileVision = $("#vision-file");
    if (btnVision && fileVision) {
      btnVision.addEventListener("click", () => {
        if (!S.currentId) return toast("请先选择项目", "bad");
        if (S.visionBusy) return;
        fileVision.click();
      });
      fileVision.addEventListener("change", () => {
        const file = fileVision.files && fileVision.files[0];
        if (!file) return;
        if (!S.currentId) return toast("请先选择项目", "bad");
        const question = (($("#chat-input") || {}).value || "").trim();
        const reader = new FileReader();
        reader.onload = async () => {
          fileVision.value = "";
          S.visionBusy = true;
          renderTeam();
          try {
            const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/vision`, {
              method: "POST",
              body: { role_id: S.chatRoleId, filename: file.name, question, image_data: reader.result },
            });
            S.chatMessages = data.messages || [];
            S.visionBusy = false;
            renderTeam();
            toast("AI 已看图并给出建议（AI 建议，待您确认）", "ok");
          } catch (e) {
            S.visionBusy = false;
            renderTeam();
            const ta4 = $("#chat-input"); if (ta4 && question) ta4.value = question;
            toast(e.message, "bad");
          }
        };
        reader.readAsDataURL(file);
      });
    }
    const ta = $("#chat-input");
    if (ta) ta.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); sendChat(); }
    });
    const btnGen = $("#btn-minutes-gen");
    if (btnGen) btnGen.addEventListener("click", async () => {
      if (!S.currentId) return toast("请先选择项目", "bad");
      if (!S.chatMessages.length) return toast("还没有对话内容，请先和 AI 员工讨论几句", "bad");
      S.minutesBusy = true;
      renderTeam();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/minutes/generate`, { method: "POST", body: {} });
        S.minutes = data.state;
        S.minutesBusy = false;
        renderTeam();
        toast("纪要草稿已生成（AI 建议，待您确认）", "ok");
      } catch (e) {
        S.minutesBusy = false;
        renderTeam();
        toast(e.message, "bad");
      }
    });
    const btnSave = $("#btn-minutes-save");
    if (btnSave) btnSave.addEventListener("click", async () => {
      const content = (($("#minutes-editor") || {}).value || "").trim();
      if (!content) return toast("纪要内容不能为空", "bad");
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/minutes/draft`, { method: "POST", body: { content } });
        S.minutes = data.state;
        renderTeam();
        toast("已保存您的修改；确认后才写入正式文件", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    const btnConfirmMinutes = $("#btn-minutes-confirm");
    if (btnConfirmMinutes) btnConfirmMinutes.addEventListener("click", async () => {
      const content = (($("#minutes-editor") || {}).value || "").trim();
      if (!content) return toast("纪要内容不能为空", "bad");
      if (!window.confirm("确认将这份纪要写入项目正式文件吗？确认后状态为“已确认（用户）”。")) return;
      btnConfirmMinutes.disabled = true;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/minutes/confirm`, { method: "POST", body: { content } });
        S.minutes = data.state;
        renderTeam();
        toast("纪要已确认并写入项目正式文件", "ok");
      } catch (e) { btnConfirmMinutes.disabled = false; toast(e.message, "bad"); }
    });
  }

  // ---------- 知识库视图 ----------
  async function loadKb() {
    try {
      const data = await api("/api/kb");
      S.kb = data;
    } catch (e) {
      S.kb = { total: 0, categories: [], entries: [], drafts: [] };
      toast(e.message, "bad");
    }
  }

  function kbCategories() {
    return (S.kb && S.kb.categories) || [
      { key: "regulation", label: "规范标准" }, { key: "principle", label: "设计原理" },
      { key: "typology", label: "类型策略" }, { key: "case", label: "案例参考" },
      { key: "material", label: "材料构造" }, { key: "climate", label: "气候地域" },
      { key: "presentation", label: "表达汇报" }, { key: "lesson", label: "经验复盘" },
    ];
  }

  function kbCatOptions(selected) {
    return kbCategories().map((c) => `<option value="${esc(c.key)}" ${c.key === selected ? "selected" : ""}>${esc(c.label)}</option>`).join("");
  }

  function kbFolders() {
    return (S.kb && S.kb.folders) || [];
  }

  function kbFolderOptions(selected, topOnly) {
    const folders = kbFolders();
    const opts = [`<option value="">${topOnly ? "顶层文件夹" : "未分组（不放进文件夹）"}</option>`];
    const add = (parentId, depth) => {
      folders.filter((f) => (f.parent_id || "") === parentId).forEach((f) => {
        opts.push(`<option value="${esc(f.id)}" ${f.id === selected ? "selected" : ""}>${depth ? "　└ " : ""}${esc(f.name)}</option>`);
        if (!topOnly && !depth) add(f.id, depth + 1);
      });
    };
    add("", 0);
    return opts.join("");
  }

  function kbFolderTreeIds(folderId) {
    const ids = [folderId];
    kbFolders().forEach((f) => { if ((f.parent_id || "") === folderId) ids.push(f.id); });
    return ids;
  }

  function renderKbFoldersCard(kb) {
    const folders = kbFolders();
    const tops = folders.filter((f) => !(f.parent_id || ""));
    const chip = (fid, label, count, depth) => `<button class="kb-folder-chip ${S.kbFolder === fid ? "active" : ""}" data-kb-folder="${esc(fid)}" style="${depth ? "margin-left:16px" : ""}">${depth ? "└ " : ""}${esc(label)}（${count || 0}）</button>`;
    const chips = [chip("", "全部", kb.total || 0, 0), chip("__none__", "未分组", kb.ungrouped || 0, 0)];
    tops.forEach((f) => {
      chips.push(chip(f.id, f.name, f.count, 0));
      folders.filter((c) => (c.parent_id || "") === f.id).forEach((c) => chips.push(chip(c.id, c.name, c.count, 1)));
    });
    const selected = folders.find((f) => f.id === S.kbFolder);
    const topOptions = [`<option value="">顶层文件夹</option>`]
      .concat(tops.map((f) => `<option value="${esc(f.id)}">${esc(f.name)}</option>`)).join("");
    return `<div class="card" style="margin-top:14px" id="kb-folders-card">
      <div class="card-head">
        <div><h3 class="card-title">专题文件夹（${folders.length}）</h3><p class="card-desc">用文件夹按专题整理知识（最多两层，例如“本地规范 / 退线”）；点击文件夹可只看这里面的知识，与上方 8 大类别、搜索可同时使用。删除文件夹不会删知识，里面的知识会回到上一级或“未分组”。</p></div>
      </div>
      <div class="kb-folder-bar">${chips.join("")}</div>
      <div class="kb-import-row" style="margin-top:9px">
        <select class="select" id="kb-folder-parent" style="max-width:190px;padding:7px 9px">${topOptions}</select>
        <input class="input" id="kb-folder-name" maxlength="40" placeholder="新文件夹名称，例如：江南建筑 / 屋面做法" style="max-width:300px" />
        <button class="btn primary" id="btn-kb-folder-add">新建文件夹</button>
        <span class="hint">${folders.length >= 60 ? "文件夹已达上限 60 个" : "放在顶层，或选一个顶层文件夹作为上级"}</span>
      </div>
      ${selected ? `<div class="kb-import-row" style="margin-top:8px">
        <span class="hint">当前文件夹：</span>
        <input class="input" id="kb-folder-rename" maxlength="40" value="${esc(selected.name)}" style="max-width:300px" />
        <button class="btn" id="btn-kb-folder-rename">改名</button>
        <button class="btn danger" id="btn-kb-folder-del">删除文件夹</button>
      </div>` : ""}
    </div>`;
  }

  function renderKbEditForm() {
    const e = S.kbEditing;
    if (!e) return `<button class="btn" id="btn-kb-new">＋ 新增一条知识</button>`;
    return `<div class="kb-edit-card">
      <div class="card-desc" style="margin-bottom:8px">${e.id ? "修改知识：" + esc(e.id) : "新增一条知识（由您直接确认）"}</div>
      <div class="kb-form">
        <label>类别<select class="select" data-ef="category">${kbCatOptions(e.category || "principle")}</select></label>
        <label>标题<input class="input" data-ef="title" maxlength="120" value="${esc(e.title || "")}" /></label>
        <label class="wide">摘要<textarea class="textarea" data-ef="summary" style="min-height:64px">${esc(e.summary || "")}</textarea></label>
        <label>标签（逗号分隔）<input class="input" data-ef="tags" value="${esc(e.tags || "")}" /></label>
        <label>来源<input class="input" data-ef="source" value="${esc(e.source || "主创补充")}" /></label>
        <label>所属文件夹<select class="select" data-ef="folder_id">${kbFolderOptions(e.folder_id || "")}</select></label>
        <label class="wide">要点（每行一条）<textarea class="textarea" data-ef="content" style="min-height:76px">${esc(e.content || "")}</textarea></label>
      </div>
      <div class="btn-row" style="margin-top:9px">
        <button class="btn primary" id="btn-kb-save">${e.id ? "保存修改" : "确认新增"}</button>
        <button class="btn" id="btn-kb-cancel">取消</button>
      </div>
    </div>`;
  }

  function renderKb() {
    const view = $("#view");
    const kb = S.kb || { total: 0, categories: [], entries: [], drafts: [] };
    const cats = kbCategories();
    const q = (S.kbQuery || "").trim().toLowerCase();
    const folderFilter = S.kbFolder || "";
    const folderIds = folderFilter && folderFilter !== "__none__" ? kbFolderTreeIds(folderFilter) : [];
    const entries = (kb.entries || []).filter((e) => {
      if (S.kbCategory && e.category !== S.kbCategory) return false;
      if (folderFilter === "__none__") { if (e.folder_id) return false; }
      else if (folderFilter) { if (!folderIds.includes(e.folder_id || "")) return false; }
      if (!q) return true;
      return [e.id, e.title, e.summary, (e.tags || []).join(" "), e.source, (e.content || []).join(" ")]
        .join(" ").toLowerCase().includes(q);
    });
    const folderNow = (kb.folders || []).find((f) => f.id === folderFilter);
    const drafts = kb.drafts || [];
    const draftHtml = drafts.length ? drafts.map((d) => `
      <div class="kb-draft" data-draft-card="${esc(d.id)}">
        ${d.image_url ? `<div class="kb-draft-img"><a href="${esc(d.image_url)}" target="_blank" rel="noopener"><img src="${esc(d.image_url)}" alt="知识图片" /></a><span class="hint">来自图片：${esc(d.image_kind || "参考图")}${d.image_name ? " · " + esc(d.image_name) : ""}；确认入库后会挂在知识条目上</span></div>` : ""}
        <div class="btn-row" style="margin-bottom:7px">
          <span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span>
          <span class="hint">${d.edited ? "已包含您的手动修改" : "AI 草稿，尚未入库"} · 来源 ${esc(d.source || "导入资料")}${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span>
        </div>
        <div class="kb-form">
          <label>类别<select class="select" data-df="category">${kbCatOptions(d.category)}</select></label>
          <label>标题<input class="input" data-df="title" maxlength="120" value="${esc(d.title || "")}" /></label>
          <label class="wide">摘要<textarea class="textarea" data-df="summary" style="min-height:62px">${esc(d.summary || "")}</textarea></label>
          <label>标签（逗号分隔）<input class="input" data-df="tags" value="${esc((d.tags || []).join(", "))}" /></label>
          <label>来源<input class="input" data-df="source" value="${esc(d.source || "")}" /></label>
          <label>确认后放入文件夹<select class="select" data-df="folder_id">${kbFolderOptions(d.folder_id || "")}</select></label>
          <label class="wide">要点（每行一条）<textarea class="textarea" data-df="content" style="min-height:72px">${esc((d.content || []).join("\n"))}</textarea></label>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn" data-draft-save="${esc(d.id)}">保存我的修改</button>
          <button class="btn primary" data-draft-confirm="${esc(d.id)}">确认入库</button>
          <button class="btn" data-draft-del="${esc(d.id)}">删除草稿</button>
        </div>
      </div>`).join("") : `<div class="hint">暂无待确认草稿。在下面粘贴资料或选择 .md / .txt 文件，AI 会整理成建议卡片。</div>`;

    const entriesHtml = entries.length ? entries.map((e) => `
      <div class="kb-item">
        <div class="kb-item-head">
          <div class="btn-row" style="gap:6px">
            <span class="chip">${esc(e.category_label || e.category)}</span>
            <span class="hint">${esc(e.id)} · 来源：${esc(e.source || "—")}${e.source_type ? "（" + esc(e.source_type) + "）" : ""}</span>
          </div>
          <div class="btn-row" style="gap:6px">
            <button class="btn" data-kb-edit="${esc(e.id)}">编辑</button>
            <button class="btn danger" data-kb-del="${esc(e.id)}">删除</button>
          </div>
        </div>
        <div class="kb-item-body">
          ${e.image_url ? `<a href="${esc(e.image_url)}" target="_blank" rel="noopener" title="查看大图"><img class="kb-item-thumb" src="${esc(e.image_url)}" alt="知识配图" /></a>` : ""}
          <div style="flex:1;min-width:0">
            <div class="kb-item-title">${esc(e.title)}${e.folder_name ? ` <span class="kb-tag folder">文件夹：${esc(e.folder_name)}</span>` : ""}</div>
            <div class="kb-item-summary">${esc(e.summary)}</div>
            ${(e.content || []).length ? `<ul class="kb-item-points">${e.content.slice(0, 6).map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
            ${(e.tags || []).length ? `<div class="kb-tags">${e.tags.map((t) => `<span class="kb-tag">#${esc(t)}</span>`).join("")}</div>` : ""}
          </div>
        </div>
      </div>`).join("") : `<div class="empty">没有匹配的知识条目。可以换个关键词，或点“清除筛选”。</div>`;

    view.innerHTML = `
      <div class="principle-banner" style="margin-top:0">
        <span>◆</span>
        <div><b>知识库是设计依据：</b>您可随时新增、修改、删除知识；导入资料时 AI 只生成“AI 建议（待确认）”卡片，您确认后才入库，也可以先手动修改。</div>
      </div>
      <div class="kb-stats">
        <div class="kb-stat"><b>${kb.total || 0}</b><span>知识条目</span></div>
        ${cats.map((c) => `<button class="kb-stat cat ${S.kbCategory === c.key ? "active" : ""}" data-kb-cat="${esc(c.key)}" title="只看该类知识"><b>${c.count || 0}</b><span>${esc(c.label)}</span></button>`).join("")}
        <div class="kb-stat"><b>${drafts.length}</b><span>待确认草稿</span></div>
      </div>

      ${renderKbFoldersCard(kb)}

      <div class="card" style="margin-top:14px">
        <div class="card-head">
          <div>
            <h3 class="card-title">导入资料，让 AI 整理成知识卡片</h3>
            <p class="card-desc">支持粘贴文字、选择多个文件，或直接选择整个资料文件夹导入（.md / .txt / .docx，一次最多 20 份；PDF 请先另存为 Word 或文本，图片暂不支持）。生成的是“AI 建议（待确认）”草稿，确认后才进入知识库。</p>
          </div>
          <div class="btn-row">
            <label class="btn" style="cursor:pointer">选择资料文件<input type="file" id="kb-import-file" accept=".md,.txt,.markdown,.docx,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document" style="display:none" /></label>
            <label class="btn" style="cursor:pointer">选择文件夹导入<input type="file" id="kb-import-dir" webkitdirectory multiple style="display:none" /></label>
          </div>
        </div>
        <div class="kb-import-row">
          <input class="input" id="kb-import-source" placeholder="资料名称（例如：某市规划技术规定 / 案例文章标题）" style="max-width:360px" />
          <select class="select" id="kb-import-folder" style="max-width:210px;padding:7px 9px" title="导入的知识草稿默认放在哪个文件夹">${kbFolderOptions(folderNow ? folderNow.id : "")}</select>
          <button class="btn primary" id="btn-kb-extract" ${S.kbExtractBusy ? "disabled" : ""}>${S.kbExtractBusy ? "AI 整理中…" : "AI 整理为知识卡片（AI 建议）"}</button>
        </div>
        ${S.kbImportMsg ? `<div class="hint" id="kb-import-status" style="margin-top:7px">${esc(S.kbImportMsg)}</div>` : `<div class="hint" id="kb-import-status" style="margin-top:7px"></div>`}
        <div class="kb-import-row" style="margin-top:9px">
          <select class="select" id="kb-img-kind" style="max-width:170px;padding:7px 9px" title="图片类型">
            <option>参考图</option><option>意向图</option><option>规范条文截图</option>
          </select>
          <input class="input" id="kb-img-notes" maxlength="300" placeholder="图片补充说明（可选）：想重点记录什么" style="max-width:320px" />
          <label class="btn" style="cursor:pointer">${S.kbExtractBusy ? "AI 整理中…" : "上传图片生成知识草稿"}<input type="file" id="kb-import-image" accept="image/png,image/jpeg,image/webp" style="display:none" /></label>
          <span class="hint">支持 JPG / PNG / WebP（10MB 内）；图片只存本机、不进 Git；规范条文截图请务必核对原文。</span>
        </div>
        <textarea class="textarea" id="kb-import-text" placeholder="把资料文字粘贴到这里（至少 20 字；单次建议不超过 12000 字）…" style="min-height:110px;margin-top:8px"></textarea>
        <div class="kb-draft-list" style="margin-top:12px">${draftHtml}</div>
      </div>

      <div class="kb-columns" style="margin-top:14px">
        <div class="card">
          <div class="card-head">
            <div><h3 class="card-title">新增 / 修改知识</h3><p class="card-desc">直接编辑即生效（属于您确认的知识）；也可以先点右侧条目里的“编辑”，在“所属文件夹”里改归属。</p></div>
          </div>
          ${renderKbEditForm()}
        </div>
        <div class="card">
          <div class="card-head">
            <div><h3 class="card-title">现有知识（${entries.length} / ${kb.total || 0}）</h3><p class="card-desc">${[
              S.kbCategory ? "只看类别：" + esc((cats.find((c) => c.key === S.kbCategory) || {}).label || S.kbCategory) : "",
              folderFilter === "__none__" ? "只看未分组" : (folderNow ? "只看文件夹：" + esc(folderNow.name) : ""),
            ].filter(Boolean).join(" · ") || "显示全部类别"}</p></div>
            <div class="btn-row">
              <input class="input" id="kb-search-input" value="${esc(S.kbQuery || "")}" placeholder="搜索标题 / 摘要 / 标签…" style="width:210px;padding:7px 9px" />
              <button class="btn" id="btn-kb-search">搜索</button>
              <button class="btn" id="btn-kb-clear">清除筛选</button>
            </div>
          </div>
          <div class="kb-list">${entriesHtml}</div>
        </div>
      </div>`;
    bindKb();
  }

  function bindKb() {
    $$("[data-kb-cat]").forEach((b) => b.addEventListener("click", () => {
      S.kbCategory = S.kbCategory === b.dataset.kbCat ? "" : b.dataset.kbCat;
      renderKb();
    }));
    const search = $("#kb-search-input");
    const doSearch = () => { S.kbQuery = (search && search.value || "").trim(); renderKb(); };
    const btnSearch = $("#btn-kb-search");
    if (btnSearch) btnSearch.addEventListener("click", doSearch);
    if (search) search.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doSearch(); } });
    const btnClear = $("#btn-kb-clear");
    if (btnClear) btnClear.addEventListener("click", () => {
      S.kbQuery = ""; S.kbCategory = ""; S.kbFolder = ""; S.kbEditing = null; renderKb();
    });

    $$("[data-kb-folder]").forEach((b) => b.addEventListener("click", () => {
      S.kbFolder = b.dataset.kbFolder || "";
      renderKb();
    }));
    const btnFolderAdd = $("#btn-kb-folder-add");
    if (btnFolderAdd) btnFolderAdd.addEventListener("click", async () => {
      const name = (($("#kb-folder-name") || {}).value || "").trim();
      const parentId = (($("#kb-folder-parent") || {}).value || "");
      if (!name) return toast("请先填写文件夹名称", "bad");
      try {
        const data = await api("/api/kb/folders", { method: "POST", body: { name, parent_id: parentId } });
        S.kb = data;
        S.kbFolder = (data.folder || {}).id || S.kbFolder;
        renderKb();
        toast("文件夹已新建", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    const btnFolderRename = $("#btn-kb-folder-rename");
    if (btnFolderRename) btnFolderRename.addEventListener("click", async () => {
      const name = (($("#kb-folder-rename") || {}).value || "").trim();
      if (!name) return toast("请填写文件夹名称", "bad");
      try {
        const data = await api(`/api/kb/folders/${encodeURIComponent(S.kbFolder)}`, { method: "POST", body: { name } });
        S.kb = data;
        renderKb();
        toast("文件夹已改名", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });
    const btnFolderDel = $("#btn-kb-folder-del");
    if (btnFolderDel) btnFolderDel.addEventListener("click", async () => {
      if (!window.confirm("确认删除这个文件夹吗？里面的知识不会删除，会回到上一级或“未分组”。")) return;
      try {
        const data = await api(`/api/kb/folders/${encodeURIComponent(S.kbFolder)}`, { method: "DELETE" });
        S.kb = data;
        S.kbFolder = "";
        renderKb();
        toast("文件夹已删除，知识本身都保留", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });

    const imgInput = $("#kb-import-image");
    if (imgInput) imgInput.addEventListener("change", () => {
      const file = imgInput.files && imgInput.files[0];
      if (!file || S.kbExtractBusy) return;
      if (file.size > 10 * 1024 * 1024) {
        imgInput.value = "";
        return toast("图片太大了，请上传 10MB 以内的图片", "bad");
      }
      const kind = (($("#kb-img-kind") || {}).value || "参考图");
      const notes = (($("#kb-img-notes") || {}).value || "").trim();
      const folderId = (($("#kb-import-folder") || {}).value || "");
      const reader = new FileReader();
      reader.onload = async () => {
        S.kbExtractBusy = true;
        S.kbImportMsg = `AI 正在看图整理：${file.name}`;
        renderKb();
        try {
          const data = await api("/api/kb/drafts/from-image", {
            method: "POST",
            body: { image_data: reader.result, filename: file.name, kind, notes, folder_id: folderId },
          });
          S.kb = data;
          S.kbExtractBusy = false;
          S.kbImportMsg = `已为图片“${file.name}”生成知识草稿（AI 建议，待您确认入库）`;
          renderKb();
          toast("已生成图片知识草稿（AI 建议，待您确认）", "ok");
        } catch (e) {
          S.kbExtractBusy = false;
          S.kbImportMsg = "";
          renderKb();
          toast(e.message, "bad");
        }
      };
      reader.readAsDataURL(file);
    });

    const dirInput = $("#kb-import-dir");
    if (dirInput) dirInput.addEventListener("change", async () => {
      if (S.kbExtractBusy) return;
      const picked = Array.from(dirInput.files || []);
      const files = picked.filter((f) => /\.(md|markdown|txt|docx)$/i.test(f.name));
      const skipped = picked.length - files.length;
      if (!files.length) {
        dirInput.value = "";
        return toast("所选文件夹里没有可读的 .md / .txt / .docx 文件（图片暂不支持）", "bad");
      }
      if (files.length > 20) {
        dirInput.value = "";
        return toast("一次最多导入 20 个文件，请分批选择", "bad");
      }
      const folderId = (($("#kb-import-folder") || {}).value || "");
      S.kbExtractBusy = true;
      S.kbImportMsg = `准备导入 ${files.length} 个文件…`;
      renderKb();
      const readDataUrl = (file) => new Promise((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(r.result);
        r.onerror = () => rej(new Error("文件读取失败"));
        r.readAsDataURL(file);
      });
      const readText = (file) => new Promise((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(String(r.result || ""));
        r.onerror = () => rej(new Error("文件读取失败"));
        r.readAsText(file, "utf-8");
      });
      let okCount = 0;
      let lastState = null;
      const fails = [];
      for (let i = 0; i < files.length; i++) {
        const f = files[i];
        S.kbImportMsg = `正在处理 ${i + 1}/${files.length}：${f.name}`;
        const st = $("#kb-import-status");
        if (st) st.textContent = S.kbImportMsg;
        try {
          let text = "";
          if (/\.docx$/i.test(f.name)) {
            const parsed = await api("/api/kb/parse-file", { method: "POST", body: { filename: f.name, file_data: await readDataUrl(f) } });
            text = parsed.text || "";
          } else {
            text = await readText(f);
          }
          if (!text || text.trim().length < 20) { fails.push(f.name + "（可读文字太少）"); continue; }
          const data = await api("/api/kb/drafts/extract", {
            method: "POST",
            body: { text: text.slice(0, 12000), source_name: f.name.replace(/\.[^.]+$/, ""), folder_id: folderId },
          });
          lastState = data;
          okCount += 1;
        } catch (e) {
          fails.push(f.name + "（" + e.message + "）");
        }
      }
      if (lastState) S.kb = lastState; else await loadKb();
      S.kbExtractBusy = false;
      S.kbImportMsg = `文件夹导入完成：成功 ${okCount} 份${fails.length ? "，未处理 " + fails.length + " 份（" + fails.slice(0, 3).join("；") + "）" : ""}${skipped ? "；跳过不支持格式 " + skipped + " 个" : ""}。生成的都是“AI 建议（待确认）”草稿，请逐条确认入库。`;
      dirInput.value = "";
      renderKb();
      toast(okCount ? `已生成 ${okCount} 份资料的知识草稿（AI 建议，待您确认）` : "没有成功整理出草稿，请看看提示", okCount ? "ok" : "bad");
    });

    const fileInput = $("#kb-import-file");
    if (fileInput) fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file) return;
      const reader = new FileReader();
      const stem = file.name.replace(/\.[^.]+$/, "");
      const fill = (text, note) => {
        const ta = $("#kb-import-text"); if (ta) ta.value = text;
        const src = $("#kb-import-source"); if (src && !src.value.trim()) src.value = stem;
        fileInput.value = "";
        toast(note || "已读入文件内容，点右侧按钮让 AI 整理", "ok");
      };
      if (/\.docx$/i.test(file.name)) {
        reader.onload = async () => {
          try {
            const data = await api("/api/kb/parse-file", { method: "POST", body: { filename: file.name, file_data: reader.result } });
            fill(data.text || "", data.truncated ? "已读入 Word 内容（超出部分已截断），可点右侧按钮让 AI 整理" : "已读入 Word 内容，点右侧按钮让 AI 整理");
          } catch (e) {
            fileInput.value = "";
            toast(e.message, "bad");
          }
        };
        reader.readAsDataURL(file);
      } else if (/\.(md|markdown|txt)$/i.test(file.name)) {
        reader.onload = () => fill(String(reader.result || ""));
        reader.readAsText(file, "utf-8");
      } else {
        fileInput.value = "";
        toast("目前支持 .md / .txt / .docx；PDF 请先另存为 Word 或文本", "bad");
      }
    });

    const btnExtract = $("#btn-kb-extract");
    if (btnExtract) btnExtract.addEventListener("click", async () => {
      const text = (($("#kb-import-text") || {}).value || "").trim();
      const sourceName = (($("#kb-import-source") || {}).value || "").trim();
      const folderId = (($("#kb-import-folder") || {}).value || "");
      if (!text) return toast("请先粘贴资料文字或选择 .md / .txt 文件", "bad");
      S.kbExtractBusy = true;
      renderKb();
      const taAfter = $("#kb-import-text"); if (taAfter) taAfter.value = text;
      const srcAfter = $("#kb-import-source"); if (srcAfter) srcAfter.value = sourceName;
      try {
        const data = await api("/api/kb/drafts/extract", { method: "POST", body: { text, source_name: sourceName, folder_id: folderId } });
        S.kb = data;
        S.kbExtractBusy = false;
        renderKb();
        toast("AI 已整理出知识草稿（AI 建议，待您确认入库）", "ok");
      } catch (e) {
        S.kbExtractBusy = false;
        renderKb();
        toast(e.message, "bad");
      }
    });

    const readForm = (scope, attr) => {
      const obj = {};
      $$(`[data-${attr}]`, scope).forEach((el) => {
        const key = el.dataset[attr];
        if (key) obj[key] = (el.value || "").trim();
      });
      return obj;
    };

    const btnNew = $("#btn-kb-new");
    if (btnNew) btnNew.addEventListener("click", () => {
      const defaultFolder = S.kbFolder && S.kbFolder !== "__none__" ? S.kbFolder : "";
      S.kbEditing = { id: "", category: "principle", title: "", summary: "", tags: "", content: "", source: "主创补充", folder_id: defaultFolder };
      renderKb();
    });
    const btnCancel = $("#btn-kb-cancel");
    if (btnCancel) btnCancel.addEventListener("click", () => { S.kbEditing = null; renderKb(); });
    const btnSave = $("#btn-kb-save");
    if (btnSave) btnSave.addEventListener("click", async () => {
      const form = $(".kb-edit-card");
      const payload = readForm(form, "ef");
      if (!payload.title || !payload.summary) return toast("标题和摘要不能为空", "bad");
      try {
        const editing = S.kbEditing || {};
        const path = editing.id ? `/api/kb/entries/${encodeURIComponent(editing.id)}` : "/api/kb/entries";
        const data = await api(path, { method: "POST", body: payload });
        S.kb = data;
        S.kbEditing = null;
        renderKb();
        toast(editing.id ? "知识已修改并生效" : "新知识已添加并生效", "ok");
      } catch (e) { toast(e.message, "bad"); }
    });

    $$("[data-kb-edit]").forEach((b) => b.addEventListener("click", () => {
      const e = (S.kb.entries || []).find((x) => x.id === b.dataset.kbEdit);
      if (!e) return;
      S.kbEditing = {
        id: e.id, category: e.category, title: e.title, summary: e.summary,
        tags: (e.tags || []).join(", "), content: (e.content || []).join("\n"), source: e.source || "",
        folder_id: e.folder_id || "",
      };
      renderKb();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }));
    $$("[data-kb-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!window.confirm("确认删除这条知识吗？删除后会立即从知识库移除。")) return;
      try {
        const data = await api(`/api/kb/entries/${encodeURIComponent(b.dataset.kbDel)}`, { method: "DELETE" });
        S.kb = data;
        renderKb();
        toast("知识已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));

    $$("[data-draft-card]").forEach((card) => {
      const did = card.dataset.draftCard;
      const payload = () => readForm(card, "df");
      const saveBtn = card.querySelector("[data-draft-save]");
      const confBtn = card.querySelector("[data-draft-confirm]");
      const delBtn = card.querySelector("[data-draft-del]");
      if (saveBtn) saveBtn.addEventListener("click", async () => {
        try {
          const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}`, { method: "POST", body: payload() });
          S.kb = data;
          renderKb();
          toast("草稿修改已保存；确认后才入库", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (confBtn) confBtn.addEventListener("click", async () => {
        if (!window.confirm("确认把这张知识卡片写入正式知识库吗？")) return;
        try {
          const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}/confirm`, { method: "POST", body: payload() });
          S.kb = data;
          renderKb();
          toast("已确认入库，知识库已更新", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (delBtn) delBtn.addEventListener("click", async () => {
        if (!window.confirm("确认删除这张 AI 草稿吗？")) return;
        try {
          const data = await api(`/api/kb/drafts/${encodeURIComponent(did)}`, { method: "DELETE" });
          S.kb = data;
          renderKb();
          toast("草稿已删除", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
    });
  }

  // ---------- 技能清单视图 ----------
  async function loadSkillFactory() {
    try {
      const data = await api("/api/skill-factory");
      S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
    } catch (e) { S.sf = { drafts: [], custom: [] }; }
  }

  function renderSkillFactory() {
    const drafts = S.sf.drafts || [];
    const custom = S.sf.custom || [];
    const list = (arr) => (arr || []).length ? `<ul class="kb-item-points">${arr.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : `<span class="hint">未填写</span>`;
    const draftsHtml = drafts.length ? drafts.map((d) => `
      <div class="kb-draft" data-sf-card="${esc(d.id)}" style="margin-top:10px">
        <div class="btn-row" style="margin-bottom:7px">
          <span class="chip amber">${esc(d.label || "AI 建议（待确认）")}</span>
          <span class="hint">${d.edited ? "已包含您的手动修改" : "AI 技能草案，尚未确认"}${d.model_name ? " · 模型 " + esc(d.model_name) : ""}</span>
        </div>
        <div class="kb-form">
          <label>技能名称<input class="input" data-sf="name" maxlength="60" value="${esc(d.name || "")}" /></label>
          <label>什么时候用<input class="input" data-sf="when_to_use" maxlength="300" value="${esc(d.when_to_use || "")}" /></label>
          <label class="wide">用途 / 解决什么问题<textarea class="textarea" data-sf="purpose" style="min-height:58px">${esc(d.purpose || "")}</textarea></label>
          <label>需要您提供（每行一条）<textarea class="textarea" data-sf="inputs" style="min-height:58px">${esc((d.inputs || []).join("\n"))}</textarea></label>
          <label>交付物（每行一条）<textarea class="textarea" data-sf="outputs" style="min-height:58px">${esc((d.outputs || []).join("\n"))}</textarea></label>
          <label class="wide">执行步骤（每行一条）<textarea class="textarea" data-sf="steps" style="min-height:72px">${esc((d.steps || []).join("\n"))}</textarea></label>
          <label>必须遵守的规则（每行一条）<textarea class="textarea" data-sf="rules" style="min-height:58px">${esc((d.rules || []).join("\n"))}</textarea></label>
          <label>边界与需您确认事项（每行一条）<textarea class="textarea" data-sf="boundaries" style="min-height:58px">${esc((d.boundaries || []).join("\n"))}</textarea></label>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn" data-sf-save="${esc(d.id)}">保存我的修改</button>
          <button class="btn primary" data-sf-confirm="${esc(d.id)}">确认加入我的技能</button>
          <button class="btn" data-sf-del="${esc(d.id)}">删除草稿</button>
        </div>
      </div>`).join("") : `<div class="hint" style="margin-top:8px">暂无技能草案。描述您想要的新技能，AI 会先给出一张可修改的“AI 建议”草案，您确认后才加入自定义技能。</div>`;
    const customHtml = custom.length ? custom.map((s) => `
      <div class="kb-item" style="margin-top:9px">
        <div class="kb-item-head">
          <div class="btn-row" style="gap:6px">
            <span class="chip green">${esc(s.label || "已确认（用户）")}</span>
            <span class="hint">${esc(s.id)} · 自定义技能</span>
          </div>
          <button class="btn danger" data-sf-custom-del="${esc(s.id)}">删除</button>
        </div>
        <div class="kb-item-title">${esc(s.name)}</div>
        <div class="kb-item-summary">${esc(s.purpose)}${s.when_to_use ? "（适用：" + esc(s.when_to_use) + "）" : ""}</div>
        <div class="kb-form" style="margin-top:8px;grid-template-columns:1fr 1fr">
          <div><div class="hint">需要您提供</div>${list(s.inputs)}</div>
          <div><div class="hint">交付物</div>${list(s.outputs)}</div>
          <div><div class="hint">执行步骤</div>${list(s.steps)}</div>
          <div><div class="hint">规则与边界</div>${list([...(s.rules || []), ...(s.boundaries || [])])}</div>
        </div>
        <div class="hint" style="margin-top:6px">${esc(s.note || "自动执行将在技能接入工作流后启用。")}</div>
      </div>`).join("") : `<div class="hint" style="margin-top:8px">还没有自定义技能。确认后的技能会显示在这里，可随时删除。</div>`;
    return `<div class="card" style="margin-top:14px">
      <div class="card-head">
        <div>
          <h3 class="card-title">技能生成：描述一个您想要的新技能</h3>
          <p class="card-desc">AI 只生成技能草案（AI 建议，可手动修改）；您确认后才加入“我的自定义技能”，不会自动替您执行或拍板。</p>
        </div>
      </div>
      <textarea class="textarea" id="sf-idea" maxlength="2000" placeholder="例如：帮我检查方案的无障碍设计要点，列出需要核对的位置、常见问题和修改建议清单。" style="min-height:78px"></textarea>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn primary" id="btn-sf-gen" ${S.sfBusy ? "disabled" : ""}>${S.sfBusy ? "AI 生成中…" : "AI 生成技能草案（AI 建议）"}</button>
        <span class="hint">需要配置文本模型；生成的草案字段都可以在下面直接改。</span>
      </div>
      <div style="margin-top:4px">${draftsHtml}</div>
      <div style="margin-top:14px">
        <div class="card-title" style="font-size:13.5px">我的自定义技能（${custom.length}）</div>
        ${customHtml}
      </div>
    </div>`;
  }

  function bindSkillFactory() {
    const btnGen = $("#btn-sf-gen");
    if (btnGen) btnGen.addEventListener("click", async () => {
      const idea = (($("#sf-idea") || {}).value || "").trim();
      if (!idea) return toast("请先描述您想要的新技能", "bad");
      S.sfBusy = true;
      renderSkills();
      const ta = $("#sf-idea"); if (ta) ta.value = idea;
      try {
        const data = await api("/api/skill-factory/generate", { method: "POST", body: { idea } });
        S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
        S.sfBusy = false;
        renderSkills();
        toast("技能草案已生成（AI 建议，待您确认）", "ok");
      } catch (e) {
        S.sfBusy = false;
        renderSkills();
        const ta2 = $("#sf-idea"); if (ta2) ta2.value = idea;
        toast(e.message, "bad");
      }
    });
    const readSf = (card) => {
      const obj = {};
      $$("[data-sf]", card).forEach((el) => { obj[el.dataset.sf] = (el.value || "").trim(); });
      return obj;
    };
    $$("[data-sf-card]").forEach((card) => {
      const did = card.dataset.sfCard;
      const saveBtn = card.querySelector("[data-sf-save]");
      const confBtn = card.querySelector("[data-sf-confirm]");
      const delBtn = card.querySelector("[data-sf-del]");
      if (saveBtn) saveBtn.addEventListener("click", async () => {
        try {
          const data = await api(`/api/skill-factory/drafts/${encodeURIComponent(did)}`, { method: "POST", body: readSf(card) });
          S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
          renderSkills();
          toast("技能草案修改已保存；确认后才加入自定义技能", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (confBtn) confBtn.addEventListener("click", async () => {
        if (!window.confirm("确认把这个技能草案加入“我的自定义技能”吗？")) return;
        try {
          const data = await api(`/api/skill-factory/drafts/${encodeURIComponent(did)}/confirm`, { method: "POST", body: readSf(card) });
          S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
          renderSkills();
          toast("已确认加入自定义技能", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
      if (delBtn) delBtn.addEventListener("click", async () => {
        if (!window.confirm("确认删除这张技能草案吗？")) return;
        try {
          const data = await api(`/api/skill-factory/drafts/${encodeURIComponent(did)}`, { method: "DELETE" });
          S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
          renderSkills();
          toast("技能草案已删除", "ok");
        } catch (e) { toast(e.message, "bad"); }
      });
    });
    $$("[data-sf-custom-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!window.confirm("确认删除这个自定义技能吗？")) return;
      try {
        const data = await api(`/api/skill-factory/custom/${encodeURIComponent(b.dataset.sfCustomDel)}`, { method: "DELETE" });
        S.sf = { drafts: data.drafts || [], custom: data.custom || [] };
        renderSkills();
        toast("自定义技能已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    }));
  }

  function renderSkills() {
    const view = $("#view");
    const list = S.skills || [];
    view.innerHTML = `<div class="card">
      <div class="card-head">
        <div><h3 class="card-title">大技能套小技能（${list.length} 个小步骤）</h3><p class="card-desc">当前由 V1 离线引擎执行，不需要模型也能跑通；带 ◆ 的是必须由您确认后才能继续的关键步骤。</p></div>
      </div>
      <div class="skill-grid">` + list.map((s) => `
        <div class="skill-item">
          <div class="skill-head">
            <span class="skill-name">${String(s.order).padStart(2, "0")} · ${esc(s.name)}</span>
            <span class="chip ${s.available ? "green" : "red"}">${s.available ? "已启用" : "引擎缺失"}</span>
          </div>
          <div class="skill-desc">${esc(s.desc)}</div>
          <div class="skill-tags">
            ${s.gate ? `<span class="chip amber">◆ 需您确认后才继续</span>` : `<span class="chip gray">执行后可一并确认</span>`}
            <span class="chip gray">${s.needs_model ? "需模型" : "本地离线引擎"}</span>
          </div>
        </div>`).join("") + `</div>
    </div>` + renderSkillFactory();
    bindSkillFactory();
  }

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
    $("#view").innerHTML = `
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
      </div>`;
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
    view.innerHTML = `<div class="card">
      <div class="card-head">
        <div><h3 class="card-title">环境自检</h3><p class="card-desc">检查 Python、绘图组件、浏览器、视频工具、知识库与本机加密是否可用。</p></div>
        <button class="btn primary" id="btn-run-doctor" ${S.doctorLoading ? "disabled" : ""}>${S.doctorLoading ? "检查中…" : "重新检查"}</button>
      </div>
      <div class="doctor-pre" id="doctor-output">${d ? esc(d.text) : (S.doctorLoading ? "正在检查…" : "点击“重新检查”开始。")}</div>
      <p class="hint" style="margin-top:12px">说明：没有模型或断网时，本地绘图、视频、汇报仍可运行；AI 对话与识图需要配置模型。所有 AI 结论仍需您确认后才生效。</p>
    </div>`;
    const btn = $("#btn-run-doctor");
    if (btn) btn.addEventListener("click", runDoctor);
  }

  // ---------- 协作画布视图 ----------
  async function loadBoard() {
    if (!S.currentId) { S.board = []; return; }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board`);
      S.board = data.cards || [];
    } catch (e) { S.board = []; toast(e.message, "bad"); }
  }

  async function loadBoardPlugins() {
    try {
      const data = await api("/api/plugins");
      S.boardPlugins = (data.plugins || []).filter((p) => p.healthy && p.enabled);
    } catch (e) { S.boardPlugins = []; }
  }

  async function loadBoardAssets() {
    if (!S.currentId) { S.boardAssets = []; return; }
    try {
      S.boardAssets = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/visual-assets`)).items || [];
    } catch (e) { S.boardAssets = []; }
  }

  function applyBoardView() {
    const world = $("#board-world");
    if (world) world.style.transform = `translate(${S.boardView.tx}px, ${S.boardView.ty}px) scale(${S.boardView.z})`;
  }

  function drawBoardLines() {
    const svg = $("#board-lines");
    if (!svg) return;
    const stage = $("#board-stage");
    const byId = {};
    $$("[data-bd-card]", stage).forEach((el) => { byId[el.dataset.bdCard] = el; });
    const lines = [];
    Object.keys(byId).forEach((id) => {
      const el = byId[id];
      const pid = el.dataset.parent || "";
      if (!pid || !byId[pid]) return;
      const p = byId[pid];
      const x1 = p.offsetLeft + p.offsetWidth;
      const y1 = p.offsetTop + 34;
      const x2 = el.offsetLeft;
      const y2 = el.offsetTop + 34;
      const mid = x2 >= x1 ? (x1 + x2) / 2 : x1 + 40;
      lines.push(`<path d="M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}" fill="none" stroke="#c9a786" stroke-width="2" stroke-dasharray="7 6" />`);
    });
    svg.innerHTML = lines.join("");
  }

  function renderBoardCard(c) {
    const isReply = c.type === "reply";
    const isImage = c.type === "image";
    const isPlugin = c.type === "plugin";
    const editing = !!S.boardEditing[c.id];
    const asking = !!S.boardAsk[c.id];
    let cls = "bcard " + (isReply ? "reply" : isImage ? "image" : isPlugin ? "plugin" : "opinion");
    if (c.status === "confirmed") cls += " confirmed";
    if (c.status === "resolved") cls += " resolved";
    const chipCls = isImage ? "blue" : isPlugin ? "slate" : (c.status === "confirmed" || c.status === "resolved" ? "green" : "amber");
    const labelText = c.label || (isImage ? "项目成果图" : isReply ? "AI 建议（待确认）" : isPlugin ? "插件结果（仅供参考）" : "用户提出");
    if (isImage) {
      return `<div class="${cls}" data-bd-card="${esc(c.id)}" data-parent="" data-x="${Number(c.x) || 0}" data-y="${Number(c.y) || 0}" style="left:${Number(c.x) || 0}px;top:${Number(c.y) || 0}px">
        <div class="bcard-head" title="按住这里可拖动卡片">
          <span class="chip ${chipCls}">${esc(labelText)}</span>
          <span class="hint">${esc(c.title || "")}</span>
        </div>
        <div class="bcard-img-wrap">
          <a href="${esc(c.image_url || "")}" target="_blank" rel="noopener"><img src="${esc(c.image_url || "")}" alt="${esc(c.title || "项目图纸或效果图")}" draggable="false" /></a>
        </div>
        <div class="bcard-actions">
          <a class="btn" href="${esc(c.image_url || "")}" target="_blank" rel="noopener">看大图</a>
          <button class="btn primary" data-bd-aimg="${esc(c.id)}">就这张图提意见</button>
          <button class="btn" data-bd-del="${esc(c.id)}">删除</button>
        </div>
      </div>`;
    }
    const body = editing
      ? `<textarea class="textarea" data-bd-edit-text="${esc(c.id)}" maxlength="2500">${esc(c.text || "")}</textarea>`
      : `<div class="bcard-text">${esc(c.text || "")}</div>`;
    const actions = [];
    if (editing) {
      actions.push(`<button class="btn primary" data-bd-save="${esc(c.id)}">保存修改</button>`);
      actions.push(`<button class="btn" data-bd-cancel="${esc(c.id)}">取消</button>`);
    } else if (isReply) {
      actions.push(`<button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>`);
      if (c.status !== "confirmed") actions.push(`<button class="btn primary" data-bd-confirm="${esc(c.id)}">确认采用</button>`);
      actions.push(`<button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
    } else if (isPlugin) {
      actions.push(`<button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>`);
      actions.push(`<button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
    } else {
      actions.push(`<button class="btn primary" data-bd-ask="${esc(c.id)}" ${asking ? "disabled" : ""}>${asking ? "AI 回应中…" : "请 AI 回应"}</button>`);
      actions.push(`<button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>`);
      actions.push(`<button class="btn" data-bd-resolve="${esc(c.id)}">${c.status === "resolved" ? "重新打开" : "标为已解决"}</button>`);
      actions.push(`<button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
    }
    const meta = [
      isPlugin && c.title ? `插件：${esc(c.title)}` : "",
      c.role_name ? `AI 员工：${esc(c.role_name)}` : "",
      isReply && c.model_name ? `模型：${esc(c.model_name)}` : "",
      isReply && c.status === "confirmed" ? "已带入后续 AI 对话" : "",
      c.edited ? "含手动修改" : "",
      c.at ? esc(c.at) : "",
    ].filter(Boolean).join(" · ");
    return `<div class="${cls}" data-bd-card="${esc(c.id)}" data-parent="${esc(c.parent_id || "")}" data-x="${Number(c.x) || 0}" data-y="${Number(c.y) || 0}" style="left:${Number(c.x) || 0}px;top:${Number(c.y) || 0}px">
      <div class="bcard-head" title="按住这里可拖动卡片">
        <span class="chip ${chipCls}">${esc(labelText)}</span>
        ${c.status === "resolved" ? `<span class="chip green">已解决</span>` : ""}
        <span class="hint">${meta}</span>
      </div>
      ${body}
      <div class="bcard-actions">${actions.join("")}</div>
    </div>`;
  }

  function renderCollab() {
    const view = $("#view");
    if (!S.projects.length) {
      view.innerHTML = `<div class="card"><div class="empty">还没有项目。请先到“工作台”新建项目（可载入示例任务书），再来协作画布提意见。</div></div>`;
      return;
    }
    const project = S.projects.find((p) => p.id === S.currentId) || S.projects[0];
    const roles = S.roles.length ? S.roles : [{ id: "assistant", name: "主创助理" }];
    if (!roles.some((r) => r.id === S.boardRole)) S.boardRole = roles[0].id;
    const projOptions = S.projects.map((p) => `<option value="${esc(p.id)}" ${p.id === project.id ? "selected" : ""}>${esc(p.name)}</option>`).join("");
    const roleOptions = roles.map((r) => `<option value="${esc(r.id)}" ${r.id === S.boardRole ? "selected" : ""}>${esc(r.name)}</option>`).join("");
    const cards = S.board || [];
    const cardsHtml = cards.length ? cards.map(renderBoardCard).join("") : "";
    const emptyHtml = cards.length ? "" : `<div class="board-empty">画布还是空的。<br/>在上方写下一条意见或修改要求，添加后会生成一张“用户提出”意见卡；<br/>再点卡片上的“请 AI 回应”，AI 员工会按项目背景给出“AI 建议（待确认）”，您可随时修改、确认或删除。</div>`;
    view.innerHTML = `
      <div class="principle-banner" style="margin-top:0">
        <span>◆</span>
        <div><b>画布由您主导：</b>您可以在任意位置提意见、调需求、补约束；AI 只负责回应与执行建议，所有回复标为“AI 建议（待确认）”，需您确认后才生效，也不会自动改动任何正式成果。</div>
      </div>
      <div class="card collab-top">
        <div class="collab-row">
          <label class="collab-field">项目<select class="select" id="bd-project">${projOptions}</select></label>
          <label class="collab-field">回应您的 AI 员工<select class="select" id="bd-role">${roleOptions}</select></label>
        </div>
        <div class="collab-row" style="margin-top:9px">
          <textarea class="textarea" id="bd-text" maxlength="1500" placeholder="写下您的意见或修改要求，例如：入口不要高层塔楼，只借鉴参考图的材质、灯光和屋顶绿化…">${esc(S.boardDraft || "")}</textarea>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn primary" data-bd-add="ask" ${S.boardBusy ? "disabled" : ""}>${S.boardBusy ? "添加中…" : "添加意见卡并请 AI 回应"}</button>
          <button class="btn" data-bd-add="only" ${S.boardBusy ? "disabled" : ""}>只添加意见卡</button>
          <span class="hint">AI 回应需要已配置文本模型；没有模型时也可以先添加意见卡，之后随时再请 AI 回应。</span>
        </div>
      </div>
      <div class="board-toolbar">
        <div class="card-head" style="margin:0;flex:1">
          <div><h3 class="card-title">无限协作画布</h3><p class="card-desc">共 ${cards.length} 张卡片。拖动空白处平移画布，滚轮缩放；拖动卡片顶部标题栏可移动卡片，位置会自动保存。</p></div>
        </div>
        <div class="btn-row">
          <button class="btn" id="btn-bd-picker">${S.boardPicker ? "收起图片选择" : "添加项目图纸/效果图"}</button>
          <button class="btn" id="btn-bd-plugins">${S.boardPluginPanel ? "收起插件面板" : "插件面板（" + (S.boardPlugins || []).length + "）"}</button>
          <button class="btn" data-bd-zoom="in">放大</button>
          <button class="btn" data-bd-zoom="out">缩小</button>
          <button class="btn" data-bd-zoom="reset">复位视图</button>
        </div>
      </div>
      ${S.boardPicker ? `<div class="card" style="margin-bottom:10px;padding:12px 15px">
        <div class="card-desc" style="margin-bottom:7px">把项目里已有的图纸 / 效果图铺到画布上，和意见卡、AI 回应一起并排查看与讨论（只展示，不改原图）</div>
        ${(S.boardAssets || []).length ? `<div class="kb-form">
          <label class="wide">选择图片（可多选，按住 Ctrl 或 Shift，一次最多 12 张）
            <select class="select" id="bd-assets" multiple size="6">${(S.boardAssets || []).map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}</select>
          </label>
        </div>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn primary" id="btn-bd-add-images" ${S.boardImgBusy ? "disabled" : ""}>${S.boardImgBusy ? "添加中…" : "添加所选图片到画布"}</button>
          <span class="hint">共 ${(S.boardAssets || []).length} 张可选素材。</span>
        </div>` : `<div class="hint">这个项目里还没有可铺展的图纸或效果图。先在“工作台”跑完绘图步骤，或上传图片后再来。</div>`}
      </div>` : ""}
      ${S.boardPluginPanel ? `<div class="card" style="margin-bottom:10px;padding:12px 15px">
        <div class="card-desc" style="margin-bottom:7px">点一个已启用的插件，在当前项目上试运行，结果会作为一张“插件结果（仅供参考）”卡片放到画布下方；只作参考，不改动项目成果文件。插件管理请到左侧“插件”页。</div>
        ${(S.boardPlugins || []).length ? `<div class="btn-row">${S.boardPlugins.map((p) => `<button class="btn" data-bd-plugin="${esc(p.id)}" ${S.boardPluginBusy ? "disabled" : ""}>${S.boardPluginBusy === p.id ? "运行中…" : "运行：" + esc(p.name)}</button>`).join("")}</div>
          <div class="hint" style="margin-top:6px">${S.boardPlugins.map((p) => esc(p.name) + "（权限：" + esc((p.permissions || []).join("、") || "未声明") + "）").join("　")}</div>` : `<div class="hint">还没有已启用且健康的插件。可到左侧“插件”页查看示例插件或启用插件。</div>`}
      </div>` : ""}
      <div class="board-stage" id="board-stage">
        <div class="board-world" id="board-world">
          <svg class="board-lines" id="board-lines" width="8000" height="8000"></svg>
          ${cardsHtml}
        </div>
        ${emptyHtml}
      </div>
      <p class="hint" style="margin-top:8px">说明：您可以在画布上铺开项目图纸/效果图，在旁边写意见，再请 AI 员工回应；所有内容都可随时拖动、修改、确认或删除，AI 只提建议、不替您拍板。您点“确认采用”的 AI 回应会自动带入后续 AI 对话（必须遵守）；删掉或取消确认后不再带入。</p>`;
    applyBoardView();
    drawBoardLines();
    bindCollab();
  }

  function bindCollab() {
    const stage = $("#board-stage");
    const projSel = $("#bd-project");
    if (projSel) projSel.addEventListener("change", async () => {
      S.currentId = projSel.value;
      S.boardEditing = {};
      S.boardPicker = false;
      await loadBoard();
      await loadBoardAssets();
      renderCollab();
    });
    const pickerBtn = $("#btn-bd-picker");
    if (pickerBtn) pickerBtn.addEventListener("click", async () => {
      S.boardPicker = !S.boardPicker;
      if (S.boardPicker) await loadBoardAssets();
      renderCollab();
    });
    const pluginPanelBtn = $("#btn-bd-plugins");
    if (pluginPanelBtn) pluginPanelBtn.addEventListener("click", async () => {
      S.boardPluginPanel = !S.boardPluginPanel;
      if (S.boardPluginPanel) await loadBoardPlugins();
      renderCollab();
    });
    $$("[data-bd-plugin]").forEach((btn) => btn.addEventListener("click", async () => {
      const pluginId = btn.dataset.bdPlugin;
      if (S.boardPluginBusy || !S.currentId) return;
      S.boardPluginBusy = pluginId;
      renderCollab();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/plugins/${encodeURIComponent(pluginId)}/run`, { method: "POST", body: {} });
        S.board = data.cards || [];
        S.boardPluginBusy = "";
        renderCollab();
        toast("插件已运行，结果卡片已放到画布下方（仅供参考）", "ok");
      } catch (e) {
        S.boardPluginBusy = "";
        renderCollab();
        toast(e.message, "bad");
      }
    }));
    const addImgsBtn = $("#btn-bd-add-images");
    if (addImgsBtn) addImgsBtn.addEventListener("click", async () => {
      const sel = $("#bd-assets");
      const rels = sel ? Array.from(sel.selectedOptions).map((o) => o.value) : [];
      if (!rels.length) return toast("请先选择要铺到画布的图片（可按住 Ctrl 多选）", "bad");
      S.boardImgBusy = true;
      renderCollab();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/images`, {
          method: "POST", body: { source_rels: rels, title: "" },
        });
        S.board = data.cards || [];
        S.boardImgBusy = false;
        S.boardPicker = false;
        renderCollab();
        toast(`已把 ${((data.created || []).length || rels.length)} 张图片铺到画布`, "ok");
      } catch (e) {
        S.boardImgBusy = false;
        renderCollab();
        toast(e.message, "bad");
      }
    });
    $$("[data-bd-aimg]").forEach((b) => b.addEventListener("click", () => {
      const card = (S.board || []).find((c) => c.id === b.dataset.bdAimg);
      if (!card) return;
      S.boardDraft = `关于《${card.title || "这张图"}》：`;
      S.boardPicker = false;
      renderCollab();
      const ta = $("#bd-text");
      if (ta) {
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
        ta.scrollIntoView({ block: "center", behavior: "smooth" });
      }
      toast("请在意见框里补充您的具体意见，再点“添加意见卡并请 AI 回应”", "ok");
    }));
    const roleSel = $("#bd-role");
    if (roleSel) roleSel.addEventListener("change", () => { S.boardRole = roleSel.value; });
    const textBox = $("#bd-text");
    if (textBox) textBox.addEventListener("input", () => { S.boardDraft = textBox.value; });

    const addOpinion = async (autoAsk) => {
      const ta = $("#bd-text");
      const text = ((ta && ta.value) || "").trim();
      if (!text) return toast("请先写下您的意见或修改要求", "bad");
      if (!S.currentId) return toast("请先选择项目", "bad");
      S.boardDraft = text;
      let x = 120, y = 120;
      if (stage) {
        const n = (S.board || []).length;
        x = Math.max(20, Math.round((stage.clientWidth / 2 - S.boardView.tx) / S.boardView.z - 150 + (n % 4) * 28));
        y = Math.max(20, Math.round((stage.clientHeight / 2 - S.boardView.ty) / S.boardView.z - 80 + (n % 4) * 24));
      }
      const roleId = (roleSel && roleSel.value) || S.boardRole || "assistant";
      S.boardBusy = true;
      renderCollab();
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards`, {
          method: "POST", body: { text, role_id: roleId, x, y },
        });
        S.board = data.cards || [];
        const cid = (data.card || {}).id;
        S.boardBusy = false;
        S.boardDraft = "";
        renderCollab();
        toast("意见卡已添加到画布", "ok");
        if (autoAsk && cid) await askBoardCard(cid);
      } catch (e) {
        S.boardBusy = false;
        renderCollab();
        toast(e.message, "bad");
      }
    };
    $$("[data-bd-add]").forEach((btn) => btn.addEventListener("click", () => addOpinion(btn.dataset.bdAdd === "ask")));

    const zoomBtn = (action) => {
      if (action === "reset") S.boardView = { tx: 40, ty: 40, z: 1 };
      if (action === "in") S.boardView.z = Math.min(2, Math.round((S.boardView.z + 0.1) * 100) / 100);
      if (action === "out") S.boardView.z = Math.max(0.4, Math.round((S.boardView.z - 0.1) * 100) / 100);
      applyBoardView();
    };
    $$("[data-bd-zoom]").forEach((btn) => btn.addEventListener("click", () => zoomBtn(btn.dataset.bdZoom)));

    if (stage) {
      stage.addEventListener("wheel", (ev) => {
        ev.preventDefault();
        const factor = ev.deltaY < 0 ? 1.1 : 0.91;
        const next = Math.max(0.4, Math.min(2.2, S.boardView.z * factor));
        S.boardView.z = Math.round(next * 100) / 100;
        applyBoardView();
      }, { passive: false });
      stage.addEventListener("pointerdown", (ev) => {
        if (ev.target.closest("[data-bd-card]")) return;
        const b = ev.target.closest("button, input, textarea, select, a");
        if (b) return;
        S.boardDrag = { mode: "pan", sx: ev.clientX, sy: ev.clientY, tx: S.boardView.tx, ty: S.boardView.ty };
        stage.classList.add("panning");
      });
    }

    $$("[data-bd-card]").forEach((cardEl) => {
      const cid = cardEl.dataset.bdCard;
      const head = cardEl.querySelector(".bcard-head");
      if (head) head.addEventListener("pointerdown", (ev) => {
        if (ev.target.closest("button, input, textarea, select")) return;
        S.boardDrag = {
          mode: "card", id: cid, el: cardEl, sx: ev.clientX, sy: ev.clientY,
          x: parseFloat(cardEl.dataset.x) || 0, y: parseFloat(cardEl.dataset.y) || 0,
        };
      });
    });

    const saveEdited = async (cid) => {
      const ta = document.querySelector(`[data-bd-edit-text="${cid}"]`);
      const text = ((ta && ta.value) || "").trim();
      if (!text) return toast("卡片文字不能为空", "bad");
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}`, {
          method: "POST", body: { text },
        });
        S.board = data.cards || [];
        delete S.boardEditing[cid];
        renderCollab();
        toast("修改已保存", "ok");
      } catch (e) { toast(e.message, "bad"); }
    };
    const updateStatus = async (cid, status, okMsg) => {
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}`, {
          method: "POST", body: { status },
        });
        S.board = data.cards || [];
        renderCollab();
        toast(okMsg, "ok");
      } catch (e) { toast(e.message, "bad"); }
    };
    const removeCard = async (cid) => {
      if (!window.confirm("确认删除这张卡片吗？删除意见卡会同时删除它的 AI 回应。")) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}`, { method: "DELETE" });
        S.board = data.cards || [];
        delete S.boardEditing[cid];
        renderCollab();
        toast("卡片已删除", "ok");
      } catch (e) { toast(e.message, "bad"); }
    };

    $$("[data-bd-ask]").forEach((b) => b.addEventListener("click", () => askBoardCard(b.dataset.bdAsk)));
    $$("[data-bd-edit]").forEach((b) => b.addEventListener("click", () => {
      S.boardEditing[b.dataset.bdEdit] = true;
      renderCollab();
    }));
    $$("[data-bd-cancel]").forEach((b) => b.addEventListener("click", () => {
      delete S.boardEditing[b.dataset.bdCancel];
      renderCollab();
    }));
    $$("[data-bd-save]").forEach((b) => b.addEventListener("click", () => saveEdited(b.dataset.bdSave)));
    $$("[data-bd-confirm]").forEach((b) => b.addEventListener("click", () => {
      if (!window.confirm("确认采用这条 AI 建议吗？确认后卡片会标为“已确认（用户）”，但不会自动改动正式成果文件。")) return;
      updateStatus(b.dataset.bdConfirm, "confirmed", "已确认采用（标为“已确认（用户）”）");
    }));
    $$("[data-bd-resolve]").forEach((b) => b.addEventListener("click", () => {
      const card = (S.board || []).find((c) => c.id === b.dataset.bdResolve);
      const next = card && card.status === "resolved" ? "open" : "resolved";
      updateStatus(b.dataset.bdResolve, next, next === "resolved" ? "已标为已解决" : "意见卡已重新打开");
    }));
    $$("[data-bd-del]").forEach((b) => b.addEventListener("click", () => removeCard(b.dataset.bdDel)));
  }

  async function askBoardCard(cid) {
    if (S.boardAsk[cid]) return;
    S.boardAsk[cid] = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/ask`, {
        method: "POST", body: {},
      });
      S.board = data.cards || [];
      S.boardAsk[cid] = false;
      renderCollab();
      const cardEl = document.querySelector(`[data-bd-card="${cid}"]`);
      if (cardEl) cardEl.scrollIntoView({ block: "nearest", inline: "nearest" });
      toast("AI 已回应（AI 建议，待您确认）", "ok");
    } catch (e) {
      S.boardAsk[cid] = false;
      renderCollab();
      toast(e.message, "bad");
    }
  }

  function bindBoardPointer() {
    window.addEventListener("pointermove", (ev) => {
      const d = S.boardDrag;
      if (!d) return;
      const dx = ev.clientX - d.sx;
      const dy = ev.clientY - d.sy;
      if (d.mode === "pan") {
        S.boardView.tx = d.tx + dx;
        S.boardView.ty = d.ty + dy;
        applyBoardView();
      } else if (d.mode === "card") {
        const nx = Math.max(0, Math.round(d.x + dx / S.boardView.z));
        const ny = Math.max(0, Math.round(d.y + dy / S.boardView.z));
        d.el.style.left = nx + "px";
        d.el.style.top = ny + "px";
        d.nx = nx;
        d.ny = ny;
        drawBoardLines();
      }
    });
    window.addEventListener("pointerup", async () => {
      const d = S.boardDrag;
      S.boardDrag = null;
      const stageEl = $("#board-stage");
      if (stageEl) stageEl.classList.remove("panning");
      if (!d || d.mode !== "card" || d.nx == null) return;
      const card = (S.board || []).find((c) => c.id === d.id);
      if (card) { card.x = d.nx; card.y = d.ny; }
      if (d.el) { d.el.dataset.x = String(d.nx); d.el.dataset.y = String(d.ny); }
      if (!S.currentId) return;
      try {
        const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/positions`, {
          method: "POST", body: { positions: { [d.id]: { x: d.nx, y: d.ny } } },
        });
        if (Array.isArray(data.cards)) {
          const moved = data.cards;
          // 只同步坐标，避免覆盖正在编辑的内容
          moved.forEach((mc) => {
            const cur = (S.board || []).find((c) => c.id === mc.id);
            if (cur) { cur.x = mc.x; cur.y = mc.y; }
          });
        }
      } catch (e) { toast(e.message, "bad"); }
    });
  }

  // ---------- 启动 ----------
  async function init() {
    bindNav();
    bindBoardPointer();
    const page = location.hash.replace(/^#\/?/, "");
    S.page = PAGE_META[page] ? page : "workbench";
    await showPage(S.page);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
