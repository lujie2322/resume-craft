# 自动投递简历 × 短信/邮箱 OTP 接收 × 开源 GUI 模型全景调研记录

> 记录时间：2026-12-28  
> 适用项目：`resume-craft`（Local-First macOS 求职操作系统，核心数据池覆盖北森/国聘/Moka/大易等 18,000+ 国内校招岗位）

---

## 0. 核心结论与选型决策（TL;DR）

综合 GitHub 开源项目、HuggingFace 开源多模态模型以及 Reddit / Hacker News / V2EX / Linux.do 的工程复盘，**最适配 `resume-craft` 的组合不是纯视觉端到端黑盒 Agent，而是“确定性底座 + 按需 AI 语义补齐 + 本地 OTP 网关 + 人机卡点”**：

| 模块 | 开源生态最佳参考 | `resume-craft` 落地选型 | 为什么这么选 |
| :--- | :--- | :--- | :--- |
| **iPhone 短信 OTP** | `kanwia-ai/mac-otp-autofill`、`openclaw/imsg`、`tszaks/imessage-mcp` | 本机直读 `~/Library/Messages/chat.db`（WAL 只读 + 零依赖解 `attributedBody`）+ 预留 `/api/otp/webhook` 给 iOS 快捷指令 | 1~3s 延迟、零后台杀进程风险；完全复刻 `mac-otp-autofill` 的本机 loopback HTTP 思路 |
| **邮箱 OTP & 进度回流** | `ridvan/spinupmail`、`dreamhunter2333/cloudflare_temp_email`、`anomalyco/jobmail`、`Tomiwajin/CareerSync` | 短期用标准库 `imaplib` 按需短轮询（`BODY.PEEK` 不标已读 + 网易 163 `ID` 补丁）；长期支持主邮箱规则转发 → Cloudflare Email Worker | 避开 `IMAP IDLE` 断连地狱；同时顺手把“笔试/测评/面试/感谢信”自动回写进投递大厅 |
| **网申自动填表架构** | `cangyuyi/campus-apply-copilot`、`Br1an67/OpenJobAutofill`、`QWE38qwe/resume-autofill-cn`、`career-ops` | **确定性 ATS 适配器（北森/Moka/国聘/大易）+ 规则/LLM 混合字段映射** | 覆盖你库里大部分规范网申，零幻觉、速度快、Token 成本近乎为 0 |
| **浏览器执行 & 开源 GUI 模型** | `browserbase/stagehand`、`web-infra-dev/midscene`、`browser-use`、`microsoft/playwright-mcp`、`UI-TARS-1.5`、`Qwen2.5/3-VL`、`Fara-7B` | **Playwright + 独立真实 Chrome Profile（持久化登录态）**；遇非标官网/难搞前端控件时，按需降级调用 Accessibility Tree（类 Playwright MCP / Stagehand）或本地 `Qwen-VL` / `Midscene.js` | 纯像素 VLM 全程填表慢且贵，仅在非标控件（自定义级联日历/Canvas/模糊下拉框）兜底性价比最高 |
| **风控与提交卡点** | `career-ops`、`OpenJobAutofill`、Reddit/HN 社区共识 | **Human-in-the-Loop**：遇到滑块/图形验证、开放简答题、最终“确认提交”一律暂停唤起本人处理 | 行业铁律：防封号、防误投错批次、且合规不碰验证码绕过 |

---

## 1. 国内校招网申自动填表 & 自动投递开源项目

国内校招（北森 `zhiye.com`、Moka `mokahr.com`、大易 `hotjob.cn`、国聘、Boss直聘）与海外（Workday/Greenhouse/Lever）在表单组件、登录强绑手机号、反爬策略上差异很大，以下是最具直接参考价值的开源仓库：

