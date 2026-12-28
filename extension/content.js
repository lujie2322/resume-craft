/**
 * Resume-Craft v2.0 Dual-Core Content Script
 *  Mode A (ATS Portals): Multi-Variant Autofill + Multi-Experience Loop + AntD/Element Custom Select
 *                        + Inline Open-Question AI Answerer + Live SMS/Email OTP
 *  Mode B (BOSS / Liepin / Shixiseng): Zero-Scrape XHR Hook + Risk Radar + Personalized Hook Greeting
 *                        + Chat Quick-Reply Bar + Unified Apply Queue Logging
 *  Mode C (Xiaohongshu / Nowcoder / WeChat / Any Web): 1-Click Smart Web Clipper
 *
 * Strictly Human-in-the-Loop: NEVER auto-clicks final submit buttons and NEVER touches CAPTCHAs.
 */
(function () {
  if (window.__RC_AUTOFILL_INJECTED__) return;
  window.__RC_AUTOFILL_INJECTED__ = true;

  const isLocalRC =
    (location.hostname === "127.0.0.1" || location.hostname === "localhost") &&
    !location.pathname.startsWith("/apply");
  if (isLocalRC) return;

  const hostLower = location.hostname.toLowerCase();
  const isBossSite = /(zhipin\.com|liepin\.com|shixiseng\.com|lagou\.com)/i.test(hostLower);
  const isClipOnlySite = /(xiaohongshu\.com|nowcoder\.com|mp\.weixin\.qq\.com)/i.test(hostLower);

  let currentVariant = "auto";
  let lastProfile = null;
  let capturedBossJobs = [];
  let bossScoredList = [];
  let bossCandidates = [];
  let bossCandidateIdx = 0;
  let activeBossJob = null;

  function sendBg(payload) {
    return new Promise((resolve) => {
      chrome.runtime.sendMessage(payload, (resp) => {
        if (chrome.runtime.lastError) {
          resolve({ ok: false, error: chrome.runtime.lastError.message });
        } else {
          resolve(resp || { ok: false, error: "无响应" });
        }
      });
    });
  }

  // Receive passive XHR captures from boss_hook.js (MAIN world)
  window.addEventListener("message", (ev) => {
    if (ev.source !== window || !ev.data || ev.data.source !== "RC_BOSS_HOOK") return;
    const incoming = Array.isArray(ev.data.jobs) ? ev.data.jobs : [];
    if (!incoming.length) return;
    const seen = new Set(capturedBossJobs.map((x) => x.id));
    for (const j of incoming) {
      if (j && j.id && !seen.has(j.id)) {
        seen.add(j.id);
        capturedBossJobs.unshift(j);
      }
    }
    capturedBossJobs = capturedBossJobs.slice(0, 60);
    updateBossCaptureHint();
  });

  // ===== React / Vue / ContentEditable Native Value Setter =====
  function setNativeValue(el, value) {
    if (!el || value === undefined || value === null || value === "") return false;
    const strVal = String(value);

    if (el.isContentEditable) {
      el.focus();
      try {
        document.execCommand("selectAll", false, null);
        document.execCommand("insertText", false, strVal);
      } catch (_) {
        el.innerText = strVal;
      }
      el.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    }

    const tag = (el.tagName || "").toLowerCase();
    if (tag === "select") {
      const opts = Array.from(el.options || []);
      const hit =
        opts.find((o) => o.value === strVal || o.text.trim() === strVal) ||
        opts.find((o) => o.text.includes(strVal) || strVal.includes(o.text.trim()));
      if (!hit) return false;
      el.value = hit.value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      return true;
    }

    const proto = tag === "textarea" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const desc = Object.getOwnPropertyDescriptor(proto, "value");
    el.focus();
    if (desc && typeof desc.set === "function") {
      desc.set.call(el, strVal);
    } else {
      el.value = strVal;
    }
    try {
      el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: strVal }));
    } catch (_) {
      el.dispatchEvent(new Event("input", { bubbles: true }));
    }
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
    return true;
  }

  function highlightEl(el, status) {
    if (!el || !el.style) return;
    if (status === "filled") {
      el.style.outline = "2px solid #10b981";
      el.style.outlineOffset = "1px";
      el.style.backgroundColor = "#f0fdf4";
    } else if (status === "review") {
      el.style.outline = "2px dashed #f59e0b";
      el.style.outlineOffset = "1px";
      el.style.backgroundColor = "#fffbeb";
    }
  }

  function isVisible(el) {
    if (!el || el.disabled || el.type === "hidden" || el.type === "file" || el.type === "submit" || el.type === "button") {
      return false;
    }
    const st = window.getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden" || st.opacity === "0") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 12 && rect.height > 12;
  }

  function getFieldContext(el) {
    const parts = [];
    if (el.getAttribute("data-rc-field")) parts.push(el.getAttribute("data-rc-field"));
    if (el.getAttribute("aria-label")) parts.push(el.getAttribute("aria-label"));
    if (el.placeholder) parts.push(el.placeholder);
    if (el.name) parts.push(el.name);
    if (el.id) parts.push(el.id);

    if (el.id) {
      try {
        const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
        if (lbl) parts.push(lbl.innerText || lbl.textContent || "");
      } catch (_) {}
    }

    const wrapLabel = el.closest("label");
    if (wrapLabel) parts.push(wrapLabel.innerText || "");

    let cur = el.parentElement;
    for (let depth = 0; depth < 4 && cur; depth++) {
      const lblNode = cur.querySelector(
        "label, .ant-form-item-label, .el-form-item__label, .field-label, .form-label, [class*='label'], [class*='title']"
      );
      if (lblNode && !lblNode.contains(el)) {
        const txt = (lblNode.innerText || "").trim();
        if (txt && txt.length <= 46) {
          parts.push(txt);
          break;
        }
      }
      const prev = cur.previousElementSibling;
      if (prev) {
        const ptxt = (prev.innerText || "").trim();
        if (ptxt && ptxt.length <= 36) parts.push(ptxt);
      }
      cur = cur.parentElement;
    }
    return parts.join(" ").replace(/\s+/g, " ").trim().toLowerCase();
  }

  // ===== Ant Design / Element UI Custom Dropdown Simulator =====
  async function tryFillCustomDropdown(el, targetValue) {
    if (!targetValue) return false;
    const valStr = String(targetValue).trim();
    const trigger = el.closest(".ant-select, .el-select, [role='combobox']") || el;
    try {
      trigger.click();
      await new Promise((r) => setTimeout(r, 180));
      const optionSelectors = [
        ".ant-select-item-option",
        ".el-select-dropdown__item",
        "[role='option']",
        ".atsx-select-item",
        "li.dropdown-item",
      ].join(",");
      const opts = Array.from(document.querySelectorAll(optionSelectors)).filter((node) => {
        const st = getComputedStyle(node);
        return st.display !== "none" && st.visibility !== "hidden" && node.getBoundingClientRect().height > 0;
      });
      const hit =
        opts.find((o) => (o.innerText || "").trim() === valStr) ||
        opts.find((o) => {
          const t = (o.innerText || "").trim();
          return t && (t.includes(valStr) || valStr.includes(t));
        });
      if (hit) {
        hit.click();
        await new Promise((r) => setTimeout(r, 80));
        return true;
      }
      // Close popup politely via Escape if unmatched
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    } catch (_) {}
    return false;
  }

  // ===== Multi-Experience & Multi-Project Dynamic Matchers =====
  function buildMatchers(prof, counters) {
    const b = prof.basics || {};
    const e = prof.education || {};
    const exps = prof.experiences || [];
    const projs = prof.projects || [];
    const qa = prof.qaBank || [];
    const findQa = (rx) => {
      const hit = qa.find((x) => rx.test(x.q || ""));
      return hit ? hit.a : "";
    };
    const nextExp = (field) => {
      const i = counters[`exp_${field}`] || 0;
      const item = exps[i] || exps[0] || {};
      counters[`exp_${field}`] = i + 1;
      return item[field] || "";
    };
    const nextProj = (field) => {
      const i = counters[`proj_${field}`] || 0;
      const item = projs[i] || projs[0] || {};
      counters[`proj_${field}`] = i + 1;
      return item[field] || "";
    };

    return [
      { key: "name", rx: /姓名|真实姓名|full\s*name|your\s*name|\bname\b/, val: () => b.name, deny: /公司|学校|院校|专业|项目|紧急|联系人|推荐人|company|school/ },
      { key: "phone", rx: /手机|联系电话|电话号码|移动电话|mobile|phone|tel/, val: () => b.phone, deny: /紧急|固定|座机|推荐人|验证码|code|otp/ },
      { key: "email", rx: /邮箱|电子邮箱|email|e-mail|mail/, val: () => b.email, deny: /验证码|code|otp|推荐人/ },
      { key: "gender", rx: /性别|gender|sex/, val: () => b.gender },
      { key: "political", rx: /政治面貌|political/, val: () => b.politicalStatus },
      { key: "birth", rx: /出生日期|生日|birth/, val: () => b.birthDate },
      { key: "idCard", rx: /身份证|证件号|id\s*card|id\s*number/, val: () => b.idCard },
      { key: "wechat", rx: /微信|wechat/, val: () => b.wechat },
      { key: "city", rx: /现居|所在城市|目前所在|current\s*city/, val: () => b.currentCity },
      { key: "expectedCity", rx: /意向城市|期望地点|工作地点|意向地点|preferred\s*city/, val: () => b.expectedCities },
      { key: "salary", rx: /期望薪资|预期薪资|salary/, val: () => b.expectedSalary || findQa(/薪资/) },
      { key: "available", rx: /到岗|入职时间|实习时长|出勤|available/, val: () => b.availableDate || findQa(/到岗|时长/) },
      { key: "portfolio", rx: /作品集|个人主页|github|blog|portfolio|网站/, val: () => b.portfolioUrl },
      { key: "school", rx: /毕业院校|学校名称|就读学校|高校|大学|school|university|college/, val: () => e.school, deny: /学院|专业|起止|时间/ },
      { key: "college", rx: /学院|院系|faculty|department/, val: () => e.college, deny: /学校|公司|部门/ },
      { key: "major", rx: /专业名称|所学专业|主修专业|\b专业\b|major/, val: () => e.major, deny: /技能|排名/ },
      { key: "degree", rx: /最高学历|\b学历\b|学位|degree|education\s*level/, val: () => e.degree },
      { key: "gpa", rx: /gpa|绩点|平均分/, val: () => e.gpa },
      { key: "rank", rx: /排名|rank/, val: () => e.rank },
      { key: "honors", rx: /获奖|荣誉|奖学金|honor|award/, val: () => e.honors },
      { key: "eduStart", rx: /入学时间|开始时间|start\s*date/, val: () => e.startDate, allowOnlyIf: /教育|学校|入学|edu/ },
      { key: "eduEnd", rx: /毕业时间|结束时间|graduation|end\s*date/, val: () => e.endDate, allowOnlyIf: /教育|学校|毕业|edu/ },
      { key: "expOrg", rx: /实习公司|公司名称|单位名称|组织名称|company|employer/, val: () => nextExp("org") },
      { key: "expRole", rx: /实习岗位|担任职位|职位名称|岗位名称|job\s*title|position/, val: () => nextExp("role") },
      { key: "expDesc", rx: /实习描述|工作内容|工作职责|实习经历|experience|responsibilities/, val: () => nextExp("description") },
      { key: "projName", rx: /项目名称|project\s*name/, val: () => nextProj("org") },
      { key: "projRole", rx: /项目角色|项目职务/, val: () => nextProj("role") },
      { key: "projDesc", rx: /项目描述|项目经历|项目职责|project\s*desc/, val: () => nextProj("description") },
      { key: "skills", rx: /专业技能|个人技能|技能特长|skill/, val: () => prof.skills },
      { key: "selfIntro", rx: /自我评价|个人简介|个人总结|个人优势|self\s*intro|summary|about\s*me/, val: () => prof.selfIntro || findQa(/优势/) },
      { key: "adjust", rx: /调剂|服从分配/, val: () => findQa(/调剂/) },
      { key: "source", rx: /招聘渠道|信息来源|得知.*招聘/, val: () => findQa(/渠道|来源/) },
    ];
  }

  // Inject subtle inline "✨ AI答" buttons beside open-ended question textareas
  function attachOpenQuestionButtons() {
    const areas = Array.from(document.querySelectorAll("textarea")).filter(isVisible);
    let added = 0;
    for (const ta of areas) {
      if (ta.dataset.rcQaBound) continue;
      const ctx = getFieldContext(ta);
      if (!/为什么|原因|动机|成就|困难|挑战|团队|规划|评价|优势|补充|问题|陈述|说明|看法|理解|经历/i.test(ctx)) continue;
      ta.dataset.rcQaBound = "1";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "✨ 用真实经历生成回答";
      btn.style.cssText =
        "margin-top:4px;margin-bottom:4px;padding:3px 9px;border-radius:6px;border:1px solid #bfdbfe;" +
        "background:#eff6ff;color:#1d4ed8;font-size:11.5px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:4px;";
      btn.onclick = async () => {
        btn.disabled = true;
        btn.textContent = "生成中…";
        const company = document.title.split(/[-–—|·_]/)[0].trim().slice(0, 28);
        const resp = await sendBg({
          type: "RC_ANSWER_QUESTION",
          question: ctx.slice(0, 140),
          company,
          role: document.title.slice(0, 60),
          saveToBank: true,
        });
        if (resp && resp.ok && resp.answer) {
          setNativeValue(ta, resp.answer);
          highlightEl(ta, "filled");
          btn.textContent = resp.source === "qaBank" ? "✅ 已复用问答库" : "✅ 已生成并入问答库";
        } else {
          btn.textContent = "⚠️ 请启动本地工作台";
        }
        btn.disabled = false;
      };
      ta.insertAdjacentElement("afterend", btn);
      added++;
    }
    return added;
  }

  async function runExpandNextExperience() {
    const btns = Array.from(document.querySelectorAll("button, a, span, div")).filter((el) => {
      if (el.children.length > 2) return false;
      const txt = (el.innerText || "").trim();
      return /^(?:\+|＋)?\s*(?:添加|新增)(?:一段)?(?:实习|工作|项目|教育)经历?$/.test(txt) && isVisible(el);
    });
    if (!btns.length) {
      setStatus("当前页面未发现「+ 添加实习/项目经历」按钮。", "warn");
      return;
    }
    btns[0].click();
    setStatus(`已点击「${(btns[0].innerText || "").trim()}」，0.6 秒后自动续填全部段落…`, "info");
    setTimeout(() => runAutofill(currentVariant), 650);
  }

  async function runAutofill(variantOverride) {
    const useVar = variantOverride || currentVariant || "auto";
    setStatus("正在按赛道版本匹配档案…", "info");
    const pageCtx = `${document.title} ${(document.querySelector("h1,h2") || {}).innerText || ""}`;
    const resp = await sendBg({ type: "RC_GET_PROFILE", variant: useVar, context: pageCtx });
    if (!resp.ok || !resp.profile) {
      setStatus(resp.error || "读取档案失败", "err");
      return { ok: false, error: resp.error };
    }
    lastProfile = resp.profile;
    updateVariantMeta(resp.profile);

    const counters = {};
    const matchers = buildMatchers(resp.profile, counters);
    const controls = Array.from(document.querySelectorAll("input, textarea, select")).filter(isVisible);

    let filled = 0;
    let dropdownFilled = 0;
    let review = 0;

    for (const el of controls) {
      const type = (el.type || "").toLowerCase();
      if (type === "password" || type === "checkbox" || type === "radio") continue;

      const ctx = getFieldContext(el);
      if (!ctx) continue;
      if (/验证码|图形码|滑块|captcha|verify\s*code|\botp\b/i.test(ctx)) continue;

      let matchedVal = "";
      for (const m of matchers) {
        if (m.deny && m.deny.test(ctx)) continue;
        if (m.allowOnlyIf && !m.allowOnlyIf.test(ctx)) continue;
        if (m.rx.test(ctx)) {
          matchedVal = typeof m.val === "function" ? m.val() : m.val;
          break;
        }
      }

      if (el.readOnly) {
        if (!el.value && matchedVal && (el.closest(".ant-select, .el-select, [role='combobox']") || /学历|性别|政治|城市|degree|gender/i.test(ctx))) {
          const okDrop = await tryFillCustomDropdown(el, matchedVal);
          if (okDrop) {
            highlightEl(el, "filled");
            dropdownFilled++;
            filled++;
            continue;
          }
        }
        if (!el.value && /日期|时间|城市|学历|毕业|性别|date|city|degree/i.test(ctx)) {
          highlightEl(el, "review");
          review++;
        }
        continue;
      }

      if (matchedVal && setNativeValue(el, matchedVal)) {
        highlightEl(el, "filled");
        filled++;
      }
    }

    const genderVal = (resp.profile.basics || {}).gender;
    if (genderVal) {
      const radios = Array.from(document.querySelectorAll('input[type="radio"]'));
      for (const r of radios) {
        const lblTxt = ((r.closest("label") && r.closest("label").innerText) || r.value || "").trim();
        if (lblTxt === genderVal) {
          r.click();
          filled++;
          break;
        }
      }
    }

    const qaBtns = attachOpenQuestionButtons();
    const av = resp.profile.activeVariant || {};
    const msg =
      filled > 0
        ? `[${av.badge || "通用"}] 已填 ${filled} 项${dropdownFilled ? `（含${dropdownFilled}个自定义下拉）` : ""}${review ? `，${review} 项橙框核对` : ""}${qaBtns ? ` · 已为 ${qaBtns} 道简答题挂载 AI 按钮` : ""}`
        : `未匹配到可填字段（如为多步表单请先切到填写页再点）`;
    setStatus(msg, filled > 0 ? "ok" : "warn");
    return { ok: true, filled, review, message: msg };
  }

  function findOtpInput() {
    const active = document.activeElement;
    if (active && active.tagName === "INPUT" && isVisible(active) && active.type !== "password") {
      const actCtx = getFieldContext(active);
      if (/验证码|校验码|动态码|短信码|邮箱码|code|otp|pin|verify/i.test(actCtx) || !active.value) {
        return active;
      }
    }
    const inputs = Array.from(document.querySelectorAll("input")).filter(isVisible);
    return (
      inputs.find((el) => {
        if (["password", "checkbox", "radio", "email", "file"].includes((el.type || "").toLowerCase())) return false;
        const ctx = getFieldContext(el);
        return !/图形|图片|滑动|captcha/i.test(ctx) && /验证码|校验码|动态码|短信|邮箱验证|verification|verify\s*code|\botp\b|\bcode\b/i.test(ctx);
      }) || null
    );
  }

  async function runFetchOtp(channel = "any") {
    setStatus("正在从本机拉取最新验证码…", "info");
    const resp = await sendBg({ type: "RC_GET_OTP", channel });
    if (!resp.ok || !resp.data) {
      setStatus("未连上本机服务（请确认 serve_editor.py 已运行）", "err");
      return { ok: false, error: resp.error };
    }
    const latest = resp.data.latest;
    if (!latest || !latest.code) {
      setStatus("暂未收到新验证码，收到短信/邮件后再点一次", "warn");
      return { ok: false, error: "暂无新验证码" };
    }
    const code = latest.code;
    const chLabel = latest.channel === "email" ? "邮箱" : "短信";
    try { await navigator.clipboard.writeText(code); } catch (_) {}
    const target = findOtpInput();
    if (target) {
      setNativeValue(target, code);
      highlightEl(target, "filled");
      const msg = `已填入${chLabel}码 ${code}（${latest.brand || "本机"} · ${latest.timeStr}）`;
      setStatus(msg, "ok");
      return { ok: true, code, inserted: true, message: msg };
    }
    const msg = `已复制${chLabel}码 ${code} 到剪贴板（点一下验证码框粘贴）`;
    setStatus(msg, "ok");
    return { ok: true, code, inserted: false, message: msg };
  }

  async function runMarkApplied() {
    const company = document.title.split(/[-–—|·_]/)[0].trim().slice(0, 32) || location.hostname;
    const av = (lastProfile && lastProfile.activeVariant) || {};
    const resp = await sendBg({
      type: "RC_MARK_APPLIED",
      company,
      title: document.title.slice(0, 80),
      url: location.href,
      variantId: av.id || currentVariant,
      variantName: av.name || "",
      source: isBossSite ? "BOSS直聘" : "官网网申",
    });
    setStatus(resp.ok ? `✅ 已记录「${company}」（${av.badge || "通用版"}）到投递追踪` : "同步失败：请启动本机工作台", resp.ok ? "ok" : "err");
  }

  // ===== BOSS / Liepin / Shixiseng Copilot Helpers =====
  function scrapeBossDomJobs() {
    const found = [];
    // 1. Detail view / split view right pane on BOSS Zhipin
    const detailTitle = (document.querySelector(".job-detail-box .job-name, .info-primary .name h1, .job-title, h1") || {}).innerText || "";
    const detailComp = (document.querySelector(".company-info .company-name, .sider-company .company-info a, .boss-info-attr, .company-name") || {}).innerText || "";
    const detailSalary = (document.querySelector(".job-detail-box .salary, .info-primary .salary") || {}).innerText || "";
    const detailHr = (document.querySelector(".boss-info-attr, .job-boss-info .name, .boss-name") || {}).innerText || "";
    const detailActive = (document.querySelector(".boss-active-time, .boss-online-tag, [class*='active-time']") || {}).innerText || "";
    const detailJd = (document.querySelector(".job-detail-body .desc, .job-sec-text, .job-detail-section .desc") || {}).innerText || "";
    if (detailTitle.trim() && detailTitle.trim().length <= 45) {
      found.push({
        id: `dom_detail_${location.pathname}`,
        title: detailTitle.trim(),
        company: detailComp.trim().split(/\n/)[0] || document.title.split(/[-_]/)[0].trim(),
        salary: detailSalary.trim(),
        city: ((document.querySelector(".job-area, .text-city") || {}).innerText || "").trim(),
        hrName: detailHr.trim().split(/\s+/)[0] || "",
        hrTitle: detailHr.trim(),
        activeStatus: detailActive.trim(),
        jd: detailJd.trim().slice(0, 1200),
        url: location.href,
      });
    }

    // 2. Job cards in search list
    const cards = Array.from(document.querySelectorAll(".job-card-wrapper, .job-card-box, .job-list-box li, .job-detail-box")).slice(0, 25);
    for (const c of cards) {
      const t = ((c.querySelector(".job-name, .job-title") || {}).innerText || "").trim();
      const comp = ((c.querySelector(".company-name, .boss-name") || {}).innerText || "").trim();
      if (!t || !comp) continue;
      const sal = ((c.querySelector(".salary, .job-salary") || {}).innerText || "").trim();
      const area = ((c.querySelector(".job-area, .company-location") || {}).innerText || "").trim();
      const active = ((c.querySelector(".boss-online-icon, .boss-active-time") || {}).innerText || "").trim();
      const linkEl = c.querySelector("a[href*='job_detail']") || c.querySelector("a");
      found.push({
        id: `dom_${comp}_${t}`,
        title: t,
        company: comp,
        salary: sal,
        city: area.split("·")[0].trim(),
        hrName: "",
        hrTitle: "",
        activeStatus: active || (c.querySelector(".boss-online-icon") ? "刚刚活跃" : ""),
        jd: "",
        url: linkEl ? linkEl.href : location.href,
      });
    }
    return found;
  }

  async function runBossRadarScan() {
    setStatus("正在对本页岗位做活跃度与排雷评分…", "info");
    const domJobs = scrapeBossDomJobs();
    const mergedMap = new Map();
    for (const j of [...domJobs, ...capturedBossJobs]) {
      const key = `${j.company}_${j.title}`;
      if (!mergedMap.has(key)) mergedMap.set(key, j);
      else if (j.jd && !mergedMap.get(key).jd) mergedMap.set(key, { ...mergedMap.get(key), ...j });
    }
    const jobs = Array.from(mergedMap.values()).slice(0, 25);
    if (!jobs.length) {
      setStatus("暂未捕获到岗位卡片：请滚动一下列表页或点开右侧职位详情后再点「扫描本页」。", "warn");
      return;
    }
    const resp = await sendBg({ type: "RC_BOSS_SCORE", payload: { jobs } });
    if (!resp.ok || !Array.isArray(resp.results)) {
      setStatus(resp.error || "排雷打分失败：请先启动本机 Resume-Craft 服务", "err");
      return;
    }
    bossScoredList = jobs
      .map((j, idx) => ({ ...j, eval: resp.results[idx] || { score: 50, verdict: "待评估", flags: [] } }))
      .sort((a, b) => (b.eval.score || 0) - (a.eval.score || 0));
    activeBossJob = bossScoredList[0];
    renderBossList();
    setStatus(`已扫描 ${bossScoredList.length} 个岗位：自动排雷并按回复率与匹配度排序完成。`, "ok");
  }

  async function runGenerateBossGreeting(job) {
    const target = job || activeBossJob || scrapeBossDomJobs()[0];
    if (!target) {
      setStatus("请先点「🔍 扫描并排雷本页岗位」或打开任意职位详情。", "warn");
      return;
    }
    activeBossJob = target;
    setStatus(`正在为「${target.company} · ${target.title}」生成定制钩子开场白…`, "info");
    const resp = await sendBg({
      type: "RC_BOSS_GREETING",
      payload: { job: target, variantId: currentVariant },
    });
    if (!resp.ok) {
      setStatus(resp.error || "生成失败，请确认本机服务已运行", "err");
      return;
    }
    bossCandidates = resp.candidates || [{ label: "定制版", text: resp.greeting }];
    bossCandidateIdx = 0;
    const ta = shadow.getElementById("rcBossMsg");
    if (ta) ta.value = bossCandidates[0].text;
    const pdfEl = shadow.getElementById("rcBossPdf");
    if (pdfEl) pdfEl.textContent = `推荐简历版本：${(resp.variant || {}).name || "自动"} · ${resp.recommendedPdfName || ""}`;
    setStatus(`已生成 ${bossCandidates.length} 版定制开场白（当前：${bossCandidates[0].label}），可一键填入聊天框。`, "ok");
  }

  function injectBossChatInput(text) {
    if (!text) return false;
    const candidates = [
      "#chat-input",
      ".chat-input",
      ".boss-chat-editor-input",
      "[contenteditable='true'].chat-input",
      "div[contenteditable='true']",
      "textarea[placeholder*='回复'], textarea[placeholder*='发消息'], textarea[placeholder*='沟通']",
    ];
    for (const sel of candidates) {
      const el = document.querySelector(sel);
      if (el && (el.isContentEditable || isVisible(el))) {
        setNativeValue(el, text);
        return true;
      }
    }
    return false;
  }

  async function runWebClip() {
    setStatus("正在智能解析并剪藏本页到 Resume-Craft…", "info");
    const sel = (window.getSelection && window.getSelection().toString()) || "";
    const text = (sel.trim() || (document.body ? document.body.innerText : "")).slice(0, 6000);
    const resp = await sendBg({
      type: "RC_WEB_CLIP",
      payload: {
        title: document.title,
        url: location.href,
        content: text,
        kind: "auto",
      },
    });
    if (resp && resp.ok) {
      const msg = `✅ 已剪藏「${resp.company}」→ ${resp.routedTarget}${resp.referralCode ? `（已抓内推码 ${resp.referralCode}）` : ""}`;
      setStatus(msg, "ok");
      return { ok: true, message: msg };
    }
    setStatus((resp && resp.error) || "剪藏失败：请确认本机工作台已启动", "err");
    return { ok: false, error: resp && resp.error };
  }

  // ===== Isolated Shadow DOM Floating Capsule v2.0 =====
  const host = document.createElement("div");
  host.id = "rc-autofill-host";
  host.style.cssText = "position:fixed;right:20px;bottom:20px;z-index:2147483647;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;";
  const shadow = host.attachShadow({ mode: "open" });

  const startCollapsed = isClipOnlySite;

  shadow.innerHTML = `
    <style>
      * { box-sizing: border-box; margin: 0; padding: 0; }
      .panel {
        width: ${isBossSite ? "336px" : "296px"};
        background: rgba(255, 255, 255, 0.97);
        backdrop-filter: blur(16px);
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        box-shadow: 0 16px 40px rgba(15, 23, 42, 0.18);
        overflow: hidden;
        color: #0f172a;
        font-size: 12.5px;
        display: ${startCollapsed ? "none" : "block"};
      }
      .head {
        display: flex; align-items: center; justify-content: space-between;
        padding: 10px 12px; background: #f8fafc; border-bottom: 1px solid #e2e8f0;
        cursor: move; user-select: none;
      }
      .brand { display: flex; align-items: center; gap: 7px; font-weight: 700; font-size: 13px; }
      .logo {
        width: 22px; height: 22px; border-radius: 6px;
        background: linear-gradient(135deg, #0f172a, #2563eb);
        color: #fff; font-size: 10px; font-weight: 800;
        display: inline-flex; align-items: center; justify-content: center;
      }
      .mini-btn {
        border: none; background: transparent; color: #64748b;
        cursor: pointer; font-size: 14px; width: 22px; height: 22px; border-radius: 6px;
      }
      .mini-btn:hover { background: #e2e8f0; color: #0f172a; }
      .tabs {
        display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px;
        padding: 7px 10px 0; background: #fff;
      }
      .tab {
        height: 26px; border: 1px solid transparent; border-radius: 7px;
        background: #f1f5f9; color: #64748b; font-size: 11.5px; font-weight: 600; cursor: pointer;
      }
      .tab.active { background: #0f172a; color: #fff; }
      .body { padding: 10px 12px 12px; display: flex; flex-direction: column; gap: 8px; }
      .pane { display: none; flex-direction: column; gap: 7px; }
      .pane.active { display: flex; }
      .sel, .ta {
        width: 100%; border-radius: 8px; border: 1px solid #cbd5e1;
        font-size: 12px; color: #0f172a; background: #fff; outline: none;
      }
      .sel { height: 30px; padding: 0 8px; }
      .ta { padding: 7px 9px; min-height: 76px; resize: vertical; line-height: 1.5; font-family: inherit; }
      .btn {
        width: 100%; height: 32px; border-radius: 8px; border: 1px solid #e2e8f0;
        background: #fff; color: #0f172a; font-size: 12px; font-weight: 600;
        cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 5px;
      }
      .btn:hover { background: #f1f5f9; border-color: #cbd5e1; }
      .btn-dark { background: #0f172a; color: #fff; border-color: #0f172a; }
      .btn-dark:hover { background: #1e293b; }
      .btn-blue { background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; }
      .btn-green { background: #ecfdf5; color: #047857; border-color: #a7f3d0; }
      .row { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
      .meta {
        font-size: 11px; color: #475569; background: #f8fafc;
        border: 1px dashed #cbd5e1; border-radius: 7px; padding: 5px 8px;
        display: flex; justify-content: space-between; align-items: center; gap: 6px;
      }
      .boss-list {
        max-height: 168px; overflow-y: auto; display: flex; flex-direction: column; gap: 5px;
      }
      .b-item {
        border: 1px solid #e2e8f0; border-radius: 8px; padding: 7px 8px; cursor: pointer;
        background: #fff; display: flex; flex-direction: column; gap: 3px;
      }
      .b-item:hover, .b-item.active { border-color: #2563eb; background: #f8fbff; }
      .b-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; font-weight: 600; }
      .b-score { font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 99px; }
      .b-score.hi { background: #ecfdf5; color: #047857; }
      .b-score.mid { background: #fffbeb; color: #b45309; }
      .b-score.lo { background: #fff1f2; color: #be123c; }
      .b-sub { font-size: 11px; color: #64748b; }
      .status {
        font-size: 11.5px; line-height: 1.48; padding: 7px 9px; border-radius: 8px;
        background: #f8fafc; color: #475569; border: 1px solid #e2e8f0;
      }
      .status.ok { background: #ecfdf5; color: #065f46; border-color: #a7f3d0; }
      .status.warn { background: #fffbeb; color: #92400e; border-color: #fde68a; }
      .status.err { background: #fff1f2; color: #9f1239; border-color: #fecdd3; }
      .foot { font-size: 10.5px; color: #94a3b8; text-align: center; }
      .fab {
        width: 44px; height: 44px; border-radius: 99px; border: none;
        background: linear-gradient(135deg, #0f172a, #2563eb);
        color: #fff; font-weight: 800; font-size: 12.5px; cursor: pointer;
        box-shadow: 0 8px 24px rgba(37, 99, 235, 0.35);
        display: ${startCollapsed ? "inline-flex" : "none"}; align-items: center; justify-content: center;
      }
    </style>
    <div class="panel" id="rcPanel">
      <div class="head" id="rcDrag">
        <div class="brand"><span class="logo">RC</span><span>${isBossSite ? "BOSS 副驾驶 v2" : "校招投递助手 v2"}</span></div>
        <button class="mini-btn" id="rcCollapse" title="收起">−</button>
      </div>
      <div class="tabs">
        <button class="tab ${!isBossSite && !isClipOnlySite ? "active" : ""}" data-tab="ats">网申填表</button>
        <button class="tab ${isBossSite ? "active" : ""}" data-tab="boss">BOSS副驾</button>
        <button class="tab ${isClipOnlySite ? "active" : ""}" data-tab="clip">网页剪藏</button>
      </div>
      <div class="body">
        <div class="pane ${!isBossSite && !isClipOnlySite ? "active" : ""}" id="pane-ats">
          <select class="sel" id="rcVariantSel">
            <option value="auto">✨ 自动按岗位匹配赛道版本</option>
            <option value="master">通用全量主档</option>
            <option value="ops_content">运营 / 内容增长版</option>
            <option value="sales_bd">销售 / BD 商业化版</option>
            <option value="marketing">市场 / 品牌营销版</option>
            <option value="mt_hr">管培生 / HR 职能版</option>
          </select>
          <div class="meta" id="rcPdfMeta"><span>推荐附件：自动匹配中</span></div>
          <button class="btn btn-dark" id="rcFillBtn">✨ 一键智能填表（多段/下拉增强）</button>
          <button class="btn" id="rcExpandBtn">➕ 展开下一段实习/项目并续填</button>
          <div class="row">
            <button class="btn btn-blue" id="rcOtpSmsBtn">📱 填短信码</button>
            <button class="btn btn-blue" id="rcOtpMailBtn">📧 填邮箱码</button>
          </div>
          <button class="btn btn-green" id="rcMarkBtn">✅ 标记已投递（记录本版简历）</button>
        </div>

        <div class="pane ${isBossSite ? "active" : ""}" id="pane-boss">
          <div class="row">
            <button class="btn btn-dark" id="rcBossScanBtn">🔍 扫描排雷本页</button>
            <button class="btn btn-blue" id="rcBossGenBtn">✨ 生成钩子开场白</button>
          </div>
          <div class="boss-list" id="rcBossList">
            <div class="b-sub" style="padding:4px 2px;" id="rcBossHint">打开职位列表或详情页，点击「扫描排雷本页」过滤僵尸岗/外包岗并按活跃度排序。</div>
          </div>
          <div class="meta"><span id="rcBossPdf">推荐简历：点击上方生成后自动匹配</span></div>
          <textarea class="ta" id="rcBossMsg" placeholder="点击「生成钩子开场白」，按当前 JD 与真实战绩定制 70 字防限流话术…"></textarea>
          <div class="row">
            <button class="btn" id="rcBossCycleBtn">🔄 换一版话术</button>
            <button class="btn btn-blue" id="rcBossInsertBtn">💬 填入聊天框/复制</button>
          </div>
          <div class="row">
            <button class="btn" id="rcQuickAvailBtn">⏱ 快捷答到岗</button>
            <button class="btn btn-green" id="rcBossLogBtn">📌 记入投递追踪</button>
          </div>
        </div>

        <div class="pane ${isClipOnlySite ? "active" : ""}" id="pane-clip">
          <div class="b-sub">逛小红书、牛客、公众号或任意招聘页时，一键抓取并自动分流到投递大厅（含内推码回填）或校招资料库。</div>
          <button class="btn btn-dark" id="rcClipBtn">📎 一键剪藏当前页面 / 选中文本</button>
        </div>

        <div class="status" id="rcStatus">就绪 · 100% 本地运行，永不自动点击提交。</div>
        <div class="foot">Resume-Craft Local-First · Human-in-the-Loop</div>
      </div>
    </div>
    <button class="fab" id="rcFab" title="展开 Resume-Craft 助手">RC</button>
  `;

  document.documentElement.appendChild(host);

  const panel = shadow.getElementById("rcPanel");
  const fab = shadow.getElementById("rcFab");
  const statusEl = shadow.getElementById("rcStatus");

  function setStatus(msg, level = "info") {
    statusEl.textContent = msg;
    statusEl.className = "status" + (level && level !== "info" ? ` ${level}` : "");
  }

  function updateVariantMeta(prof) {
    const metaEl = shadow.getElementById("rcPdfMeta");
    const av = (prof && prof.activeVariant) || {};
    if (metaEl && av.recommendedPdfName) {
      metaEl.innerHTML = `<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${av.recommendedPdfName}">📎 ${av.recommendedPdfName}</span>`;
    }
  }

  function updateBossCaptureHint() {
    const hint = shadow.getElementById("rcBossHint");
    if (hint && capturedBossJobs.length && !bossScoredList.length) {
      hint.textContent = `已无痕拦截本页 ${capturedBossJobs.length} 条岗位，点击「扫描排雷本页」立刻排序过滤僵尸岗！`;
    }
  }

  function renderBossList() {
    const listEl = shadow.getElementById("rcBossList");
    if (!listEl) return;
    listEl.innerHTML = bossScoredList
      .slice(0, 12)
      .map((j, idx) => {
        const sc = j.eval.score || 50;
        const cls = sc >= 75 ? "hi" : sc >= 55 ? "mid" : "lo";
        const topFlag = (j.eval.flags && j.eval.flags[0] && j.eval.flags[0].text) || j.activeStatus || j.eval.verdict;
        const activeCls = activeBossJob && activeBossJob.id === j.id ? "active" : "";
        return `
          <div class="b-item ${activeCls}" data-bidx="${idx}">
            <div class="b-top">
              <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${j.company} · ${j.title}</span>
              <span class="b-score ${cls}">${sc}分</span>
            </div>
            <div class="b-sub">${j.salary || ""} ${j.city || ""} · ${topFlag}</div>
          </div>
        `;
      })
      .join("");
    listEl.querySelectorAll(".b-item").forEach((el) => {
      el.onclick = () => {
        const idx = Number(el.dataset.bidx);
        activeBossJob = bossScoredList[idx];
        renderBossList();
        runGenerateBossGreeting(activeBossJob);
      };
    });
  }

  // Tabs switching
  shadow.querySelectorAll(".tab").forEach((btn) => {
    btn.onclick = () => {
      const target = btn.dataset.tab;
      shadow.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === btn));
      shadow.querySelectorAll(".pane").forEach((p) => p.classList.toggle("active", p.id === `pane-${target}`));
    };
  });

  // Smooth dragging on panel header
  const dragHead = shadow.getElementById("rcDrag");
  let dragging = false, startX = 0, startY = 0, origRight = 20, origBottom = 20;
  dragHead.addEventListener("mousedown", (e) => {
    if (e.target.tagName === "BUTTON") return;
    dragging = true;
    startX = e.clientX;
    startY = e.clientY;
    origRight = parseInt(host.style.right || "20", 10);
    origBottom = parseInt(host.style.bottom || "20", 10);
  });
  window.addEventListener("mousemove", (e) => {
    if (!dragging) return;
    host.style.right = `${Math.max(8, origRight - (e.clientX - startX))}px`;
    host.style.bottom = `${Math.max(8, origBottom - (e.clientY - startY))}px`;
  });
  window.addEventListener("mouseup", () => { dragging = false; });

  shadow.getElementById("rcCollapse").onclick = () => { panel.style.display = "none"; fab.style.display = "inline-flex"; };
  fab.onclick = () => { fab.style.display = "none"; panel.style.display = "block"; };

  // Bind ATS actions
  shadow.getElementById("rcVariantSel").onchange = (e) => { currentVariant = e.target.value; };
  shadow.getElementById("rcFillBtn").onclick = () => runAutofill(currentVariant);
  shadow.getElementById("rcExpandBtn").onclick = () => runExpandNextExperience();
  shadow.getElementById("rcOtpSmsBtn").onclick = () => runFetchOtp("sms");
  shadow.getElementById("rcOtpMailBtn").onclick = () => runFetchOtp("email");
  shadow.getElementById("rcMarkBtn").onclick = () => runMarkApplied();

  // Bind BOSS Copilot actions
  shadow.getElementById("rcBossScanBtn").onclick = () => runBossRadarScan();
  shadow.getElementById("rcBossGenBtn").onclick = () => runGenerateBossGreeting(activeBossJob);
  shadow.getElementById("rcBossCycleBtn").onclick = () => {
    if (!bossCandidates.length) return runGenerateBossGreeting(activeBossJob);
    bossCandidateIdx = (bossCandidateIdx + 1) % bossCandidates.length;
    const c = bossCandidates[bossCandidateIdx];
    shadow.getElementById("rcBossMsg").value = c.text;
    setStatus(`已切换为「${c.label}」（${bossCandidateIdx + 1}/${bossCandidates.length}）`, "info");
  };
  shadow.getElementById("rcBossInsertBtn").onclick = async () => {
    const txt = (shadow.getElementById("rcBossMsg").value || "").trim();
    if (!txt) { setStatus("请先生成或输入开场白", "warn"); return; }
    try { await navigator.clipboard.writeText(txt); } catch (_) {}
    const ok = injectBossChatInput(txt);
    setStatus(ok ? "✅ 已填入聊天输入框并复制到剪贴板，核对后直接点发送！" : "📋 已复制到剪贴板（点开聊天框直接 Cmd/Ctrl+V 粘贴）", "ok");
  };
  shadow.getElementById("rcQuickAvailBtn").onclick = async () => {
    const resp = await sendBg({ type: "RC_GET_PROFILE", variant: currentVariant });
    const qa = ((resp && resp.profile && resp.profile.qaBank) || []).find((x) => /到岗|时长/.test(x.q || ""));
    const txt = (qa && qa.a) || "您好！我一周可出勤 4-5 天，可持续实习 3-6 个月，最快 1 周内到岗，随时方便约面。";
    try { await navigator.clipboard.writeText(txt); } catch (_) {}
    const ok = injectBossChatInput(txt);
    setStatus(ok ? "✅ 已填入到岗标准答复" : "📋 已复制到岗答复到剪贴板", "ok");
  };
  shadow.getElementById("rcBossLogBtn").onclick = async () => {
    const j = activeBossJob || scrapeBossDomJobs()[0] || { company: document.title.slice(0, 24), title: "BOSS沟通岗位", url: location.href };
    const msgTxt = (shadow.getElementById("rcBossMsg").value || "").trim();
    const av = (j.eval && j.eval.recommendedVariant) || {};
    const resp = await sendBg({
      type: "RC_BOSS_LOG",
      payload: {
        company: j.company,
        title: j.title,
        url: j.url || location.href,
        city: j.city || "",
        salary: j.salary || "",
        hrName: j.hrName || "",
        variantId: av.id || currentVariant,
        variantName: av.name || "",
        greeting: msgTxt.slice(0, 200),
        source: hostLower.includes("liepin") ? "猎聘" : hostLower.includes("shixiseng") ? "实习僧" : "BOSS直聘",
        status: "已投递",
      },
    });
    setStatus(resp && resp.ok ? `📌 已同步「${j.company} · ${j.title}」回 Resume-Craft 投递追踪！` : "同步失败：请启动本机服务", resp && resp.ok ? "ok" : "err");
  };

  // Bind Clipper action
  shadow.getElementById("rcClipBtn").onclick = () => runWebClip();

  // Listen to popup / background messages
  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    (async () => {
      if (msg.type === "DO_AUTOFILL") {
        panel.style.display = "block"; fab.style.display = "none";
        sendResponse(await runAutofill(msg.variant));
      } else if (msg.type === "DO_FETCH_OTP") {
        panel.style.display = "block"; fab.style.display = "none";
        sendResponse(await runFetchOtp(msg.channel || "any"));
      } else if (msg.type === "DO_OPEN_COPILOT") {
        panel.style.display = "block"; fab.style.display = "none";
        if (isBossSite) await runBossRadarScan();
        sendResponse({ ok: true, message: "副驾驶面板已展开" });
      } else if (msg.type === "DO_WEB_CLIP") {
        panel.style.display = "block"; fab.style.display = "none";
        sendResponse(await runWebClip());
      } else if (msg.type === "RC_TOAST") {
        panel.style.display = "block"; fab.style.display = "none";
        setStatus(msg.text || "已完成", "ok");
        sendResponse({ ok: true });
      }
    })();
    return true;
  });
})();
