@echo off
REM ============================================================
REM  Jarvis Masaustu Asistani - Windows Baslatici
REM  Yonetici olarak calistirmaniz onerilir (hotkey/klavye icin)
REM ============================================================
chcp 65001 >nul
cd /d "%~dp0"

REM Sanal ortam varsa etkinlestir
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)

echo Jarvis baslatiliyor...
python main.py
pause
