@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ====================================
echo 启动 SuperBizAgent 服务
echo ====================================
echo.

REM 检查 uv 是否安装（可选，如果没有会使用 pip）
echo [1/6] 检查包管理器...
where uv >nul 2>&1
if errorlevel 1 (
    echo [信息] uv 未安装，将使用传统 pip 方式
    echo [提示] 安装 uv 可提升速度：pip install uv
    set USE_UV=0
) else (
    echo [成功] 检测到 uv 包管理器
    set USE_UV=1
)
echo.

REM 确保 Python 版本正确
echo [2/6] 配置 Python 版本...
if exist .python-version (
    set /p PYTHON_VERSION=<.python-version
    echo [信息] 当前配置版本: !PYTHON_VERSION!
    
    REM 检查是否为 3.10（不兼容）
    echo !PYTHON_VERSION! | findstr /C:"3.10" >nul
    if not errorlevel 1 (
        echo [警告] Python 3.10 不兼容，自动更新到 3.13...
        echo 3.13> .python-version
        echo [成功] 已更新到 Python 3.13
    )
) else (
    echo [信息] 创建 .python-version 文件...
    echo 3.13> .python-version
)
echo.

REM 创建或同步虚拟环境
echo [3/6] 创建/同步虚拟环境...
if exist .venv\Scripts\python.exe (
    echo [信息] 虚拟环境已存在，检查更新...
    
    REM 如果有 uv，尝试使用 uv sync
    if "%USE_UV%"=="1" (
        uv sync 2>nul
        if errorlevel 1 (
            echo [警告] uv sync 失败，使用 pip 更新...
            .venv\Scripts\python.exe -m pip install -e . -q
        ) else (
            echo [成功] 使用 uv 同步完成
        )
    ) else (
        echo [信息] 使用 pip 更新依赖...
        .venv\Scripts\python.exe -m pip install -e . -q
    )
) else (
    echo [信息] 创建新的虚拟环境...
    
    REM 如果有 uv，尝试使用 uv sync
    if "%USE_UV%"=="1" (
        echo [信息] 尝试使用 uv sync 创建...
        uv sync 2>nul
        if not errorlevel 1 (
            echo [成功] 使用 uv 创建完成
            goto :venv_created
        )
        echo [警告] uv sync 失败，回退到传统方式...
    )
    
    REM 使用传统 Python venv 创建
    echo [信息] 使用 python -m venv 创建...
    python -m venv .venv
    if errorlevel 1 (
        echo [错误] 虚拟环境创建失败
        echo [提示] 请确保已安装 Python 3.11+
        pause
        exit /b 1
    )
    
    REM 安装依赖
    echo [信息] 安装项目依赖（这可能需要几分钟）...
    .venv\Scripts\python.exe -m pip install --upgrade pip -q
    .venv\Scripts\python.exe -m pip install -e . -q
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
    echo [成功] 虚拟环境创建完成
)

:venv_created
echo [成功] 虚拟环境就绪
echo.

REM 设置 Python 命令
set PYTHON_CMD=.venv\Scripts\python.exe

REM 检查 .env 文件
echo [4/6] 检查环境配置...
if not exist .env (
    echo [警告] 未找到 .env 文件
    echo [信息] 从 .env.example 复制...
    if exist .env.example (
        copy .env.example .env >nul
        echo [成功] 已创建 .env 文件，请编辑配置后重新运行
        echo [提示] 至少需要配置 API_KEY 和 API_BASE
        pause
        exit /b 1
    ) else (
        echo [错误] 未找到 .env.example 文件
        pause
        exit /b 1
    )
)
echo [成功] 环境配置就绪
echo.

REM 检查必要的环境变量
echo [5/6] 验证配置...
%PYTHON_CMD% -c "from dotenv import load_dotenv; load_dotenv(); import os; exit(0 if os.getenv('API_KEY') else 1)" 2>nul
if errorlevel 1 (
    echo [错误] API_KEY 未配置
    echo [提示] 请编辑 .env 文件，设置 API_KEY
    pause
    exit /b 1
)
echo [成功] 配置验证通过
echo.

REM 启动服务
echo [6/6] 启动服务...
echo ====================================
echo.

REM 使用 python -m 方式启动，确保正确加载环境变量
%PYTHON_CMD% -m src.main

REM 如果服务异常退出，暂停显示错误
if errorlevel 1 (
    echo.
    echo [错误] 服务异常退出
    pause
)
