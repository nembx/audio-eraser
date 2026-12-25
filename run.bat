@echo off
set "SCRIPT_DIR=%~dp0"
"%SCRIPT_DIR%.venv\Scripts\python.exe" "%SCRIPT_DIR%ffmpeg_setup.py"
if errorlevel 1 exit /b 1
"%SCRIPT_DIR%.venv\Scripts\python.exe" "%SCRIPT_DIR%app.py"
