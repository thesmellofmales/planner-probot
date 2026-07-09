@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Zapusk Telegram bota...
python bot\bot.py
pause