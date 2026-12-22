// 协作画布的指针与表单交互。

import { $, $$, S, api, toast } from "./core.js";
import { applyBoard, applyBoardView, askBoardCard, branchCandidate, loadBoardAssets, loadBoardPlugins, openAssets, openCompare, openLineage, renderCollab } from "./board.js";
import { focusCard } from "./board_flow.js";
import { boardRedo, boardUndo, toggleHistory } from "./board_history.js";
import { schedulePoll } from "./data.js";

let selBound = false;

async function runBoardSkill(sourceId) {
  if (S.boardSkillBusy || !S.currentId) return;
  S.boardSkillBusy = sourceId;
  renderCollab();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(sourceId)}/skill-run`, {
      method: "POST", body: {},
    });
    applyBoard(data);
    S.task = data.task || S.task;
    S.boardSkillBusy = "";
    renderCollab();
    schedulePoll();
    toast("已启动当前技能：只运行这一步，不自动执行下游", "ok");
  } catch (e) {
    S.boardSkillBusy = "";
    renderCollab();
    toast(e.message, "bad");
  }
}

async function runBoardPlugin(pluginId, sourceId = "") {
  if (S.boardPluginBusy || !S.currentId) return;
  S.boardPluginBusy = pluginId;
  renderCollab();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/plugins/${encodeURIComponent(pluginId)}/run`, {
      method: "POST", body: sourceId ? { source_id: sourceId } : {},
    });
    applyBoard(data);
    S.boardPluginBusy = "";
    renderCollab();
    if (sourceId) {
      focusCard((data.card || {}).id || sourceId);
      toast("插件已运行，结果已连接到插件节点", "ok");
    } else {
      toast("插件已运行，结果卡片已放到画布下方（仅供参考）", "ok");
    }
  } catch (e) {
    S.boardPluginBusy = "";
    renderCollab();
    toast(e.message, "bad");
  }
}

async function runBoardTemplate(sourceId) {
  if (S.boardTemplateBusy || !S.currentId) return;
  const picker = document.querySelector(`[data-bd-template-source="${sourceId}"]`);
  const sourceRel = picker ? picker.value : "";
  if (!sourceRel) return toast("请选择一张项目图片", "bad");
  S.boardTemplateBusy = sourceId;
  renderCollab();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(sourceId)}/template-run`, {
      method: "POST", body: { source_rel: sourceRel },
    });
    applyBoard(data);
    S.boardTemplateBusy = "";
    renderCollab();
    focusCard((data.card || {}).id || sourceId);
    toast("已生成真实待确认排版图；未调用模型，原图未修改", "ok");
  } catch (e) {
    S.boardTemplateBusy = "";
    renderCollab();
    toast(e.message, "bad");
  }
}

// 资产面板里的解读卡状态与画布节点保持同步，避免面板显示旧状态
async function syncRefcardAssets() {
  if (!S.currentId || !S.boardAssetData) return;
  try {
    const items = (await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/refcards`)).items || [];
    S.boardAssetData = { ...S.boardAssetData, refcards: items };
  } catch (e) { /* 面板同步失败不影响画布 */ }
}

// 模板草案确认/放弃后，草案清单与模板库一起刷新，避免面板显示旧状态
async function syncTpldraftAssets() {
  if (!S.currentId || !S.boardAssetData) return;
  try {
    const [drafts, assets] = await Promise.all([
      api(`/api/projects/${encodeURIComponent(S.currentId)}/board/tpldrafts`),
      api("/api/board-assets"),
    ]);
    S.boardAssetData = { ...S.boardAssetData, ...assets, tpldrafts: drafts.items || [] };
  } catch (e) { /* 面板同步失败不影响画布 */ }
}

