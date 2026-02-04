@echo off
chcp 65001 >nul
echo QR Music System Start Script
echo ================================

REM 현재 디렉토리를 스크립트 위치로 설정
cd /d "%~dp0"

echo 1. Checking Python virtual environment...
if not exist "venv" (
    echo Virtual environment not found. Creating new one...
    python -m venv venv
    if errorlevel 1 (
        echo Python is not installed or venv module is unavailable.
        echo Please install Python 3.8 or higher.
        pause
        exit /b 1
    )
)

echo 2. Activating virtual environment...
call venv\Scripts\activate.bat

echo 3. Installing required packages...
py -m pip install --upgrade pip
py -m pip install Flask==2.3.3 Flask-CORS==4.0.0 requests==2.31.0 python-dotenv==1.0.0

echo 4. Initializing database...
py -c "from database.db_manager import create_database; create_database('database/music_system.db')"

echo 5. Starting web server...
echo Web server is starting. 
echo Please open http://localhost:8080 in your browser to check.
echo Run desktop application in separate window.
echo.
echo Press Ctrl+C to stop the server.
echo.
py backend/web_server.py

pause
