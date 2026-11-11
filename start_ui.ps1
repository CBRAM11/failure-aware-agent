<#
.SYNOPSIS
  Start the web UI with one command:  .\start_ui.ps1

.DESCRIPTION
  Installs what is missing (FastAPI/uvicorn into .venv, npm packages), builds the frontend when its
  sources are newer than ui/frontend/dist, starts the backend on http://127.0.0.1:8000 (it serves the
  built frontend too) and opens the browser.

  -Dev    also start the Vite dev server (hot reload) on http://localhost:5173; /api is proxied to :8000
  -Build  force a fresh frontend build
  -Port   backend port (default 8000)
  -NoBrowser  don't open a browser window
#>
param(
    [switch]$Dev,
    [switch]$Build,
    [int]$Port = 8000,
    [switch]$NoBrowser
)
# Native tools (npm, vite) write warnings to stderr; failures are caught via $LASTEXITCODE instead.
$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$Py = Join-Path $Root '.venv\Scripts\python.exe'
$Front = Join-Path $Root 'ui\frontend'

if (-not (Test-Path $Py)) {
    throw "No .venv found. Create it first: python -m venv .venv; .venv\Scripts\pip install -r requirements.txt"
}

# Backend packages
& $Py -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing backend packages (fastapi, uvicorn)...'
    & $Py -m pip install -q -r (Join-Path $Root 'ui\backend\requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
}

# Node.js (PATH, or the default install folder when the PATH of this shell predates the install)
$Npm = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $Npm -and (Test-Path 'C:\Program Files\nodejs\npm.cmd')) {
    $env:Path = "C:\Program Files\nodejs;$env:Path"
    $Npm = 'C:\Program Files\nodejs\npm.cmd'
}
if (-not $Npm) { throw 'Node.js is not installed (needed for the frontend). Install the LTS from https://nodejs.org or: winget install OpenJS.NodeJS.LTS' }

Push-Location $Front
try {
    if (-not (Test-Path 'node_modules')) {
        Write-Host 'Installing frontend packages (npm install)...'
        & $Npm install --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
    }
    if (-not $Dev) {
        $dist = Join-Path $Front 'dist\index.html'
        $stale = $Build -or -not (Test-Path $dist)
        if (-not $stale) {
            $built = (Get-Item $dist).LastWriteTime
            $newest = Get-ChildItem -Recurse -File src, index.html, vite.config.ts, package.json |
                Sort-Object LastWriteTime -Descending | Select-Object -First 1
            $stale = $newest.LastWriteTime -gt $built
        }
        if ($stale) {
            Write-Host 'Building the frontend...'
            & $Npm run build
            if ($LASTEXITCODE -ne 0) { throw 'frontend build failed' }
        }
    }
} finally {
    Pop-Location
}

$url = if ($Dev) { 'http://localhost:5173' } else { "http://127.0.0.1:$Port" }
$jobs = @()
if ($Dev) {
    Write-Host 'Starting the Vite dev server on http://localhost:5173 ...'
    $jobs += Start-Process -FilePath $Npm -ArgumentList 'run', 'dev' -WorkingDirectory $Front -PassThru -WindowStyle Minimized
}
if (-not $NoBrowser) {
    Start-Job -ScriptBlock { param($u) Start-Sleep -Seconds 3; Start-Process $u } -ArgumentList $url | Out-Null
}
Write-Host "Failure-Aware Agent UI: $url   (Ctrl+C to stop)"
try {
    Push-Location $Root
    $reload = if ($Dev) { @('--reload', '--reload-dir', 'ui/backend') } else { @() }
    & $Py -m uvicorn ui.backend.app:app --host 127.0.0.1 --port $Port @reload
} finally {
    Pop-Location
    foreach ($j in $jobs) { if (-not $j.HasExited) { Stop-Process -Id $j.Id -Force -ErrorAction SilentlyContinue } }
}
