@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title EPUB Reader - 启动器

cd /d "%~dp0"

echo.
echo ============================================================
echo            EPUB Reader - 主题网站启动器
echo ============================================================
echo.

REM ============================================================
REM  步骤 1：自动探测 Python 版本（按优先级 3.12 > 3.10 > 3.8）
REM ============================================================
echo [1/4] 正在探测 Python 环境...

set "PY_CMD="
set "PY_VER_FOUND="

REM 尝试顺序：3.12 -> 3.10 -> 3.8 -> 系统默认 python
for %%V in (3.12 3.10 3.8) do (
    if "!PY_CMD!"=="" (
        py -%%V --version >nul 2>&1
        if not errorlevel 1 (
            echo       发现 Python %%V
            REM 检查该版本是否已有 Flask + ebooklib + lxml
            py -%%V -c "import flask, ebooklib, lxml" >nul 2>&1
            if not errorlevel 1 (
                set "PY_CMD=py -%%V"
                set "PY_VER_FOUND=%%V"
                echo       依赖库已就绪！选中 Python %%V
            ) else (
                echo       Python %%V 缺少依赖，尝试下一个版本...
            )
        )
    )
)

REM 如果 py launcher 都没找到，退而检查 PATH 里的 python
if "!PY_CMD!"=="" (
    python --version >nul 2>&1
    if not errorlevel 1 (
        python -c "import flask, ebooklib, lxml" >nul 2>&1
        if not errorlevel 1 (
            set "PY_CMD=python"
            for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set "PY_VER_FOUND=%%v"
            echo       使用系统默认 Python !PY_VER_FOUND!
        )
    )
)

REM ============================================================
REM  步骤 2：如果都没有依赖，自动安装（临时关闭系统代理）
REM ============================================================
if "!PY_CMD!"=="" (
    echo.
    echo [提示] 没有找到带 Flask 的 Python，开始自动安装依赖...
    echo.

    REM 先尝试找一个可用的 Python 来装
    set "INSTALL_CMD="
    for %%V in (3.12 3.10 3.8) do (
        if "!INSTALL_CMD!"=="" (
            py -%%V --version >nul 2>&1
            if not errorlevel 1 (
                set "INSTALL_CMD=py -%%V"
                set "PY_VER_FOUND=%%V"
            )
        )
    )
    if "!INSTALL_CMD!"=="" (
        python --version >nul 2>&1
        if not errorlevel 1 (
            set "INSTALL_CMD=python"
        )
    )

    if "!INSTALL_CMD!"=="" (
        echo.
        echo [错误] 系统中没有任何可用的 Python！
        echo        请先安装 Python 3.10 或 3.12：https://www.python.org/downloads/
        echo.
        pause
        exit /b 1
    )

    echo       使用 Python !PY_VER_FOUND! 安装依赖...
    echo       正在临时关闭系统代理以确保 pip 正常工作...

    REM 备份并关闭系统代理（注册表）
    reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyEnable /t REG_DWORD /d 0 /f >nul 2>&1

    echo       正在安装 Flask / ebooklib / lxml ...
    !INSTALL_CMD! -m pip install --user --proxy="" flask ebooklib lxml
    if errorlevel 1 (
        echo       官源失败，尝试清华镜像源...
        !INSTALL_CMD! -m pip install --user --proxy="" -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn flask ebooklib lxml
    )

    REM 恢复代理
    reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyEnable /t REG_DWORD /d 1 /f >nul 2>&1

    REM 安装后再验证一次
    !INSTALL_CMD! -c "import flask, ebooklib, lxml" >nul 2>&1
    if errorlevel 1 (
        echo.
        echo [错误] 依赖安装失败，请手动运行：
        echo        !INSTALL_CMD! -m pip install flask ebooklib lxml
        echo.
        pause
        exit /b 1
    )
    echo       依赖安装完成！

    set "PY_CMD=!INSTALL_CMD!"
)

echo.
echo [2/4] 已选定 Python：!PY_VER_FOUND!  命令：!PY_CMD!
echo       正在验证依赖...
!PY_CMD! -c "import flask; print('       Flask OK')" >nul 2>&1
!PY_CMD! -c "import ebooklib; print('       ebooklib OK')" >nul 2>&1
!PY_CMD! -c "import lxml; print('       lxml OK')" >nul 2>&1

REM ============================================================
REM  步骤 3：启动 Flask 服务
REM ============================================================
echo.
echo [3/4] 正在启动 Flask 服务...
echo       服务地址：http://localhost:8080
echo.

start "EPUB Reader-服务" /min cmd /c "!PY_CMD! app.py"

echo       正在等待服务就绪...
set /a WAIT=0
:WAIT_LOOP
timeout /t 1 /nobreak >nul
set /a WAIT+=1
!PY_CMD! -c "import urllib.request; urllib.request.urlopen('http://localhost:8080', timeout=1)" >nul 2>&1
if errorlevel 1 (
    if !WAIT! lss 20 (
        goto :WAIT_LOOP
    ) else (
        echo [警告] 服务启动超时，请检查 app.py 是否正常。
        pause
        exit /b 1
    )
)
echo       服务已就绪！耗时 !WAIT! 秒。

REM ============================================================
REM  步骤 4：打开浏览器
REM ============================================================
echo.
echo [4/4] 正在打开浏览器...
start "" http://localhost:8080

echo.
echo ============================================================
echo   网站已在浏览器中打开！
echo   Python 版本：!PY_VER_FOUND!
echo   如需停止服务，请双击 "停止服务.bat"
echo   或关闭标题为 "EPUB Reader-服务" 的窗口
echo ============================================================
echo.
echo 本窗口将在 15 秒后自动关闭...
timeout /t 15 /nobreak >nul
endlocal
exit /b 0
