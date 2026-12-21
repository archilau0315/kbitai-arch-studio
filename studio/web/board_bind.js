// 协作画布的指针与表单交互。

import { $, $$, S, api, toast } from "./core.js";
import { applyBoard, applyBoardView, askBoardCard, loadBoard, loadBoardAssets, loadBoardPlugins, loadBoardProject, renderCollab } from "./board.js";

function bindCollab() {
  const stage = $("#board-stage");
  const toolsBtn = $("#btn-bd-tools");
  if (toolsBtn) toolsBtn.addEventListener("click", () => { S.boardTools = !S.boardTools; renderCollab(); });
  const toolsClose = $("#btn-bd-tools-close");
  if (toolsClose) toolsClose.addEventListener("click", () => { S.boardTools = false; renderCollab(); });
  const proBtn = $("#btn-bd-pro");
  if (proBtn) proBtn.addEventListener("click", () => { S.boardPro = !S.boardPro; S.boardMore = {}; renderCollab(); });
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
  const projSel = $("#bd-project");
  if (projSel) projSel.addEventListener("change", async () => {
    S.currentId = projSel.value;
    S.boardEditing = {};
    S.boardMore = {};
    S.boardPicker = false;
    S.boardRef = null;
    await loadBoard();
    await loadBoardAssets();
    await loadBoardProject();
    renderCollab();
  });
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
  $$("[data-bd-plugin]").forEach((btn) => btn.addEventListener("click", async () => {
    const pluginId = btn.dataset.bdPlugin;
    if (S.boardPluginBusy || !S.currentId) return;
    S.boardPluginBusy = pluginId;
    renderCollab();
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/plugins/${encodeURIComponent(pluginId)}/run`, { method: "POST", body: {} });
      applyBoard(data);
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
    S.boardDraft = `关于《${card.title || "这张图"}》：`;
    S.boardRef = { rel: card.source_rel || "", title: card.title || "这张图" };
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
    const ref = S.boardRef || {};
    S.boardBusy = true;
    renderCollab();
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards`, {
        method: "POST", body: { text, role_id: roleId, x, y, ref_rel: ref.rel || "", ref_title: ref.title || "" },
      });
      applyBoard(data);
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
    if (!window.confirm("确认删除这张卡片吗？删除意见卡会同时删除它的 AI 回应。")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cid)}`, { method: "DELETE" });
      applyBoard(data);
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

export { bindCollab };
