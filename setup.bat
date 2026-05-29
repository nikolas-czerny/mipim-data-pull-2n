@echo off
cd /d "%~dp0"

echo Creating virtual environment...
py -m venv .venv

echo Installing requirements...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\pip.exe install -r requirements.txt

echo Installing Playwright Chromium...
.venv\Scripts\python.exe -m playwright install chromium

echo.
echo Setup done.
pause