| 项目 | 形态 / 技术栈 | 适配目标 | 核心亮点与借鉴点 |
| :--- | :--- | :--- | :--- |
| **`cangyuyi/campus-apply-copilot`** | AI Agent + Playwright + TypeScript | 北森、Moka 等校招网申 | 面向本地终端/AI Agent 的校招网申 SOP：Agent 负责找岗、核岗、填表、校验；人负责扫码/短信登录墙和最终“确认提交” |
| **`Br1an67/OpenJobAutofill`** | Chrome/Edge 扩展（本地存储 + 混合 AI） | 国内外通用网申表单 | **极佳的隐私与匹配架构**：简历 JSON 仅存本地；先跑本地规则匹配常规字段，仅把未知字段的 `<label>` 和上下文发给 LLM 做语义映射（不上传整份敏感简历）；按绿/橙色高亮已填与待人工复核项 |
| **`QWE38qwe/resume-autofill-cn`** | Chrome 扩展（Local-First + DeepSeek API） | 北森、Moka、Ant Design 类国内表单 | 支持多版本简历切换、AI 语义字段映射，严格遵循“只填不交” |
| **`fleet54/resume-form-autofill`** | 本地 Python GUI + 浏览器 Console 注入脚本 | 北森、Moka | 零浏览器插件安装门槛：本地维护 `profile.json`，生成注入脚本贴到 F12 控制台自动填表并标色 |
| **`shuheng-mo/career-ops-china`** / **`TongyiDai/career-ops-zh`** | 本地 CLI Agent（`career-ops` 本土化） | Boss直聘、猎聘、国内技术/商科岗 | 赛道硬正负过滤（`track_filters`）、JD 匹配打分、定制简历 PDF 生成、投递前人审 |
| **`fjzzwxp/boss-zhipin-auto-job-hunter`** | Python + Playwright + LLM + 飞书通知 | Boss直聘 | 投前自动做企业风险/资质预筛、按 JD 生成个性化打招呼语、关键节点飞书推送 |
| **`eatmoreduck/boss-zhipin-scraper`** | Python + Chrome CDP | Boss直聘 | 不新开驱动实例，直接挂载已登录 Chrome 会话（`connect_over_cdp`），继承真实指纹与登录态 |
| **`imwyvern/boss-autogreet`** / **`ufownl/auto-zhipin`** | Node.js/Python + Playwright | Boss直聘 | Cookie 持久化、随机延迟、每日上限保护、AI 筛选 + 个性化开场白 |

---

## 2. 海外高星自动投递与求职 Agent 生态

| 项目 | 热度 / 形态 | 核心机制 | 可借鉴之处 |
| :--- | :--- | :--- | :--- |
| **`career-ops-hq/career-ops`** | 2025–2026 现象级高星项目，本地 CLI Agent | 批量扫岗 → 1–5 分评分 → 按岗位定制 ATS 简历 PDF → 停在提交前人工确认 | **“不盲目海投，而是高匹配度 + 定制简历 + 人审终提”**，与 `resume-craft` 现有功能高度同构 |
| **`feder-cr/Jobs_Applier_AI_Agent`**（AIHawk） | 32k+★，Python + 浏览器自动化 | YAML 个人档案 + LLM 动态回答网申附加题 + 自动填表投递 | 问答缓存机制（把回答过的常见网申问题存本地 KV，下次同题免调 LLM）值得直接抄 |
| **`speedyapply/JobSpy`** | Python 招聘聚合库 | 统一抓取 LinkedIn/Indeed/Glassdoor/Google Jobs 转 DataFrame | 若后续扩展海外岗/外企全球站，可直接接进 `sync_jobs.py` |
| **`SimplifyJobs`**（Copilot 扩展） | 商业产品 + 开源职位清单生态 | Workday/Greenhouse/Lever 字段库 + 一键填充 + 投递追踪面板 | 字段特征词典维护模式（按 ATS 域名维护确定性选择器字典） |

---

## 3. 开源 GUI 模型、浏览器 Agent 框架与执行层（2025–2026）

### 3.1 开源多模态 GUI 操作模型（Open-Weight VLMs）

| 模型 | 出品方 | 参数量 / 本地运行能力 | 特点与网申适用场景 |
| :--- | :--- | :--- | :--- |
| **`UI-TARS-1.5`**（配套 `bytedance/UI-TARS-desktop`） | 字节跳动 | 7B / 72B，7B 可量化本地跑 | 专为电脑/浏览器控制强化学习训练，内置 Thought-before-action 推理链，直接输出像素坐标点击/输入；适合彻底没有规范 DOM 的复杂页面 |
| **`Qwen2.5-VL` / `Qwen3-VL`** | 阿里通义 | 7B / 32B / 72B（Apple Silicon 可用 Ollama/MLX/vLLM 跑 7B/32B） | **中文 UI 密集小字 OCR（低至 ~11px）和中文表单控件定位地表最强开源底座**；极适合配合 `Midscene.js` 处理中文网申奇葩弹窗与联动日历 |
| **`Fara-7B`** | Microsoft Research | 7B（INT4/GGUF 可轻松跑在消费级 Mac/显卡） | 微软专做本地轻量级 Computer-Use & 浏览器任务的小模型，零云端数据泄露风险 |
| **`OmniParser`**（`microsoft/OmniParser`） | Microsoft Research | 轻量检测+描述视觉管线 | 不是独立 Agent，而是把网页截图转成“带编号 Bounding Box + 功能标签”的结构化预处理器，可让纯文本 LLM（如 DeepSeek）看懂视觉控件 |

