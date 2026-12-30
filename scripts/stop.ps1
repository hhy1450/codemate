# 停止 CodeMate 前后端进程
Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'uvicorn app.main|streamlit run webui' } |
    ForEach-Object { Write-Host "kill PID $($_.ProcessId): $($_.CommandLine.Substring(0,[Math]::Min(90,$_.CommandLine.Length)))"; Stop-Process -Id $_.ProcessId -Force }
Write-Host "done"
