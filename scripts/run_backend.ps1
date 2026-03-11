param(
    [int]$Port = 8787
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $root "backend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"

if (Test-Path $venvPython) {
    $pythonCmd = $venvPython
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCmd = "python"
} else {
    Write-Error "Python not found. Install Python or create backend\.venv first."
}

try {
    & $pythonCmd -c "import uvicorn" | Out-Null
} catch {
    Write-Error "uvicorn module not found for $pythonCmd. Install backend dependencies: pip install -r backend/requirements.txt"
}

Set-Location $backendDir
& $pythonCmd -m uvicorn app.main:app --reload --port $Port