function bindCollab() {
  const stage = $("#board-stage");
  // 命令条点“取消选择”时回到画布：清掉选中并重画描边（window 监听只绑一次）
  if (!selBound) {
    selBound = true;
    window.addEventListener("kbitai:selclear", () => {
      S.boardCtx = "";
      S.boardPick = [];
      renderCollab();
    });
  }
  const toolsBtn = $("#btn-bd-tools");
  if (toolsBtn) toolsBtn.addEventListener("click", () => { S.boardTools = !S.boardTools; renderCollab(); });
  const toolsClose = $("#btn-bd-tools-close");
  if (toolsClose) toolsClose.addEventListener("click", () => { S.boardTools = false; renderCollab(); });
  const proBtn = $("#btn-bd-pro");
  if (proBtn) proBtn.addEventListener("click", () => { S.boardPro = !S.boardPro; S.boardMore = {}; renderCollab(); });
  const undoBtn = $("#btn-bd-undo");
  if (undoBtn) undoBtn.addEventListener("click", () => boardUndo(renderCollab));
  const redoBtn = $("#btn-bd-redo");
  if (redoBtn) redoBtn.addEventListener("click", () => boardRedo(renderCollab));
  const histBtn = $("#btn-bd-history");
  if (histBtn) histBtn.addEventListener("click", () => toggleHistory(renderCollab));
  const histClose = $("#btn-bd-history-close");
  if (histClose) histClose.addEventListener("click", () => { S.boardHistoryOpen = false; renderCollab(); });
  const refToggle = $("#btn-bd-ref-toggle");
  if (refToggle) refToggle.addEventListener("click", () => { S.boardRefOpen = !S.boardRefOpen; renderCollab(); });
  // 卡片“⋯”：展开/收起次要操作
  $$("[data-bd-more]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.bdMore;
    S.boardMore[id] = !S.boardMore[id];
    renderCollab();
  }));
  // 合并动作：确认采用 + 交给当前选中的工作台步骤（一次点击完成）
  $$("[data-bd-confirmstep]").forEach((b) => b.addEventListener("click", async () => {
    const cid = b.dataset.bdConfirmstep;
    const sel = document.querySelector(`[data-bd-step-of="${cid}"]`);
    const stepId = sel ? sel.value : "";
    if (!stepId) return toast("请先选择要交给的工作台步骤", "bad");
    const reply = (S.board || []).find((c) => c.type === "reply" && c.parent_id === cid && c.status !== "confirmed");
    b.disabled = true;
    try {
      if (reply) {
        const confirmed = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(reply.id)}`, {
          method: "POST", body: { status: "confirmed" },
        });
        applyBoard(confirmed);
      }
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/dispatch`, {
        method: "POST", body: { step_id: stepId },
      });
      applyBoard(data);
      renderCollab();
      toast(`已确认采用，并交给工作台：${(data.step || {}).name || stepId}`, "ok");
    } catch (e) {
      b.disabled = false;
      toast(e.message, "bad");
    }
  }));
  const layoutBtn = $("#btn-bd-layout");
  if (layoutBtn) layoutBtn.addEventListener("click", async () => {
    if (!S.currentId || S.boardLayoutBusy) return;
    S.boardLayoutBusy = true;
    renderCollab();
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/layout`, { method: "POST", body: {} });
      applyBoard(data);
      S.boardLayoutBusy = false;
      renderCollab();
      const zones = S.boardZones || [];
      toast(zones.length ? `已按方案分区整理：${zones.map((z) => z.title).join(" / ")}` : "画布上还没有卡片", "ok");
    } catch (e) {
      S.boardLayoutBusy = false;
      renderCollab();
      toast(e.message, "bad");
    }
  });
  const refSel = $("#bd-ref");
  if (refSel) refSel.addEventListener("change", () => {
    const rel = refSel.value;
    if (!rel) S.boardRef = null;
    else {
      const asset = (S.boardAssets || []).find((a) => a.rel === rel);
      S.boardRef = { rel, title: (asset && asset.label) || rel };
    }
    renderCollab();
  });
  $$("[data-bd-ref-clear]").forEach((b) => b.addEventListener("click", () => {
    S.boardRef = null;
    renderCollab();
  }));
  $$("[data-bd-dispatch]").forEach((b) => b.addEventListener("click", async () => {
    const cid = b.dataset.bdDispatch;
    const sel = document.querySelector(`[data-bd-step-of="${cid}"]`);
    const stepId = sel ? sel.value : "";
    if (!stepId) return toast("请先选择要交给的工作台步骤", "bad");
    b.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}/dispatch`, {
        method: "POST", body: { step_id: stepId },
      });
      applyBoard(data);
      renderCollab();
      toast(`已交给工作台：${(data.step || {}).name || stepId}；该步骤会显示这条意见`, "ok");
    } catch (e) {
      b.disabled = false;
      toast(e.message, "bad");
    }
  }));
  $$("[data-bd-undispatch]").forEach((b) => b.addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(b.dataset.bdUndispatch)}/undispatch`, { method: "POST", body: {} });
      applyBoard(data);
      renderCollab();
      toast("已从工作台撤回这条意见", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-bd-intent]").forEach((b) => b.addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(b.dataset.bdIntent)}/to-intent`, { method: "POST", body: {} });
      applyBoard(data);
      renderCollab();
      toast("已加为“主创约束”，后续 AI 对话必须遵守", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-bd-jump]").forEach((li) => li.addEventListener("click", () => {
    const el = document.querySelector(`[data-bd-card="${li.dataset.bdJump}"]`);
    if (!el || !stage) return;
    const cx = (parseFloat(el.style.left) || 0) + el.offsetWidth / 2;
    const cy = (parseFloat(el.style.top) || 0) + 70;
    S.boardView.tx = Math.round(stage.clientWidth / 2 - cx * S.boardView.z);
    S.boardView.ty = Math.round(stage.clientHeight / 2 - cy * S.boardView.z);
    applyBoardView();
    el.classList.add("flash");
    setTimeout(() => el.classList.remove("flash"), 1200);
  }));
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
  const assetsBtn = $("#btn-bd-assets");
  if (assetsBtn) assetsBtn.addEventListener("click", () => openAssets());
  $$("[data-bd-plugin]").forEach((btn) => btn.addEventListener("click", () => {
    runBoardPlugin(btn.dataset.bdPlugin);
  }));
  $$("[data-bd-plugin-node]").forEach((btn) => btn.addEventListener("click", () => {
    const card = (S.board || []).find((c) => c.id === btn.dataset.bdPluginNode);
    if (card && card.ref_kind === "plugin") runBoardPlugin(card.ref_id, card.id);
  }));
  $$("[data-bd-template-node]").forEach((btn) => btn.addEventListener("click", () => {
    runBoardTemplate(btn.dataset.bdTemplateNode);
  }));
  $$("[data-bd-skill-node]").forEach((btn) => btn.addEventListener("click", () => {
    runBoardSkill(btn.dataset.bdSkillNode);
  }));
  // 成果节点：文字成果直接跳到工作台既有覆盖编辑器，画布不另做一套编辑界面
  $$("[data-bd-output-edit]").forEach((btn) => btn.addEventListener("click", () => {
    S.wbTab = "output";
    S.wbPendingOverride = btn.dataset.bdOutputEdit;
    location.hash = "#workbench";
    toast("已打开工作台的成果编辑框，改完保存即可；画布原件不会被改写", "ok");
  }));
  // 成果导出：后端把当前版本转成单文件 HTML，前端直接下载，不另存项目文件
  $$("[data-bd-output-export]").forEach((btn) => btn.addEventListener("click", async () => {
    const key = btn.dataset.bdOutputExport;
    if (!S.currentId || !key) return;
    btn.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/outputs/${encodeURIComponent(key)}/export`);
      const url = URL.createObjectURL(new Blob([data.html || ""], { type: "text/html;charset=utf-8" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = data.filename || `${key}.html`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      btn.disabled = false;
      toast("已导出当前版本 HTML，可直接打开或发给别人", "ok");
    } catch (e) {
      btn.disabled = false;
      toast(e.message, "bad");
    }
  }));
  // 成果历史清单：调用既有覆盖历史接口，条目直接打开对应历史文件
  $$("[data-bd-output-history]").forEach((btn) => btn.addEventListener("click", async () => {
    const card = (S.board || []).find((c) => c.id === btn.dataset.bdOutputHistory);
    if (!card || !S.currentId) return;
    if (S.boardHistOpen[card.id] && S.boardOutputHist[card.ref_id]) {
      delete S.boardHistOpen[card.id];
      renderCollab();
      return;
    }
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/overrides/${encodeURIComponent(card.ref_id)}/history`);
      S.boardOutputHist[card.ref_id] = data.items || [];
      S.boardHistOpen[card.id] = true;
      renderCollab();
    } catch (e) { toast(e.message, "bad"); }
  }));
  // 解读卡：确认后带入 AI 对话；编辑就地改，保存写回同一张卡
  $$("[data-bd-ref-confirm]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!S.currentId || S.boardRefBusy) return;
    const rid = btn.dataset.bdRefConfirm;
    S.boardRefBusy = true;
    btn.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/refcards/${encodeURIComponent(rid)}/confirm`, {
        method: "POST", body: {},
      });
      applyBoard(data);
      S.boardRefBusy = false;
      await syncRefcardAssets();
      renderCollab();
      toast("解读已确认，会带入后续 AI 对话（仍可继续编辑）", "ok");
    } catch (e) {
      S.boardRefBusy = false;
      renderCollab();
      toast(e.message, "bad");
    }
  }));
  $$("[data-bd-ref-edit]").forEach((btn) => btn.addEventListener("click", () => {
    const card = (S.board || []).find((c) => c.id === btn.dataset.bdRefEdit);
    if (!card) return;
    const join = (v) => (Array.isArray(v) ? v.join("\n") : "");
    S.boardRefEdit[card.id] = {
      seen: card.seen || "", borrow: join(card.borrow), avoid: join(card.avoid),
      apply: join(card.apply), questions: join(card.questions),
    };
    renderCollab();
  }));
  $$("[data-bd-ref-save]").forEach((btn) => btn.addEventListener("click", async () => {
    const card = (S.board || []).find((c) => c.id === btn.dataset.bdRefSave);
    if (!card || !S.currentId) return;
    const el = document.querySelector(`[data-bd-card="${card.id}"]`);
    const body = {};
    const lists = ["borrow", "avoid", "apply", "questions"];
    (el ? el.querySelectorAll("[data-bd-ref-field]") : []).forEach((f) => { body[f.dataset.bdRefField] = f.value; });
    if (!String(body.seen || "").trim() && !lists.some((k) => String(body[k] || "").trim())) {
      return toast("至少填一条解读内容再保存", "bad");
    }
    btn.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/refcards/${encodeURIComponent(card.ref_id)}/update`, {
        method: "POST", body,
      });
      applyBoard(data);
      delete S.boardRefEdit[card.id];
      await syncRefcardAssets();
      renderCollab();
      toast("解读已保存；未确认前仍只是 AI 建议", "ok");
    } catch (e) {
      btn.disabled = false;
      toast(e.message, "bad");
    }
  }));
  $$("[data-bd-ref-cancel]").forEach((btn) => btn.addEventListener("click", () => {
    delete S.boardRefEdit[btn.dataset.bdRefCancel];
    renderCollab();
  }));
  // 模板草案：确认进模板库；放弃则草案与节点一并移除
  $$("[data-bd-tpl-confirm]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!S.currentId) return;
    const tid = btn.dataset.bdTplConfirm;
    btn.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/tpldrafts/${encodeURIComponent(tid)}/confirm`, {
        method: "POST", body: {},
      });
      applyBoard(data);
      await syncTpldraftAssets();
      renderCollab();
      toast("模板草案已确认，已进入模板库；可在「模板」标签生成排版图", "ok");
    } catch (e) {
      btn.disabled = false;
      toast(e.message, "bad");
    }
  }));
  $$("[data-bd-tpl-discard]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!S.currentId) return;
    if (!window.confirm("放弃这份模板草案吗？草案与画布节点都会移除，已确认的模板不受影响。")) return;
    const tid = btn.dataset.bdTplDiscard;
    btn.disabled = true;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/tpldrafts/${encodeURIComponent(tid)}/discard`, {
        method: "POST", body: {},
      });
      applyBoard(data);
      await syncTpldraftAssets();
      renderCollab();
      toast("模板草案已放弃，画布节点已移除", "ok");
    } catch (e) {
      btn.disabled = false;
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
      applyBoard(data);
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
    S.askDraft = `关于《${card.title || "这张图"}》：`;
    S.boardRef = { rel: card.source_rel || "", title: card.title || "这张图" };
    S.boardPicker = false;
    renderCollab();
    window.dispatchEvent(new CustomEvent("kbitai:askdraft"));
    toast("已关联这张图，请补充意见后发送", "ok");
  }));
  const zoomBtn = (action) => {
    if (action === "reset") S.boardView = { tx: 40, ty: 40, z: 1 };
    if (action === "in") S.boardView.z = Math.min(2, Math.round((S.boardView.z + 0.1) * 100) / 100);
    if (action === "out") S.boardView.z = Math.max(0.4, Math.round((S.boardView.z - 0.1) * 100) / 100);
    applyBoardView();
  };
  $$("[data-bd-zoom]").forEach((btn) => btn.addEventListener("click", () => zoomBtn(btn.dataset.bdZoom)));

  if (stage) {
    // 选中感知：点卡片即选中（底部命令条据此带上下文），点空白取消；刚拖动过的卡片不算点击
    stage.addEventListener("click", (ev) => {
      if (Date.now() - (S.boardDragMoved || 0) < 300) return;
      const cardEl = ev.target.closest ? ev.target.closest("[data-bd-card]") : null;
      if (cardEl) {
        if (ev.target.closest("button, input, textarea, select, a")) return;
        const id = cardEl.dataset.bdCard;
        S.boardCtx = S.boardCtx === id ? "" : id;
        S.boardPick = [];
        const card = (S.board || []).find((c) => c.id === S.boardCtx);
        if (card && card.type === "image" && card.source_rel) {
          S.boardRef = { rel: card.template_app_id ? card.output_rel : card.source_rel, title: card.title || "这张图" };
        }
      } else if (ev.target.closest(".bgroup, .bflow, .binsp, .bbatch, .bmini, .board-empty")) {
        return;
      } else if (!S.boardCtx) {
        return;
      } else {
        S.boardCtx = "";
      }
      renderCollab();
      window.dispatchEvent(new CustomEvent("kbitai:selchange"));
    });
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
      const narrow = ev.pointerType === "touch" && window.matchMedia("(max-width: 820px)").matches;
      S.boardDrag = { mode: "pan", pid: ev.pointerId, sx: ev.clientX, sy: ev.clientY,
                      tx: S.boardView.tx, ty: S.boardView.ty,
                      ly: ev.clientY, scroll: false, narrow };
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
      applyBoard(data);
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
      applyBoard(data);
      renderCollab();
      toast(okMsg, "ok");
    } catch (e) { toast(e.message, "bad"); }
  };
  const removeCard = async (cid) => {
    const card = (S.board || []).find((c) => c.id === cid);
    const isTemplate = !!(card && card.template_app_id);
    const msg = isTemplate
      ? "确认删除这张排版图吗？将同时删除对应排版记录和 PNG 文件；原图与模板不受影响。"
      : "确认删除这张卡片吗？删除意见卡会同时删除它的 AI 回应。";
    if (!window.confirm(msg)) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}`, { method: "DELETE" });
      applyBoard(data);
      delete S.boardEditing[cid];
      renderCollab();
      toast(isTemplate ? "排版图、排版记录和卡片已删除" : "卡片已删除", "ok");
    } catch (e) { toast(e.message, "bad"); }
  };

  $$("[data-bd-use-ref]").forEach((b) => b.addEventListener("click", () => {
    S.boardCtx = b.dataset.bdUseRef;
    S.boardPick = [];
    renderCollab();
    window.dispatchEvent(new CustomEvent("kbitai:selchange"));
    const input = $("#ask-input");
    if (input) {
      input.focus();
      input.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }));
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
  $$("[data-bd-template-confirm]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认采用这张排版图吗？只会确认此排版记录，不会覆盖原图或其它成果。")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(b.dataset.bdTemplateConfirm)}/template-confirm`, {
        method: "POST", body: {},
      });
      applyBoard(data);
      renderCollab();
      toast("排版图已确认；原图与其它成果未修改", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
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
  // 候选版本：采纳只打标、原件不改；丢弃只是标记；比较走只读面板
  $$("[data-bd-adopt]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("采纳这一版候选吗？原件内容不会被覆盖，只会标注“已出新版本”。")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/candidates/${encodeURIComponent(b.dataset.bdAdopt)}/adopt`, { method: "POST", body: {} });
      applyBoard(data);
      renderCollab();
      toast("已采纳这一版（原件未改动，只做了标注）", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-bd-apply]").forEach((b) => b.addEventListener("click", async () => {
    const cid = b.dataset.bdApply;
    const pick = document.querySelector(`[data-bd-step-of="${cid}"]`);
    const stepId = (pick && pick.value) || "";
    if (!stepId) return toast("请先选择要交给的工作台步骤", "bad");
    if (!window.confirm("把这一版作为该步骤的执行要求交给工作台吗？只写要求清单，不改任何已生成的成果文件。")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/candidates/${encodeURIComponent(cid)}/apply`, {
        method: "POST", body: { step_id: stepId },
      });
      applyBoard(data);
      renderCollab();
      toast("已交给工作台：只写该步执行要求，不改任何成果文件", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-bd-drop]").forEach((b) => b.addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/candidates/${encodeURIComponent(b.dataset.bdDrop)}/drop`, { method: "POST", body: {} });
      applyBoard(data);
      renderCollab();
      toast("已丢弃这版候选（可随时删除）", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  $$("[data-bd-cmp]").forEach((b) => b.addEventListener("click", () => {
    openCompare([b.dataset.bdCmp, b.dataset.bdCmp2]);
  }));
  // 版本谱系：打开谱系面板、定位某个版本、在某个版本上继续分支
  $$("[data-bd-lineage]").forEach((b) => b.addEventListener("click", () => openLineage(b.dataset.bdLineage)));
  $$("[data-bd-branch]").forEach((b) => b.addEventListener("click", () => branchCandidate(b.dataset.bdBranch)));
  $$("[data-bd-locate]").forEach((b) => b.addEventListener("click", () => focusCard(b.dataset.bdLocate)));
}

export { bindCollab };
