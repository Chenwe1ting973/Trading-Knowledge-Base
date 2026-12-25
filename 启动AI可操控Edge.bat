@echo off
chcp 65001 >nul
set "PROFILE_DIR=D:\MyConfiguration\wei22.li\.gemini\antigravity\edge-mcp-profile"
if not exist "%PROFILE_DIR%" mkdir "%PROFILE_DIR%"
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="%PROFILE_DIR%" --no-first-run "https://www.tradingview.com/chart/?symbol=NASDAQ%%3AAMD"
echo 已启动 AI 可直连操控的 Edge 浏览器（端口 9222，登录态自动保存）。
