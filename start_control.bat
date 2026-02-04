@echo off
chcp 65001 > nul
echo Starting QR Music System - Main Control
echo =======================================
echo.
echo This will start the main control window where you can:
echo - Start/Stop web server
echo - Open/Close player window  
echo - Manage songs and settings
echo.
echo Please wait...

cd /d "%~dp0"

if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo Virtual environment not found. Using system Python...
)

echo Starting main control window...
py desktop_app\main_control.py

pause
