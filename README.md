# Resume-Craft · 2027 校招投递雷达 × 资料库 × 免费自由画布

> Local-First、极简高质感的求职操作系统与跨平台 AI Agent Skill（`SKILL.md`）。

## 七大独立模块（支持全局 `Cmd/Ctrl+K` 速查与 PWA 移动端）

| 页面 | 路径 | 核心能力 |
| :--- | :--- | :--- |
| **首页** | `/` | 全局数据指标、模块入口与精选 500 强/内推岗速览 |
| **投递大厅** | `/jobs/index.html` | 18,000+ 官方直投岗位、SQLite FTS5 毫秒检索与多源去重、开始/截止时间雷达、955·WLB 标识、✨ AI 语义筛选、进度红绿灯打卡与一键直达作战卡 |
| **实战指挥舱** | `/radar/index.html` | 面试前 5 分钟作战卡（防多版本简历穿帮）、笔面试 `.ics` 日历订阅与冲突预警、秋招 Sankey 漏斗战报图 PNG 导出、面试录音/逐字稿复盘与每日 08:30 晨报推送 |
| **简历照妖镜** | `/roast/index.html` | 5 秒去 AI 味毒舌体检：测 HR 预计停留秒数、AI 黑话红线定位、量化密度与赛道 ATS 覆盖，一键生成 3:4 小红书诊断长图 |
| **校招资料库** | `/wiki/index.html` | 独立双栏知识库：面试高频题库、分方向面经拆解、世界 500 强外企 / 央国企官网直投名录（自动承接飞书/Excel 资料子表与面试复盘/网页剪藏） |
| **简历与 PPT 画布** | `/editor/index.html` | 免费自由画布（6 套经典校招模板 + 16:9 PPT / 3:4 封面）、PDF/Word 简历反解析（自动提取证件照）、独立富文本排版窗口、JD 5 维匹配与纯矢量 PDF 导出 |
| **自动投递 & BOSS 副驾驶** | `/apply/index.html` | 4 步交互式配置向导：多赛道简历矩阵、Mac+iPhone 短信直读 / 快捷指令 / 安卓 / IMAP 邮箱码、一键下载 Chrome·Edge v2.0 扩展（增强多段/下拉填表 + 开放题 AI 作答 + BOSS 直聘活跃岗排雷/钩子开场白 + 全网右键剪藏） |
| **同步与记忆中心** | `/sync/index.html` | 飞书多维表格官方 OpenAPI、零依赖纯 Python `.xlsx` 多 Sheet 解析、SQLite FTS5 重建与死链抽检、Dot 长期求职记忆与每日 09:00 定时任务 |

## 快速启动

```bash
# 1. 执行一次全量多源 Python 同步（自动拉取 10,000+ 官方直投 & 生成校招资料库）
python3 scripts/sync_jobs.py

# 2. 启动多线程 Gzip 本地工作台（默认 127.0.0.1:8765；如需接收同 Wi-Fi iPhone/安卓快捷指令推送，加 --host 0.0.0.0）
python3 scripts/serve_editor.py --data schema/sample_resume.json --serve --port 8765

# 3. 打开 http://127.0.0.1:8765/apply/index.html 跟着 4 步向导配置短信/邮箱验证码并一键下载 Chrome/Edge 自动填表插件

# 4. （可选）安装 macOS 每日 09:00 自动后台同步
bash scripts/install_daily_sync_mac.sh
```

## 官方同步说明（无破解、稳定合规）

- **飞书多维表格**：在 [飞书开放平台](https://open.feishu.cn) 创建自建应用并开通 `bitable:app:readonly`，将应用添加到自有/副本表格协作者，在 `/sync/index.html` 填入 `App ID / App Secret / App Token`（`Table IDs` 留空即可自动扫描全部子表，招聘表进投递大厅，面试题/面经/名录自动进资料库）。
- **腾讯文档 / Excel**：支持官方 OpenAPI 导出或直接将 `.xlsx` / `.csv` 拖入 `/sync/index.html`（内置纯 Python `zipfile + xml` 零依赖多 Sheet 解析器）。
- **隐私与安全**：`data/sync_config.json`、`data/otp_config.json`、`data/autofill_profile.json`、`data/apply_queue.json`、`data/career_memory.json`、`*.pdf`、`.env` 均已加入 `.gitignore`，所有短信、邮箱授权码与简历档案 100% 仅保存在用户本机。
- **自动投递安全原则**：浏览器插件与 Playwright 脚本仅负责填充表单、挂载简历与填入本人收到的验证码，绝不自动点击提交按钮、绝不绕过任何图形/滑块验证码。
