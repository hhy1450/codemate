# CodeMate 一键初始化：创建 venv + 安装依赖 + 生成 .env
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Test-Path ".venv")) {
    Write-Host "[1/3] 创建虚拟环境 .venv ..."
    python -m venv .venv
}
Write-Host "[2/3] 安装依赖 ..."
& ".venv\Scripts\python.exe" -m pip install -q --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[3/3] 已生成 .env —— 请编辑填入百炼 API Key（OPENAI_API_KEY=sk-...）"
} else {
    Write-Host "[3/3] .env 已存在，跳过"
}
Write-Host "完成！下一步运行 .\scripts\start.ps1"
