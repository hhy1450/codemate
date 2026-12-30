# CodeMate 一键启动：后端(:8300) + Web 平台(:8501)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { Write-Host "未找到 .venv，请先运行 .\scripts\setup.ps1"; exit 1 }

Write-Host "启动 CodeMate 后端 http://127.0.0.1:8300 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command",
    "cd '$Root\backend'; & '$Py' -X utf8 -m uvicorn app.main:app --host 127.0.0.1 --port 8300"
Start-Sleep -Seconds 3
Write-Host "启动 Web 平台 http://127.0.0.1:8501 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command",
    "cd '$Root'; & '$Py' -X utf8 -m streamlit run webui/app.py --global.developmentMode=false"
Write-Host "完成。VS Code 插件另开终端：cd extension; npm install; npm run compile 后按 F5 调试"
