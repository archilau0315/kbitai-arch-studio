// 公共底座：全局状态 S、页面文案、状态标签样式与接口/提示/标题工具。

import { t } from "./i18n.js";

const S = {
  page: "collab",
  projects: [],
  currentId: null,
  project: null,
  task: null,
  showNew: false,
  wbTab: "todo",
  toolOpen: false,
  inbox: { confirms: [], opinions: [], drafts: {}, total: 0 },
  inboxOpen: false,
  models: [],
  modelTest: {},
  modelBusy: {},
  skills: [],
  roles: [],
  chatMessages: [],
  chatRoleId: "auto",
  askBusy: false,
  askDraft: "",
  askRoute: null,
  askIntent: "",
  askClarify: null,
  minutes: { draft: null, confirmed: [] },
  minutesBusy: false,
  visionBusy: false,
  intents: [],
  kb: null,
  kbQuery: "",
  kbCategory: "",
  kbFolder: "",
  kbPick: {},
  kbBatchBusy: false,
  kbAuto: [],
  kbEditing: null,
  kbExtractBusy: false,
  kbUrlBusy: false,
  kbImportMsg: "",
  sf: { drafts: [], custom: [] },
  sfBusy: false,
  refcards: [],
  refBusy: false,
  tpl: { drafts: [], confirmed: [], presets: [], archetypes: [], header_styles: [], densities: [] },
  tplEdit: {},
  tplAssets: [],
  tplApps: [],
  tplBusy: false,
  boardPlugins: [],
  boardPluginPanel: false,
  boardPluginBusy: "",
  plugins: [],
  pluginsBusy: false,
  pluginRun: null,
  pluginRunning: "",
  pluginProjectId: "",
  board: [],
  boardZones: [],
  boardProject: null,
  boardFlow: null,
  boardFlowOpen: true,
  boardLinks: null,
  boardSel: "",
  boardCtx: "",
  boardDragMoved: 0,
  boardCmp: null,
  boardMerge: null,
  boardLine: null,
  boardAssetsOpen: false,
  boardAssetKind: "knowledge",
  boardAssetData: null,
  boardPick: [],
  boardSelect: false,
  boardMini: false,
  boardMiniMap: null,
  boardRef: null,
  boardRefOpen: false,
  boardCompose: null,
  boardComposeBusy: false,
  boardRegion: null,
  boardArrows: [],
  boardArrowFrom: "",
  boardTools: false,
  boardPro: false,
  boardMore: {},
  boardLayoutBusy: false,
  stepNotes: {},
  stepRuns: {},
  stepStale: {},
  boardAsk: {},
  boardReceipt: {},
  boardHistory: null,
  boardHistoryOpen: false,
  boardEditing: {},
  boardView: { tx: 40, ty: 40, z: 1 },
  boardDrag: null,
  boardAssets: [],
  boardPicker: false,
  boardImgBusy: false,
  boardTemplateBusy: "",
  boardSkillBusy: "",
  wbPendingOverride: "",
  boardOutputs: [],
  boardHistOpen: {},
  boardOutputHist: {},
  boardRefEdit: {},
  boardRefBusy: false,
  boardRefUpload: false,
  boardTplUpload: false,
  boardRefProgress: null,
  boardTplProgress: null,
  doctor: null,
  doctorLoading: false,
  backups: [],
  backupBusy: false,
  pollTimer: null,
};

const PAGE_META = {
  workbench: ["流程与成果", "管理项目步骤、确认节点、执行日志与交付成果。"],
  team: ["专业团队", "查看专业对话、讨论纪要与已确认约束。"],
  collab: ["项目画布", "一个项目，一张画布；直接输入问题或修改要求，自动匹配专业与动作。"],
  models: ["模型设置", "用您自己的模型账号；密钥只在本机加密保存。"],
  kb: ["知识库", "随时增删改查设计知识；导入资料由 AI 整理为建议卡片，您确认后才入库。"],
  skills: ["技能清单", "把大流程拆成 9 个小步骤，可单独执行、单独确认。"],
  plugins: ["插件", "不改主程序也能扩展：把插件文件夹放进工作区 plugins 目录即可出现，可随时启用、停用或试运行。"],
  doctor: ["环境自检", "检查绘图、浏览器、视频与加密环境是否就绪。"],
};

// 导航第二层：低频设置类页面收进“更多”，减少首屏入口。
const MORE_PAGES = ["models", "skills", "plugins", "doctor"];

const TASK_STATUS = {
  queued: ["排队中", "gray"],
  running: ["AI 正在执行", "blue"],
  awaiting_confirmation: ["等待您确认", "amber"],
  done: ["全部完成 · 待确认成果", "green"],
  failed: ["执行失败", "red"],
  rejected: ["已被您否决", "red"],
  cancelled: ["已停止", "gray"],
};

const STEP_LABEL_CLASS = {
  pending: "lb-pending", awaiting: "lb-awaiting", done: "lb-done", running: "lb-running",
  confirmed: "lb-confirmed", not_started: "lb-not_started", rejected: "lb-rejected",
  failed: "lb-failed", cancelled: "lb-cancelled",
};

const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function formatChat(value) {
  // 先转义再处理加粗与行内代码，避免任何 HTML 注入
  return esc(value)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

async function api(path, options) {
  const opt = Object.assign({ headers: {} }, options || {});
  if (opt.body && !(opt.body instanceof FormData)) {
    opt.headers["Content-Type"] = "application/json";
    if (typeof opt.body !== "string") opt.body = JSON.stringify(opt.body);
  }
  const resp = await fetch(path, opt);
  let data = null;
  try { data = await resp.json(); } catch (e) { data = { ok: false, error: "返回内容无法解析" }; }
  if (!resp.ok || data.ok === false) {
    throw new Error((data && data.error) || ("请求失败：" + resp.status));
  }
  return data;
}

function toast(msg, type) {
  const box = $("#toasts");
  const el = document.createElement("div");
  el.className = "toast" + (type ? " " + type : "");
  el.textContent = t(msg);
  box.appendChild(el);
  setTimeout(() => { el.remove(); }, 3600);
}

function setTitle() {
  const meta = PAGE_META[S.page] || PAGE_META.collab;
  $("#page-title").textContent = t(meta[0]);
  $("#page-subtitle").textContent = t(meta[1]);
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === S.page));
  const inMore = MORE_PAGES.indexOf(S.page) >= 0;
  const moreBtn = $("#nav-more");
  const sub = $("#nav-sub");
  if (moreBtn) moreBtn.classList.toggle("active", inMore);
  // 停在二级页面时自动展开，避免“当前在哪”不可见
  if (sub && inMore) setMoreOpen(true);
}

function setMoreOpen(open) {
  const moreBtn = $("#nav-more");
  const sub = $("#nav-sub");
  if (!moreBtn || !sub) return;
  sub.classList.toggle("open", !!open);
  moreBtn.classList.toggle("open", !!open);
  moreBtn.setAttribute("aria-expanded", open ? "true" : "false");
}

export { $, $$, MORE_PAGES, PAGE_META, S, STEP_LABEL_CLASS, TASK_STATUS, api, esc, formatChat, setMoreOpen, setTitle, toast };