### 3.2 浏览器编排与自动化框架

| 框架 | 定位 | 优缺点评估 |
| :--- | :--- | :--- |
| **`web-infra-dev/midscene`**（Midscene.js，~16k+★） | 字节 Web Infra 开源的视觉驱动 UI 自动化框架 | 直接作为 Playwright Fixture 挂载，提供 `aiAction` / `aiQuery` / `aiAssert` 原语，原生兼容 `Qwen-VL` / `UI-TARS`，**中文生态最成熟** |
| **`browserbase/stagehand`** | 代码为主、AI 为辅的混合 SDK（TS/Python/Go） | 提供 `act()`、`extract()`、`observe()` 三个 AI 原语；**最贴合工程实践**——登录、跳页、上传附件全写死确定性 Playwright 代码，只把变动的表单字段交给 AI |
| **`browser-use/browser-use`** | Python 生态最火的自主浏览器 Agent（含 `web-ui`） | 给一句自然语言就能自己循环探索填表；缺点是全自主跑表单步数多、耗 Token、容易在复杂国内联动下拉框上死循环 |
| **`Skyvern-AI/skyvern`** | 视觉 + 工作流平台（支持开源自部署） | 擅长企业级多步骤门户表单，抗页面改版；部署偏重（带后端任务队列/DB） |
| **`microsoft/playwright-mcp`** | 微软官方 MCP Server | 用 **Accessibility Tree（无障碍树）** 而不是截图驱动页面，Token 消耗极低、精度高，极适合做非标表单结构解析 |
| **`ChromeDevTools/chrome-devtools-mcp`** | Google 官方 CDP MCP Server | 直接连接已打开的真实 Chrome 会话，零登录态重建成本 |

### 3.3 反检测与登录态持久化认知（Reddit / HN 复盘要点）

- **Vanilla Headless Playwright 极易被企业 WAF 标记**：不要用无头默认 Chromium 去跑真实投递。
- **社区常规工程做法**：
  1. **真实 Chrome + 持久化 Profile**（`launch_persistent_context` + `channel="chrome"` + `headless=False`）或 CDP 挂载现有浏览器——登录一次，几十家同 ATS 企业复用会话，大幅降低频繁触发短信和人机校验的概率；
  2. 社区也常讨论 C++ 级补丁内核如 **`Patchright`**（消除 Playwright CDP 特征泄漏）与 **`Camoufox`**（C++ 指纹伪装版 Firefox），但在个人求职低频场景下，**真实本机 Chrome Profile + 人类节奏延迟 + 遇到滑块/验证码立刻暂停交由本人手动完成**，既稳妥又合规。

---

## 4. iPhone / macOS 短信验证码接收开源方案

### 4.1 macOS 本地 `chat.db` 读取与监听派（本机首选）

| 项目 | 语言 / 形态 | 关键能力与亮点 |
| :--- | :--- | :--- |
| **`kanwia-ai/mac-otp-autofill`** | macOS Daemon + 本地 HTTP Server | **最直接的架构模板**：轮询 `~/Library/Messages/chat.db`（1.5s），正则抽 OTP，既可写剪贴板，又暴露 **`127.0.0.1` loopback HTTP 接口** 给 Chrome/脚本实时取码 |
| **`openclaw/imsg`** | macOS CLI（Agent 专用） | 直接监听 `chat.db-wal` 文件系统变动（非盲轮询）并输出标准 JSON-RPC，延迟极低 |
| **`tszaks/imessage-mcp`** / **`project-nomos/imsg-mcp`** / **`wyattjoh/imessage-mcp`** | MCP Server（Python/Deno/TS） | 完整解决了 macOS Ventura+ `message.text = NULL`、正文在 `attributedBody`（Apple `typedstream` 二进制）的解码难题 |
| **`mattt/Madrid`** / **`beeper/platform-imessage`** | Swift 原生库 / CLI | SIP 开启状态下只读安全访问 `chat.db` 与原生 `typedstream` 解码 |
| **`niftycode/imessage_reader`** / **`dgelessus/python-typedstream`** | Python 包 | 现成的 Python `chat.db` 读取和 `typedstream` 反序列化库（不过仅提取 UTF-8 正文用 15 行 `struct.unpack_from` 零依赖代码即可搞定） |

### 4.2 iOS 快捷指令 + Webhook 派（云端部署备选）

