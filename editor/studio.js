/**
 * Resume-Craft Studio · Core Canvas Engine + Standalone Rich-Text Editor Modal
 *
 * Combines:
 *  - Freeform Canvas (custom W×H, A4/PPT 16:9/XHS 3:4, multi-page, drag, 8-point resize, 5px magnetic snap, ⌘V paste image)
 *  - WindrunnerMax/CanvasEditor-inspired Standalone Rich-Text Editing:
 *      * Select any text block -> right panel embeds a clean Rich-Text Editor
 *      * Double-click text block (or click "弹窗放大") -> spacious standalone Rich-Text Modal
 *      * 1-click formatted inserts inside any text block: Heading+HR Divider, HR Line, 3-Col Aligned Row, Blue/Black Bullets
 *  - Free Canvas -> Paid AI Copilot Drawer bridge (live diagnosis, interview loop, 1-click write to canvas)
 *  - Exact multi-page pure vector PDF export via dynamic @page { size: Win Hin }
 */
(function () {
  const TPL = window.StudioTemplates;
  const LS_KEY = "resume_craft_studio_project_v3";

  const CANVAS_PRESETS = [
    { id: "a4-v", name: "A4 竖版简历", w: 794, h: 1123 },
    { id: "a4-h", name: "A4 横版文档", w: 1123, h: 794 },
    { id: "ppt-16-9", name: "PPT 宽屏 16:9", w: 1280, h: 720 },
    { id: "xhs-3-4", name: "小红书封面 3:4", w: 900, h: 1200 },
    { id: "square", name: "方形海报 1:1", w: 1080, h: 1080 },
  ];

  // App State
  let project = null;
  let sourceResume = null;
  let currentPageIdx = 0;
  let selectedId = null;
  let modalElId = null;
  let zoom = 0.78;
  let showGrid = false;
  let leftCollapsed = false;
  let rightCollapsed = false;
  let clipboardEl = null;
  let history = [];
  let historyIdx = -1;

  const uid = () => "el_" + Math.random().toString(36).slice(2, 9);
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const escHtml = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  function curPage() {
    if (!project.pages[currentPageIdx]) currentPageIdx = 0;
    return project.pages[currentPageIdx];
  }
  function findEl(id) {
    return curPage().elements.find((e) => e.id === id) || null;
  }

  function pushHistory() {
    const snap = JSON.stringify({ project, currentPageIdx });
    if (historyIdx >= 0 && history[historyIdx] === snap) return;
    history = history.slice(0, historyIdx + 1);
    history.push(snap);
    if (history.length > 50) history.shift();
    historyIdx = history.length - 1;
    updateHistoryButtons();
    persistLocal();
  }

  function updateHistoryButtons() {
    const u = document.getElementById("btnUndo");
    const r = document.getElementById("btnRedo");
    if (u) u.disabled = historyIdx <= 0;
    if (r) r.disabled = historyIdx >= history.length - 1;
  }

  function persistLocal() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(project)); } catch (e) {}
  }

  function updateDynamicPageStyle() {
    const wIn = (project.width / 96).toFixed(4);
    const hIn = (project.height / 96).toFixed(4);
    document.getElementById("dynamicPageStyle").textContent = `@page { size: ${wIn}in ${hIn}in; margin: 0; }`;
  }

  // ===== Live Canvas Sync Helper (no full inspector rebuild while typing!) =====
  function syncTextElToCanvasDOM(el, autoGrow = true) {
    const box = document.querySelector(`.el-box[data-id="${el.id}"]`);
    if (!box) return;
    const inner = box.querySelector(".el-text-inner");
    if (!inner) return;
    inner.innerHTML = el.html || "";
    if (autoGrow) {
      const needed = inner.scrollHeight + 4;
      if (needed > el.h) {
        el.h = needed;
        box.style.height = el.h + "px";
        const inH = document.getElementById("inH");
        if (inH) inH.value = el.h;
      }
    }
    persistLocal();
  }

  // ===== Reusable Rich-Text Editor Widget (used in BOTH Right Panel & Expanded Modal!) =====
  function buildRichTextEditorDOM(el, isModal) {
    const wrap = document.createElement("div");
    wrap.className = "rt-box";

    const currentTpl = TPL.RESUME_TEMPLATES.find((t) => t.id === (project && project.templateId)) || TPL.RESUME_TEMPLATES[0];
    const themeAccent = currentTpl.accent || "#111111";
    const themeHr = currentTpl.hrColor || "#d1d5db";
    const themeBullet = currentTpl.bulletColor || "#111111";

    const tb = document.createElement("div");
    tb.className = "rt-toolbar";
    tb.innerHTML = `
      <button class="rt-tool-btn accent" data-ins="sec" title="插入带底部横线的标准章节标题">＋标题横线</button>
      <button class="rt-tool-btn accent" data-ins="hr" title="在光标处插入分割横线">＋横线</button>
      <button class="rt-tool-btn accent" data-ins="row3" title="插入左右三栏对齐行（公司/岗位/时间）">＋三栏行</button>
      <button class="rt-tool-btn accent" data-ins="bdot" title="插入主题色圆点要点">＋要点</button>
      <button class="rt-tool-btn" data-cmd="bold" title="加粗选中文字"><b>B</b></button>
      <button class="rt-tool-btn" data-cmd="italic" title="斜体"><i>I</i></button>
      <button class="rt-tool-btn" data-cmd="underline" title="下划线"><u>U</u></button>
      <button class="rt-tool-btn" data-cmd="strikeThrough" title="删除线"><s>S</s></button>
      <button class="rt-tool-btn" data-cmd="foreColor" data-val="#000000" title="纯黑文字" style="color:#000">黑</button>
      <button class="rt-tool-btn" data-cmd="foreColor" data-val="#333333" title="深灰正文" style="color:#555">灰</button>
      <button class="rt-tool-btn" data-cmd="foreColor" data-val="#165DFF" title="科技蓝" style="color:#165DFF">蓝</button>
      <button class="rt-tool-btn" data-cmd="foreColor" data-val="#F59E0B" title="暖橙" style="color:#D97706">橙</button>
      <button class="rt-tool-btn" data-ins="link" title="插入超链接">🔗</button>
      <button class="rt-tool-btn" data-action="autoh" title="自动匹配内容实际高度">↕适高</button>
    `;

    const surface = document.createElement("div");
    surface.className = "rt-surface";
    surface.contentEditable = "true";
    surface.style.fontFamily = (el.style && el.style.fontFamily) || TPL.DEFAULT_FONT;
    surface.innerHTML = el.html || "";

    const commit = (autoGrow = true) => {
      el.html = surface.innerHTML;
      syncTextElToCanvasDOM(el, autoGrow);
      // Mirror between embedded right-panel surface and modal surface if both exist
      document.querySelectorAll(".rt-surface").forEach((other) => {
        if (other !== surface && other.dataset.elId === el.id) {
          other.innerHTML = el.html;
        }
      });
    };
    surface.dataset.elId = el.id;

    surface.addEventListener("input", () => commit(true));
    surface.addEventListener("blur", () => pushHistory());

    // Prevent toolbar clicks from stealing selection
    tb.addEventListener("mousedown", (e) => {
      const btn = e.target.closest("button");
      if (!btn) return;
      e.preventDefault();
      surface.focus();

      if (btn.dataset.cmd) {
        document.execCommand(btn.dataset.cmd, false, btn.dataset.val || null);
        commit(false);
        pushHistory();
        return;
      }

      if (btn.dataset.action === "autoh") {
        const inner = document.querySelector(`.el-box[data-id="${el.id}"] .el-text-inner`);
        if (inner) {
          el.h = Math.max(24, inner.scrollHeight + 6);
          pushHistory();
          renderArtboard();
        }
        return;
      }

      const ins = btn.dataset.ins;
      if (ins === "sec") {
        const snippet =
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:${themeAccent};line-height:1.3;">新模块标题</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid ${themeHr};margin:4px 0 7px 0;" />` +
          `<div>在此输入正文内容…</div>`;
        document.execCommand("insertHTML", false, snippet);
      } else if (ins === "hr") {
        const snippet = `<hr class="rt-hr" style="border:none;border-top:1.2px solid ${themeHr};margin:5px 0 7px 0;" /><div><br/></div>`;
        document.execCommand("insertHTML", false, snippet);
      } else if (ins === "row3") {
        const snippet =
          `<div class="rt-row" style="display:flex;justify-content:space-between;align-items:baseline;font-weight:700;color:#000000;margin:4px 0;">` +
            `<span style="width:45%;">公司 / 学校名称</span>` +
            `<span style="width:33%;">岗位 / 专业</span>` +
            `<span style="width:22%;text-align:right;flex-shrink:0;">2025.07 - 2025.09</span>` +
          `</div><div><br/></div>`;
        document.execCommand("insertHTML", false, snippet);
      } else if (ins === "bdot") {
        const snippet =
          `<div class="rt-bullet" style="margin-bottom:3px;text-align:justify;color:#333333;">` +
            `<span style="color:${themeBullet};font-weight:700;margin-right:4px;">•</span>` +
            `<b style="color:#000000;">核心小标题：</b>具体业务动作、工具方法与量化成果。` +
          `</div>`;
        document.execCommand("insertHTML", false, snippet);
      } else if (ins === "link") {
        const url = prompt("请输入链接地址（如 https://github.com/...）：", "https://");
        if (url) document.execCommand("createLink", false, url);
      }
      commit(true);
      pushHistory();
    });

    wrap.append(tb, surface);
    return wrap;
  }

  function openRichTextModal(el) {
    if (!el || el.type !== "text") return;
    modalElId = el.id;
    selectedId = el.id;
    const mask = document.getElementById("rtModalMask");
    const body = document.getElementById("rtModalBody");
    document.getElementById("rtModalTitle").textContent = `独立富文本编辑 · ${el.name || "文本模块"}`;
    body.innerHTML = "";
    const editorDom = buildRichTextEditorDOM(el, true);
    body.appendChild(editorDom);
    mask.classList.add("open");
    const surf = editorDom.querySelector(".rt-surface");
    if (surf) setTimeout(() => surf.focus(), 30);
  }

  function closeRichTextModal() {
    if (!modalElId) return;
    modalElId = null;
    document.getElementById("rtModalMask").classList.remove("open");
    pushHistory();
    renderArtboard();
  }

  // ===== Render Artboard & Elements =====
  function renderArtboard() {
    updateDynamicPageStyle();
    const page = curPage();
    const ab = document.getElementById("artboard");
    ab.style.width = project.width + "px";
    ab.style.height = project.height + "px";
    ab.style.background = page.bg || "#ffffff";
    ab.classList.toggle("show-grid", showGrid);

    const scaler = document.getElementById("artboardScaler");
    scaler.style.transform = `scale(${zoom})`;
    scaler.style.width = project.width + "px";
    scaler.style.height = project.height + "px";
    scaler.style.marginBottom = Math.round(project.height * (zoom - 1)) + "px";
    document.getElementById("zoomVal").textContent = Math.round(zoom * 100) + "%";

    ab.querySelectorAll(".el-box").forEach((n) => n.remove());
    page.elements.forEach((el) => ab.appendChild(createElementDOM(el, false)));

    const preset = CANVAS_PRESETS.find((p) => p.w === project.width && p.h === project.height);
    document.getElementById("canvasSizeBadge").textContent =
      `${project.width} × ${project.height} px` + (preset ? ` (${preset.name})` : " (自定义)");
    document.getElementById("elCountBadge").textContent = `${page.elements.length} 个元素`;

    // Single-page overflow detector
    const warn = document.getElementById("overflowWarn");
    if (warn) {
      let maxBottom = 0;
      page.elements.forEach((el) => { maxBottom = Math.max(maxBottom, el.y + el.h); });
      const overflowPx = Math.round(maxBottom - project.height);
      if (overflowPx > 4) {
        warn.style.display = "inline-block";
        warn.textContent = `⚠️ 内容超出单页 ${overflowPx}px`;
      } else {
        warn.style.display = "none";
      }
    }

    renderLayers();
    renderPagesBar();
    renderInspector();
    if (window.AICopilot) window.AICopilot.renderIfOpen();
  }

  function applyPanelCollapse(recalcZoom = true) {
    const lp = document.querySelector(".left-panel");
    const rp = document.querySelector(".right-panel");
    const eL = document.getElementById("edgeToggleLeft");
    const eR = document.getElementById("edgeToggleRight");
    const tL = document.getElementById("btnToggleLeftTop");
    const tR = document.getElementById("btnToggleRightTop");
    if (lp) lp.classList.toggle("collapsed", leftCollapsed);
    if (rp) rp.classList.toggle("collapsed", rightCollapsed);
    if (eL) eL.textContent = leftCollapsed ? "›" : "‹";
    if (eR) eR.textContent = rightCollapsed ? "‹" : "›";
    if (tL) tL.classList.toggle("active", !leftCollapsed);
    if (tR) tR.classList.toggle("active", !rightCollapsed);
    if (recalcZoom && project) {
      setTimeout(() => { fitZoom(); renderArtboard(); }, 180);
    }
  }

  function createElementDOM(el, isPrint) {
    const box = document.createElement("div");
    box.className = "el-box";
    if (!isPrint && el.id === selectedId) box.classList.add("selected");
    if (!isPrint && el.locked) box.classList.add("locked");
    box.dataset.id = el.id;
    box.style.left = el.x + "px";
    box.style.top = el.y + "px";
    box.style.width = el.w + "px";
    box.style.height = el.h + "px";

    if (el.type === "text") {
      const inner = document.createElement("div");
      inner.className = "el-text-inner";
      const st = el.style || {};
      inner.style.fontSize = (st.fontSize || 13.7) + "px";
      inner.style.lineHeight = String(st.lineHeight || 1.48);
      inner.style.color = st.color || "#333333";
      inner.style.fontFamily = st.fontFamily || TPL.DEFAULT_FONT;
      inner.style.textAlign = st.textAlign || "left";
      inner.style.background = st.bg || "transparent";
      inner.style.borderRadius = (st.radius || 0) + "px";
      inner.innerHTML = el.html || "";
      box.appendChild(inner);
    } else if (el.type === "image") {
      const img = document.createElement("img");
      img.className = "el-img";
      img.src = el.src;
      const st = el.style || {};
      img.style.objectFit = st.fit || "cover";
      img.style.objectPosition = "center top";
      img.style.borderRadius = (st.radius || 0) + "px";
      img.style.opacity = st.opacity != null ? st.opacity : 1;
      if (st.borderWidth) img.style.border = `${st.borderWidth}px solid ${st.borderColor || "#d1d5db"}`;
      box.appendChild(img);
    } else if (el.type === "rect") {
      const div = document.createElement("div");
      div.className = "el-shape";
      const st = el.style || {};
      div.style.background = st.bg || "#f3f4f6";
      div.style.borderRadius = (st.radius || 0) + "px";
      div.style.opacity = st.opacity != null ? st.opacity : 1;
      if (st.borderWidth) div.style.border = `${st.borderWidth}px solid ${st.borderColor || "#d1d5db"}`;
      box.appendChild(div);
    } else if (el.type === "line") {
      const div = document.createElement("div");
      div.className = "el-shape";
      div.style.display = "flex";
      div.style.alignItems = "center";
      const bar = document.createElement("div");
      const st = el.style || {};
      bar.style.width = "100%";
      bar.style.height = (st.thickness || 1.5) + "px";
      bar.style.background = st.color || "#111111";
      div.appendChild(bar);
      box.appendChild(div);
    }

    if (!isPrint) {
      ["nw", "n", "ne", "e", "se", "s", "sw", "w"].forEach((dir) => {
        const h = document.createElement("div");
        h.className = `handle h-${dir}`;
        h.dataset.dir = dir;
        h.addEventListener("mousedown", (e) => startResize(e, el, dir));
        box.appendChild(h);
      });

      box.addEventListener("mousedown", (e) => {
        if (e.target.classList.contains("handle")) return;
        e.stopPropagation();
        const changed = selectedId !== el.id;
        selectedId = el.id;
        if (changed) renderArtboard();
        if (!el.locked) startDrag(e, el);
      });

      box.addEventListener("dblclick", (e) => {
        e.stopPropagation();
        if (el.locked) return;
        if (el.type === "text") {
          openRichTextModal(el);
        } else if (el.type === "image") {
          document.getElementById("replaceImgInput").click();
        }
      });
    }
    return box;
  }

  // ===== Drag & 5px Magnetic Snap Guides =====
  function startDrag(e, el) {
    const startX = e.clientX, startY = e.clientY;
    const origX = el.x, origY = el.y;
    const snapV = document.getElementById("snapV");
    const snapH = document.getElementById("snapH");
    const others = curPage().elements.filter((o) => o.id !== el.id);
    const snapXTargets = [0, 36, project.width / 2, project.width - 36, project.width];
    const snapYTargets = [0, 36, project.height / 2, project.height - 36, project.height];
    others.forEach((o) => {
      snapXTargets.push(o.x, o.x + o.w / 2, o.x + o.w);
      snapYTargets.push(o.y, o.y + o.h / 2, o.y + o.h);
    });

    let moved = false;
    const onMove = (ev) => {
      const dx = (ev.clientX - startX) / zoom;
      const dy = (ev.clientY - startY) / zoom;
      if (Math.abs(dx) > 1 || Math.abs(dy) > 1) moved = true;
      let nx = Math.round(origX + dx);
      let ny = Math.round(origY + dy);

      const T = 5;
      let gx = null, gy = null;
      for (const tx of snapXTargets) {
        if (Math.abs(nx - tx) <= T) { nx = tx; gx = tx; break; }
        if (Math.abs(nx + el.w / 2 - tx) <= T) { nx = Math.round(tx - el.w / 2); gx = tx; break; }
        if (Math.abs(nx + el.w - tx) <= T) { nx = Math.round(tx - el.w); gx = tx; break; }
      }
      for (const ty of snapYTargets) {
        if (Math.abs(ny - ty) <= T) { ny = ty; gy = ty; break; }
        if (Math.abs(ny + el.h / 2 - ty) <= T) { ny = Math.round(ty - el.h / 2); gy = ty; break; }
        if (Math.abs(ny + el.h - ty) <= T) { ny = Math.round(ty - el.h); gy = ty; break; }
      }

      el.x = nx; el.y = ny;
      const dom = document.querySelector(`.el-box[data-id="${el.id}"]`);
      if (dom) { dom.style.left = nx + "px"; dom.style.top = ny + "px"; }
      snapV.style.display = gx !== null ? "block" : "none";
      if (gx !== null) snapV.style.left = gx + "px";
      snapH.style.display = gy !== null ? "block" : "none";
      if (gy !== null) snapH.style.top = gy + "px";
    };

    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      snapV.style.display = "none";
      snapH.style.display = "none";
      if (moved) {
        pushHistory();
        const inX = document.getElementById("inX"), inY = document.getElementById("inY");
        if (inX) inX.value = el.x;
        if (inY) inY.value = el.y;
      }
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  }

  function startResize(e, el, dir) {
    e.stopPropagation();
    const startX = e.clientX, startY = e.clientY;
    const ox = el.x, oy = el.y, ow = el.w, oh = el.h;
    const minW = 24, minH = el.type === "line" ? 6 : 20;

    const onMove = (ev) => {
      const dx = (ev.clientX - startX) / zoom;
      const dy = (ev.clientY - startY) / zoom;
      let nx = ox, ny = oy, nw = ow, nh = oh;
      if (dir.includes("e")) nw = Math.max(minW, Math.round(ow + dx));
      if (dir.includes("s")) nh = Math.max(minH, Math.round(oh + dy));
      if (dir.includes("w")) { const w2 = Math.max(minW, Math.round(ow - dx)); nx = ox + (ow - w2); nw = w2; }
      if (dir.includes("n")) { const h2 = Math.max(minH, Math.round(oh - dy)); ny = oy + (oh - h2); nh = h2; }
      el.x = nx; el.y = ny; el.w = nw; el.h = nh;
      const dom = document.querySelector(`.el-box[data-id="${el.id}"]`);
      if (dom) {
        dom.style.left = nx + "px"; dom.style.top = ny + "px";
        dom.style.width = nw + "px"; dom.style.height = nh + "px";
      }
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      pushHistory();
      renderInspector();
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  }

  // ===== Left Panel: Templates (with Visual SVG Previews) + Formatted Widgets + Layers =====
  function renderTemplateCards() {
    const rGrid = document.getElementById("resumeTplGrid");
    rGrid.innerHTML = "";
    TPL.RESUME_TEMPLATES.forEach((t) => {
      const c = document.createElement("button");
      c.className = "tpl-card" + (project && project.templateId === t.id ? " active" : "");
      c.innerHTML =
        TPL.renderTemplateThumbSVG(t) +
        `<div class="tc-head"><span class="tc-dot" style="background:${t.accent}"></span>${t.name}</div>` +
        `<div class="tc-sub">${t.desc}</div>`;
      c.onclick = () => {
        if (!sourceResume) {
          alert("当前不是结构化简历工程，可先点击顶部「导入 JSON」加载 resume.json，或直接用左侧「组件积木」自由搭建。");
          return;
        }
        project = TPL.buildResumeProjectFromJSON(sourceResume, t.id);
        currentPageIdx = 0; selectedId = null;
        fitZoom(); pushHistory(); renderTemplateCards(); renderArtboard();
      };
      rGrid.appendChild(c);
    });

    const sGrid = document.getElementById("slideTplGrid");
    sGrid.innerHTML = "";
    TPL.SLIDE_TEMPLATES.forEach((t) => {
      const c = document.createElement("button");
      c.className = "tpl-card" + (project && project.templateId === t.id ? " active" : "");
      c.innerHTML =
        `<div class="tc-head"><span class="tc-dot" style="background:${t.accent}"></span>${t.name}</div>` +
        `<div class="tc-sub">${t.desc}</div>`;
      c.onclick = () => {
        project = TPL.buildSlideTemplate(t.id);
        currentPageIdx = 0; selectedId = null;
        fitZoom(); pushHistory(); renderTemplateCards(); renderArtboard();
      };
      sGrid.appendChild(c);
    });
  }

  function renderWidgets() {
    const list = document.getElementById("widgetList");
    list.innerHTML = "";
    TPL.FORMATTED_WIDGETS.forEach((w) => {
      const card = document.createElement("button");
      card.className = "widget-card";
      card.innerHTML =
        `<div class="widget-top"><span class="widget-name">${w.name}</span><span class="widget-badge">${w.badge}</span></div>` +
        `<div class="widget-desc">${w.desc}</div>`;
      card.onclick = () => {
        const el = w.create(project.width);
        addElement(el);
        openRichTextModal(el);
      };
      list.appendChild(card);
    });
  }

  function renderLayers() {
    const list = document.getElementById("layerList");
    list.innerHTML = "";
    const els = curPage().elements;
    for (let i = els.length - 1; i >= 0; i--) {
      const el = els[i];
      const item = document.createElement("div");
      item.className = "layer-item" + (el.id === selectedId ? " selected" : "");
      const icon = el.type === "text" ? "T" : el.type === "image" ? "🖼" : el.type === "line" ? "—" : "▭";
      item.innerHTML = `<span style="width:16px;text-align:center;">${icon}</span><span class="layer-name">${escHtml(el.name || el.type)}</span>`;
      const ops = document.createElement("span");
      ops.className = "layer-ops";
      const bLock = document.createElement("button");
      bLock.textContent = el.locked ? "🔒" : "🔓";
      bLock.onclick = (e) => { e.stopPropagation(); el.locked = !el.locked; pushHistory(); renderArtboard(); };
      const bDel = document.createElement("button");
      bDel.textContent = "✕";
      bDel.onclick = (e) => { e.stopPropagation(); deleteElement(el.id); };
      ops.append(bLock, bDel);
      item.appendChild(ops);
      item.onclick = () => { selectedId = el.id; renderArtboard(); };
      list.appendChild(item);
    }
  }

  function renderPagesBar() {
    const bar = document.getElementById("pagePills");
    bar.innerHTML = "";
    project.pages.forEach((p, idx) => {
      const b = document.createElement("button");
      b.className = "page-pill" + (idx === currentPageIdx ? " active" : "");
      b.textContent = `第 ${idx + 1} 页`;
      b.onclick = () => { currentPageIdx = idx; selectedId = null; renderArtboard(); };
      bar.appendChild(b);
    });
    const addBtn = document.createElement("button");
    addBtn.className = "page-pill";
    addBtn.textContent = "＋ 新建页";
    addBtn.onclick = () => {
      project.pages.push({ id: uid(), bg: "#ffffff", elements: [] });
      currentPageIdx = project.pages.length - 1; selectedId = null;
      pushHistory(); renderArtboard();
    };
    const dupBtn = document.createElement("button");
    dupBtn.className = "page-pill";
    dupBtn.textContent = "复制当前页";
    dupBtn.onclick = () => {
      const cp = clone(curPage());
      cp.id = uid(); cp.elements.forEach((e) => (e.id = uid()));
      project.pages.splice(currentPageIdx + 1, 0, cp);
      currentPageIdx += 1; selectedId = null;
      pushHistory(); renderArtboard();
    };
    bar.append(addBtn, dupBtn);
    if (project.pages.length > 1) {
      const delBtn = document.createElement("button");
      delBtn.className = "page-pill"; delBtn.style.color = "#ef4444";
      delBtn.textContent = "删除当前页";
      delBtn.onclick = () => {
        project.pages.splice(currentPageIdx, 1);
        currentPageIdx = Math.max(0, currentPageIdx - 1); selectedId = null;
        pushHistory(); renderArtboard();
      };
      bar.appendChild(delBtn);
    }
  }

  // ===== Right Contextual Inspector (Canvas Settings OR Element + Embedded Rich-Text Editor) =====
  function renderInspector() {
    const panel = document.getElementById("inspector");
    const el = selectedId ? findEl(selectedId) : null;

    if (!el) {
      const page = curPage();
      panel.innerHTML = `
        <div class="insp-title"><span>画布与页面设置</span><span style="font-size:11px;color:#10b981;font-weight:600;">免费自由编辑</span></div>
        <div class="field-group">
          <div class="sec-label">快捷画布尺寸预设</div>
          <div class="preset-list" id="presetList"></div>
        </div>
        <div class="field-group">
          <div class="sec-label">自定义画布尺寸 (px)</div>
          <div class="field-grid-2">
            <label class="f-box">宽度 (W)<input class="f-input" id="inCanvasW" type="number" min="300" max="3000" value="${project.width}" /></label>
            <label class="f-box">高度 (H)<input class="f-input" id="inCanvasH" type="number" min="300" max="4000" value="${project.height}" /></label>
          </div>
          <label class="f-box">页面背景色<input class="f-color" id="inPageBg" type="color" value="${page.bg || "#ffffff"}" /></label>
        </div>
        <div class="field-group">
          <button class="mini-btn brand" id="btnQuickAudit" style="width:100%;height:34px;">✨ 一键扫描简历去 AI 味诊断</button>
        </div>
        <div class="kbd-hint">
          <b>顺手操作技巧</b><br/>
          • <b>单击文本框</b>：右侧直接展开独立富文本编辑器<br/>
          • <b>双击文本框</b>：弹出大窗口编辑，支持一键插横线/三栏行<br/>
          • <b>⌘V 粘贴截图</b>：直接把剪贴板图片贴到画布<br/>
          • <b>方向键 / Shift+方向键</b>：1px / 10px 精准微调<br/>
          • <b>⌘Z / ⇧⌘Z / ⌘D / Delete</b>：撤销/克隆/删除
        </div>
      `;
      const pl = document.getElementById("presetList");
      CANVAS_PRESETS.forEach((pr) => {
        const b = document.createElement("button");
        b.className = "preset-btn";
        b.innerHTML = `<span>${pr.name}</span><span class="dim">${pr.w}×${pr.h}</span>`;
        b.onclick = () => { project.width = pr.w; project.height = pr.h; fitZoom(); pushHistory(); renderArtboard(); };
        pl.appendChild(b);
      });
      document.getElementById("inCanvasW").onchange = (e) => {
        project.width = Math.max(300, parseInt(e.target.value, 10) || 794);
        fitZoom(); pushHistory(); renderArtboard();
      };
      document.getElementById("inCanvasH").onchange = (e) => {
        project.height = Math.max(300, parseInt(e.target.value, 10) || 1123);
        fitZoom(); pushHistory(); renderArtboard();
      };
      document.getElementById("inPageBg").oninput = (e) => {
        page.bg = e.target.value;
        document.getElementById("artboard").style.background = page.bg;
        persistLocal();
      };
      document.getElementById("btnQuickAudit").onclick = () => window.AICopilot && window.AICopilot.openAudit();
      return;
    }

    const typeLabel = el.type === "text" ? "富文本模块" : el.type === "image" ? "图片图层" : el.type === "line" ? "分割线" : "矩形色块";

    let extra = "";
    if (el.type === "text") {
      const st = el.style || {};
      extra = `
        <div class="field-group">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span class="sec-label" style="margin:0;">独立富文本内容（实时同步画布）</span>
            <button class="mini-btn brand" id="btnPopoutRT" style="height:24px;font-size:11px;">⤢ 弹窗放大</button>
          </div>
          <div id="embeddedRTHost"></div>
        </div>
        <div class="field-group">
          <div class="sec-label">整体排版基线</div>
          <div class="field-grid-2">
            <label class="f-box">基础字号 (px)<input class="f-input" id="inFSize" type="number" step="0.5" min="8" max="120" value="${st.fontSize || 13.7}" /></label>
            <label class="f-box">行距<input class="f-input" id="inLineH" type="number" step="0.05" min="1" max="3" value="${st.lineHeight || 1.48}" /></label>
          </div>
          <div class="field-grid-4">
            <button class="mini-btn ${st.textAlign === "left" ? "active" : ""}" data-align="left">左</button>
            <button class="mini-btn ${st.textAlign === "center" ? "active" : ""}" data-align="center">中</button>
            <button class="mini-btn ${st.textAlign === "right" ? "active" : ""}" data-align="right">右</button>
            <button class="mini-btn ${st.textAlign === "justify" ? "active" : ""}" data-align="justify">两端</button>
          </div>
          <div class="field-grid-2">
            <label class="f-box">默认字色<input class="f-color" id="inTColor" type="color" value="${st.color || "#333333"}" /></label>
            <label class="f-box">字体风格
              <select class="f-select" id="inFF">
                <option value="sans" ${st.fontFamily !== TPL.SERIF_FONT ? "selected" : ""}>黑体（现代）</option>
                <option value="serif" ${st.fontFamily === TPL.SERIF_FONT ? "selected" : ""}>宋体（学术）</option>
              </select>
            </label>
          </div>
        </div>
      `;
    } else if (el.type === "image") {
      const st = el.style || {};
      extra = `
        <div class="field-group">
          <div class="sec-label">图片设置</div>
          <button class="mini-btn brand" id="btnReplaceImg" style="width:100%;">更换本地图片</button>
          <div class="field-grid-2">
            <label class="f-box">填充方式
              <select class="f-select" id="inFit">
                <option value="cover" ${st.fit !== "contain" ? "selected" : ""}>裁切填满</option>
                <option value="contain" ${st.fit === "contain" ? "selected" : ""}>完整显示</option>
              </select>
            </label>
            <label class="f-box">圆角 (px)<input class="f-input" id="inRadius" type="number" min="0" max="200" value="${st.radius || 0}" /></label>
          </div>
        </div>
      `;
    } else if (el.type === "line") {
      const st = el.style || {};
      extra = `
        <div class="field-group">
          <div class="sec-label">线条属性</div>
          <div class="field-grid-2">
            <label class="f-box">颜色<input class="f-color" id="inLineColor" type="color" value="${st.color || "#111111"}" /></label>
            <label class="f-box">粗细 (px)<input class="f-input" id="inLineThick" type="number" step="0.5" min="0.5" max="20" value="${st.thickness || 1.5}" /></label>
          </div>
        </div>
      `;
    } else if (el.type === "rect") {
      const st = el.style || {};
      extra = `
        <div class="field-group">
          <div class="sec-label">色块/卡片属性</div>
          <div class="field-grid-2">
            <label class="f-box">填充色<input class="f-color" id="inRectBg" type="color" value="${st.bg || "#f3f4f6"}" /></label>
            <label class="f-box">边框色<input class="f-color" id="inRectBd" type="color" value="${st.borderColor === "transparent" ? "#d1d5db" : (st.borderColor || "#d1d5db")}" /></label>
          </div>
          <div class="field-grid-2">
            <label class="f-box">边框粗细<input class="f-input" id="inRectBw" type="number" min="0" max="12" value="${st.borderWidth || 0}" /></label>
            <label class="f-box">圆角 (px)<input class="f-input" id="inRectRad" type="number" min="0" max="100" value="${st.radius || 0}" /></label>
          </div>
        </div>
      `;
    }

    panel.innerHTML = `
      <div class="insp-title">
        <span>${typeLabel} · ${escHtml((el.name || "").slice(0, 12))}</span>
        ${el.type === "text" ? `<button class="mini-btn brand" id="btnAiImproveEl" style="height:24px;font-size:11px;">✨ AI精修</button>` : ""}
      </div>
      ${extra}
      <div class="field-group">
        <div class="sec-label">位置与尺寸 (px)</div>
        <div class="field-grid-4">
          <label class="f-box">X<input class="f-input" id="inX" type="number" value="${el.x}" /></label>
          <label class="f-box">Y<input class="f-input" id="inY" type="number" value="${el.y}" /></label>
          <label class="f-box">W<input class="f-input" id="inW" type="number" value="${el.w}" /></label>
          <label class="f-box">H<input class="f-input" id="inH" type="number" value="${el.h}" /></label>
        </div>
      </div>
      <div class="field-group">
        <div class="sec-label">图层操作</div>
        <div class="field-grid-4">
          <button class="mini-btn" id="btnFront">置顶</button>
          <button class="mini-btn" id="btnBack">置底</button>
          <button class="mini-btn" id="btnDup">克隆</button>
          <button class="mini-btn" id="btnLock">${el.locked ? "解锁" : "锁定"}</button>
        </div>
        <button class="mini-btn danger" id="btnDel" style="width:100%;">删除此图层</button>
      </div>
    `;

    // Mount embedded Rich-Text Editor inside right panel (CanvasEditor UX!)
    if (el.type === "text") {
      const host = document.getElementById("embeddedRTHost");
      host.appendChild(buildRichTextEditorDOM(el, false));
      document.getElementById("btnPopoutRT").onclick = () => openRichTextModal(el);
      document.getElementById("btnAiImproveEl").onclick = () => window.AICopilot && window.AICopilot.toggle(true);
      document.getElementById("inFSize").onchange = (e) => { el.style.fontSize = parseFloat(e.target.value) || 13.7; pushHistory(); renderArtboard(); };
      document.getElementById("inLineH").onchange = (e) => { el.style.lineHeight = parseFloat(e.target.value) || 1.48; pushHistory(); renderArtboard(); };
      document.getElementById("inTColor").oninput = (e) => { el.style.color = e.target.value; pushHistory(); renderArtboard(); };
      panel.querySelectorAll("[data-align]").forEach((b) => {
        b.onclick = () => { el.style.textAlign = b.dataset.align; pushHistory(); renderArtboard(); };
      });
      document.getElementById("inFF").onchange = (e) => {
        el.style.fontFamily = e.target.value === "serif" ? TPL.SERIF_FONT : TPL.DEFAULT_FONT;
        pushHistory(); renderArtboard();
      };
    } else if (el.type === "image") {
      document.getElementById("btnReplaceImg").onclick = () => document.getElementById("replaceImgInput").click();
      document.getElementById("inFit").onchange = (e) => { el.style.fit = e.target.value; pushHistory(); renderArtboard(); };
      document.getElementById("inRadius").onchange = (e) => { el.style.radius = parseInt(e.target.value, 10) || 0; pushHistory(); renderArtboard(); };
    } else if (el.type === "line") {
      document.getElementById("inLineColor").oninput = (e) => { el.style.color = e.target.value; pushHistory(); renderArtboard(); };
      document.getElementById("inLineThick").onchange = (e) => { el.style.thickness = parseFloat(e.target.value) || 1.5; pushHistory(); renderArtboard(); };
    } else if (el.type === "rect") {
      document.getElementById("inRectBg").oninput = (e) => { el.style.bg = e.target.value; pushHistory(); renderArtboard(); };
      document.getElementById("inRectBd").oninput = (e) => { el.style.borderColor = e.target.value; if (!el.style.borderWidth) el.style.borderWidth = 1; pushHistory(); renderArtboard(); };
      document.getElementById("inRectBw").onchange = (e) => { el.style.borderWidth = parseInt(e.target.value, 10) || 0; pushHistory(); renderArtboard(); };
      document.getElementById("inRectRad").onchange = (e) => { el.style.radius = parseInt(e.target.value, 10) || 0; pushHistory(); renderArtboard(); };
    }

    const bindNum = (id, key) => {
      document.getElementById(id).onchange = (e) => {
        el[key] = parseInt(e.target.value, 10) || 0;
        pushHistory(); renderArtboard();
      };
    };
    bindNum("inX", "x"); bindNum("inY", "y"); bindNum("inW", "w"); bindNum("inH", "h");

    document.getElementById("btnFront").onclick = () => {
      const arr = curPage().elements; const idx = arr.findIndex((o) => o.id === el.id);
      if (idx >= 0) { arr.push(arr.splice(idx, 1)[0]); pushHistory(); renderArtboard(); }
    };
    document.getElementById("btnBack").onclick = () => {
      const arr = curPage().elements; const idx = arr.findIndex((o) => o.id === el.id);
      if (idx >= 0) { arr.unshift(arr.splice(idx, 1)[0]); pushHistory(); renderArtboard(); }
    };
    document.getElementById("btnDup").onclick = () => duplicateElement(el);
    document.getElementById("btnLock").onclick = () => { el.locked = !el.locked; pushHistory(); renderArtboard(); };
    document.getElementById("btnDel").onclick = () => deleteElement(el.id);
  }

  // ===== CRUD Elements =====
  function addElement(el) {
    curPage().elements.push(el);
    selectedId = el.id;
    pushHistory();
    renderArtboard();
  }

  function deleteElement(id) {
    const arr = curPage().elements;
    const idx = arr.findIndex((o) => o.id === id);
    if (idx >= 0) {
      arr.splice(idx, 1);
      if (selectedId === id) selectedId = null;
      pushHistory();
      renderArtboard();
    }
  }

  function duplicateElement(el) {
    const cp = clone(el);
    cp.id = uid(); cp.x += 18; cp.y += 18; cp.locked = false;
    addElement(cp);
  }

  function insertImageDataURL(dataUrl, label = "图片") {
    const img = new Image();
    img.onload = () => {
      const maxW = Math.min(280, project.width * 0.42);
      const scale = Math.min(1, maxW / img.width);
      addElement({
        id: uid(), type: "image", name: label.slice(0, 14),
        x: Math.round(project.width * 0.32), y: Math.round(project.height * 0.18),
        w: Math.round(img.width * scale), h: Math.round(img.height * scale),
        src: dataUrl,
        style: { fit: "cover", radius: 3, opacity: 1, borderWidth: 0, borderColor: "#d1d5db" },
      });
    };
    img.src = dataUrl;
  }

  function fitZoom() {
    const stage = document.getElementById("stage");
    if (!stage) return;
    const availW = Math.max(400, stage.clientWidth - 60);
    const availH = Math.max(400, stage.clientHeight - 60);
    zoom = Math.min(1, Math.max(0.45, Math.min(availW / project.width, availH / project.height)));
    zoom = Math.round(zoom * 20) / 20;
  }

  function buildPrintPages() {
    updateDynamicPageStyle();
    const pc = document.getElementById("printContainer");
    pc.innerHTML = "";
    project.pages.forEach((p) => {
      const pg = document.createElement("div");
      pg.className = "print-page";
      pg.style.width = project.width + "px";
      pg.style.height = project.height + "px";
      pg.style.background = p.bg || "#ffffff";
      p.elements.forEach((el) => pg.appendChild(createElementDOM(el, true)));
      pc.appendChild(pg);
    });
  }

  function downloadText(filename, text) {
    const blob = new Blob([text], { type: "application/json;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = filename; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ===== Init =====
  async function init() {
    // Left Tabs
    document.querySelectorAll(".panel-tab").forEach((tab) => {
      tab.onclick = () => {
        document.querySelectorAll(".panel-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById("tabTemplates").style.display = tab.dataset.tab === "templates" ? "flex" : "none";
        document.getElementById("tabWidgets").style.display = tab.dataset.tab === "widgets" ? "flex" : "none";
        document.getElementById("tabLayers").style.display = tab.dataset.tab === "layers" ? "flex" : "none";
      };
    });

    // Empty stage click -> deselect
    document.getElementById("stage").addEventListener("mousedown", (e) => {
      if (e.target.id === "stage" || e.target.id === "artboard") {
        selectedId = null;
        renderArtboard();
      }
    });

    // Modal controls
    document.getElementById("rtModalDone").onclick = closeRichTextModal;
    document.getElementById("rtModalMask").addEventListener("mousedown", (e) => {
      if (e.target.id === "rtModalMask") closeRichTextModal();
    });
    document.getElementById("rtModalAiFix").onclick = () => {
      closeRichTextModal();
      if (window.AICopilot) window.AICopilot.toggle(true);
    };

    // AI Drawer Toggle & Jobs Hub
    document.getElementById("btnToggleAI").onclick = () => window.AICopilot && window.AICopilot.toggle();
    document.getElementById("btnOpenJobs").onclick = () => window.JobsHub && window.JobsHub.open();
    document.getElementById("jobsModalMask").addEventListener("mousedown", (e) => {
      if (e.target.id === "jobsModalMask" && window.JobsHub) window.JobsHub.close();
    });

    // PDF / DOCX / TXT Resume Upload -> Auto Parse into Canvas!
    document.getElementById("btnImportPdf").onclick = () => document.getElementById("pdfResumeInput").click();
    document.getElementById("pdfResumeInput").onchange = (e) => {
      const f = e.target.files[0]; if (!f) return;
      const btn = document.getElementById("btnImportPdf");
      const oldLabel = btn.textContent;
      btn.textContent = "解析中…"; btn.disabled = true;
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const res = await fetch("/api/parse-resume", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ filename: f.name, dataBase64: reader.result, useLlm: false }),
          });
          const j = await res.json();
          if (!res.ok || !j.ok || !j.resume) throw new Error(j.error || "请通过 serve_editor.py 启动服务以使用本地 PDF 解析");
          sourceResume = clone(j.resume);
          const keepTpl = (project && project.templateId && TPL.RESUME_TEMPLATES.some((t) => t.id === project.templateId)) ? project.templateId : "ce-lbz";
          project = TPL.buildResumeProjectFromJSON(sourceResume, keepTpl);
          currentPageIdx = 0; selectedId = null;
          fitZoom(); pushHistory(); renderTemplateCards(); renderArtboard();
          alert(`✅ 已自动解析《${f.name}》进画布${sourceResume.basics && sourceResume.basics.photo ? "（含自动提取证件照）" : ""}！现在可以直接换模板、双击编辑或点击右上角做 JD 匹配。`);
        } catch (err) {
          alert("导入解析失败：" + err.message);
        } finally {
          btn.textContent = oldLabel; btn.disabled = false;
        }
      };
      reader.readAsDataURL(f);
      e.target.value = "";
    };

    // Topbar Insert Controls
    document.getElementById("btnAddText").onclick = () => {
      const el = {
        id: uid(), type: "text", name: "新富文本模块",
        x: 36, y: Math.round(project.height * 0.22), w: Math.min(722, project.width - 72), h: 118,
        html:
          `<div class="rt-sec-title" style="font-size:16.5px;font-weight:700;color:#111111;">模块标题</div>` +
          `<hr class="rt-hr" style="border:none;border-top:1.2px solid #d1d5db;margin:4px 0 7px 0;" />` +
          `<div class="rt-bullet"><span style="color:#111111;font-weight:700;margin-right:4px;">•</span><b style="color:#000000;">要点一：</b>在独立编辑窗里输入内容，自动保持标准横线与排版。</div>`,
        style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: TPL.DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
      };
      addElement(el);
      openRichTextModal(el);
    };

    document.getElementById("btnAddImg").onclick = () => document.getElementById("imgFileInput").click();
    document.getElementById("imgFileInput").onchange = (e) => {
      const f = e.target.files[0]; if (!f) return;
      const r = new FileReader();
      r.onload = () => insertImageDataURL(r.result, f.name);
      r.readAsDataURL(f);
      e.target.value = "";
    };
    document.getElementById("replaceImgInput").onchange = (e) => {
      const f = e.target.files[0]; const el = findEl(selectedId);
      if (!f || !el || el.type !== "image") return;
      const r = new FileReader();
      r.onload = () => { el.src = r.result; pushHistory(); renderArtboard(); };
      r.readAsDataURL(f);
      e.target.value = "";
    };

    // Clipboard ⌘V image paste onto canvas!
    window.addEventListener("paste", (e) => {
      if (document.activeElement && (document.activeElement.isContentEditable || ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName))) {
        return;
      }
      const items = (e.clipboardData && e.clipboardData.items) || [];
      for (const item of items) {
        if (item.type && item.type.startsWith("image/")) {
          const blob = item.getAsFile();
          if (blob) {
            const r = new FileReader();
            r.onload = () => insertImageDataURL(r.result, "粘贴截图");
            r.readAsDataURL(blob);
            e.preventDefault();
            break;
          }
        }
      }
    });

    document.getElementById("btnAddLine").onclick = () => {
      addElement({
        id: uid(), type: "line", name: "分割线",
        x: 36, y: Math.round(project.height * 0.3), w: project.width - 72, h: 8,
        style: { color: "#111111", thickness: 1.5 },
      });
    };
    document.getElementById("btnAddRect").onclick = () => {
      addElement({
        id: uid(), type: "rect", name: "色块卡片",
        x: Math.round(project.width * 0.2), y: Math.round(project.height * 0.25), w: 260, h: 120,
        style: { bg: "#F3F4F6", borderColor: "#D1D5DB", borderWidth: 1, radius: 8, opacity: 1 },
      });
    };

    // Undo / Redo / Zoom / Grid
    document.getElementById("btnUndo").onclick = () => {
      if (historyIdx <= 0) return;
      historyIdx--;
      const s = JSON.parse(history[historyIdx]);
      project = s.project; currentPageIdx = s.currentPageIdx; selectedId = null;
      updateHistoryButtons(); renderArtboard();
    };
    document.getElementById("btnRedo").onclick = () => {
      if (historyIdx >= history.length - 1) return;
      historyIdx++;
      const s = JSON.parse(history[historyIdx]);
      project = s.project; currentPageIdx = s.currentPageIdx; selectedId = null;
      updateHistoryButtons(); renderArtboard();
    };
    document.getElementById("btnZoomOut").onclick = () => { zoom = Math.max(0.35, Math.round((zoom - 0.1) * 100) / 100); renderArtboard(); };
    document.getElementById("btnZoomIn").onclick = () => { zoom = Math.min(1.5, Math.round((zoom + 0.1) * 100) / 100); renderArtboard(); };
    document.getElementById("btnGrid").onclick = (e) => { showGrid = !showGrid; e.currentTarget.classList.toggle("active", showGrid); renderArtboard(); };

    // Import JSON (supports Studio Project / Resume-Craft JSON / WindrunnerMax CanvasEditor JSON!)
    document.getElementById("btnImportFile").onclick = () => document.getElementById("jsonFileInput").click();
    document.getElementById("jsonFileInput").onchange = (e) => {
      const f = e.target.files[0]; if (!f) return;
      const r = new FileReader();
      r.onload = () => {
        try {
          const obj = JSON.parse(r.result);
          if (obj.pages && Array.isArray(obj.pages)) {
            project = obj;
          } else if (obj.deltaSetLike || (obj.origin && obj.origin.deltaSetLike)) {
            project = TPL.importCanvasEditorJSON(obj);
          } else if (obj.basics && obj.education) {
            sourceResume = clone(obj);
            project = TPL.buildResumeProjectFromJSON(obj, (obj.style && obj.style.template) || "ce-lbz");
          } else {
            throw new Error("支持 Studio 工程 / resume.json / CanvasEditor 导出 JSON");
          }
          currentPageIdx = 0; selectedId = null;
          fitZoom(); pushHistory(); renderTemplateCards(); renderArtboard();
        } catch (err) { alert("导入失败：" + err.message); }
      };
      r.readAsText(f, "utf-8");
      e.target.value = "";
    };

    document.getElementById("btnExportProject").onclick = () => {
      downloadText(`${(project.title || "studio").replace(/\s+/g, "_")}.json`, JSON.stringify(project, null, 2));
    };
    document.getElementById("btnExportCanvasEditor").onclick = () => {
      if (sourceResume && window.exportToCanvasEditorJSON) {
        downloadText("canvaseditor-resume.json", JSON.stringify(window.exportToCanvasEditorJSON(sourceResume), null, 2));
      } else {
        alert("请先导入结构化 resume.json 后再导出 CanvasEditor 兼容 JSON。");
      }
    };
    document.getElementById("btnExportPdf").onclick = () => { buildPrintPages(); window.print(); };
    document.getElementById("btnSaveServer").onclick = async () => {
      const r = await fetch("/api/resume", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(project, null, 2),
      });
      if (r.ok) alert("已保存回本地工程文件！");
    };

    // Keyboard shortcuts
    window.addEventListener("keydown", (e) => {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key === "\\") {
        e.preventDefault();
        const bothHidden = leftCollapsed && rightCollapsed;
        leftCollapsed = !bothHidden;
        rightCollapsed = !bothHidden;
        applyPanelCollapse(true);
        return;
      }
      if (e.key === "Escape") {
        if (modalElId) { closeRichTextModal(); return; }
        selectedId = null; renderArtboard(); return;
      }
      if (modalElId) return;
      if (document.activeElement && (document.activeElement.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName))) return;

      if (mod && e.key.toLowerCase() === "z") {
        e.preventDefault();
        (e.shiftKey ? document.getElementById("btnRedo") : document.getElementById("btnUndo")).click();
      } else if (mod && e.key.toLowerCase() === "c" && selectedId) {
        clipboardEl = clone(findEl(selectedId));
      } else if (mod && e.key.toLowerCase() === "v" && clipboardEl) {
        e.preventDefault(); duplicateElement(clipboardEl);
      } else if (mod && e.key.toLowerCase() === "d" && selectedId) {
        e.preventDefault(); duplicateElement(findEl(selectedId));
      } else if ((e.key === "Delete" || e.key === "Backspace") && selectedId) {
        e.preventDefault(); deleteElement(selectedId);
      } else if (selectedId && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
        const el = findEl(selectedId);
        if (!el || el.locked) return;
        e.preventDefault();
        const step = e.shiftKey ? 10 : 1;
        if (e.key === "ArrowUp") el.y -= step;
        if (e.key === "ArrowDown") el.y += step;
        if (e.key === "ArrowLeft") el.x -= step;
        if (e.key === "ArrowRight") el.x += step;
        pushHistory(); renderArtboard();
      }
    });

    // Data Loading Pipeline
    const params = new URLSearchParams(location.search);
    const tplParam = params.get("template");
    const isPrintMode = params.get("print") === "1";

    if (isPrintMode && tplParam && ["ppt-cover", "xhs-card"].includes(tplParam)) {
      project = TPL.buildSlideTemplate(tplParam);
      document.body.classList.add("print-mode");
      buildPrintPages();
      return;
    }

    let loaded = null;
    const dataUrl = params.get("data");
    if (dataUrl) {
      try { const r = await fetch(dataUrl); if (r.ok) loaded = await r.json(); } catch (e) {}
    }
    if (!loaded && location.protocol.startsWith("http")) {
      try {
        const r = await fetch("/api/resume");
        if (r.ok) { loaded = await r.json(); document.getElementById("btnSaveServer").style.display = "inline-flex"; }
      } catch (e) {}
    }
    if (!loaded && !isPrintMode) {
      try { const ls = localStorage.getItem(LS_KEY); if (ls) loaded = JSON.parse(ls); } catch (e) {}
    }
    if (!loaded) {
      try { const r = await fetch("../schema/sample_resume.json"); if (r.ok) loaded = await r.json(); } catch (e) {}
    }

    const mappedTpl = tplParam === "classic-bw" ? "ce-lbz" : tplParam === "tech-blue" ? "ce-czy" : tplParam;

    if (mappedTpl && ["ppt-cover", "xhs-card"].includes(mappedTpl)) {
      if (loaded && loaded.basics) sourceResume = clone(loaded);
      project = TPL.buildSlideTemplate(mappedTpl);
    } else if (loaded && loaded.pages && Array.isArray(loaded.pages)) {
      project = loaded;
    } else if (loaded && (loaded.deltaSetLike || (loaded.origin && loaded.origin.deltaSetLike))) {
      project = TPL.importCanvasEditorJSON(loaded);
    } else if (loaded && loaded.basics) {
      sourceResume = clone(loaded);
      project = TPL.buildResumeProjectFromJSON(loaded, mappedTpl || "ce-lbz");
    } else {
      project = TPL.buildSlideTemplate("ppt-cover");
    }

    if (isPrintMode) {
      document.body.classList.add("print-mode");
      buildPrintPages();
      return;
    }

    // Wire AI Copilot Bridge
    if (window.AICopilot) {
      await window.AICopilot.init({
        getProject: () => project,
        getCurrentPageIdx: () => currentPageIdx,
        getSelectedEl: () => (selectedId ? findEl(selectedId) : null),
        selectEl: (id) => { selectedId = id; renderArtboard(); },
        updateElHtml: (id, html, autoGrow) => {
          const el = findEl(id);
          if (!el) return;
          el.html = html;
          renderArtboard();
          if (autoGrow) {
            const inner = document.querySelector(`.el-box[data-id="${el.id}"] .el-text-inner`);
            if (inner) { el.h = Math.max(40, inner.scrollHeight + 8); renderArtboard(); }
          }
          pushHistory();
        },
        insertFormattedModule: (name, html) => {
          const el = {
            id: uid(), type: "text", name,
            x: 36, y: 180, w: Math.min(722, project.width - 72), h: 160, html,
            style: { fontSize: 13.7, lineHeight: 1.48, color: "#333333", fontFamily: TPL.DEFAULT_FONT, textAlign: "left", bg: "transparent", radius: 0 },
          };
          addElement(el);
          const inner = document.querySelector(`.el-box[data-id="${el.id}"] .el-text-inner`);
          if (inner) { el.h = Math.max(60, inner.scrollHeight + 8); renderArtboard(); }
          pushHistory();
        },
      });
    }

    // Collapsible Left & Right Panels (Edge Handles + Topbar Icons)
    const toggleLeft = () => { leftCollapsed = !leftCollapsed; applyPanelCollapse(true); };
    const toggleRight = () => { rightCollapsed = !rightCollapsed; applyPanelCollapse(true); };
    document.getElementById("edgeToggleLeft").onclick = toggleLeft;
    document.getElementById("btnToggleLeftTop").onclick = toggleLeft;
    document.getElementById("edgeToggleRight").onclick = toggleRight;
    document.getElementById("btnToggleRightTop").onclick = toggleRight;

    // Optional URL query params for QA inspection (?openAI=1|jd|chat|interview or ?collapseBoth=1)
    if (params.get("collapseBoth") === "1") {
      leftCollapsed = true;
      rightCollapsed = true;
      applyPanelCollapse(false);
    } else {
      applyPanelCollapse(false);
    }
    fitZoom();
    renderTemplateCards();
    renderWidgets();
    pushHistory();
    renderArtboard();

    if (params.get("selectIdx")) {
      const idx = parseInt(params.get("selectIdx"), 10);
      if (curPage().elements[idx]) { selectedId = curPage().elements[idx].id; renderArtboard(); }
    }
    if (params.get("openModal")) {
      const idx = parseInt(params.get("openModal"), 10);
      if (curPage().elements[idx]) openRichTextModal(curPage().elements[idx]);
    }
    if (window.JobsHub) {
      window.JobsHub.init((job) => {
        if (window.AICopilot) window.AICopilot.openWithJob(job);
      });
    }
    if (params.get("openJobs") === "1" && window.JobsHub) {
      window.JobsHub.open();
    }
    const tailorJobId = params.get("tailorJob");
    if (tailorJobId && window.AICopilot) {
      try {
        const r = await fetch("/api/jobs");
        if (r.ok) {
          const jdb = await r.json();
          const hit = (jdb.jobs || []).find((x) => x.id === tailorJobId);
          if (hit) window.AICopilot.openWithJob(hit);
        }
      } catch (e) {}
    }
    const openAiParam = params.get("openAI");
    if (openAiParam && window.AICopilot) {
      if (["jd", "chat", "interview", "config"].includes(openAiParam)) {
        window.AICopilot.openTab(openAiParam);
      } else if (openAiParam === "1") {
        window.AICopilot.toggle(true);
      }
    }
  }

  init();
})();
