param(
    [int]$Port = 19090,
    [string]$BindHost = "0.0.0.0",
    [string]$ApiKey = ""
)

$ErrorActionPreference = "Stop"

& (Join-Path $PSScriptRoot "stop_host_service_v2.ps1") -Port $Port
Start-Sleep -Seconds 2
& (Join-Path $PSScriptRoot "start_host_service_v2.ps1") -Port $Port -BindHost $BindHost -ApiKey $ApiKey
