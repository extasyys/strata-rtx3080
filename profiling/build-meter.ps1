$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'LocalAI-Build\sm86'
$tree = "$root\Strata-84b1e8307f54"
$nv = "$root\cuda"
$mod = "$PSScriptRoot\diagnostic.patch"
$zip = "$root\cuda_nvtx.zip"
if (-not (Test-Path -LiteralPath $zip)) {
    & curl.exe -fsSL 'https://developer.download.nvidia.com/compute/cuda/redist/cuda_nvtx/windows-x86_64/cuda_nvtx-windows-x86_64-13.0.85-archive.zip' -o $zip
}
if ((Get-FileHash $zip).Hash -ne '184f578d7bcce2012edf266c51dfa7834ded41464f62459f4ebcb2398cddc665') { throw 'NVTX checksum' }
& tar.exe -xf $zip --strip-components=1 -C $nv
if ($LASTEXITCODE) {throw 'NVTX extraction'}
Push-Location -LiteralPath $tree
try {
    python "$PSScriptRoot\prepare.py" $tree
    if ($LASTEXITCODE) {throw 'prepare'}
    & git.exe apply $mod
    if ($LASTEXITCODE) {throw 'diagnostic patch'}
    try {
        Copy-Item "$PSScriptRoot\flight.hpp","$PSScriptRoot\recorder.hpp" "engine\include"
        $env:LIB="$nv\lib;"+$env:LIB
        $env:LINK='/LIBPATH:"'+$nv+'\lib"'
        $env:INCLUDE="$nv\include;"+$env:INCLUDE
        & "$root\make.cmd" *> "$root\meter.log"
        if ($LASTEXITCODE) {throw 'meter compilation failed, see meter.log'}
        Copy-Item "$root\obj\strata.exe" "$root\meter.exe"
        Get-FileHash "$root\meter.exe"
    } finally {
        & git.exe apply --reverse $mod
        if ($LASTEXITCODE) {throw 'restore failed'}
    }
} finally {Pop-Location}

