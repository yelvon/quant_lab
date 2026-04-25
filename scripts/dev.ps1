#Requires -Version 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$venvScripts = Join-Path $Root ".venv\Scripts"
if (Test-Path $venvScripts) {
    $env:PATH = "$venvScripts;$env:PATH"
}

python -c "import quant_lab" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "未检测到 quant_lab 包。请先运行 .\scripts\setup.ps1"
}

if (-not (Test-Path "web\node_modules")) {
    Push-Location web
    npm install
    Pop-Location
}

Write-Host "[dev] API http://127.0.0.1:8000  |  Web http://localhost:5173"
Write-Host "[dev] 按 Ctrl+C 结束；若端口占用请自行结束对应进程。"

$api = Start-Process -FilePath "python" -ArgumentList @(
    "-m", "uvicorn", "quant_lab.interfaces.api:app",
    "--reload", "--host", "127.0.0.1", "--port", "8000"
) -PassThru -NoNewWindow

Push-Location web
$web = Start-Process -FilePath "npm" -ArgumentList @("run", "dev") -PassThru -NoNewWindow
Pop-Location

try {
    Wait-Process -Id $api.Id, $web.Id
} finally {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $web.Id -Force -ErrorAction SilentlyContinue
}
