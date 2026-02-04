@echo off
chcp 65001 > nul
echo Starting Music Player - Output Window
echo Please wait...

cd /d "%~dp0"

if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo Virtual environment not found. Using system Python...
)

echo Starting player window...
py desktop_app\player_window.py

pause
