param([ValidateRange(1024,65535)][int]$FrontendPort=5173)
if ($FrontendPort -ne 5173 -and !$env:CORS_ORIGINS) {
    $env:CORS_ORIGINS = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort"
}
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
.\.venv\Scripts\python.exe -m scripts.seed_database
if ($LASTEXITCODE) { throw "Database setup failed." }
$port = 8000
if (Test-Path frontend\.env) {
    foreach ($line in Get-Content frontend\.env) {
        if ($line -match '^VITE_API_URL=http://127\.0\.0\.1:(\d+)$') { $port = [int]$Matches[1] }
    }
}
$env:VITE_API_URL = "http://127.0.0.1:$port"
$api = Start-Process -FilePath "$root\.venv\Scripts\python.exe" -WorkingDirectory $root -ArgumentList "-m uvicorn backend.local_api:app --host 127.0.0.1 --port $port --no-access-log" -PassThru -WindowStyle Hidden
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        Start-Sleep -Milliseconds 500
        if ($api.HasExited) { break }
        try {
            $health = Invoke-RestMethod "$env:VITE_API_URL/health" -TimeoutSec 2
            if ($health.status -eq 'ok' -and $health.simulated) { $ready = $true; break }
        } catch { Write-Verbose "Waiting for the API." }
    }
    if (!$ready) { throw "API unavailable. Check port $port and frontend/.env." }
    Write-Host "HavenNav API ready at $env:VITE_API_URL/docs"
    Set-Location frontend
    npm.cmd run dev -- --port $FrontendPort
} finally {
    if (!$api.HasExited) {
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($api.Id)" |
            Where-Object { $_.CommandLine -like '*uvicorn backend.local_api:app*' } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
        if (!$api.HasExited) { Stop-Process -Id $api.Id -ErrorAction SilentlyContinue }
    }
}
