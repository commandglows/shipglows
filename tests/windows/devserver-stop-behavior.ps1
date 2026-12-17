$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$modulePath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServer.psm1'))
Import-Module $modulePath -Force -DisableNameChecking
try {
    $module = Get-Module ShipGlows.DevServer
    & $module {
        $script:entry = [pscustomobject]@{name='test';path='C:\workspace\test';kind='vite';port=3000;status='stopped';pid=0;startTimeUtc=$null;lastError=$null}
        $config = [pscustomobject]@{}
        function ConvertTo-SgCanonicalPath { 'C:\workspace\test' }
        function Read-SgRegistry { [pscustomobject]@{schemaVersion=1;projects=@($script:entry)} }
        function Test-SgProcessIdentity { [int]$script:entry.pid -gt 0 }
        function Test-SgPortAvailable { $true }
        function Stop-SgOwnedFlutterListener { $false }
        function Stop-SgProcessTree { $script:entry.pid = 0 }
        function Invoke-SgRegistryMutation { param($Config,$Mutation); $registry=Read-SgRegistry; & $Mutation $registry; $registry }
        $warnings = @(); function Write-SgWarn { param($Message); $script:warnings += $Message }
        $script:entry.lastError='stale live error'
        if (Stop-SgProjectCore $config $script:entry.path) { throw 'Stopping an already stopped entry reported a process stop.' }
        if ($script:entry.lastError) { throw 'Idempotent stop retained a stale live error.' }
        if ($warnings.Count -ne 0) { throw 'Stopping an already stopped entry emitted a warning.' }
        $script:entry.status='running'; $script:entry.pid=77
        if (-not (Stop-SgProjectCore $config $script:entry.path)) { throw 'Running process stop was not reported.' }
    }
    & $module {
        $entry=[pscustomobject]@{name='unproved';path='C:\workspace\unproved';kind='vite';port=3000;status='running';pid=88;startTimeUtc=$null;lastError=$null}
        $config=[pscustomobject]@{}
        function ConvertTo-SgCanonicalPath{'C:\workspace\unproved'}
        function Read-SgRegistry{[pscustomobject]@{schemaVersion=1;projects=@($entry)}}
        function Test-SgProcessIdentity{$false}
        function Test-SgPortAvailable{$false}
        function Wait-SgManagedExtinction{$false}
        function Stop-SgOwnedFlutterListener{$false}
        function Stop-SgOwnedFlutterBrowser{$false}
        function Invoke-SgRegistryMutation{throw 'Registry mutation must not run before extinction proof.'}
        $failed=$false
        try{Stop-SgProjectCore $config $entry.path|Out-Null}catch{$message=$_.Exception.Message;$failed=$message-like'*could not prove*'}
        if(-not$failed){throw "Unproved extinction did not fail closed: $message"}
        if($entry.status-ne'running'-or[int]$entry.pid-ne88){throw "Unproved extinction changed durable state: status=$($entry.status) pid=$($entry.pid)"}
    }
    # A vanished managed job is the normal end of a session that is already going away: no warning, no forced tree stop.
    & $module {
        $script:entry=[pscustomobject]@{name='drain';path='C:\workspace\drain';kind='vite';port=3000;status='running';pid=66;startTimeUtc=$null;lastError=$null;jobName='Local\ShipGlows-test'}
        $config=[pscustomobject]@{}
        $script:alive=$false; $script:polls=0; $script:forced=@(); $script:warned=@()
        function ConvertTo-SgCanonicalPath{'C:\workspace\drain'}
        function Read-SgRegistry{[pscustomobject]@{schemaVersion=1;projects=@($script:entry)}}
        function Test-SgProcessIdentity{$script:alive}
        # The port stays held for two polls after the job lookup, as a draining listener would.
        function Test-SgPortAvailable{$script:polls++; $script:polls -gt 3}
        function Stop-SgManagedJob{$false}
        function Stop-SgOwnedFlutterListener{$false}
        function Stop-SgOwnedFlutterBrowser{$false}
        function Stop-SgProcessTree{$script:forced+=[int]$args[0]; $script:alive=$false}
        function Invoke-SgRegistryMutation{param($Config,$Mutation); $registry=Read-SgRegistry; & $Mutation $registry; $registry}
        function Write-SgWarn{param($Message); $script:warned+=$Message}
        [void](Stop-SgProjectCore $config $script:entry.path)
        if($script:warned.Count-ne0){throw "A job that vanished after the process ended still warned: $($script:warned-join'|')"}
        if($script:forced.Count-ne0){throw 'A job that vanished after the process ended still forced a tree stop.'}
        if((Get-SgEntrySession $script:entry 'web').status-ne'stopped'){throw "Session did not end stopped: $((Get-SgEntrySession $script:entry 'web').status)"}
        # Identity still alive with the job gone: the warning and the verified forced stop remain.
        $script:entry=[pscustomobject]@{name='drain';path='C:\workspace\drain';kind='vite';port=3000;status='running';pid=67;startTimeUtc=$null;lastError=$null;jobName='Local\ShipGlows-test'}; $script:alive=$true; $script:polls=10; $script:forced=@(); $script:warned=@()
        [void](Stop-SgProjectCore $config $script:entry.path)
        if($script:warned.Count-ne1-or$script:warned[0]-notlike'*Managed process job is unavailable*'){throw "A live process with no job did not warn: $($script:warned-join'|')"}
        if(($script:forced-join',')-ne'67'){throw "A live process with no job was not force-stopped: $($script:forced-join',')"}
        if((Get-SgEntrySession $script:entry 'web').status-ne'stopped'){throw "Forced stop did not end stopped: $((Get-SgEntrySession $script:entry 'web').status)"}
    }
    $stopOrder=& $module {
        $script:stopOrder=@()
        function script:Get-CimInstance{@(
            [pscustomobject]@{ProcessId=900;ParentProcessId=500},
            [pscustomobject]@{ProcessId=100;ParentProcessId=900},
            [pscustomobject]@{ProcessId=100;ParentProcessId=900},
            [pscustomobject]@{ProcessId=500;ParentProcessId=100},
            [pscustomobject]@{ProcessId=700;ParentProcessId=666},
            [pscustomobject]@{ProcessId=800;ParentProcessId=1}
        )}
        function script:Stop-Process{param($Id,[switch]$Force,$ErrorAction)$script:stopOrder += [int]$Id}
        Stop-SgProcessTree 900
        return ,$script:stopOrder
    }
    if(($stopOrder-join',')-ne'500,100,900'){throw "Process tree stop was not child-first: $($stopOrder-join',')"}
    if(@($stopOrder|Sort-Object -Unique).Count-ne$stopOrder.Count){throw 'Process tree stop terminated a duplicated or cyclic PID more than once.'}
    if(700-in$stopOrder-or800-in$stopOrder-or666-in$stopOrder){throw 'Process tree stop overreached into an orphan, missing parent, or unrelated process.'}
    $entrypoint = Get-Content -Raw ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServerCli.ps1')))
    # The stop result is captured (for -Envelope), never written to the pipeline.
    if ($entrypoint -notmatch "'stop' \{\s*if \(\`$ProjectPath\) \{\s*\`$stopped = \[bool\]\(Stop-SgProject \`$config \`$ProjectPath -Target \(Get-SgRequestedTarget\)\)") { throw 'Direct stop does not suppress the internal Boolean result.' }
    if (-not $entrypoint.Contains('function Invoke-SgRequiredStart') -or -not $entrypoint.Contains("`$result.status -eq 'error'") -or -not $entrypoint.Contains('throw $reason')) { throw 'One-shot startup errors are not converted into a non-zero CLI failure.' }
    if (-not $entrypoint.Contains("'reload' {") -or -not $entrypoint.Contains('Invoke-SgFlutterProjectReload $config $ProjectPath 40')) { throw 'The explicit managed Flutter reload command is not dispatched.' }
    $tokens=$null;$errors=$null
    $ast=[Management.Automation.Language.Parser]::ParseInput($entrypoint,[ref]$tokens,[ref]$errors)
    $startFunction=$ast.Find({param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Invoke-SgRequiredStart'},$true)
    if(-not$startFunction-or$errors.Count){throw 'Could not isolate the one-shot start wrapper for behavioral proof.'}
    Invoke-Expression $startFunction.Extent.Text
    $config=[pscustomobject]@{}
    $FlutterDevice='android';$FlutterDeviceId='fixture-device';$FlutterMode='profile';$TauriDevice='';$TauriDeviceId='';$Frontend='';$Replace=$false;$FlutterEnvironment='';$TauriEnvironment=''
    function Start-SgProject {
        param($Config,$Path,$RequestedPort,[switch]$FlutterVisible,$FlutterDevice,$FlutterDeviceId,$FlutterMode,$FlutterEnvironment,[switch]$Restart,$TauriDevice,$TauriDeviceId,$TauriEnvironment,$Frontend,[switch]$Replace)
        if($FlutterDevice-ne'android'-or$FlutterDeviceId-ne'fixture-device'-or$FlutterMode-ne'profile'){throw 'One-shot start lost explicit Flutter target/device/mode selection.'}
        'setup output';'launch output';[pscustomobject]@{status='running';lastError=$null;path='C:\workspace\test'}
    }
    $capturedStart=@(Invoke-SgRequiredStart 'C:\workspace\test' 6>&1)
    $informationText=@($capturedStart|Where-Object{$_-is[Management.Automation.InformationRecord]}|ForEach-Object{[string]$_.MessageData})
    if('setup output'-notin$informationText-or'launch output'-notin$informationText){throw 'One-shot start did not preserve both pre-result messages on the Information stream.'}
    $startResult=@($capturedStart|Where-Object{$_-isnot[Management.Automation.InformationRecord]})|Select-Object -First 1
    if($startResult.status-ne'running'-or$startResult.path-ne'C:\workspace\test'){throw 'One-shot start did not select the final structured result after informational output.'}
    function Start-SgProject { 'setup output';[pscustomobject]@{status='error';lastError='actionable startup failure';path='C:\workspace\test'} }
    $startFailed=$false
    try{Invoke-SgRequiredStart 'C:\workspace\test'|Out-Null}catch{$startFailed=$_.Exception.Message-eq'actionable startup failure'}
    if(-not$startFailed){throw 'One-shot start did not preserve lastError as a non-zero failure after informational output.'}
    function Start-SgProject { [pscustomobject]@{status='running';lastError=$null;path='C:\workspace\test'};[pscustomobject]@{status='running';lastError=$null;path='C:\workspace\test'} }
    $ambiguousFailed=$false
    try{Invoke-SgRequiredStart 'C:\workspace\test'|Out-Null}catch{$ambiguousFailed=$_.Exception.Message-like'*one structured result*'}
    if(-not$ambiguousFailed){throw 'One-shot start accepted ambiguous structured results as success.'}
    function Start-SgProject { 'setup output only' }
    $missingFailed=$false
    try{Invoke-SgRequiredStart 'C:\workspace\test' 6>&1|Out-Null}catch{$missingFailed=$_.Exception.Message-like'*one structured result*'}
    if(-not$missingFailed){throw 'One-shot start accepted zero structured results as success.'}
    Write-Host 'Windows DevServer idempotent stop: OK'
} finally { Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue }
