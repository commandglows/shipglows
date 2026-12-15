$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
# A restart replaces a verified local backend whose recipe or dependencies changed; a port held by
# anything else (unknown process, foreign listener, unverified record) is still refused and never killed.
$previousManagedPowerShell=$env:SHIPGLOWS_MANAGED_PWSH
$env:SHIPGLOWS_MANAGED_PWSH=(Get-Process -Id $PID).Path
$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.DevServer.psm1'))
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('sg-backend-recipe-'+[guid]::NewGuid().ToString('N'))
$surface=Join-Path $fixture 'surface'
$runtime=Join-Path $fixture 'runtime'
$strangers=New-Object 'System.Collections.Generic.List[Diagnostics.Process]'
$bodyError=$null; $cleanupError=$null
function Assert-Throws([scriptblock]$Action,[string]$Pattern) {
    try { & $Action; throw 'Expected rejection was not raised.' } catch { if ($_.Exception.Message -notmatch $Pattern) { throw } }
}
function Write-Manifest($Manifest) { $Manifest | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $surface '.shipglows.backend.json') -Encoding utf8 }
function Get-FreeTestPort {
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start(); $port=$listener.LocalEndpoint.Port; $listener.Stop(); return $port
}
function Start-Stranger([string[]]$Arguments,[string]$Name) {
    $process=Start-Process -FilePath (Get-Command python.exe).Source -ArgumentList $Arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $fixture "$Name.out") -RedirectStandardError (Join-Path $fixture "$Name.err")
    $strangers.Add($process); return $process
}
function Wait-Listening([int]$Port) {
    $deadline=[DateTime]::UtcNow.AddSeconds(15)
    while ((Test-SgPortAvailable $Port) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 200 }
    if (Test-SgPortAvailable $Port) { throw "Fixture listener on port $Port did not start." }
}
function Wait-SgTestPortFree([int]$Port) {
    $deadline=[DateTime]::UtcNow.AddSeconds(15)
    while (-not (Test-SgPortAvailable $Port) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 200 }
    if (-not (Test-SgPortAvailable $Port)) { throw "Fixture port $Port was not released." }
}
try {
    New-Item -ItemType Directory -Path $surface,$runtime,(Join-Path $runtime 'logs') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $surface 'package.json') -Value '{"devDependencies":{"vite":"latest"},"scripts":{"dev":"vite"}}'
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
    $local=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('-m','http.server',[string]$backendPort,'--bind','127.0.0.1');authorized=$true};dependencies=@('package.json');readiness=@{url="http://127.0.0.1:$backendPort/";statusCode=200;timeoutSeconds=15}}
    Write-Manifest $local

    # 1. Verified backend + changed dependency: the restart replaces the backend and keeps the session target.
    $running=Start-SgProject $config $surface
    if ($running.status -ne 'running' -or -not $running.backend.process.jobName) { throw 'Local supervised backend did not become ready.' }
    $oldBackend=$running.backend
    Add-Content -LiteralPath (Join-Path $surface 'package.json') -Value ' '
    $plan=& $module {param($Path) Read-SgBackendManifest $Path} $surface
    if ($plan.Fingerprint -eq $oldBackend.fingerprint) { throw 'Dependency mutation did not change the backend fingerprint.' }
    $output=@(Start-SgProject $config $surface -Restart 6>&1)
    $restarted=@($output | Where-Object { $_ -isnot [Management.Automation.InformationRecord] -and $_.PSObject.Properties['status'] })
    $messages=(@($output | Where-Object { $_ -is [Management.Automation.InformationRecord] } | ForEach-Object { [string]$_.MessageData }) -join "`n")
    if ($restarted.Count -ne 1 -or $restarted[0].status -ne 'running') { throw 'Restart with a changed backend recipe did not return one running session.' }
    $restarted=$restarted[0]
    if ($restarted.backend.fingerprint -ne $plan.Fingerprint) { throw 'Restarted backend does not carry the new fingerprint.' }
    if ($restarted.backend.instanceId -eq $oldBackend.instanceId -or $restarted.backend.process.pid -eq $oldBackend.process.pid) { throw 'Restart reused the backend whose recipe changed.' }
    if (& $module {param($Process) Test-SgProcessIdentity $Process} $oldBackend.process) { throw 'Previous backend supervisor survived its replacement.' }
    if (-not (& $module {param($Process,$Port) Test-SgBackendListenerOwned $Process $Port} $restarted.backend.process $backendPort)) { throw 'New backend does not own the backend port.' }
    if ([string]$restarted.target -ne [string]$running.target) { throw 'Restart changed the session target.' }
    if ($messages -notmatch 'backend' -or $messages -notmatch 'recipe') { throw "Restart did not tell the operator the backend was relaunched for a changed recipe: $messages" }
    $stored=@((Read-SgRegistry $config).projects)[0]
    if ($stored.backend.instanceId -ne $restarted.backend.instanceId -or $stored.backend.fingerprint -ne $plan.Fingerprint) { throw 'Registry does not record the relaunched backend.' }
    $reused=Start-SgProject $config $surface
    if ($reused.backend.process.pid -ne $restarted.backend.process.pid) { throw 'Unchanged recipe after relaunch did not reuse the backend.' }

    # 2. Port held by an unknown process with no live recorded backend: refuse, never kill it.
    [void](Stop-SgProject $config $surface)
    if (-not (Test-SgPortAvailable $backendPort)) { throw 'Local backend listener survived explicit stop.' }
    $unknown=Start-Stranger @('-m','http.server',[string]$backendPort,'--bind','127.0.0.1') 'unknown'
    Wait-Listening $backendPort
    Add-Content -LiteralPath (Join-Path $surface 'package.json') -Value ' '
    Assert-Throws { Start-SgProject $config $surface -Restart } 'port is occupied'
    Assert-Throws { Start-SgProject $config $surface } 'port is occupied'
    if ($unknown.HasExited) { throw 'Refused restart killed the unknown port holder.' }

    # 3. A live, identity-verified recorded backend that does not own the listener (another session's or
    #    an unknown listener): refuse and keep both processes alive.
    $plan=& $module {param($Path) Read-SgBackendManifest $Path} $surface
    $decoy=Start-Stranger @('-c','"import time; time.sleep(120)"') 'decoy'
    Start-Sleep -Milliseconds 500
    if ($decoy.HasExited) { throw 'Decoy process fixture exited early.' }
    $snapshot=& $module {param($Id) Get-SgProcessSnapshot $Id} $decoy.Id
    $forged=[pscustomobject]@{mode='local';provider='custom';fingerprint='stale';status='ready';checkedAtUtc=$null;instanceId=[guid]::NewGuid().ToString('N');process=[pscustomobject]@{pid=$decoy.Id;startTimeUtc=$snapshot.StartTimeUtc;executablePath=$snapshot.ExecutablePath;commandSignature='time.sleep';jobName=('Local\ShipGlows-'+[guid]::NewGuid().ToString('N'))}}
    if (-not (& $module {param($Process) Test-SgProcessIdentity $Process} $forged.process)) { throw 'Decoy identity fixture is not verifiable.' }
    Assert-Throws { & $module {param($Config,$Plan,$Existing) Initialize-SgBackend $Config $Plan $Existing} $config $plan $forged } 'port is occupied'
    # A record without its Windows job is never treated as verified either.
    $jobless=$forged | Select-Object *; $jobless.process=$forged.process | Select-Object pid,startTimeUtc,executablePath,commandSignature
    Assert-Throws { & $module {param($Config,$Plan,$Existing) Initialize-SgBackend $Config $Plan $Existing} $config $plan $jobless } 'port is occupied'
    if ($unknown.HasExited -or $decoy.HasExited) { throw 'Refused backend replacement killed an unverified process.' }
    foreach ($process in $strangers) { if (-not $process.HasExited) { $process.Kill($true) } }
    Wait-SgTestPortFree $backendPort

    # 4. A backend whose launcher re-executes itself (runner -> doppler run -> runner): an intermediate process
    #    exits, so the listener no longer descends from the supervisor, yet it still belongs to the recorded
    #    Windows Job. That listener is the surface's own backend and is relaunched on a recipe change.
    Set-Content -LiteralPath (Join-Path $surface 'backend.py') -Value @'
