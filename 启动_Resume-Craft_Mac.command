#!/bin/bash
# Resume-Craft · macOS 一键双击启动器（无需手敲任何命令行）
cd "$(dirname "$0")" || exit 1

clear
echo "=========================================================="
echo "  🚀 Resume-Craft · 2027 校招求职操作系统"
echo "  100% 本地运行 · 隐私零上传 · 免费开源"
echo "=========================================================="
echo ""

PY_BIN=""
for cand in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    PY_BIN="$cand"
    break
  fi
done

if [ -z "$PY_BIN" ]; then
  echo "❌ 未检测到 Python 3。请先安装 Python 3：https://www.python.org/downloads/"
  echo "按任意键退出..."
  read -r -n 1
  exit 1
fi

# 检查 8765 是否已有 Resume-Craft 在运行
if lsof -iTCP:8765 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "✅ 检测到本地 8765 端口已在运行，正在为你打开浏览器..."
  open "http://127.0.0.1:8765/"
  sleep 2
  exit 0
fi

# 查找 8765~8775 之间的空闲端口
PORT=8765
for p in 8765 8766 8767 8768 8769 8770 8775; do
  if ! lsof -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then
    PORT=$p
    break
  fi
done

echo "请选择启动模式（直接按回车 = 默认模式 1）："
echo "  [1] 本机标准模式（推荐，Mac+iPhone 直接读同步短信）"
echo "  [2] 局域网接收模式（--host 0.0.0.0，允许同 Wi-Fi iPhone快捷指令/安卓推验证码）"
echo ""
printf "请输入 1 或 2（5秒不输入自动选 1）: "
read -r -t 5 MODE_CHOICE || MODE_CHOICE="1"
echo ""

HOST="127.0.0.1"
if [ "$MODE_CHOICE" = "2" ]; then
  HOST="0.0.0.0"
  echo "📱 已开启局域网接收模式（0.0.0.0:$PORT），已内置高强度 Token 保护。"
fi

echo "⚡ 正在启动本地工作台：http://127.0.0.1:$PORT/"
echo "   （保持本窗口开启即可使用；关闭本窗口或按 Ctrl+C 停止服务）"
echo ""

"$PY_BIN" scripts/serve_editor.py --data schema/sample_resume.json --serve --host "$HOST" --port "$PORT"
