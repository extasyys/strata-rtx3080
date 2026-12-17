[CmdletBinding()]
param(
    [ValidateSet('daily','dailyfixed','dailyfixedp','finish','matrixp','exactp','normalp','steady','steadyfull','storage','screen')]
    [string]$Suite='daily',
    [string]$Label='',
    [ValidateRange(1,100)][int]$Blocks
)
$ErrorActionPreference='Stop'
if(-not $Label){$Label=$Suite+'-'+(Get-Date -Format 'yyyyMMdd-HHmmss')}
if($Label -notmatch '^[0-9A-Za-z_-]+$'){throw 'Invalid label'}
if(Get-Process -Name 'strata','release','candidate','v4','meter','fetch' -ErrorAction SilentlyContinue){throw 'Another model may be running'}
$py=Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\python\python.exe'
$env:PYTHONUTF8='1'
if(-not (Test-Path -LiteralPath "$PSScriptRoot\logs\corpus.json")){
    New-Item -ItemType Directory -Force "$PSScriptRoot\logs" | Out-Null
    & $py -B "$PSScriptRoot\workloads.py"
    if($LASTEXITCODE){throw 'Preparing context cases failed'}
}
$arms='vendor,release+split'
$mode='partial'
$cases='gen-code,gen-reason,gen-lt,gen-short'
$limit=800
$shuffle=98003080
$reps=6
switch($Suite){
    'daily' {$mode='auto';$cases='daily-code,daily-reason,daily-lt,tool,step2';$limit=4096;$shuffle=919200}
    'dailyfixed' {$mode='full';$cases='daily-code,daily-reason,daily-lt,tool,step2';$limit=4096;$shuffle=919201}
    'dailyfixedp' {$cases='daily-code,daily-reason,daily-lt,tool,step2';$limit=4096;$shuffle=919201}
    'finish' {$mode='auto';$cases='daily-code,daily-reason,lt-finish,tool,step2';$limit=8192;$shuffle=20907;$reps=4}
    'matrixp' {$cases='json,code,reason,extract,turn,report,long,tool,step2';$limit=1536;$shuffle=20261212}
    'exactp' {$arms='vendor+routes+exact,release+split+routes+exact';$cases='json,code,reason,gen-code,tool,step2';$limit=384;$reps=1}
    'normalp' {$arms='vendor+routes,release+split+routes,vendor+routes+predict';$cases='json,gen-code,gen-reason,gen-lt,tool,step2';$limit=384;$reps=1}
    'steady' {$shuffle=30809800}
    'steadyfull' {$mode='full';$shuffle=30809800}
    'storage' {$arms='vendor,primary,split,split+moe,vendor+awake';$mode='full';$reps=2;$limit=640;$shuffle=90601}
    'screen' {$arms='vendor+E,base+E,worker+E,rotate+E,cvec+E,moe+E,plan+E,smt+E,submit+E,all+E';$limit=448;$reps=2}
}
if($Blocks){$reps=$Blocks}
& $py -B -u "$PSScriptRoot\lab.py" $Label --mode $mode --arms $arms --cases $cases --limit $limit --blocks $reps --shuffle $shuffle
if($LASTEXITCODE){throw "Benchmark interrupted, see logs for $Label"}
& $py -B "$PSScriptRoot\examine.py" $Label
if($LASTEXITCODE){throw 'Summary failed'}
& $py -B "$PSScriptRoot\quality.py" $Label
if($LASTEXITCODE){throw 'Quality summary failed'}
if($Suite -eq 'normalp' -or $Suite -eq 'exactp'){
    $opts=@()
    if($Suite -eq 'exactp'){$opts+='--compare-only'}
    & python -B "$PSScriptRoot\profiling\replay.py" $Label @opts
    if($LASTEXITCODE){throw 'Route replay failed'}
}
