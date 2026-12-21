// 技能清单与技能工厂：9 步流程、自定义技能生成。

import { $, $$, S, api, esc, toast } from "./core.js";
import { tx } from "./i18n.js";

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
  view.innerHTML = tx(`<div class="card">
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
  </div>` + tx(renderSkillFactory()));
  bindSkillFactory();
}

export { bindSkillFactory, loadSkillFactory, renderSkillFactory, renderSkills };
