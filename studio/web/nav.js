// 左侧导航与页面切换。

import { $, $$, PAGE_META, S, setMoreOpen, setTitle } from "./core.js";
import { loadChat, loadIntents, loadMinutes, loadModels, loadProjects, loadRoles, loadSkills, runDoctor, selectProject } from "./data.js";
import { renderWorkbench } from "./workbench.js";
import { renderModels } from "./models.js";
import { renderTeam } from "./team.js";
import { loadKb, renderKb } from "./kb.js";
import { loadSkillFactory, renderSkills } from "./skills.js";
import { loadBackups, loadPlugins, renderDoctor, renderPlugins } from "./plugins.js";
import { loadBoard, loadBoardAssets, loadBoardOutputs, loadBoardPlugins, loadBoardProject, renderCollab } from "./board.js";
import { bindInbox, closeInbox, loadInbox, setInboxGoto } from "./inbox.js";
import { focusCard } from "./board_flow.js";
import { mountBrand } from "./brand.js";
import { setLangRerender, t } from "./i18n.js";

let winBound = false;
const NAV_KEY = "kbitai.nav";

// ---------- 侧栏收起 / 展开 ----------
// 状态挂在 <html> 上：切语言重建外壳时不会被清掉，CSS 也无需重新计算。
function navCollapsed() {
  return document.documentElement.classList.contains("nav-collapsed");
}

function syncNavToggle() {
  const btn = $("#nav-toggle");
  if (!btn) return;
  const collapsed = navCollapsed();
  const label = t(collapsed ? "展开导航" : "收起导航");
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
  const ico = btn.querySelector(".nav-toggle-ico");
  if (ico) ico.textContent = collapsed ? "»" : "«";
}

function setNavCollapsed(collapsed) {
  document.documentElement.classList.toggle("nav-collapsed", !!collapsed);
  try { localStorage.setItem(NAV_KEY, collapsed ? "collapsed" : "open"); } catch (e) { /* 隐私模式忽略 */ }
  syncNavToggle();
}

// ---------- 导航 ----------
function bindNav() {
  $$(".nav-item[data-page]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const page = btn.dataset.page;
      if (location.hash === "#" + page) showPage(page);
      else location.hash = "#" + page;
    });
  });
  const moreBtn = $("#nav-more");
  if (moreBtn) moreBtn.addEventListener("click", () => {
    const sub = $("#nav-sub");
    setMoreOpen(!(sub && sub.classList.contains("open")));
  });
  const toggle = $("#nav-toggle");
  if (toggle) toggle.addEventListener("click", () => setNavCollapsed(!navCollapsed()));
  syncNavToggle();
  mountBrand();
  if (!winBound) {
    winBound = true;
    window.addEventListener("hashchange", () => {
      const page = location.hash.replace(/^#\/?/, "");
      showPage(page);
    });
  }
  bindInbox();
  setInboxGoto(async (item) => {
    closeInbox();
    if (item.kind === "confirm") {
      if (S.page !== "workbench") location.hash = "#workbench";
      await selectProject(item.pid);
      await showPage("workbench");
      const el = document.querySelector(`[data-step="${item.stepId}"]`);
      if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
      const ta = document.querySelector("#confirm-comment");
      if (ta) ta.focus();
      return;
    }
    if (item.kind === "opinion" || item.kind === "reply") {
      // 画布条目点开就落到那张卡片上：先切项目，再重绘画布，最后把视图挪过去闪一下
      S.page = "collab";
      if (location.hash !== "#collab") location.hash = "#collab";
      await selectProject(item.pid);
      if (item.card) setTimeout(() => focusCard(item.card), 80);
      return;
    }
    if (item.kind === "final") {
      S.wbTab = "todo";
      S.page = "workbench";
      if (location.hash !== "#workbench") location.hash = "#workbench";
      await selectProject(item.pid);
      const b = document.querySelector("#btn-final-confirm");
      if (b) b.scrollIntoView({ block: "center", behavior: "smooth" });
      return;
    }
    if (item.kind === "template") {
      S.wbTab = "output";
      S.toolOpen = true;
      location.hash = "#workbench";
      await showPage("workbench");
      return;
    }
    const page = item.kind === "kb" ? "kb" : "skills";
    location.hash = "#" + page;
    await showPage(page);
  });
}

async function showPage(page) {
  S.page = PAGE_META[page] ? page : "collab";
  setTitle();
  // 画布页不留 1260px 上限：收起侧栏后回收的空间全部给画布
  const view = $("#view");
  if (view) view.classList.toggle("wide", S.page === "collab");
  loadInbox();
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
    if (!S.currentId && S.projects.length) {
      await selectProject(S.projects[0].id);
      return;
    }
    await loadBoard();
    await loadBoardAssets();
    await loadBoardOutputs();
    await loadBoardPlugins();
    await loadBoardProject();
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
    await loadBackups();
    renderDoctor();
    runDoctor();
  }
  // 让全局底部命令条跟着页面切换重画（选中上下文只在画布页出现）
  window.dispatchEvent(new CustomEvent("kbitai:pagechange"));
}

// 切语言时外壳被重画：重新绑定导航与收件箱，并按新语言重绘当前页（不刷新页面）。
setLangRerender(async () => {
  bindNav();
  await showPage(S.page);
});

export { bindNav, showPage };
