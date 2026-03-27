param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$UnittestArgs
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonPath = Join-Path $repoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $pythonPath)) {
    throw "Python executable not found: $pythonPath"
}

Push-Location $repoRoot
try {
    & $pythonPath -m unittest discover -s tests -v @UnittestArgs
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
