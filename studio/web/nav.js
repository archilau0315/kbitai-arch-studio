// 左侧导航与页面切换。

import { $$, PAGE_META, S, setTitle } from "./core.js";
import { loadChat, loadIntents, loadMinutes, loadModels, loadProjects, loadRoles, loadSkills, runDoctor, selectProject } from "./data.js";
import { renderWorkbench } from "./workbench.js";
import { renderModels } from "./models.js";
import { renderTeam } from "./team.js";
import { loadKb, renderKb } from "./kb.js";
import { loadSkillFactory, renderSkills } from "./skills.js";
import { loadPlugins, renderDoctor, renderPlugins } from "./plugins.js";
import { loadBoard, loadBoardAssets, loadBoardPlugins, loadBoardProject, renderCollab } from "./board.js";
import { bindInbox, closeInbox, loadInbox, setInboxGoto } from "./inbox.js";

// ---------- 导航 ----------
function bindNav() {
  $$(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const page = btn.dataset.page;
      if (location.hash === "#" + page) showPage(page);
      else location.hash = "#" + page;
    });
  });
  window.addEventListener("hashchange", () => {
    const page = location.hash.replace(/^#\/?/, "");
    showPage(page);
  });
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
    if (item.kind === "opinion") {
      if (item.pid) S.currentId = item.pid;
      location.hash = "#collab";
      await showPage("collab");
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
  S.page = PAGE_META[page] ? page : "workbench";
  setTitle();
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
    if (!S.currentId && S.projects.length) S.currentId = S.projects[0].id;
    await loadBoard();
    await loadBoardAssets();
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
    renderDoctor();
    runDoctor();
  }
}

export { bindNav, showPage };