- 开源代表：**`wangqiang1988/smspage`**（专配 iOS 快捷指令的短信转发接收站）、**`Finb/Bark`**（开源自托管 iOS 推送）。
- **V2EX / 少数派 / Linux.do 实战避坑总结**：
  1. 自动化选 **立即运行（Run Immediately）**，并在 `获取 URL 内容` 动作中关闭“运行时显示”，首次弹窗点 **始终允许**；
  2. Apple 限制“信息包含”仅能填 1 个触发词：**中文商业短信几乎 100% 带 `【` 签名**（不要填国外教程的空格），触发后再在快捷指令内用正则 `验证码|校验码|动态码|code|otp` 二次过滤；
  3. 局限：锁屏深度休眠时偶发延迟或被系统吞掉后台网络请求，不如 Mac `chat.db` 稳。

### 4.3 24/7 无人值守硬件 / 副卡派（Linux.do / V2EX 终极稳态）

- **旧安卓机 + `pppscn/SmsForwarder`**（或轻量级 `bogkonstantin/android_income_sms_gateway_webhook`、`ronylicha/SMS-Forwarder`）：规则极强，支持正则过滤、失败重试、推 Webhook/飞书/TG；
- **ESP32 + Air780E 4G 模组**：几十元硬件级收短信转 MQTT/Webhook，永不杀后台（但个人校招需用主号接 HR 电话，仅适合未来做多号或无人值守场景）。

---

## 5. 邮箱验证码抓取 & 求职进度自动追踪开源方案

### 5.1 Cloudflare Email Routing + Worker（无服务器 / 零密码隔离派）

| 项目 | 热度 / 架构 | 核心亮点 |
| :--- | :--- | :--- |
| **`dreamhunter2333/cloudflare_temp_email`** | ~11.9k★，CF Workers + D1 + KV + Rust WASM | 中文社区标杆，Rust WASM 高速解析 MIME、支持 Webhook、Telegram 通知、IMAP/API |
| **`beilunyang/moemail`** | ~2.8k★，CF Pages/Workers + D1 | 内置入站邮件 Webhook 通知、OpenAPI 与 Agent-First CLI |
| **`ridvan/spinupmail`** | CF Workers + D1 + Durable Objects | **专攻自动化取 OTP 场景**，SDK 原生提供 `inboxes.waitForEmail({ subjectIncludes: ... })` 等待原语 |
| **`anomalyco/jobmail`** | CF Email Routing + Worker | 专门针对求职邮件：解析 MIME 和附件后直接归档提交到私有 GitHub 仓库 |

> **混合妙招**：简历依然写你的主力 QQ/163/Gmail（防止老派央国企网申拒收小众域名），在主邮箱后台加一条规则把含 `验证码 / 校招 / 测评 / 笔试 / 面试` 的邮件**自动转发副本**到你的 Cloudflare 域名邮箱，交给 Worker 解析并推回本地/云端，主邮箱既不交出授权码也不丢原件。

### 5.2 标准 IMAP / MCP 与求职进度追踪器

- **IMAP MCP**：`ni-c/imap-mcp`、`nikolausm/imap-mcp-server`、`yunfeizhu/mcp-mail-server`（可直接给 Claude Code / Cursor / 自研 Agent 挂载）。
- **求职进度邮件自动追踪**：
  - **`Tomiwajin/CareerSync`**（OAuth2 接 Gmail，自动区分已投递 / 面试 / 拒信并生成看板）；
  - **`just-a-job-app/jobseeker-analytics`**（Gmail API 半自动求职漏斗分析）；
  - **`jobopportunitybuildersystem/jobs`**（只读兼容任意标准 IMAP/SMTP 邮箱，隐私优先追踪回复）。
- **国内邮箱工程坑**：网易 163/126 用 Python `imaplib` 必须在 `login()` 后、`select()` 前发 RFC 2971 `ID` 命令否则报 `Unsafe Login`；拉正文务必用 `BODY.PEEK[]` 保持未读状态；取验证码应采用“点击发送后按需短轮询 60s”而非脆弱的长连接 `IMAP IDLE`。

---

## 6. 社区血泪共识与 `resume-craft` 演进路线图

