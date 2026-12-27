---
name: resume-craft
description: >-
  Interview-driven multi-turn resume crafting and visual typesetting skill.
  Guides users through a strict 7-stage loop (evidence inventory -> target JD
  and industry research -> per-experience Socratic Q&A -> anti-AI rewriting &
  logic audit -> structured JSON -> built-in 6-template WYSIWYG A4 editor &
  visual QA -> ATS vector PDF export & interview defense prep). Use whenever
  the user wants to create, rewrite, polish, or typeset a resume, prepare
  self-evaluation, or avoid interview traps.
---

# Resume-Craft: 访谈驱动的高通过率简历制作闭环 Skill

本 Skill 将「资深招聘专家访谈 + 反向拆 JD + 去 AI 味深改 + 可视化单页 A4 排版 + 面试防穿帮」封装为一个**严格的状态机闭环（7-Stage Loop）**。

## 核心铁律（不可违反）

1. **严禁一步直接生成简历**：在未完成「Stage 0 证据盘点 → Stage 1 定位调研 → Stage 2 逐段访谈确认」之前，**禁止直接吐出完整简历或覆盖编辑器**。好简历是聊出来的，不是猜出来的。
2. **严禁凭空捏造用户答不上来的专业细节**：任何涉及用户不熟悉的行业技术/定价/专业工艺，必须走「防穿帮安全降级协议」（见 `references/defense_framework.md`）。
3. **每次访谈只聚焦 1 段经历**：每轮只问 3–5 个大白话、有具体抓手的问题，等用户回答并确认该段定稿后，再进入下一段。
4. **去 AI 味 ≠ 砍短变干瘪**：严格遵守 `references/anti_ai_rules.md`——禁用空洞黑话，但保留 2 行左右的扎实业务动作、真实约束与量化/业务结果。
5. **所有排版必须经过视觉自检**：最终必须产出结构化 `resume.json`，注入内置可视化编辑器 `editor/index.html`，通过 `scripts/audit_resume.py` 自动质检，并检查单页 A4 视觉效果（字号、字色层级、断行标点、对齐、页底留白）。

---

## 7 阶段执行状态机（Strict Loop）

在当前工作目录维护一个轻量状态文件 `resume_session.json`（记录 `current_stage`、已锁定经历、待追问项、目标岗位与时间线），确保跨多轮对话不丢上下文。

### Stage 0：素材盘点（Evidence Ingestion）
1. 接收用户主动提供的任何材料：口述经历、旧简历（PDF/Word/文本）、成绩单、PPT、获奖记录，或在用户授权下扫描指定简历文件夹。
2. 提炼出一张**「已有事实清单 + 冲突/缺失清单」**：
   - 核对基础信息（学历、专业官方全称、辅修、GPA/排名、升学/保研去向、语言证书）。
   - 标出所有潜在时间线冲突（如降级/转专业导致 5 年本科、某项目早于入学时间等）。
   - 标出高含金量但用户漏提的背书项（奖学金、国赛、大流量数据）。
3. **出口条件**：向用户展示盘点清单，请用户确认基础事实与要保留/舍弃的大模块。

### Stage 1：目标定位与行业前置调研（Target & Research）
1. 明确用户的投递范围（精准单岗 vs 宽口径通用，如 运营 / 市场 / PD / BD / 销售 / HR / 管培生）。
2. 读取 `references/jd_archetypes.md`，必要时联网检索目标岗位的最新真实 JD 要求。
3. **行业前置扫盲**：若用户的某段实习/项目属于细分或冷门行业（如线下器材回收、高校教辅、垂直 SaaS），先快速调研该行业的真实商业运转逻辑，再带着内行视角进入访谈。
4. **战略做减法**：按「岗位相关性 × 面试可防穿帮深度 × 成果硬度」评估全部经历。若超过 4–5 段导致一页 A4 字号被压至 9pt 以下，主动建议剔除最弱或最易穿帮的短板经历。

