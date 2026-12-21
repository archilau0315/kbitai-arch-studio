// AI 员工视图：团队分工、对话与会议纪要。

import { $, $$, S, api, esc, formatChat, toast } from "./core.js";
import { loadChat, loadIntents, loadMinutes, renderIntents } from "./data.js";
import { tx } from "./i18n.js";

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
    view.innerHTML = tx(`<div class="card"><div class="empty">还没有项目。请先到“工作台”新建项目（可载入示例任务书），再和 AI 员工讨论。</div></div>`);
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
  view.innerHTML = tx(`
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
    </div>`);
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

export { bindTeam, renderMinutes, renderTeam, sendChat };
