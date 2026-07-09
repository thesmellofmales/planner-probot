@echo off
chcp 65001 >nul
title Planner Pro
cd /d "%~dp0"

:MENU
cls
echo ============================================
echo       P L A N E R   P R O
echo ============================================
echo.
echo  1. Zapustit Telegram bota
echo  2. AI-analiz dannyh (Ollama/OpenAI)
echo  3. Sgenerirovat Excel-planer
echo  4. Ustanovit zavisimosti
echo  5. Vyhod
echo.
set /p choice="Vyberi deystvie (1-5): "

if "%choice%"=="1" goto BOT
if "%choice%"=="2" goto AI
if "%choice%"=="3" goto GENERATE
if "%choice%"=="4" goto INSTALL
if "%choice%"=="5" goto EXIT
goto MENU

:BOT
cls
echo Zapusk Telegram bota...
python bot\bot.py
pause
goto MENU

:AI
cls
echo ============================================
echo       AI-analiz dannyh
echo ============================================
echo.
echo  1. Analiz i rekomendacii
echo  2. Motivaciya
echo  3. Svoi vopros
echo.
set /p ai_choice="Vyberi (1-3): "
if "%ai_choice%"=="1" python ai\assistant.py analyze
if "%ai_choice%"=="2" python ai\assistant.py motivate
if "%ai_choice%"=="3" (
    set /p question="Tvoy vopros: "
    python ai\assistant.py ask "%question%"
)
echo.
pause
goto MENU

:GENERATE
cls
echo ============================================
echo       Generator Excel-planera
echo ============================================
echo.
set /p year="God (2026): "
if "%year%"=="" set year=2026
set /p month="Mesyac (1-12): "
if "%month%"=="" set month=7
set /p output="Imya fayla (Enter = avto): "
if "%output%"=="" (
    python cli.py --year %year% --month %month%
) else (
    python cli.py --year %year% --month %month% --output %output%
)
echo.
pause
goto MENU

:INSTALL
cls
echo Ustanovka zavisimostey...
pip install -r requirements.txt
echo.
pause
goto MENU

:EXIT
exit /b 0