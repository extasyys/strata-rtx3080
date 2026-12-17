[CmdletBinding(SupportsShouldProcess=$true)]
param([switch]$RestoreLauncher,[switch]$RemoveCopy)
$ErrorActionPreference='Stop'
$stock=Join-Path $PSScriptRoot 'stock.flag'
$old=Join-Path $PSScriptRoot 'original\start-ai-lab.cmd'
$live=Join-Path (Split-Path $PSScriptRoot -Parent) 'ai-lab\start-ai-lab.cmd'
if((Test-Path -LiteralPath $stock) -and ((Get-Item -LiteralPath $stock).Attributes -band [IO.FileAttributes]::ReparsePoint)){
    throw 'Unexpected reparse point for selector'
}
if(-not (Test-Path -LiteralPath $stock) -and $PSCmdlet.ShouldProcess($stock,'Select original preset for future starts')){
    New-Item -ItemType File -Path $stock -Value 'Original selected' | Out-Null
}
if($RestoreLauncher){
    $expected='241E1E19EE89F826497D80C8BFA3D3131B8C38B551C2950FDBB2C7426A7B1107'
    if((Get-FileHash -LiteralPath $old).Hash -ne $expected){throw 'The original launcher backup changed'}
    $current=(Get-FileHash -LiteralPath $live).Hash
    if($current -ne $expected){
        if($current -ne 'C9E47A6CC0124756CFE01B27A4F233FE35E8A4F94F3A1C6E9DDFF73115479805' -or
           ((Get-Item -LiteralPath $live).Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Launcher edited outside this package, preserving it'}
        if($PSCmdlet.ShouldProcess($live,'Restore original AI Lab launcher')){
            Copy-Item -LiteralPath $old -Destination $live
            if((Get-FileHash -LiteralPath $live).Hash -ne $expected){throw 'Restore verification failed'}
        }
    }
}
if($RemoveCopy -and $PSCmdlet.ShouldProcess('E:\LocalAI-Strata','Remove only the verified PLE copy')){
    & "$PSScriptRoot\provision.ps1" -RemoveCopy
}
Write-Output 'No running server was interrupted. Stop the optimized profile with stop.cmd before the next start.'
