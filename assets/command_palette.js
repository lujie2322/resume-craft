/**
 * Resume-Craft Global Command Palette (Cmd/Ctrl + K) + PWA Registration
 * - Millisecond FTS5 job search across 18,000+ roles with 1-click referral code copy
 * - Instant OTP copy, Battlecard jump, ICS calendar download & cross-page navigation
 */
(function () {
  if (window.__RC_CMDK_INIT__) return;
  window.__RC_CMDK_INIT__ = true;

  // Register PWA Service Worker silently
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "127.0.0.1" || location.hostname === "localhost")) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  const QUICK_ACTIONS = [
    { id: "otp", icon: "📱", title: "一键复制最新短信 / 邮箱验证码", sub: "从本机 OTP 网关拉取最新收到的校招登录码", kind: "action" },
    { id: "radar", icon: "🎯", title: "打开实战指挥舱（桑基图 × 日历 × 作战卡 × 复盘）", sub: "/radar/index.html", url: "/radar/index.html" },
    { id: "roast", icon: "🔥", title: "简历毒舌照妖镜 & 去 AI 味体检", sub: "/roast/index.html · 5 秒生成 3:4 诊断长图", url: "/roast/index.html" },
    { id: "offer", icon: "💰", title: "Offer 总包 × 税后净额 × 真实时薪对比器", sub: "/offer/index.html · 年终奖最优计税 + 导出帮选长图", url: "/offer/index.html" },
    { id: "mock", icon: "🤖", title: "AI 语音压力模拟面试官 & 群面计时器", sub: "/radar/index.html?tab=mock · 盯简历 5 层深挖 + 性格测试防挂", url: "/radar/index.html?tab=mock" },
    { id: "jobs", icon: "🧭", title: "投递大厅（18,000+ 官方直投 & 截止雷达）", sub: "/jobs/index.html", url: "/jobs/index.html" },
    { id: "apply", icon: "⚡", title: "自动投递、多版本简历与 BOSS 副驾驶向导", sub: "/apply/index.html", url: "/apply/index.html" },
    { id: "editor", icon: "🎨", title: "免费简历 & PPT 自由画布", sub: "/editor/index.html", url: "/editor/index.html" },
    { id: "wiki", icon: "📚", title: "校招资料库（面经拆解 & 500 强官网名录）", sub: "/wiki/index.html", url: "/wiki/index.html" },
    { id: "sync", icon: "🔄", title: "同步中心与 Dot 长期求职记忆", sub: "/sync/index.html", url: "/sync/index.html" },
    { id: "ics", icon: "🗓️", title: "下载 / 订阅笔面试日历 (.ics)", sub: "直接导入 Apple 日历 / 飞书日历自动提前 30 分钟提醒", url: "/api/calendar.ics" },
  ];

  // Inject lightweight trigger pill into existing navbar
  function mountNavbarTrigger() {
    const right = document.querySelector(".rc-nav-right");
    if (!right || document.getElementById("rcCmdkBtn")) return;
    const isMac = /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent);
    const btn = document.createElement("button");
    btn.id = "rcCmdkBtn";
    btn.type = "button";
    btn.className = "btn btn-sm rc-cmdk-trigger";
    btn.innerHTML = `<span>🔍 速查</span><kbd>${isMac ? "⌘K" : "Ctrl K"}</kbd>`;
    btn.onclick = () => openPalette();
    right.prepend(btn);
  }

  function showToast(msg) {
    let t = document.getElementById("rcGlobalToast");
    if (!t) {
      t = document.createElement("div");
      t.id = "rcGlobalToast";
      t.className = "rc-toast";
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(t.__tm);
    t.__tm = setTimeout(() => t.classList.remove("show"), 2600);
  }

  // Create overlay DOM
  const overlay = document.createElement("div");
  overlay.id = "rcCmdkOverlay";
  overlay.className = "rc-cmdk-overlay";
  overlay.innerHTML = `
    <div class="rc-cmdk-box" role="dialog" aria-modal="true" aria-label="Resume-Craft 快速指令">
      <div class="rc-cmdk-head">
        <span class="rc-cmdk-ico">⌘</span>
        <input id="rcCmdkInput" class="rc-cmdk-inp" type="text" placeholder="输入公司/岗位/内推码毫秒检索 18,000+ 岗，或选下方快捷指令…" autocomplete="off" />
        <button type="button" class="btn btn-ghost btn-sm" id="rcCmdkClose">ESC</button>
      </div>
      <div class="rc-cmdk-body" id="rcCmdkBody"></div>
      <div class="rc-cmdk-foot">
        <span>↑↓ 选择 · Enter 确认 · 支持中英文多词检索（SQLite FTS5）</span>
        <span id="rcCmdkSpeed"></span>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);

  const inp = document.getElementById("rcCmdkInput");
  const body = document.getElementById("rcCmdkBody");
  const speedEl = document.getElementById("rcCmdkSpeed");
  let flatItems = [];
  let selIdx = 0;
  let timer = null;

  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  function openPalette(prefill = "") {
    overlay.classList.add("open");
    inp.value = prefill;
    selIdx = 0;
    renderQuickActions();
    setTimeout(() => inp.focus(), 20);
    if (prefill) runSearch(prefill);
  }

  function closePalette() {
    overlay.classList.remove("open");
  }

  function renderQuickActions(filter = "") {
    const f = filter.trim().toLowerCase();
    const list = f
      ? QUICK_ACTIONS.filter((a) => `${a.title} ${a.sub}`.toLowerCase().includes(f))
      : QUICK_ACTIONS;
    flatItems = list.map((a) => ({ type: "quick", data: a }));
    speedEl.textContent = `${list.length} 条快捷指令`;
    renderList(list.map((a, idx) => `
      <div class="rc-cmdk-item ${idx === selIdx ? "active" : ""}" data-idx="${idx}">
        <div class="rc-cmdk-main">
          <div class="rc-cmdk-t">${a.icon} ${esc(a.title)}</div>
          <div class="rc-cmdk-s">${esc(a.sub)}</div>
        </div>
        <span class="tag">快捷</span>
      </div>
    `).join(""));
  }

  function renderList(html) {
    body.innerHTML = html || `<div class="rc-cmdk-empty">未找到匹配结果，试试输入公司名如「字节」「美的」「宝洁」。</div>`;
    body.querySelectorAll(".rc-cmdk-item").forEach((el) => {
      el.onclick = (e) => {
        if (e.target.closest("[data-copy-code]")) {
          e.stopPropagation();
          const code = e.target.closest("[data-copy-code]").dataset.copyCode;
          navigator.clipboard.writeText(code).catch(() => {});
          showToast(`已复制内推码：${code}`);
          return;
        }
        if (e.target.closest("[data-battle]")) {
          e.stopPropagation();
          const comp = e.target.closest("[data-battle]").dataset.battle;
          location.href = `/radar/index.html?battlecard=${encodeURIComponent(comp)}`;
          return;
        }
        selIdx = Number(el.dataset.idx);
        executeSelected();
      };
    });
  }

  async function runSearch(q) {
    const trimmed = q.trim();
    if (!trimmed) {
      renderQuickActions();
      return;
    }
    try {
      const resp = await fetch(`/api/jobs/search?q=${encodeURIComponent(trimmed)}&dedup=1&pageSize=10`);
      const data = await resp.json();
      const jobs = data.items || [];
      speedEl.textContent = `FTS5 命中 ${data.total} 条 · ${data.elapsedMs}ms`;
      const qActs = QUICK_ACTIONS.filter((a) => `${a.title} ${a.sub}`.toLowerCase().includes(trimmed.toLowerCase()));
      flatItems = [
        ...jobs.map((j) => ({ type: "job", data: j })),
        ...qActs.map((a) => ({ type: "quick", data: a })),
      ];
      selIdx = 0;
      const htmlParts = [];
      jobs.forEach((j, idx) => {
        const comp = j.companyDisplay || j.company || "";
        const roles = (j.rolesDisplay || j.roles || "").slice(0, 56);
        const codeBtn = j.code
          ? `<button type="button" class="btn btn-sm btn-accent-soft" data-copy-code="${esc(j.code)}">复制码 ${esc(j.code)}</button>`
          : "";
        htmlParts.push(`
          <div class="rc-cmdk-item ${idx === selIdx ? "active" : ""}" data-idx="${idx}">
            <div class="rc-cmdk-main">
              <div class="rc-cmdk-t">${esc(comp)} <span class="tag">${esc(j.cityDisplay || j.city || "全国")}</span> ${j.isFortune500 ? '<span class="tag tag-ok">500强</span>' : ""}</div>
              <div class="rc-cmdk-s">${esc(roles)} · 截止 ${esc(j.deadline || "招满即止")}</div>
            </div>
            <div style="display:flex;gap:6px;flex-shrink:0;">
              ${codeBtn}
              <button type="button" class="btn btn-sm" data-battle="${esc(comp)}">作战卡</button>
            </div>
          </div>
        `);
      });
      qActs.forEach((a, i) => {
        const idx = jobs.length + i;
        htmlParts.push(`
          <div class="rc-cmdk-item ${idx === selIdx ? "active" : ""}" data-idx="${idx}">
            <div class="rc-cmdk-main">
              <div class="rc-cmdk-t">${a.icon} ${esc(a.title)}</div>
              <div class="rc-cmdk-s">${esc(a.sub)}</div>
            </div>
            <span class="tag">快捷</span>
          </div>
        `);
      });
      renderList(htmlParts.join(""));
    } catch (_e) {
      renderQuickActions(trimmed);
    }
  }

  async function executeSelected() {
    const hit = flatItems[selIdx];
    if (!hit) return;
    if (hit.type === "job") {
      const j = hit.data;
      closePalette();
      if (j.url) window.open(j.url, "_blank", "noopener");
      else location.href = `/jobs/index.html?q=${encodeURIComponent(j.companyDisplay || j.company || "")}`;
      return;
    }
    const act = hit.data;
    if (act.id === "otp") {
      closePalette();
      try {
        const r = await (await fetch("/api/otp/latest?channel=any")).json();
        if (r.latest && r.latest.code) {
          await navigator.clipboard.writeText(r.latest.code).catch(() => {});
          showToast(`✅ 已复制最新验证码：${r.latest.code}（${r.latest.brand || "本机"}）`);
        } else {
          showToast("暂无新验证码，收到短信/邮件后再按 ⌘K");
        }
      } catch (_) {
        showToast("读取本机验证码失败");
      }
      return;
    }
    closePalette();
    if (act.url) location.href = act.url;
  }

  inp.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => runSearch(inp.value), 120);
  });

  document.getElementById("rcCmdkClose").onclick = closePalette;
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) closePalette();
  });

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (overlay.classList.contains("open")) closePalette();
      else openPalette();
      return;
    }
    if (!overlay.classList.contains("open")) return;
    if (e.key === "Escape") {
      e.preventDefault();
      closePalette();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!flatItems.length) return;
      selIdx = (selIdx + 1) % flatItems.length;
      body.querySelectorAll(".rc-cmdk-item").forEach((el, i) => el.classList.toggle("active", i === selIdx));
      const cur = body.querySelector(".rc-cmdk-item.active");
      if (cur) cur.scrollIntoView({ block: "nearest" });
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!flatItems.length) return;
      selIdx = (selIdx - 1 + flatItems.length) % flatItems.length;
      body.querySelectorAll(".rc-cmdk-item").forEach((el, i) => el.classList.toggle("active", i === selIdx));
      const cur = body.querySelector(".rc-cmdk-item.active");
      if (cur) cur.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      executeSelected();
    }
  });

  window.RCCommandPalette = { open: openPalette, close: closePalette };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountNavbarTrigger);
  } else {
    mountNavbarTrigger();
  }
})();
