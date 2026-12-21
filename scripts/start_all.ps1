# 一键启动后端 + 前端
$root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-File", (Join-Path $PSScriptRoot "start_backend.ps1")
Start-Sleep -Seconds 3
Start-Process powershell -ArgumentList "-NoExit", "-File", (Join-Path $PSScriptRoot "start_frontend.ps1")
Write-Host "后端: http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "前端: http://localhost:5173" -ForegroundColor Green
