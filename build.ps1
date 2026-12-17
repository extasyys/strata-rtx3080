[CmdletBinding()]
param([switch] $Install, [switch] $CheckOnly,
      [ValidateSet('Release','Screen','Split','Baseline')][string] $Variant = 'Release')

$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'LocalAI-Build\sm86'
$stage = if ($Variant -eq 'Release') { $root } else { Join-Path $root $Variant }
$src = Join-Path $stage 'Strata-84b1e8307f54'
$cuda = Join-Path $root 'cuda'
if ($Install -and $Variant -ne 'Release') {throw 'Only the release can be installed'}
$patches = switch ($Variant) {
    Release {'release.patch'}
    Screen {'sm86.patch'}
    Split {'sm86.patch'; 'split.patch'}
}
$names = @{Release='release.exe'; Screen='v4.exe'; Split='candidate.exe'; Baseline='unmodified-sm86.exe'}

function Get-PinnedArchive([string]$Url, [string]$Path, [string]$Hash) {
    if (-not (Test-Path -LiteralPath $Path)) {
        if ($CheckOnly) { throw "Missing $Path" }
        & curl.exe -fsSL --retry 2 --max-time 480 -o "$Path.part" $Url
        if ($LASTEXITCODE -ne 0) { throw "Download failed for $Url" }
        if ((Get-FileHash -LiteralPath "$Path.part").Hash -ne $Hash) { throw "Checksum mismatch for $Url" }
        Move-Item -LiteralPath "$Path.part" -Destination $Path
    }
    if ((Get-FileHash -LiteralPath $Path).Hash -ne $Hash) { throw "Checksum mismatch for $Path" }
}

if (-not $CheckOnly) {
    New-Item -Path $cuda -ItemType Directory -Force | Out-Null
}
Get-PinnedArchive 'https://codeload.github.com/Niko1221/Strata/zip/84b1e8307f54' "$root\strata.zip" 'FC8AC0BAD69EB562605FFE62E8DDA8912DB1C42D13A4EB3CE3D009B2407D162E'
if (-not (Test-Path -LiteralPath $src) -and -not $CheckOnly) {
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    & tar.exe -xf "$root\strata.zip" -C $stage
    if ($LASTEXITCODE -ne 0) { throw 'Source extraction failed' }
}
$parts = Get-Content -LiteralPath "$PSScriptRoot\cuda-13.0.2.json" -Raw | ConvertFrom-Json
foreach ($item in $parts.psobject.Properties) {
    $part = $item.Value
    $archive = Join-Path $root ($item.Name + '.zip')
    Get-PinnedArchive ("https://developer.download.nvidia.com/compute/cuda/redist/" + $part.relative_path) $archive $part.sha256
    if ($CheckOnly) { continue }
    if ($item.Name -eq 'libcublas') {
        & tar.exe -xf $archive --strip-components=1 -C $cuda '*/include/*' '*/lib/*'
    } else {
        & tar.exe -xf $archive --strip-components=1 -C $cuda
    }
    if ($LASTEXITCODE -ne 0) { throw "Cannot unpack $archive" }
}

$validate = if ($CheckOnly) { 'check' } else { 'patch' }
& python -B "$PSScriptRoot\verify-tree.py" $validate $src "$root\strata.zip" $patches
if ($LASTEXITCODE) {throw 'Build tree did not match the selected variant'}

if ($CheckOnly) {
    Write-Output 'Source and CUDA archives verified. Source contains the patch.'
    return
}
Copy-Item -LiteralPath "$PSScriptRoot\make.cmd" -Destination $root
& "$root\make.cmd" $stage
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
if($Variant -eq 'Release') { & "$PSScriptRoot\test-io.cmd" }
elseif ($Variant -ne 'Baseline') { & "$PSScriptRoot\test.cmd" $stage }
if ($LASTEXITCODE -ne 0) { throw 'Test failed' }
$exe = Join-Path $stage 'obj\strata.exe'
Copy-Item -LiteralPath $exe -Destination (Join-Path $root $names[$Variant])
$sha = (Get-FileHash -LiteralPath $exe).Hash
Write-Output "$sha $exe"
if ($Install) {
    if(Get-Process -Name 'strata','release','candidate' -ErrorAction SilentlyContinue){throw 'Stop the engine before installing'}
    $bin = Join-Path $PSScriptRoot 'bin'
    New-Item -Path $bin -ItemType Directory -Force | Out-Null
    Copy-Item -LiteralPath $exe -Destination "$bin\strata.exe"
    Set-Content -LiteralPath "$bin\strata.sha256" -Value $sha -Encoding ascii
}

