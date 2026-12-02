param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root

$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Environnement Python introuvable: $Python"
}

if ($Force) {
    & $Python (Join-Path $Root 'run_benchmark.py') --force
} else {
    & $Python (Join-Path $Root 'run_benchmark.py')
}
if ($LASTEXITCODE -ne 0) {
    throw "Le benchmark s'est terminé avec le code $LASTEXITCODE"
}
