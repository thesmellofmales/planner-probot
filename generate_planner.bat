@echo off
chcp 65001 >nul
cd /d "%~dp0"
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
pause