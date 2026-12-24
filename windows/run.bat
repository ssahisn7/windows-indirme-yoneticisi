@echo off
rem Starts WIN Download Manager from source (development). Creates the virtual environment on first run.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    py -3 -m venv .venv || exit /b 1
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py %*
