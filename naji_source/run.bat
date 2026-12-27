@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  py -3.12 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Naji is starting...
echo On this PC: http://127.0.0.1:8000
echo To open on your Android phone, connect it to the SAME Wi-Fi and visit
echo the IPv4 address shown by ipconfig, followed by :8000
echo Example: http://192.168.1.5:8000
echo If Windows Firewall asks, allow access on Private networks only.
echo.
ipconfig | findstr /i "IPv4"
echo.
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
pause
