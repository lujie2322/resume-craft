# Resume-Craft Edge（Cloudflare Workers + D1 免费部署模板）

本目录提供一套完全运行在 **Cloudflare 免费套餐**（每天 10 万次请求 + 500 万次 D1 读取）的轻量后端，解锁两大进阶能力：
1. **匿名校招进度众包广场（Crowd Pulse API）**：只聚合 `{公司名, 阶段, 匿名避坑标签}`，零个人隐私，让所有推广用户在投递大厅看到真实推进速度与 KPI 岗预警；
2. **零授权码邮箱验证码中转（Email Routing Worker）**：配合主邮箱关键词转发规则，无需在脚本里配置主邮箱 IMAP 密码即可实时接码。

## 3 步部署

```bash
cd cloudflare
npx wrangler login
npx wrangler d1 create resume-craft-pulse
# 将返回的 database_id 填入 wrangler.toml 后执行：
npx wrangler d1 execute resume-craft-pulse --remote --file=schema.sql
npx wrangler deploy
```
