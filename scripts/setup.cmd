@echo off
rem CodeMate 一键初始化（cmd 版，不受 PowerShell 执行策略限制）
cd /d "%~dp0.."
if not exist .venv (
  echo [1/3] 创建虚拟环境 .venv ...
  python -m venv .venv || goto :err
)
echo [2/3] 安装依赖（阿里云镜像）...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ || goto :err
if not exist .env (
  copy .env.example .env >nul
  echo [3/3] 已生成 .env —— 请编辑填入 OPENAI_API_KEY
) else (
  echo [3/3] .env 已存在，跳过
)
echo 完成！下一步运行 scripts\start.cmd
pause
exit /b 0
:err
echo 安装失败：请确认已安装 Python 3.10+ 并在 PATH 中
pause
exit /b 1
