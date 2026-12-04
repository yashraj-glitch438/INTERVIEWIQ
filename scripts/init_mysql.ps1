# PowerShell helper to initialize INTERVIEWIQ MySQL 8.0+ database
param(
    [switch]$SeedDemo
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Test-Path ".env")) {
    Write-Error ".env file not found. Copy .env.example to .env and configure DB_USER, DB_PASSWORD, and SECRET_KEY first."
}

$PythonExe = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "Applying schema.sql to MySQL..." -ForegroundColor Cyan
if ($SeedDemo) {
    & $PythonExe scripts\init_db.py --mode mysql-sql --seed-demo
} else {
    & $PythonExe scripts\init_db.py --mode mysql-sql
}

Write-Host "Running Flask DB health check..." -ForegroundColor Cyan
& .\.venv\Scripts\flask.exe --app run.py check-db
& .\.venv\Scripts\flask.exe --app run.py db-status
