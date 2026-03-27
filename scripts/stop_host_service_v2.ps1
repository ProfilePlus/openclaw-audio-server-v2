param(
    [int]$Port = 19090
)

$ErrorActionPreference = "Stop"

$listenConnections = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
$listenPids = @($listenConnections | Select-Object -ExpandProperty OwningProcess -Unique)

$targetProcesses = @(
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            ($_.CommandLine -match "voice_service_v2\.main:app" -or $_.CommandLine -match "run_host_service_v2\.ps1") -and
            $_.CommandLine -match "--port\s+$Port(\s|$)"
        }
)

$allPids = @($listenPids + ($targetProcesses | Select-Object -ExpandProperty ProcessId)) |
    Where-Object { $_ } |
    Sort-Object -Unique

if (-not $allPids) {
    Write-Host "No host V2 process found on port $Port."
    exit 0
}

foreach ($processId in $allPids | Sort-Object -Descending) {
    try {
        Stop-Process -Id $processId -Force -ErrorAction Stop
        Write-Host "Stopped PID $processId"
    } catch {
        Write-Warning "Failed to stop PID ${processId}: $_"
    }
}
