@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Zapusk Streamlit dashboarda...
echo Otkroy v brauzere: http://localhost:8501
streamlit run powerbi\dashboard.py
pause