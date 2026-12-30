@echo off
rem CodeMate setup: create venv + install deps + generate .env  (ASCII only!)
cd /d "%~dp0.."
if not exist .venv (
  echo [1/3] Creating virtual environment .venv ...
  python -m venv .venv || goto err
) else (
  echo [1/3] .venv already exists, skip
)
echo [2/3] Installing dependencies from aliyun mirror ...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ || goto err
if not exist .env (
  copy .env.example .env >nul
  echo [3/3] Created .env  --  edit it and set OPENAI_API_KEY
) else (
  echo [3/3] .env already exists, skip
)
echo Done. Next run:  scripts\start.cmd
pause
exit /b 0
:err
echo FAILED. Make sure Python 3.10+ is installed and 'python' is on PATH.
pause
exit /b 1
