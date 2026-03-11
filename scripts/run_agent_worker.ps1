param(
    [int]$Port = 8790
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$workerDir = Join-Path $root "agent-worker"
$venvPython = Join-Path $workerDir ".venv\Scripts\python.exe"

if (Test-Path $venvPython) {
    $pythonCmd = $venvPython
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCmd = "python"
} else {
    Write-Error "Python not found. Install Python or create agent-worker\.venv first."
}

try {
    & $pythonCmd -c "import uvicorn" | Out-Null
} catch {
    Write-Error "uvicorn module not found for $pythonCmd. Install dependencies: pip install -r agent-worker/requirements.txt"
}

Set-Location $workerDir
& $pythonCmd -m uvicorn app.main:app --reload --port $Port
