# Backend contract and launch gate. Loaded into the DevServer module.
function Assert-SgBackendFields($Value, [string[]]$Fields) {
    if ($null -eq $Value -or $Value -isnot [pscustomobject] -or
        (@($Value.PSObject.Properties.Name | Sort-Object) -join ',') -cne (@($Fields | Sort-Object) -join ',')) {
        throw 'Backend manifest fields are invalid (unknown and missing fields are forbidden).'
    }
}

function Get-SgBackendDigest([string]$Text) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text)))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Assert-SgBackendJsonKeys($Element) {
    if ($Element.ValueKind -eq [Text.Json.JsonValueKind]::Object) {
        $seen=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        foreach ($property in $Element.EnumerateObject()) {
            if (-not $seen.Add($property.Name)) { throw 'Backend manifest contains duplicate JSON fields.' }
            Assert-SgBackendJsonKeys $property.Value
        }
    } elseif ($Element.ValueKind -eq [Text.Json.JsonValueKind]::Array) {
        foreach ($item in $Element.EnumerateArray()) { Assert-SgBackendJsonKeys $item }
    }
}

function Resolve-SgBackendFile([string]$Root, $Relative) {
    if ($Relative -isnot [string] -or [string]::IsNullOrWhiteSpace($Relative) -or [IO.Path]::IsPathRooted($Relative)) { throw 'Backend inputs must be project-relative files.' }
    $path = [IO.Path]::GetFullPath((Join-Path $Root $Relative))
    $prefix = [IO.Path]::GetFullPath($Root).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    if (-not $path.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'Backend input is absent or outside the project.' }
    Assert-SgFlutterRecipePath $path $Root
    return $path
}

