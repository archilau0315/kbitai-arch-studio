// AI 生图（试用）：填提示词出图，存进项目，标“AI 建议（待确认）”。

import { $, S, api, esc, toast } from "./core.js";
import { renderWorkspace } from "./workspace.js";

const SIZE_LABEL = [
  ["1024x1024", "方形 1024×1024"],
  ["1536x1024", "横版 1536×1024"],
  ["1024x1536", "竖版 1024×1536"],
  ["1344x768", "宽屏 1344×768"],
];

async function loadAigen() {
  if (!S.currentId) { S.aiimgs = []; return; }
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/ai-images`);
    S.aiimgs = data.items || [];
  } catch (e) { S.aiimgs = []; }
}

function renderAigenCard() {
  const items = S.aiimgs || [];
  const hasImageModel = (S.models || []).some((m) => m.kind === "image" && m.enabled !== false);
  const listHtml = items.length ? items.map((it) => `
    <div class="kb-draft" data-ai-img="${esc(it.id)}" style="${it.status === "confirmed" ? "border-color:#c5dfc8;background:#f8fcf8" : ""}">
      <div class="btn-row" style="gap:10px;align-items:flex-start">
        <a href="${esc(it.image_url)}" target="_blank" rel="noopener">
          <img src="${esc(it.image_url)}" alt="AI 生图" style="width:150px;height:110px;object-fit:cover;border-radius:8px;border:1px solid var(--line)" />
        </a>
        <div style="flex:1;min-width:0">
          <div class="btn-row" style="gap:6px">
            <span class="chip ${it.status === "confirmed" ? "green" : "amber"}">${esc(it.label || "AI 建议（待确认）")}</span>
            <span class="hint">${esc(it.size || "")}${it.model_name ? " · " + esc(it.model_name) : ""}</span>
          </div>
          <div class="hint" style="margin-top:6px;white-space:pre-wrap">${esc(it.prompt || "")}</div>
          <div class="btn-row" style="margin-top:8px">
            <a class="btn" href="${esc(it.image_url)}" target="_blank" rel="noopener" style="text-decoration:none">看大图 ↗</a>
            ${it.status === "confirmed"
              ? `<span class="chip green">已确认（用户）</span>`
              : `<button class="btn primary" data-ai-ok="${esc(it.id)}">确认采用这张图</button>`}
            <button class="btn" data-ai-del="${esc(it.id)}">删除</button>
          </div>
        </div>
      </div>
    </div>`).join("") : `<div class="hint">还没有 AI 生成的图片。写好提示词点“生成图片”即可，结果只作为参考建议。</div>`;
  return `<div class="card" id="aigen-card" style="margin-top:14px">
    <div class="card-head">
      <div>
        <h3 class="card-title">AI 生图（试用）</h3>
        <p class="card-desc">用“生成图片”模型按提示词出图，图片存到项目内并标“AI 建议（待确认）”；确认后变“已确认（用户）”，不会自动替换正式成果图纸。</p>
      </div>
    </div>
    <div class="kb-form">
      <label>画幅<select class="select" id="ai-size">${SIZE_LABEL.map(([v, t]) => `<option value="${v}">${t}</option>`).join("")}</select></label>
      <label>补充说明（可选）<input class="input" id="ai-note" maxlength="300" placeholder="例如：黄昏、水院倒影、白墙灰瓦" /></label>
      <label class="wide">提示词<textarea class="textarea" id="ai-prompt" style="min-height:64px" placeholder="例如：江南院落式文化中心，白墙灰瓦，中央水院与月洞门，黄昏暖光，建筑效果图"></textarea></label>
    </div>
    <div class="btn-row" style="margin-top:8px">
      <button class="btn primary" id="btn-ai-gen" ${S.aiBusy || !hasImageModel ? "disabled" : ""}>${S.aiBusy ? "生成中…" : "生成图片"}</button>
      <span class="hint">${hasImageModel ? "需要已配置“生成图片”模型；出图通常十几秒。" : "尚未配置“生成图片”模型，请先到“模型设置”添加。"}</span>
    </div>
    <div style="margin-top:10px;display:flex;flex-direction:column;gap:11px">${listHtml}</div>
  </div>`;
}

function bindAigen() {
  const btn = $("#btn-ai-gen");
  if (btn) btn.addEventListener("click", async () => {
    const prompt = (($("#ai-prompt") || {}).value || "").trim();
    const note = (($("#ai-note") || {}).value || "").trim();
    const size = (($("#ai-size") || {}).value || "1024x1024");
    if (!prompt) return toast("请先写清楚要画什么（提示词）", "bad");
    S.aiBusy = true;
    renderWorkspace();
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/ai-images`, {
        method: "POST", body: { prompt, note, size },
      });
      S.aiimgs = data.items || [];
      S.aiBusy = false;
      renderWorkspace();
      toast("已生成图片（AI 建议，待您确认）", "ok");
    } catch (e) {
      S.aiBusy = false;
      renderWorkspace();
      toast(e.message, "bad");
    }
  });
  document.querySelectorAll("[data-ai-ok]").forEach((b) => b.addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/ai-images/${encodeURIComponent(b.dataset.aiOk)}/confirm`, { method: "POST", body: {} });
      S.aiimgs = data.items || [];
      renderWorkspace();
      toast("已确认采用这张图", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
  document.querySelectorAll("[data-ai-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!window.confirm("确认删除这张 AI 生成的图片吗？")) return;
    try {
      const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/ai-images/${encodeURIComponent(b.dataset.aiDel)}`, { method: "DELETE" });
      S.aiimgs = data.items || [];
      renderWorkspace();
      toast("图片已删除", "ok");
    } catch (e) { toast(e.message, "bad"); }
  }));
}

export { bindAigen, loadAigen, renderAigenCard };
