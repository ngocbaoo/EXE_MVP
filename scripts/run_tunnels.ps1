<#
.SYNOPSIS
Starts Cloudflare Tunnels (Quick Tunnels) to expose the local AI Interview MVP to the public internet.

.DESCRIPTION
This script checks for the 'cloudflared' executable and starts two tunnels:
1. Backend API Tunnel (default port 8787)
2. Frontend Web Tunnel (default port 3000)

Note: Quick Tunnels (Trycloudflare) are temporary and URLs change upon restart.

.EXAMPLE
./run_tunnels.ps1
#>

param(
    [int]$BackendPort = 8787,
    [int]$FrontendPort = 3000
)

# Check if cloudflared is installed
if (-not (Get-Command "cloudflared" -ErrorAction SilentlyContinue)) {
    Write-Host "=======================================================" -ForegroundColor Red
    Write-Host "[ERROR] 'cloudflared' is not installed or not in PATH." -ForegroundColor Red
    Write-Host "Please download it from: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    Write-Host "Or install via scoop: scoop install cloudflared"
    Write-Host "Or install via winget: winget install Cloudflare.cloudflared"
    Write-Host "=======================================================" -ForegroundColor Red
    exit 1
}

Write-Host "Starting Cloudflare Quick Tunnels..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop the tunnels." -ForegroundColor Yellow
Write-Host ""

# Start Backend Tunnel
Write-Host "Starting Backend Tunnel (Port $BackendPort)..." -ForegroundColor Green
Start-Process -NoNewWindow -FilePath "cloudflared" -ArgumentList "tunnel --url http://127.0.0.1:$BackendPort"

# Wait a second before starting the next one to avoid console output overlap
Start-Sleep -Seconds 2

# Start Frontend Tunnel
Write-Host "Starting Frontend Tunnel (Port $FrontendPort)..." -ForegroundColor Green
Start-Process -NoNewWindow -FilePath "cloudflared" -ArgumentList "tunnel --url http://127.0.0.1:$FrontendPort"

Write-Host ""
Write-Host "==========================================================================" -ForegroundColor Cyan
Write-Host "Tunnels are running in the background."
Write-Host "Look for the URLs ending in '.trycloudflare.com' in the console output above."
Write-Host "IMPORTANT: You MUST update the NEXT_PUBLIC_API_URL in frontend/.env"
Write-Host "to point to the Backend's new Cloudflare URL + '/api' for the app to work over the internet."
Write-Host "Then restart frontend (npm run dev) so NEXT_PUBLIC_API_URL is reloaded."
Write-Host "==========================================================================" -ForegroundColor Cyan
