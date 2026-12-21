// 左侧导航与页面切换。工作台即统一工作空间（无限画布为主视图），“协作画布”旧地址静默归位。

import { $, $$, PAGE_META, S, setMoreOpen, setTitle } from "./core.js";
import { loadChat, loadIntents, loadMinutes, loadModels, loadProjects, loadRoles, loadSkills, runDoctor, selectProject } from "./data.js";
import { renderWorkspace } from "./workspace.js";
import { renderModels } from "./models.js";
import { renderTeam } from "./team.js";
import { loadKb, renderKb } from "./kb.js";
import { loadSkillFactory, renderSkills } from "./skills.js";
import { loadBackups, loadPlugins, renderDoctor, renderPlugins } from "./plugins.js";
import { loadBoard, loadBoardAssets, loadBoardPlugins, loadBoardProject } from "./board.js";
import { bindInbox, closeInbox, loadInbox, setInboxGoto } from "./inbox.js";
import { setLangRerender } from "./i18n.js";
import { maybeStartOnboard, resetOnboard } from "./onboard.js";

let winBound = false;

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
  const btnOnboard = $("#btn-onboard");
  if (btnOnboard) btnOnboard.addEventListener("click", async () => {
    if (S.page !== "workbench") location.hash = "#workbench";
    await showPage("workbench");
    resetOnboard();
  });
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
      const el = document.querySelector(`#ws-insp [data-step="${item.stepId}"]`);
      if (el) { el.open = true; el.scrollIntoView({ block: "center", behavior: "smooth" }); }
      const ta = document.querySelector("#confirm-comment");
      if (ta) ta.focus();
      return;
    }
    if (item.kind === "opinion") {
      // 意见卡就画在统一工作空间的画布上，直接归位即可。
      if (item.pid) S.currentId = item.pid;
      location.hash = "#workbench";
      await showPage("workbench");
      return;
    }
    if (item.kind === "template") {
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
  // 旧地址 #collab 已并入工作空间：静默替换，不再单独出页。
  if (page === "collab") {
    if (location.hash !== "#workbench") history.replaceState(null, "", "#workbench");
    page = "workbench";
  }
  S.page = PAGE_META[page] ? page : "workbench";
  setTitle();
  const view = $("#view");
  if (view) view.classList.toggle("wide", S.page === "workbench");
  loadInbox();
  if (S.page === "workbench") {
    await loadProjects();
    await loadRoles();
    if (!S.currentId && S.projects.length) {
      await selectProject(S.projects[0].id);
      maybeStartOnboard();
      return;
    }
    await loadBoard();
    await loadBoardAssets();
    await loadBoardPlugins();
    await loadBoardProject();
    renderWorkspace();
    maybeStartOnboard();
  } else if (S.page === "team") {
    await loadProjects();
    await loadRoles();
    await loadModels();
    if (!S.currentId && S.projects.length) S.currentId = S.projects[0].id;
    await loadChat();
    await loadMinutes();
    await loadIntents();
    renderTeam();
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
}

// 切语言时外壳被重画：重新绑定导航与收件箱，并按新语言重绘当前页（不刷新页面）。
setLangRerender(async () => {
  bindNav();
  await showPage(S.page);
});

export { bindNav, showPage };
