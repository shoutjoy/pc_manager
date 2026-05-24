@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo Installing dependencies and PyInstaller...
python -m pip install --upgrade pip -q
python -m pip install -r "%~dp0requirements.txt" -q
python -m pip install pyinstaller -q

if errorlevel 1 (
    echo ERROR: pip install failed. Ensure Python is on PATH.
    pause
    exit /b 1
)

echo Building dist\PC_Resource_Guard.exe ...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PC_Resource_Guard --hidden-import psutil._pswindows "%~dp0pc_monitor_optimizer.py"

if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo Done: "%CD%\dist\PC_Resource_Guard.exe"
explorer /select,"%CD%\dist\PC_Resource_Guard.exe"
endlocal
