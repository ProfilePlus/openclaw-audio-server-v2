param(
    [string]$TaskName = "OpenClaw Audio Server V2 (19090)",
    [string]$ApiKey = ""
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

[Environment]::SetEnvironmentVariable("OPENCLAW_AUDIO_API_KEY", $resolvedApiKey, "User")
[Environment]::SetEnvironmentVariable("VOICE_SERVICE_API_KEY", $resolvedApiKey, "User")

$startScript = (Resolve-Path (Join-Path $PSScriptRoot "start_host_service_v2.ps1")).Path
$psHost = (Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source
if (-not $psHost) {
    $psHost = (Get-Command powershell.exe -ErrorAction Stop).Source
}

$action = New-ScheduledTaskAction `
    -Execute $psHost `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`" -Port 19090 -BindHost 0.0.0.0"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Highest

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Force | Out-Null

Write-Host "Registered scheduled task: $TaskName"
Write-Host "Persisted OPENCLAW_AUDIO_API_KEY and VOICE_SERVICE_API_KEY at user scope."