综合所有开源项目和社区复盘，提炼出 5 条避坑铁律：
1. **不要全靠 VLM 视觉一步步点表单**：又慢又烧 Token，且遇到 40 个字段的长表单必出错；主流成熟项目全部演进为 **“确定性 ATS 适配器 + 规则词典 + 仅把未知字段交给 LLM/VLM 映射”**。
2. **不要把整份敏感简历传给未知外部服务**：参考 `OpenJobAutofill`，表单匹配阶段只需给 LLM 传“字段标签列表 + 你的 Schema 键名”，由本地代码把真实手机号/身份证号/姓名填进去。
3. **建立“问答记忆库”（参考 AIHawk）**：校招常见附加题（“期望薪资”、“可实习时长”、“为什么申请本岗位”、“是否接受调剂”）答过一次存进 `data/career_memory.json`，后续直接复用。
4. **严格执行 Human-in-the-Loop**：短信/邮箱 OTP 可以全自动收填；但遇到图形/滑块验证码、开放式大题、最终点击“提交”时，暂停并弹 macOS 通知由本人接管，既合规又杜绝投错岗。
5. **收验证码和追投递进度共用同一条邮箱管道**：每天随 `sync_jobs.py` 扫一次近 24h 邮件，把测评/笔试 DDL 和面试通知反向回写到投递大厅。

### 推荐落地节奏（直接耦合进现有 `resume-craft`）

- **Phase 1：统一 OTP Broker（底座）**
  - 新增 `scripts/otp_broker.py`（零第三方依赖：`chat.db` 只读 + `attributedBody` 解码 + `imaplib` 按需 `BODY.PEEK` + 消费去重缓存）；
  - 在 `scripts/serve_editor.py` 挂 `/api/otp/wait`、`/api/otp/webhook`、`/api/otp/test`；
  - 在 `/sync/index.html` 加一个“短信 & 邮箱验证码通道一键自测”卡片。
- **Phase 2：半自动网申填表引擎（先打通 Top 4 ATS）**
  - 新增 `scripts/auto_apply.py`（Playwright + `~/.resume-craft/chrome-profile` 持久化 Chrome 上下文）；
  - 按 `jobs_db.json` 占比依次写确定性适配器：`zhiye.com`（北森）→ `mokahr.com`（Moka）→ `iguopin.com`（国聘）→ `hotjob.cn`（大易）；
  - 未命中字段调用现有 `/api/ai/chat`（或本地 `Qwen-VL` / `Midscene.js`）映射，附件直接复用 `serve_editor.py --export-pdf` 导出并自动上传；
  - 遇 OTP 自动调本机 `/api/otp/wait`；遇滑块/终审自动暂停并推桌面通知。
- **Phase 3：邮箱投递进度回流状态机**
  - 在 `scripts/sync_jobs.py` 增加只读邮件扫描器，自动提取“已投递 / 测评 / 笔试 / 面试 / 感谢信”及截止日期，联动投递大厅状态与 DDL 倒计时预警。

---

## 7. 参考仓库与资料索引

- **国内校招/求职自动化**：`cangyuyi/campus-apply-copilot`、`Br1an67/OpenJobAutofill`、`QWE38qwe/resume-autofill-cn`、`fleet54/resume-form-autofill`、`shuheng-mo/career-ops-china`、`fjzzwxp/boss-zhipin-auto-job-hunter`、`eatmoreduck/boss-zhipin-scraper`、`imwyvern/boss-autogreet`、`ufownl/auto-zhipin`
- **海外求职 Agent**：`career-ops-hq/career-ops`、`feder-cr/Jobs_Applier_AI_Agent`、`speedyapply/JobSpy`、`SimplifyJobs`
- **开源 GUI 模型与浏览器框架**：`bytedance/UI-TARS-desktop`、`Qwen2.5-VL / Qwen3-VL`、`microsoft/Fara-7B`、`microsoft/OmniParser`、`web-infra-dev/midscene`、`browserbase/stagehand`、`browser-use/browser-use`、`Skyvern-AI/skyvern`、`microsoft/playwright-mcp`、`ChromeDevTools/chrome-devtools-mcp`、`Kaliiiiiiiiii-Vinyzu/patchright`、`Camoufox`
- **短信 / iMessage OTP 开源工具**：`kanwia-ai/mac-otp-autofill`、`openclaw/imsg`、`tszaks/imessage-mcp`、`project-nomos/imsg-mcp`、`wyattjoh/imessage-mcp`、`mattt/Madrid`、`beeper/platform-imessage`、`niftycode/imessage_reader`、`dgelessus/python-typedstream`、`wangqiang1988/smspage`、`pppscn/SmsForwarder`、`bogkonstantin/android_income_sms_gateway_webhook`
- **邮箱 OTP 与求职邮件追踪**：`dreamhunter2333/cloudflare_temp_email`、`beilunyang/moemail`、`ridvan/spinupmail`、`anomalyco/jobmail`、`ni-c/imap-mcp`、`Tomiwajin/CareerSync`、`just-a-job-app/jobseeker-analytics`、`jobopportunitybuildersystem/jobs`
