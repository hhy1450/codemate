@echo off
rem CodeMate start: backend :8300 + web ui :8501, each in its own window (ASCII only!)
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo No .venv found. Run scripts\setup.cmd first.
  pause
  exit /b 1
)
echo Starting CodeMate backend  http://127.0.0.1:8300  ...
start "CodeMate Backend" cmd /k ""%CD%\.venv\Scripts\python.exe" -X utf8 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8300"
timeout /t 4 /nobreak >nul
echo Starting CodeMate Web UI   http://127.0.0.1:8501  ...
start "CodeMate Web" cmd /k ""%CD%\.venv\Scripts\python.exe" -X utf8 -m streamlit run webui\app.py --global.developmentMode=false"
echo OK. Two new windows opened (Backend / Web). Close a window to stop it.
echo VS Code plugin: open the extension folder in VS Code and press F5.
