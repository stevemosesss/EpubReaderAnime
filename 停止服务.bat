@echo off
title EPUB Reader - 停止服务

echo.
echo ============================================================
echo            EPUB Reader - 停止 Flask 服务
echo ============================================================
echo.

echo 正在查找并停止占用 8080 端口的进程...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8080" ^| findstr "LISTENING"') do (
    echo 正在终止进程 PID: %%a
    taskkill /f /pid %%a >nul 2>&1
)
taskkill /fi "WINDOWTITLE eq EPUB Reader-启动器*" /f >nul 2>&1

echo.
echo 服务已停止。
echo.
pause
