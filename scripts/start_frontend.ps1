# 启动前端（首次自动 npm install）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "frontend")
if (-not (Test-Path "node_modules")) {
    Write-Host "安装前端依赖..." -ForegroundColor Cyan
    npm install
}
Write-Host "启动前端 http://localhost:5173" -ForegroundColor Green
npm run dev
Pop-Location
