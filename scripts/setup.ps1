$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path '.venv\Scripts\python.exe')) {
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { python -m venv .venv }
    elseif (Test-Path "$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe") {
        & "$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv .venv
    } else { throw "Install Python 3.12 first." }
    if ($LASTEXITCODE) { throw "Environment creation failed." }
}
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if ($LASTEXITCODE) { throw "Python dependency installation failed." }
.\.venv\Scripts\python.exe -m scripts.seed_database
if ($LASTEXITCODE) { throw "Database setup failed." }
Push-Location frontend
try {
    $modules = Get-Item -LiteralPath node_modules -ErrorAction SilentlyContinue
    if ($modules -and $modules.LinkType) {
        # npm ci can remove Windows junctions. Validate externally managed modules in place.
        npm.cmd ls --depth=0
        if ($LASTEXITCODE) { throw "The linked node_modules folder has missing dependencies. Update its external installation." }
    } else {
        npm.cmd ci --no-audit --no-fund
    }
    if ($LASTEXITCODE) { throw "Frontend dependency installation failed." }
} finally { Pop-Location }
