<#
.SYNOPSIS
Starts the Agent service (:8000), Detection service (:8001), and Next.js Dashboard (:3000) locally without Docker.
#>

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython"
    exit 1
}

Write-Host "Starting Agent Service on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$AgentProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "agent_service.main:app", "--port", "8000" `
    -WorkingDirectory $Root -PassThru

Write-Host "Starting Detection Service on http://127.0.0.1:8001 ..." -ForegroundColor Cyan
$DetectionProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "detection_service.main:app", "--port", "8001" `
    -WorkingDirectory $Root -PassThru

Write-Host "Starting Next.js Dashboard on http://localhost:3000 ..." -ForegroundColor Green
$DashboardDir = Join-Path $Root "apps\dashboard"
try {
    Push-Location $DashboardDir
    npm run dev
}
finally {
    Pop-Location
    Write-Host "Stopping backend services..." -ForegroundColor Yellow
    Stop-Process -Id $AgentProc.Id, $DetectionProc.Id -Force -ErrorAction SilentlyContinue
}
