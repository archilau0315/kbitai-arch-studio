// 入口：装配各界面模块并启动。index.html 以 ES 模块方式加载本文件。
import { bindBoardPointer } from "./board.js";
import { PAGE_META, S } from "./core.js";
import { applyShell } from "./i18n.js";
import { bindNav, showPage } from "./nav.js";

async function init() {
  applyShell();
  bindNav();
  bindBoardPointer();
  const page = location.hash.replace(/^#\/?/, "");
  S.page = PAGE_META[page] ? page : "workbench";
  await showPage(S.page);
}

document.addEventListener("DOMContentLoaded", init);