### Stage 2：逐段苏格拉底深挖 Loop（Per-Experience Socratic Q&A）
读取 `references/interview_playbook.md`，按**从最重要/最新到次要**的顺序，**逐段循环**：
- **Step 2.1 提问**：仅针对当前这一段经历，抛出 3–5 个大白话问题（聚焦：业务模式与团队规模、每天真实动作、具体数据/产出量级、卡点与复盘）。
- **Step 2.2 追问与防穿帮降级**：
  - 用户回答泛泛（如“负责宣传”“协助运营”）→ 二次追问具体渠道、方法与产出。
  - 用户表示“忘了 / 不太懂专业细节 / 没做多久” → 触发 `references/defense_framework.md` 安全降级：把强专业鉴定/核心决策归属给团队或负责人，只提炼用户真正能扛住 3 轮深挖的动作。
- **Step 2.3 单段定稿确认**：立刻给出该段 2–3 条饱满润色草稿，用户点头（或微调）后锁定写入 `resume_session.json`，再进入下一段。

### Stage 3：全局重构、逻辑边界审计与 JSON 沉淀（Synthesis & Audit）
所有经历锁定后，按 `references/anti_ai_rules.md` 进行全局统一抛光：
1. **逻辑边界隔离**：绝不把 A 组织/暑期支教/跨时间线成果混写进 B 组织的经历中。
2. **结构与配色克制**：
   - 学历中的未入学保研/拟录取自然融入本科成绩行，避免突兀空行。
   - 个人技能保持极简分项（语言能力 / 专业技能 / AI 应用），不写“熟练掌握 Excel / 能阅读文献”等废话解释。
   - 标题/前缀用纯黑加粗（`#000000`），正文用柔和深灰（`#333333`）且不零碎加粗。
3. 按 `schema/resume.schema.json` 生成 `resume.json`，并运行自动质检：
   ```bash
   python3 scripts/audit_resume.py resume.json
   ```
   修复所有报错（时间线冲突、黑话残留、冗余括号、被动句式“负责……”）。

### Stage 4 & 5：内置自由画布工作台渲染 + 视觉自检 Loop（Visual QA）
1. 启动内置 **Resume-Craft Studio 混合自由画布工作台**并加载 `resume.json`（支持 `classic-bw` / `tech-blue` / `executive-navy` / `academic` 4 套 A4 简历模板自动拆解为自由图层一键换肤，另支持 `ppt-cover` 16:9 / `xhs-card` 3:4 及任意自定义画布尺寸、自由添加文本框/图片/分割线/色块、磁性对齐拖拽与多页矢量导出）：
   ```bash
   python3 scripts/serve_editor.py --data resume.json --template classic-bw --export-pdf output/resume.pdf --screenshot output/preview.png
   ```
2. **强制视觉验收**：查看生成的 `output/preview.png` / `output/resume.pdf`，逐项检查：
   - 严格控制在 **1 页 A4** 内，页底留白与页顶对称（约 8–12mm）；
   - 正文字号在 **10pt – 11pt** 之间，阅读不费眼；
   - **零行首孤立标点**（`、` `，` `。` `；`）、**零 1–3 字寡行尾巴**；
   - 右侧日期全部像素级右对齐，证件照不遮挡分割线。
3. 发现任何视觉瑕疵，微调字距/措辞或切换模板重新导出，直至视觉 100% 过关。
4. 若用户想继续在浏览器里自由调整画布尺寸、增删文本框/图片或顺手做多页 PPT，运行 `--serve` 打开本地交互工作室（`http://127.0.0.1:8765`），支持本地工程 JSON 持久化与一键导出 `CanvasEditor` 兼容 JSON。

### Stage 6：交付与面试兜底（Delivery & Interview Prep）
在交付最终 PDF 与编辑器链接时，一并提供：
1. **面试防穿帮速答卡**（针对用户心里发虚或逻辑复杂的 1–2 段经历，给出 3 步答题结构与行业 30 秒扫盲，见 `references/defense_framework.md`）。
2. **2–3 版去空话自我评价**（通用总库版 + 细分方向加强版，可直接粘进字节/大厂网申系统）。
3. **网申一致性提醒**：核对网申表单日期与附件 PDF 日期完全一致。
