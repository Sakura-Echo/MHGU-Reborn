@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
set "PYTHONDONTWRITEBYTECODE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_CACHE_DIR=%CD%\build\pip-cache"
if not exist "build\tmp" mkdir "build\tmp"
set "TMP=%CD%\build\tmp"
set "TEMP=%TMP%"
if exist ".venv\Scripts\python.exe" goto install
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    python -m venv .venv || goto fail
    goto install
)
py -3 -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 (
    echo 请先安装 Python 3.12，勾选 Add Python to PATH，然后重新打开此脚本。
    goto fail
)
py -3 -m venv .venv || goto fail
:install
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto fail
".venv\Scripts\python.exe" test_workflow.py || goto fail
".venv\Scripts\python.exe" demo.py || goto fail
echo 完成。请在 build 里打开最新的 demo- 文件夹。这里是离线素材示例，不会启动游戏。
if /I not "%~1"=="--no-pause" pause
exit /b 0
:fail
echo 运行失败，请查看上方错误和 docs\START-HERE.md。
if /I not "%~1"=="--no-pause" pause
exit /b 1
