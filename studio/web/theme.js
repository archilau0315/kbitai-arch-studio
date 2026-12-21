// 主题切换：浅色 → 深色 → 高对比；选择记在本机，下次打开自动恢复（只改 data-theme，不刷新页面）。

import { t } from "./i18n.js";

const KEY = "kbitai.theme";
const ORDER = ["light", "dark", "contrast"];
const LABEL = { light: "浅色", dark: "深色", contrast: "高对比" };
const ICON = { light: "◐", dark: "◑", contrast: "◼" };
const TIP = "切换主题：浅色 → 深色 → 高对比";

function currentTheme() {
  return document.documentElement.dataset.theme || "light";
}

function read() {
  try {
    const saved = localStorage.getItem(KEY);
    return ORDER.indexOf(saved) >= 0 ? saved : "light";
  } catch (e) {
    return "light"; // 隐私模式下读不到，按浅色处理
  }
}

// 顶栏按钮显示“当前主题”，点一下按顺序切到下一个。
function syncBtn() {
  const btn = document.getElementById("btn-theme");
  if (!btn) return;
  const now = currentTheme();
  const ico = btn.querySelector(".theme-ico");
  const txt = btn.querySelector(".theme-txt");
  if (ico) ico.textContent = ICON[now];
  if (txt) txt.textContent = t(LABEL[now]);
  btn.title = t(TIP);
  btn.setAttribute("aria-label", t(TIP));
}

function apply(theme) {
  const name = ORDER.indexOf(theme) >= 0 ? theme : "light";
  document.documentElement.dataset.theme = name;
  try { localStorage.setItem(KEY, name); } catch (e) { /* 隐私模式忽略 */ }
  syncBtn();
}

function cycle() {
  const idx = ORDER.indexOf(currentTheme());
  apply(ORDER[(idx + 1) % ORDER.length]);
}

// 首次进入：套用已保存主题；点击用事件委托，外壳被重画（切语言）后按钮依然有效。
function initTheme() {
  apply(read());
  document.addEventListener("click", (e) => {
    const hit = e.target instanceof Element ? e.target.closest("#btn-theme") : null;
    if (hit) cycle();
  });
  window.addEventListener("kbitai:lang", syncBtn);
}

export { apply as applyTheme, currentTheme, initTheme, syncBtn };
