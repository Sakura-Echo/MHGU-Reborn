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
if exist ".venv\player.ready" goto play
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto fail
echo ready>".venv\player.ready"
:play
".venv\Scripts\python.exe" -B player\play.py %1 || goto fail
exit /b 0
:fail
echo 请查看上方提示和 PLAY.md 中的常见问题。
pause
exit /b 1
