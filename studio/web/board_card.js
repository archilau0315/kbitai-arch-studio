// 画布卡片渲染：默认“点评模式”每张卡只留一个主操作，其余收进“⋯”；工作台步骤号相关操作合并成一条确认条。

import { S, esc } from "./core.js";
import { receiptHtml } from "./board_receipt.js";

function openSteps() {
  return (((S.boardProject || {}).steps) || []).filter((s) => s.status !== "confirmed");
}

function replyOf(card) {
  return (S.board || []).find((c) => c.type === "reply" && c.parent_id === card.id);
}

function expanded(id) {
  return !!(S.boardPro || S.boardMore[id]);
}

function moreBtn(id, hasMore) {
  if (!hasMore || S.boardPro) return "";
  return `<button class="btn bcard-more-btn" data-bd-more="${esc(id)}">${expanded(id) ? "收起" : "⋯"}</button>`;
}

function moreBox(id, html) {
  if (!html || !expanded(id)) return "";
  // 箭头入口统一放在更多菜单第一项：任意卡片都能拉一条指向别的卡（只表达关系，不改内容）
  return `<div class="bcard-more"><button class="btn" data-bd-arrow-from="${esc(id)}">拉箭头指向…</button>${html}</div>`;
}

function imageCard(c) {
  const more = moreBox(c.id, `<a class="btn" href="${esc(c.image_url || "")}" target="_blank" rel="noopener">看大图</a>
    <button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  const isTemplate = !!c.template_app_id;
  const meta = isTemplate ? `${esc(c.title || "")} · 原图：${esc(c.source_title || c.source_rel || "")}` : esc(c.title || "");
  const picking = regionMode(c);
  const main = picking
    ? `<span class="cf-txt">在图上拖出要圈的区域</span><button class="btn" data-bd-region-cancel="1">取消圈选</button>`
    : !isTemplate
      ? `<button class="btn primary" data-bd-aimg="${esc(c.id)}">就这张图提意见</button>
         <button class="btn" data-bd-region="${esc(c.id)}">圈选批注</button>`
      : c.status === "confirmed"
        ? `<span class="chip green">已确认（用户）</span>`
        : `<button class="btn primary" data-bd-template-confirm="${esc(c.id)}">确认采用</button>`;
  return cardShell(c, "image", isTemplate ? (c.status === "confirmed" ? "green" : "amber") : "blue",
    c.label || "项目成果图", meta, `
    ${pickImageHtml(c, isTemplate ? `离线真实排版 · 未调用模型 · 原图未修改` : "")}
    <div class="bcard-actions">${main}${moreBtn(c.id, true)}</div>
    ${more}`);
}

// 圈选模式判断：只有被点中「圈选批注」的图片卡进入拖选状态
function regionMode(c) {
  return !!(S.boardRegion && S.boardRegion.id === c.id);
}

// 圈注区域的人话位置，卡片、气泡与提示共用
function regionPhrase(r) {
  if (!r) return "";
  const w = Number(r.w) || 0;
  const h = Number(r.h) || 0;
  const cx = (Number(r.x) || 0) + w / 2;
  const cy = (Number(r.y) || 0) + h / 2;
  const hx = cx < 0.34 ? "左" : cx > 0.66 ? "右" : "中";
  const vy = cy < 0.34 ? "上" : cy > 0.66 ? "下" : "中";
  return `${hx}${vy}区域 · 宽 ${Math.round(w * 100)}% × 高 ${Math.round(h * 100)}%`;
}

// 图片体：普通模式点开大图；圈选模式去掉链接，避免拖选时误跳转
function pickImageHtml(c, note) {
  const picking = regionMode(c);
  const img = `<img src="${esc(c.image_url || "")}" alt="${esc(c.title || "项目图纸或效果图")}" draggable="false"
    loading="lazy" decoding="async"
    ${picking ? "data-bd-pick-img=\"1\"" : ""} />`;
  const box = picking ? `<div class="bcard-pick-box" data-bd-pick-box="1"></div>` : "";
  const inner = picking ? img : `<a href="${esc(c.image_url || "")}" target="_blank" rel="noopener">${img}</a>`;
  return `<div class="bcard-img-wrap${picking ? " bcard-pick" : ""}">${inner}${box}</div>
    ${note ? `<div class="bcard-text">${note}</div>` : ""}`;
}

// 意见卡上的圈注缩略：按保存的相对坐标把原图裁到这一块
function regionThumb(c) {
  const r = c.region;
  if (!r || !c.region_url) return "";
  const w = Math.max(0.03, Number(r.w) || 0);
  const h = Math.max(0.03, Number(r.h) || 0);
  const bw = (100 / w).toFixed(1);
  const bh = (100 / h).toFixed(1);
  const px = w >= 0.995 ? 0 : (((Number(r.x) || 0) / (1 - w)) * 100).toFixed(1);
  const py = h >= 0.995 ? 0 : (((Number(r.y) || 0) / (1 - h)) * 100).toFixed(1);
  return `<div class="bcard-region">
    <div class="bcard-region-img" style="background-image:url('${esc(c.region_url)}');background-size:${bw}% ${bh}%;background-position:${px}% ${py}%"></div>
    <span class="hint">圈注：</span><span class="hint">${esc(regionPhrase(r))}</span>
    <button class="btn" data-bd-zoom-from="${esc(c.id)}">放大这一块</button>
    <button class="btn" data-bd-redraw-from="${esc(c.id)}">重绘这一块</button></div>`;
}

// 意见卡：AI 已回应但未确认时，把“确认采用 + 交给某步”合并成一条确认条（1 次点击完成两件事）。
function confirmBar(c, reply) {
  if (!reply || reply.status === "confirmed") return "";
  if (c.dispatch_step) {
    return `<div class="bcard-cf done"><span class="chip green">已交办：${esc(c.dispatch_step_name || c.dispatch_step)}</span>
      <button class="btn" data-bd-undispatch="${esc(c.id)}">撤回</button></div>`;
  }
  const steps = openSteps();
  if (!steps.length) {
    return `<div class="bcard-cf"><span class="cf-txt">AI 已回应；工作台步骤都已确认，暂时无处可交。</span>
      <button class="btn primary" data-bd-confirm="${esc(reply.id)}">确认采用</button></div>`;
  }
  const opts = steps.map((s) => `<option value="${esc(s.id)}" ${s.id === c.dispatch_step ? "selected" : ""}>${esc(s.name)}</option>`).join("");
  return `<div class="bcard-cf">
    <span class="cf-txt">AI 已回应，下一步？</span>
    <select class="select" data-bd-step-of="${esc(c.id)}">${opts}</select>
    <button class="btn primary" data-bd-confirmstep="${esc(c.id)}">确认采用并交给该步</button>
  </div>`;
}

function opinionCard(c) {
  const reply = replyOf(c);
  const steps = openSteps();
  const stepOpts = steps.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("");
  // 有待确认的回应时，“交给某步”已在确认条里，这里不再重复。
  const dispatchHtml = c.dispatch_step || (reply && reply.status !== "confirmed") || !stepOpts
    ? ""
    : `<select class="select" data-bd-step-of="${esc(c.id)}">${stepOpts}</select><button class="btn" data-bd-dispatch="${esc(c.id)}">交给这个步骤</button>`;
  const more = moreBox(c.id, `
    <button class="btn" data-bd-rc="${esc(c.id)}">重新回执</button>
    <button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>
    <button class="btn" data-bd-resolve="${esc(c.id)}">${c.status === "resolved" ? "重新打开" : "标为已解决"}</button>
    ${c.intent_at ? `<span class="chip green">已加为主创约束</span>` : `<button class="btn" data-bd-intent="${esc(c.id)}">加为主创约束</button>`}
    ${dispatchHtml}
    <button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  let body = `<div class="bcard-text">${esc(c.text || "")}</div>${regionThumb(c)}`;
  if (S.boardEditing[c.id]) {
    body = `<textarea class="textarea" data-bd-edit-text="${esc(c.id)}" maxlength="2500">${esc(c.text || "")}</textarea>
      <div class="bcard-actions"><button class="btn primary" data-bd-save="${esc(c.id)}">保存修改</button><button class="btn" data-bd-cancel="${esc(c.id)}">取消</button></div>${regionThumb(c)}`;
  }
  const meta = [!reply && c.ref_title ? `关联：${esc(c.ref_title)}` : "",
    c.region ? `<span>圈注：</span><span>${esc(regionPhrase(c.region))}</span>` : "",
    c.references && c.references.length ? `<span>带入 ${c.references.length} 条参考</span>` : "",
    c.role_name ? `AI 员工：${esc(c.role_name)}` : "",
    c.dispatch_step ? `已交给工作台：${esc(c.dispatch_step_name || c.dispatch_step)}` : "", c.intent_at ? "已加为主创约束" : "",
    c.superseded_by ? "<span>已出新版本（仅标注）</span>" : "", c.at ? esc(c.at) : ""].filter(Boolean).join(" · ");
  const ask = `<button class="btn primary" data-bd-ask="${esc(c.id)}" ${S.boardAsk[c.id] ? "disabled" : ""}>${S.boardAsk[c.id] ? "AI 回应中…" : (reply ? "再请 AI 回应" : "请 AI 回应")}</button>`;
  // 先回执、再执行：没回执时主按钮是“先请 AI 回执”，回执待确认时主按钮收进回执块里
  const rc = c.receipt || {};
  const receiptBtn = `<button class="btn primary" data-bd-rc="${esc(c.id)}" ${S.boardReceipt[c.id] ? "disabled" : ""}>${S.boardReceipt[c.id] ? "回执中…" : "先请 AI 回执"}</button>`;
  const main = !rc.status ? receiptBtn : (rc.status === "pending" ? "" : ask);
  return cardShell(c, "opinion", reply && reply.status === "confirmed" ? "green" : "amber",
    c.label || "用户提出", meta, body + receiptHtml(c) + confirmBar(c, reply) + `
    <div class="bcard-actions">${main}${moreBtn(c.id, true)}</div>${more}`,
    c.status === "resolved" ? `<span class="chip green">已解决</span>` : "");
}

function replyCard(c) {
  const more = moreBox(c.id, `<button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>
    <button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  let body = `<div class="bcard-text">${esc(c.text || "")}</div>`;
  if (S.boardEditing[c.id]) {
    body = `<textarea class="textarea" data-bd-edit-text="${esc(c.id)}" maxlength="2500">${esc(c.text || "")}</textarea>
      <div class="bcard-actions"><button class="btn primary" data-bd-save="${esc(c.id)}">保存修改</button><button class="btn" data-bd-cancel="${esc(c.id)}">取消</button></div>`;
  }
  const meta = [c.role_name ? `AI 员工：${esc(c.role_name)}` : "", c.model_name ? `模型：${esc(c.model_name)}` : "",
    c.reference_titles && c.reference_titles.length ? `<span>带入 ${c.reference_titles.length} 条参考</span>` : "",
    c.status === "confirmed" ? "已带入后续 AI 对话" : "", c.edited ? "含手动修改" : "",
    c.superseded_by ? "<span>已出新版本（仅标注）</span>" : "", c.at ? esc(c.at) : ""].filter(Boolean).join(" · ");
  const main = c.status === "confirmed"
    ? `<span class="chip green">已确认（用户）</span>`
    : `<button class="btn primary" data-bd-confirm="${esc(c.id)}">确认采用</button>`;
  return cardShell(c, "reply", c.status === "confirmed" ? "green" : "amber", c.label || "AI 建议（待确认）", meta,
    body + `<div class="bcard-actions">${main}${moreBtn(c.id, true)}</div>${more}`);
}

function candidateCard(c) {
  const parent = (S.board || []).find((x) => x.id === c.parent_id);
  const adopted = c.status === "adopted";
  const dropped = c.status === "dropped";
  let body = `<div class="bcard-text">${esc(c.text || "")}</div>`;
  if (S.boardEditing[c.id]) {
    body = `<textarea class="textarea" data-bd-edit-text="${esc(c.id)}" maxlength="2500">${esc(c.text || "")}</textarea>
      <div class="bcard-actions"><button class="btn primary" data-bd-save="${esc(c.id)}">保存修改</button><button class="btn" data-bd-cancel="${esc(c.id)}">取消</button></div>`;
  }
  const meta = [parent ? `<span>原件：</span>${esc(parent.title || parent.label || "")}` : "",
    c.version ? `第 ${esc(c.version)} 版` : "", c.role_name ? `AI 员工：${esc(c.role_name)}` : "",
    c.at ? esc(c.at) : ""].filter(Boolean).join(" · ");
  const cmp = `<button class="btn" data-bd-cmp="${esc(c.id)}" data-bd-cmp2="${esc(c.parent_id || "")}">和原件比较</button>`;
  const lin = `<button class="btn" data-bd-lineage="${esc(c.id)}">版本谱系</button>`;
  const branch = dropped ? "" : `<button class="btn" data-bd-branch="${esc(c.id)}">在此版本继续</button>`;
  // 采纳之后才允许“交给工作台某一步”：写成该步执行要求，不改任何已生成成果。
  const steps = openSteps();
  const applied = c.applied_step
    ? `<span class="chip green">已交办：${esc(c.applied_step_name || c.applied_step)}</span><button class="btn" data-bd-undispatch="${esc(c.id)}">撤回</button>`
    : "";
  const applyHtml = !adopted || applied || !steps.length ? applied
    : `<select class="select" data-bd-step-of="${esc(c.id)}">${steps.map((s) =>
        `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("")}</select>
       <button class="btn" data-bd-apply="${esc(c.id)}">用这一版交给该步</button>`;
  const acts = dropped
    ? `<span class="chip slate">已丢弃</span>${lin}<button class="btn" data-bd-del="${esc(c.id)}">删除</button>`
    : adopted
      ? `<span class="chip green">已采纳（原件未改动）</span>${cmp}${lin}${branch}${applyHtml}`
      : `<button class="btn primary" data-bd-adopt="${esc(c.id)}">采纳这一版</button>${cmp}${lin}${branch}
         <button class="btn" data-bd-drop="${esc(c.id)}">丢弃</button>
         <button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>`;
  const ver = c.version ? `<span class="chip slate">v${esc(c.version)}</span>` : "";
  return cardShell(c, "candidate", adopted ? "green" : dropped ? "slate" : c.status === "replaced" ? "slate" : "amber",
    c.label || "候选版本（待采纳）", meta, body + `<div class="bcard-actions">${acts}</div>`, ver);
}

function pluginCard(c) {
  const more = moreBox(c.id, `<button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  return cardShell(c, "plugin", "slate", c.label || "插件结果（仅供参考）", esc(c.title || ""), `
    <div class="bcard-text">${esc(c.text || "")}</div>
    <div class="bcard-actions"><button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>${moreBtn(c.id, true)}</div>${more}`);
}

// 参考图解读卡：图片 + 客观描述 + 四类要点；编辑时就地改，保存写回同一张解读卡。
function refcardBody(c) {
  if (S.boardRefEdit[c.id]) {
    const draft = S.boardRefEdit[c.id];
    const area = (key, label, rows) => `<label class="wide">${label}
      <textarea class="textarea" data-bd-ref-field="${esc(key)}" rows="${rows}" maxlength="2500">${esc(draft[key] || "")}</textarea>
    </label>`;
    return `<div class="kb-form">
      ${area("seen", "客观描述", 3)}
      ${area("borrow", "可借鉴（每行一条）", 3)}
      ${area("avoid", "不照搬（每行一条）", 3)}
      ${area("apply", "应用建议（每行一条）", 3)}
      ${area("questions", "待确认问题（每行一条）", 2)}
      <div class="bcard-actions">
        <button class="btn primary" data-bd-ref-save="${esc(c.id)}">保存解读</button>
        <button class="btn" data-bd-ref-cancel="${esc(c.id)}">取消</button>
      </div>
    </div>`;
  }
  const list = (key, label) => ((c[key] || []).length
    ? `<div class="bcard-text"><b>${label}</b>${(c[key] || []).map((x) => `<div>· ${esc(x)}</div>`).join("")}</div>`
    : "");
  return `${c.image_url ? pickImageHtml(c) : ""}
    ${c.seen ? `<div class="bcard-text">${esc(c.seen)}</div>` : `<div class="bcard-text">还没有解读内容，可点“编辑解读”手动填写。</div>`}
    ${list("borrow", "可借鉴")}${list("avoid", "不照搬")}${list("apply", "应用建议")}${list("questions", "待确认问题")}`;
}

// 模板草案：主图区位置 + 配色 + 版式规则；确认后进模板库，才可用于生成排版图。
function tpldraftBody(c) {
  const pal = c.palette || {};
  const chips = Object.keys(pal).map((k) => `<span class="chip slate">${esc(k)} ${esc(pal[k])}</span>`).join("");
  const list = (items) => (items || []).map((x) => `<div>· ${esc(x)}</div>`).join("");
  return `${c.archetype ? `<div class="bcard-text"><b>主图区：</b>${esc(c.archetype)}</div>` : ""}
    ${chips ? `<div class="bcard-actions">${chips}</div>` : ""}
    ${(c.rules || []).length ? `<div class="bcard-text"><b>版式规则</b>${list(c.rules)}</div>` : ""}
    ${(c.reuse_notes || []).length ? `<div class="bcard-text"><b>复用建议</b>${list(c.reuse_notes)}</div>` : ""}`;
}

function referenceCard(c) {
  const kindLabel = { knowledge: "知识", template: "模板", skill: "技能", plugin: "插件", output: "成果", refcard: "参考图", tpldraft: "模板草案" }[c.ref_kind] || "参考";
  let more = moreBox(c.id, `<button class="btn" data-bd-edit="${esc(c.id)}">编辑</button>
    <button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  let body = `<div class="bcard-text">${esc(c.text || "")}</div>`;
  if (S.boardEditing[c.id]) {
    body = `<textarea class="textarea" data-bd-edit-text="${esc(c.id)}" maxlength="2500">${esc(c.text || "")}</textarea>
      <div class="bcard-actions"><button class="btn primary" data-bd-save="${esc(c.id)}">保存修改</button><button class="btn" data-bd-cancel="${esc(c.id)}">取消</button></div>`;
  }
  const plugin = c.ref_kind === "plugin";
  const template = c.ref_kind === "template";
  const skill = c.ref_kind === "skill";
  const output = c.ref_kind === "output";
  const refcard = c.ref_kind === "refcard";
  const tpldraft = c.ref_kind === "tpldraft";
  if (refcard) body = refcardBody(c);
  if (tpldraft) body = tpldraftBody(c);
  const assets = S.boardAssets || [];
  const task = output ? null : (S.task || null);
  const steps = (task && task.steps) || [];
  const ownTask = task && (task.current_step === c.ref_id || task.pending_step === c.ref_id
    || (steps.length === 1 && steps[0] === c.ref_id));
  const running = ownTask && ["queued", "running"].includes(task.status);
  const waiting = ownTask && task.status === "awaiting_confirmation";
  const taskBusy = task && ["queued", "running", "awaiting_confirmation"].includes(task.status);
  const step = (((S.boardFlow || {}).nodes) || []).find((n) => n.kind === "step" && n.ref === c.ref_id) || {};
  // 成果以当前项目实时状态为准：用户覆盖后打开用户版本，并显示历史提示
  const live = output ? ((S.boardOutputs || []).find((o) => o.id === c.ref_id) || {}) : {};
  const openUrl = live.url || c.url || "";
  const overridden = !!live.overridden;
  const hasHistory = Number(live.history_count || 0) > 0;
  const editable = live.editable !== undefined ? !!live.editable : !!c.editable;
  const histOpen = output && !!(S.boardHistOpen || {})[c.id];
  const histItems = output ? (((S.boardOutputHist || {})[c.ref_id]) || []) : [];
  let runMeta = plugin ? `<span>${c.run_count ? `已运行 ${c.run_count} 次` : "待运行"}</span>`
    : template ? `<span>${c.run_count ? `已生成 ${c.run_count} 次` : "待生成排版图"}</span>`
      : refcard ? `<span>${c.status === "confirmed" ? "已确认（用户）" : "待确认解读"}</span>`
        : tpldraft ? `<span>${c.status === "confirmed" ? "已进入模板库" : "待确认草案"}</span>`
        : output ? `<span>${overridden ? "已确认（用户）" : "只读成果"}</span>${hasHistory ? `<span>有历史版本</span>` : ""}` : "";
  if (skill) {
    runMeta = `<span>${c.run_count ? `已运行 ${c.run_count} 次` : "待运行"}</span>` +
      `<span>${esc(waiting ? "等待您确认" : running ? "执行中" : step.status_label || "尚未运行")}</span>`;
  }
  const meta = [runMeta, c.at ? esc(c.at) : ""].filter(Boolean).join(" · ");
  const picker = template && !S.boardEditing[c.id] ? `<select class="select" data-bd-template-source="${esc(c.id)}" style="width:100%;margin:10px 0 6px">
    <option value="">选择一张项目图片</option>
    ${assets.map((a) => `<option value="${esc(a.rel)}">${esc(a.label)}</option>`).join("")}
    ${assets.length ? "" : `<option value="" disabled>暂无项目图片，请先上传或生成</option>`}
  </select>` : "";
  let run = "";
  if (plugin) {
    run = `<button class="btn primary" data-bd-plugin-node="${esc(c.id)}" ${S.boardPluginBusy ? "disabled" : ""}>${S.boardPluginBusy === c.ref_id ? "运行中…" : "运行插件"}</button>`;
  } else if (template) {
    run = `<button class="btn primary" data-bd-template-node="${esc(c.id)}" ${S.boardTemplateBusy || !assets.length ? "disabled" : ""}>${S.boardTemplateBusy === c.id ? "排版生成中…" : "生成待确认排版图"}</button>`;
  } else if (refcard) {
    run = S.boardRefEdit[c.id] ? ""
      : c.status === "confirmed"
        ? `<span class="chip green">已确认（用户）</span>`
        : `<button class="btn primary" data-bd-ref-confirm="${esc(c.ref_id)}">确认解读</button>`;
  } else if (tpldraft) {
    run = c.status === "confirmed"
      ? `<span class="chip green">已进入模板库</span>`
      : `<button class="btn primary" data-bd-tpl-confirm="${esc(c.ref_id)}">确认模板草案</button>`;
  } else if (output) {
    run = openUrl ? `<a class="btn primary" href="${esc(openUrl)}" target="_blank" rel="noopener">打开成果</a>` : "";
    if (editable) run += `<button class="btn" data-bd-output-edit="${esc(c.ref_id)}">去工作台编辑</button>`;
  } else if (skill && waiting) {
    run = `<button class="btn primary" data-board-wb="todo">去确认当前步骤</button>`;
  } else if (skill) {
    const label = S.boardSkillBusy === c.id ? "正在启动…" : running ? "执行中…" : c.run_count ? "重新运行" : "运行此技能";
    run = `<button class="btn primary" data-bd-skill-node="${esc(c.id)}" ${S.boardSkillBusy || taskBusy ? "disabled" : ""}>${label}</button>`;
  }
  const ask = plugin || output || refcard || tpldraft ? "" : `<button class="btn ${template || skill ? "" : "primary"}" data-bd-use-ref="${esc(c.id)}">选中并提问</button>`;
  const hint = template ? "离线生成，不调用模型，不改原图"
    : skill ? "手动单步运行，不自动执行下游；结果按原流程确认"
      : refcard ? "确认后自动带入后续 AI 对话（须遵守）；画布只读原图，不改项目文件"
        : tpldraft ? "确认后进入模板库，可在「模板」标签生成待确认排版图；草案只是 AI 建议"
        : output ? "只读成果节点，打开查看原始文件；画布不会修改它"
          + (editable ? "；文字编辑与历史版本在工作台完成" : "") : "";
  // 成果节点：更多里放“导出 HTML / 历史清单”，历史条目直接指向对应的历史文件
  if (output) {
    more = moreBox(c.id, `<button class="btn" data-bd-output-export="${esc(c.ref_id)}">导出 HTML</button>
      <button class="btn" data-bd-output-history="${esc(c.id)}">${histOpen ? "收起历史" : "历史清单"}</button>
      <button class="btn" data-bd-del="${esc(c.id)}">删除</button>`);
  }
  // 模板草案节点：待确认时可放弃草案（草案与节点一并移除），已确认则只保留删除节点
  if (tpldraft) {
    more = moreBox(c.id, `${c.status === "confirmed" ? "" : `<button class="btn" data-bd-tpl-discard="${esc(c.ref_id)}">放弃草案</button>`}
      <button class="btn" data-bd-del="${esc(c.id)}">删除节点</button>`);
  }
  // 解读卡节点：编辑就地改解读内容，删除节点不影响既有解读与讨论
  if (refcard) {
    more = moreBox(c.id, `<button class="btn" data-bd-ref-edit="${esc(c.id)}">编辑解读</button>
      ${c.image_url ? `<button class="btn" data-bd-region="${esc(c.id)}">圈选批注</button>
      <a class="btn" href="${esc(c.image_url)}" target="_blank" rel="noopener">打开原图</a>` : ""}
      <button class="btn" data-bd-del="${esc(c.id)}">删除节点</button>`);
  }
  const histUrl = (h) => `/files/${encodeURIComponent(S.currentId || "")}/studio/overrides_history/`
    + `${encodeURIComponent(c.ref_id)}/${encodeURIComponent(h.name)}.md`;
  const histHtml = histOpen ? `<div class="bcard-more">${histItems.length
    ? histItems.map((h) => `<a class="btn" href="${esc(histUrl(h))}" target="_blank" rel="noopener">${esc(h.at || h.name)}</a>`).join("")
    : `<span class="hint">还没有历史版本：每次保存都会把上一版存进历史，可随时回看与恢复。</span>`}</div>` : "";
  return cardShell(c, "reference", "blue", skill ? "技能节点" : output ? "成果节点" : refcard ? (c.label || "参考解读") : c.label || "引用参考", meta,
    `<div class="bcard-title">${esc(c.title || "")}</div>` + body + picker +
    `${hint ? `<div class="hint">${hint}</div>` : ""}` + histHtml +
    `<div class="bcard-actions">${run}${ask}<span class="chip slate">${kindLabel}</span>${moreBtn(c.id, true)}</div>${more}`);
}

function cardShell(c, kind, chipCls, labelText, meta, body, extraHead) {
  let cls = "bcard " + kind;
  if (c.status === "confirmed") cls += " confirmed";
  if (c.status === "resolved") cls += " resolved";
  if (c.type === "candidate") cls += " cand-" + (c.status || "draft");
  if (S.boardCtx === c.id) cls += " ctx";
  if (S.boardArrowFrom) cls += S.boardArrowFrom === c.id ? " arrow-source" : " arrow-target";
  const x = Number(c.x) || 0;
  const y = Number(c.y) || 0;
  const refIds = [...new Set([...(c.ref_ids || []), ...(c.references || []).map((r) => r.id)])].filter(Boolean).join(",");
  return `<div class="${cls}" data-bd-card="${esc(c.id)}" data-parent="${esc(c.parent_id || "")}" data-refs="${esc(refIds)}" data-x="${x}" data-y="${y}" style="left:${x}px;top:${y}px">
    <div class="bcard-head" title="按住这里可拖动卡片">
      <span class="chip ${chipCls}">${esc(labelText)}</span>
      ${extraHead || ""}
      <span class="hint">${meta}</span>
    </div>
    ${body}
  </div>`;
}

function renderBoardCard(c) {
  const t = c.type;
  if (t === "image") return imageCard(c);
  if (t === "reply") return replyCard(c);
  if (t === "candidate") return candidateCard(c);
  if (t === "plugin") return pluginCard(c);
  if (t === "reference") return referenceCard(c);
  return opinionCard(c);
}

export { regionPhrase, renderBoardCard };
