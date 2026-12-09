@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -m pip install ".[gui]" || exit /b 1
".venv\Scripts\python.exe" -m streamlit run app.py
