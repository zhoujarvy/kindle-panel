@echo off
CHCP 65001 >nul
title Kindle Panel
cd /d "%~dp0.."

where python >nul 2>nul
if errorlevel 1 (
  echo 未找到 Python，请先安装 Python 3.10+ 并加入 PATH。
  pause
  exit /b 1
)

if not exist config.json (
  copy config.example.json config.json >nul
  echo 已从 config.example.json 创建 config.json
)

echo ============================================
echo   Kindle Panel 已启动
echo   电脑控制台 : http://localhost:9878/
echo   Kindle 界面 : http://[本机局域网IP]:9878/kindle/ui
echo.
echo   首次运行请先执行: pip install -r requirements.txt
echo   关闭本窗口即停止服务
echo ============================================
echo.
python app.py
pause
