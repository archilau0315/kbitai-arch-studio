// 画布分区背景层：按方案分区画虚框（只做视觉分区，不参与卡片坐标）。

import { $, S, esc } from "./core.js";
import { t, tx } from "./i18n.js";

function toneOf(key) {
  if (key === "A") return "a";
  if (key === "B") return "b";
  if (key === "C") return "c";
  return "misc";
}

function renderZones() {
  const box = $("#board-zones");
  if (!box) return;
  box.innerHTML = tx((S.boardZones || []).map((z) => `<div class="bzone ${toneOf(z.key)}" style="left:${Number(z.x) || 0}px;top:${Number(z.y) || 0}px;width:${Number(z.w) || 0}px;height:${Number(z.h) || 0}px"><span class="bzone-head">${esc(t(z.title))} · ${Number(z.count) || 0} 张</span></div>`).join(""));
}

export { renderZones };
