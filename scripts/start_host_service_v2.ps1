param(
    [int]$Port = 19090,
    [string]$BindHost = "0.0.0.0",
    [string]$ApiKey = "",
    [string]$LogPath = (Join-Path $PSScriptRoot "..\.runtime\host-19090-v2.log"),
    [int]$HealthTimeoutSeconds = 90
)

$ErrorActionPreference = "Stop"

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

$runnerScript = (Resolve-Path (Join-Path $PSScriptRoot "run_host_service_v2.ps1")).Path
$resolvedLogPath = [System.IO.Path]::GetFullPath($LogPath)
$logDirectory = Split-Path -Parent $resolvedLogPath
if (-not (Test-Path $logDirectory)) {
    New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
}
$stdoutLogPath = [System.IO.Path]::ChangeExtension($resolvedLogPath, ".out.log")
$stderrLogPath = [System.IO.Path]::ChangeExtension($resolvedLogPath, ".err.log")

$psHost = (Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source
if (-not $psHost) {
    $psHost = (Get-Command powershell.exe -ErrorAction Stop).Source
}

$env:OPENCLAW_AUDIO_API_KEY = $resolvedApiKey
$env:VOICE_SERVICE_API_KEY = $resolvedApiKey

$listener = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
$existingV2 = @(
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            ($_.CommandLine -match "voice_service_v2\.main:app" -or $_.CommandLine -match "run_host_service_v2\.ps1") -and
            $_.CommandLine -match "--port\s+$Port(\s|$)"
        }
)

if ($listener) {
    if ($existingV2) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/health" -TimeoutSec 5
            if ($response.StatusCode -eq 200) {
                Write-Host "Host V2 service is already healthy on port $Port."
                Write-Host "Stdout log: $stdoutLogPath"
                Write-Host "Stderr log: $stderrLogPath"
                exit 0
            }
        } catch {
            throw "Host V2 listener exists on port $Port but health probe failed. Run restart_host_service_v2.ps1 instead."
        }
    }
    throw "Another process is already listening on port $Port. Stop it or use restart_host_service_v2.ps1 after confirming ownership."
}

$process = Start-Process `
    -FilePath $psHost `
    -ArgumentList @(
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        $runnerScript,
        "-Port",
        "$Port",
        "-BindHost",
        $BindHost
    ) `
    -PassThru `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutLogPath `
    -RedirectStandardError $stderrLogPath

$deadline = (Get-Date).AddSeconds($HealthTimeoutSeconds)
$healthUrl = "http://127.0.0.1:$Port/health"
while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing $healthUrl -TimeoutSec 5
        if ($response.StatusCode -eq 200) {
            Write-Host "Started host V2 service on port $Port (launcher PID $($process.Id))."
            Write-Host "Stdout log: $stdoutLogPath"
            Write-Host "Stderr log: $stderrLogPath"
            exit 0
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}

try {
    if (-not $process.HasExited) {
        Stop-Process -Id $process.Id -Force -ErrorAction Stop
    }
} catch {
    Write-Warning "Failed to stop launcher PID $($process.Id): $_"
}

throw "Host V2 health probe failed for $healthUrl. See $stdoutLogPath and $stderrLogPath"
