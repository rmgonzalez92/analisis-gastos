@echo off
title Informe de gastos
cd /d "%~dp0"
"%LOCALAPPDATA%\Programs\Python\Python315\python.exe" -m streamlit run "informe_gastos.py"
if errorlevel 1 pause
