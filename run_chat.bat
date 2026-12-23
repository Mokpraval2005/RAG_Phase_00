@echo off
setlocal
set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PYTHON%" (
    echo Python was not found at "%PYTHON%".
    exit /b 1
)
cd /d "%~dp0"
"%PYTHON%" "%~dp0chat_ui.py"
