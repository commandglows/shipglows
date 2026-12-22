$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
# Automatic unique local backend port allocation:
#  1. Two surfaces with {BACKEND_PORT} receive distinct ports and keep them across stop/start.
#  2. A surface with {BACKEND_PORT} + {BACKEND_PORT_2} skips an occupied port, allocates a contiguous pair,
#     and passes SHIPGLOWS_BACKEND_PORT, SHIPGLOWS_BACKEND_PORT_2 and SHIPGLOWS_BACKEND_ORIGIN to the backend.
#  3. A companion surface with .shipglows.startup.json + remote {BACKEND_PORT} auto-starts its dependency,
#     resolves its live port, passes readiness, and receives SHIPGLOWS_BACKEND_* in its launch environment
#     (and fails closed without a startup dependency).
#  4. Frontend Reserve-SgProjectPort avoids another project's recorded local backend port and extraPorts.
#  5. Invalid {BACKEND_PORT} / {BACKEND_PORT_2} manifests fail closed.
#  6. Two concurrent registered {BACKEND_PORT} launches receive distinct non-colliding backend ports.
$previousManagedPowerShell=$env:SHIPGLOWS_MANAGED_PWSH
$env:SHIPGLOWS_MANAGED_PWSH=(Get-Process -Id $PID).Path
$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.DevServer.psm1'))
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('sg-backend-ports-'+[guid]::NewGuid().ToString('N'))
$runtime=Join-Path $fixture 'runtime'
$surfaceA=Join-Path $fixture 'surface-a'
$surfaceB=Join-Path $fixture 'surface-b'
$surfaceC=Join-Path $fixture 'surface-c'
$surfaceD=Join-Path $fixture 'surface-d'
$companion=Join-Path $fixture 'companion'
$orphan=Join-Path $fixture 'orphan-remote'
$blocker=$null
$bodyError=$null; $cleanupError=$null

function Assert-Throws([scriptblock]$Action,[string]$Pattern) {
    try { & $Action; throw "Expected rejection matching '$Pattern' was not raised." } catch { if ($_.Exception.Message -notmatch $Pattern) { throw } }
}
function Write-JsonFile([string]$Path,$Value) {
    $Value | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $Path -Encoding utf8
}
function Write-Backend([string]$Surface,$Manifest) {
    Write-JsonFile (Join-Path $Surface '.shipglows.backend.json') $Manifest
}
function Get-FreeRangeBase([int]$Count) {
    for ($base=34500; $base -lt 34900; $base++) {
        $ok=$true
        for ($i=0; $i -lt $Count; $i++) {
            $listener=$null
            try {
                $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, ($base + $i))
                $listener.Start()
                $listener.Stop()
            } catch { $ok=$false; break }
        }
        if ($ok) { return $base }
    }
    throw 'Could not find a contiguous free backend test port range.'
}

try {
    foreach ($dir in @($runtime,(Join-Path $runtime 'logs'),$surfaceA,$surfaceB,$surfaceC,$surfaceD,$companion,$orphan)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $backendServerScript=@'
import http.server, json, os, sys
port = int(sys.argv[1])
port2 = sys.argv[2] if len(sys.argv) > 2 else ''
env_dump = sys.argv[3] if len(sys.argv) > 3 else ''
if env_dump:
    with open(env_dump, 'w', encoding='utf-8') as f:
        json.dump({
            'SHIPGLOWS_BACKEND_PORT': os.environ.get('SHIPGLOWS_BACKEND_PORT'),
            'SHIPGLOWS_BACKEND_PORT_2': os.environ.get('SHIPGLOWS_BACKEND_PORT_2'),
            'SHIPGLOWS_BACKEND_ORIGIN': os.environ.get('SHIPGLOWS_BACKEND_ORIGIN'),
            'PORT_ARG': str(port),
            'PORT2_ARG': port2,
        }, f)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '2')
        self.end_headers()
        self.wfile.write(b'ok')
    def log_message(self, *a): pass
http.server.HTTPServer(('127.0.0.1', port), H).serve_forever()
'@
    $appServerScript=@'
import http.server, json, os, sys
port = int(sys.argv[1])
dump_path = sys.argv[2]
with open(dump_path, 'w', encoding='utf-8') as f:
    json.dump({
        'SHIPGLOWS_BACKEND_PORT': os.environ.get('SHIPGLOWS_BACKEND_PORT'),
        'SHIPGLOWS_BACKEND_PORT_2': os.environ.get('SHIPGLOWS_BACKEND_PORT_2'),
        'SHIPGLOWS_BACKEND_ORIGIN': os.environ.get('SHIPGLOWS_BACKEND_ORIGIN'),
    }, f)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '2')
        self.end_headers()
        self.wfile.write(b'ok')
    def log_message(self, *a): pass
