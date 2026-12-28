/**
 * Resume-Craft Extension v2.0 Background Service Worker
 * - Bridges HTTPS recruitment portals & BOSS/Liepin to local Resume-Craft server
 * - Supports Multi-Variant Resume resolution, Open Q&A Answerer, BOSS Scoring/Greeting/Logging
 * - Registers global right-click context menu for 1-click Web Clipper
 */
const DEFAULT_SERVER = "http://127.0.0.1:8765";

async function getServerBase() {
  const res = await chrome.storage.local.get(["rcServerUrl"]);
  return (res.rcServerUrl || DEFAULT_SERVER).replace(/\/+$/, "");
}

async function fetchLocalJson(path, options = {}) {
  const base = await getServerBase();
  const resp = await fetch(`${base}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return await resp.json();
}

// Register universal right-click Web Clipper menu
chrome.runtime.onInstalled.addListener(() => {
  try {
    chrome.contextMenus.removeAll(() => {
      chrome.contextMenus.create({
        id: "rc_clip_auto",
        title: "📎 剪藏到 Resume-Craft（自动识别岗位/面经/内推码）",
        contexts: ["page", "selection"],
      });
    });
  } catch (_) {}
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "rc_clip_auto" || !tab) return;
  try {
    let content = info.selectionText || "";
    if (!content && tab.id) {
      const [{ result }] = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: () => (document.body ? document.body.innerText.slice(0, 6000) : ""),
      });
      content = result || "";
    }
    const res = await fetchLocalJson("/api/clip", {
      method: "POST",
      body: JSON.stringify({
        title: tab.title || "",
        url: tab.url || "",
        content,
        kind: "auto",
      }),
    });
    if (tab.id) {
      chrome.tabs.sendMessage(tab.id, {
        type: "RC_TOAST",
        text: res.ok
          ? `✅ 已剪藏「${res.company}」→ ${res.routedTarget}`
          : `剪藏失败：${res.error || "请确认本地工作台已启动"}`,
      }).catch(() => {});
    }
  } catch (_) {}
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  (async () => {
    try {
      if (msg.type === "RC_GET_PROFILE") {
        const qs = new URLSearchParams();
        if (msg.variant) qs.set("variant", msg.variant);
        if (msg.context) qs.set("context", msg.context.slice(0, 200));
        const qstr = qs.toString() ? `?${qs.toString()}` : "";
        try {
          const prof = await fetchLocalJson(`/api/autofill/profile${qstr}`);
          await chrome.storage.local.set({ rcOfflineProfile: prof, rcLastSync: Date.now() });
          sendResponse({ ok: true, source: "local_server", profile: prof });
        } catch (_err) {
          const cached = await chrome.storage.local.get(["rcOfflineProfile"]);
          if (cached.rcOfflineProfile) {
            sendResponse({ ok: true, source: "offline_cache", profile: cached.rcOfflineProfile });
          } else {
            sendResponse({
              ok: false,
              error: "未连接到本地 Resume-Craft 服务，且尚无离线简历缓存。请启动本地服务或在扩展弹窗导入 JSON 档案。",
            });
          }
        }
        return;
      }

      if (msg.type === "RC_GET_OTP") {
        const ch = encodeURIComponent(msg.channel || "any");
        const data = await fetchLocalJson(`/api/otp/latest?channel=${ch}`);
        sendResponse({ ok: true, data });
        return;
      }

      if (msg.type === "RC_PING") {
        const st = await fetchLocalJson("/api/otp/status");
        sendResponse({ ok: true, status: st });
        return;
      }

      if (msg.type === "RC_MARK_APPLIED") {
        const res = await fetchLocalJson("/api/apply/queue", {
          method: "POST",
          body: JSON.stringify({
            action: "upsert",
            item: {
              company: msg.company || "网申岗位",
              roles: msg.title || "",
              url: msg.url || "",
              variantId: msg.variantId || "auto",
              variantName: msg.variantName || "",
              source: msg.source || "官网网申",
              status: "已投递",
            },
          }),
        });
        sendResponse({ ok: true, data: res });
        return;
      }

      if (msg.type === "RC_ANSWER_QUESTION") {
        const data = await fetchLocalJson("/api/autofill/answer", {
          method: "POST",
          body: JSON.stringify({
            question: msg.question || "",
            company: msg.company || "",
            role: msg.role || "",
            saveToBank: msg.saveToBank !== false,
          }),
        });
        sendResponse(data);
        return;
      }

      if (msg.type === "RC_BOSS_SCORE") {
        const data = await fetchLocalJson("/api/boss/score", {
          method: "POST",
          body: JSON.stringify(msg.payload || {}),
        });
        sendResponse(data);
        return;
      }

      if (msg.type === "RC_BOSS_GREETING") {
        const data = await fetchLocalJson("/api/boss/greeting", {
          method: "POST",
          body: JSON.stringify(msg.payload || {}),
        });
        sendResponse(data);
        return;
      }

      if (msg.type === "RC_BOSS_LOG") {
        const data = await fetchLocalJson("/api/boss/log", {
          method: "POST",
          body: JSON.stringify(msg.payload || {}),
        });
        sendResponse(data);
        return;
      }

      if (msg.type === "RC_WEB_CLIP") {
        const data = await fetchLocalJson("/api/clip", {
          method: "POST",
          body: JSON.stringify(msg.payload || {}),
        });
        sendResponse(data);
        return;
      }

      if (msg.type === "RC_INJECT_ACTIVE_TAB") {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!tab || !tab.id) {
          sendResponse({ ok: false, error: "未找到当前活动标签页" });
          return;
        }
        await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ["content.js"],
        });
        if (msg.action) {
          const reply = await chrome.tabs.sendMessage(tab.id, {
            type: msg.action,
            channel: msg.channel,
            variant: msg.variant,
          });
          sendResponse(reply || { ok: true });
        } else {
          sendResponse({ ok: true });
        }
        return;
      }

      sendResponse({ ok: false, error: "Unknown message type" });
    } catch (e) {
      sendResponse({ ok: false, error: String(e.message || e) });
    }
  })();
  return true;
});
