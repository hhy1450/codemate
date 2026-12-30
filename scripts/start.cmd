@echo off
rem CodeMate start: backend + native web UI at http://127.0.0.1:8300 (ASCII only!)
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo No .venv found. Run scripts\setup.cmd first.
  pause
  exit /b 1
)
echo Starting CodeMate (backend + web UI) ...
start "CodeMate" cmd /k ""%CD%\.venv\Scripts\python.exe" -X utf8 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8300"
echo.
echo   Web UI   :  http://127.0.0.1:8300     (glassmorphism, recommended)
echo   API docs :  http://127.0.0.1:8300/docs
echo   Classic  :  http://127.0.0.1:8501      (optional Streamlit UI, start manually:
echo               .venv\Scripts\python.exe -m streamlit run webui\app.py --global.developmentMode=false)
echo.
echo Close the "CodeMate" window to stop the server.
echo WARNING: do NOT click inside the backend window (console QuickEdit pauses
echo          the whole server). If everything times out, click that window and
echo          press Enter or Esc to resume.
