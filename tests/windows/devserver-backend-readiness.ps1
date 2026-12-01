$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
# A remote backend that answers slowly, or only after a short network blip, must not make a
# successful application start stop itself ("Backend lost readiness during application startup").
$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.DevServer.psm1'))
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('sg-readiness-'+[guid]::NewGuid().ToString('N'))
$server=$null
function Get-FreeTestPort {
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start(); $port=$listener.LocalEndpoint.Port; $listener.Stop(); return $port
}
function Start-TestServer([int]$Port,[double]$StartDelaySeconds,[double]$ResponseDelaySeconds) {
    $script=@"
import http.server, time, sys
time.sleep($StartDelaySeconds)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep($ResponseDelaySeconds)
        self.send_response(200); self.send_header('Content-Length','0'); self.end_headers()
    def log_message(self,*a): pass
http.server.HTTPServer(('127.0.0.1',$Port),H).serve_forever()
"@
    $path=Join-Path $fixture ("server-$Port.py")
    Set-Content -LiteralPath $path -Value $script -Encoding utf8
    return Start-Process -FilePath (Get-Command python.exe).Source -ArgumentList @('-I',"`"$path`"") -WindowStyle Hidden -PassThru
}
try {
    New-Item -ItemType Directory -Path $fixture -Force | Out-Null
    Import-Module $modulePath -Force -DisableNameChecking
    $module=Get-Module ShipGlows.DevServer

    # Slow answer: 4 s exceeds the 3 s probe used while polling, but fits the post-start confirmation.
    $port=Get-FreeTestPort
    $server=Start-TestServer $port 0 4
    $readiness=[pscustomobject]@{url="http://127.0.0.1:$port/";statusCode=200;timeoutSeconds=15}
    Start-Sleep -Seconds 2
    if (& $module {param($R) Test-SgBackendReady $R} $readiness) { throw 'Fixture invalid: a 4 s answer passed the 3 s probe.' }
    if (-not (& $module {param($R) Wait-SgBackendReady $R} $readiness)) { throw 'A slow but healthy backend was reported as lost.' }
    Stop-Process -Id $server.Id -Force; $server=$null

    # Short blip: the backend is unreachable for 3 s, then answers.
    $port=Get-FreeTestPort
    $server=Start-TestServer $port 3 0
    $readiness=[pscustomobject]@{url="http://127.0.0.1:$port/";statusCode=200;timeoutSeconds=15}
    if (& $module {param($R) Test-SgBackendReady $R} $readiness) { throw 'Fixture invalid: backend answered before its blip ended.' }
    if (-not (& $module {param($R) Wait-SgBackendReady $R} $readiness)) { throw 'A backend back after a short blip was reported as lost.' }
    Stop-Process -Id $server.Id -Force; $server=$null

    # A backend that stays down is still reported lost, within its declared timeout.
    $port=Get-FreeTestPort
    $readiness=[pscustomobject]@{url="http://127.0.0.1:$port/";statusCode=200;timeoutSeconds=4}
    $clock=[Diagnostics.Stopwatch]::StartNew()
    if (& $module {param($R) Wait-SgBackendReady $R} $readiness) { throw 'An unreachable backend was reported ready.' }
    if ($clock.Elapsed.TotalSeconds -gt 10) { throw "Lost-backend detection exceeded its timeout ($([int]$clock.Elapsed.TotalSeconds)s)." }

    # The post-start check uses the tolerant confirmation, not a single probe.
    $source=Get-Content -Raw ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.Backend.ps1')))
    if ($source -notmatch "-not \(Wait-SgBackendReady \`$plan\.Manifest\.readiness\)\)\) \{ \[void\]\(Stop-SgProject") { throw 'Post-start readiness must use Wait-SgBackendReady.' }
    'devserver-backend-readiness: ok'
} finally {
    if ($server) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction SilentlyContinue
}
