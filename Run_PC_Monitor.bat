@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

REM 가상환경 우선 사용
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0pc_monitor_optimizer.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3 "%~dp0pc_monitor_optimizer.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

where python >nul 2>nul
if %errorlevel% equ 0 (
    python "%~dp0pc_monitor_optimizer.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

echo [오류] Python을 찾을 수 없습니다. python.org 에서 설치하거나 다음을 실행하세요:
echo   py -m venv .venv
echo   .venv\Scripts\pip install -r requirements.txt
pause
exit /b 1
