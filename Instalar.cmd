@echo off
title Instalar Control PC
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if errorlevel 1 (
  echo Falta Python 3.12 o mas nuevo. Bajalo de https://www.python.org/downloads/ y volve a abrir este archivo.
  pause
  exit /b 1
)
py -3 "%~dp0instalar.py"
pause
