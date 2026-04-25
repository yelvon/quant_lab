#Requires -Version 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
if (-not (Get-Command $python -ErrorAction SilentlyContinue)) {
    Write-Error "未找到 Python，请先安装 3.9+ 并加入 PATH，或设置 `$env:PYTHON=python3"
}

if (-not (Test-Path ".venv")) {
    Write-Host "[setup] 创建虚拟环境 .venv ..."
    & $python -m venv .venv
}

$py = if (Test-Path ".venv\Scripts\python.exe") {
    Join-Path $Root ".venv\Scripts\python.exe"
} elseif (Test-Path ".venv\bin\python") {
    Join-Path $Root ".venv\bin\python"
} else {
    Write-Error "虚拟环境中找不到 python"
}

Write-Host "[setup] pip install -e .[dev] ..."
& $py -m pip install -U pip
& $py -m pip install -e ".[dev]"

if (Get-Command npm -ErrorAction SilentlyContinue) {
    Write-Host "[setup] npm install (仓库根) ..."
    npm install
    Write-Host "[setup] npm install web\ ..."
    Push-Location web
    npm install
    Pop-Location
} else {
    Write-Warning "[setup] 未找到 npm，已跳过前端。安装 Node 18+ 后可在 web 目录 npm install。"
}

Write-Host "[setup] 完成。启动开发服务: .\scripts\dev.ps1"
