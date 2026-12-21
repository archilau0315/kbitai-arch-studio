// 界面中英双语引擎：以中文原文为键，中文模式原样输出，英文模式查词典替换。
// 用法：模板渲染时用 tx(`...html...`)，纯文本用 t("中文")。新增文案时把中英文成对加进 i18n_dict_*.js。

import shell from "./i18n_dict_shell.js";
import workbench from "./i18n_dict_workbench.js";
import board from "./i18n_dict_board.js";
import team from "./i18n_dict_team.js";
import kb from "./i18n_dict_kb.js";
import ux from "./i18n_dict_ux.js";

const STORE_KEY = "kbitai.lang";
const LANG = (localStorage.getItem(STORE_KEY) || "zh") === "en" ? "en" : "zh";

const EXACT = Object.assign({}, shell.exact, workbench.exact, board.exact, team.exact, kb.exact, ux.exact);
const PATTERNS = [].concat(
  shell.patterns || [], workbench.patterns || [], board.patterns || [], team.patterns || [], kb.patterns || [],
  ux.patterns || [],
);

// 纯文本翻译：先查整句，再查动态句式，最后原样返回（未收录的中文保持中文，不会变成空白）。
// vars 用于把 {name} 占位替换成实际值，方便拼长句。
function t(text, vars) {
  if (text == null) return text;
  let out = String(text);
  if (LANG === "en") {
    const s = out;
    if (EXACT[s]) out = EXACT[s];
    else {
      const core = s.trim();
      if (core !== s && EXACT[core]) out = s.replace(core, EXACT[core]);
      else {
        for (let i = 0; i < PATTERNS.length; i += 1) {
          const [re, en] = PATTERNS[i];
          if (re.test(core)) {
            out = s.replace(core, typeof en === "function" ? (...a) => en(...a) : en);
            break;
          }
        }
      }
    }
  }
  if (vars) out = out.replace(/\{(\w+)\}/g, (m, k) => (vars[k] == null ? m : vars[k]));
  return out;
}

const ATTRS = ["placeholder", "title", "alt", "value"];

// 就地翻译一段 DOM：文本节点 + 常见提示属性，不重建元素，事件不受影响。
function translateTree(root) {
  if (!root) return root;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((node) => {
    const raw = node.nodeValue;
    if (!raw || !/[\u4e00-\u9fa5]/.test(raw)) return;
    const m = raw.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const next = t(m[2]);
    if (next !== m[2]) node.nodeValue = m[1] + next + m[3];
  });
  const els = root.querySelectorAll ? root.querySelectorAll(ATTRS.map((a) => `[${a}]`).join(",")) : [];
  els.forEach((el) => {
    ATTRS.forEach((a) => {
      const v = el.getAttribute(a);
      if (!v || !/[\u4e00-\u9fa5]/.test(v)) return;
      const next = t(v);
      if (next !== v) el.setAttribute(a, next);
    });
  });
  return root;
}

// 模板字符串翻译：英文模式先解析成 DOM 再逐节点翻译，最后还原为 HTML。
function tx(html) {
  if (LANG === "zh" || html == null) return html;
  const box = document.createElement("template");
  box.innerHTML = String(html);
  translateTree(box.content);
  return box.innerHTML;
}

function getLang() {
  return LANG;
}

function setLang(lang) {
  localStorage.setItem(STORE_KEY, lang === "en" ? "en" : "zh");
  location.reload();
}

// 外壳（品牌、导航、原则卡、徽标）与语言切换按钮；入口初始化时调用一次。
function applyShell() {
  if (LANG === "en") {
    document.documentElement.lang = "en";
    document.title = t("KbitAI Studio · AI 辅助设计工作室");
    translateTree(document.body);
  }
  const btn = document.getElementById("btn-lang");
  if (btn) {
    btn.textContent = LANG === "en" ? "中文" : "EN";
    btn.title = LANG === "en" ? "切换到中文界面" : "Switch to English UI";
    btn.addEventListener("click", () => setLang(LANG === "en" ? "zh" : "en"));
  }
}

// 让浏览器原生确认框也走词典（各页面直接写 window.confirm("中文…")）。
const nativeConfirm = window.confirm.bind(window);
window.confirm = (msg) => nativeConfirm(t(msg));

export { LANG, applyShell, getLang, setLang, t, translateTree, tx };
