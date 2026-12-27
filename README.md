# Resume-Craft · 2027 校招投递雷达 × 资料库 × 免费自由画布

> Local-First、极简高质感的求职操作系统与跨平台 AI Agent Skill（`SKILL.md`）。

## 五大独立模块

| 页面 | 路径 | 核心能力 |
| :--- | :--- | :--- |
| **首页** | `/` | 全局数据指标、模块入口与精选 500 强/内推岗速览 |
| **投递大厅** | `/jobs/index.html` | 10,000+ 官方直投岗位、开始/截止时间倒计时雷达、955·WLB 标识、✨ AI 语义筛选、我的表格 vs 开源库分离、参考 JD 备战与投递追踪 |
| **校招资料库** | `/wiki/index.html` | 独立双栏知识库：面试高频题库、分方向面经拆解、世界 500 强外企 / 央国企官网直投名录（自动承接飞书/Excel 资料子表） |
| **简历与 PPT 画布** | `/editor/index.html` | 免费自由画布（6 套经典校招模板 + 16:9 PPT / 3:4 封面）、PDF/Word 简历反解析（自动提取证件照）、独立富文本排版窗口、JD 5 维匹配与纯矢量 PDF 导出 |
| **同步与记忆中心** | `/sync/index.html` | 飞书多维表格官方 OpenAPI（每页 500 行、自动发现全部子表）、零依赖纯 Python `.xlsx` 多 Sheet 拖拽解析、Dot 长期求职记忆与每日 09:00 定时任务 |

## 快速启动

```bash
# 1. 执行一次全量多源 Python 同步（自动拉取 10,000+ 官方直投 & 生成校招资料库）
python3 scripts/sync_jobs.py

# 2. 启动多线程 Gzip 本地工作台（默认 127.0.0.1:8765）
python3 scripts/serve_editor.py --data schema/sample_resume.json --serve --port 8765

# 3. （可选）安装 macOS 每日 09:00 自动后台同步
bash scripts/install_daily_sync_mac.sh
```

## 官方同步说明（无破解、稳定合规）

- **飞书多维表格**：在 [飞书开放平台](https://open.feishu.cn) 创建自建应用并开通 `bitable:app:readonly`，将应用添加到自有/副本表格协作者，在 `/sync/index.html` 填入 `App ID / App Secret / App Token`（`Table IDs` 留空即可自动扫描全部子表，招聘表进投递大厅，面试题/面经/名录自动进资料库）。
- **腾讯文档 / Excel**：支持官方 OpenAPI 导出或直接将 `.xlsx` / `.csv` 拖入 `/sync/index.html`（内置纯 Python `zipfile + xml` 零依赖多 Sheet 解析器）。
- **隐私与安全**：`data/sync_config.json`、`data/career_memory.json`、`*.pdf`、`.env` 均已加入 `.gitignore`，不会上传任何个人密钥或隐私简历文件。
