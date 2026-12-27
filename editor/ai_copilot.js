/**
 * Resume-Craft AI Copilot Drawer v2 (Free Canvas -> Paid AI Monetization Engine)
 *
 * Synthesizes best open-source & commercial patterns (Resume-Matcher, magic-resume,
 * Reactive-Resume, JadeAI, Offer蛙):
 *  - Tab 1 (jd): Built-in Big-Tech JD Library + 5-Dimension ATS Match Score (0-100)
 *                + Keyword Hit/Miss Chips + Safe Experience Reframing Matrix (防穿帮边界)
 *                + Per-module Diff Proposal (Accept / Discard directly onto Canvas)
 *  - Tab 2 (chat): 7-Stage Socratic Resume-Craft Interview Loop + 1-click write to Canvas
 *  - Tab 3 (interview): Big-Tech Mock Interviewer Grilling + Local Anti-AI Audit + ATS Plain-Text View
 *  - Tab 4 (config): BYOK + Server Proxy (/api/ai/chat) + Freemium Billing Architecture
 */
(function (global) {
  const CFG_KEY = "resume_craft_ai_cfg_v1";

  const SYSTEM_PROMPT = `你是 Resume-Craft 大厂简历顾问兼面试官，严格遵守以下铁律：
1. 【严格反造假红线】：绝不编造不存在的公司、职位、学历、证书或假数字；允许“安全能力迁移与商业语言转译”（例如把校园摆摊/拉新转译为“线下地推获客与转化复盘”），但必须严格忠于用户提供的真实事实，且标注面试防穿帮要点。
2. 【苏格拉底逐段深挖】：帮写时每次只聚焦 1 段经历，先提 3-4 个大白话具体问题挖清动作、载体与规模，再定稿。
3. 【去 AI 味红线】：严禁使用“赋能、闭环、抓手、生态、全链路、沉淀方法论、深度参与、有效提升、显著增长、组合拳、颗粒度”等空洞黑话；严禁“负责/参与/协助”开头，必须用具体动作动词。
4. 【画布模块格式】：当输出可直接写入简历画布的定稿模块时，使用如下 Markdown：
   ## 模块标题
   **公司/项目名** | 岗位角色 | 2024.07 - 2024.09
   - **小标题一**：具体动作、方法与真实结果。
   - **小标题二**：具体动作、方法与真实结果。`;

  const AI_CLICHES = [
    "赋能", "闭环", "抓手", "生态", "全链路", "沉淀方法论", "深度参与",
    "有效提升", "显著增长", "大幅提升", "高度认可", "全面负责", "统筹一切",
    "打通底层逻辑", "多维度", "全方位", "颗粒度", "底层逻辑", "组合拳",
  ];
  const PASSIVE_PREFIXES = ["负责", "参与", "协助", "配合", "帮助"];

  let state = {
    open: false,
    tab: "jd", // jd | chat | interview | config
    selectedJdId: "bytedance-sales-bd",
    customJdText: "",
    showAtsPlain: false,
    diffProposal: null, // { elId, elName, beforeText, afterMd, afterHtml }
    messages: [
      {
        role: "assistant",
        content:
          "你好！我是 **Resume-Craft AI 简历教练 & 大厂模拟面试官**。\n\n" +
          "画布排版与矢量导出**永久免费**；你可以：\n" +
          "1. 在 **「JD匹配」** 页一键对照字节/腾讯/美团/小红书真实 JD 打分、看缺失词与**安全迁移包装**；\n" +
          "2. 在这里走 **7 阶段逐段访谈**，把零散经历挖成去 AI 味高分模块，**一键回写画布**；\n" +
          "3. 在 **「模拟面试」** 页让大厂面试官盯着你画布上的真实经历逐条拷问防穿帮。",
      },
    ],
    loading: false,
    serverProxyReady: false,
    cfg: loadConfig(),
  };

  let studioBridge = null;

  function loadConfig() {
    try {
      const saved = JSON.parse(localStorage.getItem(CFG_KEY) || "{}");
      return {
        mode: saved.mode || "auto",
        baseUrl: saved.baseUrl || "https://api.deepseek.com/v1",
        apiKey: saved.apiKey || "",
        model: saved.model || "deepseek-chat",
      };
    } catch (e) {
      return { mode: "auto", baseUrl: "https://api.deepseek.com/v1", apiKey: "", model: "deepseek-chat" };
    }
  }
  function saveConfig() {
    try { localStorage.setItem(CFG_KEY, JSON.stringify(state.cfg)); } catch (e) {}
  }

  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  function markdownToCanvasModuleHTML(md, accent = "#111111", hrColor = "#d1d5db", bulletColor = "#111111") {
    const lines = String(md || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const out = [];
    lines.forEach((line) => {
      if (line.startsWith("## ") || line.startsWith("### ")) {
        const title = line.replace(/^#{2,3}\s+/, "").replace(/\*\*/g, "");
        out.push(
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:${accent};line-height:1.3;">${esc(title)}</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid ${hrColor};margin:4px 0 7px 0;" />`
        );
      } else if (line.includes("|") && !line.startsWith("-") && !line.startsWith("•")) {
        const cols = line.split("|").map((c) => c.trim().replace(/\*\*/g, "")).filter(Boolean);
        if (cols.length >= 2) {
          if (cols.length === 3) {
            out.push(
              `<div class="rt-row" style="display:flex;justify-content:space-between;align-items:baseline;font-weight:700;color:#000000;margin-top:4px;margin-bottom:4px;">` +
                `<span style="width:45%;">${esc(cols[0])}</span>` +
                `<span style="width:33%;">${esc(cols[1])}</span>` +
                `<span style="width:22%;text-align:right;flex-shrink:0;">${esc(cols[2])}</span>` +
              `</div>`
            );
          } else {
            out.push(
              `<div class="rt-row" style="display:flex;justify-content:space-between;align-items:baseline;font-weight:700;color:#000000;margin-top:4px;margin-bottom:4px;">` +
                `<span>${esc(cols[0])}</span><span style="flex-shrink:0;">${esc(cols[1])}</span>` +
              `</div>`
            );
          }
          return;
        }
      } else if (/^[-•*]\s+/.test(line)) {
        const raw = line.replace(/^[-•*]\s+/, "");
        const m = raw.match(/^\*\*(.+?)\*\*[：:]\s*(.*)$/) || raw.match(/^([^：:]{2,14})[：:]\s*(.*)$/);
        const dot = `<span style="color:${bulletColor};font-weight:700;margin-right:4px;">•</span>`;
        if (m) {
          out.push(`<div class="rt-bullet" style="margin-bottom:3px;text-align:justify;color:#333333;">${dot}<b style="color:#000000;">${esc(m[1])}：</b>${esc(m[2].replace(/\*\*/g, ""))}</div>`);
        } else {
          out.push(`<div class="rt-bullet" style="margin-bottom:3px;text-align:justify;color:#333333;">${dot}${esc(raw.replace(/\*\*/g, ""))}</div>`);
        }
      } else {
        const clean = esc(line).replace(/\*\*(.+?)\*\*/g, '<b style="color:#000000;">$1</b>');
        out.push(`<div style="margin-bottom:3px;color:#333333;">${clean}</div>`);
      }
    });
    return out.join("") || `<div>${esc(md)}</div>`;
  }

  function renderSimpleMarkdown(md) {
    return esc(md)
      .replace(/^### (.+)$/gm, '<div style="font-weight:700;margin:6px 0 2px;color:#111827;">$1</div>')
      .replace(/^## (.+)$/gm, '<div style="font-weight:700;font-size:13.5px;margin:8px 0 4px;border-bottom:1px solid #e5e7eb;padding-bottom:2px;color:#111827;">$1</div>')
      .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
      .replace(/\n/g, "<br/>");
  }

  function getActiveJdPreset() {
    const lib = (window.JDEngine && window.JDEngine.BIGTECH_JD_LIBRARY) || [];
    return lib.find((j) => j.id === state.selectedJdId) || lib[0];
  }

  // ===== Local Instant Anti-AI & Layout Audit Engine =====
  function runLocalCanvasAudit() {
    if (!studioBridge) return { score: 100, issues: [] };
    const proj = studioBridge.getProject();
    const page = proj.pages[studioBridge.getCurrentPageIdx()];
    const issues = [];
    let score = 100;
    let maxBottom = 0;

    page.elements.forEach((el) => {
      maxBottom = Math.max(maxBottom, el.y + el.h);
      if (el.type !== "text") return;
      const tmp = document.createElement("div");
      tmp.innerHTML = el.html || "";
      const plain = (tmp.innerText || tmp.textContent || "").trim();
      if (!plain) return;

      const hitCliches = AI_CLICHES.filter((w) => plain.includes(w));
      if (hitCliches.length) {
        score -= Math.min(18, hitCliches.length * 6);
        issues.push({
          level: "error", elId: el.id, elName: el.name || "文本模块",
          title: `检出 AI 黑话：${hitCliches.join("、")}`,
          tip: "大厂面试官极反感套话，建议换成具体业务动作、载体与量化结果。",
          prompt: `请把这段简历模块里的 AI 黑话（${hitCliches.join("、")}）全部改写为真实去 AI 味的业务表达，严禁编造新事实：\n\n${plain}`,
        });
      }

      const lines = plain.split(/\n+/).map((s) => s.trim()).filter(Boolean);
      const passiveHits = [];
      lines.forEach((ln) => {
        const cleaned = ln.replace(/^[•\-*\d.、\s]+/, "").replace(/^[^：:]{2,12}[：:]/, "").trim();
        for (const p of PASSIVE_PREFIXES) {
          if (cleaned.startsWith(p)) { passiveHits.push(p); break; }
        }
      });
      if (passiveHits.length) {
        score -= Math.min(12, passiveHits.length * 4);
        issues.push({
          level: "warn", elId: el.id, elName: el.name || "文本模块",
          title: `被动句式开头（${[...new Set(passiveHits)].join(" / ")}）`,
          tip: "将「负责/参与/协助」改为强动作动词（梳理/搭建/落地/谈判/拆解）。",
          prompt: `请帮我把这段经历的被动句式（负责/参与/协助）改为强动作动词，严禁编造事实：\n\n${plain}`,
        });
      }

      if (plain.length > 90 && !/\d+/.test(plain)) {
        score -= 8;
        issues.push({
          level: "warn", elId: el.id, elName: el.name || "文本模块",
          title: "缺少量化尺度或规模证据",
          tip: "建议先回忆真实人数、校数、篇数或浏览量，不要拍脑袋造数。",
          prompt: `下面这段经历缺少量化数据，请按 Resume-Craft 访谈模式先问我 3 个大白话问题帮我回忆真实尺度，先别编造：\n\n${plain}`,
        });
      }
    });

    if (maxBottom > proj.height - 8) {
      score -= 10;
      issues.push({
        level: "error", elId: null, elName: "单页排版",
        title: `底部坐标（${maxBottom}px）超出画布（${proj.height}px）`,
        tip: "单页 A4 简历超出将被裁切，建议微调字号/行距或精简次要句。",
        prompt: "我当前简历底部略微超出 A4 高度，如何在不损含金量的前提下压缩 15% 字数？",
      });
    }
    return { score: Math.max(45, score), issues };
  }

  // ===== Raw LLM Completion Helper =====
  async function requestLLM(payloadMessages) {
    if (state.cfg.mode === "auto" && state.serverProxyReady) {
      const res = await fetch("/api/ai/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: payloadMessages }),
      });
      if (res.ok) {
        const j = await res.json();
        if (j.content) return j.content;
      }
    }
    if (state.cfg.apiKey && state.cfg.baseUrl) {
      const endpoint = state.cfg.baseUrl.replace(/\/+$/, "") + "/chat/completions";
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${state.cfg.apiKey}` },
        body: JSON.stringify({
          model: state.cfg.model || "deepseek-chat",
          messages: payloadMessages,
          temperature: 0.6,
        }),
      });
      if (!res.ok) throw new Error(`API ${res.status}: ${(await res.text()).slice(0, 140)}`);
      const j = await res.json();
      return j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content;
    }
    return null;
  }

  async function callLLMChat(userText) {
    state.messages.push({ role: "user", content: userText });
    state.loading = true;
    renderDrawer();

    const preset = getActiveJdPreset();
    const selected = studioBridge ? studioBridge.getSelectedEl() : null;
    const activeJd = state.customJdText.trim() || (preset ? `${preset.company} - ${preset.role}\n${preset.sampleJD}` : "");

    let ctx = `\n[当前目标岗位与 JD]\n${activeJd.slice(0, 900)}`;
    if (selected && selected.type === "text") {
      const tmp = document.createElement("div");
      tmp.innerHTML = selected.html || "";
      ctx += `\n[用户当前画布选中的模块: ${selected.name}]\n${(tmp.innerText || "").slice(0, 1200)}`;
    } else if (studioBridge && window.JDEngine) {
      ctx += `\n[用户当前整页简历全文]\n${window.JDEngine.extractPlainFromProject(studioBridge.getProject(), studioBridge.getCurrentPageIdx()).slice(0, 1600)}`;
    }

    const payload = [
      { role: "system", content: SYSTEM_PROMPT + ctx },
      ...state.messages.slice(-10).map((m) => ({ role: m.role, content: m.content })),
    ];

    try {
      let reply = await requestLLM(payload);
      if (!reply) {
        reply =
          "（当前为**离线引导模式** — 在「API & 计费」填入 DeepSeek/OpenAI Key 或设置环境变量 `DEEPSEEK_API_KEY` 即可接入真大模型）\n\n" +
          `已自动载入目标岗位 **「${preset ? preset.company + " · " + preset.role : "目标岗位"}」** 的核心考核 KPI（${preset ? preset.kpis.join(" / ") : ""}）。\n\n` +
          "按 Resume-Craft 防穿帮访谈法，先挑你最想深挖的 1 段经历告诉我：\n" +
          "1. 这段经历里你**亲手做过最硬的 2 件动作**是什么？\n" +
          "2. 对应的**真实规模/成果**（校数、客户数、阅读量、金额）大概多少？\n" +
          "3. 如果大厂面试官追问“遇到拒绝/流量掉下来时你怎么复盘的”，你准备怎么答？";
      }
      state.messages.push({ role: "assistant", content: reply });
    } catch (err) {
      state.messages.push({ role: "assistant", content: `⚠️ 调用 AI 接口失败：${err.message}` });
    } finally {
      state.loading = false;
      renderDrawer();
    }
  }

  // ===== Reactive-Resume / Magic-Resume style Diff Proposal for Selected Block =====
  async function generateDiffForSelected() {
    if (!studioBridge) return;
    let el = studioBridge.getSelectedEl();
    if (!el || el.type !== "text") {
      // Auto-pick first experience/project text block if none selected
      const page = studioBridge.getProject().pages[studioBridge.getCurrentPageIdx()];
      el = page.elements.find((e) => e.type === "text" && /实习|项目|工作|校园/.test(e.name || "")) || page.elements.find((e) => e.type === "text");
      if (el) studioBridge.selectEl(el.id);
    }
    if (!el) return;

    const preset = getActiveJdPreset();
    const tmp = document.createElement("div");
    tmp.innerHTML = el.html || "";
    const beforeText = (tmp.innerText || tmp.textContent || "").trim();
    const jdDesc = state.customJdText.trim() || (preset ? `${preset.role}\n${preset.sampleJD}\n核心KPI：${preset.kpis.join("、")}` : "");

    state.loading = true;
    state.diffProposal = null;
    renderDrawer();

    try {
      const prompt =
        `请把用户下面这段简历模块，对照目标岗位 JD 进行【安全迁移包装与精准改写】。\n` +
        `严格规则：1. 绝对不能编造新公司、新日期或虚假数字；2. 只能把原有真实动作转译为更贴合该 JD 的业务语言并自然嵌入缺失关键词；3. 禁用 AI 黑话（赋能/闭环/抓手/生态）；4. 直接输出标准 Markdown（## 模块标题、公司|岗位|时间、- **小标题**：正文），不要输出多余解释。\n\n` +
        `【目标岗位 JD】\n${jdDesc}\n\n【原简历模块：${el.name}】\n${beforeText}`;

      let afterMd = await requestLLM([
        { role: "system", content: SYSTEM_PROMPT },
        { role: "user", content: prompt },
      ]);

      if (!afterMd) {
        // Smart offline demo diff showing exact safe-reframing mechanics without API key!
        const missing = preset ? preset.coreKeywords.filter((k) => !beforeText.includes(k)).slice(0, 3) : [];
        afterMd =
          `## ${el.name.replace(/^模块\s*·\s*/, "")}（对标「${preset.role}」离线改写示范）\n` +
          `**提示：接入 DeepSeek / OpenAI Key 后此处将实时输出整段精修 Diff** | ${preset.company} | 防穿帮模式\n` +
          `- **可自然补充的高权重关键词**：${missing.join("、") || "已覆盖核心词"}\n` +
          `- **安全迁移思路**：保留你原文的真实公司、时间与数字，将动作主语前置，直接挂钩该岗核心 KPI（${preset.kpis.slice(0, 3).join(" / ")}）。`;
      }

      const tpl = (window.StudioTemplates && window.StudioTemplates.RESUME_TEMPLATES.find((t) => t.id === studioBridge.getProject().templateId)) || {};
      state.diffProposal = {
        elId: el.id,
        elName: el.name || "选中模块",
        beforeText,
        afterMd,
        afterHtml: markdownToCanvasModuleHTML(afterMd, tpl.accent || "#111111", tpl.hrColor || "#d1d5db", tpl.bulletColor || "#111111"),
      };
    } catch (err) {
      alert("生成 Diff 失败：" + err.message);
    } finally {
      state.loading = false;
      renderDrawer();
    }
  }

  // ===== Render AI Drawer =====
  function renderDrawer() {
    const drawer = document.getElementById("aiDrawer");
    if (!drawer) return;
    drawer.classList.toggle("open", state.open);
    if (!state.open) return;

    const selected = studioBridge ? studioBridge.getSelectedEl() : null;
    const statusDot = state.serverProxyReady
      ? `<span class="ai-badge ok">代理就绪</span>`
      : state.cfg.apiKey
      ? `<span class="ai-badge ok">已连 API</span>`
      : `<span class="ai-badge free">离线可用 · 可配 Key</span>`;

    let bodyHtml = "";

    // ===== TAB 1: JD Matcher + Built-in Big-Tech JD Library + Safe Reframing Diff =====
    if (state.tab === "jd") {
      const lib = (window.JDEngine && window.JDEngine.BIGTECH_JD_LIBRARY) || [];
      const evalRes =
        window.JDEngine && studioBridge
          ? window.JDEngine.evaluateResumeAgainstJD(studioBridge.getProject(), studioBridge.getCurrentPageIdx(), state.selectedJdId, state.customJdText)
          : null;
      const preset = evalRes ? evalRes.preset : lib[0];
      const scoreColor = evalRes && evalRes.total >= 80 ? "#10b981" : evalRes && evalRes.total >= 65 ? "#f59e0b" : "#ef4444";

      const optionsHtml = lib
        .map((j) => `<option value="${j.id}" ${j.id === state.selectedJdId ? "selected" : ""}>${esc(j.company)} · ${esc(j.role)}</option>`)
        .join("");

      const breakdownHtml = evalRes
        ? evalRes.breakdown
            .map((b) => {
              const pct = Math.round((b.score / b.max) * 100);
              return `
                <div class="jd-bar-row">
                  <div class="jd-bar-top"><span>${b.name}</span><b>${b.score}/${b.max}</b></div>
                  <div class="jd-bar-track"><div class="jd-bar-fill" style="width:${pct}%;"></div></div>
                </div>`;
            })
            .join("")
        : "";

      const hitChips = (evalRes ? evalRes.matchedKw.concat(evalRes.matchedTools) : [])
        .slice(0, 14)
        .map((k) => `<span class="kw-chip hit">✓ ${esc(k)}</span>`)
        .join("");
      const missChips = (evalRes ? evalRes.missingKw.concat(evalRes.missingTools) : [])
        .slice(0, 14)
        .map((k) => `<span class="kw-chip miss">＋ ${esc(k)}</span>`)
        .join("");

      const reframingHtml = preset
        ? preset.reframingMap
            .map(
              (r) => `
              <div class="reframe-card">
                <div class="rf-raw">原始经历：${esc(r.raw)}</div>
                <div class="rf-safe">✅ 安全迁移：${esc(r.safe)}</div>
                <div class="rf-red">⚠️ 防穿帮红线：${esc(r.redline)}</div>
              </div>`
            )
            .join("")
        : "";

      const diffHtml = state.diffProposal
        ? `
          <div class="diff-box">
            <div class="diff-head">
              <span>针对「${esc(state.diffProposal.elName)}」的 JD 对齐改写 Diff</span>
            </div>
            <div class="diff-pane after">${renderSimpleMarkdown(state.diffProposal.afterMd)}</div>
            <div class="diff-ops">
              <button class="ai-act-btn primary" id="btnAcceptDiff">✅ 采纳并写入画布</button>
              <button class="ai-act-btn" id="btnDiscardDiff">✕ 放弃</button>
            </div>
          </div>`
        : "";

      bodyHtml = `
        <div class="jd-scroll">
          <div class="field-group">
            <div class="sec-label" style="margin:0;">1. 内置大厂真实 JD 知识库（秒级对标）</div>
            <select class="f-select" id="jdPresetSelect">${optionsHtml}</select>
            <textarea class="ai-jd-input" id="customJdArea" rows="3" placeholder="可选：直接粘贴你看到的真实招聘 JD（系统将自动提取硬技能/KPI/动作词叠加匹配）">${esc(state.customJdText)}</textarea>
            <div style="font-size:11px;color:#6b7280;line-height:1.45;">
              <b>该岗核心 KPI：</b>${preset ? preset.kpis.map((k) => `<span class="kpi-pill">${esc(k)}</span>`).join(" ") : ""}
            </div>
          </div>

          <div class="audit-score-box" style="margin:0;">
            <div>
              <div style="font-size:12.5px;font-weight:700;color:#111827;">ATS 岗位匹配度评分</div>
              <div style="font-size:11px;color:#6b7280;margin-top:2px;">量化证据 ${evalRes ? evalRes.quantCount : 0} 处 · 离线零成本实时计算</div>
            </div>
            <div class="audit-score-num" style="color:${scoreColor};">${evalRes ? evalRes.total : 0}<span style="font-size:12px;">/100</span></div>
          </div>

          <div class="jd-bars">${breakdownHtml}</div>

          <div class="field-group">
            <div class="sec-label" style="margin:0;">🟢 已命中关键词 & 工具</div>
            <div class="kw-wrap">${hitChips || '<span style="font-size:11px;color:#9ca3af;">暂未命中</span>'}</div>
            <div class="sec-label" style="margin:4px 0 0;">🔴 缺失高权重词（优先自然植入真实经历）</div>
            <div class="kw-wrap">${missChips || '<span style="font-size:11px;color:#10b981;">核心词覆盖极佳！</span>'}</div>
          </div>

          <div class="field-group">
            <button class="tb-btn ai-cta" id="btnGenDiff" style="width:100%;justify-content:center;height:34px;" ${state.loading ? "disabled" : ""}>
              ${state.loading ? "正在对照 JD 生成防穿帮改写 Diff…" : `✨ 对照此 JD 精修当前模块（${selected && selected.type === "text" ? selected.name : "自动选首段经历"}）`}
            </button>
            ${diffHtml}
          </div>

          <div class="field-group">
            <div class="sec-label" style="margin:2px 0 0;">2. 校园/零散经历 → 大厂岗位「安全包装对照表」</div>
            ${reframingHtml}
          </div>
        </div>
      `;
    }

    // ===== TAB 2: 7-Stage Socratic Interview Chat =====
    else if (state.tab === "chat") {
      const msgHtml = state.messages
        .map((m, idx) => {
          const isUser = m.role === "user";
          const canWrite = !isUser && idx > 0 && (m.content.includes("## ") || m.content.includes("- "));
          return `
            <div class="ai-msg ${isUser ? "user" : "bot"}">
              <div class="ai-bubble">${renderSimpleMarkdown(m.content)}</div>
              ${
                canWrite
                  ? `<div class="ai-msg-actions">
                      <button class="ai-act-btn" data-write-new="${idx}">＋ 带横线插入画布</button>
                      ${selected && selected.type === "text" ? `<button class="ai-act-btn primary" data-write-sel="${idx}">⚡ 替换当前选中块</button>` : ""}
                    </div>`
                  : ""
              }
            </div>`;
        })
        .join("");

      bodyHtml = `
        <div class="ai-chips">
          <button class="ai-chip" data-quick="我想用 Resume-Craft 7阶段访谈法从0深挖一段经历，请先问我 3 个大白话问题。">① 从0逐段深挖</button>
          <button class="ai-chip" data-quick="请对照我选中的大厂岗位 JD，帮我把画布当前选中的模块改写成去 AI 味、带横线 Markdown 格式，严禁编造事实。">② 按 JD 精修选中块</button>
          <button class="ai-chip" data-quick="请结合我的整页简历和当前目标岗位 JD，写 1 段大气、零空话、含真实数据背书的两段式自我评价。">③ 生成定制自我评价</button>
          <button class="ai-chip" data-quick="请扮演该岗位的字节/大厂一面业务面试官，盯着我简历里最容易露馅的地方连续追问我，先抛出第 1 题。">④ 启动高压模拟面试</button>
        </div>
        <div class="ai-chat-log" id="aiChatLog">
          ${msgHtml}
          ${state.loading ? `<div class="ai-msg bot"><div class="ai-bubble">思考中，正在结合 JD 与画布简历分析…</div></div>` : ""}
        </div>
        <div class="ai-input-wrap">
          <textarea id="aiPromptInput" rows="2" placeholder="回答 AI 追问、粘贴经历素材或发指令（Enter 发送，Shift+Enter 换行）"></textarea>
          <button class="tb-btn primary" id="aiSendBtn" ${state.loading ? "disabled" : ""}>发送</button>
        </div>
      `;
    }

    // ===== TAB 3: Big-Tech Mock Interviewer + Anti-AI Audit + ATS Plain-Text Check =====
    else if (state.tab === "interview") {
      const preset = getActiveJdPreset();
      const report = runLocalCanvasAudit();
      const scoreColor = report.score >= 85 ? "#10b981" : report.score >= 70 ? "#f59e0b" : "#ef4444";
      const atsPlain =
        window.JDEngine && studioBridge
          ? window.JDEngine.extractPlainFromProject(studioBridge.getProject(), studioBridge.getCurrentPageIdx())
          : "";

      const grillHtml = preset
        ? preset.grillQuestions
            .map(
              (q, i) => `
              <div class="reframe-card">
                <div style="font-size:12px;font-weight:700;color:#111827;margin-bottom:4px;">Q${i + 1}. ${esc(q)}</div>
                <button class="ai-act-btn primary" data-ask-grill="${i}">在对话中模拟作答 & 获取防穿帮话术</button>
              </div>`
            )
            .join("")
        : "";

      const auditHtml = report.issues.length
        ? report.issues
            .map(
              (iss, i) => `
              <div class="audit-card ${iss.level}">
                <div class="audit-head">
                  <span class="audit-tag">${iss.level === "error" ? "严重" : "建议"}</span>
                  <span class="audit-el">${esc(iss.elName)}</span>
                </div>
                <div class="audit-title">${esc(iss.title)}</div>
                <div class="audit-tip">${esc(iss.tip)}</div>
                <div class="audit-ops">
                  ${iss.elId ? `<button class="ai-act-btn" data-locate="${iss.elId}">定位图层</button>` : ""}
                  <button class="ai-act-btn primary" data-fix-idx="${i}">✨ AI 精修</button>
                </div>
              </div>`
            )
            .join("")
        : `<div class="audit-pass">🎉 当前画布未检出 AI 黑话、被动句式或单页溢出！</div>`;

      bodyHtml = `
        <div class="jd-scroll">
          <div class="audit-score-box" style="margin:0;">
            <div>
              <div style="font-size:12.5px;font-weight:700;">去 AI 味 & 排版体检分</div>
              <div style="font-size:11px;color:#6b7280;">本地秒扫黑话 / 被动句 / 单页红线</div>
            </div>
            <div class="audit-score-num" style="color:${scoreColor};">${report.score}<span style="font-size:12px;">/100</span></div>
          </div>

          ${auditHtml}

          <div class="field-group" style="margin-top:4px;">
            <div class="sec-label" style="margin:0;">大厂一面高压模拟拷问（${preset ? esc(preset.role) : ""}）</div>
            ${grillHtml}
          </div>

          <div class="field-group" style="margin-top:4px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span class="sec-label" style="margin:0;">ATS 机筛纯文本视图（检验 PDF 可读性）</span>
              <button class="ai-act-btn" id="btnToggleAts">${state.showAtsPlain ? "收起" : "展开查看"}</button>
            </div>
            ${state.showAtsPlain ? `<pre class="ats-preview">${esc(atsPlain)}</pre>` : ""}
          </div>
        </div>
      `;
    }

    // ===== TAB 4: API & Commercialization =====
    else {
      bodyHtml = `
        <div class="ai-cfg-box">
          <div class="plan-card">
            <div class="plan-head"><span>免费画布引流 → AI 精修变现</span><span class="brand-pill" style="background:#165DFF;">Freemium</span></div>
            <div class="plan-row"><span>自由画布 / 8套简历模板 / PPT / 纯矢量 PDF / 离线ATS打分</span><b style="color:#10b981;">永久免费</b></div>
            <div class="plan-row"><span>AI 逐段访谈 / JD Diff 精修 / 大厂高压模拟面试</span><b style="color:#165DFF;">按次/买断解锁</b></div>
            <div style="font-size:11px;color:#6b7280;margin-top:6px;line-height:1.5;">
              单份深度多轮改简历 Token 成本约 ¥0.15–¥0.50（DeepSeek / Gemini）；上线商业化时接 Cloudflare Workers + D1 按次点数即可。
            </div>
          </div>
          <label class="f-box">API Base URL（支持 DeepSeek / OpenAI / 硅基流动 / 中转）
            <input class="f-input" id="cfgBaseUrl" value="${esc(state.cfg.baseUrl)}" placeholder="https://api.deepseek.com/v1" />
          </label>
          <label class="f-box">模型名称（Model）
            <input class="f-input" id="cfgModel" value="${esc(state.cfg.model)}" placeholder="deepseek-chat / gpt-4o-mini" />
          </label>
          <label class="f-box">API Key（仅存本机 localStorage）
            <input class="f-input" id="cfgApiKey" type="password" value="${esc(state.cfg.apiKey)}" placeholder="sk-..." />
          </label>
          <button class="tb-btn primary" id="btnSaveAiCfg" style="width:100%;justify-content:center;height:34px;">保存 API 配置</button>
          <div style="font-size:11px;color:#6b7280;line-height:1.55;">
            <b>本地无跨域代理用法：</b><br/>
            <code>DEEPSEEK_API_KEY=sk-xxx python3 scripts/serve_editor.py --data ... --serve</code>
          </div>
        </div>
      `;
    }

    drawer.innerHTML = `
      <div class="ai-header">
        <div>
          <div style="font-size:13.5px;font-weight:700;display:flex;align-items:center;gap:6px;">
            ✨ AI 简历精修 & JD 匹配 ${statusDot}
          </div>
          <div style="font-size:11px;color:#6b7280;margin-top:2px;">内置大厂 JD 库 · 安全迁移包装 · 模拟拷问</div>
        </div>
        <button class="tb-btn" id="aiCloseBtn" title="收起抽屉">✕</button>
      </div>
      <div class="ai-tabs">
        <button class="ai-tab ${state.tab === "jd" ? "active" : ""}" data-aitab="jd">JD 匹配包装</button>
        <button class="ai-tab ${state.tab === "chat" ? "active" : ""}" data-aitab="chat">逐段访谈</button>
        <button class="ai-tab ${state.tab === "interview" ? "active" : ""}" data-aitab="interview">面试 & 体检</button>
        <button class="ai-tab ${state.tab === "config" ? "active" : ""}" data-aitab="config">API 配置</button>
      </div>
      <div class="ai-body">${bodyHtml}</div>
    `;

    // Bind Header & Tabs
    document.getElementById("aiCloseBtn").onclick = () => { state.open = false; renderDrawer(); };
    drawer.querySelectorAll("[data-aitab]").forEach((b) => {
      b.onclick = () => { state.tab = b.dataset.aitab; renderDrawer(); };
    });

    if (state.tab === "jd") {
      document.getElementById("jdPresetSelect").onchange = (e) => {
        state.selectedJdId = e.target.value;
        state.diffProposal = null;
        renderDrawer();
      };
      document.getElementById("customJdArea").onchange = (e) => {
        state.customJdText = e.target.value;
        renderDrawer();
      };
      document.getElementById("btnGenDiff").onclick = generateDiffForSelected;
      const acc = document.getElementById("btnAcceptDiff");
      if (acc) {
        acc.onclick = () => {
          if (state.diffProposal && studioBridge) {
            studioBridge.updateElHtml(state.diffProposal.elId, state.diffProposal.afterHtml, true);
            state.diffProposal = null;
            renderDrawer();
          }
        };
      }
      const disc = document.getElementById("btnDiscardDiff");
      if (disc) disc.onclick = () => { state.diffProposal = null; renderDrawer(); };
    } else if (state.tab === "chat") {
      const log = document.getElementById("aiChatLog");
      if (log) log.scrollTop = log.scrollHeight;
      drawer.querySelectorAll("[data-quick]").forEach((ch) => {
        ch.onclick = () => callLLMChat(ch.dataset.quick);
      });
      const input = document.getElementById("aiPromptInput");
      const send = () => {
        const txt = input.value.trim();
        if (!txt || state.loading) return;
        input.value = "";
        callLLMChat(txt);
      };
      document.getElementById("aiSendBtn").onclick = send;
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
      });
      drawer.querySelectorAll("[data-write-new]").forEach((btn) => {
        btn.onclick = () => {
          const msg = state.messages[Number(btn.dataset.writeNew)];
          if (!msg || !studioBridge) return;
          studioBridge.insertFormattedModule("AI 生成模块", markdownToCanvasModuleHTML(msg.content));
        };
      });
      drawer.querySelectorAll("[data-write-sel]").forEach((btn) => {
        btn.onclick = () => {
          const msg = state.messages[Number(btn.dataset.writeSel)];
          const sel = studioBridge && studioBridge.getSelectedEl();
          if (!msg || !sel) return;
          studioBridge.updateElHtml(sel.id, markdownToCanvasModuleHTML(msg.content), true);
        };
      });
    } else if (state.tab === "interview") {
      const report = runLocalCanvasAudit();
      const preset = getActiveJdPreset();
      drawer.querySelectorAll("[data-locate]").forEach((btn) => {
        btn.onclick = () => studioBridge && studioBridge.selectEl(btn.dataset.locate);
      });
      drawer.querySelectorAll("[data-fix-idx]").forEach((btn) => {
        btn.onclick = () => {
          const iss = report.issues[Number(btn.dataset.fixIdx)];
          if (!iss) return;
          if (iss.elId && studioBridge) studioBridge.selectEl(iss.elId);
          state.tab = "chat";
          renderDrawer();
          callLLMChat(iss.prompt);
        };
      });
      drawer.querySelectorAll("[data-ask-grill]").forEach((btn) => {
        btn.onclick = () => {
          const q = preset && preset.grillQuestions[Number(btn.dataset.askGrill)];
          if (!q) return;
          state.tab = "chat";
          renderDrawer();
          callLLMChat(`大厂面试官问我这个问题：「${q}」。请结合我的简历给出 3 步防穿帮答题结构，然后再追问我一个更刁钻的二面问题。`);
        };
      });
      const togAts = document.getElementById("btnToggleAts");
      if (togAts) togAts.onclick = () => { state.showAtsPlain = !state.showAtsPlain; renderDrawer(); };
    } else {
      document.getElementById("btnSaveAiCfg").onclick = () => {
        state.cfg.baseUrl = document.getElementById("cfgBaseUrl").value.trim() || "https://api.deepseek.com/v1";
        state.cfg.model = document.getElementById("cfgModel").value.trim() || "deepseek-chat";
        state.cfg.apiKey = document.getElementById("cfgApiKey").value.trim();
        saveConfig();
        alert("API 配置已保存到本机浏览器！");
        renderDrawer();
      };
    }
  }

  async function init(bridge) {
    studioBridge = bridge;
    if (location.protocol.startsWith("http")) {
      try {
        const r = await fetch("/api/ai/status");
        if (r.ok) state.serverProxyReady = Boolean((await r.json()).configured);
      } catch (e) {}
    }
  }

  global.AICopilot = {
    init,
    toggle: (forceOpen) => {
      state.open = forceOpen != null ? forceOpen : !state.open;
      renderDrawer();
    },
    openTab: (tabName) => {
      state.open = true;
      state.tab = tabName;
      renderDrawer();
    },
    openWithJob: (job) => {
      state.open = true;
      state.tab = "jd";
      if (job.bestJdId) state.selectedJdId = job.bestJdId;
      state.customJdText = `【${job.company}｜${job.nature}｜${job.batch}｜${job.city}】\n行业：${job.industry}\n招聘岗位：${job.roles}${job.code ? `\n内推码：${job.code}` : ""}`;
      state.diffProposal = null;
      renderDrawer();
    },
    openAudit: () => {
      state.open = true;
      state.tab = "interview";
      renderDrawer();
    },
    renderIfOpen: () => { if (state.open) renderDrawer(); },
  };
})(window);
