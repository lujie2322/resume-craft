/**
 * Resume-Craft Studio · Templates, Formatted Resume Widgets & CanvasEditor JSON Importer
 *
 * Faithful styles distilled from WindrunnerMax/CanvasEditor's 6 signature resume templates:
 *  - ce-lbz : 经典黑白极简 (居中姓名 + 右上证件照 + 纯黑标题 + 内置浅灰横线)
 *  - ce-czy : 科技天蓝清爽 (左对齐「个人简介」天蓝标题 + 内置横线 + 蓝点列表)
 *  - ce-hty : 暖橙活力大厂 (居中姓名+意向 + 暖橙标题与细橙横线 + 蓝点列表)
 *  - ce-lmz : 高密大厂研发 (居中紧凑布局 + 深灰标题与极细灰线 + 蓝点高密度)
 *  - ce-wxy : 左对齐极客名片 (左上「姓名 - 岗位」+ 纵排联系 + 纯黑标题细灰线)
 *  - ce-lch : 极简清单流 (清爽极简左对齐清单 + 细灰分割线)
 * Plus:
 *  - executive-navy (深蓝商务底纹), academic (学术衬线保研), ppt-cover (16:9 双页), xhs-card (3:4 卡片)
 *
 * KEY ARCHITECTURE: Every resume section is ONE cohesive Rich-Text Block containing
 * Heading + Built-in <hr class="rt-hr"> Divider Line + Aligned Rows + Bullets,
 * so dragging moves the whole module together and clicking opens the standalone Rich-Text Editor.
 */
