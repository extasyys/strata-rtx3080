# Restore copies in a unique fixture. No live launcher, service, drive or VM is modified.
[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$base=Join-Path $root ('logs\rollback-fixture-'+[guid]::NewGuid().ToString('N'))
$package=Join-Path $base 'strata-3080'
$lab=Join-Path $base 'ai-lab'
$backup=Join-Path $package 'original\start-ai-lab.cmd'
$fixture=Join-Path $lab 'start-ai-lab.cmd'
$script=Join-Path $package 'rollback.ps1'
New-Item -ItemType Directory -Path "$package\original",$lab|Out-Null
Copy-Item -LiteralPath "$root\original\start-ai-lab.cmd" -Destination $backup
Copy-Item -LiteralPath "$root\rollback.ps1" -Destination $script
Copy-Item -LiteralPath "$root\..\ai-lab\start-ai-lab.cmd" -Destination $fixture
$hash=(Get-FileHash -LiteralPath $backup).Hash
if((Get-FileHash -LiteralPath $fixture).Hash -eq $hash){throw 'Use this fixture while the opt-in launcher is installed'}
& $script -RestoreLauncher | Out-Null
if(-not (Test-Path -LiteralPath "$package\stock.flag")){throw 'Missing stock selector'}
if((Get-FileHash -LiteralPath $fixture).Hash -ne $hash){throw 'Incorrect restoration'}
& $script -RestoreLauncher | Out-Null
if((Get-FileHash -LiteralPath $fixture).Hash -ne $hash){throw 'Second restore changed the file'}
Add-Content -LiteralPath $fixture -Value 'rem Test a later edit'
$edit=(Get-FileHash -LiteralPath $fixture).Hash
$blocked=$false
try {& $script -RestoreLauncher | Out-Null}
catch {if($_.Exception.Message -notlike 'Launcher edited outside*'){throw};$blocked=$true}
if(-not $blocked -or (Get-FileHash -LiteralPath $fixture).Hash -ne $edit){throw 'Failed to preserve an unknown edit'}
Write-Output 'Rollback copies passed selector creation, restore, second restore and later-edit preservation.'
