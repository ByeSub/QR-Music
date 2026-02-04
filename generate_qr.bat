@echo off
chcp 65001 >nul
echo QR Code Generator
echo ====================

REM 현재 디렉토리를 스크립트 위치로 설정
cd /d "%~dp0"

echo 1. Activating virtual environment...
if not exist "venv" (
    echo Virtual environment not found. Please run start_server.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo 2. Generating QR code...
python generate_qr.py

echo.
echo QR code has been generated.
echo Please print the generated QR code file and use it.

pause