(function (global) {
  const DEFAULT_FONT = '"Hiragino Sans GB", "PingFang SC", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, sans-serif';
  const SERIF_FONT = '"Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif';

  const uid = () => "el_" + Math.random().toString(36).slice(2, 9);
  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  const RESUME_TEMPLATES = [
    { id: "ce-lbz", name: "经典黑白 · Lbz", desc: "居中大厂/商科通用", accent: "#111111", hrColor: "#d1d5db", bulletColor: "#111111", headerAlign: "center", thumb: "center-bw" },
    { id: "ce-czy", name: "科技天蓝 · Czy", desc: "蓝标清爽/互联网", accent: "#3b82f6", hrColor: "#e5e7eb", bulletColor: "#3b82f6", headerAlign: "left-intro", thumb: "left-blue" },
    { id: "ce-hty", name: "暖橙活力 · Hty", desc: "橙线醒目/产品运营", accent: "#f59e0b", hrColor: "#f59e0b", bulletColor: "#2563eb", headerAlign: "center-role", thumb: "center-orange" },
    { id: "ce-lmz", name: "高密研发 · Lmz", desc: "高信息密度/技术", accent: "#222222", hrColor: "#e5e7eb", bulletColor: "#2563eb", headerAlign: "center-compact", thumb: "center-dense" },
    { id: "ce-wxy", name: "极客名片 · Wxy", desc: "左对齐名片/校招", accent: "#111111", hrColor: "#d1d5db", bulletColor: "#111111", headerAlign: "left-card", thumb: "left-card" },
    { id: "ce-lch", name: "极简清单 · Lch", desc: "科研/安全/极简流", accent: "#1f2937", hrColor: "#e5e7eb", bulletColor: "#4b5563", headerAlign: "left-minimal", thumb: "left-min" },
    { id: "executive-navy", name: "深蓝商务", desc: "金融/管培/底纹栏", accent: "#1f4e79", hrColor: "#1f4e79", bulletColor: "#1f4e79", headerAlign: "center-navy", thumb: "navy-bar" },
    { id: "academic", name: "学术保研", desc: "宋体衬线/高校申请", accent: "#111111", hrColor: "#111111", bulletColor: "#111111", headerAlign: "center-serif", thumb: "serif-ac" },
  ];

  const SLIDE_TEMPLATES = [
    { id: "ppt-cover", name: "PPT 汇报", desc: "16:9 双页矢量示范", accent: "#165DFF" },
    { id: "xhs-card", name: "小红书卡片", desc: "3:4 干货封面海报", accent: "#D95D00" },
  ];

  function renderTemplateThumbSVG(t) {
    const c = t.accent || "#111111";
    const hr = t.hrColor || "#d1d5db";
    if (t.thumb === "left-blue" || t.thumb === "left-card" || t.thumb === "left-min") {
      return `<svg viewBox="0 0 80 108" width="100%" height="68" style="display:block;background:#fff;border-radius:4px;border:1px solid #eef0f3;">
        <rect x="7" y="8" width="26" height="5" rx="1.5" fill="${c}"/>
        <rect x="7" y="16" width="46" height="2.2" rx="1" fill="#9ca3af"/>
        <rect x="7" y="21" width="40" height="2.2" rx="1" fill="#d1d5db"/>
        <rect x="60" y="7" width="13" height="17" rx="1.5" fill="#e5e7eb"/>
        <rect x="7" y="30" width="20" height="3.5" rx="1" fill="${c}"/>
        <line x1="7" y1="36" x2="73" y2="36" stroke="${hr}" stroke-width="1"/>
        <rect x="7" y="40" width="66" height="2.5" rx="1" fill="#6b7280"/>
        <rect x="7" y="45" width="58" height="2.2" rx="1" fill="#d1d5db"/>
        <rect x="7" y="54" width="20" height="3.5" rx="1" fill="${c}"/>
        <line x1="7" y1="60" x2="73" y2="60" stroke="${hr}" stroke-width="1"/>
        <circle cx="9" cy="66" r="1.4" fill="${t.bulletColor}"/>
        <rect x="13" y="64.8" width="60" height="2.2" rx="1" fill="#9ca3af"/>
        <circle cx="9" cy="72" r="1.4" fill="${t.bulletColor}"/>
        <rect x="13" y="70.8" width="54" height="2.2" rx="1" fill="#d1d5db"/>
        <rect x="7" y="81" width="20" height="3.5" rx="1" fill="${c}"/>
        <line x1="7" y1="87" x2="73" y2="87" stroke="${hr}" stroke-width="1"/>
        <rect x="7" y="91" width="62" height="2.2" rx="1" fill="#d1d5db"/>
      </svg>`;
    }
    if (t.thumb === "navy-bar") {
      return `<svg viewBox="0 0 80 108" width="100%" height="68" style="display:block;background:#fff;border-radius:4px;border:1px solid #eef0f3;">
        <rect x="26" y="8" width="28" height="5" rx="1.5" fill="${c}"/>
        <rect x="16" y="16" width="48" height="2.2" rx="1" fill="#9ca3af"/>
        <rect x="7" y="26" width="66" height="7" rx="1" fill="#eff6ff"/>
        <rect x="7" y="26" width="2.5" height="7" fill="${c}"/>
        <rect x="12" y="28" width="18" height="3" rx="1" fill="${c}"/>
        <rect x="7" y="37" width="66" height="2.5" rx="1" fill="#6b7280"/>
        <rect x="7" y="42" width="58" height="2.2" rx="1" fill="#d1d5db"/>
        <rect x="7" y="51" width="66" height="7" rx="1" fill="#eff6ff"/>
        <rect x="7" y="51" width="2.5" height="7" fill="${c}"/>
        <rect x="12" y="53" width="18" height="3" rx="1" fill="${c}"/>
        <rect x="7" y="62" width="64" height="2.2" rx="1" fill="#9ca3af"/>
        <rect x="7" y="67" width="60" height="2.2" rx="1" fill="#d1d5db"/>
        <rect x="7" y="76" width="66" height="7" rx="1" fill="#eff6ff"/>
        <rect x="7" y="76" width="2.5" height="7" fill="${c}"/>
        <rect x="12" y="78" width="18" height="3" rx="1" fill="${c}"/>
        <rect x="7" y="87" width="56" height="2.2" rx="1" fill="#d1d5db"/>
      </svg>`;
    }
    // Centered variants (ce-lbz, ce-hty, ce-lmz, academic)
    return `<svg viewBox="0 0 80 108" width="100%" height="68" style="display:block;background:#fff;border-radius:4px;border:1px solid #eef0f3;">
      <rect x="27" y="8" width="26" height="5" rx="1.5" fill="#111827"/>
      <rect x="15" y="16" width="50" height="2.2" rx="1" fill="#9ca3af"/>
      <rect x="61" y="7" width="12" height="16" rx="1.5" fill="#e5e7eb"/>
      <rect x="7" y="28" width="20" height="3.5" rx="1" fill="${c}"/>
      <line x1="7" y1="34" x2="73" y2="34" stroke="${hr}" stroke-width="1.2"/>
      <rect x="7" y="38" width="66" height="2.5" rx="1" fill="#6b7280"/>
      <rect x="7" y="43" width="56" height="2.2" rx="1" fill="#d1d5db"/>
      <rect x="7" y="52" width="20" height="3.5" rx="1" fill="${c}"/>
      <line x1="7" y1="58" x2="73" y2="58" stroke="${hr}" stroke-width="1.2"/>
      <circle cx="9" cy="64" r="1.4" fill="${t.bulletColor}"/>
      <rect x="13" y="62.8" width="60" height="2.2" rx="1" fill="#9ca3af"/>
      <circle cx="9" cy="70" r="1.4" fill="${t.bulletColor}"/>
      <rect x="13" y="68.8" width="56" height="2.2" rx="1" fill="#d1d5db"/>
      <rect x="7" y="79" width="20" height="3.5" rx="1" fill="${c}"/>
      <line x1="7" y1="85" x2="73" y2="85" stroke="${hr}" stroke-width="1.2"/>
      <rect x="7" y="89" width="62" height="2.2" rx="1" fill="#d1d5db"/>
      <rect x="7" y="94" width="52" height="2.2" rx="1" fill="#e5e7eb"/>
    </svg>`;
  }

  // Helper: build section heading HTML with built-in horizontal divider line INSIDE the text block
  function sectionHeadHTML(title, tpl) {
    if (tpl.id === "executive-navy") {
      return (
        `<div class="rt-sec-ribbon" style="background:#F0F5FA;border-left:4px solid ${tpl.accent};padding:3px 10px;margin-bottom:7px;font-size:16px;font-weight:700;color:${tpl.accent};">` +
        `${esc(title)}</div>`
      );
    }
    const thick = tpl.id === "ce-hty" ? "1.5px" : tpl.id === "academic" ? "1.5px" : "1.2px";
    return (
      `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:${tpl.accent};line-height:1.3;">${esc(title)}</div>` +
      `<hr class="rt-hr" style="border:none;border-top:${thick} solid ${tpl.hrColor};margin:4px 0 7px 0;" />`
    );
  }

  function bulletRowHTML(label, text, bulletColor, bodyColor) {
    const dot = `<span style="color:${bulletColor};font-weight:700;margin-right:4px;">•</span>`;
    const prefix = label ? `<b style="color:#000000;">${esc(label)}：</b>` : "";
    return `<div class="rt-bullet" style="margin-bottom:3px;text-align:justify;color:${bodyColor};">${dot}${prefix}${esc(text)}</div>`;
  }

  function measureBox(html, w, fontSize, lh, ff) {
    const div = document.createElement("div");
    div.style.cssText =
      `position:fixed;left:-9999px;top:0;width:${w}px;font-size:${fontSize}px;` +
      `line-height:${lh};font-family:${ff};white-space:normal;word-break:break-word;box-sizing:border-box;`;
    div.innerHTML = html;
    document.body.appendChild(div);
    const mh = Math.ceil(div.getBoundingClientRect().height);
    div.remove();
    return mh;
  }

  // ===== Build Full Resume Project from Structured resume.json =====
  function buildResumeProjectFromJSON(resume, tplId) {
    const tpl = RESUME_TEMPLATES.find((t) => t.id === tplId) || RESUME_TEMPLATES[0];
    const W = 794, H = 1123;
    const marginX = tpl.id === "ce-lmz" ? 30 : 36;
    const contentW = W - marginX * 2;
    const fontFamily = tpl.id === "academic" ? SERIF_FONT : DEFAULT_FONT;
    const isDense = tpl.id === "ce-lmz";
    const basePt = (resume.style && resume.style.fontSizePt) || (isDense ? 9.8 : 10.3);
    const bodySize = Math.round(basePt * 1.333 * 10) / 10;
    const bodyColor = (resume.style && resume.style.bodyColor) || "#333333";
    const lineH = (resume.style && resume.style.lineHeight) || (isDense ? 1.42 : 1.48);

    const elements = [];
    const b = resume.basics || {};
    const showPhoto = resume.style ? resume.style.showPhoto !== false : Boolean(b.photo);
    const metaList = b.meta || [];

    let curY = 28;

    // 1. Header Block (faithful to each CanvasEditor template!)
    if (tpl.headerAlign === "left-intro") {
      // Czy style: 个人简介 blue header + hr + lines on left, photo on right
      const hw = showPhoto && b.photo ? contentW - 110 : contentW;
      const html =
        sectionHeadHTML("个人简介", tpl) +
        `<div style="margin-bottom:3px;"><b style="font-size:16px;color:#000000;margin-right:10px;">${esc(b.name || "姓名")}</b>${esc(metaList.slice(0, 2).join(" ｜ "))}</div>` +
        `<div style="color:${bodyColor};">联系方式：${esc(metaList.slice(2).join(" ｜ ") || metaList.join(" ｜ "))}</div>` +
        (b.targetRole ? `<div style="color:${bodyColor};margin-top:2px;">求职意向：${esc(b.targetRole)}</div>` : "");
      const hh = measureBox(html, hw, bodySize, lineH, fontFamily) + 8;
      elements.push({
        id: uid(), type: "text", name: "个人简介",
        x: marginX, y: curY, w: hw, h: hh, html,
        style: { fontSize: bodySize, lineHeight: lineH, color: bodyColor, fontFamily, textAlign: "left", bg: "transparent", radius: 0 },
      });
      if (showPhoto && b.photo) {
        elements.push({
          id: uid(), type: "image", name: "证件照",
          x: W - marginX - 94, y: curY + 2, w: 94, h: 112, src: b.photo,
          style: { fit: "cover", radius: 3, opacity: 1, borderWidth: 0, borderColor: "#e5e7eb" },
        });
      }
      curY += Math.max(hh, showPhoto && b.photo ? 116 : hh) + 8;
    } else if (tpl.headerAlign === "left-card" || tpl.headerAlign === "left-minimal") {
      // Wxy / Lch style: left-aligned bold name + role + vertical contact lines, photo right
      const hw = showPhoto && b.photo ? contentW - 110 : contentW;
      const headline = b.targetRole ? `${b.name || "姓名"} - ${b.targetRole}` : (b.name || "姓名");
      const html =
        (tpl.headerAlign === "left-minimal" ? sectionHeadHTML("个人信息", tpl) : "") +
        `<div style="font-size:${tpl.headerAlign === "left-minimal" ? 18 : 22}px;font-weight:700;color:#000000;margin-bottom:5px;">${esc(headline)}</div>` +
        `<div style="color:${bodyColor};margin-bottom:2px;">${esc(metaList.join(" ｜ "))}</div>`;
      const hh = measureBox(html, hw, bodySize, lineH, fontFamily) + 8;
      elements.push({
        id: uid(), type: "text", name: "个人资料头",
        x: marginX, y: curY, w: hw, h: hh, html,
        style: { fontSize: bodySize, lineHeight: lineH, color: bodyColor, fontFamily, textAlign: "left", bg: "transparent", radius: 0 },
      });
      if (showPhoto && b.photo) {
        elements.push({
          id: uid(), type: "image", name: "证件照",
          x: W - marginX - 92, y: curY, w: 92, h: 108, src: b.photo,
          style: { fit: "cover", radius: 3, opacity: 1, borderWidth: 0, borderColor: "#e5e7eb" },
        });
      }
      curY += Math.max(hh, showPhoto && b.photo ? 112 : hh) + 6;
    } else {
      // Centered styles (ce-lbz, ce-hty, ce-lmz, executive-navy, academic)
      const roleLine = b.targetRole
        ? `<div style="font-size:13px;color:#4b5563;margin-top:3px;">求职意向：${esc(b.targetRole)}</div>`
        : "";
      const headHtml =
        `<div style="font-size:25px;font-weight:700;color:${tpl.id === "executive-navy" ? tpl.accent : "#000000"};letter-spacing:2px;margin-bottom:5px;">${esc(b.name || "姓名")}</div>` +
        `<div style="font-size:13.2px;color:${bodyColor};">${esc(metaList.join(" ｜ "))}</div>` +
        roleLine;
      const headW = 540;
      const headH = measureBox(headHtml, headW, 13.5, 1.4, fontFamily) + 6;
      elements.push({
        id: uid(), type: "text", name: "姓名与联系方式",
        x: Math.round((W - headW) / 2), y: curY + 4, w: headW, h: headH,
        html: headHtml,
        style: { fontSize: 13.5, lineHeight: 1.4, color: bodyColor, fontFamily, textAlign: "center", bg: "transparent", radius: 0 },
      });
      if (showPhoto && b.photo) {
        elements.push({
          id: uid(), type: "image", name: "证件照",
          x: W - marginX - 92, y: curY, w: 92, h: 108, src: b.photo,
          style: { fit: "cover", radius: 2, opacity: 1, borderWidth: 0, borderColor: "#e5e7eb" },
        });
      }
      curY += Math.max(headH + 14, showPhoto && b.photo ? 112 : headH + 16);
    }

    // 2. Education Block (SINGLE cohesive module: Heading + Built-in HR + Rows)
    if (resume.education && resume.education.length) {
      const parts = [sectionHeadHTML("教育经历", tpl)];
      resume.education.forEach((ed) => {
        parts.push(
          `<div class="rt-row" style="display:flex;justify-content:space-between;align-items:baseline;font-weight:700;color:#000000;margin-bottom:4px;">` +
            `<span>${esc(ed.school)}</span>` +
            `<span>${esc(ed.major)}</span>` +
            `<span style="flex-shrink:0;">${esc(ed.period)}</span>` +
          `</div>`
        );
        (ed.details || []).forEach((dt) => {
          parts.push(`<div style="margin-bottom:2px;color:${bodyColor};"><b style="color:#000000;">${esc(dt.label)}：</b>${esc(dt.value)}</div>`);
        });
      });
      const html = parts.join("");
      const h = measureBox(html, contentW, bodySize, lineH, fontFamily) + 8;
      elements.push({
        id: uid(), type: "text", name: "模块 · 教育经历",
        x: marginX, y: curY, w: contentW, h, html,
        style: { fontSize: bodySize, lineHeight: lineH, color: bodyColor, fontFamily, textAlign: "left", bg: "transparent", radius: 0 },
      });
      curY += h + (isDense ? 8 : 11);
    }

    // 3. Experience / Project / Campus Sections (EACH section is ONE cohesive module with Heading + HR + Items)
    (resume.sections || []).forEach((sec) => {
      const parts = [sectionHeadHTML(sec.title, tpl)];
      (sec.items || []).forEach((it, idx) => {
        parts.push(
          `<div class="rt-row" style="display:flex;justify-content:space-between;align-items:baseline;font-weight:700;color:#000000;margin-top:${idx === 0 ? 0 : 7}px;margin-bottom:4px;">` +
            `<span style="width:45%;">${esc(it.org)}</span>` +
            `<span style="width:33%;">${esc(it.role)}</span>` +
            `<span style="width:22%;text-align:right;flex-shrink:0;">${esc(it.period)}</span>` +
          `</div>`
        );
        (it.bullets || []).forEach((bl) => {
          parts.push(bulletRowHTML(bl.label, bl.text, tpl.bulletColor, bodyColor));
        });
      });
      const html = parts.join("");
      const h = measureBox(html, contentW, bodySize, lineH, fontFamily) + 8;
      elements.push({
        id: uid(), type: "text", name: `模块 · ${sec.title}`,
        x: marginX, y: curY, w: contentW, h, html,
        style: { fontSize: bodySize, lineHeight: lineH, color: bodyColor, fontFamily, textAlign: "left", bg: "transparent", radius: 0 },
      });
      curY += h + (isDense ? 8 : 11);
    });

    // 4. Skills Block (ONE cohesive module: Heading + Built-in HR + Skill bullets)
    if (resume.skills && resume.skills.length) {
      const parts = [sectionHeadHTML("个人技能", tpl)];
      resume.skills.forEach((sk) => {
        parts.push(bulletRowHTML(sk.label, sk.text, tpl.bulletColor, bodyColor));
      });
      const html = parts.join("");
      const h = measureBox(html, contentW, bodySize, lineH, fontFamily) + 8;
      elements.push({
        id: uid(), type: "text", name: "模块 · 个人技能",
        x: marginX, y: curY, w: contentW, h, html,
        style: { fontSize: bodySize, lineHeight: lineH, color: bodyColor, fontFamily, textAlign: "left", bg: "transparent", radius: 0 },
      });
    }

    return {
      title: `${b.name || "简历"} - Resume-Craft`,
      templateId: tpl.id,
      width: W,
      height: H,
      pages: [{ id: uid(), bg: "#ffffff", elements }],
    };
  }

  // ===== PPT & Poster Templates (Kept from v2) =====
  function buildSlideTemplate(tplId) {
    if (tplId === "ppt-cover") {
      return {
        title: "PPT 汇报示范",
        templateId: tplId,
        width: 1280,
        height: 720,
        pages: [
          {
            id: uid(), bg: "#ffffff",
            elements: [
              { id: uid(), type: "rect", name: "左侧主色带", x: 0, y: 0, w: 36, h: 720, style: { bg: "#165DFF", borderColor: "transparent", borderWidth: 0, radius: 0, opacity: 1 } },
              { id: uid(), type: "rect", name: "标签底纹", x: 96, y: 170, w: 180, h: 34, style: { bg: "#EFF6FF", borderColor: "#BFDBFE", borderWidth: 1, radius: 17, opacity: 1 } },
              { id: uid(), type: "text", name: "顶部标签", x: 112, y: 176, w: 150, h: 24, html: "<b>2026 项目复盘报告</b>", style: { fontSize: 14, lineHeight: 1.4, color: "#165DFF", fontFamily: DEFAULT_FONT, textAlign: "center", bg: "transparent", radius: 0 } },
              { id: uid(), type: "text", name: "主标题", x: 96, y: 226, w: 960, h: 110, html: "<b>从 0 到 1 商业增长与项目落地复盘</b>", style: { fontSize: 52, lineHeight: 1.25, color: "#111827", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
              { id: uid(), type: "text", name: "副标题", x: 96, y: 348, w: 820, h: 48, html: "支持自由增删文本框、粘贴截图、多页切换，一键导出高清矢量 PPT PDF", style: { fontSize: 22, lineHeight: 1.5, color: "#4B5563", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
              { id: uid(), type: "line", name: "装饰线", x: 96, y: 440, w: 140, h: 8, style: { color: "#165DFF", thickness: 4 } },
              { id: uid(), type: "text", name: "汇报人信息", x: 96, y: 480, w: 500, h: 36, html: "汇报人：林澈 ｜ 2026.12", style: { fontSize: 18, lineHeight: 1.4, color: "#6B7280", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
            ],
          },
          {
            id: uid(), bg: "#ffffff",
            elements: [
              { id: uid(), type: "text", name: "页标题", x: 64, y: 44, w: 680, h: 46, html: "<b>核心业务成果概览</b>", style: { fontSize: 32, lineHeight: 1.25, color: "#111827", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
              { id: uid(), type: "line", name: "标题线", x: 64, y: 98, w: 1152, h: 6, style: { color: "#E5E7EB", thickness: 2 } },
              { id: uid(), type: "rect", name: "卡片1", x: 64, y: 140, w: 360, h: 480, style: { bg: "#F8FAFC", borderColor: "#E2E8F0", borderWidth: 1, radius: 12, opacity: 1 } },
              { id: uid(), type: "text", name: "卡片1文案", x: 90, y: 170, w: 308, h: 420, html: "<b style='font-size:22px;color:#165DFF;'>01 市场调研</b><br/><br/>双击任意卡片即可在独立弹窗里舒适排版，也可拖拽边缘自由调整大小。", style: { fontSize: 17, lineHeight: 1.65, color: "#334155", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
              { id: uid(), type: "rect", name: "卡片2", x: 460, y: 140, w: 360, h: 480, style: { bg: "#F8FAFC", borderColor: "#E2E8F0", borderWidth: 1, radius: 12, opacity: 1 } },
              { id: uid(), type: "text", name: "卡片2文案", x: 486, y: 170, w: 308, h: 420, html: "<b style='font-size:22px;color:#165DFF;'>02 渠道增长</b><br/><br/>支持顶部「＋图片」或直接 ⌘V 粘贴截图插入数据图表与界面图。", style: { fontSize: 17, lineHeight: 1.65, color: "#334155", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
              { id: uid(), type: "rect", name: "卡片3", x: 856, y: 140, w: 360, h: 480, style: { bg: "#F8FAFC", borderColor: "#E2E8F0", borderWidth: 1, radius: 12, opacity: 1 } },
              { id: uid(), type: "text", name: "卡片3文案", x: 882, y: 170, w: 308, h: 420, html: "<b style='font-size:22px;color:#165DFF;'>03 复盘沉淀</b><br/><br/>底部页面栏可无限新建或复制幻灯片，一键导出多页矢量 PDF。", style: { fontSize: 17, lineHeight: 1.65, color: "#334155", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
            ],
          },
        ],
      };
    }
    return {
      title: "小红书干货封面",
      templateId: tplId,
      width: 900,
      height: 1200,
      pages: [{
        id: uid(), bg: "#FFFBF5",
        elements: [
          { id: uid(), type: "rect", name: "顶部色块", x: 60, y: 64, w: 220, h: 44, style: { bg: "#D95D00", borderColor: "transparent", borderWidth: 0, radius: 8, opacity: 1 } },
          { id: uid(), type: "text", name: "角标", x: 74, y: 74, w: 192, h: 28, html: "<b>保研 / 求职实操干货</b>", style: { fontSize: 18, lineHeight: 1.3, color: "#FFFFFF", fontFamily: DEFAULT_FONT, textAlign: "center", bg: "transparent", radius: 0 } },
          { id: uid(), type: "text", name: "大标题", x: 60, y: 148, w: 780, h: 220, html: "<b>普通商科生如何用 AI<br/>把简历改到大厂免筛？</b>", style: { fontSize: 64, lineHeight: 1.3, color: "#18181B", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
          { id: uid(), type: "rect", name: "正文白卡", x: 60, y: 410, w: 780, h: 660, style: { bg: "#FFFFFF", borderColor: "#FDBA74", borderWidth: 2, radius: 18, opacity: 1 } },
          { id: uid(), type: "text", name: "卡片要点", x: 100, y: 460, w: 700, h: 560, html: "<b>01 拒绝一键套壳</b><br/>先逐段深度访谈挖出真实细节，杜绝面试穿帮。<br/><br/><b>02 干掉所有 AI 黑话</b><br/>不用“赋能/闭环/抓手”，用具体业务动作拿结果。<br/><br/><b>03 极简单页 A4 美学</b><br/>纯黑标题 + 深灰正文 + 内置横线模块，5秒抓住 HR。", style: { fontSize: 28, lineHeight: 1.6, color: "#27272A", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 } },
        ],
      }],
    };
  }

  // ===== One-Click Formatted Resume & PPT Widgets (积木组件库) =====
  const FORMATTED_WIDGETS = [
    {
      id: "w-sec-exp",
      name: "带横线经历模块",
      desc: "标题 + 横线 + 三栏对齐 + 要点",
      badge: "简历常用",
      create: (cw) => ({
        id: uid(), type: "text", name: "模块 · 实习/项目经历",
        x: 36, y: 220, w: Math.min(722, cw - 72), h: 158,
        html:
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:#111111;">实习经历</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid #d1d5db;margin:4px 0 7px 0;" />` +
          `<div class="rt-row" style="display:flex;justify-content:space-between;font-weight:700;color:#000000;margin-bottom:4px;">` +
            `<span style="width:45%;">公司 / 项目名称</span><span style="width:33%;">核心岗位角色</span><span style="width:22%;text-align:right;">2025.07 - 2025.09</span>` +
          `</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">核心工作模块一：</b>双击打开独立富文本弹窗，直接填写具体动作、方法与量化结果。</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">核心工作模块二：</b>弹窗顶部一键插入横线、左右对齐行与圆点列表，出来就是标准排版。</div>`,
        style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
      }),
    },
    {
      id: "w-sec-blue",
      name: "科技蓝带横线模块",
      desc: "CanvasEditor Czy 蓝标蓝点风",
      badge: "互联网",
      create: (cw) => ({
        id: uid(), type: "text", name: "模块 · 项目经历(蓝)",
        x: 36, y: 260, w: Math.min(722, cw - 72), h: 146,
        html:
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:#3b82f6;">项目经历</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid #e5e7eb;margin:4px 0 7px 0;" />` +
          `<div class="rt-row" style="display:flex;justify-content:space-between;font-weight:700;color:#000000;margin-bottom:4px;">` +
            `<span>项目名称 · 核心负责人</span><span>2025.03 - 2025.08</span>` +
          `</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#3b82f6;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">业务落地：</b>描述解决的核心问题、具体方案与最终产出结果。</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#3b82f6;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">量化成果：</b>补充真实转化率、覆盖人数、效率提升等可验证数据。</div>`,
        style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
      }),
    },
    {
      id: "w-sec-orange",
      name: "暖橙细线大厂模块",
      desc: "CanvasEditor Hty 暖橙标题线",
      badge: "产品/运营",
      create: (cw) => ({
        id: uid(), type: "text", name: "模块 · 核心成果(橙)",
        x: 36, y: 300, w: Math.min(722, cw - 72), h: 140,
        html:
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:#f59e0b;">教育经历</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.5px solid #f59e0b;margin:4px 0 7px 0;" />` +
          `<div class="rt-row" style="display:flex;justify-content:space-between;font-weight:700;color:#000000;margin-bottom:3px;">` +
            `<span>XX大学 · 学院与专业（本科/硕士）</span><span>2023.09 - 2027.06</span>` +
          `</div>` +
          `<div style="margin-bottom:2px;"><b style="color:#000000;">学业成绩：</b>GPA 3.7/4.0 ｜ 专业前 5% ｜ 国家奖学金</div>`,
        style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
      }),
    },
    {
      id: "w-header-center",
      name: "居中姓名抬头",
      desc: "姓名 + 联系方式 + 求职意向",
      badge: "头部",
      create: (cw) => ({
        id: uid(), type: "text", name: "姓名与联系方式",
        x: Math.round((cw - 520) / 2), y: 32, w: 520, h: 78,
        html:
          `<div style="font-size:25px;font-weight:700;color:#000000;letter-spacing:2px;margin-bottom:4px;">你的姓名</div>` +
          `<div style="font-size:13.2px;color:#333333;">男 ｜ 138-0000-0000 ｜ name@example.com ｜ 求职意向：市场与商业运营</div>`,
        style: { fontSize: 13.5, lineHeight: 1.4, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "center", bg: "transparent", radius: 0 },
      }),
    },
    {
      id: "w-skills",
      name: "带横线个人技能",
      desc: "语言 + 专业工具 + AI 应用",
      badge: "收尾",
      create: (cw) => ({
        id: uid(), type: "text", name: "模块 · 个人技能",
        x: 36, y: 780, w: Math.min(722, cw - 72), h: 120,
        html:
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:#111111;">个人技能</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid #d1d5db;margin:4px 0 7px 0;" />` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">语言能力：</b>CET-6 ｜ 雅思 7.0</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">专业工具：</b>Python、SQL、SPSS、Office、Figma、剪映</div>` +
          `<div class="rt-bullet" style="margin-bottom:3px;"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">AI 应用：</b>熟练运用主流 AI 工具生成视频海报、辅助内容创作及办公提效</div>`,
        style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
      }),
    },
    {
      id: "w-ppt-kpi",
      name: "PPT 数据指标卡",
      desc: "大数字 + 说明，适合汇报页",
      badge: "PPT",
      create: (cw) => ({
        id: uid(), type: "text", name: "KPI 数据卡片",
        x: Math.round(cw * 0.15), y: 180, w: 280, h: 150,
        html:
          `<div style="padding:18px 20px;">` +
            `<div style="font-size:13px;font-weight:700;color:#165DFF;margin-bottom:6px;">核心增长指标</div>` +
            `<div style="font-size:40px;font-weight:800;color:#111827;line-height:1.15;margin-bottom:8px;">300,000+</div>` +
            `<div style="font-size:14px;color:#4B5563;">直播单场总浏览量突破，创院级历史新高</div>` +
          `</div>`,
        style: { fontSize: 14, lineHeight: 1.45, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "#F8FAFC", radius: 12 },
      }),
    },
  ];

  // ===== Native WindrunnerMax/CanvasEditor JSON Importer =====
  function parseCanvasEditorTextAttrs(attrs) {
    const htmlParts = [];
    // Prefer DATA (rendered lines with char styles & dividers)
    if (attrs && attrs.DATA) {
      try {
        const lines = typeof attrs.DATA === "string" ? JSON.parse(attrs.DATA) : attrs.DATA;
        if (Array.isArray(lines)) {
          lines.forEach((line) => {
            const cfg = line.config || {};
            if (cfg.DIVIDING_LINE) {
              const hrColor = cfg.COLOR || "#d1d5db";
              htmlParts.push(`<hr class="rt-hr" style="border:none;border-top:1.2px solid ${hrColor};margin:4px 0 6px 0;" />`);
              return;
            }
            const spans = (line.chars || []).map((c) => {
              const cc = c.config || {};
              const styles = [];
              if (cc.WEIGHT === "bold") styles.push("font-weight:700");
              if (cc.STYLE === "italic") styles.push("font-style:italic");
              if (cc.SIZE) styles.push(`font-size:${cc.SIZE}px`);
              if (cc.COLOR) styles.push(`color:${cc.COLOR}`);
              if (cc.UNDERLINE) styles.push("text-decoration:underline");
              const txt = esc(c.char || "");
              return styles.length ? `<span style="${styles.join(";")}">${txt}</span>` : txt;
            });
            const rowText = spans.join("") || "&nbsp;";
            const bullet = cfg.UNORDERED_LIST_LEVEL ? `<span style="color:#2563eb;font-weight:700;margin-right:4px;">•</span>` : "";
            // Convert CanvasEditor's multi-space right alignment into crisp flex alignment!
            if (!bullet && /\s{6,}/.test(rowText)) {
              const splitCols = rowText.split(/\s{6,}/).filter(Boolean);
              if (splitCols.length >= 2) {
                htmlParts.push(`<div class="rt-row" style="display:flex;justify-content:space-between;margin-bottom:2px;line-height:${cfg.LINE_HEIGHT || 1.38};"><span>${splitCols[0]}</span><span style="flex-shrink:0;">${splitCols.slice(1).join(" ")}</span></div>`);
                return;
              }
            }
            htmlParts.push(`<div style="margin-bottom:2px;line-height:${cfg.LINE_HEIGHT || 1.38};">${bullet}${rowText}</div>`);
          });
          if (htmlParts.length) return htmlParts.join("");
        }
      } catch (e) {}
    }
    // Fallback to ORIGIN_DATA (Slate nodes)
    if (attrs && attrs.ORIGIN_DATA) {
      try {
        const nodes = typeof attrs.ORIGIN_DATA === "string" ? JSON.parse(attrs.ORIGIN_DATA) : attrs.ORIGIN_DATA;
        if (Array.isArray(nodes)) {
          nodes.forEach((node) => {
            if (node["dividing-line"]) {
              htmlParts.push(`<hr class="rt-hr" style="border:none;border-top:1.2px solid #d1d5db;margin:4px 0 6px 0;" />`);
              return;
            }
            const inner = (node.children || []).map((ch) => {
              const st = [];
              if (ch.bold) st.push("font-weight:700");
              if (ch["font-base"] && ch["font-base"].fontSize) st.push(`font-size:${ch["font-base"].fontSize}px`);
              if (ch["font-base"] && ch["font-base"].color) st.push(`color:${ch["font-base"].color}`);
              const txt = esc(ch.text || "");
              return st.length ? `<span style="${st.join(";")}">${txt}</span>` : txt;
            }).join("");
            htmlParts.push(`<div style="margin-bottom:2px;">${inner || "&nbsp;"}</div>`);
          });
          return htmlParts.join("");
        }
      } catch (e) {}
    }
    return "文本模块";
  }

  function importCanvasEditorJSON(raw) {
    const origin = raw.origin || raw;
    const ox = origin.x || 0;
    const oy = origin.y || 0;
    const W = origin.width || 794;
    const H = origin.height || 1123;
    const ds = origin.deltaSetLike || {};
    const elements = [];

    const order = (ds.ROOT && Array.isArray(ds.ROOT.children)) ? ds.ROOT.children : Object.keys(ds).filter((k) => k !== "ROOT");
    order.forEach((id) => {
      const node = ds[id];
      if (!node || id === "ROOT") return;
      const x = Math.round((node.x || 0) - ox);
      const y = Math.round((node.y || 0) - oy);
      const w = Math.max(40, Math.round(node.width || 200));
      const h = Math.max(24, Math.round(node.height || 40));
      const attrs = node.attrs || {};

      if (node.key === "image" && attrs.src) {
        elements.push({
          id: uid(), type: "image", name: "导入图片",
          x, y, w, h, src: attrs.src,
          style: { fit: "cover", radius: 2, opacity: 1, borderWidth: 0, borderColor: "#e5e7eb" },
        });
      } else if (node.key === "rect") {
        elements.push({
          id: uid(), type: "rect", name: "导入矩形",
          x, y, w, h,
          style: {
            bg: attrs.FILL_COLOR || "#f3f4f6",
            borderColor: attrs.BORDER_COLOR || "#d1d5db",
            borderWidth: attrs.BORDER_WIDTH != null ? Number(attrs.BORDER_WIDTH) : 1,
            radius: 2, opacity: 1,
          },
        });
      } else if (node.key === "text") {
        const html = parseCanvasEditorTextAttrs(attrs);
        const plain = html.replace(/<[^>]+>/g, " ").trim().slice(0, 12) || "文本模块";
        elements.push({
          id: uid(), type: "text", name: plain,
          x, y, w, h, html,
          style: { fontSize: 12.2, lineHeight: 1.38, color: "#333333", fontFamily: DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
        });
      }
    });

    return {
      title: "CanvasEditor 导入工程",
      templateId: "ce-lbz",
      width: W,
      height: H,
      pages: [{ id: uid(), bg: "#ffffff", elements }],
    };
  }

  global.StudioTemplates = {
    DEFAULT_FONT,
    SERIF_FONT,
    RESUME_TEMPLATES,
    SLIDE_TEMPLATES,
    FORMATTED_WIDGETS,
    renderTemplateThumbSVG,
    buildResumeProjectFromJSON,
    buildSlideTemplate,
    importCanvasEditorJSON,
    sectionHeadHTML,
    bulletRowHTML,
  };
})(window);
