$ErrorActionPreference = 'Stop'
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python -B (Join-Path $PSScriptRoot 'deploy.py') @args
} else {
    & py -3 -B (Join-Path $PSScriptRoot 'deploy.py') @args
}
exit $LASTEXITCODE
