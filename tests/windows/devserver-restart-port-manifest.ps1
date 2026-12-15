$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Targeted regressions: (1) a restarted surface waits (bounded) for its own port to be released,
# (2) the browser-extension manifest is read with write sharing and retried while a bundler writes it.
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$modulePath = Join-Path $root 'cli\windows\ShipGlows.DevServer.psm1'
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-restart-port-manifest-{0}" -f [guid]::NewGuid().ToString('N'))
$listeners = New-Object System.Collections.Generic.List[object]
function New-FreePort {
    $probe = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0); $probe.Start()
    $port = ([Net.IPEndPoint]$probe.LocalEndpoint).Port; $probe.Stop(); return $port
}
try {
    New-Item -ItemType Directory -Path $fixture -Force | Out-Null
    Import-Module $modulePath -Force -DisableNameChecking
    $module = Get-Module ShipGlows.DevServer

    # --- 1. Port release wait ---
    # A listener released ~1.5 s after the wait begins: the wait must return true, after the release and not before.
    # The holder releases on request, never on its own clock: on a loaded host a fixed hold elapsed
    # before the parent's first probe, so the held port was already free when checked.
    $port = New-FreePort
    $ready = Join-Path $fixture 'holder.ready'; $release = Join-Path $fixture 'holder.release'
    $holder = Start-Job { param($p,$r,$q) $l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$p); $l.Start(); Set-Content -LiteralPath $r -Value 'ready'; $deadline=[DateTime]::UtcNow.AddSeconds(300); while (-not (Test-Path -LiteralPath $q) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 50 }; Start-Sleep -Milliseconds 1500; $l.Stop() } -ArgumentList $port,$ready,$release
    $sw = [Diagnostics.Stopwatch]::StartNew()
    while (-not (Test-Path -LiteralPath $ready)) { if ($holder.State -in @('Failed','Completed','Stopped') -or $sw.Elapsed.TotalSeconds -gt 240) { throw "Holder job never took the port: $(Receive-Job $holder -ErrorAction SilentlyContinue 2>&1)" }; Start-Sleep -Milliseconds 50 }
    if (& $module { param($p) Test-SgPortAllocatable $p } $port) { throw 'The held port was reported allocatable.' }
    # Hang guard for the loaded-host case; the property is true after a release that cannot precede the request by design.
    & $module { $script:SgPortReleaseTimeoutMs = 120000 }
    Set-Content -LiteralPath $release -Value 'release'
    $sw.Restart()
    $released = & $module { param($p) Wait-SgPortReleased $p } $port
    if (-not $released) { throw 'Wait-SgPortReleased did not observe the release of a port freed after ~1.5 s.' }
    if ($sw.ElapsedMilliseconds -lt 1200) { throw "Wait-SgPortReleased returned before the port was released ($($sw.ElapsedMilliseconds) ms)." }
    $holder | Wait-Job | Remove-Job -Force

    # A port that stays held is never reported free: bounded wait, then false, and the reservation keeps its error with the holder.
    $port = New-FreePort
    $held = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port); $held.Start(); $listeners.Add($held)
    & $module { $script:SgPortReleaseTimeoutMs = 700 }
    # One availability probe (excluded ranges, Get-NetTCPConnection, loopback connect, bind)
    # has taken seconds on a loaded host, so wall time alone cannot prove the bound. Record
    # each probe instead: none may start once the deadline has passed and the wait must
    # return as soon as the first probe ending past the deadline still finds the port held.
    $probeTrace = & $module {
        param($p)
        $realProbe = ${function:Test-SgPortAllocatable}
        $probes = New-Object System.Collections.Generic.List[object]
        $clock = [Diagnostics.Stopwatch]::StartNew()
        Set-Item -Path Function:\script:Test-SgPortAllocatable -Value { param([int]$Port) $start = $clock.Elapsed.TotalMilliseconds; $result = & $realProbe $Port; $probes.Add([pscustomobject]@{ Start = $start; End = $clock.Elapsed.TotalMilliseconds; Result = [bool]$result }); return $result }.GetNewClosure()
        try { $released = Wait-SgPortReleased $p }
        finally { Set-Item -Path Function:\script:Test-SgPortAllocatable -Value $realProbe }
        [pscustomobject]@{ Released = $released; Returned = $clock.Elapsed.TotalMilliseconds; Probes = $probes.ToArray(); TimeoutMs = $script:SgPortReleaseTimeoutMs; IntervalMs = $script:SgPortReleaseIntervalMs }
    } $port
    $traceText = @($probeTrace.Probes | ForEach-Object { '{0:N0}-{1:N0}' -f $_.Start, $_.End }) -join ','
    if ($probeTrace.Released -or @($probeTrace.Probes | Where-Object Result).Count) { throw 'A port still held by a listener was reported released.' }
    if ($probeTrace.Returned -lt $probeTrace.TimeoutMs - 100) { throw "The port wait gave up before its timeout ($([int]$probeTrace.Returned) ms; probes $traceText)." }
    # The recorder clock starts just before the wait's own deadline clock: allow that skew.
    $pastDeadline = $probeTrace.TimeoutMs + 50
    $lastProbe = @($probeTrace.Probes)[-1]
    if ($lastProbe.End -lt $probeTrace.TimeoutMs) { throw "The port wait returned before a probe observed its timeout (probes $traceText ms)." }
    if (@($probeTrace.Probes | Where-Object { $_.End -ge $pastDeadline }).Count -gt 1) { throw "The port wait kept probing after a probe observed its timeout (probes $traceText ms)." }
    if (@($probeTrace.Probes | Where-Object { $_.Start -ge $pastDeadline }).Count -gt 1) { throw "The port wait started more than one probe after its timeout (probes $traceText ms)." }
    if ($probeTrace.Returned - $lastProbe.End -gt 1000) { throw "The port wait did not return after its last probe ($([int]$probeTrace.Returned) ms; probes $traceText)." }

    $runtime = Join-Path $fixture 'runtime'; $one = Join-Path $fixture 'one'
    New-Item -ItemType Directory -Path $runtime,$one -Force | Out-Null
    $config = [pscustomobject]@{ RuntimeDirectory=$runtime; RegistryPath=(Join-Path $runtime 'registry.json'); LockPath=(Join-Path $runtime 'registry.lock'); PortStart=32170; PortEnd=32179 }
    [pscustomobject]@{schemaVersion=1;projects=@([pscustomobject]@{name='one';path=$one;launchPath=$one;kind='vite';port=0;status='stopped';pid=0})} | ConvertTo-Json -Depth 10 | Set-Content $config.RegistryPath -Encoding UTF8
    $message = ''
    try { Reserve-SgProjectPort $config $one $port $true | Out-Null } catch { $message = $_.Exception.Message }
    if ($message -notlike "Configured port $port is unavailable*in use by a listening process*held by*pid*started*command:*") { throw "Held configured port error lost its holder: $message" }
    $held.Stop(); $listeners.Clear()
    & $module { $script:SgPortReleaseTimeoutMs = 10000 }

    # --- 2. Manifest read ---
    # Delayed writers run on in-process threads: a Start-Job is a fresh PowerShell process whose
    # start alone exceeded the 2.5 s read window on a loaded host, so the file was never completed in time.
    if (-not ('SgDelayedFileAction' -as [type])) {
        Add-Type -TypeDefinition @'
using System; using System.IO; using System.Threading.Tasks;
public static class SgDelayedFileAction {
    public static Task WriteLater(string path, string text, int delayMs) { return Task.Run(async () => { await Task.Delay(delayMs); File.WriteAllText(path, text); }); }
    public static Task DisposeLater(IDisposable handle, int delayMs) { return Task.Run(async () => { await Task.Delay(delayMs); handle.Dispose(); }); }
}
'@
    }
    & $module { $script:SgManifestReadTimeoutMs = 2500 }
    $manifestPath = Join-Path $fixture 'manifest.json'
    $valid = '{"manifest_version":3,"name":"ext","version":"1.0.0"}'
    Set-Content -LiteralPath $manifestPath -Value $valid -Encoding UTF8 -NoNewline

    # Writer holding the file open for reading+writing (FileShare.ReadWrite): readable at once.
    $writer = [IO.File]::Open($manifestPath, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::ReadWrite)
    try {
        $manifest = & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath
        if ($manifest.name -ne 'ext') { throw 'A manifest opened by a writer with sharing was not read.' }
    } finally { $writer.Dispose() }

    # Exclusive lock released after ~800 ms: the read retries and succeeds.
    $lock = [IO.File]::Open($manifestPath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    $locker = [SgDelayedFileAction]::DisposeLater($lock, 800)
    $manifest = & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath
    [void]$locker.Wait(60000)
    if ($manifest.version -ne '1.0.0') { throw 'A locked manifest was not retried until released.' }

    # Empty then truncated JSON completed ~700 ms later: the read retries and succeeds.
    Set-Content -LiteralPath $manifestPath -Value '{"manifest_version":3,"na' -Encoding UTF8 -NoNewline
    $completer = [SgDelayedFileAction]::WriteLater($manifestPath, $valid, 700)
    $manifest = & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath
    [void]$completer.Wait(60000)
    if ($manifest.name -ne 'ext') { throw 'A truncated manifest was not retried until complete.' }
    Set-Content -LiteralPath $manifestPath -Value '' -Encoding UTF8 -NoNewline
    $completer = [SgDelayedFileAction]::WriteLater($manifestPath, $valid, 700)
    $manifest = & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath
    [void]$completer.Wait(60000)
    if ($manifest.name -ne 'ext') { throw 'An empty manifest was not retried until written.' }

    # Still invalid after the delay: reported as invalid; existing checks keep working.
    & $module { $script:SgManifestReadTimeoutMs = 400 }
    Set-Content -LiteralPath $manifestPath -Value '{"manifest_version":3,"na' -Encoding UTF8 -NoNewline
    $invalid = ''
    try { & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath | Out-Null } catch { $invalid = $_.Exception.Message }
    if ($invalid -notlike "Invalid browser extension manifest*") { throw "A permanently truncated manifest was not reported invalid: $invalid" }
    Set-Content -LiteralPath $manifestPath -Value '{"manifest_version":3,"name":"","version":"1"}' -Encoding UTF8 -NoNewline
    $nameless = ''
    try { & $module { param($f) Read-SgBrowserExtensionManifest $f } $manifestPath | Out-Null } catch { $nameless = $_.Exception.Message }
    if ($nameless -notlike '*name, version, and manifest_version*') { throw 'The name/version/manifest_version check was lost.' }

    Write-Host 'Windows DevServer restart port wait and manifest read: OK'
} finally {
    foreach ($l in $listeners) { try { $l.Stop() } catch { } }
    Get-Job -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction SilentlyContinue
}
