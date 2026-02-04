@echo off
chcp 65001 >nul
echo QR Music System Desktop Application
echo ==========================================

REM 현재 디렉토리를 스크립트 위치로 설정
cd /d "%~dp0"

echo 1. Activating virtual environment...
if not exist "venv" (
    echo Virtual environment not found. Please run start_server.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo 2. Checking web server connection...
echo Please make sure web server is running. (http://localhost:5000)
echo If web server is not running, please run start_server.bat first.
echo.

echo 3. Starting desktop application...
python desktop_app/main.py

pause
