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
function Write-Manifest($Manifest) { $Manifest | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $surface '.shipglows.backend.json') -Encoding utf8 }
function Get-FreeTestPort {
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start(); $port=$listener.LocalEndpoint.Port; $listener.Stop(); return $port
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
    Write-Host 'Backend supervision: per-target liveness, whole-Job stop with an exited intermediate, recorded loss: OK'
} catch { $bodyError=$_ } finally {
    if (Get-Variable config -ErrorAction SilentlyContinue) { try { [void](Stop-SgProject $config $surface) } catch { Write-Warning $_ } }
    $env:SHIPGLOWS_MANAGED_PWSH=$previousManagedPowerShell
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if ([IO.Path]::GetFullPath($fixture).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $fixture -Leaf) -like 'sg-backend-supervision-*') { try { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction Stop } catch { $cleanupError=$_ } }
}
if ($bodyError) { throw $bodyError }
if ($cleanupError) { throw $cleanupError }
