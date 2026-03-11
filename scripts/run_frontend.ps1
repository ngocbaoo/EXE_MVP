param(
    [string]$ApiBaseUrl = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$frontendDir = Join-Path $root "frontend"

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "npm not found. Install Node.js first."
}

Set-Location $frontendDir
if ($ApiBaseUrl -and $ApiBaseUrl.Trim()) {
    $env:NEXT_PUBLIC_API_URL = $ApiBaseUrl
    Write-Output "NEXT_PUBLIC_API_URL override from script: $ApiBaseUrl"
} elseif ($env:NEXT_PUBLIC_API_URL) {
    Write-Output "NEXT_PUBLIC_API_URL from environment: $($env:NEXT_PUBLIC_API_URL)"
} else {
    Write-Output "NEXT_PUBLIC_API_URL is not overridden by script. Next.js will read from frontend/.env(.local) if present."
}

npm run dev
