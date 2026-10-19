@echo off
chcp 65001 >nul
cd /d "%~dp0"
"C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe" tools\board_test.py
if errorlevel 1 pause
