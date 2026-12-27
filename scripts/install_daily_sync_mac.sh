#!/usr/bin/env bash
# 一键注册 macOS 每日 09:00 后台静默同步（launchd），无需开终端
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.resumecraft.dailysync.plist"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.resumecraft.dailysync</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>${SCRIPT_DIR}/sync_jobs.py</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>9</integer>
    <key>Minute</key><integer>0</integer>
  </dict>
  <key>StandardOutPath</key><string>${SCRIPT_DIR}/../data/sync.log</string>
  <key>StandardErrorPath</key><string>${SCRIPT_DIR}/../data/sync.err.log</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "✅ 已启用 macOS 每日 09:00 自动同步任务：$PLIST"
echo "   立即测试运行：python3 \"${SCRIPT_DIR}/sync_jobs.py\""
