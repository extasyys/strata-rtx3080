# Run in elevated Windows PowerShell. Starts only WPR, never the model.
$ErrorActionPreference = 'Stop'
if (-not ([Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))) {
    throw 'Windows kernel ETW requires an elevated PowerShell.'
}
$logs = Join-Path (Split-Path -Parent $PSScriptRoot) 'logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$wpr = "$env:SystemRoot\System32\wpr.exe"
$tag = (Get-Date -Format 'yyyyMMdd-HHmmss')
$etl = Join-Path $logs "profile-$tag.etl"
if (Test-Path -LiteralPath $etl) { throw 'Trace already exists.' }
$started = [DateTime]::UtcNow
Set-Content -LiteralPath (Join-Path $logs 'capture-request.txt') -Value $tag -Encoding ASCII
Write-Host 'Waiting up to 10 minutes for the local test workload. No recording yet.'
do {
    Start-Sleep -Milliseconds 250
    if ([DateTime]::UtcNow.Subtract($started).TotalMinutes -gt 10) { throw 'No workload arrived. Nothing recorded.' }
    $signal = Get-Item -LiteralPath (Join-Path $logs 'capture-go.txt') -ErrorAction SilentlyContinue
} until ($signal -and $signal.LastWriteTimeUtc -ge $started)
& $wpr -start GeneralProfile.Light -start GPU.Light -filemode
if ($LASTEXITCODE -ne 0) { throw "WPR start failed with $LASTEXITCODE. Other recordings left untouched." }
try {
    Set-Content -LiteralPath (Join-Path $logs 'capture-running.txt') -Value $tag -Encoding ASCII
    Write-Host 'Recording local Windows performance counters and events for 15 seconds.'
    Start-Sleep -Seconds 15
} finally {
    & $wpr -stop $etl -skipPdbGen
    if ($LASTEXITCODE -ne 0) { throw "WPR stop failed with $LASTEXITCODE" }
}
Write-Host "Finished. Local file $etl"

