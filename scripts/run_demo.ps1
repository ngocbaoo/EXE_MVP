param(
    [int]$BackendPort = 8787,
    [switch]$RunWorker
)

$ErrorActionPreference = "Stop"
$scriptDir = $PSScriptRoot
$backendScript = Join-Path $scriptDir "run_backend.ps1"
$frontendScript = Join-Path $scriptDir "run_frontend.ps1"
$workerScript = Join-Path $scriptDir "run_agent_worker.ps1"
$apiBaseUrl = "http://127.0.0.1:$BackendPort/api"

if (-not (Test-Path $backendScript) -or -not (Test-Path $frontendScript)) {
    Write-Error "Required scripts are missing in scripts/."
}

Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$backendScript`"", "-Port", "$BackendPort"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$frontendScript`"", "-ApiBaseUrl", "`"$apiBaseUrl`""
if ($RunWorker) {
    if (-not (Test-Path $workerScript)) {
        Write-Error "Worker script not found: $workerScript"
    }
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$workerScript`""
}

Write-Output "Started backend and frontend in separate terminals."
Write-Output "Backend: http://127.0.0.1:$BackendPort"
Write-Output "Frontend: http://127.0.0.1:3000"
Write-Output "Frontend API: $apiBaseUrl"
if ($RunWorker) {
    Write-Output "Agent Worker: http://127.0.0.1:8790"
}
