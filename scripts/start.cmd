@echo off
rem CodeMate 一键启动（cmd 版）：后端 :8300 + Web 平台 :8501，各开一个窗口
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo 未找到 .venv，请先运行 scripts\setup.cmd
  pause
  exit /b 1
)
echo 启动 CodeMate 后端 http://127.0.0.1:8300 ...
start "CodeMate 后端" cmd /k ""%CD%\.venv\Scripts\python.exe" -X utf8 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8300"
timeout /t 4 /nobreak >nul
echo 启动 Web 平台 http://127.0.0.1:8501 ...
start "CodeMate Web" cmd /k ""%CD%\.venv\Scripts\python.exe" -X utf8 -m streamlit run webui\app.py --global.developmentMode=false"
echo 完成：已弹出两个新窗口（后端/Web）。关闭对应窗口即停止服务。
echo VS Code 插件：用 VS Code 打开 extension 文件夹按 F5（依赖已编译）。
