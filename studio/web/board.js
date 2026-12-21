// 协作画布：卡片渲染、连线、缩放与提问。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";
import { bindCollab } from "./board_bind.js";
import { boardSideHtml, renderZones } from "./board_zone.js";

// ---------- 协作画布视图 ----------
function applyBoard(data) {
  const d = data || {};
  if (Array.isArray(d.cards)) S.board = d.cards;
  if (Array.isArray(d.zones)) S.boardZones = d.zones;
  if (d.step_notes && typeof d.step_notes === "object") S.stepNotes = d.step_notes;
}

async function loadBoard() {
  if (!S.currentId) { S.board = []; S.boardZones = []; return; }
  try {
    applyBoard(await api(`/api/projects/${encodeURIComponent(S.currentId)}/board`));
  } catch (e) { S.board = []; S.boardZones = []; toast(e.message, "bad"); }
}

async function loadBoardProject() {
  if (!S.currentId) { S.boardProject = null; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}`);
    S.boardProject = data.project || null;
  } catch (e) { S.boardProject = null; }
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
    !isReply && c.ref_title ? `关联：${esc(c.ref_title)}` : "",
    c.role_name ? `AI 员工：${esc(c.role_name)}` : "",
    isReply && c.model_name ? `模型：${esc(c.model_name)}` : "",
    isReply && c.status === "confirmed" ? "已带入后续 AI 对话" : "",
    c.edited ? "含手动修改" : "",
    c.resolved_by ? esc(c.resolved_by) : "",
    c.at ? esc(c.at) : "",
  ].filter(Boolean).join(" · ");
  const isOpinion = !isReply && !isImage && !isPlugin;
  let dispatchHtml = "";
  if (isOpinion) {
    const steps = ((S.boardProject || {}).steps || []).filter((s) => s.status !== "confirmed");
    const stepOptions = steps.map((s) => `<option value="${esc(s.id)}" ${s.id === c.dispatch_step ? "selected" : ""}>${esc(s.name)}</option>`).join("");
    dispatchHtml = `<div class="bcard-dispatch">
      ${c.dispatch_step
        ? `<span class="chip blue">已交给工作台：${esc(c.dispatch_step_name || c.dispatch_step)}</span><button class="btn" data-bd-undispatch="${esc(c.id)}">撤回</button>`
        : (stepOptions
          ? `<select class="select" data-bd-step-of="${esc(c.id)}">${stepOptions}</select><button class="btn" data-bd-dispatch="${esc(c.id)}">交给这个步骤</button>`
          : `<span class="hint">工作台步骤都已确认，暂时无处可交。</span>`)}
      ${c.intent_at ? `<span class="chip green">已加为主创约束</span>` : `<button class="btn" data-bd-intent="${esc(c.id)}">加为主创约束</button>`}
    </div>`;
  }
  return `<div class="${cls}" data-bd-card="${esc(c.id)}" data-parent="${esc(c.parent_id || "")}" data-x="${Number(c.x) || 0}" data-y="${Number(c.y) || 0}" style="left:${Number(c.x) || 0}px;top:${Number(c.y) || 0}px">
    <div class="bcard-head" title="按住这里可拖动卡片">
      <span class="chip ${chipCls}">${esc(labelText)}</span>
      ${c.status === "resolved" ? `<span class="chip green">已解决</span>` : ""}
      <span class="hint">${meta}</span>
    </div>
    ${body}
    <div class="bcard-actions">${actions.join("")}</div>
    ${dispatchHtml}
  </div>`;
}

function renderCollab() {
  const view = $("#view");
  if (!S.projects.length) {
    view.innerHTML = tx(`<div class="card"><div class="empty">还没有项目。请先到“工作台”新建项目（可载入示例任务书），再来协作画布提意见。</div></div>`);
    return;
  }
  const project = S.projects.find((p) => p.id === S.currentId) || S.projects[0];
  const roles = S.roles.length ? S.roles : [{ id: "assistant", name: "主创助理" }];
  if (!roles.some((r) => r.id === S.boardRole)) S.boardRole = roles[0].id;
  const projOptions = S.projects.map((p) => `<option value="${esc(p.id)}" ${p.id === project.id ? "selected" : ""}>${esc(p.name)}</option>`).join("");
  const roleOptions = roles.map((r) => `<option value="${esc(r.id)}" ${r.id === S.boardRole ? "selected" : ""}>${esc(r.name)}</option>`).join("");
  const cards = S.board || [];
  const cardsHtml = cards.length ? cards.map(renderBoardCard).join("") : "";
  const assets = S.boardAssets || [];
  const refRel = (S.boardRef || {}).rel || "";
  const refTitle = (S.boardRef || {}).title || refRel;
  const refOpts = assets.map((a) => `<option value="${esc(a.rel)}" ${a.rel === refRel ? "selected" : ""}>${esc(a.label)}</option>`);
  if (refRel && !assets.some((a) => a.rel === refRel)) refOpts.unshift(`<option value="${esc(refRel)}" selected>${esc(refTitle)}</option>`);
  const refOptions = [`<option value="" ${refRel ? "" : "selected"}>不关联（按项目整体回应）</option>`].concat(refOpts).join("");
  const refChip = refRel
    ? `<span class="chip blue">已关联：${esc(refTitle)}</span><button class="btn" data-bd-ref-clear="1">取消关联</button>`
    : `<span class="hint">选中后，AI 回应会自动带上这张图/这份成果的信息。</span>`;
  const emptyHtml = cards.length ? "" : `<div class="board-empty">画布还是空的。<br/>在上方写下一条意见或修改要求，添加后会生成一张“用户提出”意见卡；<br/>再点卡片上的“请 AI 回应”，AI 员工会按项目背景给出“AI 建议（待确认）”，您可随时修改、确认或删除。</div>`;
  view.innerHTML = tx(`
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
      <div class="collab-row" style="margin-top:9px">
        <label class="collab-field">关联图纸 / 成果（可选）<select class="select" id="bd-ref">${refOptions}</select></label>
        <div class="btn-row">${refChip}</div>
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
        <button class="btn primary" id="btn-bd-layout" ${S.boardLayoutBusy ? "disabled" : ""}>${S.boardLayoutBusy ? "整理中…" : "一键整理（按方案分区）"}</button>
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
    <div class="board-wrap">
      ${boardSideHtml()}
      <div class="board-stage" id="board-stage">
        <div class="board-world" id="board-world">
          <div class="board-zones" id="board-zones"></div>
          <svg class="board-lines" id="board-lines" width="8000" height="8000"></svg>
          ${cardsHtml}
        </div>
        ${emptyHtml}
      </div>
    </div>
    <p class="hint" style="margin-top:8px">说明：您可以在画布上铺开项目图纸/效果图，在旁边写意见，再请 AI 员工回应；所有内容都可随时拖动、修改、确认或删除，AI 只提建议、不替您拍板。您点“确认采用”的 AI 回应会自动带入后续 AI 对话（必须遵守）；删掉或取消确认后不再带入。</p>`);
  applyBoardView();
  renderZones();
  drawBoardLines();
  bindCollab();
}

async function askBoardCard(cid) {
  if (S.boardAsk[cid]) return;
  S.boardAsk[cid] = true;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/ask`, {
      method: "POST", body: {},
    });
    applyBoard(data);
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
      if (Array.isArray(data.zones)) { S.boardZones = data.zones; renderZones(); }
    } catch (e) { toast(e.message, "bad"); }
  });
}

export { applyBoard, applyBoardView, askBoardCard, bindBoardPointer, drawBoardLines, loadBoard, loadBoardAssets, loadBoardPlugins, loadBoardProject, renderBoardCard, renderCollab };
