$ErrorActionPreference = "Stop"
$python = Get-Command python -ErrorAction Stop
& $python.Source -c "import json, urllib.request; print('Python standard library ready')"
if ($LASTEXITCODE -ne 0) { throw "Python check failed." }
Write-Host "No extra package installation is required for this isolated benchmark."
