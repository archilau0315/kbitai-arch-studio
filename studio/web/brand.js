// 侧栏 Logo 自定义：点击上传图片（浏览器内缩到 128px），右键恢复默认。
// 图片存在本机 settings/brand，换浏览器也还在；未上传时保持默认“K”。
import { $, api, toast } from "./core.js";
import { t } from "./i18n.js";

const SIZE = 128;
let picker = null;
let logoUrl = "";
let loaded = false;

function applyLogo() {
  const mark = $(".brand-mark");
  if (!mark) return;
  mark.classList.toggle("has-logo", !!logoUrl);
  let img = mark.querySelector("img");
  if (!logoUrl) {
    if (img) img.remove();
    return;
  }
  if (!img) {
    img = document.createElement("img");
    mark.appendChild(img);
  }
  img.src = logoUrl;
  img.alt = t("自定义 Logo");
}

function ensurePicker() {
  if (picker) return picker;
  picker = document.createElement("input");
  picker.type = "file";
  picker.accept = "image/*";
  picker.hidden = true;
  picker.addEventListener("change", () => {
    const file = picker.files && picker.files[0];
    picker.value = "";
    if (file) upload(file);
  });
  document.body.appendChild(picker);
  return picker;
}

// 缩到最长边 128px 的 PNG，一张 Logo 通常只有几 KB，避免大图撑爆本地存储。
function shrink(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const scale = Math.min(1, SIZE / Math.max(img.width, img.height));
      const width = Math.max(1, Math.round(img.width * scale));
      const height = Math.max(1, Math.round(img.height * scale));
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      canvas.getContext("2d").drawImage(img, 0, 0, width, height);
      resolve(canvas.toDataURL("image/png"));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("图片无法读取"));
    };
    img.src = url;
  });
}

async function upload(file) {
  if (!/^image\//.test(file.type || "")) {
    toast("请选择图片文件");
    return;
  }
  try {
    const data = await shrink(file);
    const out = await api("/api/brand/logo", { method: "POST", body: { data } });
    logoUrl = out.logo_url || "";
    applyLogo();
    toast("已更换 Logo");
  } catch (err) {
    toast("Logo 保存失败：" + (err.message || ""));
  }
}

async function reset() {
  try {
    await api("/api/brand/logo", { method: "DELETE" });
    logoUrl = "";
    applyLogo();
    toast("已恢复默认 Logo");
  } catch (err) {
    toast("Logo 保存失败：" + (err.message || ""));
  }
}

async function load() {
  try {
    const out = await api("/api/brand");
    logoUrl = out.logo_url || "";
    applyLogo();
  } catch (err) {
    logoUrl = ""; // 服务未就绪时保持默认标记，不打断启动
  }
}

export function mountBrand() {
  const mark = $(".brand-mark");
  if (!mark) return;
  const input = ensurePicker();
  mark.setAttribute("role", "button");
  mark.setAttribute("tabindex", "0");
  mark.setAttribute("title", t("点击更换 Logo，右键恢复默认"));
  mark.setAttribute("aria-label", t("更换 Logo"));
  mark.onclick = () => input.click();
  mark.oncontextmenu = (event) => {
    event.preventDefault();
    if (logoUrl) reset();
  };
  mark.onkeydown = (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      input.click();
    }
  };
  applyLogo();
  if (!loaded) {
    loaded = true;
    load();
  }
}
