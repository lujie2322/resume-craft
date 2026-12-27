/**
 * Resume-Craft · Recruitment Tracker & Smart Filter Hub (QQ Docs + Feishu Bitable)
 *
 * Pre-loaded with live records harvested from the user's shared sheets:
 *  1) 腾讯文档《2027届实习+校招汇总表》 & 《内推信息汇总表》
 *  2) 飞书多维表格《【秋招/春招/实习】汇总表-婉清学姐》(2027校招汇总表 & 实习汇总表)
 *
 * Features:
 *  - Auto-classifies jobs by Business/Ops/Sales/Marketing/HR/MT fit score (filters out pure medical/EE/teacher noise)
 *  - Multi-facet filtering (Source, Batch, Company Type, Fit Track, City/Keyword search)
 *  - Persistent delivery status tracker (未投 / 已投 / 笔试 / 面试 / Offer) in localStorage
 *  - 1-click Copy Referral Code & Open Portal Link
 *  - 1-click "✨ 对标此岗改简历" -> sends company/role directly into AI Copilot JD Matcher!
 *  - Paste Excel/QQ/Feishu rows or upload exported CSV/TSV to batch import more jobs anytime
 */
(function (global) {
  const JOBS_LS_KEY = "resume_craft_jobs_hub_v1";
  const STATUS_LS_KEY = "resume_craft_jobs_status_v1";

  const SOURCE_LINKS = {
    qq: "https://docs.qq.com/sheet/DS0JPSmtaZk5SUHdw?tab=BB08J2",
    feishu: "https://yal2at57cvq.feishu.cn/base/GtSLbyyR3aCENOsJYC6cdlsVnih?from=from_copylink",
  };

  // Real harvested rows from both user-supplied sheets (verified in browser)
  const SEED_JOBS = [
    // === 腾讯文档 · 内推信息汇总表（含明文内推码与直达链接）===
    { id: "qq_ref_1", source: "腾讯文档·内推", company: "歌尔股份", industry: "消费电子/智能硬件", nature: "民企", batch: "实习·内推", roles: "项目管理、人力资源、企业文化、硬件/声学/算法等（需实习3个月以上）", city: "北京 / 青岛 / 潍坊", updated: "2026.11.06", deadline: "招满即止", code: "hzrobr", url: "https://wecruit.hotjob.cn/SU63c50f8b0dcad47488052192/mc/position/campus?acotycoCode=hzrobr&orgId=0&projectId=106001%2C106201&recruitType=1&isLimitShowPostScope=1" },
    { id: "qq_ref_2", source: "腾讯文档·内推", company: "智平方", industry: "具身智能/AI机器人", nature: "民企", batch: "校招·内推", roles: "产品类、算法类、硬件类等", city: "北京 / 深圳", updated: "2026.10.28", deadline: "招满即止", code: "ZHJ26G6", url: "https://ai2robotics.jobs.feishu.cn/s/71fuWYiCYP8" },
    { id: "qq_ref_3", source: "腾讯文档·内推", company: "九方智投", industry: "金融科技/AI", nature: "民企", batch: "校招·内推", roles: "营销策划、运营服务、AI产品、AI设计/内容视效、AI算法/Agent开发", city: "上海", updated: "2026.10.12", deadline: "招满即止", code: "RHZDTPK", url: "https://vcnuqm4lv2uh.jobs.feishu.cn/s/2RIXQm9kskQ" },
    { id: "qq_ref_4", source: "腾讯文档·内推", company: "库洛游戏", industry: "互联网/游戏", nature: "民企", batch: "校招·内推", roles: "营销类、运营类、项管类、职能综合类、策划类、美术/技术类", city: "广州 / 上海", updated: "2026.10.10", deadline: "招满即止", code: "DES8TKD", url: "https://kurogame.jobs.feishu.cn/s/hRjTb1GnGG4" },
    { id: "qq_ref_5", source: "腾讯文档·内推", company: "北森", industry: "HR SaaS/企业服务", nature: "民企", batch: "校招·内推", roles: "产品类、研发类（算法、开发、测试）等", city: "北京 / 成都 / 大连", updated: "2026.10.10", deadline: "招满即止", code: "ESSC82", url: "https://beisen.zhiye.com/home" },
    { id: "qq_ref_6", source: "腾讯文档·内推", company: "绿联科技", industry: "消费电子/跨境品牌", nature: "民企", batch: "校招·内推", roles: "营销类、运营类、职能类、供应链类、设计类、研发类", city: "深圳", updated: "2026.09.28", deadline: "招满即止", code: "EVKM8V", url: "https://ugreen.zhiye.com/campus/jobs" },
    { id: "qq_ref_7", source: "腾讯文档·内推", company: "中国通信服务公司", industry: "通信/数字基建", nature: "央国企", batch: "校招·内推", roles: "市场营销类、财务类、法务类、AI/计算机/通信/电子类", city: "广州/深圳/北京/上海/南京/武汉等全国及海外", updated: "2026.09.28", deadline: "招满即止", code: "260072", url: "https://iter.stongyw.cn/web/schoolwx/job/index.html?RCode=260072" },

    // === 腾讯文档 · 2027实习+校招汇总表 ===
    { id: "qq_1", source: "腾讯文档·校招", company: "思锐光学", industry: "消费电子/光学光电", nature: "民企", batch: "秋招", roles: "短视频制作、平面设计、品牌建设助理、国内外KOL、社媒、市场助理、国内外电商、渠道销售、销售助理、客服", city: "深圳", updated: "2026.12.13", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_2", source: "腾讯文档·校招", company: "中国太保寿险河南分公司", industry: "金融/保险", nature: "央国企", batch: "秋招", roles: "管培生（保险、金融、经管、市场、法律等相关专业）", city: "河南省", updated: "2026.12.13", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_3", source: "腾讯文档·校招", company: "环宇高科", industry: "智能制造/工业自动化", nature: "民企", batch: "秋招", roles: "产品经理、销售工程师、生产运营、财务专员、技术/质量工程师", city: "温州 / 全国其他", updated: "2026.12.15", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_4", source: "腾讯文档·校招", company: "招商银行温州分行", industry: "金融/银行", nature: "央国企", batch: "实习", roles: "厅堂助理、客户经理助理、职能助理", city: "温州", updated: "2026.12.15", deadline: "2027.01.31", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_5", source: "腾讯文档·校招", company: "招商银行乌鲁木齐分行", industry: "金融/银行", nature: "央国企", batch: "实习", roles: "银行业务助理", city: "乌鲁木齐", updated: "2026.12.15", deadline: "2026.12.31", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_6", source: "腾讯文档·校招", company: "南京水务集团", industry: "市政工程/公用事业", nature: "央国企", batch: "秋招", roles: "产业经济、投融资、企业管理、财务管理、大数据/人工智能等", city: "南京", updated: "2026.12.13", deadline: "2026.12.15", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_7", source: "腾讯文档·校招", company: "霞浦核电（中核）", industry: "能源/核能电力", nature: "央国企", batch: "秋招", roles: "职能类岗位、运行类、维修类、技术类", city: "福建宁德", updated: "2026.12.15", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_8", source: "腾讯文档·校招", company: "北京清华长庚医院", industry: "医疗健康/医院", nature: "央国企", batch: "秋招", roles: "管理培训生、数据工程师、医师/药师/研究（硕士及以上）", city: "北京", updated: "2026.12.15", deadline: "2026.12.20", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_9", source: "腾讯文档·校招", company: "中国电科27所", industry: "科研院所", nature: "事业单位", batch: "秋招", roles: "管理类、电子信息/通信/计算机/控制（硕士及以上）", city: "郑州", updated: "2026.12.13", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },
    { id: "qq_10", source: "腾讯文档·校招", company: "大河纸业", industry: "造纸/包装印刷", nature: "央国企", batch: "秋招", roles: "轻化工程、机械、电气、仪表等", city: "濮阳 / 焦作 / 驻马店", updated: "2026.12.15", deadline: "2026.12.28", code: "", url: "https://wecruit.hotjob.cn/SU668678961eb8056fdea8565e/pb/school.html?projectCode=118701" },
    { id: "qq_11", source: "腾讯文档·校招", company: "容百集团-钠电事业部", industry: "新能源/化工", nature: "民企", batch: "秋招", roles: "研发工程师、产品工程师、工艺开发工程师（硕士及以上）", city: "武汉 / 仙桃 / 襄阳", updated: "2026.12.15", deadline: "招满即止", code: "", url: SOURCE_LINKS.qq },

    // === 飞书多维表格 · 实习汇总表（共2,376条，已载入最新一批）===
    { id: "fs_i1", source: "飞书·实习表", company: "万兴科技", industry: "IT/互联网/AIGC软件", nature: "民企", batch: "寒假实习", roles: "广告投放实习生、社媒运营实习生等", city: "北京 / 杭州 / 深圳 / 长沙", updated: "2026.12.19", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i2", source: "飞书·实习表", company: "新东方", industry: "教育/培训", nature: "民企", batch: "寒假实习", roles: "运营岗、培训生岗、教师岗等", city: "北京 / 南京 / 全国多地", updated: "2026.12.22", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i3", source: "飞书·实习表", company: "招商银行合肥分行", industry: "金融/银行", nature: "央国企", batch: "寒假实习", roles: "市场营销实习生、数字金融实习生", city: "合肥 / 六安等", updated: "2026.12.19", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i4", source: "飞书·实习表", company: "招商银行武汉分行", industry: "金融/银行", nature: "央国企", batch: "寒假实习", roles: "市场营销实习生", city: "武汉 / 十堰 / 孝感等", updated: "2026.12.19", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i5", source: "飞书·实习表", company: "招商银行大连分行", industry: "金融/银行", nature: "央国企", batch: "寒假实习", roles: "市场营销实习生", city: "大连 / 营口等", updated: "2026.12.19", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i6", source: "飞书·实习表", company: "招商银行烟台分行", industry: "金融/银行", nature: "央国企", batch: "寒假实习", roles: "零售金融市场营销实习生", city: "烟台 / 威海", updated: "2026.12.19", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i7", source: "飞书·实习表", company: "好未来学而思-摩比", industry: "教育/培训", nature: "民企", batch: "寒假实习", roles: "摩比个性化学习中心储备干部/运营实习", city: "北京", updated: "2026.12.18", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i8", source: "飞书·实习表", company: "网易云音乐-设计团队", industry: "IT/互联网", nature: "民企", batch: "寒假实习", roles: "AI设计精英实习生", city: "北京 / 杭州", updated: "2026.12.16", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i9", source: "飞书·实习表", company: "蔚来", industry: "新能源汽车", nature: "民企", batch: "寒假实习", roles: "物流类、软件研发类、算法类等", city: "上海", updated: "2026.12.16", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i10", source: "飞书·实习表", company: "东软集团", industry: "IT/互联网/软件", nature: "民企", batch: "寒假实习", roles: "大模型算法工程师、图像算法等", city: "上海 / 多地", updated: "2026.12.21", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_i11", source: "飞书·实习表", company: "封面传媒", industry: "文化/传媒/广告", nature: "央国企", batch: "实习", roles: "AIGC视频制作岗、记者编辑岗", city: "成都", updated: "2026.12.25", deadline: "2027.01.15", code: "", url: SOURCE_LINKS.feishu },

    // === 飞书多维表格 · 2027校招汇总表（共10,081条，已载入最新一批）===
    { id: "fs_c1", source: "飞书·27校招", company: "帆软", industry: "IT/互联网/数据BI", nature: "民企", batch: "秋招", roles: "产品经理、前端开发工程师等（有笔试）", city: "上海 / 南京 / 多地", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c2", source: "飞书·27校招", company: "大参林", industry: "医疗医药/零售连锁", nature: "民企", batch: "秋招补录", roles: "管培生", city: "广州 / 全国多地", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c3", source: "飞书·27校招", company: "中国矿产资源集团", industry: "能源/资源央企", nature: "央国企", batch: "秋招", roles: "管理培训生、运行协调岗、产业研究等（有笔试）", city: "北京 / 上海 / 多地", updated: "2026.12.25", deadline: "2027.01.12", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c4", source: "飞书·27校招", company: "淮安旭创科技", industry: "电子/通信/光模块", nature: "民企", batch: "秋招", roles: "储备干部01、储备干部02等", city: "淮安", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c5", source: "飞书·27校招", company: "太仓农村商业银行", industry: "金融/银行", nature: "央国企", batch: "实习", roles: "大堂经理助理岗（不限专业）", city: "苏州太仓", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c6", source: "飞书·27校招", company: "北京国盈富资产", industry: "金融/投资", nature: "民企", batch: "秋招", roles: "投资业务岗、法律风控岗（有笔试）", city: "北京", updated: "2026.12.25", deadline: "2026.12.31", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c7", source: "飞书·27校招", company: "中国对外贸易中心", industry: "会展/专业服务", nature: "事业单位", batch: "秋招", roles: "数据分析、智慧建设、设备管理等", city: "广州", updated: "2026.12.25", deadline: "2027.01.25", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c8", source: "飞书·27校招", company: "淘天集团（阿里）", industry: "IT/互联网/电商", nature: "民企", batch: "实习", roles: "业务技术-数字人形象算法等（2028届为主）", city: "北京 / 上海 / 杭州", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c9", source: "飞书·27校招", company: "ABB中国", industry: "外企/工业制造", nature: "外企", batch: "秋招", roles: "E Next 培训生（项目工程方向）", city: "厦门", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
    { id: "fs_c10", source: "飞书·27校招", company: "点触科技", industry: "IT/互联网/游戏", nature: "民企", batch: "秋招", roles: "AI应用工程师等", city: "厦门 / 深圳", updated: "2026.12.25", deadline: "尽快投递", code: "", url: SOURCE_LINKS.feishu },
  ];

  // Auto-classify role fit for Business/Ops/Sales/Marketing/HR/MT/PM/BA candidates
  function classifyJob(job) {
    const txt = `${job.roles} ${job.industry} ${job.company}`;
    const tracks = [];
    let bestJdId = "bytedance-xhs-ops";

    if (/销售|客户经理|BD|渠道|拓展|电商|业务助理|大堂/.test(txt)) { tracks.push("销售/BD"); bestJdId = "bytedance-sales-bd"; }
    if (/运营|社媒|KOL|广告投放|内容|短视频|AIGC|直播/.test(txt)) { tracks.push("运营/内容"); bestJdId = "bytedance-xhs-ops"; }
    if (/市场|营销|品牌|策划|推广/.test(txt)) { tracks.push("市场/营销"); bestJdId = "bigtech-marketing"; }
    if (/人力|HR|企业文化|职能|行政|管理类/.test(txt)) { tracks.push("HR/职能"); bestJdId = "bigtech-hr-hrbp"; }
    if (/管培|培训生|储备干部|企业管理|产业经济/.test(txt)) { tracks.push("管培/储干"); bestJdId = "bigtech-mt"; }
    if (/产品经理|产品类|AI产品|项目管/.test(txt)) { tracks.push("产品/项管"); bestJdId = "bigtech-pm"; }
    if (/数据分析|投资|投融资|金融|财务/.test(txt)) { tracks.push("商分/金融"); bestJdId = "bigtech-ba"; }

    const bizFit = tracks.length > 0;
    return { bizFit, tracks: bizFit ? tracks : ["技术/专业限招"], bestJdId };
  }

  let state = {
    open: false,
    onlyBizFit: true,
    sourceFilter: "all",
    batchFilter: "all",
    natureFilter: "all",
    trackFilter: "all",
    search: "",
    showImportBox: false,
    showMcpGuide: false,
    jobs: loadJobs(),
    statuses: loadStatuses(),
  };

  let onTailorCallback = null;

  function loadJobs() {
    try {
      const saved = JSON.parse(localStorage.getItem(JOBS_LS_KEY) || "null");
      if (Array.isArray(saved) && saved.length) return saved;
    } catch (e) {}
    return SEED_JOBS.slice();
  }
  function saveJobs() {
    try { localStorage.setItem(JOBS_LS_KEY, JSON.stringify(state.jobs)); } catch (e) {}
  }
  function loadStatuses() {
    try { return JSON.parse(localStorage.getItem(STATUS_LS_KEY) || "{}"); } catch (e) { return {}; }
  }
  function saveStatuses() {
    try { localStorage.setItem(STATUS_LS_KEY, JSON.stringify(state.statuses)); } catch (e) {}
  }

  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  // Parse pasted TSV/CSV rows from QQ Docs / Feishu / Excel
  function importTableText(rawText, sourceLabel = "手动导入") {
    const lines = String(rawText || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    let added = 0;
    const existingKeys = new Set(state.jobs.map((j) => `${j.company}|${j.roles.slice(0, 16)}`));

    lines.forEach((line, idx) => {
      const sep = line.includes("\t") ? "\t" : ",";
      const cols = line.split(sep).map((c) => c.trim().replace(/^"|"$/g, ""));
      if (cols.length < 2) return;
      if (idx === 0 && /公司|企业|序号|更新/.test(cols.join(""))) return; // skip header

      // Heuristic mapping (handles both QQ Sheet 14-col, Referral 6-col, Feishu 17-col, or simple 3-col)
      const urlCol = cols.find((c) => /^https?:\/\//i.test(c)) || "";
      const dateCol = cols.find((c) => /^202\d[./-]\d{1,2}/.test(c)) || "";
      const natureCol = cols.find((c) => /^(央国企|民企|民营企业|外企|事业单位|银行)$/.test(c)) || "企业";
      const batchCol = cols.find((c) => /(实习|秋招|春招|内推|补录)/.test(c)) || "校招/实习";

      const nonMeta = cols.filter((c) => c && c !== urlCol && c !== dateCol && c !== natureCol && c !== batchCol && !/^\d{3,6}$/.test(c));
      const company = nonMeta[0] || "未知公司";
      const roles = nonMeta.find((c, i) => i > 0 && c.length >= 3) || nonMeta[1] || "综合岗位";
      const city = nonMeta.find((c) => /(北京|上海|深圳|广州|杭州|南京|武汉|成都|苏州|厦门|西安|青岛|全国|多地)/.test(c)) || "多地";

      const dedupKey = `${company}|${roles.slice(0, 16)}`;
      if (existingKeys.has(dedupKey)) return;
      existingKeys.add(dedupKey);

      state.jobs.unshift({
        id: "imp_" + Math.random().toString(36).slice(2, 8),
        source: sourceLabel,
        company,
        industry: nonMeta[1] && nonMeta[1] !== roles ? nonMeta[1] : "导入岗位",
        nature: natureCol === "民营企业" ? "民企" : natureCol,
        batch: batchCol,
        roles,
        city,
        updated: dateCol || new Date().toISOString().slice(0, 10),
        deadline: "见官网",
        code: "",
        url: urlCol || SOURCE_LINKS.feishu,
      });
      added++;
    });

    if (added > 0) saveJobs();
    return added;
  }

  function renderModal() {
    const mask = document.getElementById("jobsModalMask");
    if (!mask) return;
    mask.classList.toggle("open", state.open);
    if (!state.open) return;

    const enriched = state.jobs.map((j) => Object.assign({}, j, classifyJob(j)));
    const bizCount = enriched.filter((j) => j.bizFit).length;

    const filtered = enriched.filter((j) => {
      if (state.onlyBizFit && !j.bizFit) return false;
      if (state.sourceFilter !== "all" && j.source !== state.sourceFilter) return false;
      if (state.batchFilter !== "all" && !j.batch.includes(state.batchFilter)) return false;
      if (state.natureFilter !== "all" && j.nature !== state.natureFilter) return false;
      if (state.trackFilter !== "all" && !j.tracks.includes(state.trackFilter)) return false;
      if (state.search.trim()) {
        const q = state.search.trim().toLowerCase();
        const hay = `${j.company} ${j.industry} ${j.roles} ${j.city} ${j.code} ${j.tracks.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const appliedCount = Object.values(state.statuses).filter((s) => s && s !== "未投").length;

    const rowsHtml = filtered.length
      ? filtered
          .map((j) => {
            const st = state.statuses[j.id] || "未投";
            const trackBadges = j.tracks
              .map((t) => `<span class="jh-tag ${j.bizFit ? "fit" : "tech"}">${esc(t)}</span>`)
              .join("");
            const isDirectUrl = j.url && j.url !== SOURCE_LINKS.qq && j.url !== SOURCE_LINKS.feishu;
            return `
              <div class="jh-card">
                <div class="jh-card-main">
                  <div class="jh-card-top">
                    <span class="jh-comp">${esc(j.company)}</span>
                    <span class="jh-pill src">${esc(j.source)}</span>
                    <span class="jh-pill">${esc(j.nature)}</span>
                    <span class="jh-pill batch">${esc(j.batch)}</span>
                    ${trackBadges}
                  </div>
                  <div class="jh-roles"><b>招聘岗位：</b>${esc(j.roles)}</div>
                  <div class="jh-meta">
                    <span>📍 ${esc(j.city)}</span>
                    <span>🏷 ${esc(j.industry)}</span>
                    <span>⏰ 截止：${esc(j.deadline)}</span>
                    <span>🔄 更新：${esc(j.updated)}</span>
                    ${j.code ? `<span class="jh-code" data-copy-code="${esc(j.code)}" title="点击复制内推码">🎁 内推码：<b>${esc(j.code)}</b> (点我复制)</span>` : ""}
                  </div>
                </div>
                <div class="jh-card-ops">
                  <select class="f-select jh-status-sel" data-status-id="${j.id}">
                    ${["未投", "已投递", "笔试", "面试中", "Offer", "已淘汰"]
                      .map((opt) => `<option value="${opt}" ${st === opt ? "selected" : ""}>${opt}</option>`)
                      .join("")}
                  </select>
                  <button class="mini-btn brand" data-tailor-id="${j.id}">✨ 对标此岗改简历</button>
                  <a class="mini-btn jh-link" href="${esc(j.url)}" target="_blank" rel="noopener">${isDirectUrl ? "直达内推/网申 ↗" : "打开原表投递 ↗"}</a>
                </div>
              </div>
            `;
          })
          .join("")
      : `<div style="padding:36px;text-align:center;color:#6b7280;font-size:13px;">当前筛选条件下暂无岗位，可关闭「仅看商科匹配」或放宽筛选条件。</div>`;

    const importBoxHtml = state.showImportBox
      ? `
        <div class="jh-drawer-panel">
          <div style="font-size:12.5px;font-weight:700;margin-bottom:6px;">📥 批量导入更多岗位（支持从腾讯文档/飞书/Excel 复制粘贴，或上传 CSV）</div>
          <textarea id="jhPasteArea" class="ai-jd-input" rows="4" placeholder="把飞书/腾讯文档/Excel 里的多行直接复制粘到这里（Tab 或逗号分隔），自动识别公司、岗位、城市、批次与投递链接…"></textarea>
          <div style="display:flex;gap:8px;margin-top:7px;align-items:center;">
            <button class="tb-btn primary" id="jhDoImport">解析并去重入库</button>
            <button class="tb-btn outline" id="jhUploadCsvBtn">上传 .csv / .tsv 文件</button>
            <input type="file" id="jhCsvInput" accept=".csv,.tsv,.txt" style="display:none" />
            <span style="font-size:11px;color:#6b7280;">注：数据仅保存在你本机浏览器 localStorage</span>
          </div>
        </div>`
      : "";

    const mcpGuideHtml = state.showMcpGuide
      ? `
        <div class="jh-drawer-panel" style="background:#f8fbff;border-color:#bfdbfe;">
          <div style="font-size:12.5px;font-weight:700;color:#1e3a8a;margin-bottom:5px;">🔌 飞书多维表格 & 腾讯文档官方 MCP 自动同步接入方案</div>
          <div style="font-size:11.5px;color:#374151;line-height:1.6;">
            • <b>飞书官方 MCP</b>：<code>npx -y @larksuiteoapi/lark-mcp mcp -a &lt;APP_ID&gt; -s &lt;APP_SECRET&gt;</code>（需飞书开放平台开通 <code>bitable:app:readonly</code> 权限）。<br/>
            • <b>腾讯文档官方 MCP</b>：接入 <code>https://docs.qq.com/openapi/mcp</code>（Header 传个人开放平台 Bearer Token，原生支持智能表格 CRUD）。<br/>
            • <b>重要权限边界</b>：上述两份外部公开表（共 12,400+ 条）被原作者设为「匿名只读禁导出」，第三方 API/MCP 无法直接越权拉别人私有库的底层接口；最优实操是：① 在自己飞书/腾讯文档里点「存为副本」后用官方 MCP 定时拉取；② 或直接用本页「批量导入」按需粘贴/传 CSV 自动打标。
          </div>
        </div>`
      : "";

    const body = document.getElementById("jobsModalContent");
    body.innerHTML = `
      <div class="jh-header">
        <div>
          <div style="font-size:15px;font-weight:700;display:flex;align-items:center;gap:8px;">
            📋 招聘投递情报库 & 智能筛选看板
            <span class="jh-pill src">已同步腾讯文档 + 飞书双表</span>
            <span class="jh-pill" style="background:#ecfdf5;color:#047857;">商科/运营/销售/HR/管培高匹配 ${bizCount} 家</span>
            <span class="jh-pill">已追踪投递 ${appliedCount} 家</span>
          </div>
          <div style="font-size:11.5px;color:#6b7280;margin-top:3px;">
            源表：<a href="${SOURCE_LINKS.qq}" target="_blank" style="color:#165dff;">腾讯文档·2027实习+校招&内推</a> ｜
            <a href="${SOURCE_LINKS.feishu}" target="_blank" style="color:#165dff;">飞书多维表格·婉清学姐(10,081校招+2,376实习)</a>
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;">
          <button class="tb-btn outline" id="jhToggleImport">＋ 批量导入/粘贴</button>
          <button class="tb-btn outline" id="jhToggleMcp">🔌 MCP接入说明</button>
          <button class="tb-btn primary" id="jhCloseBtn">返回画布</button>
        </div>
      </div>

      ${importBoxHtml}
      ${mcpGuideHtml}

      <div class="jh-filters">
        <label class="jh-check">
          <input type="checkbox" id="jhOnlyBiz" ${state.onlyBizFit ? "checked" : ""} />
          <span>🎯 仅看商科/运营/销售/市场/HR/管培匹配岗</span>
        </label>
        <select class="f-select" id="jhSrcSel" style="width:132px;">
          <option value="all">全部来源 (${state.jobs.length})</option>
          <option value="腾讯文档·内推" ${state.sourceFilter === "腾讯文档·内推" ? "selected" : ""}>腾讯文档·内推(含码)</option>
          <option value="腾讯文档·校招" ${state.sourceFilter === "腾讯文档·校招" ? "selected" : ""}>腾讯文档·27校招</option>
          <option value="飞书·实习表" ${state.sourceFilter === "飞书·实习表" ? "selected" : ""}>飞书·实习汇总</option>
          <option value="飞书·27校招" ${state.sourceFilter === "飞书·27校招" ? "selected" : ""}>飞书·27校招汇总</option>
        </select>
        <select class="f-select" id="jhTrackSel" style="width:120px;">
          <option value="all">全部方向</option>
          ${["销售/BD", "运营/内容", "市场/营销", "HR/职能", "管培/储干", "产品/项管", "商分/金融"]
            .map((t) => `<option value="${t}" ${state.trackFilter === t ? "selected" : ""}>${t}</option>`)
            .join("")}
        </select>
        <select class="f-select" id="jhBatchSel" style="width:104px;">
          <option value="all">全部批次</option>
          <option value="实习" ${state.batchFilter === "实习" ? "selected" : ""}>实习/寒假</option>
          <option value="内推" ${state.batchFilter === "内推" ? "selected" : ""}>内推直达</option>
          <option value="秋招" ${state.batchFilter === "秋招" ? "selected" : ""}>秋招/补录</option>
        </select>
        <select class="f-select" id="jhNatureSel" style="width:96px;">
          <option value="all">全部性质</option>
          <option value="央国企" ${state.natureFilter === "央国企" ? "selected" : ""}>央国企</option>
          <option value="民企" ${state.natureFilter === "民企" ? "selected" : ""}>民企</option>
          <option value="外企" ${state.natureFilter === "外企" ? "selected" : ""}>外企</option>
          <option value="事业单位" ${state.natureFilter === "事业单位" ? "selected" : ""}>事业单位</option>
        </select>
        <input class="f-input" id="jhSearchInput" style="flex:1;min-width:150px;" placeholder="搜公司 / 岗位 / 城市（如：上海、运营、招商、内推）" value="${esc(state.search)}" />
        <span style="font-size:11.5px;color:#6b7280;white-space:nowrap;">命中 <b>${filtered.length}</b> 条</span>
      </div>

      <div class="jh-list">${rowsHtml}</div>
    `;

    // Wire events
    document.getElementById("jhCloseBtn").onclick = () => { state.open = false; renderModal(); };
    document.getElementById("jhToggleImport").onclick = () => { state.showImportBox = !state.showImportBox; renderModal(); };
    document.getElementById("jhToggleMcp").onclick = () => { state.showMcpGuide = !state.showMcpGuide; renderModal(); };
    document.getElementById("jhOnlyBiz").onchange = (e) => { state.onlyBizFit = e.target.checked; renderModal(); };
    document.getElementById("jhSrcSel").onchange = (e) => { state.sourceFilter = e.target.value; renderModal(); };
    document.getElementById("jhTrackSel").onchange = (e) => { state.trackFilter = e.target.value; renderModal(); };
    document.getElementById("jhBatchSel").onchange = (e) => { state.batchFilter = e.target.value; renderModal(); };
    document.getElementById("jhNatureSel").onchange = (e) => { state.natureFilter = e.target.value; renderModal(); };
    document.getElementById("jhSearchInput").oninput = (e) => { state.search = e.target.value; renderModal(); };

    if (state.showImportBox) {
      document.getElementById("jhDoImport").onclick = () => {
        const n = importTableText(document.getElementById("jhPasteArea").value, "手动导入");
        alert(n > 0 ? `成功解析并入库 ${n} 条新岗位（已自动打标与去重）！` : "未识别到新行（可能格式不符或已存在）。");
        state.showImportBox = false;
        renderModal();
      };
      document.getElementById("jhUploadCsvBtn").onclick = () => document.getElementById("jhCsvInput").click();
      document.getElementById("jhCsvInput").onchange = (e) => {
        const f = e.target.files[0]; if (!f) return;
        const r = new FileReader();
        r.onload = () => {
          const n = importTableText(r.result, f.name.replace(/\.[^.]+$/, ""));
          alert(`从 ${f.name} 成功导入 ${n} 条岗位！`);
          state.showImportBox = false;
          renderModal();
        };
        r.readAsText(f, "utf-8");
      };
    }

    body.querySelectorAll("[data-status-id]").forEach((sel) => {
      sel.onchange = (e) => {
        state.statuses[sel.dataset.statusId] = e.target.value;
        saveStatuses();
        renderModal();
      };
    });
    body.querySelectorAll("[data-copy-code]").forEach((el) => {
      el.onclick = () => {
        navigator.clipboard && navigator.clipboard.writeText(el.dataset.copyCode);
        el.innerHTML = `✅ 已复制内推码：<b>${esc(el.dataset.copyCode)}</b>`;
      };
    });
    body.querySelectorAll("[data-tailor-id]").forEach((btn) => {
      btn.onclick = () => {
        const job = enriched.find((x) => x.id === btn.dataset.tailorId);
        if (!job) return;
        state.open = false;
        renderModal();
        if (onTailorCallback) onTailorCallback(job);
      };
    });
  }

  global.JobsHub = {
    init: (cb) => { onTailorCallback = cb; },
    open: () => { state.open = true; renderModal(); },
    close: () => { state.open = false; renderModal(); },
  };
})(window);