import subprocess, sys, time
if sys.argv[1] == 'middle':
    subprocess.Popen([sys.executable, '-m', 'http.server', sys.argv[2], '--bind', '127.0.0.1'])
    time.sleep(20)
    sys.exit(0)
subprocess.Popen([sys.executable, __file__, 'middle', sys.argv[1]]).wait()
while True:
    time.sleep(1)
'@
    $local.command.arguments=@('backend.py',[string]$backendPort); $local.dependencies=@('package.json','backend.py'); Write-Manifest $local
    $running=Start-SgProject $config $surface
    if ($running.status -ne 'running') { throw 'Re-executing backend fixture did not start.' }
    # The intermediate exits after launch-time ownership was proved through the intact tree.
    $deadline=[DateTime]::UtcNow.AddSeconds(60)
    while ((& $module {param($Process,$Port) Test-SgBackendListenerOwned $Process $Port} $running.backend.process $backendPort) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Seconds 1 }
    if (& $module {param($Process,$Port) Test-SgBackendListenerOwned $Process $Port} $running.backend.process $backendPort) { throw 'Fixture listener still descends from the supervisor; the exited-intermediate case is not reproduced.' }
    if (-not (& $module {param($Readiness) Test-SgBackendReady $Readiness} $local.readiness)) { throw 'Re-executing backend fixture stopped serving after its intermediate exited.' }
    Add-Content -LiteralPath (Join-Path $surface 'backend.py') -Value '# recipe change'
    $relaunched=Start-SgProject $config $surface -Restart
    if ($relaunched.status -ne 'running' -or $relaunched.backend.instanceId -eq $running.backend.instanceId) { throw 'A Job-owned backend with an exited intermediate process was not relaunched.' }
    if (& $module {param($Process) Test-SgProcessIdentity $Process} $running.backend.process) { throw 'Previous Job-owned backend survived its replacement.' }
    Write-Host 'Backend recipe change: verified relaunch on restart, unknown and foreign port holders refused: OK'
} catch { $bodyError=$_ } finally {
    foreach ($process in $strangers) { if (-not $process.HasExited) { $process.Kill($true) }; $process.Dispose() }
    if (Get-Variable config -ErrorAction SilentlyContinue) { try { [void](Stop-SgProject $config $surface) } catch { Write-Warning $_ } }
    $env:SHIPGLOWS_MANAGED_PWSH=$previousManagedPowerShell
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if ([IO.Path]::GetFullPath($fixture).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $fixture -Leaf) -like 'sg-backend-recipe-*') { try { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction Stop } catch { $cleanupError=$_ } }
}
if ($bodyError) { throw $bodyError }
if ($cleanupError) { throw $cleanupError }
