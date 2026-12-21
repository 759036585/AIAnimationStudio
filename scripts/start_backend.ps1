# 启动后端（自动创建虚拟环境并安装依赖）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    Write-Host "创建虚拟环境..." -ForegroundColor Cyan
    python -m venv (Join-Path $root "backend\.venv")
    & $py -m pip install --upgrade pip
    & $py -m pip install -r (Join-Path $root "backend\requirements.txt")
}

Write-Host "启动后端 http://127.0.0.1:8000 (docs: /docs)" -ForegroundColor Green
Push-Location (Join-Path $root "backend")
& $py -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
Pop-Location
