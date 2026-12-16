$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
# A local backend is never left running unsupervised behind a ready registry record. The fixture backend re-executes
# itself like the ShipGlows runner (runner -> doppler run -> runner -> server): its intermediate exits, so the listener
# no longer descends from the supervisor's child and only its Windows Job still holds it.
#  1. A surface-level projection that lags behind the per-target sessions never ends supervision.
#  2. Once every target is gone, the supervisor stops the whole backend Job (the orphaned listener included) and
#     records it, instead of killing only its child's process tree.
#  3. A backend that loses readiness stops its whole Job and records the error.
$previousManagedPowerShell=$env:SHIPGLOWS_MANAGED_PWSH
$env:SHIPGLOWS_MANAGED_PWSH=(Get-Process -Id $PID).Path
$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.DevServer.psm1'))
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('sg-backend-supervision-'+[guid]::NewGuid().ToString('N'))
$surface=Join-Path $fixture 'surface'
$runtime=Join-Path $fixture 'runtime'
$bodyError=$null; $cleanupError=$null
$strayProcesses=New-Object 'System.Collections.Generic.List[Diagnostics.Process]'
function Write-Manifest($Manifest) { $Manifest | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $surface '.shipglows.backend.json') -Encoding utf8 }
function Assert-Throws([scriptblock]$Action,[string]$Pattern) {
    try { & $Action; throw 'Expected rejection was not raised.' } catch { if ($_.Exception.Message -notmatch $Pattern) { throw } }
}
function ConvertTo-TestLiteral([string]$Value) { return "'$($Value.Replace("'", "''"))'" }
function Get-FreeTestPort {
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start(); $port=$listener.LocalEndpoint.Port; $listener.Stop(); return $port
}
function Wait-Condition([scriptblock]$Condition,[int]$TimeoutSeconds,[string]$FailureMessage) {
    $deadline=[DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    while (-not (& $Condition)) {
        if ([DateTime]::UtcNow -ge $deadline) { throw $FailureMessage }
        Start-Sleep -Milliseconds 150
    }
}
function New-StagedDevServerModule([string]$TargetDir,[string]$Preamble,[string]$Postamble='') {
    $sourceDir=[IO.Path]::GetDirectoryName($modulePath)
    foreach ($helper in @('ShipGlows.FlutterConfiguration.ps1','ShipGlows.Backend.ps1')) {
        Copy-Item -LiteralPath (Join-Path $sourceDir $helper) -Destination (Join-Path $TargetDir $helper) -Force
    }
    $body=[IO.File]::ReadAllText($modulePath)
    [IO.File]::WriteAllText((Join-Path $TargetDir 'ShipGlows.DevServer.psm1'), ($Preamble + [Environment]::NewLine + $body + [Environment]::NewLine + $Postamble), [Text.UTF8Encoding]::new($false))
}
function Invoke-WithSupervisorOverride([string]$SupervisorPath,[hashtable]$HookState,[scriptblock]$Action) {
    & $module {
        param($Override,$State)
        $script:SgTestOverrideSupervisor=$Override
        $script:SgTestHookState=$State
        $script:SgTestOriginalDetached=${function:Start-SgDetachedProcess}
        function script:Start-SgDetachedProcess {
            param([string]$FilePath,[string[]]$ArgumentList,[string]$WorkingDirectory,[string]$RedirectStandardOutput,[string]$RedirectStandardError,[hashtable]$EnvironmentVariables,[string]$SecretTokenPath='')
            $isSupervisor=($ArgumentList.Count -eq 6 -and $ArgumentList[3] -like '*ShipGlows.BackendSupervisor.ps1*')
            if ($isSupervisor) {
                $ArgumentList=@($ArgumentList[0],$ArgumentList[1],$ArgumentList[2],('"' + $script:SgTestOverrideSupervisor + '"'),$ArgumentList[4],$ArgumentList[5])
                if ($null -ne $script:SgTestHookState) { $script:SgTestHookState.LaunchDir=Split-Path -Parent $RedirectStandardError }
            }
            $result=& $script:SgTestOriginalDetached $FilePath $ArgumentList $WorkingDirectory $RedirectStandardOutput $RedirectStandardError $EnvironmentVariables $SecretTokenPath
            if ($isSupervisor -and $null -ne $script:SgTestHookState) { $script:SgTestHookState.WrapperPid=[int]$result.Id }
            return $result
        }
    } $SupervisorPath $HookState
    try { & $Action } finally { & $module { Set-Item function:script:Start-SgDetachedProcess $script:SgTestOriginalDetached } }
}
function Get-SupervisorProcessId([int]$LauncherId) {
    $found=@(Get-CimInstance Win32_Process -Filter "ParentProcessId = $LauncherId" | Where-Object { [string]$_.CommandLine -like '*ShipGlows.BackendSupervisor.ps1*' })
    if ($found.Count -ne 1) { throw "Backend supervisor of launcher $LauncherId not found." }
    return [int]$found[0].ProcessId
}
function Wait-Orphaned($Backend,[int]$Port) {
    # The intermediate exits right after starting the listener: wait until the listener lost its parent chain.
    $deadline=[DateTime]::UtcNow.AddSeconds(60)
    while ((& $module {param($Process,$Port) Test-SgBackendListenerOwned $Process $Port} $Backend.process $Port) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 500 }
    if (& $module {param($Process,$Port) Test-SgBackendListenerOwned $Process $Port} $Backend.process $Port) { throw 'Fixture listener still descends from the supervisor; the exited-intermediate shape is not reproduced.' }
}
function Wait-JobEnded($Backend,[int]$Port,[string]$Context) {
    # The launcher waits while its Job holds any process: its exit proves the whole Job ended.
    $deadline=[DateTime]::UtcNow.AddSeconds(40)
    while (((& $module {param($Process) Test-SgProcessIdentity $Process} $Backend.process) -or -not (Test-SgPortAvailable $Port)) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 500 }
    if (-not (Test-SgPortAvailable $Port)) { throw "${Context}: the backend listener outlived its supervisor (orphaned process left in the backend Job)." }
    if (& $module {param($Process) Test-SgProcessIdentity $Process} $Backend.process) { throw "${Context}: the backend Job still holds a process after its supervisor stopped." }
}
try {
    New-Item -ItemType Directory -Path $surface,$runtime,(Join-Path $runtime 'logs') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $surface 'package.json') -Value '{"devDependencies":{"vite":"latest"},"scripts":{"dev":"vite"}}'
    Set-Content -LiteralPath (Join-Path $surface 'backend.py') -Value @'
import subprocess, sys, time
if sys.argv[1] == 'middle':
    subprocess.Popen([sys.executable, '-m', 'http.server', sys.argv[2], '--bind', '127.0.0.1'])
    time.sleep(8)
    sys.exit(0)
subprocess.Popen([sys.executable, __file__, 'middle', sys.argv[1]]).wait()
while True:
    time.sleep(1)
'@
    Import-Module $modulePath -Force -DisableNameChecking
    $module=Get-Module ShipGlows.DevServer
    $config=[pscustomobject]@{Workspace=$fixture;RuntimeDirectory=$runtime;RegistryPath=(Join-Path $runtime 'registry.json');LockPath=(Join-Path $runtime 'registry.lock');LogDirectory=(Join-Path $runtime 'logs');PortStart=34000;PortEnd=34999}
    & $module {
        function script:Invoke-SgDependencySetup { }
        function script:Get-SgLaunchSpec {
            param($ProjectPath,$Kind,$Port)
            [pscustomobject]@{FilePath=(Get-SgCommandPath @('python.exe'));Arguments=@('-m','http.server',[string]$Port,'--bind','127.0.0.1');Signature='http.server';Interactive=$false}
        }
    }
    $backendPort=Get-FreeTestPort
    $local=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py',[string]$backendPort);authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url="http://127.0.0.1:$backendPort/";statusCode=200;timeoutSeconds=30}}
    Write-Manifest $local

    $running=Start-SgProject $config $surface
    if ($running.status -ne 'running' -or -not $running.backend.process.jobName) { throw 'Local supervised backend did not become ready.' }
    Wait-Orphaned $running.backend $backendPort
    $supervisor=Get-SupervisorProcessId ([int]$running.backend.process.pid)

    # 1. The surface-level copy lags behind its live target session (pid 0 here); the target still runs.
    $projectPath=[string]@((Read-SgRegistry $config).projects)[0].path
    & $module { param($Config,$Path) Invoke-SgRegistryMutation $Config { param($data) $entry=@($data.projects | Where-Object { $_.path -eq $Path })[0]; $entry.pid=0 } -SkipProjection | Out-Null } $config $projectPath
    Start-Sleep -Seconds 8
    if (-not (Get-Process -Id $supervisor -ErrorAction SilentlyContinue)) { throw 'Backend supervisor exited while a target session was live (surface-level projection read as the application).' }
    if (-not (& $module {param($Readiness) Test-SgBackendReady $Readiness} $local.readiness)) { throw 'Backend stopped serving while a target session was live.' }
    & $module { param($Config) Invoke-SgRegistryMutation $Config { param($data) } | Out-Null } $config
    if ([int]@((Read-SgRegistry $config).projects)[0].pid -ne [int]$running.pid) { throw 'Surface projection fixture was not restored.' }

    # 2. Every target is gone: the whole backend Job stops, orphaned listener included, and the registry says so.
    & $module { param($Id) Stop-SgProcessTree $Id } ([int]$running.pid)
    Wait-JobEnded $running.backend $backendPort 'Application gone'
    $stored=@((Read-SgRegistry $config).projects)[0]
    if ($stored.backend.status -eq 'ready') { throw 'Registry still records a ready backend after its supervisor stopped it.' }

    # 3. The backend loses readiness: the application stops, the error is recorded and the whole Job ends.
    $running=Start-SgProject $config $surface
    if ($running.status -ne 'running') { throw 'Local supervised backend did not restart.' }
    Wait-Orphaned $running.backend $backendPort
    $listeners=@(Get-NetTCPConnection -State Listen -LocalPort $backendPort | Select-Object -ExpandProperty OwningProcess -Unique)
    if ($listeners.Count -ne 1) { throw 'Could not identify the unique backend listener.' }
    Stop-Process -Id $listeners[0] -Force
    Wait-JobEnded $running.backend $backendPort 'Lost readiness'
    $deadline=[DateTime]::UtcNow.AddSeconds(20)
    do { $stored=@((Read-SgRegistry $config).projects)[0]; if ($stored.backend.status -eq 'error') { break }; Start-Sleep -Milliseconds 250 } while ([DateTime]::UtcNow -lt $deadline)
    if ($stored.status -ne 'error' -or $stored.backend.status -ne 'error') { throw 'Backend loss did not persist an error.' }
    if (& $module {param($Entry) Test-SgProcessIdentity $Entry} $running) { throw 'Backend loss did not stop the application.' }
    [void](Stop-SgProject $config $surface)

    $sourceSupervisor=Join-Path ([IO.Path]::GetDirectoryName($modulePath)) 'ShipGlows.BackendSupervisor.ps1'

    # 4. Child starts and becomes ready before Import-Module finishes; delayed Import-Module still attaches supervision.
    $parallelDir=Join-Path $fixture 'parallel-import'
    New-Item -ItemType Directory -Path $parallelDir -Force | Out-Null
    $parallelSupervisor=Join-Path $parallelDir 'ShipGlows.BackendSupervisor.ps1'
    Copy-Item -LiteralPath $sourceSupervisor -Destination $parallelSupervisor -Force
    $importStarted=Join-Path $parallelDir 'import-started'
    $importRelease=Join-Path $parallelDir 'import-release'
    $importDone=Join-Path $parallelDir 'import-done'
    $parallelPreamble=@"
`$ErrorActionPreference='Stop'
[IO.File]::WriteAllText($(ConvertTo-TestLiteral $importStarted), '1')
`$deadline=[DateTime]::UtcNow.AddSeconds(120)
while (-not (Test-Path -LiteralPath $(ConvertTo-TestLiteral $importRelease) -PathType Leaf)) {
    if ([DateTime]::UtcNow -ge `$deadline) { throw 'Parallel import fixture timed out waiting for import-release.' }
    Start-Sleep -Milliseconds 100
}
"@
    $parallelPostamble="[IO.File]::WriteAllText($(ConvertTo-TestLiteral $importDone), '1')"
    New-StagedDevServerModule $parallelDir $parallelPreamble $parallelPostamble
    $local.command.arguments=@('backend.py',[string]$backendPort); $local.dependencies=@('package.json','backend.py'); $local.readiness.timeoutSeconds=30
    Write-Manifest $local
    Invoke-WithSupervisorOverride $parallelSupervisor $null {
        $running=Start-SgProject $config $surface
        if ($running.status -ne 'running' -or -not $running.backend.process.jobName) { throw 'Parallel backend launch did not become ready before Import-Module finished.' }
        Wait-Condition { Test-Path -LiteralPath $importStarted -PathType Leaf } 60 'Delayed Import-Module fixture did not begin loading.'
        if (Test-Path -LiteralPath $importDone -PathType Leaf) { throw 'Import-Module completed before Start-SgProject returned; parallel start was not proved.' }
        [IO.File]::WriteAllText($importRelease, '1')
        Wait-Condition { Test-Path -LiteralPath $importDone -PathType Leaf } 60 'Delayed Import-Module fixture did not finish after release.'
        & $module { param($Id) Stop-SgProcessTree $Id } ([int]$running.pid)
        Wait-JobEnded $running.backend $backendPort 'Parallel import supervision'
        $stored=@((Read-SgRegistry $config).projects)[0]
        if ($stored.backend.status -eq 'ready') { throw 'Registry still records a ready backend after delayed Import-Module supervision stopped it.' }
    }
    [void](Stop-SgProject $config $surface)

    # 5a. If Import-Module fails after the child started an orphaned listener, the whole Windows Job is terminated.
    $importFailDir=Join-Path $fixture 'import-fail'
    New-Item -ItemType Directory -Path $importFailDir -Force | Out-Null
    $importFailSupervisor=Join-Path $importFailDir 'ShipGlows.BackendSupervisor.ps1'
    Copy-Item -LiteralPath $sourceSupervisor -Destination $importFailSupervisor -Force
    $middlePidFile=Join-Path $importFailDir 'middle-pid.txt'
    $listenerConfirmed=Join-Path $importFailDir 'listener-confirmed'
    Set-Content -LiteralPath (Join-Path $surface 'backend-orphan-503.py') -Encoding utf8 -Value @'
import http.server, os, socket, subprocess, sys, time
mode = sys.argv[1]
if mode == 'server':
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(503)
            self.send_header('Content-Length', '0')
            self.end_headers()
        def log_message(self, *a): pass
    http.server.HTTPServer(('127.0.0.1', int(sys.argv[2])), H).serve_forever()
elif mode == 'middle':
    port = int(sys.argv[2])
    pid_file = sys.argv[3]
    subprocess.Popen([sys.executable, __file__, 'server', str(port)])
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.1)
    with open(pid_file, 'w', encoding='utf-8') as f:
        f.write(str(os.getpid()))
    sys.exit(0)
else:
    subprocess.Popen([sys.executable, __file__, 'middle', sys.argv[1], sys.argv[2]])
    while True:
        time.sleep(1)
'@
    Set-Content -LiteralPath (Join-Path $importFailDir 'ShipGlows.DevServer.psm1') -Encoding utf8 -Value @"
`$ErrorActionPreference='Stop'
`$deadline=[DateTime]::UtcNow.AddSeconds(60)
while (`$true) {
    if ([DateTime]::UtcNow -ge `$deadline) { throw 'Import-fail fixture timed out waiting for orphaned listener.' }
    if (Test-Path -LiteralPath $(ConvertTo-TestLiteral $middlePidFile) -PathType Leaf) {
        `$midText=([IO.File]::ReadAllText($(ConvertTo-TestLiteral $middlePidFile))).Trim()
        if (`$midText -match '^\d+$' -and -not (Get-Process -Id ([int]`$midText) -ErrorAction SilentlyContinue)) {
            `$probe=$null
            try {
                `$probe=[Net.Sockets.TcpClient]::new('127.0.0.1', $backendPort)
                if (`$probe.Connected) { break }
            } catch { } finally { if (`$probe) { `$probe.Dispose() } }
        }
    }
    Start-Sleep -Milliseconds 150
}
[IO.File]::WriteAllText($(ConvertTo-TestLiteral $listenerConfirmed), '1')
throw 'Simulated ShipGlows.DevServer module import failure.'
"@
    $local.command.arguments=@('backend-orphan-503.py',[string]$backendPort,$middlePidFile); $local.dependencies=@('package.json','backend-orphan-503.py'); $local.readiness.timeoutSeconds=60
    Write-Manifest $local
    $hookState=@{ LaunchDir=''; WrapperPid=0 }
    Invoke-WithSupervisorOverride $importFailSupervisor $hookState {
        Assert-Throws { Start-SgProject $config $surface } 'Backend exited before readiness|Backend supervisor exited during startup'
        if (-not (Test-Path -LiteralPath $listenerConfirmed -PathType Leaf)) { throw 'Import-fail fixture never proved the orphaned listener started before Import-Module threw.' }
        Wait-Condition { (Test-SgPortAvailable $backendPort) -and -not (Get-Process -Id $hookState.WrapperPid -ErrorAction SilentlyContinue) } 15 'Import-Module failure left the orphaned listener or backend Job alive.'
        $failStderr=[IO.File]::ReadAllText((Join-Path $hookState.LaunchDir 'stderr.log'))
        if ($failStderr -notmatch 'Simulated ShipGlows\.DevServer module import failure\.' -or $failStderr -notmatch 'Stopping the backend Job') {
            throw "Import-fail stderr.log missed the module failure or Job termination message: $failStderr"
        }
    }
    [void](Stop-SgProject $config $surface)

    # 5b. If Import-Module fails and the Job is not proved, Job termination is refused and the child tree is killed.
    $unprovedDir=Join-Path $fixture 'import-fail-unproved'
    New-Item -ItemType Directory -Path $unprovedDir -Force | Out-Null
    $unprovedSupervisor=Join-Path $unprovedDir 'ShipGlows.BackendSupervisor.ps1'
    Copy-Item -LiteralPath $sourceSupervisor -Destination $unprovedSupervisor -Force
    $fallbackPort=Get-FreeTestPort
    $fallbackConfirmed=Join-Path $unprovedDir 'fallback-confirmed'
    $fallbackOut=Join-Path $unprovedDir 'stdout.log'
    $fallbackErr=Join-Path $unprovedDir 'stderr.log'
    $fallbackPayloadPath=Join-Path $unprovedDir 'launch.json'
    [IO.File]::WriteAllText((Join-Path $unprovedDir 'job-name'), 'Local\ShipGlows-00000000000000000000000000000000')
    $pythonExe=& $module { Get-SgCommandPath @('python.exe') }
    $selfSnap=& $module { param($Id) Get-SgProcessSnapshot $Id } $PID
    ([pscustomobject]@{
        Config=$config; ProjectPath=$surface; InstanceId=[guid]::NewGuid().ToString('N')
        Executable=$pythonExe; Arguments=@('-m','http.server',[string]$fallbackPort,'--bind','127.0.0.1')
        Readiness=[pscustomobject]@{url="http://127.0.0.1:$fallbackPort/";statusCode=200;timeoutSeconds=15}
        Owner=[pscustomobject]@{pid=$PID;startTimeUtc=$selfSnap.StartTimeUtc;executablePath=$selfSnap.ExecutablePath;commandSignature=''}
    } | ConvertTo-Json -Depth 12) | Set-Content -LiteralPath $fallbackPayloadPath -Encoding utf8
    Set-Content -LiteralPath (Join-Path $unprovedDir 'ShipGlows.DevServer.psm1') -Encoding utf8 -Value @"
`$ErrorActionPreference='Stop'
`$deadline=[DateTime]::UtcNow.AddSeconds(60)
while (`$true) {
    if ([DateTime]::UtcNow -ge `$deadline) { throw 'Unproved-Job fixture timed out waiting for child HTTP listener.' }
    `$probe=`$null
    try {
        `$probe=[Net.Sockets.TcpClient]::new('127.0.0.1', $fallbackPort)
        if (`$probe.Connected) { break }
    } catch { } finally { if (`$probe) { `$probe.Dispose() } }
    Start-Sleep -Milliseconds 150
}
[IO.File]::WriteAllText($(ConvertTo-TestLiteral $fallbackConfirmed), '1')
throw 'Simulated fallback module import failure.'
"@
    $fallbackProc=Start-Process -FilePath $env:SHIPGLOWS_MANAGED_PWSH -ArgumentList @('-NoProfile','-NonInteractive','-File',$unprovedSupervisor,'-PayloadPath',$fallbackPayloadPath) -WorkingDirectory $surface -WindowStyle Hidden -PassThru -RedirectStandardOutput $fallbackOut -RedirectStandardError $fallbackErr
    $strayProcesses.Add($fallbackProc)
    try {
        Wait-Condition { $fallbackProc.HasExited } 60 'Unproved-Job supervisor did not exit after Import-Module failure.'
        if (-not (Test-Path -LiteralPath $fallbackConfirmed -PathType Leaf)) { throw 'Unproved-Job fixture did not confirm child listener before Import-Module failure.' }
        if ($fallbackProc.ExitCode -ne 1) { throw "Unproved-Job supervisor exited with $($fallbackProc.ExitCode) instead of 1." }
        Wait-Condition { Test-SgPortAvailable $fallbackPort } 15 'Unproved-Job fallback left child HTTP listener occupying its port.'
        $fallbackErrText=[IO.File]::ReadAllText($fallbackErr)
        if ($fallbackErrText -notmatch 'Simulated fallback module import failure\.' -or $fallbackErrText -notmatch 'The backend Job is not proved for this supervisor; stopping its child process tree only\.') {
            throw "Unproved-Job stderr.log missed the expected refusal or error message: $fallbackErrText"
        }
    } finally {
        if (-not $fallbackProc.HasExited) { $fallbackProc.Kill($true) }
    }

    # 6. Child exits before Import-Module completes while Start-SgProjectSingle holds the mutex: fast fail, no hang.
    $earlyDir=Join-Path $fixture 'early-exit'
    New-Item -ItemType Directory -Path $earlyDir -Force | Out-Null
    $earlySupervisor=Join-Path $earlyDir 'ShipGlows.BackendSupervisor.ps1'
    Copy-Item -LiteralPath $sourceSupervisor -Destination $earlySupervisor -Force
    $childExitingFile=Join-Path $earlyDir 'child-exiting.txt'
    Set-Content -LiteralPath (Join-Path $surface 'backend-early-exit.py') -Encoding utf8 -Value @'
import os, sys
with open(sys.argv[1], 'w', encoding='utf-8') as f:
    f.write(str(os.getpid()))
sys.exit(1)
'@
    $earlyPreamble=@"
`$ErrorActionPreference='Stop'
`$deadline=[DateTime]::UtcNow.AddSeconds(60)
while (`$true) {
    if ([DateTime]::UtcNow -ge `$deadline) { throw 'Early-exit fixture timed out waiting for child process exit.' }
    if (Test-Path -LiteralPath $(ConvertTo-TestLiteral $childExitingFile) -PathType Leaf) {
        `$childPidText=([IO.File]::ReadAllText($(ConvertTo-TestLiteral $childExitingFile))).Trim()
        if (`$childPidText -match '^\d+$' -and -not (Get-Process -Id ([int]`$childPidText) -ErrorAction SilentlyContinue)) { break }
    }
    Start-Sleep -Milliseconds 100
}
"@
    New-StagedDevServerModule $earlyDir $earlyPreamble
    $local.command.arguments=@('backend-early-exit.py',$childExitingFile); $local.dependencies=@('package.json','backend-early-exit.py'); $local.readiness.timeoutSeconds=60
    Write-Manifest $local
    $earlyHook=@{ LaunchDir=''; WrapperPid=0 }
    Invoke-WithSupervisorOverride $earlySupervisor $earlyHook {
        Assert-Throws { Start-SgProject $config $surface } 'Backend exited before readiness'
        Wait-Condition { -not (Get-Process -Id $earlyHook.WrapperPid -ErrorAction SilentlyContinue) } 15 'Early-exit supervisor wrapper remained alive.'
        $earlyStderr=[IO.File]::ReadAllText((Join-Path $earlyHook.LaunchDir 'stderr.log'))
        if ($earlyStderr -notmatch 'the backend process exited before it was recorded') {
            throw "Early-exit stderr.log missed the early-exit cause: $earlyStderr"
        }
    }

    Write-Host 'Backend supervision: per-target liveness, whole-Job stop with an exited intermediate, recorded loss, parallel start & import-failure cleanup: OK'
} catch { $bodyError=$_ } finally {
    foreach ($proc in $strayProcesses) { try { if (-not $proc.HasExited) { $proc.Kill($true) } } catch { }; $proc.Dispose() }
    if (Get-Variable config -ErrorAction SilentlyContinue) { try { [void](Stop-SgProject $config $surface) } catch { Write-Warning $_ } }
    $env:SHIPGLOWS_MANAGED_PWSH=$previousManagedPowerShell
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if ([IO.Path]::GetFullPath($fixture).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $fixture -Leaf) -like 'sg-backend-supervision-*') { try { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction Stop } catch { $cleanupError=$_ } }
}
if ($bodyError) { throw $bodyError }
if ($cleanupError) { throw $cleanupError }
