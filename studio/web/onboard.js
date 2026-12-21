// 新手引导：首屏 3 步轻量气泡，可随时跳过并记住选择；只做提示，不拦任何操作。

import { $, S } from "./core.js";
import { t } from "./i18n.js";

const KEY = "kbitai.onboard.v1";

const STEPS = [
  {
    sel: ".next-bar",
    title: "第一步：看顶部这条“下一步”",
    text: "它永远告诉您现在该做什么，点右边的按钮就行；流程、步骤名都不用记。",
  },
  {
    sel: "#board-stage",
    title: "第二步：有想法就在画布上写一条",
    text: "中间这块无限画布用来铺图纸、写意见；写完点“添加意见卡并请 AI 回应”，回复都标“AI 建议（待确认）”，改、删、确认都由您。",
  },
  {
    sel: "#btn-inbox",
    title: "AI 的回复都汇总在铃铛里",
    text: "点铃铛能看到所有等您确认的事，点一条直接跳到对应位置，不用自己找。",
  },
];

let index = 0;

// 引导打开时切换语言：就地重译文案，不重新开始。
window.addEventListener("kbitai:lang", () => { if ($("#onboard")) paint(); });

function done() {
  try { localStorage.setItem(KEY, "done"); } catch (e) { /* 隐私模式下忽略 */ }
  const box = $("#onboard");
  if (box) box.remove();
  document.removeEventListener("keydown", onKey);
}

function onKey(e) {
  if (e.key === "Escape") done();
  if (e.key === "Enter") next();
}

function next() {
  index += 1;
  if (index >= STEPS.length) return done();
  paint();
}

// 把高亮圈和卡片放到目标元素旁边；目标不存在时退化为居中卡片。
function place(ring, card, target) {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const rect = target ? target.getBoundingClientRect() : null;
  if (!rect || !rect.width) {
    ring.style.display = "none";
    card.style.left = Math.max(16, (vw - 340) / 2) + "px";
    card.style.top = Math.max(16, (vh - 200) / 2) + "px";
    return;
  }
  ring.style.display = "block";
  ring.style.left = rect.left - 6 + "px";
  ring.style.top = rect.top - 6 + "px";
  ring.style.width = rect.width + 12 + "px";
  ring.style.height = rect.height + 12 + "px";
  const cw = 340;
  const left = Math.min(Math.max(12, rect.left), Math.max(12, vw - cw - 12));
  let top = rect.bottom + 14;
  if (top + 190 > vh) top = Math.max(12, rect.top - 200);
  card.style.left = left + "px";
  card.style.top = top + "px";
}

function paint() {
  const step = STEPS[index];
  const target = $(step.sel);
  let box = $("#onboard");
  if (!box) {
    box = document.createElement("div");
    box.id = "onboard";
    box.className = "onboard";
    box.innerHTML = `<div class="onboard-ring" id="onboard-ring"></div>
      <div class="onboard-card" id="onboard-card">
        <div class="onboard-hint" id="onboard-hint"></div>
        <b id="onboard-title"></b>
        <p id="onboard-text"></p>
        <div class="onboard-actions">
          <button class="btn ghost" id="onboard-skip"></button>
          <button class="btn primary" id="onboard-next"></button>
        </div>
      </div>`;
    document.body.appendChild(box);
    $("#onboard-skip").addEventListener("click", done);
    $("#onboard-next").addEventListener("click", next);
    document.addEventListener("keydown", onKey);
  }
  $("#onboard-hint").textContent = t("第 {n} / {total} 步", { n: index + 1, total: STEPS.length });
  $("#onboard-title").textContent = t(step.title);
  $("#onboard-text").textContent = t(step.text);
  $("#onboard-skip").textContent = t("跳过引导");
  $("#onboard-next").textContent = index === STEPS.length - 1 ? t("知道了") : t("下一步");
  place($("#onboard-ring"), $("#onboard-card"), target);
  if (target && target.scrollIntoView) target.scrollIntoView({ block: "nearest" });
}

// 只在工作台首屏、且用户没看过时弹一次；窗口尺寸变化时重新定位。
function maybeStartOnboard() {
  if (S.page !== "workbench") return;
  let seen = "done";
  try { seen = localStorage.getItem(KEY) || ""; } catch (e) { seen = "done"; }
  if (seen === "done") return;
  index = 0;
  paint();
  window.addEventListener("resize", () => {
    if ($("#onboard")) place($("#onboard-ring"), $("#onboard-card"), $(STEPS[index].sel));
  });
}

function resetOnboard() {
  try { localStorage.removeItem(KEY); } catch (e) { /* 忽略 */ }
  index = 0;
  paint();
}

export { maybeStartOnboard, resetOnboard };
