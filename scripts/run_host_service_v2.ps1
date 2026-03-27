param(
    [int]$Port = 19090,
    [string]$BindHost = "0.0.0.0",
    [string]$Python = (Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"),
    [string]$ApiKey = ""
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonPath = (Resolve-Path $Python).Path
if (-not (Test-Path $pythonPath)) {
    throw "Python executable not found: $pythonPath"
}

$resolvedApiKey = $ApiKey
if (-not $resolvedApiKey) {
    $resolvedApiKey = $env:OPENCLAW_AUDIO_API_KEY
}
if (-not $resolvedApiKey) {
    $resolvedApiKey = $env:VOICE_SERVICE_API_KEY
}
if (-not $resolvedApiKey) {
    throw "Missing OPENCLAW_AUDIO_API_KEY or VOICE_SERVICE_API_KEY."
}

$env:VOICE_SERVICE_BIND = "$BindHost`:$Port"
$env:VOICE_SERVICE_API_KEY = $resolvedApiKey
$env:VOICE_SERVICE_STT_BACKEND = "sensevoice"
$env:VOICE_SERVICE_TTS_BACKEND = "cosyvoice"
$env:VOICE_SERVICE_STT_WARMUP_ON_STARTUP = "1"
$env:VOICE_SERVICE_TTS_WARMUP_ON_STARTUP = "1"
$env:SENSEVOICE_DISABLE_UPDATE = "1"

Set-Location $repoRoot
& $pythonPath -m uvicorn voice_service_v2.main:app --host $BindHost --port $Port
