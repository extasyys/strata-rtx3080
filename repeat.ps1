[CmdletBinding()]
param(
    [ValidateSet('auto','partial')][string] $Mode = 'auto',
    [string] $Label = (Get-Date -Format 'yyyyMMdd-HHmmss')
)
$ErrorActionPreference = 'Stop'
if ($Label -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Use letters, numbers, - or _ in the run label' }
if (Get-Process -Name 'strata','release','candidate','v4','meter' -ErrorAction SilentlyContinue) { throw 'Stop the previous model before measuring' }
$env:PYTHONUTF8='1'
$python = Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\python\python.exe'
$flags = & $python -B -I -c 'import runpy,sys; f=runpy.run_path(sys.argv[1])["EXPERIMENTS"]; print("\n".join(k+"="+v for k,v in f.items()))' "$PSScriptRoot\launch.py"
if ($LASTEXITCODE -ne 0) { throw 'Unable to load launcher flags' }
$common = @('--env','STRATA_DECODE_TIMING=1','--cases','answer,tool,short,code,lt,4k,16k,reason,haiku','--tokens','768','--effort','high')
if ($Mode -eq 'partial') { $common += @('--fixed','partial') }
$custom = @('--exe',"$env:LOCALAPPDATA\LocalAI-Build\sm86\v4.exe")
foreach ($flag in $flags) { $custom += @('--env',$flag) }
$order = if ($Mode -eq 'auto') { 'X1','S1','S2','X2','S3','X3' } else { 'S1','X1','X2','S2' }
$stockNames = @()
$customNames = @()
foreach ($item in $order) {
    $id = "$Label-$Mode-$item"
    $options = $common
    if ($item.StartsWith('X')) {
        $customNames += $id
        $options += $custom
    } else { $stockNames += $id }
    & $python -I -B -u "$PSScriptRoot\bench.py" $id @options
    if ($LASTEXITCODE -ne 0) { throw "Run $id failed" }
}
& $python -I -B "$PSScriptRoot\compare.py" ($stockNames -join ',') ($customNames -join ',')
if ($LASTEXITCODE -ne 0) { throw 'Comparison failed' }

