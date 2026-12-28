@echo off
chcp 65001 >nul
title Resume-Craft · 2027 校招求职操作系统
cd /d "%~dp0"

echo ==========================================================
echo   Resume-Craft · 2027 校招求职操作系统 (Windows 一键启动)
echo   100%% 本地运行 · 隐私零上传 · 免费开源
echo ==========================================================
echo.

set "PY_CMD="
where py >nul 2>&1 && (
  py -3 --version >nul 2>&1 && set "PY_CMD=py -3"
)
if "%PY_CMD%"=="" (
  where python >nul 2>&1 && (
    python --version >nul 2>&1 && set "PY_CMD=python"
  )
)
if "%PY_CMD%"=="" (
  echo [提示] 未检测到 Python 3，请先前往官网安装（安装时务必勾选 Add Python to PATH）：
  echo        https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

echo 请选择启动模式（直接按回车默认选 1）：
echo   [1] 局域网接收模式（推荐 Windows+iPhone 快捷指令 / 安卓 SmsForwarder 推验证码）
echo   [2] 仅本机模式（127.0.0.1）
echo.
set "MODE=1"
set /p "MODE=请输入 1 或 2 后按回车: "

set "HOST=0.0.0.0"
if "%MODE%"=="2" set "HOST=127.0.0.1"

echo.
echo 正在启动 Resume-Craft 本地工作台...
echo 浏览器打开后请保持本窗口开启；关闭窗口即可停止服务。
echo.
%PY_CMD% scripts\serve_editor.py --data schema\sample_resume.json --serve --host %HOST% --port 8765
pause