http.server.HTTPServer(('127.0.0.1', port), H).serve_forever()
'@
    foreach ($s in @($surfaceA,$surfaceB,$surfaceC,$surfaceD,$companion,$orphan)) {
        Set-Content -LiteralPath (Join-Path $s 'package.json') -Value '{"devDependencies":{"vite":"latest"},"scripts":{"dev":"vite"}}' -Encoding utf8
        Set-Content -LiteralPath (Join-Path $s 'backend.py') -Value $backendServerScript -Encoding utf8
        Set-Content -LiteralPath (Join-Path $s 'app.py') -Value $appServerScript -Encoding utf8
    }

    Import-Module $modulePath -Force -DisableNameChecking
    $module=Get-Module ShipGlows.DevServer
    $backendBase=Get-FreeRangeBase 30
    $appPortStart=$backendBase + 100
    $appPortEnd=$backendBase + 199
    $config=[pscustomobject]@{
        Workspace=$fixture
        RuntimeDirectory=$runtime
        RegistryPath=(Join-Path $runtime 'registry.json')
        LockPath=(Join-Path $runtime 'registry.lock')
        LogDirectory=(Join-Path $runtime 'logs')
        PortStart=$appPortStart
        PortEnd=$appPortEnd
        BackendPortStart=$backendBase
        BackendPortEnd=($backendBase + 29)
    }
    & $module {
        function script:Invoke-SgDependencySetup { }
        function script:Get-SgLaunchSpec {
            param($ProjectPath,$Kind,$Port)
            $dump=Join-Path $ProjectPath 'app-env.json'
            [pscustomobject]@{FilePath=(Get-SgCommandPath @('python.exe'));Arguments=@('app.py',[string]$Port,$dump);Signature='app.py';Interactive=$false}
        }
    }

    # 5. Invalid placeholder manifests fail closed.
    $badUrl=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py','{BACKEND_PORT}');authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url='https://example.invalid:{BACKEND_PORT}/health';statusCode=200;timeoutSeconds=15}}
    Write-Backend $surfaceA $badUrl
    Assert-Throws { & $module { param($P) Read-SgBackendManifest $P } $surfaceA } 'loopback HTTP URL'
    $badPort2Url=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py','{BACKEND_PORT}');authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url='http://127.0.0.1:{BACKEND_PORT_2}/health';statusCode=200;timeoutSeconds=15}}
    Write-Backend $surfaceA $badPort2Url
    Assert-Throws { & $module { param($P) Read-SgBackendManifest $P } $surfaceA } 'not \{BACKEND_PORT_2\}'
    $badStaticArg=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py','{BACKEND_PORT}');authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url="http://127.0.0.1:$backendBase/health";statusCode=200;timeoutSeconds=15}}
    Write-Backend $surfaceA $badStaticArg
    Assert-Throws { & $module { param($P) Read-SgBackendManifest $P } $surfaceA } 'require a local backend with \{BACKEND_PORT\}'
    $badRemoteArg=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='remote';reason=$null;command=$null;dependencies=@();readiness=@{url='http://127.0.0.1:{BACKEND_PORT}/health';statusCode=200;timeoutSeconds=5}}
    Write-Backend $orphan $badRemoteArg
    Assert-Throws { Start-SgProject $config $orphan } 'no running startup dependency'

    # 1. Two surfaces with {BACKEND_PORT} get distinct ports and keep them across stop/start.
    $singleManifest=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py','{BACKEND_PORT}','','backend-env.json');authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url='http://127.0.0.1:{BACKEND_PORT}/health';statusCode=200;timeoutSeconds=15}}
    Write-Backend $surfaceA $singleManifest
    Write-Backend $surfaceB $singleManifest
    $runA=Start-SgProject $config $surfaceA
    $runB=Start-SgProject $config $surfaceB
    if ($runA.status -ne 'running' -or $runB.status -ne 'running') { throw 'Dynamic single-port surfaces did not reach running.' }
    $portA=[int]$runA.backend.port
    $portB=[int]$runB.backend.port
    if ($portA -le 0 -or $portB -le 0 -or $portA -eq $portB) { throw "Expected distinct backend ports, got A=$portA B=$portB." }
    [void](Stop-SgProject $config $surfaceA)
    $runA2=Start-SgProject $config $surfaceA
    if ([int]$runA2.backend.port -ne $portA) { throw "Surface A did not persist its backend port across stop/start (was $portA, got $($runA2.backend.port))." }

    # 2. Occupy the next candidate port and verify a 2-port surface allocates a contiguous free pair
    #    and propagates SHIPGLOWS_BACKEND_PORT, SHIPGLOWS_BACKEND_PORT_2 and SHIPGLOWS_BACKEND_ORIGIN.
    $occupiedPort=$backendBase + 2
    if ($occupiedPort -in @($portA,$portB)) { $occupiedPort=$backendBase + 3 }
    $blocker=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $occupiedPort)
    $blocker.Start()
    $pairManifest=[ordered]@{schemaVersion='shipglows.backend.v1';provider='custom';mode='local';reason=$null;command=@{executable='python.exe';arguments=@('backend.py','{BACKEND_PORT}','{BACKEND_PORT_2}','backend-env.json');authorized=$true};dependencies=@('package.json','backend.py');readiness=@{url='http://127.0.0.1:{BACKEND_PORT}/health';statusCode=200;timeoutSeconds=15}}
    Write-Backend $surfaceC $pairManifest
    $runC=Start-SgProject $config $surfaceC
    if ($runC.status -ne 'running') { throw 'Two-port surface did not reach running.' }
    $portC=[int]$runC.backend.port
    $extraC=@($runC.backend.extraPorts | ForEach-Object { [int]$_ })
    if ($extraC.Count -ne 1 -or $extraC[0] -ne ($portC + 1)) { throw "Expected contiguous pair ($portC, $($portC + 1)), got extraPorts=$($extraC -join ',')." }
    if ($occupiedPort -in @($portC,$extraC[0]) -or $portA -in @($portC,$extraC[0]) -or $portB -in @($portC,$extraC[0])) { throw "Allocated pair ($portC, $($extraC[0])) collided with occupied/reserved port." }
    $backendEnv=Get-Content -LiteralPath (Join-Path $surfaceC 'backend-env.json') -Raw | ConvertFrom-Json
    if ($backendEnv.SHIPGLOWS_BACKEND_PORT -cne [string]$portC -or $backendEnv.SHIPGLOWS_BACKEND_PORT_2 -cne [string]$extraC[0] -or $backendEnv.SHIPGLOWS_BACKEND_ORIGIN -cne "http://127.0.0.1:$portC") {
        throw "Backend env propagation mismatch: $($backendEnv | ConvertTo-Json -Compress)"
    }
    $appEnvC=Get-Content -LiteralPath (Join-Path $surfaceC 'app-env.json') -Raw | ConvertFrom-Json
    if ($appEnvC.SHIPGLOWS_BACKEND_PORT -cne [string]$portC -or $appEnvC.SHIPGLOWS_BACKEND_PORT_2 -cne [string]$extraC[0] -or $appEnvC.SHIPGLOWS_BACKEND_ORIGIN -cne "http://127.0.0.1:$portC") {
        throw "App env propagation mismatch for local backend: $($appEnvC | ConvertTo-Json -Compress)"
    }
    $blocker.Stop(); $blocker=$null

    # 3. Companion surface with .shipglows.startup.json + remote {BACKEND_PORT} resolves dependency's live port.
    Write-JsonFile (Join-Path $companion '.shipglows.startup.json') ([ordered]@{schemaVersion='shipglows.startup.v1';dependencies=@('surface-c')})
    Write-Backend $companion $badRemoteArg
    [void](Stop-SgProject $config $surfaceC)
    $runComp=Start-SgProject $config $companion
    if ($runComp.status -ne 'running' -or [int]$runComp.backend.port -ne $portC -or $runComp.backend.origin -cne "http://127.0.0.1:$portC") {
        throw "Companion did not resolve dependency backend port $portC (got $($runComp.backend | ConvertTo-Json -Compress))."
    }
    $appEnvComp=Get-Content -LiteralPath (Join-Path $companion 'app-env.json') -Raw | ConvertFrom-Json
    if ($appEnvComp.SHIPGLOWS_BACKEND_PORT -cne [string]$portC -or $appEnvComp.SHIPGLOWS_BACKEND_ORIGIN -cne "http://127.0.0.1:$portC") {
        throw "Companion app env propagation mismatch: $($appEnvComp | ConvertTo-Json -Compress)"
    }

    # 4. Frontend Reserve-SgProjectPort avoids another project's recorded local backend port and extraPorts.
    $overlapConfig=[pscustomobject]@{
        Workspace=$fixture; RuntimeDirectory=$runtime; RegistryPath=$config.RegistryPath; LockPath=$config.LockPath; LogDirectory=$config.LogDirectory
        PortStart=$portC; PortEnd=($portC + 5); BackendPortStart=$backendBase; BackendPortEnd=($backendBase + 29)
    }
    [void](Register-SgProject $overlapConfig $surfaceD)
    $reservedFront=Reserve-SgProjectPort $overlapConfig $surfaceD 0 $false
    if ($reservedFront.Port -in @($portC,$extraC[0])) { throw "Frontend reservation collided with surface-c backend port ($($reservedFront.Port))." }
    Release-SgProjectPort $overlapConfig $surfaceD $reservedFront.Token 'cleanup'

    # 6. Concurrent registered {BACKEND_PORT} launches receive distinct backend ports.
    $concA=Join-Path $fixture 'conc-a'
    $concB=Join-Path $fixture 'conc-b'
    $concRuntime=Join-Path $fixture 'conc-runtime'
    foreach ($d in @($concA,$concB,$concRuntime,(Join-Path $concRuntime 'logs'))) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
    $concConfig=[pscustomobject]@{
        Workspace=$fixture; RuntimeDirectory=$concRuntime; RegistryPath=(Join-Path $concRuntime 'registry.json'); LockPath=(Join-Path $concRuntime 'registry.lock'); LogDirectory=(Join-Path $concRuntime 'logs')
        PortStart=($backendBase + 200); PortEnd=($backendBase + 299); BackendPortStart=($backendBase + 15); BackendPortEnd=($backendBase + 29)
    }
    [pscustomobject]@{schemaVersion=1;projects=@(
        [pscustomobject]@{name='conc-a';path=$concA;launchPath=$concA;kind='vite';port=0;status='stopped';pid=0},
        [pscustomobject]@{name='conc-b';path=$concB;launchPath=$concB;kind='vite';port=0;status='stopped';pid=0}
    )} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $concConfig.RegistryPath -Encoding utf8
    $concJson=$concConfig | ConvertTo-Json -Compress
    $jobScript={
        param($Module,$ConfigJson,$Path)
        Import-Module $Module -Force -DisableNameChecking
        $c=$ConfigJson | ConvertFrom-Json
        (& (Get-Module ShipGlows.DevServer) { param($Cfg,$P) Reserve-SgLocalBackendPorts $Cfg $P $null 2 ([guid]::NewGuid().ToString('N')) 'custom' 'fp' } $c $Path).Port
    }
    $jobs=@(Start-Job $jobScript -ArgumentList $modulePath,$concJson,$concA; Start-Job $jobScript -ArgumentList $modulePath,$concJson,$concB)
    $concPorts=@($jobs | Wait-Job | Receive-Job); $jobs | Remove-Job -Force
    if ($concPorts.Count -ne 2 -or [Math]::Abs([int]$concPorts[0] - [int]$concPorts[1]) -lt 2) {
        throw "Concurrent backend port reservations collided or overlapped: $($concPorts -join ', ')."
    }

    Write-Host 'Backend dynamic port allocation, persistence, pair reservation, startup resolution and env propagation: OK'
} catch { $bodyError=$_ } finally {
    if ($blocker) { try { $blocker.Stop() } catch { } }
    if (Get-Variable config -ErrorAction SilentlyContinue) {
        foreach ($s in @($companion,$surfaceC,$surfaceB,$surfaceA,$surfaceD,$orphan)) {
            try { [void](Stop-SgProject $config $s) } catch { }
        }
    }
    $env:SHIPGLOWS_MANAGED_PWSH=$previousManagedPowerShell
    Get-Job -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if ([IO.Path]::GetFullPath($fixture).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $fixture -Leaf) -like 'sg-backend-ports-*') {
        try { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction Stop } catch { $cleanupError=$_ }
    }
}
if ($bodyError) { throw $bodyError }
if ($cleanupError) { throw $cleanupError }