function Read-SgBackendManifest([string]$ProjectPath) {
    $path = Join-Path $ProjectPath '.shipglows.backend.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'Backend declaration required: add .shipglows.backend.json, including an explicit justified mode none for a project without a backend.' }
    Assert-SgFlutterRecipePath $path $ProjectPath
    if ((Get-Item -LiteralPath $path).Length -gt 65536) { throw 'Backend manifest exceeds 64 KiB.' }
    $raw = [IO.File]::ReadAllText($path)
    try { $document=[Text.Json.JsonDocument]::Parse($raw) } catch { throw 'Backend manifest is not valid JSON.' }
    try { Assert-SgBackendJsonKeys $document.RootElement } finally { $document.Dispose() }
    try { $manifest = ConvertFrom-Json -InputObject $raw -ErrorAction Stop } catch { throw 'Backend manifest is not valid JSON.' }
    Assert-SgBackendFields $manifest @('schemaVersion','provider','mode','reason','command','dependencies','readiness')
    if ($manifest.schemaVersion -isnot [string] -or $manifest.mode -isnot [string] -or $manifest.provider -isnot [string] -or $manifest.schemaVersion -cne 'shipglows.backend.v1' -or $manifest.mode -cnotin @('none','local','remote') -or $manifest.provider -cnotin @('none','custom','convex','supabase','firebase','http')) { throw 'Unsupported backend schema, provider or mode.' }
    if ($manifest.dependencies -isnot [array]) { throw 'Backend dependencies must be an array of project-relative input files.' }
    $dynamicPort = $false
    $portCount = 1
    $readinessUrlTemplate = $null
    if ($manifest.mode -eq 'none') {
        if ($manifest.provider -cne 'none' -or $manifest.reason -isnot [string] -or $manifest.reason.Trim().Length -lt 12 -or $null -ne $manifest.command -or $null -ne $manifest.readiness -or $manifest.dependencies.Count -ne 0) { throw 'Backend mode none requires provider none, a meaningful reason, null command/readiness and empty dependencies.' }
    } else {
        if ($manifest.provider -eq 'none' -or $null -ne $manifest.reason) { throw 'Required backends cannot use provider none or an exception reason.' }
        Assert-SgBackendFields $manifest.readiness @('url','statusCode','timeoutSeconds')
        $readinessUrlTemplate = if ($manifest.readiness.url -is [string]) { [string]$manifest.readiness.url } else { '' }
        if ($readinessUrlTemplate.Contains('{BACKEND_PORT_2}')) { throw 'Backend readiness URL supports {BACKEND_PORT}, not {BACKEND_PORT_2}.' }
        $validationUrl = $readinessUrlTemplate
        if ($readinessUrlTemplate.Contains('{BACKEND_PORT}')) {
            if ($readinessUrlTemplate -cnotmatch '^http://(127\.0\.0\.1|localhost|\[::1\]):\{BACKEND_PORT\}(/[^?#\s]*)?$') {
                throw 'Backend readiness URL with {BACKEND_PORT} must be a loopback HTTP URL (e.g. http://127.0.0.1:{BACKEND_PORT}/health).'
            }
            $validationUrl = $readinessUrlTemplate.Replace('{BACKEND_PORT}','3210')
            $dynamicPort = $true
        }
        $uri = $null
        if ($manifest.readiness.url -isnot [string] -or -not [uri]::TryCreate($validationUrl,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -cnotin @('http','https') -or $uri.UserInfo -or $uri.Query -or $uri.Fragment) { throw 'Backend readiness requires a public HTTP(S) URL without credentials, query or fragment.' }
        if ($manifest.readiness.statusCode -isnot [long] -and $manifest.readiness.statusCode -isnot [int]) { throw 'Backend statusCode must be an integer.' }
        if ($manifest.readiness.statusCode -lt 200 -or $manifest.readiness.statusCode -gt 299 -or $manifest.readiness.timeoutSeconds -isnot [long] -and $manifest.readiness.timeoutSeconds -isnot [int] -or $manifest.readiness.timeoutSeconds -lt 1 -or $manifest.readiness.timeoutSeconds -gt 120) { throw 'Backend readiness requires a 2xx status and timeout between 1 and 120 seconds.' }
        if ($manifest.mode -eq 'local' -and -not $uri.IsLoopback) { throw 'Local backend readiness must use a loopback URL.' }
        if ($manifest.mode -eq 'remote' -and $null -ne $manifest.command) { throw 'Remote backend commands are forbidden.' }
    }
    $inputs = @()
    foreach ($relative in $manifest.dependencies) {
        $inputPath = Resolve-SgBackendFile $ProjectPath $relative
        $inputs += "$relative=$((Get-FileHash -LiteralPath $inputPath -Algorithm SHA256).Hash)"
    }
    $executable = $null
    if ($manifest.mode -eq 'local') {
        Assert-SgBackendFields $manifest.command @('executable','arguments','authorized')
        if ($manifest.command.authorized -isnot [bool] -or -not $manifest.command.authorized -or $manifest.command.executable -isnot [string] -or $manifest.command.executable -cnotmatch '^[A-Za-z0-9_.-]+\.exe$' -or $manifest.command.arguments -isnot [array]) { throw 'Local backend requires an explicitly authorized executable and argument array.' }
        foreach ($argument in $manifest.command.arguments) {
            if ($argument -isnot [string] -or $argument -match '[\x00-\x1f]') { throw 'Backend command arguments must be single-line strings.' }
            if (($argument.Contains('{BACKEND_PORT}') -or $argument.Contains('{BACKEND_PORT_2}')) -and -not $dynamicPort) {
                throw 'Backend port placeholders require a local backend with {BACKEND_PORT} in readiness.url.'
            }
        }
        if (@($manifest.command.arguments | Where-Object { ([string]$_).Contains('{BACKEND_PORT_2}') }).Count -gt 0) { $portCount = 2 }
        if ($manifest.dependencies.Count -eq 0) { throw 'Local backend must declare its command/configuration input dependencies.' }
        $executable = Get-SgCommandPath @($manifest.command.executable)
        if (-not $executable) { throw 'Declared backend executable is unavailable.' }
        $inputs += "executable=$executable=$((Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash)"
    }
    return [pscustomobject]@{ Manifest=$manifest; Executable=$executable; Fingerprint=(Get-SgBackendDigest ($raw + ($inputs -join "`n"))); ProjectPath=$ProjectPath; DynamicPort=$dynamicPort; PortCount=$portCount; ReadinessUrlTemplate=$readinessUrlTemplate }
}

function Test-SgBackendReady($Readiness, [double]$ProbeSeconds = 3) {
    $handler = New-Object Net.Http.HttpClientHandler
    $handler.AllowAutoRedirect = $false
    $client = New-Object Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds([Math]::Max(1,[Math]::Min($ProbeSeconds,[double]$Readiness.timeoutSeconds)))
    try {
        $response = $client.GetAsync([string]$Readiness.url,[Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
        try { return [int]$response.StatusCode -eq [int]$Readiness.statusCode } finally { $response.Dispose() }
    } catch { return $false } finally { $client.Dispose(); $handler.Dispose() }
}

# Confirms a backend already found ready. One slow answer or a short network blip (sign-in, Wi-Fi
# reconnection) is not an outage: probe again, with longer answers allowed, until the declared timeout.
function Wait-SgBackendReady($Readiness) {
    $deadline = [DateTime]::UtcNow.AddSeconds([double]$Readiness.timeoutSeconds)
    do {
        $remaining = ($deadline - [DateTime]::UtcNow).TotalSeconds
        if (Test-SgBackendReady $Readiness ([Math]::Min(8,$remaining))) { return $true }
        if ([DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 500 }
    } while ([DateTime]::UtcNow -lt $deadline)
    return $false
}

function Stop-SgBackend($Backend) {
    if ($null -eq $Backend -or $Backend.mode -ne 'local' -or -not $Backend.process) { return }
    if (Test-SgProcessIdentity $Backend.process) {
        if (-not (Stop-SgManagedJob $Backend.process)) { Stop-SgProcessTree ([int]$Backend.process.pid) }
        $deadline = [DateTime]::UtcNow.AddSeconds(8)
        while ((Test-SgProcessIdentity $Backend.process) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
        if (Test-SgProcessIdentity $Backend.process) { throw 'Backend process extinction could not be proved.' }
    }
}

function Test-SgBackendListenerOwned($Process, [int]$Port) {
    if (-not (Test-SgProcessIdentity $Process)) { return $false }
    $listeners=@(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) { return $false }
    $parents=@{}
    foreach ($item in @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId)) { $parents[[int]$item.ProcessId]=[int]$item.ParentProcessId }
    foreach ($listener in $listeners) {
        $current=[int]$listener.OwningProcess
        $seen=New-Object 'System.Collections.Generic.HashSet[int]'
        while ($current -ne [int]$Process.pid -and $current -gt 0 -and $parents.ContainsKey($current) -and $seen.Add($current)) { $current=$parents[$current] }
        if ($current -ne [int]$Process.pid) { return $false }
    }
    return $true
}

# A process enters a Windows Job only by being started inside it: membership of the recorded job proves the
# process belongs to that backend even after an intermediate launcher (doppler run, a re-executing runner) exits.
function Test-SgProcessInManagedJob([string]$JobName, [int]$ProcessId) {
    if ($JobName -notmatch '^Local\\ShipGlows-[a-f0-9]{32}$' -or $ProcessId -le 0) { return $false }
    if (-not ('ShipGlowsJobMembership' -as [type])) {
        Add-Type -Language CSharp -ErrorAction Stop -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ShipGlowsJobMembership {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr OpenJobObject(uint access, bool inherit, string name);
    [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int processId);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool IsProcessInJob(IntPtr process, IntPtr job, out bool result);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    public static bool Contains(string name, int processId) {
        IntPtr job = OpenJobObject(0x0004, false, name);
        if (job == IntPtr.Zero) return false;
        try {
            IntPtr process = OpenProcess(0x1000, false, processId);
            if (process == IntPtr.Zero) return false;
            try { bool member; return IsProcessInJob(process, job, out member) && member; } finally { CloseHandle(process); }
        } finally { CloseHandle(job); }
    }
}
'@
    }
    return [ShipGlowsJobMembership]::Contains($JobName, $ProcessId)
}

# Only the backend this surface recorded may be replaced: its verified process identity, its managed Windows Job,
# and every listener on the port either inside that Job or descending from the recorded process. Anything else
# holding the port is never stopped.
function Test-SgBackendReplaceable($Existing, [int]$Port) {
    if ($null -eq $Existing -or $Existing.mode -ne 'local' -or -not $Existing.process) { return $false }
    if (-not $Existing.process.PSObject.Properties['jobName'] -or [string]$Existing.process.jobName -notmatch '^Local\\ShipGlows-[a-f0-9]{32}$') { return $false }
    if (-not (Test-SgProcessIdentity $Existing.process)) { return $false }
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | ForEach-Object { [int]$_.OwningProcess } | Sort-Object -Unique)
    if ($listeners.Count -eq 0) { return $false }
    $outsideJob = @($listeners | Where-Object { -not (Test-SgProcessInManagedJob ([string]$Existing.process.jobName) $_) })
    if ($outsideJob.Count -eq 0) { return $true }
    return Test-SgBackendListenerOwned $Existing.process $Port
}

# The supervisor starts the declared command inside the backend's Windows Job: a process of that executable
# in the Job proves the command runs. The ShipGlows launch chain before it is not the backend's start time.
function Test-SgBackendCommandStarted($Process, [string]$Executable) {
    if (-not $Process -or -not $Process.PSObject.Properties['jobName']) { return $false }
    $name = [IO.Path]::GetFileNameWithoutExtension($Executable)
    foreach ($candidate in @(Get-Process -Name $name -ErrorAction SilentlyContinue)) {
        try { if (Test-SgProcessInManagedJob ([string]$Process.jobName) $candidate.Id) { return $true } } finally { $candidate.Dispose() }
    }
    return $false
}

# Bound on the launch chain (detached wrapper and supervisor startup; module import runs in parallel with
# the child command) before the declared command runs: keeps the 120 s headroom for heavily saturated hosts,
# matching the declared timeout maximum.
$script:SgBackendLaunchTimeoutSeconds = 120

function Wait-SgBackendPortReleased([int]$Port, [double]$TimeoutSeconds = 15) {
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    while (-not (Test-SgPortAvailable $Port)) {
        if ([DateTime]::UtcNow -ge $deadline) { return $false }
        Start-Sleep -Milliseconds 200
    }
    return $true
}

function Get-SgProjectBackendMutexName([object]$Config, [string]$ProjectPath) {
    return 'Local\ShipGlowsBackend-' + (Get-SgBackendDigest ($Config.RegistryPath + $ProjectPath.ToLowerInvariant()))
}

# A stop never queues behind a long start: it is idempotent and identity-checked, and a start that loses its
# process reports it. Only the backend transition is ordered by the short project lock.
function Stop-SgProject([object]$Config, [string]$ProjectPath, [switch]$PreserveBackend, [string]$Target = '', [string]$Reason = '') {
    $path=ConvertTo-SgCanonicalPath $ProjectPath
    if ($PreserveBackend) { return Stop-SgProjectCore $Config $path -PreserveBackend -Target $Target -Reason $Reason }
    return Invoke-SgNamedMutex (Get-SgProjectBackendMutexName $Config $path) 'Project launch or stop is already in progress.' { Stop-SgProjectCore $Config $path -Target $Target -Reason $Reason }
}

function Get-SgBackendPortHolderName([object]$Config, [int]$Port, [string]$ExcludePath = '') {
    try {
        foreach ($project in @((Read-SgRegistry $Config).projects)) {
            if ($ExcludePath -and [string]$project.path -ieq $ExcludePath) { continue }
            $owned = @(Get-SgEntryBackendPorts $project)
            if ($project.PSObject.Properties['port'] -and [int]$project.port -gt 0) { $owned += [int]$project.port }
            foreach ($session in @(Get-SgEntrySessions $project)) {
                if ([string]$session.status -in @('reserved','starting','running') -and [int]$session.port -gt 0) { $owned += [int]$session.port }
            }
            if ($owned -contains $Port) { return [string]$project.name }
        }
    } catch { }
    return ''
}

function Reserve-SgLocalBackendPorts([object]$Config, [string]$ProjectPath, [object]$Existing, [int]$PortCount, [string]$InstanceId, [string]$Provider, [string]$Fingerprint) {
    $box = @{ Port = 0; ExtraPorts = @(); ReservedInRegistry = $false }
    Invoke-SgRegistryMutation $Config {
        param($data)
        $otherPorts = @(Get-SgReservedPorts @($data.projects | Where-Object { $_.path -ne $ProjectPath }))
        $isRangeFree = {
            param([int]$Base)
            foreach ($offset in 0..($PortCount - 1)) {
                $candidate = $Base + $offset
                if ($candidate -lt 1024 -or $candidate -gt 65535 -or $otherPorts -contains $candidate -or -not (Test-SgPortAllocatable $candidate)) {
                    return $false
                }
            }
            return $true
        }
        $preferredPort = if ($Existing -and $Existing.PSObject.Properties['port'] -and $null -ne $Existing.port) { [int]$Existing.port } else { 0 }
        $chosen = 0
        if ($preferredPort -ge 1024 -and (& $isRangeFree $preferredPort)) {
            $chosen = $preferredPort
        } else {
            foreach ($candidate in @(Get-SgBackendPortRange $Config)) {
                if (& $isRangeFree ([int]$candidate)) {
                    $chosen = [int]$candidate
                    break
                }
            }
        }
        if ($chosen -le 0) { throw 'No free localhost backend port is available in the managed backend range.' }
        $extra = if ($PortCount -gt 1) { [int[]]@(($chosen + 1)..($chosen + $PortCount - 1)) } else { [int[]]@() }
        $box.Port = $chosen
        $box.ExtraPorts = $extra
        $entry = @($data.projects | Where-Object { $_.path -eq $ProjectPath }) | Select-Object -First 1
        if ($entry) {
            $reservation = [pscustomobject]@{
                mode='local'; provider=$Provider; fingerprint=$Fingerprint; status='starting'
                checkedAtUtc=$null; instanceId=$InstanceId; port=$chosen; extraPorts=$extra
                origin=$null; url=$null; process=$null
            }
            $entry | Add-Member -NotePropertyName backend -NotePropertyValue $reservation -Force
            $box.ReservedInRegistry = $true
        }
    } | Out-Null
    return [pscustomobject]@{ Port=$box.Port; ExtraPorts=$box.ExtraPorts; ReservedInRegistry=$box.ReservedInRegistry }
}

function Restore-SgBackendReservation([object]$Config, [string]$ProjectPath, [string]$InstanceId, [object]$Existing) {
    try {
        Invoke-SgRegistryMutation $Config {
            param($data)
            $entry = @($data.projects | Where-Object { $_.path -eq $ProjectPath }) | Select-Object -First 1
            if ($entry -and $entry.PSObject.Properties['backend'] -and $entry.backend -and [string](Get-SgOptionalValue $entry.backend 'instanceId') -eq $InstanceId) {
                $entry | Add-Member -NotePropertyName backend -NotePropertyValue $Existing -Force
            }
        } | Out-Null
    } catch { }
}

function Resolve-SgRemoteBackendPort([object]$Config, [string]$ProjectPath) {
    $dependencies = @(Get-SgStartupDependencyPlan $Config $ProjectPath)
    if ($dependencies.Count -eq 0) {
        throw 'Remote backend uses {BACKEND_PORT}, but no running startup dependency provides a local backend port. Declare the backend-owning surface in .shipglows.startup.json.'
    }
    $projects = @((Read-SgRegistry $Config).projects)
    $matches = @(foreach ($dependency in $dependencies) {
        $project = @($projects | Where-Object { [string]$_.path -ieq $dependency }) | Select-Object -First 1
        if (-not $project) { continue }
        $backend = Get-SgOptionalValue $project 'backend'
        if ($backend -and [string](Get-SgOptionalValue $backend 'mode') -eq 'local' -and [string](Get-SgOptionalValue $backend 'status') -eq 'ready') {
            $port = Get-SgOptionalValue $backend 'port'
            if ($null -ne $port -and [int]$port -gt 0) { $project }
        }
    })
    if ($matches.Count -eq 0) {
        throw 'Remote backend uses {BACKEND_PORT}, but no running startup dependency provides a local backend port. Declare the backend-owning surface in .shipglows.startup.json.'
    }
    if ($matches.Count -gt 1) {
        throw 'Remote backend uses {BACKEND_PORT}, but multiple startup dependencies provide local backend ports.'
    }
    return [int]$matches[0].backend.port
}

function Initialize-SgBackend($Config, $Plan, $Existing) {
    $manifest = $Plan.Manifest
    $state = [pscustomobject]@{ mode=$manifest.mode; provider=$manifest.provider; fingerprint=$Plan.Fingerprint; status='ready'; checkedAtUtc=$null; instanceId=[guid]::NewGuid().ToString('N'); port=$null; extraPorts=@(); origin=$null; url=$null; process=$null }
    if ($manifest.mode -eq 'none') { $state.status='not-required'; $state.checkedAtUtc=[DateTime]::UtcNow.ToString('o'); return $state }
    $created = $false; $replaced = $false; $reservedInRegistry = $false
    try {
        if ($manifest.mode -eq 'remote') {
            if ($Plan.DynamicPort) {
                $remotePort = Resolve-SgRemoteBackendPort $Config $Plan.ProjectPath
                $resolvedUrl = $Plan.ReadinessUrlTemplate.Replace('{BACKEND_PORT}', [string]$remotePort)
                $manifest.readiness.url = $resolvedUrl
                $resolvedUri = [uri]$resolvedUrl
                $state.port = $remotePort
                $state.origin = "http://$($resolvedUri.Host):$remotePort"
                $state.url = $resolvedUrl
            } else {
                $state.url = [string]$manifest.readiness.url
                $remoteUri = $null
                if ([uri]::TryCreate($state.url, [UriKind]::Absolute, [ref]$remoteUri) -and $remoteUri.Scheme -in @('http','https') -and $remoteUri.IsLoopback -and -not $remoteUri.IsDefaultPort) {
                    $state.port = [int]$remoteUri.Port
                    $state.origin = "$($remoteUri.Scheme)://$($remoteUri.Host):$($remoteUri.Port)"
                }
            }
        } elseif ($manifest.mode -eq 'local' -and $Plan.DynamicPort) {
            $existingPort = if ($Existing -and $Existing.PSObject.Properties['port'] -and $null -ne $Existing.port) { [int]$Existing.port } else { 0 }
            if ($Existing -and $Existing.fingerprint -eq $Plan.Fingerprint -and $Existing.process -and (Test-SgProcessIdentity $Existing.process) -and $existingPort -gt 0) {
                $state = $Existing
                $manifest.readiness.url = $Plan.ReadinessUrlTemplate.Replace('{BACKEND_PORT}', [string]$existingPort)
            } else {
                if ($Existing -and $Existing.mode -eq 'local' -and $Existing.process -and (Test-SgProcessIdentity $Existing.process) -and $existingPort -gt 0) {
                    if (-not (Test-SgBackendReplaceable $Existing $existingPort)) {
                        throw 'Backend port is occupied by an unverified or different backend; existing session preserved.'
                    }
                    Write-SgInfo "The local backend recipe or its dependencies changed; stopping the previous backend on port $existingPort to relaunch it."
                    Stop-SgBackend $Existing
                    $replaced = $true
                    $portsToRelease = @($existingPort)
                    if ($Existing.PSObject.Properties['extraPorts'] -and $Existing.extraPorts) {
                        $portsToRelease += @($Existing.extraPorts | ForEach-Object { [int]$_ } | Where-Object { $_ -gt 0 })
                    }
                    foreach ($oldPort in @($portsToRelease | Sort-Object -Unique)) {
                        if (-not (Wait-SgBackendPortReleased $oldPort)) { throw "Backend port $oldPort was not released after the previous backend stopped." }
                    }
                }
                $alloc = Reserve-SgLocalBackendPorts $Config $Plan.ProjectPath $Existing $Plan.PortCount $state.instanceId $manifest.provider $Plan.Fingerprint
                $selectedPort = [int]$alloc.Port
                $extraPorts = @($alloc.ExtraPorts | Where-Object { $null -ne $_ -and [int]$_ -gt 0 } | ForEach-Object { [int]$_ })
                $reservedInRegistry = [bool]$alloc.ReservedInRegistry
                $resolvedUrl = $Plan.ReadinessUrlTemplate.Replace('{BACKEND_PORT}', [string]$selectedPort)
                $manifest.readiness.url = $resolvedUrl
                $resolvedUri = [uri]$resolvedUrl
                $resolvedOrigin = "http://$($resolvedUri.Host):$selectedPort"
                $resolvedArguments = @($manifest.command.arguments | ForEach-Object {
                    $arg = ([string]$_).Replace('{BACKEND_PORT}', [string]$selectedPort)
                    if ($extraPorts.Count -gt 0) { $arg = $arg.Replace('{BACKEND_PORT_2}', [string]$extraPorts[0]) }
                    $arg
                })
                $backendEnv = [ordered]@{
                    SHIPGLOWS_BACKEND_PORT = [string]$selectedPort
                    SHIPGLOWS_BACKEND_ORIGIN = $resolvedOrigin
                }
                if ($extraPorts.Count -gt 0) { $backendEnv['SHIPGLOWS_BACKEND_PORT_2'] = [string]$extraPorts[0] }
                $state.port = $selectedPort
                $state.extraPorts = $extraPorts
                $state.origin = $resolvedOrigin
                $state.url = $resolvedUrl
                $portSummary = if ($extraPorts.Count -gt 0) { "$selectedPort (+ $($extraPorts -join ', '))" } else { "$selectedPort" }
                Write-SgInfo "Assigned local backend port: $portSummary"
                $directory = Join-Path $Config.RuntimeDirectory ("backend-launch\" + $state.instanceId)
                Ensure-SgDirectory $directory
                $payload = Join-Path $directory 'launch.json'
                $ownerSnapshot=Get-SgProcessSnapshot $PID
                if (-not $ownerSnapshot) { throw 'Backend launch owner identity is unavailable.' }
                $owner=[pscustomobject]@{pid=$PID;startTimeUtc=$ownerSnapshot.StartTimeUtc;executablePath=$ownerSnapshot.ExecutablePath;commandSignature=''}
                [IO.File]::WriteAllText($payload,([pscustomobject]@{Config=$Config;ProjectPath=$Plan.ProjectPath;InstanceId=$state.instanceId;Executable=$Plan.Executable;Arguments=$resolvedArguments;Environment=$backendEnv;Readiness=$manifest.readiness;Owner=$owner} | ConvertTo-Json -Depth 20))
                $process = Start-SgDetachedProcess (Resolve-SgPowerShellExecutable) @('-NoProfile','-NonInteractive','-File',('"'+(Join-Path $PSScriptRoot 'ShipGlows.BackendSupervisor.ps1')+'"'),'-PayloadPath',('"'+$payload+'"')) $Plan.ProjectPath (Join-Path $directory 'stdout.log') (Join-Path $directory 'stderr.log') @{}
                # The supervisor ends with its whole Job; it proves its own membership before using this name.
                [IO.File]::WriteAllText((Join-Path $directory 'job-name'), [string]$process.JobName)
                $snapshot = Get-SgProcessSnapshot $process.Id
                if (-not $snapshot) { throw 'Backend supervisor exited during startup.' }
                $state.process = [pscustomobject]@{pid=$process.Id;startTimeUtc=$snapshot.StartTimeUtc;executablePath=$snapshot.ExecutablePath;commandSignature=$process.CommandSignature;jobName=$process.JobName}
                $created = $true
            }
        } elseif ($manifest.mode -eq 'local') {
            $uri = [uri]$manifest.readiness.url
            $state.port = $uri.Port
            $state.extraPorts = @()
            $state.origin = "http://$($uri.Host):$($uri.Port)"
            $state.url = [string]$manifest.readiness.url
            if ($Existing -and $Existing.fingerprint -eq $Plan.Fingerprint -and $Existing.process -and (Test-SgProcessIdentity $Existing.process)) {
                $state = $Existing
                if (-not $state.PSObject.Properties['port'] -or -not $state.port) { $state | Add-Member -NotePropertyName port -NotePropertyValue $uri.Port -Force }
                if (-not $state.PSObject.Properties['origin'] -or -not $state.origin) { $state | Add-Member -NotePropertyName origin -NotePropertyValue "http://$($uri.Host):$($uri.Port)" -Force }
                if (-not $state.PSObject.Properties['url'] -or -not $state.url) { $state | Add-Member -NotePropertyName url -NotePropertyValue ([string]$manifest.readiness.url) -Force }
            } else {
                if (-not (Test-SgPortAvailable $uri.Port)) {
                    # The fingerprint differs (recipe, dependency or executable changed): relaunch only this
                    # surface's own verified backend, after its port is free.
                    if (($Existing -and $Existing.fingerprint -eq $Plan.Fingerprint) -or -not (Test-SgBackendReplaceable $Existing $uri.Port)) {
                        $holder = Get-SgBackendPortHolderName $Config $uri.Port $Plan.ProjectPath
                        $hint = if ($holder) { " (port $($uri.Port) is used by $holder; use {BACKEND_PORT} in .shipglows.backend.json for automatic unique port allocation)" } else { '' }
                        throw "Backend port is occupied by an unverified or different backend; existing session preserved.$hint"
                    }
                    Write-SgInfo "The local backend recipe or its dependencies changed; stopping the previous backend on port $($uri.Port) to relaunch it."
                    Stop-SgBackend $Existing
                    $replaced = $true
                    if (-not (Wait-SgBackendPortReleased $uri.Port)) { throw "Backend port $($uri.Port) was not released after the previous backend stopped." }
                }
                $backendEnv = [ordered]@{
                    SHIPGLOWS_BACKEND_PORT = [string]$uri.Port
                    SHIPGLOWS_BACKEND_ORIGIN = $state.origin
                }
                $directory = Join-Path $Config.RuntimeDirectory ("backend-launch\" + $state.instanceId)
                Ensure-SgDirectory $directory
                $payload = Join-Path $directory 'launch.json'
                $ownerSnapshot=Get-SgProcessSnapshot $PID
                if (-not $ownerSnapshot) { throw 'Backend launch owner identity is unavailable.' }
                $owner=[pscustomobject]@{pid=$PID;startTimeUtc=$ownerSnapshot.StartTimeUtc;executablePath=$ownerSnapshot.ExecutablePath;commandSignature=''}
                [IO.File]::WriteAllText($payload,([pscustomobject]@{Config=$Config;ProjectPath=$Plan.ProjectPath;InstanceId=$state.instanceId;Executable=$Plan.Executable;Arguments=$manifest.command.arguments;Environment=$backendEnv;Readiness=$manifest.readiness;Owner=$owner} | ConvertTo-Json -Depth 20))
                $process = Start-SgDetachedProcess (Resolve-SgPowerShellExecutable) @('-NoProfile','-NonInteractive','-File',('"'+(Join-Path $PSScriptRoot 'ShipGlows.BackendSupervisor.ps1')+'"'),'-PayloadPath',('"'+$payload+'"')) $Plan.ProjectPath (Join-Path $directory 'stdout.log') (Join-Path $directory 'stderr.log') @{}
                # The supervisor ends with its whole Job; it proves its own membership before using this name.
                [IO.File]::WriteAllText((Join-Path $directory 'job-name'), [string]$process.JobName)
                $snapshot = Get-SgProcessSnapshot $process.Id
                if (-not $snapshot) { throw 'Backend supervisor exited during startup.' }
                $state.process = [pscustomobject]@{pid=$process.Id;startTimeUtc=$snapshot.StartTimeUtc;executablePath=$snapshot.ExecutablePath;commandSignature=$process.CommandSignature;jobName=$process.JobName}
                $created = $true
            }
        }
        # The declared readiness timeout starts when the declared command runs, not when its supervisor is
        # launched; the launch chain before it has its own bound.
        $deadline = if ($created) { $null } else { [DateTime]::UtcNow.AddSeconds($manifest.readiness.timeoutSeconds) }
        $launchDeadline = [DateTime]::UtcNow.AddSeconds($script:SgBackendLaunchTimeoutSeconds)
        do {
            if ($state.process -and -not (Test-SgProcessIdentity $state.process)) { throw 'Backend exited before readiness; application session preserved.' }
            if ($null -eq $deadline) {
                if (Test-SgBackendCommandStarted $state.process $manifest.command.executable) { $deadline = [DateTime]::UtcNow.AddSeconds($manifest.readiness.timeoutSeconds) }
                elseif ([DateTime]::UtcNow -ge $launchDeadline) { throw "The backend supervisor did not start the declared command within $($script:SgBackendLaunchTimeoutSeconds) seconds; application session preserved." }
            }
            if (Test-SgBackendReady $manifest.readiness) {
                if ($state.process -and -not (Test-SgBackendListenerOwned $state.process ([uri]$manifest.readiness.url).Port)) { throw 'Backend listener ownership is unverified; existing session preserved.' }
                $state.status='ready'; $state.checkedAtUtc=[DateTime]::UtcNow.ToString('o')
                if ($replaced) { Write-SgInfo "Local backend relaunched because its recipe or dependencies changed (port $(([uri]$manifest.readiness.url).Port))." }
                return $state
            }
            Start-Sleep -Milliseconds 200
        } while ($null -eq $deadline -or [DateTime]::UtcNow -lt $deadline)
        throw 'Backend readiness failed; application session preserved.'
    } catch {
        if ($created) { Stop-SgBackend $state }
        if ($reservedInRegistry) { Restore-SgBackendReservation $Config $Plan.ProjectPath $state.instanceId $Existing }
        if ($replaced) { throw "The previous backend was stopped because its recipe changed, but the new backend did not start: $($_.Exception.Message)" }
        throw
    }
}

# A start or restart may already have stopped the session it replaces: a busy registry then delays
# the launch instead of leaving the application down. Status reads keep the short default wait.
$script:SgLifecycleLockTimeoutSeconds = 120
function Get-SgLifecycleConfig([object]$Config) {
    if ($Config.PSObject.Properties['LockTimeoutSeconds'] -and [int]$Config.LockTimeoutSeconds -gt 0) { return $Config }
    $lifecycle = $Config | Select-Object *
    $lifecycle | Add-Member -NotePropertyName LockTimeoutSeconds -NotePropertyValue $script:SgLifecycleLockTimeoutSeconds -Force
    return $lifecycle
}

function Assert-SgStartupFields($Value, [string[]]$Fields) {
    if ($null -eq $Value -or $Value -isnot [pscustomobject] -or
        (@($Value.PSObject.Properties.Name | Sort-Object) -join ',') -cne (@($Fields | Sort-Object) -join ',')) {
        throw 'Startup manifest fields are invalid (unknown and missing fields are forbidden).'
    }
}

function Assert-SgStartupJsonKeys($Element) {
    if ($Element.ValueKind -eq [Text.Json.JsonValueKind]::Object) {
        $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        foreach ($property in $Element.EnumerateObject()) {
            if (-not $seen.Add($property.Name)) { throw 'Startup manifest contains duplicate JSON fields.' }
            Assert-SgStartupJsonKeys $property.Value
        }
    } elseif ($Element.ValueKind -eq [Text.Json.JsonValueKind]::Array) {
        foreach ($item in $Element.EnumerateArray()) { Assert-SgStartupJsonKeys $item }
    }
}

function Read-SgStartupManifest([string]$ProjectPath) {
    $path = Join-Path $ProjectPath '.shipglows.startup.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return [pscustomobject]@{ Dependencies = @() } }
    Assert-SgFlutterRecipePath $path $ProjectPath
    if ((Get-Item -LiteralPath $path).Length -gt 65536) { throw 'Startup manifest exceeds 64 KiB.' }
    $raw = [IO.File]::ReadAllText($path)
    try { $document = [Text.Json.JsonDocument]::Parse($raw) } catch { throw 'Startup manifest is not valid JSON.' }
    try { Assert-SgStartupJsonKeys $document.RootElement } finally { $document.Dispose() }
    try { $manifest = ConvertFrom-Json -InputObject $raw -ErrorAction Stop } catch { throw 'Startup manifest is not valid JSON.' }
    Assert-SgStartupFields $manifest @('schemaVersion','dependencies')
    if ($manifest.schemaVersion -isnot [string] -or $manifest.schemaVersion -cne 'shipglows.startup.v1') { throw 'Unsupported startup manifest schema.' }
    if ($manifest.dependencies -isnot [array] -or $manifest.dependencies.Count -gt 16) { throw 'Startup dependencies must be an array of at most 16 workspace-relative project paths.' }
    foreach ($dependency in $manifest.dependencies) {
        if ($dependency -isnot [string] -or [string]::IsNullOrWhiteSpace($dependency) -or $dependency -cne $dependency.Trim()) {
            throw 'Startup dependency paths must be non-empty workspace-relative strings.'
        }
    }
    return $manifest
}

function Resolve-SgStartupDependencyPath([object]$Config, [string]$Dependency) {
    $relative = $Dependency.Replace('/','\')
    if ([IO.Path]::IsPathRooted($relative) -or $relative -match '^[A-Za-z]:' -or $relative -match '[\x00-\x1f:]') {
        throw 'Startup dependency paths must be workspace-relative.'
    }
    $segments = @($relative -split '\\')
    if ($segments.Count -eq 0 -or @($segments | Where-Object { $_ -in @('','.','..') }).Count -gt 0) {
        throw 'Startup dependency paths cannot contain empty, current-directory or parent-directory segments.'
    }
    $workspace = ConvertTo-SgCanonicalPath ([string]$Config.Workspace)
    $full = [IO.Path]::GetFullPath((Join-Path $workspace ($segments -join [IO.Path]::DirectorySeparatorChar)))
    $prefix = $workspace.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    if (-not $full.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'Startup dependency resolves outside the ShipGlows workspace.' }
    $cursor = $workspace
    foreach ($segment in $segments) {
        $cursor = Join-Path $cursor $segment
        if (-not (Test-Path -LiteralPath $cursor -PathType Container)) { throw "Startup dependency project does not exist: $Dependency" }
        if ((Get-Item -LiteralPath $cursor).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Startup dependency paths cannot traverse a symbolic link or junction.' }
    }
    if (-not (Test-SgProjectPath $full $workspace)) { throw 'Startup dependency is outside the ShipGlows workspace.' }
    $descriptors = @(Get-SgProjectDescriptors $full)
    $matches = @($descriptors | Where-Object { [string]$_.LaunchPath -ieq $full })
    if ($matches.Count -ne 1) { throw "Startup dependency must name one exact runnable project surface: $Dependency" }
    return $full
}

function Get-SgStartupDependencyPlan([object]$Config, [string]$ProjectPath) {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    if (-not (Test-SgProjectPath $root ([string]$Config.Workspace))) { throw 'Project must be inside the ShipGlows workspace before startup dependency resolution.' }
    if (-not (Test-Path -LiteralPath (Join-Path $root '.shipglows.startup.json') -PathType Leaf)) { return }
    $rootDescriptors = @(Get-SgProjectDescriptors $root)
    $rootMatches = @($rootDescriptors | Where-Object { [string]$_.LaunchPath -ieq $root })
    if ($rootMatches.Count -eq 0 -and $rootDescriptors.Count -eq 1) { $root = [string]$rootDescriptors[0].LaunchPath }
    elseif ($rootMatches.Count -ne 1) { throw 'Startup dependencies require one exact runnable project surface.' }
    $rootManifest = Read-SgStartupManifest $root
    if ($rootManifest.dependencies.Count -eq 0) { return }

    $ordered = [Collections.Generic.List[string]]::new()
    $visited = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $visit = $null
    $visit = {
        param([string]$CurrentPath, [string[]]$Ancestors)
        if ($Ancestors -contains $CurrentPath) {
            $cycle = (@($Ancestors) + $CurrentPath) -join ' -> '
            throw "Startup dependency cycle detected: $cycle"
        }
        if ($visited.Contains($CurrentPath)) { return }
        $manifest = Read-SgStartupManifest $CurrentPath
        [void](Read-SgBackendManifest $CurrentPath)
        $direct = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        foreach ($dependency in $manifest.dependencies) {
            $dependencyPath = Resolve-SgStartupDependencyPath $Config ([string]$dependency)
            if (-not $direct.Add($dependencyPath)) { throw "Startup dependency is declared more than once: $dependency" }
            & $visit $dependencyPath (@($Ancestors) + $CurrentPath)
        }
        [void]$visited.Add($CurrentPath)
        if ($CurrentPath -ine $root) { [void]$ordered.Add($CurrentPath) }
    }
    & $visit $root @()
    return $ordered.ToArray()
}

function Start-SgProjectSingle([object]$Config, [string]$ProjectPath, [int]$RequestedPort=0, [switch]$FlutterVisible, [switch]$RetryingFlutterStartup, [ValidateSet('','windows','android','chrome','web-server')][string]$FlutterDevice='', [string]$FlutterDeviceId='', [ValidateSet('','debug','profile')][string]$FlutterMode='', [ValidateSet('','dev','prd')][string]$FlutterEnvironment='', [ValidateSet('','windows','android')][string]$TauriDevice='', [string]$TauriDeviceId='', [ValidateSet('','dev','prd')][string]$TauriEnvironment='', [switch]$Restart, [ValidateSet('','own','shared')][string]$Frontend='', [switch]$Replace) {
    $Config = Get-SgLifecycleConfig $Config
    $path = ConvertTo-SgCanonicalPath $ProjectPath
    if (-not (Test-SgProjectPath $path $Config.Workspace)) { throw 'Project must be inside the ShipGlows workspace before backend launch.' }
    $existing = @((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $path }) | Select-Object -First 1
    if (-not $existing) {
        $descriptors=@(Get-SgProjectDescriptors $path)
        $selected=$descriptors | Where-Object { $_.LaunchPath -eq $path } | Select-Object -First 1
        if (-not $selected -and $descriptors.Count -eq 1) { $selected=$descriptors[0] }
        if (-not $selected) { throw 'Multiple runnable surfaces were detected. Choose one surface instead of the monorepo root.' }
        $path=$selected.LaunchPath
    }
    $target = Resolve-SgStartTarget $Config $path $FlutterDevice $TauriDevice
    $mutex = New-Object Threading.Mutex($false,(Get-SgProjectBackendMutexName $Config $path))
    $locked = $false; $backend = $null; $oldBackend = $null; $completed = $false
    try {
        try { $locked=$mutex.WaitOne(30000) } catch [Threading.AbandonedMutexException] { $locked=$true }
        if (-not $locked) { throw 'Project backend launch is already in progress.' }
        $existing = @((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $path }) | Select-Object -First 1
        if ($existing -and -not (Test-SgProjectCatalogEntry $existing)) { throw 'Project surface no longer matches its registered manifest; backend was not launched.' }
        if ($existing -and $existing.PSObject.Properties['backend']) { $oldBackend=$existing.backend }
        $plan = Read-SgBackendManifest $path
        # The targets of one surface share its backend: a changed backend restarts the requested target only
        # when no other target still runs on the previous one. This is decided before the previous backend
        # can be replaced.
        $liveTargets = @(if ($existing) { Get-SgLiveSessions $existing | ForEach-Object { [string]$_.target } })
        if ($liveTargets.Count -gt 0 -and (-not $oldBackend -or $oldBackend.fingerprint -ne $plan.Fingerprint)) {
            $others = @($liveTargets | Where-Object { $_ -ne $target })
            if ($others.Count -gt 0) { throw "The backend configuration changed while the $($others -join ', ') target(s) run on the previous backend. Run s stop -ProjectPath `"$path`", then start again." }
            $Restart=$true
        }
        $backend = Initialize-SgBackend $Config $plan $oldBackend
        # A local backend's supervisor watches the application state, so its launch stays ordered with that
        # supervisor under the project lock. Other backends release it and let targets start side by side.
        if ($backend.mode -ne 'local') { $mutex.ReleaseMutex(); $locked = $false }
        $result = Invoke-SgNamedMutex (Get-SgSessionMutexName $Config $path $target) "A start of the $target target of this project is already in progress." {
            Start-SgProjectCore $Config $path $RequestedPort -FlutterVisible:$FlutterVisible -RetryingFlutterStartup:$RetryingFlutterStartup -FlutterDevice $FlutterDevice -FlutterDeviceId $FlutterDeviceId -FlutterMode $FlutterMode -FlutterEnvironment $FlutterEnvironment -Restart:$Restart -TauriDevice $TauriDevice -TauriDeviceId $TauriDeviceId -TauriEnvironment $TauriEnvironment -Frontend $Frontend -Replace:$Replace -BackendState $backend
        } 30000 (Get-SgSessionMutexOwnerPath $Config $path $target)
        if ($result.status -eq 'running') {
            if (($backend.process -and -not (Test-SgProcessIdentity $backend.process)) -or ($backend.mode -ne 'none' -and -not (Wait-SgBackendReady $plan.Manifest.readiness))) { [void](Stop-SgProject $Config $path -Target ([string]$result.target)); throw 'Backend lost readiness during application startup.' }
            $result | Add-Member -NotePropertyName backend -NotePropertyValue $backend -Force
            Invoke-SgRegistryMutation $Config { param($data) $item=@($data.projects | Where-Object { $_.path -eq $path })[0]; $item | Add-Member -NotePropertyName backend -NotePropertyValue $backend -Force } | Out-Null
            if ($oldBackend -and $oldBackend.instanceId -ne $backend.instanceId) { Stop-SgBackend $oldBackend }
            $completed=$true
        }
        return $result
    } finally {
        if (-not $completed -and $backend -and (-not $oldBackend -or $backend.instanceId -ne $oldBackend.instanceId)) {
            Stop-SgBackend $backend
            Restore-SgBackendReservation $Config $path ([string]$backend.instanceId) $oldBackend
        }
        if ($locked) { $mutex.ReleaseMutex() }; $mutex.Dispose()
    }
}

function Start-SgProject([object]$Config, [string]$ProjectPath, [int]$RequestedPort=0, [switch]$FlutterVisible, [switch]$RetryingFlutterStartup, [ValidateSet('','windows','android','chrome','web-server')][string]$FlutterDevice='', [string]$FlutterDeviceId='', [ValidateSet('','debug','profile')][string]$FlutterMode='', [ValidateSet('','dev','prd')][string]$FlutterEnvironment='', [ValidateSet('','windows','android')][string]$TauriDevice='', [string]$TauriDeviceId='', [ValidateSet('','dev','prd')][string]$TauriEnvironment='', [switch]$Restart, [ValidateSet('','own','shared')][string]$Frontend='', [switch]$Replace) {
    $dependencyPaths = @(Get-SgStartupDependencyPlan $Config $ProjectPath)
    foreach ($dependencyPath in $dependencyPaths) {
        try {
            [void](Start-SgProjectSingle $Config $dependencyPath)
        } catch {
            throw "Required startup dependency '$dependencyPath' failed: $($_.Exception.Message)"
        }
    }
    return Start-SgProjectSingle $Config $ProjectPath $RequestedPort -FlutterVisible:$FlutterVisible -RetryingFlutterStartup:$RetryingFlutterStartup -FlutterDevice $FlutterDevice -FlutterDeviceId $FlutterDeviceId -FlutterMode $FlutterMode -FlutterEnvironment $FlutterEnvironment -TauriDevice $TauriDevice -TauriDeviceId $TauriDeviceId -TauriEnvironment $TauriEnvironment -Restart:$Restart -Frontend $Frontend -Replace:$Replace
}
