const pill = document.getElementById("connPill");
const outMsg = document.getElementById("outMsg");
const urlInp = document.getElementById("serverUrl");
const variantSel = document.getElementById("variantSel");

function sendBg(payload) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(payload, (r) => resolve(r || { ok: false, error: "无响应" }));
  });
}

async function init() {
  const saved = await chrome.storage.local.get(["rcServerUrl", "rcOfflineProfile", "rcVariant"]);
  if (saved.rcServerUrl) urlInp.value = saved.rcServerUrl;
  if (saved.rcVariant) variantSel.value = saved.rcVariant;

  const ping = await sendBg({ type: "RC_PING" });
  if (ping.ok) {
    pill.textContent = "已连本机";
    pill.className = "pill ok";
  } else if (saved.rcOfflineProfile) {
    pill.textContent = "离线缓存可用";
    pill.className = "pill";
  } else {
    pill.textContent = "未连本机";
    pill.className = "pill err";
  }
}

variantSel.onchange = async () => {
  await chrome.storage.local.set({ rcVariant: variantSel.value });
  outMsg.textContent = `已切换填表赛道：${variantSel.options[variantSel.selectedIndex].text}`;
};

document.getElementById("btnSaveUrl").onclick = async () => {
  const val = (urlInp.value || "http://127.0.0.1:8765").trim().replace(/\/+$/, "");
  await chrome.storage.local.set({ rcServerUrl: val });
  outMsg.textContent = `已保存工作台地址：${val}`;
  init();
};

document.getElementById("btnSyncProf").onclick = async () => {
  const res = await sendBg({ type: "RC_GET_PROFILE", variant: variantSel.value });
  if (res.ok) {
    const av = res.profile.activeVariant || {};
    outMsg.textContent = `同步成功！档案：${(res.profile.basics || {}).name || "未命名"} · 版本：${av.name || "通用"} · 推荐PDF：${av.recommendedPdfName || ""}`;
  } else {
    outMsg.textContent = res.error || "同步失败，请确认本机 serve_editor.py 已运行";
  }
};

document.getElementById("jsonFile").onchange = (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = async () => {
    try {
      const obj = JSON.parse(reader.result);
      await chrome.storage.local.set({ rcOfflineProfile: obj });
      outMsg.textContent = `离线档案已导入：${(obj.basics || {}).name || f.name}`;
      init();
    } catch (_err) {
      outMsg.textContent = "JSON 格式无效，请从「自动投递向导 → 第 1 步」导出档案 JSON。";
    }
  };
  reader.readAsText(f);
};

document.getElementById("btnFill").onclick = async () => {
  outMsg.textContent = "正在执行增强填表…";
  const res = await sendBg({ type: "RC_INJECT_ACTIVE_TAB", action: "DO_AUTOFILL", variant: variantSel.value });
  outMsg.textContent = res.message || res.error || "已完成填充，请检查绿/橙高亮项。";
};

document.getElementById("btnOtpSms").onclick = async () => {
  outMsg.textContent = "正在拉取短信验证码…";
  const res = await sendBg({ type: "RC_INJECT_ACTIVE_TAB", action: "DO_FETCH_OTP", channel: "sms" });
  outMsg.textContent = res.message || res.error || "未获取到新短信验证码";
};

document.getElementById("btnOtpMail").onclick = async () => {
  outMsg.textContent = "正在拉取邮箱验证码…";
  const res = await sendBg({ type: "RC_INJECT_ACTIVE_TAB", action: "DO_FETCH_OTP", channel: "email" });
  outMsg.textContent = res.message || res.error || "未获取到新邮箱验证码";
};

document.getElementById("btnBossPanel").onclick = async () => {
  outMsg.textContent = "正在展开页面副驾驶面板…";
  const res = await sendBg({ type: "RC_INJECT_ACTIVE_TAB", action: "DO_OPEN_COPILOT" });
  outMsg.textContent = res.message || (res.ok ? "已展开悬浮副驾驶。" : res.error);
};

document.getElementById("btnClipPage").onclick = async () => {
  outMsg.textContent = "正在解析并剪藏当前网页…";
  const res = await sendBg({ type: "RC_INJECT_ACTIVE_TAB", action: "DO_WEB_CLIP" });
  outMsg.textContent = res.message || res.error || "剪藏完成";
};

function openLocal(path) {
  const base = (urlInp.value || "http://127.0.0.1:8765").trim().replace(/\/+$/, "");
  chrome.tabs.create({ url: `${base}${path}` });
}

document.getElementById("openWizard").onclick = (e) => { e.preventDefault(); openLocal("/apply/index.html"); };
document.getElementById("openRadar").onclick = (e) => { e.preventDefault(); openLocal("/radar/index.html"); };
document.getElementById("openRoast").onclick = (e) => { e.preventDefault(); openLocal("/roast/index.html"); };

init();
