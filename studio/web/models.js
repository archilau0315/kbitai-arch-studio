// 模型设置视图：账号保存、连接测试与默认模型。

import { $, $$, S, api, esc, toast } from "./core.js";
import { loadModels } from "./data.js";
import { tx } from "./i18n.js";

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
  view.innerHTML = tx(`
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
    </div>`);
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

export { bindModelEvents, renderModels };
