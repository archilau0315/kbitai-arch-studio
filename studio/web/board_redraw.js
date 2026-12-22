// 圈选区域直接局部重绘：只重出圈住的那一块，拼回原图副本，原图不动。

import { S, api, toast } from "./core.js";
import { applyBoard } from "./board.js";

let busy = false;

// 用“要怎么改”的文字 + 区域发起重绘；没模型时后端只标出范围
async function redrawRegion(cardId, region, prompt, render) {
  const text = String(prompt || "").trim();
  if (!text) {
    toast("请先写清楚这一块要怎么改，再重绘", "bad");
    return;
  }
  if (!S.currentId || !cardId || !region || busy) return;
  busy = true;
  S.boardComposeBusy = true;
  render();
  try {
    const data = await api(`/api/projects/${encodeURIComponent(S.currentId)}/board/cards/${encodeURIComponent(cardId)}/redraw`, {
      method: "POST", body: { region, prompt: text },
    });
    busy = false;
    S.boardComposeBusy = false;
    S.boardCompose = null;
    applyBoard(data);
    render();
    const ai = (data.redraw || {}).source === "ai";
    toast(ai ? "已在原图下方生成重绘卡，原图未改动" : "还没配生成图片模型，已在原图下方标出要重绘的范围", "ok");
  } catch (e) {
    busy = false;
    S.boardComposeBusy = false;
    render();
    toast(e.message, "bad");
  }
}

export { redrawRegion };
