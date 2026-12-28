/**
 * Resume-Craft Static / Online Zero-Install Demo Runtime (static_runtime.js)
 *
 * Automatically activates ONLY when hosted statically (e.g. GitHub Pages / Cloudflare Pages)
 * where the local Python backend is absent. Transparently bridges core `/api/*` endpoints to
 * static JSON snapshots + in-browser pure-JS engines + localStorage persistence so visitors
 * can test Resume Roast, Freeform Resume Studio, Job Radar, Offer Compare & Wiki in 0 seconds!
 */
(function () {
  if (window.__RC_STATIC_RUNTIME__) return;
  window.__RC_STATIC_RUNTIME__ = true;

  const isLocalHost =
    location.hostname === "127.0.0.1" ||
    location.hostname === "localhost" ||
    location.hostname.endsWith(".local");
  const forceStatic = Boolean(window.__RC_STATIC_MODE__);
  if (isLocalHost && !forceStatic) return;

  const BASE = (window.__RC_BASE_PATH__ || "").replace(/\/+$/, "");
  const origFetch = window.fetch.bind(window);
  let jobsCache = null;
  let wikiCache = null;
  let resumeCache = null;

  const LS = {
    get(k, d) {
      try {
        const v = localStorage.getItem("rc_static_" + k);
        return v ? JSON.parse(v) : d;
      } catch (_) {
        return d;
      }
    },
    set(k, v) {
      try {
        localStorage.setItem("rc_static_" + k, JSON.stringify(v));
      } catch (_) {}
    },
  };

  function jsonResp(obj, status = 200) {
    return new Response(JSON.stringify(obj), {
      status,
      headers: { "Content-Type": "application/json; charset=utf-8" },
    });
  }

  async function loadJobs() {
    if (jobsCache) return jobsCache;
    try {
      const r = await origFetch(`${BASE}/data/jobs_db.json`);
      jobsCache = await r.json();
    } catch (_) {
      jobsCache = { lastSyncedAt: "在线体验快照", jobs: [], history: [] };
    }
    return jobsCache;
  }

  async function loadWiki() {
    if (wikiCache) return wikiCache;
    try {
      const r = await origFetch(`${BASE}/data/wiki_db.json`);
      wikiCache = await r.json();
    } catch (_) {
      wikiCache = { interview_qa: [], experiences: [], directories: [], guides: [] };
    }
    return wikiCache;
  }

  async function loadResume() {
    const saved = LS.get("resume", null);
    if (saved) return saved;
    if (resumeCache) return resumeCache;
    try {
      const r = await origFetch(`${BASE}/schema/sample_resume.json`);
      resumeCache = await r.json();
    } catch (_) {
      resumeCache = { basics: { name: "演示用户", meta: ["男", "13800000000", "demo@example.com"] }, education: [], sections: [], skills: [] };
    }
    return resumeCache;
  }

  // Pure-JS Resume Roast engine (mirrors career_copilot.roast_resume for zero-backend demo!)
  function clientRoast(text, track) {
    const clean = String(text || "").trim();
    const cliches = ["赋能", "闭环", "抓手", "生态", "全链路", "沉淀方法论", "深度参与", "有效提升", "显著增长", "大幅提升", "全面负责", "多维度", "全方位", "颗粒度", "底层逻辑", "组合拳", "破局", "拉通", "协同增效"];
    const passive = ["负责", "参与", "协助", "配合", "帮助", "完成", "进行"];
    const hitCliches = cliches.filter((w) => clean.includes(w));
    const hitPassive = passive.filter((w) => clean.includes(w));
    const nums = clean.match(/\d+(?:\.\d+)?(?:%|万|千|亿|倍|场|篇|人|家|天|小时|k|w|\+)/gi) || [];
    const lines = clean.split(/\n+/).map((x) => x.trim()).filter((x) => x.length >= 6);

    const aiTaste = Math.min(100, hitCliches.length * 14 + (hitPassive.length >= 3 ? 16 : 0));
    const quantScore = Math.min(100, Math.max(18, Math.round((nums.length / Math.max(1, lines.length * 0.8)) * 78)));
    const actionScore = Math.max(30, 92 - hitPassive.length * 9);
    const atsKws = {
      "运营/内容": ["增长", "转化", "留存", "复购", "小红书", "抖音", "社群", "投放", "选题", "ROI"],
      "销售/BD": ["客源", "拓展", "成交", "谈判", "渠道", "复购", "KPI", "客户", "商业化"],
      "市场/营销": ["品牌", "调研", "曝光", "传播", "推广", "渠道", "策略", "投放"],
      "管培/HR": ["统筹", "协同", "跨部门", "招聘", "排班", "制度", "流程", "项目"],
    }[track] || ["数据", "项目", "增长", "转化", "协同", "复盘", "结果"];
    const hitAts = atsKws.filter((k) => clean.toLowerCase().includes(k.toLowerCase()));
    const atsScore = Math.min(100, Math.round((hitAts.length / atsKws.length) * 100) + 18);
    const concScore = clean.length >= 250 && clean.length <= 1600 ? 86 : 64;
    const total = Math.max(25, Math.min(98, Math.round((100 - aiTaste) * 0.28 + quantScore * 0.28 + actionScore * 0.18 + atsScore * 0.16 + concScore * 0.1)));
    const staySec = (3.5 + (total / 100) * 14.5).toFixed(1);
    const tier = total >= 85 ? "S 级 · 大厂直通面" : total >= 72 ? "A 级 · 稳过初筛" : total >= 58 ? "B 级 · 简历池边缘" : "C 级 · 3秒被刷高危";

    const roasts = [];
    if (hitCliches.length) roasts.push(`🚨 抓到 ${hitCliches.length} 个高浓度 AI 黑话（${hitCliches.slice(0, 5).join(" / ")}），HR 一眼看出大模型代写味。`);
    if (nums.length < 4) roasts.push(`📉 整份简历仅找到 ${nums.length} 处有效量化指标，缺少规模/增幅/转化率数据支撑。`);
    if (hitPassive.length >= 2) roasts.push(`😴 高频出现「${hitPassive.slice(0, 4).join("、")}」等打工人口吻动词，显得只是打杂执行者。`);
    if (!roasts.length) roasts.push("✅ 整体表达扎实克制、量化密度不错，可针对目标岗位补齐 2~3 个细分业务关键词。");

    return {
      ok: true,
      score: total,
      tier,
      hrStaySeconds: Number(staySec),
      aiTasteScore: aiTaste,
      dimensions: [
        { name: "去 AI 味", score: Math.max(10, 100 - aiTaste) },
        { name: "量化密度", score: quantScore },
        { name: "动词掌控力", score: actionScore },
        { name: "赛道 ATS", score: atsScore },
        { name: "篇幅紧凑度", score: concScore },
      ],
      cliches: hitCliches,
      missingKeywords: atsKws.filter((k) => !hitAts.includes(k)).slice(0, 6),
      roasts,
      rewrites: [
        {
          before: "负责公众号日常运营，有效提升账号影响力，获得团队高度认可。",
          after: "从0搭建院系/项目公众号选题库，围绕考试与升学刚需输出20篇干货，累计阅读转发10万+、自然涨粉2,400+。",
          reason: "删掉“负责/有效提升/高度认可”，换成具体动作 + 可验证结果数字。",
        },
      ],
    };
  }

  window.fetch = async function (input, init = {}) {
    const rawUrl = typeof input === "string" ? input : (input && input.url) || "";
    const u = new URL(rawUrl, location.href);
    const p = u.pathname.replace(BASE, "");
    const method = (init.method || "GET").toUpperCase();

    if (!p.startsWith("/api/")) {
      return origFetch(input, init);
    }

    const bodyText = typeof init.body === "string" ? init.body : "";
    const reqJson = (() => {
      try { return bodyText ? JSON.parse(bodyText) : {}; } catch (_) { return {}; }
    })();

    if (p === "/api/jobs") return jsonResp(await loadJobs());
    if (p === "/api/jobs/search") {
      const t0 = performance.now();
      const db = await loadJobs();
      const q = (u.searchParams.get("q") || "").trim().toLowerCase();
      const lim = Number(u.searchParams.get("pageSize") || 12);
      const hits = (db.jobs || []).filter((j) =>
        `${j.company || ""} ${j.roles || ""} ${j.city || ""} ${j.code || ""} ${j.industry || ""}`.toLowerCase().includes(q)
      );
      return jsonResp({ ok: true, total: hits.length, elapsedMs: Math.max(1, Math.round(performance.now() - t0)), items: hits.slice(0, lim) });
    }
    if (p === "/api/wiki") return jsonResp(await loadWiki());
    if (p === "/api/resume") {
      if (method === "POST") { LS.set("resume", reqJson); return jsonResp({ ok: true }); }
      return jsonResp(await loadResume());
    }
    if (p === "/api/roast") {
      let txt = reqJson.text || "";
      if (!txt && reqJson.useActiveResume) {
        const r = await loadResume();
        txt = JSON.stringify(r);
      }
      return jsonResp(clientRoast(txt, reqJson.track || "运营/内容"));
    }
    if (p === "/api/memory") {
      if (method === "POST") { LS.set("memory", reqJson); return jsonResp({ ok: true }); }
      return jsonResp(LS.get("memory", { preferredCities: ["北京", "上海", "杭州", "深圳"], preferredTracks: [], likedIds: [], dismissedIds: [], likedCompanies: [], mutedKeywords: [] }));
    }
    if (p === "/api/apply/queue") {
      let q = LS.get("queue", []);
      if (method === "POST") {
        if (reqJson.action === "remove") q = q.filter((x) => x.id !== reqJson.id);
        else {
          const item = reqJson.item || reqJson;
          item.id = item.id || "q_" + Date.now();
          const idx = q.findIndex((x) => x.id === item.id);
          if (idx >= 0) q[idx] = { ...q[idx], ...item };
          else q.unshift(item);
        }
        LS.set("queue", q);
      }
      return jsonResp({ ok: true, queue: q });
    }
    if (p === "/api/autofill/profile") {
      if (method === "POST" && !reqJson.resetFromResume) {
        LS.set("profile", reqJson);
        return jsonResp({ ok: true, profile: reqJson });
      }
      const saved = LS.get("profile", null);
      if (saved && !reqJson.resetFromResume) return jsonResp(saved);
      const r = await loadResume();
      const b = r.basics || {};
      const e0 = (r.education || [])[0] || {};
      const prof = {
        basics: { name: b.name || "林澈", gender: "男", phone: "13800000000", email: "demo@example.com", politicalStatus: "中共党员", currentCity: "北京", expectedCities: "北京、上海、杭州、深圳", expectedSalary: "面议", availableDate: "随时可到岗 / 2027年毕业" },
        education: { school: e0.school || "某双一流大学", college: "商学与管理学院", major: e0.major || "工商管理", degree: "硕士", startDate: "2023-09", endDate: "2027-06", gpa: "3.65/4.0", rank: "前 5%" },
        experiences: [],
        projects: [],
        skills: (r.skills || []).map((s) => `${s.label}：${s.text}`).join("；"),
        selfIntro: "具备扎实的商业分析与项目落地能力，擅长通过数据驱动内容与渠道增长。",
        qaBank: [
          { q: "到岗时间 / 可实习时长", a: "一周可出勤 4-5 天，可持续实习 3-6 个月。" },
          { q: "是否接受调剂", a: "优先意向岗位，也愿意接受相关方向合理调剂。" },
        ],
      };
      LS.set("profile", prof);
      return jsonResp(method === "POST" ? { ok: true, profile: prof } : prof);
    }
    if (p === "/api/otp/status") {
      return jsonResp({
        ok: true,
        os: "Online Demo",
        lanIp: "127.0.0.1",
        port: 8765,
        webhookLocalUrl: "http://127.0.0.1:8765/api/otp/webhook",
        webhookLanUrl: "http://127.0.0.1:8765/api/otp/webhook",
        macChatDb: { supported: false, ok: false, reason: "当前为在线零安装体验版；下载 GitHub 一键启动包在本地运行即可解锁 Mac/iPhone 真机短信与邮箱直读。" },
        hasPlaywright: false,
        extensionReady: true,
        extensionPath: "请点击上方按钮下载 .zip 插件包",
        emailPresets: {
          qq: { name: "QQ 邮箱", host: "imap.qq.com", port: 993, placeholder: "123456789@qq.com" },
          "163": { name: "网易 163", host: "imap.163.com", port: 993, placeholder: "name@163.com" },
          "126": { name: "网易 126", host: "imap.126.com", port: 993, placeholder: "name@126.com" },
          gmail: { name: "Gmail", host: "imap.gmail.com", port: 993, placeholder: "name@gmail.com" },
          outlook: { name: "Outlook", host: "outlook.office365.com", port: 993, placeholder: "name@outlook.com" },
          custom: { name: "自定义 IMAP", host: "", port: 993, placeholder: "name@edu.cn" },
        },
        steps: { profile: true, sms: false, email: false, extension: true },
        config: { smsMode: "ios_shortcut", webhookToken: "demo_local_only_token", email: { provider: "qq", host: "imap.qq.com", port: 993 } },
      });
    }
    if (p === "/api/otp/test-webhook") {
      const code = String(Math.floor(100000 + Math.random() * 900000));
      const item = { id: "sim_" + Date.now(), channel: reqJson.channel || "sms", source: "online_demo", code, brand: "在线体验模拟", body: `【Resume-Craft】模拟校招验证码 ${code}`, ts: Date.now() / 1000, timeStr: new Date().toTimeString().slice(0, 8) };
      const list = [item, ...LS.get("sim_otps", [])].slice(0, 10);
      LS.set("sim_otps", list);
      return jsonResp({ ok: true, item });
    }
    if (p === "/api/otp/latest") {
      const list = LS.get("sim_otps", []);
      return jsonResp({ ok: true, latest: list[0] || null, items: list, errors: [] });
    }
    if (p === "/api/variants") {
      return jsonResp({ ok: true, variants: LS.get("variants", { master: { id: "master", name: "通用主档", summary: "在线体验默认版本" } }) });
    }
    if (p === "/api/calendar") {
      let evs = LS.get("calendar", []);
      if (method === "POST") {
        if (reqJson.action === "delete") evs = evs.filter((x) => x.id !== reqJson.id);
        else { const ev = reqJson.event || reqJson; ev.id = ev.id || "ev_" + Date.now(); evs.push(ev); }
        LS.set("calendar", evs);
      }
      return jsonResp({ ok: true, events: evs, conflicts: [] });
    }
    if (p === "/api/sankey") {
      const q = LS.get("queue", []);
      return jsonResp({ ok: true, summary: { total: Math.max(q.length, 12), applied: Math.max(q.length, 12), test: 5, interview: 3, offer: 1, rejected: 2 }, nodes: [], links: [] });
    }
    if (p === "/api/ai/status") return jsonResp({ configured: false, model: "" });
    if (p === "/api/sync/config") return jsonResp({});

    return jsonResp({ ok: false, offlineDemo: true, error: "当前为在线零安装体验版，该功能需下载本地版运行（双击即可启动，零隐私上传）。" }, 200);
  };

  // Mount unobtrusive static demo banner
  function mountBanner() {
    if (document.getElementById("rcStaticDemoBanner")) return;
    const bar = document.createElement("div");
    bar.id = "rcStaticDemoBanner";
    bar.style.cssText =
      "background:#0f172a;color:#e2e8f0;font-size:12px;padding:7px 16px;display:flex;justify-content:center;align-items:center;gap:12px;flex-wrap:wrap;z-index:200;position:relative;";
    bar.innerHTML = `
      <span>🌐 <strong>在线零安装体验版</strong> · 照妖镜 / 自由画布 / 投递大厅 / Offer比选全部可直接使用（数据仅存你浏览器本地）</span>
      <a href="https://github.com/lujie2322/resume-craft" target="_blank" style="color:#60a5fa;font-weight:700;text-decoration:underline;">下载本地一键启动包（解锁短信/邮箱取码 & BOSS副驾驶）↗</a>
      <button type="button" onclick="this.parentElement.remove()" style="border:none;background:rgba(255,255,255,0.14);color:#fff;border-radius:5px;padding:2px 7px;cursor:pointer;font-size:11px;">收起</button>
    `;
    document.body.prepend(bar);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountBanner);
  } else {
    mountBanner();
  }
})();
