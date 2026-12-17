[CmdletBinding()]
param([switch]$Copy, [switch]$RemoveCopy)

$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'LocalAI-Build\sm86'
$py=Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\python\python.exe'
$name='Qwen4-35B-A3B-UD-Q6_K_XL-00002-of-00002.gguf'
$original=Join-Path $env:LOCALAPPDATA "Strata\Strata-data\models\qwen4-35b-a3b\$name"
$dest='E:\LocalAI-Strata'
$replica=Join-Path $dest $name
$hash='537FAC733DD303202D4D13E517FD27EB0726B4E6452A45AE6540FA5DB067BA0E'
$index=Join-Path $PSScriptRoot 'runtime\ple-crc.bin'
if($Copy -and $RemoveCopy){throw 'Choose only one operation'}
function Test-OrdinaryPath([string]$Path) {
    $i=Get-Item -LiteralPath $Path
    if($i.FullName -ne $Path -or ($i.Attributes -band [IO.FileAttributes]::ReparsePoint)){
        throw "Unexpected path or reparse point at $Path"
    }
}
if($RemoveCopy){
    if(-not (Test-Path -LiteralPath $replica)){Write-Output 'Replica absent';return}
    Test-OrdinaryPath $dest
    Test-OrdinaryPath $replica
    if((Get-FileHash -LiteralPath $replica).Hash -ne $hash -or (Get-FileHash -LiteralPath $original).Hash -ne $hash){
        throw 'Shard identities changed. Left both files in place.'
    }
    Remove-Item -LiteralPath $replica
    Write-Output "Removed only $replica"
    return
}
if((Get-FileHash -LiteralPath $original).Hash -ne $hash){throw 'Original shard changed'}
if(-not (Test-Path -LiteralPath $replica)){
    if(-not $Copy){throw 'No verified mirror. Use -Copy to provision it.'}
    if(-not (Test-Path -LiteralPath $dest)){New-Item -ItemType Directory -Path $dest | Out-Null}
    Test-OrdinaryPath $dest
    [IO.File]::Copy($original,$replica,$false)
}
Test-OrdinaryPath $dest
Test-OrdinaryPath $replica
if((Get-FileHash -LiteralPath $replica).Hash -ne $hash){throw 'Replica changed'}
if(-not (Test-Path -LiteralPath $index)){
    New-Item -ItemType Directory -Path $root,(Split-Path $index) -Force | Out-Null
    $vc='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
    Push-Location $root
    try {
        $command='call "'+$vc+'" >nul && cl /nologo /D_CRT_SECURE_NO_WARNINGS /std:c++20 /EHsc /O2 "'+$PSScriptRoot+'\tests\page_index.cpp" /Fe:page-index.exe'
        & cmd.exe /d /c $command
        if($LASTEXITCODE){throw 'Compiler failed'}
        & "$root\page-index.exe" $original $index
        if($LASTEXITCODE){throw 'CRC32C indexing failed'}
    } finally {Pop-Location}
}
Push-Location $PSScriptRoot
try {
    & $py -B -c "import mirror; mirror.check(); print('Shard metadata and page index verified.')"
    if($LASTEXITCODE){throw 'Verification failed'}
} finally {Pop-Location}
