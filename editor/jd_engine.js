/**
 * Resume-Craft · Built-in Big-Tech JD Knowledge Base & Deterministic ATS Matcher
 *
 * Distilled from public JDs of ByteDance / Tencent / Meituan / Xiaohongshu / Alibaba / PDD
 * and open-source ATS scoring architectures (srbhr/Resume-Matcher, magic-resume, JadeAI).
 *
 * Features:
 *  1. 8 High-frequency Big-Tech JD Archetypes with real KPIs, ATS keywords, tools,
 *     "Safe Experience Reframing Matrix" (校园/非标经历 -> 大厂语言安全迁移，严禁造假穿帮),
 *     and real interviewer grilling questions.
 *  2. Deterministic 5-dimension JD Match Score (0-100) + Keyword Hit/Miss Chips (works 100% offline).
 *  3. Custom raw JD parser (extracts keywords/tools/metrics from ANY pasted JD automatically).
 */
(function (global) {
  const BIGTECH_JD_LIBRARY = [
    {
      id: "bytedance-sales-bd",
      company: "字节跳动 / 美团 / 阿里",
      role: "商业化销售 / BD / 客户经理",
      tags: ["销售", "BD", "商业化", "客情"],
      sampleJD:
        "职责：负责区域/行业客户开拓（陌生拜访、电话/线上寻源、线下洽谈），挖掘客户营销/增长需求并输出合作方案，推动签约成单与消耗/GMV增长；维护标杆客户客情，提升复购与续签率；协同运营/产品解决交付痛点。\n要求：结果导向、抗压皮实、强目标拆解与谈判能力；有校园拓展、异业合作、地推或自主商业项目从0到1经历优先；具备基础数据分析能力（Excel/SQL）及AI工具提效意识。",
      kpis: ["新客开发/拜访量", "签约转化率", "客单价 / GMV", "广告消耗 / 续费率", "转介绍复购率"],
      coreKeywords: ["客户开拓", "陌生市场", "商务谈判", "资源整合", "异业合作", "成单", "转化", "复购", "转介绍", "渠道拓展", "地推", "客户经营", "结果导向", "需求挖掘", "复盘"],
      tools: ["Excel", "CRM", "PPT", "SQL", "Python", "飞书", "AI"],
      reframingMap: [
        { raw: "校园摆摊 / 发传单 / 表白墙推广", safe: "陌生渠道冷启动与线下地推破冰，测算不同点位获客转化效率并迭代话术", redline: "严禁虚构签单金额或夸大成百上千家合作商户" },
        { raw: "帮同学/机构拉人报名考培/竞赛", safe: "线上寻源+线下机构商务洽谈，依托自有客源与供给优势达成异业资源互换并导流成交", redline: "严禁把个人转介绍包装成公司正式KA大客户签约" },
        { raw: "微商 / 陪玩店 / 二手闲置买卖", safe: "单人0-1操盘C端商业项目，制定分级定价/抽成规则、沉淀私域客户并基于单均毛利做盈亏复盘", redline: "必须保留真实规模，面试重点讲清“为什么复盘止损/迭代”" },
      ],
      grillQuestions: [
        "你开拓陌生客户/机构时，对方凭什么信任你这个学生跟你合作？遇到拒绝怎么破冰？",
        "你做的项目单均利润和获客成本算过吗？如果让你现在把业绩翻倍，你会先改哪一步？",
        "复盘一下你最惨的一次谈判/拓展失败经历，你事后做了什么调整？",
      ],
    },
    {
      id: "bytedance-xhs-ops",
      company: "字节跳动 / 小红书 / 腾讯",
      role: "用户 / 内容 / 社群增长运营",
      tags: ["运营", "增长", "内容", "私域"],
      sampleJD:
        "职责：负责垂类内容策划、账号0-1冷启动及活动落地，通过选题迭代、爆款拆解提升曝光、点击率(CTR)与互动率；搭建私域社群承接公域导流，制定分层运营与SOP提升留存和转化；定期用Excel/SQL做漏斗数据复盘。\n要求：强网感与用户同理心，强自驱与Owner意识；有小红书/抖音/公众号起号、活动策划或社群运营实操案例优先；会剪映/PR/PS及AIGC提效加分。",
      kpis: ["曝光量 / 播放量", "CTR / 互动率", "涨粉 / 拉新数", "次留/7留 / 社群活跃", "转化率 / ROI"],
      coreKeywords: ["冷启动", "内容策划", "选题", "爆款", "拉新", "私域", "社群", "留存", "转化", "复盘", "SOP", "活动策划", "直播", "矩阵", "用户洞察", "数据"],
      tools: ["Excel", "SQL", "Python", "剪映", "Premiere", "PS", "Canva", "AI"],
      reframingMap: [
        { raw: "社团公众号写推文 / 拍迎新视频", safe: "统筹内容策划与专题传播，围绕高频校园节点输出干货与专题视频，用阅读/点赞/直播浏览量验证传播效果", redline: "只写真实后台可查的阅读/浏览量，不瞎编“全网百万爆款”" },
        { raw: "建微信群答疑 / 组织比赛组队", safe: "公域评论区/表白墙导流至微信私域承接，制定入群SOP、分级标签与高频刚需内容促活转化", redline: "若群后续不活跃，坦诚复盘留存痛点反而加分" },
        { raw: "帮创业学长整理课程资料", safe: "调研细分用户高频刚需，沉淀标准化内容资料库并搭建内容载体支撑前期粉丝积累", redline: "不要把资料整理吹成“独立主导产品商业化闭环”" },
      ],
      grillQuestions: [
        "你那篇阅读/浏览量最高的内容为什么能爆？拆解一下封面、标题、前3秒和分发逻辑。",
        "你的私域群建起来之后，7日活跃和最终转化率大概多少？如果流量掉了怎么排查归因？",
        "你平时刷抖音/小红书时，最近看到一个让你觉得运营做得很绝的案例是什么？",
      ],
    },
    {
      id: "bigtech-marketing",
      company: "小红书 / 字节 / 快消品牌",
      role: "市场营销 / 品牌 / 商业策划",
      tags: ["市场", "营销", "品牌", "种草"],
      sampleJD:
        "职责：开展细分行业与竞品市场调研，洞察目标人群心智与消费痛点；协助制定整合营销/内容种草方案（KFS/KOL+信息流+搜索），推进线上线下校园/品牌活动落地与媒体传播；追踪活动声量、获客成本(CAC/CPE)与ROI。\n要求：商科/市场/传播背景优先，具备优秀的PPT逻辑表达、审美与跨部门项目统筹能力；熟练使用办公及AI生成视觉/文案工具。",
      kpis: ["曝光声量", "CPE / CAC", "活动参与量", "转化线索 CPL", "品牌ROI"],
      coreKeywords: ["市场调研", "竞品分析", "人群洞察", "品牌传播", "整合营销", "种草", "KOL", "活动策划", "声量", "ROI", "视觉", "海报", "短视频", "跨部门"],
      tools: ["PPT", "Excel", "SPSS", "Stata", "Canva", "PS", "Premiere", "AI"],
      reframingMap: [
        { raw: "商赛写策划案 / 市场调研作业", safe: "系统开展行业格局、目标客群与竞品价格带调研，输出结构化市场进入与营销方案", redline: "明确标注是商赛/项目制，不伪装成真实大厂全案投放" },
        { raw: "院级讲座/晚会宣传与海报设计", safe: "统筹多节点专题传播与现场多机位直播策划，统一视觉物料与跨部门宣发节奏放大活动声量", redline: "区分自己做策划/剪辑还是仅转发推文" },
      ],
      grillQuestions: [
        "如果给你 5 万预算向大学生群体推一款新 AI App，你怎么拆解渠道和评估 ROI？",
        "你做过最满意的一次市场调研，核心结论是什么？怎么指导了后续动作？",
      ],
    },
    {
      id: "bigtech-hr-hrbp",
      company: "字节跳动 / 腾讯 / 美团",
      role: "人力资源 / 招聘 / HRBP",
      tags: ["HR", "HRBP", "招聘", "组织"],
      sampleJD:
        "职责：对接业务团队梳理岗位画像，通过多渠道寻访、简历初筛、面试协调与候选人跟进推进招聘交付；参与校园招聘/团队氛围建设/排班考核与员工关系支持；整理招聘漏斗数据，协助优化招聘周期(TTF)与入职转化。\n要求：懂业务、高共情、沟通协调力与抗压能力强；有团队招募、排班分工、大型活动统筹或社团管理经验优先；严谨细致，善用Excel与AI提效。",
      kpis: ["到岗周期 TTF", "简历-面试转化率", "Offer 接受率", "团队留存率", "业务满意度"],
      coreKeywords: ["招募", "筛选", "面试", "排班", "分工", "制度", "绩效", "结算", "跨部门", "沟通", "协调", "团队管理", "数据梳理", "业务洞察", "流程"],
      tools: ["Excel", "飞书", "ATS", "PPT", "SPSS", "Python", "AI"],
      reframingMap: [
        { raw: "拉30个兼职/陪玩干活并算工资", safe: "高峰期招募并统筹约30人服务团队，按能力分层建档，制定分级定价、抽成结算规则与排班派单流程", redline: "重点讲清“怎么筛选靠谱人、怎么处理派单冲突/退单矛盾”" },
        { raw: "新媒体部长管干事排班审稿", safe: "制定部门日常排班分工、审稿质量标准与跨部门宣发对接机制，保障高强度节点按期交付", redline: "不夸大团队规模，讲真实管理卡点（比如干事咕咕怎么办）" },
      ],
      grillQuestions: [
        "你管理 30 人团队或部门干事时，遇到过不配合、甩锅或临时鸽子的情况吗？怎么处理的？",
        "HRBP 和传统行政人事最大的区别是什么？结合你商科背景你怎么理解“懂业务”？",
      ],
    },
    {
      id: "bigtech-pm",
      company: "字节跳动 / 腾讯 / 美团",
      role: "产品经理 (PM / 产品助理)",
      tags: ["产品", "PM", "需求", "逻辑"],
      sampleJD:
        "职责：深入调研目标用户场景与业务痛点，输出竞品分析报告与结构化需求文档(PRD)；协同研发/设计/运营推动功能从0到1落地与迭代；追踪上线后核心漏斗数据（留存/转化/耗时），通过A/B测试持续优化体验。\n要求：第一性原理与结构化拆解能力强，有从0到1项目落地、独立做过工具/AI工作流或深度产品分析作品集者优先。",
      kpis: ["功能渗透率", "核心漏斗转化", "留存提升", "用户满意度", "交付周期"],
      coreKeywords: ["用户痛点", "需求调研", "竞品分析", "PRD", "原型", "跨部门", "从0到1", "迭代", "漏斗", "数据归因", "AI工具", "体验优化", "复盘"],
      tools: ["Figma", "Axure", "SQL", "Python", "Excel", "Xmind", "AI"],
      reframingMap: [
        { raw: "做高校教辅信息数据库", safe: "围绕精准触达痛点抽象信息字段，梳理10余所高校数十个专业数据结构，输出标准化数据库交付下游业务复用", redline: "若未写过正式 PRD，面试直接说是业务需求梳理+表格原型，切忌瞎编交互文档" },
      ],
      grillQuestions: [
        "你平时最常用的一个 App，你觉得哪个功能设计最差？如果让你改版怎么设计、怎么衡量改得好不好？",
        "如果研发说排期不够砍你一半需求，运营又催着明天上线，你怎么办？",
      ],
    },
    {
      id: "bigtech-ba",
      company: "字节跳动 / 美团 / 拼多多",
      role: "商业分析 (BA) / 战略分析",
      tags: ["商分", "BA", "数据分析", "战略"],
      sampleJD:
        "职责：基于业务目标搭建核心指标体系与监控看板，运用SQL/Python/Excel进行异动归因、盈利测算与专题分析；开展细分市场与竞品商业模式研究，输出结构化洞察报告支撑管理层业务决策。\n要求：商科/经管/金融/数理背景，逻辑严谨、数据敏感度高，具备商业盈利测算与模型拆解经验。",
      kpis: ["毛利率 / ROI", "归因准确率", "决策采纳率", "效率提升"],
      coreKeywords: ["商业分析", "数据分析", "归因", "竞品调研", "盈利测算", "单均利润", "数据库", "指标体系", "复盘", "金融", "建模", "决策"],
      tools: ["SQL", "Python", "Excel", "Stata", "SPSS", "Tableau", "PPT"],
      reframingMap: [
        { raw: "发现陪玩店不赚钱主动关停", safe: "搭建单均毛利与流量获取成本测算框架，综合评估边际利润偏低与自然流量衰减后做出理性止损结项决策", redline: "面试必须能口算当时的客单价、抽成比例和边际利润！" },
      ],
      grillQuestions: [
        "如果某业务昨天 GMV 突然跌了 15%，你怎么拆解公式一步步定位原因？",
        "你简历上写“单均利润偏低复盘结项”，现场帮我算一下你当时的单位经济模型（UE）？",
      ],
    },
    {
      id: "bigtech-mt",
      company: "阿里 / 宝洁 / 玛氏 / 名企",
      role: "管理培训生 (商业/综合管培)",
      tags: ["管培生", "轮岗", "领导力", "综合"],
      sampleJD:
        "职责：通过跨部门轮岗（市场/销售/运营/职能）快速掌握公司核心业务链路，独立牵头重点专项推进与资源协调，解决高不确定性业务课题，向未来业务管理者培养。\n要求：顶尖学业与竞赛背书，极强学习敏捷度(Learning Agility)、无权威领导力、Owner意识与商业全局观。",
      kpis: ["专项达成率", "跨团队推进", "业绩增长", "组织影响力"],
      coreKeywords: ["专业第一", "奖学金", "商赛", "发起人", "统筹", "从0到1", "跨校", "资源整合", "团队管理", "复盘", "商业模式", "执行力"],
      tools: ["Excel", "PPT", "Python", "Stata", "SPSS", "AI"],
      reframingMap: [
        { raw: "多段跨界校园/实习/创业经历", safe: "展现高潜全栈商业视角：前端懂市场拓客谈判、中端懂内容流量增长、后端懂团队分工与毛利复盘", redline: "把多段经历串成一条清晰成长主线，避免显得像“什么都浅尝辄止”" },
      ],
      grillQuestions: [
        "讲一个你没有任何行政职权，却成功说服别人按你方案拿结果的真实故事。",
        "为什么你既做过新媒体、又做过考培合作、还做过社群，你到底想干什么？",
      ],
    },
  ];

  // Common ATS stop words & skill/action dictionary for parsing arbitrary custom JDs
  const TOOL_VOCAB = [
    "Python", "SQL", "Excel", "PPT", "SPSS", "Stata", "Tableau", "PowerBI", "Figma", "Axure",
    "Premiere", "PR", "剪映", "PS", "Canva", "飞书", "CRM", "ATS", "AIGC", "AI", "R", "MATLAB",
  ];

  const ACTION_VOCAB = [
    "调研", "建库", "搭建", "统筹", "策划", "落地", "推动", "推进", "拆解", "复盘", "撰写",
    "对接", "谈判", "寻源", "转化", "沉淀", "拉新", "留存", "增长", "优化", "制定", "招募",
    "梳理", "分析", "测算", "主导", "发起", "拓展", "破冰", "复制", "迭代", "运营",
  ];

  const DOMAIN_VOCAB = [
    "客户开拓", "陌生市场", "商务谈判", "资源整合", "异业合作", "成单", "复购", "转介绍", "渠道",
    "地推", "私域", "社群", "冷启动", "内容策划", "选题", "爆款", "直播", "推文", "短视频",
    "曝光", "互动率", "CTR", "ROI", "GMV", "DAU", "KPI", "SOP", "PRD", "竞品分析", "用户洞察",
    "市场调研", "品牌传播", "整合营销", "种草", "KOL", "招聘", "面试", "排班", "绩效", "跨部门",
    "从0到1", "商业模式", "单均利润", "毛利", "数据", "数据库", "结果导向", "自驱",
  ];

  function extractPlainFromProject(project, pageIdx = 0) {
    const page = (project && project.pages && project.pages[pageIdx]) || { elements: [] };
    const chunks = [];
    page.elements.forEach((el) => {
      if (el.type === "text" && el.html) {
        const tmp = document.createElement("div");
        tmp.innerHTML = el.html;
        chunks.push((tmp.innerText || tmp.textContent || "").trim());
      }
    });
    return chunks.join("\n");
  }

  function extractKeywordsFromRawJD(rawJd, preset) {
    const kwSet = new Set(preset ? preset.coreKeywords : []);
    const toolSet = new Set(preset ? preset.tools : []);
    const text = String(rawJd || "");

    if (text.trim().length > 10) {
      TOOL_VOCAB.forEach((t) => {
        if (new RegExp(`(^|[^a-zA-Z])${t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^a-zA-Z]|$)`, "i").test(text)) {
          toolSet.add(t);
        }
      });
      DOMAIN_VOCAB.forEach((d) => {
        if (text.toLowerCase().includes(d.toLowerCase())) kwSet.add(d);
      });
      ACTION_VOCAB.forEach((a) => {
        if (text.includes(a)) kwSet.add(a);
      });
      // Extract quoted or English uppercase acronyms (KPI/ROI/CRM/KFS/B2B/SaaS/SQL)
      const acronyms = text.match(/\b[A-Z]{2,6}\b/g) || [];
      acronyms.forEach((ac) => {
        if (!["JD", "HR", "OK", "OR", "AND"].includes(ac)) kwSet.add(ac);
      });
    }
    return { keywords: Array.from(kwSet), tools: Array.from(toolSet) };
  }

  // ===== 5-Dimension Deterministic JD Match Engine (0 - 100) =====
  function evaluateResumeAgainstJD(project, pageIdx, presetId, customJdText) {
    const preset = BIGTECH_JD_LIBRARY.find((j) => j.id === presetId) || BIGTECH_JD_LIBRARY[0];
    const resumeText = extractPlainFromProject(project, pageIdx);
    const lowerResume = resumeText.toLowerCase();

    const { keywords, tools } = extractKeywordsFromRawJD(customJdText, preset);

    // 1. Keyword Coverage (0-40)
    const matchedKw = [];
    const missingKw = [];
    keywords.forEach((k) => {
      if (lowerResume.includes(k.toLowerCase())) matchedKw.push(k);
      else missingKw.push(k);
    });
    const kwRatio = keywords.length ? matchedKw.length / keywords.length : 0.5;
    const kwScore = Math.min(40, Math.round(kwRatio * 48)); // hitting ~83% of JD vocab earns full 40

    // 2. Tools & Hard Skills Coverage (0-20)
    const matchedTools = [];
    const missingTools = [];
    tools.forEach((t) => {
      const hit =
        lowerResume.includes(t.toLowerCase()) ||
        (t === "Excel" && lowerResume.includes("office")) ||
        (t === "PPT" && lowerResume.includes("office")) ||
        (t === "PR" && lowerResume.includes("premiere"));
      if (hit) matchedTools.push(t);
      else missingTools.push(t);
    });
    const toolRatio = tools.length ? matchedTools.length / tools.length : 0.5;
    const toolScore = Math.min(20, Math.round(toolRatio * 24));

    // 3. Action Verbs & Quantification Density (0-20)
    const actionHits = ACTION_VOCAB.filter((a) => resumeText.includes(a)).length;
    const quantMatches = resumeText.match(/\d+(\.\d+)?\s*(%|万|千|百|余|名|人|所|个|篇|场|倍|\+|w|W|k|K)/g) || [];
    const actionScore = Math.min(10, Math.round((actionHits / 8) * 10));
    const quantScore = Math.min(10, Math.round((quantMatches.length / 6) * 10));
    const impactScore = actionScore + quantScore;

    // 4. Section Completeness (0-10)
    const hasEdu = /教育|大学|学院|GPA/.test(resumeText);
    const hasExp = /实习|项目|工作|实践/.test(resumeText);
    const hasSkill = /技能|语言|Python|Excel|Office|AI/.test(resumeText);
    const completenessScore = (hasEdu ? 3 : 0) + (hasExp ? 4 : 0) + (hasSkill ? 3 : 0);

    // 5. Anti-AI Purity & Formatting (0-10)
    const cliches = ["赋能", "闭环", "抓手", "生态", "沉淀方法论", "深度参与", "组合拳", "颗粒度"];
    const hitCliches = cliches.filter((c) => resumeText.includes(c));
    const purityScore = Math.max(0, 10 - hitCliches.length * 3);

    const total = Math.min(100, kwScore + toolScore + impactScore + completenessScore + purityScore);

    return {
      total,
      preset,
      breakdown: [
        { name: "JD 业务关键词覆盖", score: kwScore, max: 40 },
        { name: "工具与硬技能匹配", score: toolScore, max: 20 },
        { name: "强动作词与量化证据", score: impactScore, max: 20 },
        { name: "模块结构完整度", score: completenessScore, max: 10 },
        { name: "去 AI 味与纯净度", score: purityScore, max: 10 },
      ],
      matchedKw,
      missingKw: missingKw.slice(0, 14),
      matchedTools,
      missingTools,
      quantCount: quantMatches.length,
      hitCliches,
    };
  }

  global.JDEngine = {
    BIGTECH_JD_LIBRARY,
    evaluateResumeAgainstJD,
    extractPlainFromProject,
  };
})(window);
