Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot 'ShipGlows.FlutterConfiguration.ps1')

$script:RegistryVersion = 1
$script:DefaultPortStart = 3000
$script:DefaultPortEnd = 3100
$script:DefaultBackendPortStart = 3210
$script:DefaultBackendPortEnd = 3399
$script:ProjectIndexSchemaVersion = 1
$script:ProjectScannerVersion = '3'
$script:ProjectCatalogMaxWorkspaceDepth = 3
$script:SgPruneDirs = [Collections.Generic.HashSet[string]]::new([string[]]@('.git', 'node_modules', 'venv', '.venv', '__pycache__', 'target', '.next', '.nuxt', 'dist', '.cache', '.pnpm', '.yarn', 'vendor', 'third_party', 'public', 'build'), [StringComparer]::OrdinalIgnoreCase)
$script:ProjectIndexTtlMinutes = 5
$script:ProjectCatalogMemory = @{}
$script:GitHubRepositoryIdentityMemory = @{}
$script:ProjectEnvironmentSchema = 'shipglows-project-environment/v2'
$script:ProjectEnvironmentBegin = '<!-- >>> ShipGlows development environment >>> -->'
$script:ProjectEnvironmentEnd = '<!-- <<< ShipGlows development environment <<< -->'
$script:CliCapabilitySchema = 'shipglows.cli-capabilities.v1'
$script:CliCapabilityMaxBytes = 65536
# Runtime fields owned by one target session. The surface's top-level copies mirror its primary session.
$script:SgSessionFields = @('target','status','port','portRole','pid','startTimeUtc','executablePath','commandSignature','jobName','logPath','errorLogPath','setupLogPath','lastError','reservationToken','reservationTimeUtc','reservationOwner','surfaceState','validationState','pluginId','flutterStartupState','flutterAppId','flutterDaemonPid','flutterHeadless','flutterDevice','flutterDeviceId','flutterMode','flutterEnvironment','browserProfilePath','flutterLaunchDirectory','flutterTokenPath','flutterSdkRoot','flutterConfigurationFingerprint','tauriDevice','tauriDeviceId','tauriEnvironment','obsidianPluginPath','obsidianArtifactPaths','frontendMode','frontendOwner','startedAtUtc','stoppedAtUtc','lastEvent','vmServiceUri','devToolsUri','dtdUri','flutterWebPort','apiProxy','adbReversePorts')
$script:SgSessionLogRetention = 5
$script:SgSessionFieldSet = [Collections.Generic.HashSet[string]]::new([string[]]$script:SgSessionFields, [StringComparer]::OrdinalIgnoreCase)
# The fields reconciliation can change on a session.
$script:SgLiveStateFields = @('status','pid','startTimeUtc','lastError','reservationToken','reservationTimeUtc','reservationOwner','flutterStartupState','flutterAppId','flutterDaemonPid','vmServiceUri','devToolsUri','dtdUri','stoppedAtUtc')

$script:SgStructuredOutput = $false
function Set-SgStructuredOutput([bool]$Enabled) { $script:SgStructuredOutput = $Enabled }
function Write-SgInfo([string]$Message) {
    if ($script:SgStructuredOutput) { [Console]::Error.WriteLine("[ShipGlows] $(Protect-SgDiagnosticText $Message)") }
    else { Write-Host "[ShipGlows] $Message" -ForegroundColor Cyan }
}
function Write-SgWarn([string]$Message) {
    if ($script:SgStructuredOutput) { [Console]::Error.WriteLine("[ShipGlows] $(Protect-SgDiagnosticText $Message)") }
    else { Write-Host "[ShipGlows] $Message" -ForegroundColor Yellow }
}
function Write-SgError([string]$Message) {
    if ($script:SgStructuredOutput) { [Console]::Error.WriteLine("[ShipGlows] $(Protect-SgDiagnosticText $Message)") }
    else { Write-Host "[ShipGlows] $Message" -ForegroundColor Red }
}

function Get-SgDevConfig {
    $workspace = if ($env:SHIPGLOWS_WINDOWS_WORKSPACE) { $env:SHIPGLOWS_WINDOWS_WORKSPACE } else { Join-Path $env:USERPROFILE 'ShipGlows' }
    $runtime = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'ShipGlows\DevServer' } else { Join-Path $env:USERPROFILE 'AppData\Local\ShipGlows\DevServer' }
    [pscustomobject]@{
        Workspace = [IO.Path]::GetFullPath($workspace)
        RuntimeDirectory = [IO.Path]::GetFullPath($runtime)
        RegistryPath = Join-Path $runtime 'registry.json'
        LockPath = Join-Path $runtime 'registry.lock'
        ProjectIndexPath = Join-Path $runtime 'project-index.json'
        CliCapabilitiesPath = if ($env:SHIPGLOWS_CLI_CAPABILITIES_FILE) { [IO.Path]::GetFullPath($env:SHIPGLOWS_CLI_CAPABILITIES_FILE) } else { Join-Path $runtime 'cli-capabilities.v1.json' }
        LogDirectory = Join-Path $runtime 'logs'
        PortStart = $script:DefaultPortStart
        PortEnd = $script:DefaultPortEnd
        BackendPortStart = $script:DefaultBackendPortStart
        BackendPortEnd = $script:DefaultBackendPortEnd
    }
}

function Ensure-SgDirectory([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function ConvertTo-SgCanonicalPath([string]$Path, [switch]$AllowMissing) {
    if ([string]::IsNullOrWhiteSpace($Path)) { throw 'Project path is required.' }
    $expanded = [Environment]::ExpandEnvironmentVariables($Path)
    $full = [IO.Path]::GetFullPath($expanded)
    if (-not $AllowMissing -and -not (Test-Path -LiteralPath $full -PathType Container)) { throw "Project path does not exist: $full" }
    return $full.TrimEnd('\','/')
}

function Test-SgProjectPath([string]$Path, [string]$Workspace) {
    try {
        $full = ConvertTo-SgCanonicalPath $Path
        $root = ConvertTo-SgCanonicalPath $Workspace
        $rootPrefix = $root.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
        return $full.Equals($root, [StringComparison]::OrdinalIgnoreCase) -or $full.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)
    } catch { return $false }
}

# Agent tools, CI and redirected shells have no console to answer a picker or prompt;
# Gum then waits forever without printing anything.
function Test-SgInteractiveConsole {
    return [Environment]::UserInteractive -and -not [Console]::IsInputRedirected
}

# The registered project a console-less command without -ProjectPath addresses: the deepest one
# containing the working directory, else the single running one below it. Anything else fails fast
# with the exact -ProjectPath commands, never a prompt.
function Resolve-SgWorkingDirectoryProject([object[]]$Projects, [string]$WorkingDirectory, [scriptblock]$IsRunning, [string]$Action = 'stop') {
    $directory = ConvertTo-SgCanonicalPath $WorkingDirectory -AllowMissing
    $isBelow = { param([string]$Child, [string]$Parent) $Child.StartsWith($Parent.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) }
    $registered = @($Projects | Where-Object { $_ -and -not [string]::IsNullOrWhiteSpace([string]$_.path) })
    $containing = @($registered | Where-Object { $path = ConvertTo-SgCanonicalPath ([string]$_.path) -AllowMissing; $path.Equals($directory, [StringComparison]::OrdinalIgnoreCase) -or (& $isBelow $directory $path) } |
        Sort-Object { ([string]$_.path).Length } -Descending)
    if ($containing.Count -gt 0) { return $containing[0] }
    $running = @($registered | Where-Object { [bool](& $IsRunning $_) })
    $runningBelow = @($running | Where-Object { & $isBelow (ConvertTo-SgCanonicalPath ([string]$_.path) -AllowMissing) $directory })
    if ($runningBelow.Count -eq 1) { return $runningBelow[0] }
    $commands = { param([object[]]$Entries) ($Entries | ForEach-Object { "  s $Action -ProjectPath $([string]$_.path)" }) -join [Environment]::NewLine }
    if ($runningBelow.Count -gt 1) {
        throw "s $Action without -ProjectPath is ambiguous in $directory`: $($runningBelow.Count) running projects are below it. Run one of:$([Environment]::NewLine)$(& $commands $runningBelow)"
    }
    $message = "s $Action without -ProjectPath found no registered project at or running below $directory."
    if ($running.Count -eq 0) { throw "$message No managed project is running." }
    throw "$message Running projects:$([Environment]::NewLine)$(& $commands $running)"
}

function Test-SgGitUrl([string]$Url) {
    if ([string]::IsNullOrWhiteSpace($Url)) { return $false }
    if ($Url -match '://[^/]*:') { return $false }
    return $Url -match '^(https://|ssh://|git@)[^\s]+$'
}

function Get-SgRegistryDefault {
    [pscustomobject]@{ schemaVersion = $script:RegistryVersion; projects = @() }
}

function Read-SgRegistry([object]$Config, [switch]$SkipMigration) {
    Ensure-SgDirectory $Config.RuntimeDirectory
    if (-not (Test-Path -LiteralPath $Config.RegistryPath -PathType Leaf)) { return Get-SgRegistryDefault }
    # A concurrent writer replaces the file atomically; a sharing violation during that swap is retried,
    # never mistaken for a corrupt registry.
    $raw = $null
    for ($attempt = 1; $null -eq $raw; $attempt++) {
        try { $raw = [IO.File]::ReadAllText($Config.RegistryPath) }
        catch [IO.FileNotFoundException] { return Get-SgRegistryDefault }
        catch [IO.IOException] { if ($attempt -ge 40) { throw }; Start-Sleep -Milliseconds 25 }
    }
    try {
        # Keep round-trip timestamps intact on PowerShell 7.5+, as on Windows PowerShell.
        $jsonOptions = @{}
        if ((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')) { $jsonOptions.DateKind='String' }
        $data = $raw | ConvertFrom-Json @jsonOptions -ErrorAction Stop
        if ($data.schemaVersion -ne $script:RegistryVersion -or $null -eq $data.projects) { throw 'Unsupported registry schema.' }
    } catch {
        $backup = "$($Config.RegistryPath).invalid"
        try { Copy-Item -LiteralPath $Config.RegistryPath -Destination $backup -Force } catch { }
        Write-SgWarn "Registry invalid ($($_.Exception.Message)); using an empty recoverable view. Backup: $backup"
        return Get-SgRegistryDefault
    }
    # Reconciliation migrates and adopts surface-level writes of older CLIs itself; a plain read only migrates.
    if (-not $SkipMigration) { foreach ($project in @($data.projects)) { ConvertTo-SgSessionEntry $project -NoAdoption } }
    return $data
}

function Write-SgRegistry([object]$Config, [object]$Registry, [string]$Json = '') {
    Ensure-SgDirectory $Config.RuntimeDirectory
    $temp = "$($Config.RegistryPath).$([guid]::NewGuid().ToString('N')).tmp"
    $json = if ($Json) { $Json } else { $Registry | ConvertTo-Json -Depth 10 }
    try {
        Set-Content -LiteralPath $temp -Value $json -Encoding UTF8 -ErrorAction Stop
        $parsed = (Get-Content -LiteralPath $temp -Raw) | ConvertFrom-Json -ErrorAction Stop
        if ($parsed.schemaVersion -ne $script:RegistryVersion) { throw 'Registry validation failed.' }
        if (Test-Path -LiteralPath $Config.RegistryPath -PathType Leaf) {
            $backup = "$($Config.RegistryPath).bak"
            try { [IO.File]::Replace($temp, $Config.RegistryPath, $backup) }
            finally { Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue }
        } else {
            Move-Item -LiteralPath $temp -Destination $Config.RegistryPath -Force
        }
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }
    }
}

# The lock holder records itself next to registry.lock, so a waiter that times out names it.
function Get-SgRegistryLockOwnerPath([object]$Config) { return "$($Config.LockPath).owner.json" }

function Get-SgRegistryLockBusyMessage([object]$Config, [int]$TimeoutSeconds) {
    $prefix = "Registry lock $($Config.LockPath) stayed busy for $TimeoutSeconds s"
    $owner = $null
    try { $owner = [IO.File]::ReadAllText((Get-SgRegistryLockOwnerPath $Config)) | ConvertFrom-Json -ErrorAction Stop } catch { $owner = $null }
    if (-not $owner -or -not $owner.PSObject.Properties['pid']) { return "$prefix; its holder did not record itself (older ShipGlows CLI or external process)." }
    $detail = "pid $([int]$owner.pid), $([string]$owner.operation), command: $([string]$owner.command), since $([string]$owner.acquiredAtUtc)"
    if (-not (Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue)) { return "$prefix; the last recorded holder has exited ($detail)." }
    return "$prefix; held by $detail. Run 's unlock' to inspect and release it."
}

# A non-blocking probe: the lock is taken and released at once, so it never delays a real holder.
function Get-SgRegistryLockState([object]$Config) {
    $busy = $false
    try { $probe = [IO.File]::Open($Config.LockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None); $probe.Dispose() }
    catch [IO.IOException] { $busy = $true }
    $owner = $null
    try { $owner = [IO.File]::ReadAllText((Get-SgRegistryLockOwnerPath $Config)) | ConvertFrom-Json -ErrorAction Stop } catch { $owner = $null }
    $ownerPid = if ($owner -and $owner.PSObject.Properties['pid']) { [int]$owner.pid } else { 0 }
    return [pscustomobject]@{
        Path = $Config.LockPath; Busy = $busy; OwnerPid = $ownerPid
        OwnerAlive = ($ownerPid -gt 0 -and [bool](Get-Process -Id $ownerPid -ErrorAction SilentlyContinue))
        OwnerOperation = $(if ($ownerPid) { [string]$owner.operation } else { $null })
        OwnerCommand = $(if ($ownerPid) { [string]$owner.command } else { $null })
        OwnerSince = $(if ($ownerPid) { [string]$owner.acquiredAtUtc } else { $null })
    }
}

function Invoke-SgRegistryMutation([object]$Config, [scriptblock]$Mutation, [switch]$SkipProjection) {
    # Reconciliation (-SkipProjection) migrates, adopts and projects each surface itself in one pass.
    # The lock covers only read, merge and write: slow probes and waits run before it is taken.
    Ensure-SgDirectory $Config.RuntimeDirectory
    $lock = $null
    $ownerPath = Get-SgRegistryLockOwnerPath $Config
    try {
        $timeoutSeconds = if ($Config.PSObject.Properties['LockTimeoutSeconds'] -and [int]$Config.LockTimeoutSeconds -gt 0) { [int]$Config.LockTimeoutSeconds } else { 15 }
        $deadline = (Get-Date).AddSeconds($timeoutSeconds)
        do {
            try {
                $lock = [IO.File]::Open($Config.LockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
            } catch [IO.IOException] {
                if ((Get-Date) -ge $deadline) { throw (Get-SgRegistryLockBusyMessage $Config $timeoutSeconds) }
                Start-Sleep -Milliseconds 25
            }
        } while (-not $lock)
        try {
            $caller = @(Get-PSCallStack | Select-Object -Skip 1 | Where-Object { $_.Command -and $_.Command -notlike '<*' } | Select-Object -First 1)
            $command = Protect-SgDiagnosticText ((@([Environment]::GetCommandLineArgs()) -join ' '))
            if ($command.Length -gt 300) { $command = $command.Substring(0, 300) + '...' }
            $owner = [pscustomobject]@{ pid=$PID; operation=$(if ($caller.Count) { [string]$caller[0].Command } else { 'Invoke-SgRegistryMutation' }); command=$command; acquiredAtUtc=[DateTime]::UtcNow.ToString('o') }
            [IO.File]::WriteAllText($ownerPath, ($owner | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
        } catch { }
        $registry = Read-SgRegistry $Config -SkipMigration:$SkipProjection
        & $Mutation $registry
        # Reconciliation projects each surface itself as it goes.
        if (-not $SkipProjection) { foreach ($project in @($registry.projects)) { Update-SgSurfaceProjection $project } }
        # A status read that changes nothing leaves the file untouched instead of rewriting it.
        $json = $registry | ConvertTo-Json -Depth 10
        $current = $null
        try { if ([IO.File]::Exists($Config.RegistryPath)) { $current = [IO.File]::ReadAllText($Config.RegistryPath) } } catch { $current = $null }
        if ($null -eq $current -or $current.TrimEnd() -cne $json.TrimEnd()) { Write-SgRegistry $Config $registry $json }
        return $registry
    } finally {
        if ($lock) {
            try { [IO.File]::Delete($ownerPath) } catch { }
            $lock.Dispose()
        }
    }
}

function Get-SgCommandPath([string[]]$Names) {
    $runtimeBin = $PSScriptRoot
    foreach ($name in $Names) {
        $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($command) { return $command.Source }
        if ($runtimeBin) {
            $managed = Join-Path $runtimeBin $name
            if (Test-Path -LiteralPath $managed -PathType Leaf) { return $managed }
        }
    }
    if ($runtimeBin -and ($Names -contains 'doppler.exe')) {
        $shim = Join-Path $runtimeBin 'doppler.cmd'
        if (Test-Path -LiteralPath $shim -PathType Leaf) { return $shim }
    }
    return $null
}

function Get-SgManagedProcessPath([string]$CurrentPath) {
    $runtimeBin = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($runtimeBin)) { return $CurrentPath }
    if ([string]::IsNullOrWhiteSpace($CurrentPath)) { return $runtimeBin }
    $canonicalRuntime = [IO.Path]::GetFullPath($runtimeBin).TrimEnd('\')
    foreach ($segment in $CurrentPath -split ';') {
        if ([string]::IsNullOrWhiteSpace($segment)) { continue }
        if ([IO.Path]::GetFullPath($segment).TrimEnd('\') -ieq $canonicalRuntime) { return $CurrentPath }
    }
    return "$runtimeBin;$CurrentPath"
}

function Get-SgCliCapabilityRecords {
    $available = @(
        'project.catalog.read','project.runtime.status.read','preview.status.read','workspace.status.read',
        'system.health.read','system.storage.read','system.memory.read','toolchain.status.read','updates.status.read',
        'agents.status.read','mcp.status.read','project.runtime.start','project.runtime.stop','project.runtime.restart','project.runtime.reload',
        'preview.refresh','workspace.open','agent.session.open','system.logs.read','system.cleanup','system.process.stop',
        'system.reboot','system.update','toolchain.install','mcp.configure','credentials.manage','proxy.configure',
        'environment.remove','shipglows.install'
    )
    $unsupported = @('workspace.close','release.publish')
    $records = [Collections.Generic.List[object]]::new()
    foreach ($id in $available) { $records.Add([ordered]@{ id=$id; state='available' }) }
    foreach ($id in $unsupported) { $records.Add([ordered]@{ id=$id; state='unavailable'; reasonCode='unsupportedWindows' }) }
    return @($records)
}

function Test-SgCliCapabilitySnapshot([object]$Snapshot) {
    if (-not $Snapshot -or $Snapshot.schemaVersion -cne $script:CliCapabilitySchema) { return $false }
    try { [void][DateTime]::ParseExact([string]$Snapshot.generatedAt, "yyyy-MM-dd'T'HH:mm:ss.fff'Z'", [Globalization.CultureInfo]::InvariantCulture) } catch { return $false }
    $allowed = @{}; foreach ($record in @(Get-SgCliCapabilityRecords)) { $allowed[[string]$record.id] = $true }
    $seen = @{}
    foreach ($record in @($Snapshot.capabilities)) {
        $properties = @($record.PSObject.Properties.Name)
        if ($properties.Count -lt 2 -or $properties.Count -gt 3 -or 'id' -notin $properties -or 'state' -notin $properties) { return $false }
        if (@($properties | Where-Object { $_ -notin @('id','state','reasonCode') }).Count -gt 0) { return $false }
        $id = [string]$record.id; $state = [string]$record.state
        if (-not $allowed.ContainsKey($id) -or $seen.ContainsKey($id) -or $state -notin @('available','unavailable','degraded','disabled')) { return $false }
        if ('reasonCode' -in $properties -and [string]$record.reasonCode -notmatch '^[a-z][a-zA-Z0-9]{0,63}$') { return $false }
        $seen[$id] = $true
    }
    return $seen.Count -eq 31
}

function ConvertFrom-SgCliCapabilityJson([string]$Json) {
    $convertFromJson = Get-Command ConvertFrom-Json -CommandType Cmdlet
    if ($convertFromJson.Parameters.ContainsKey('DateKind')) {
        return $Json | ConvertFrom-Json -DateKind String -ErrorAction Stop
    }
    return $Json | ConvertFrom-Json -ErrorAction Stop
}

function Write-SgCliCapabilitySnapshot([object]$Config) {
    $path = [IO.Path]::GetFullPath([string]$Config.CliCapabilitiesPath)
    $directory = Split-Path -Parent $path
    Ensure-SgDirectory $directory
    $snapshot = [ordered]@{
        schemaVersion = $script:CliCapabilitySchema
        generatedAt = [DateTime]::UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", [Globalization.CultureInfo]::InvariantCulture)
        capabilities = @(Get-SgCliCapabilityRecords)
    }
    $json = $snapshot | ConvertTo-Json -Depth 5 -Compress
    $bytes = [Text.Encoding]::UTF8.GetByteCount($json)
    if ($bytes -gt $script:CliCapabilityMaxBytes) { throw 'CLI capability snapshot exceeds its closed size limit.' }
    $temporary = "$path.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temporary, $json, [Text.UTF8Encoding]::new($false))
        $verified = ConvertFrom-SgCliCapabilityJson ([IO.File]::ReadAllText($temporary))
        if (-not (Test-SgCliCapabilitySnapshot $verified)) { throw 'CLI capability snapshot validation failed.' }
        Move-Item -LiteralPath $temporary -Destination $path -Force
    } finally {
        Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
    }
    return $path
}

function Read-SgCliCapabilitySnapshot([object]$Config) {
    $path = [IO.Path]::GetFullPath([string]$Config.CliCapabilitiesPath)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "CLI capability snapshot is missing: $path" }
    if ((Get-Item -LiteralPath $path).Length -gt $script:CliCapabilityMaxBytes) { throw 'CLI capability snapshot exceeds its closed size limit.' }
    $snapshot = ConvertFrom-SgCliCapabilityJson ([IO.File]::ReadAllText($path))
    if (-not (Test-SgCliCapabilitySnapshot $snapshot)) { throw 'CLI capability snapshot is invalid.' }
    return $snapshot
}

function Get-SgFlutterCommandPath {
    $command = Get-SgCommandPath @('flutter.cmd','flutter.bat','flutter.exe')
    if ($command) { return $command }
    $localAppData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { [Environment]::GetFolderPath('LocalApplicationData') }
    if ([string]::IsNullOrWhiteSpace($localAppData)) { return $null }
    $managedRoot = Join-Path $localAppData 'ShipGlows\flutter'
    $flutter = Join-Path $managedRoot 'bin\flutter.bat'
    $dart = Join-Path $managedRoot 'bin\dart.bat'
    foreach ($path in @($managedRoot,$flutter,$dart)) {
        if (-not (Test-Path -LiteralPath $path)) { return $null }
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if (-not $item -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $null }
    }
    return [IO.Path]::GetFullPath($flutter)
}

function Read-SgNodePackage([string]$ProjectPath) {
    $path = Join-Path $ProjectPath 'package.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try { return [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop }
    catch { throw "Invalid package.json: $($_.Exception.Message)" }
}

function Get-SgNodeDependencyNames([object]$Package) {
    $names = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    if (-not $Package) { return @() }
    foreach ($sectionName in @('dependencies','devDependencies','peerDependencies')) {
        $section = $Package.PSObject.Properties[$sectionName]
        if (-not $section -or -not $section.Value) { continue }
        foreach ($dependency in @($section.Value.PSObject.Properties)) { [void]$names.Add([string]$dependency.Name) }
    }
    return @($names)
}

function Get-SgNodeScript([object]$Package, [string]$Name) {
    if (-not $Package) { return $null }
    $scripts = $Package.PSObject.Properties['scripts']
    if (-not $scripts -or -not $scripts.Value) { return $null }
    $script = $scripts.Value.PSObject.Properties[$Name]
    if (-not $script -or [string]::IsNullOrWhiteSpace([string]$script.Value)) { return $null }
    return [string]$script.Value
}

function Test-SgBrowserExtensionPackage([object]$Package) {
    $dependencies = @(Get-SgNodeDependencyNames $Package)
    if ($dependencies -contains 'wxt') {
        return [bool]((Get-SgNodeScript $Package 'dev:chrome') -or (Get-SgNodeScript $Package 'dev'))
    }
    return ($dependencies -contains '@crxjs/vite-plugin') -and [bool](Get-SgNodeScript $Package 'dev:chrome')
}

function Get-SgBrowserExtensionFramework([object]$Package) {
    $dependencies = @(Get-SgNodeDependencyNames $Package)
    if ($dependencies -contains 'wxt') { return 'wxt' }
    if ($dependencies -contains '@crxjs/vite-plugin') { return 'crxjs' }
    return $null
}

function Get-SgObsidianDevelopmentScript([object]$Package) {
    foreach ($name in @('dev','watch','start')) {
        $command = Get-SgNodeScript $Package $name
        if ($command) { return [pscustomobject]@{ Name=$name; Command=$command } }
    }
    return $null
}

function Read-SgObsidianPluginManifest([string]$ManifestPath) {
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) { return $null }
    $item = Get-Item -LiteralPath $ManifestPath -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt 1048576) { throw "Unsafe Obsidian manifest: $ManifestPath" }
    try { $manifest = [IO.File]::ReadAllText($ManifestPath) | ConvertFrom-Json -ErrorAction Stop }
    catch { throw "Invalid Obsidian manifest '$ManifestPath': $($_.Exception.Message)" }
    if ($manifest.PSObject.Properties['manifest_version']) { return $null }
    $hasObsidianMarker = $manifest.PSObject.Properties['id'] -or $manifest.PSObject.Properties['minAppVersion']
    if (-not $hasObsidianMarker) { return $null }
    foreach ($required in @('id','name','version','minAppVersion')) {
        if (-not $manifest.PSObject.Properties[$required] -or [string]::IsNullOrWhiteSpace([string]$manifest.$required)) {
            throw "Invalid Obsidian manifest '$ManifestPath': id, name, version, and minAppVersion are required."
        }
    }
    if ([string]$manifest.id -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$') { throw "Invalid Obsidian plugin id '$($manifest.id)'." }
    return $manifest
}

function Get-SgObsidianSourceEntrypoint([string]$ProjectPath) {
    foreach ($relative in @('main.ts','src\main.ts','main.js')) {
        $path = Join-Path $ProjectPath $relative
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unsafe Obsidian entrypoint: $path" }
            return [pscustomobject]@{ Path=$path; RelativePath=$relative.Replace('\','/') }
        }
    }
    return $null
}

function Test-SgObsidianBuildCurrent([string]$ProjectPath, [object]$Entrypoint) {
    $output = Join-Path $ProjectPath 'main.js'
    if (-not (Test-Path -LiteralPath $output -PathType Leaf)) { return $false }
    $outputItem = Get-Item -LiteralPath $output -Force -ErrorAction Stop
    if ($outputItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { return $false }
    $inputs = @($Entrypoint.Path, (Join-Path $ProjectPath 'package.json'), (Join-Path $ProjectPath 'manifest.json'))
    foreach ($candidate in @('vite.config.ts','vite.config.js','esbuild.config.mjs','esbuild.config.js')) {
        $path = Join-Path $ProjectPath $candidate
        if (Test-Path -LiteralPath $path -PathType Leaf) { $inputs += $path }
    }
    $newestInput = @($inputs | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | ForEach-Object { (Get-Item -LiteralPath $_ -Force).LastWriteTimeUtc } | Sort-Object -Descending | Select-Object -First 1)
    return $newestInput.Count -eq 1 -and $outputItem.LastWriteTimeUtc -ge $newestInput[0]
}

function Get-SgObsidianPluginDescriptor([string]$ProjectPath) {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    $package = Read-SgNodePackage $root
    if (-not $package -or @(Get-SgNodeDependencyNames $package) -notcontains 'obsidian') { return $null }
    $manifest = Read-SgObsidianPluginManifest (Join-Path $root 'manifest.json')
    if (-not $manifest) { return $null }
    $entrypoint = Get-SgObsidianSourceEntrypoint $root
    if (-not $entrypoint) { return $null }
    $development = Get-SgObsidianDevelopmentScript $package
    $build = Get-SgNodeScript $package 'build'
    if (-not $development -and -not $build) { return $null }
    $settings = Get-SgRuntimeSettings $root
    $vaultReady = [bool]$settings.ObsidianVault -and (Test-Path -LiteralPath $settings.ObsidianVault -PathType Container) -and (Test-Path -LiteralPath (Join-Path $settings.ObsidianVault '.obsidian') -PathType Container)
    $state = if (-not $vaultReady) { 'detected' } elseif (-not $development -or -not (Test-SgObsidianBuildCurrent $root $entrypoint)) { 'build-required' } else { 'configured' }
    $artifacts = @('main.js','manifest.json')
    if (Test-Path -LiteralPath (Join-Path $root 'styles.css') -PathType Leaf) { $artifacts += 'styles.css' }
    $evidence = @('manifest.json:id,name,version,minAppVersion','package.json:dependency:obsidian',$entrypoint.RelativePath)
    if ($development) { $evidence += "scripts.$($development.Name)" }
    if ($build) { $evidence += 'scripts.build' }
    return [pscustomobject]@{
        ProjectPath=$root; PluginId=[string]$manifest.id; Name=[string]$manifest.name; Version=[string]$manifest.version
        MinAppVersion=[string]$manifest.minAppVersion; SourceEntrypoint=$entrypoint.RelativePath
        DevelopmentScriptName=$(if($development){[string]$development.Name}else{$null}); DevelopmentScript=$(if($development){[string]$development.Command}else{$null})
        BuildScriptName=$(if($build){'build'}else{$null}); BuildScript=$(if($build){[string]$build}else{$null})
        ArtifactPaths=@($artifacts); Evidence=@($evidence); SurfaceState=$state; VaultPath=$(if($settings.ObsidianVault){$settings.ObsidianVault}else{$null}); InstallPath=$(if($settings.ObsidianVault){Join-Path $settings.ObsidianVault ".obsidian\plugins\$([string]$manifest.id)"}else{$null})
    }
}

$script:SgManifestReadTimeoutMs = 2000
$script:SgManifestReadRetryMs = 200
function Read-SgBrowserExtensionManifest([string]$ManifestPath) {
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) { return $null }
    $item = Get-Item -LiteralPath $ManifestPath -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt 1048576) { throw "Unsafe browser extension manifest: $ManifestPath" }
    # A dev bundler (CRXJS/Vite, WXT) rewrites manifest.json while it runs: read with write sharing and
    # retry briefly on a sharing violation or on an empty/truncated document before calling it invalid.
    $deadline = [DateTime]::UtcNow.AddMilliseconds($script:SgManifestReadTimeoutMs)
    $manifest = $null
    while ($true) {
        try {
            $stream = [IO.File]::Open($ManifestPath, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $reader = New-Object IO.StreamReader ($stream, [Text.Encoding]::UTF8, $true); $text = $reader.ReadToEnd() } finally { $stream.Dispose() }
            if ([string]::IsNullOrWhiteSpace($text)) {
                # Still empty after the retry window: not a manifest (a bundler mid-write would have filled it by now).
                if ([DateTime]::UtcNow -ge $deadline) { return $null }
                Start-Sleep -Milliseconds $script:SgManifestReadRetryMs
                continue
            }
            $manifest = $text | ConvertFrom-Json -ErrorAction Stop
            break
        } catch {
            if ([DateTime]::UtcNow -ge $deadline) { throw "Invalid browser extension manifest '$ManifestPath': $($_.Exception.Message)" }
            Start-Sleep -Milliseconds $script:SgManifestReadRetryMs
        }
    }
    # An empty or non-object manifest.json is not a browser extension manifest.
    if ($manifest -isnot [pscustomobject] -or -not $manifest.PSObject.Properties['manifest_version']) { return $null }
    if ([int]$manifest.manifest_version -notin @(2,3) -or [string]::IsNullOrWhiteSpace([string]$manifest.name) -or [string]::IsNullOrWhiteSpace([string]$manifest.version)) { throw "Invalid browser extension manifest '$ManifestPath': name, version, and manifest_version 2 or 3 are required." }
    return $manifest
}

function Get-SgBrowserExtensionDescriptor([string]$ProjectPath, [string]$Browser = 'Chromium') {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    $browserName = $Browser.Trim().ToLowerInvariant()
    if ($browserName -notin @('chromium','edge','vivaldi','firefox')) { throw 'Browser must be one of: Chromium, Edge, Vivaldi, Firefox.' }
    $package = Read-SgNodePackage $root
    $framework = Get-SgBrowserExtensionFramework $package
    $wxtCandidates = if ($browserName -eq 'firefox') { @('.output\firefox-mv3\manifest.json','.output\firefox-mv3-dev\manifest.json') } else { @('.output\chrome-mv3\manifest.json','.output\chrome-mv3-dev\manifest.json') }
    if ($framework -eq 'wxt') {
        foreach ($relative in $wxtCandidates) {
            $manifestPath = Join-Path $root $relative
            if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { continue }
            $manifest = Read-SgBrowserExtensionManifest $manifestPath
            if (-not $manifest) { continue }
            return [pscustomobject]@{ProjectPath=$root;ExtensionPath=[IO.Path]::GetFullPath((Split-Path $manifestPath -Parent));ManifestPath=[IO.Path]::GetFullPath($manifestPath);RelativeManifestPath=$relative.Replace('\','/');ManifestVersion=[int]$manifest.manifest_version;Name=[string]$manifest.name;Version=[string]$manifest.version;Mode='built';Framework='wxt'}
        }
    }
    $platformCandidates = if ($browserName -eq 'firefox') { @('dist\firefox\manifest.json','build\firefox\manifest.json','output\firefox\manifest.json') } else { @('dist\chrome\manifest.json','build\chrome\manifest.json','output\chrome\manifest.json','.output\chrome-mv3\manifest.json') }
    $relativeCandidates = @('manifest.json') + $platformCandidates + @('dist\manifest.json','build\manifest.json')
    $matches = New-Object 'System.Collections.Generic.List[object]'
    foreach ($relative in $relativeCandidates) {
        $manifestPath = Join-Path $root $relative
        if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { continue }
        $manifest = Read-SgBrowserExtensionManifest $manifestPath
        if (-not $manifest) { continue }
        [void]$matches.Add([pscustomobject]@{ProjectPath=$root;ExtensionPath=[IO.Path]::GetFullPath((Split-Path $manifestPath -Parent));ManifestPath=[IO.Path]::GetFullPath($manifestPath);RelativeManifestPath=$relative.Replace('\','/');ManifestVersion=[int]$manifest.manifest_version;Name=[string]$manifest.name;Version=[string]$manifest.version;Mode=$(if($relative -eq 'manifest.json'){'static'}else{'built'});Framework=$framework})
    }
    if ($matches.Count -gt 1) { $paths=($matches|ForEach-Object{$_.RelativeManifestPath})-join', ';throw "Multiple browser extension artifacts were detected ($paths). Remove stale outputs or choose the exact extension directory." }
    if ($matches.Count -eq 1) { return $matches[0] }
    if ($package -and (Test-SgBrowserExtensionPackage $package)) {
        $packageName = if ($package.PSObject.Properties['name'] -and $package.name) { [string]$package.name } else { Split-Path $root -Leaf }
        $packageVersion = if ($package.PSObject.Properties['version'] -and $package.version) { [string]$package.version } else { '' }
        return [pscustomobject]@{ProjectPath=$root;ExtensionPath=$null;ManifestPath=$null;RelativeManifestPath=$null;ManifestVersion=0;Name=$packageName;Version=$packageVersion;Mode='build-required';Framework=$framework}
    }
    return $null
}

function Get-SgManagedPlaywrightModulePath([string]$Browser = 'Chromium') {
    $localAppData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { [Environment]::GetFolderPath('LocalApplicationData') }
    $toolsRoot = Join-Path $localAppData 'ShipGlows\node-tools'
    if (-not (Test-Path -LiteralPath $toolsRoot -PathType Container)) { return $null }
    foreach ($directory in @(Get-ChildItem -LiteralPath $toolsRoot -Directory -Filter 'playwright-*' -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending)) {
        $modulePath = Join-Path $directory.FullName 'node_modules\playwright'
        if (-not (Test-Path -LiteralPath (Join-Path $modulePath 'package.json') -PathType Leaf)) { continue }
        if ($Browser.Trim().ToLowerInvariant() -eq 'firefox') {
            $browsersPath = Join-Path $directory.FullName 'node_modules\playwright-core\browsers.json'
            if (-not (Test-Path -LiteralPath $browsersPath -PathType Leaf)) { continue }
            try { $firefox = @(([IO.File]::ReadAllText($browsersPath) | ConvertFrom-Json).browsers | Where-Object { $_.name -eq 'firefox' })[0] } catch { continue }
            $managedFirefox = Join-Path $localAppData "ms-playwright\firefox-$([string]$firefox.revision)\firefox\firefox.exe"
            if (-not (Test-Path -LiteralPath $managedFirefox -PathType Leaf)) { continue }
        }
        return $modulePath
    }
    return $null
}

function Get-SgBrowserLabExecutable([string]$Browser, [string]$PlaywrightModule = '') {
    $browserName = $Browser.Trim().ToLowerInvariant()
    if ($browserName -eq 'chromium') { return [pscustomobject]@{ Name='chromium'; Product='Chromium'; Version='managed'; ExecutablePath=$null } }
    $programFilesX86 = ${env:ProgramFiles(x86)}
    $candidates = switch ($browserName) {
        'edge' { @((Join-Path $programFilesX86 'Microsoft\Edge\Application\msedge.exe'),(Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe'),(Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\Application\msedge.exe')) }
        'vivaldi' { @((Join-Path $env:LOCALAPPDATA 'Vivaldi\Application\vivaldi.exe'),(Join-Path $env:ProgramFiles 'Vivaldi\Application\vivaldi.exe'),(Join-Path $programFilesX86 'Vivaldi\Application\vivaldi.exe')) }
        'firefox' {
            if (-not $PlaywrightModule) { @() }
            else {
                $browsersPath = Join-Path (Split-Path $PlaywrightModule -Parent) 'playwright-core\browsers.json'
                try { $firefox = @(([IO.File]::ReadAllText($browsersPath) | ConvertFrom-Json).browsers | Where-Object { $_.name -eq 'firefox' })[0] } catch { $firefox = $null }
                if ($firefox) { @((Join-Path $env:LOCALAPPDATA "ms-playwright\firefox-$([string]$firefox.revision)\firefox\firefox.exe")) } else { @() }
            }
        }
        default { throw 'Browser must be one of: Chromium, Edge, Vivaldi, Firefox.' }
    }
    foreach ($candidate in @($candidates | Where-Object { $_ })) {
        $full = [IO.Path]::GetFullPath([string]$candidate)
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { continue }
        $item = Get-Item -LiteralPath $full -Force
        return [pscustomobject]@{ Name=$browserName; Product=[string]$item.VersionInfo.ProductName; Version=[string]$item.VersionInfo.ProductVersion; ExecutablePath=$full }
    }
    throw "$Browser is not installed in a supported machine location. ShipGlows will not target a personal browser profile or silently install it."
}

function Invoke-SgBrowserExtensionLab([string]$ProjectPath, [switch]$Headless, [switch]$Json, [string]$TargetUrl = '', [switch]$Screenshot, [string]$Browser = 'Chromium', [string]$ClickSelector = '', [string]$VisualSelector = '', [object]$Config = $null) {
    $descriptor = Get-SgBrowserExtensionDescriptor $ProjectPath $Browser
    if (-not $descriptor) { throw "No browser extension manifest or supported build contract was detected in: $ProjectPath" }
    if ($descriptor.Mode -eq 'build-required') { throw "Extension build required for $Browser. ShipGlows will not run repository scripts implicitly. Run the reviewed browser-specific build command, then retry the lab." }
    if ($descriptor.ManifestVersion -ne 3) { throw "Manifest V$($descriptor.ManifestVersion) is obsolete for the managed extension lab. Migrate the extension to Manifest V3 before testing." }
    $node = Get-SgCommandPath @('node.exe','node.cmd'); if (-not $node) { throw 'Node.js is required by the browser extension lab but is unavailable.' }
    $playwrightModule = Get-SgManagedPlaywrightModulePath $Browser; if (-not $playwrightModule) { throw "Managed Playwright for $Browser is unavailable. Rerun the ShipGlows full installer before opening the extension lab." }
    $browserInfo = Get-SgBrowserLabExecutable $Browser $playwrightModule
    $runner = Join-Path $PSScriptRoot 'ShipGlows.ExtensionLab.js'; if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) { throw "Browser extension lab runner is missing: $runner" }
    $screenshotPath = ''
    if ($Screenshot) {
        if (-not $Config) { $Config = Get-SgDevConfig }
        Ensure-SgDirectory $Config.RuntimeDirectory
        $evidenceDirectory = Join-Path $Config.RuntimeDirectory 'extension-lab-evidence'
        Ensure-SgDirectory $evidenceDirectory
        $safeName = ([regex]::Replace([string]$descriptor.Name,'[^A-Za-z0-9._-]+','-')).Trim('-')
        if (-not $safeName) { $safeName = 'extension' }
        $screenshotPath = Join-Path $evidenceDirectory ("{0}-{1}.png" -f $safeName,[guid]::NewGuid().ToString('N'))
    }
    $arguments = @($runner,'--extension',$descriptor.ExtensionPath,'--playwright',$playwrightModule,'--browser',$browserInfo.Name,'--browser-product',$browserInfo.Product,'--browser-version',$browserInfo.Version); if ($browserInfo.ExecutablePath) { $arguments += @('--browser-executable',$browserInfo.ExecutablePath) }; if ($Headless) { $arguments += '--headless' }; if ($Json) { $arguments += '--json' }; if ($TargetUrl) { $arguments += @('--target-url',$TargetUrl) }
    if ($screenshotPath) { $arguments += @('--screenshot',$screenshotPath) }
    if ($ClickSelector) { $arguments += @('--click-selector',$ClickSelector) }
    if ($VisualSelector) { $arguments += @('--visual-selector',$VisualSelector) }
    & $node @arguments; if ($LASTEXITCODE -ne 0) { throw "Browser extension lab failed with exit code $LASTEXITCODE." }
}

function Get-SgObsidianExecutablePath {
    $localAppData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { [Environment]::GetFolderPath('LocalApplicationData') }
    $candidates = @((Join-Path $localAppData 'Programs\Obsidian\Obsidian.exe'),(Get-SgCommandPath @('Obsidian.exe'))) | Where-Object { $_ }
    foreach ($candidate in $candidates) {
        $full = [IO.Path]::GetFullPath([string]$candidate)
        if (Test-Path -LiteralPath $full -PathType Leaf) { return $full }
    }
    return $null
}

function Get-SgObsidianBratArtifactReport([string]$ProjectPath) {
    $descriptor = Get-SgObsidianPluginDescriptor $ProjectPath
    if (-not $descriptor) { throw "No valid Obsidian plugin was detected in: $ProjectPath" }
    $root = [IO.Path]::GetFullPath([string]$descriptor.ProjectPath)
    $required = @('main.js','manifest.json')
    $missing = @($required | Where-Object { -not (Test-Path -LiteralPath (Join-Path $root $_) -PathType Leaf) })
    if ($missing.Count -gt 0) { return [pscustomobject]@{ State='build-required'; PluginId=$descriptor.PluginId; Version=$descriptor.Version; Files=@(); Missing=$missing; Errors=@('Required BRAT artifacts are missing.') } }
    $entrypoint = Get-SgObsidianSourceEntrypoint $root
    if (-not (Test-SgObsidianBuildCurrent $root $entrypoint)) { return [pscustomobject]@{ State='build-required'; PluginId=$descriptor.PluginId; Version=$descriptor.Version; Files=@(); Missing=@(); Errors=@('main.js is older than an Obsidian build input.') } }
    $errors = [Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath (Join-Path $root 'style.css') -PathType Leaf) { $errors.Add('BRAT and Obsidian require styles.css; rename style.css.') }
    $files = [Collections.Generic.List[object]]::new()
    foreach ($name in @('main.js','manifest.json','styles.css','versions.json')) {
        $file = Join-Path $root $name
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { continue }
        $item = Get-Item -LiteralPath $file -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { $errors.Add("Artifact is a reparse point: $name"); continue }
        $rootPrefix = $root.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
        if (-not $item.FullName.StartsWith($rootPrefix,[StringComparison]::OrdinalIgnoreCase)) { $errors.Add("Artifact escapes the plugin root: $name"); continue }
        $files.Add([pscustomobject]@{ Name=$name; Bytes=[int64]$item.Length; Sha256=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash })
    }
    $versionsPath = Join-Path $root 'versions.json'
    if (Test-Path -LiteralPath $versionsPath -PathType Leaf) {
        try {
            $versionsItem = Get-Item -LiteralPath $versionsPath -Force
            if (($versionsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $versionsItem.Length -gt 1048576) { throw 'unsafe versions.json' }
            $versions = Get-Content -LiteralPath $versionsPath -Raw | ConvertFrom-Json -ErrorAction Stop
            if (-not $versions.PSObject.Properties[[string]$descriptor.Version]) { $errors.Add("versions.json has no entry for manifest version $($descriptor.Version).") }
        } catch { $errors.Add('versions.json is invalid JSON.') }
    }
    [pscustomobject]@{ State=$(if($errors.Count){'failed'}else{'passed'}); PluginId=$descriptor.PluginId; Version=$descriptor.Version; Files=@($files); Missing=@(); Errors=@($errors) }
}

function Resolve-SgObsidianVault([string]$VaultPath, [string]$PluginId) {
    if ([string]::IsNullOrWhiteSpace($VaultPath)) { throw 'Obsidian vault is not configured. Add SHIPGLOWS_OBSIDIAN_VAULT=<absolute-vault-path> to the plugin .shipglows.env; ShipGlows will not discover or select a personal vault.' }
    if ($PluginId -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$') { throw 'Obsidian plugin id is not safe for an installation directory.' }
    $vault = [IO.Path]::GetFullPath($VaultPath).TrimEnd('\','/')
    if (-not (Test-Path -LiteralPath $vault -PathType Container)) { throw "Configured Obsidian vault does not exist: $vault" }
    $vaultItem = Get-Item -LiteralPath $vault -Force -ErrorAction Stop
    if ($vaultItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Configured Obsidian vault must not be a reparse point: $vault" }
    $obsidianDirectory = Join-Path $vault '.obsidian'
    if (-not (Test-Path -LiteralPath $obsidianDirectory -PathType Container)) { throw "Configured path is not an initialized Obsidian vault because .obsidian is missing: $vault" }
    $obsidianItem = Get-Item -LiteralPath $obsidianDirectory -Force -ErrorAction Stop
    if ($obsidianItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Obsidian configuration directory must not be a reparse point: $obsidianDirectory" }
    $pluginsDirectory = Join-Path $obsidianDirectory 'plugins'
    $target = [IO.Path]::GetFullPath((Join-Path $pluginsDirectory $PluginId))
    $vaultPrefix = $vault + [IO.Path]::DirectorySeparatorChar
    if (-not $target.StartsWith($vaultPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Obsidian plugin target escapes the configured vault.' }
    return [pscustomobject]@{ VaultPath=$vault; ObsidianPath=$obsidianDirectory; PluginsPath=$pluginsDirectory; TargetPath=$target }
}

function Test-SgObsidianPluginArtifacts([object]$Descriptor, [DateTime]$FreshSinceUtc) {
    if (-not $Descriptor) { return $false }
    $mainPath = Join-Path $Descriptor.ProjectPath 'main.js'
    if (-not (Test-Path -LiteralPath $mainPath -PathType Leaf)) { return $false }
    try {
        $main = Get-Item -LiteralPath $mainPath -Force -ErrorAction Stop
        if (($main.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $main.Length -le 0 -or $main.Length -gt 134217728 -or $main.LastWriteTimeUtc -lt $FreshSinceUtc) { return $false }
        $manifest = Read-SgObsidianPluginManifest (Join-Path $Descriptor.ProjectPath 'manifest.json')
        if (-not $manifest -or [string]$manifest.id -cne [string]$Descriptor.PluginId) { return $false }
        foreach ($artifact in @($Descriptor.ArtifactPaths)) {
            $path = Join-Path $Descriptor.ProjectPath $artifact
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $false }
            $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { return $false }
        }
        return $true
    } catch { return $false }
}

function Wait-SgObsidianPluginReady([string]$ProjectPath, [int]$TimeoutSeconds = 90, [object]$ProcessEntry = $null, [string]$ErrorLogPath = '') {
    $freshSince = [DateTime]::UtcNow.AddSeconds(-2)
    if ($ProcessEntry -and $ProcessEntry.PSObject.Properties['startTimeUtc'] -and $ProcessEntry.startTimeUtc) {
        try { $freshSince = ([DateTimeOffset]::Parse([string]$ProcessEntry.startTimeUtc, [Globalization.CultureInfo]::InvariantCulture)).UtcDateTime.AddSeconds(-2) } catch { }
    }
    $deadline = (Get-Date).AddSeconds([Math]::Max(0, $TimeoutSeconds))
    do {
        if ($ProcessEntry -and -not (Test-SgProcessIdentity $ProcessEntry)) {
            return [pscustomobject]@{ Ready=$false; AppId=$null; PluginId=$null; ArtifactPaths=@(); Error=(Get-SgStartupFailure $ErrorLogPath) }
        }
        $descriptor = Get-SgObsidianPluginDescriptor $ProjectPath
        if ($descriptor -and (Test-SgObsidianPluginArtifacts $descriptor $freshSince)) {
            return [pscustomobject]@{ Ready=$true; AppId=$null; PluginId=$descriptor.PluginId; ArtifactPaths=@($descriptor.ArtifactPaths); Error=$null }
        }
        if ((Get-Date) -ge $deadline) { break }
        Start-Sleep -Milliseconds 250
    } while ($true)
    return [pscustomobject]@{ Ready=$false; AppId=$null; PluginId=$null; ArtifactPaths=@(); Error='Obsidian build readiness timed out before a fresh main.js and valid plugin artifacts were available.' }
}

function Sync-SgObsidianPluginArtifacts([object]$Descriptor, [string]$VaultPath) {
    if (-not $Descriptor) { throw 'Obsidian plugin descriptor is required for synchronization.' }
    $resolved = Resolve-SgObsidianVault $VaultPath ([string]$Descriptor.PluginId)
    if (-not (Test-Path -LiteralPath $resolved.PluginsPath -PathType Container)) { New-Item -ItemType Directory -Path $resolved.PluginsPath -Force | Out-Null }
    $pluginsItem = Get-Item -LiteralPath $resolved.PluginsPath -Force -ErrorAction Stop
    if ($pluginsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Obsidian plugins directory must not be a reparse point: $($resolved.PluginsPath)" }
    if (Test-Path -LiteralPath $resolved.TargetPath) {
        $targetItem = Get-Item -LiteralPath $resolved.TargetPath -Force -ErrorAction Stop
        if (-not $targetItem.PSIsContainer -or ($targetItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Obsidian plugin target must be a normal directory: $($resolved.TargetPath)" }
    } else {
        New-Item -ItemType Directory -Path $resolved.TargetPath -Force | Out-Null
    }
    $copied = New-Object 'System.Collections.Generic.List[string]'
    foreach ($artifact in @($Descriptor.ArtifactPaths)) {
        $source = Join-Path $Descriptor.ProjectPath $artifact
        if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Obsidian artifact is missing: $source" }
        $sourceItem = Get-Item -LiteralPath $source -Force -ErrorAction Stop
        if ($sourceItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Obsidian artifact must not be a reparse point: $source" }
        $destination = Join-Path $resolved.TargetPath $artifact
        if (Test-Path -LiteralPath $destination) {
            $destinationItem = Get-Item -LiteralPath $destination -Force -ErrorAction Stop
            if ($destinationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Obsidian target artifact must not be a reparse point: $destination" }
        }
        $temporary = Join-Path $resolved.TargetPath (".$artifact.shipglows-" + [guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [IO.File]::Copy($source, $temporary, $false)
            Move-Item -LiteralPath $temporary -Destination $destination -Force
        } finally { Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue }
        if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -cne (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash) { throw "Obsidian artifact synchronization verification failed: $artifact" }
        [void]$copied.Add([string]$artifact)
    }
    return [pscustomobject]@{ TargetPath=$resolved.TargetPath; Copied=@($copied) }
}

function Invoke-SgObsidianPluginLab([object]$Config, [string]$ProjectPath, [switch]$Headless, [switch]$Json, [string]$InteractionCommand = '', [switch]$Screenshot, [string]$ClickSelector = '', [string]$VisualSelector = '') {
    $descriptor = Get-SgObsidianPluginDescriptor $ProjectPath
    if (-not $descriptor) { throw "No valid Obsidian plugin was detected in: $ProjectPath" }
    $brat = Get-SgObsidianBratArtifactReport $ProjectPath
    if ($brat.State -eq 'build-required') { throw 'Obsidian plugin build required. ShipGlows will not execute repository scripts implicitly. Run the reviewed build command, then retry the lab.' }
    if ($brat.State -eq 'failed') { throw "Obsidian BRAT artifact inspection failed: $($brat.Errors -join ' ')" }
    $obsidian = Get-SgObsidianExecutablePath; if (-not $obsidian) { throw 'Obsidian Desktop is required by the local lab but is unavailable.' }
    $versionText = [Diagnostics.FileVersionInfo]::GetVersionInfo($obsidian).ProductVersion
    try { $version = [version]([regex]::Match([string]$versionText,'\d+(\.\d+){1,3}').Value) } catch { throw "Obsidian version could not be determined: $versionText" }
    if ($version -lt [version]'1.12.7') { throw "Obsidian 1.12.7 or newer is required; found $version." }
    $node = Get-SgCommandPath @('node.exe','node.cmd'); if (-not $node) { throw 'Node.js is required by the Obsidian lab but is unavailable.' }
    $playwrightModule = Get-SgManagedPlaywrightModulePath; if (-not $playwrightModule) { throw 'Managed Playwright is unavailable. Rerun the ShipGlows full installer before opening the Obsidian lab.' }
    $runner = Join-Path $PSScriptRoot 'ShipGlows.ObsidianLab.js'; if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) { throw "Obsidian lab runner is missing: $runner" }
    Ensure-SgDirectory $Config.RuntimeDirectory
    $labRoot = Join-Path $Config.RuntimeDirectory ("obsidian-labs\{0}" -f [guid]::NewGuid().ToString('N'))
    $profile = Join-Path $labRoot 'profile'; $vault = Join-Path $labRoot 'vault'
    $pluginTarget = Join-Path $vault (".obsidian\plugins\{0}" -f $descriptor.PluginId)
    $evidenceDirectory = Join-Path $Config.RuntimeDirectory 'obsidian-lab-evidence'
    $screenshotPath = if ($Screenshot) { Ensure-SgDirectory $evidenceDirectory; Join-Path $evidenceDirectory ("{0}-{1}.png" -f $descriptor.PluginId,[guid]::NewGuid().ToString('N')) } else { '' }
    $payload = $null
    try {
        foreach ($directory in @($profile,$pluginTarget)) { Ensure-SgDirectory $directory }
        foreach ($artifact in @($brat.Files | Where-Object { $_.Name -in @('main.js','manifest.json','styles.css') })) {
            $source = Join-Path $descriptor.ProjectPath $artifact.Name; $destination = Join-Path $pluginTarget $artifact.Name
            if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -cne $artifact.Sha256) { throw "Obsidian artifact changed after inspection: $($artifact.Name)" }
            Copy-Item -LiteralPath $source -Destination $destination
            if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -cne $artifact.Sha256) { throw "Obsidian Lab artifact copy verification failed: $($artifact.Name)" }
        }
        [IO.File]::WriteAllText((Join-Path $vault '.obsidian\community-plugins.json'),(@($descriptor.PluginId)|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText((Join-Path $vault '.obsidian\app.json'),'{}',[Text.UTF8Encoding]::new($false))
        $vaultId=[guid]::NewGuid().ToString('N').Substring(0,16)
        $vaults=[ordered]@{};$vaults[$vaultId]=[ordered]@{path=$vault;ts=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds();open=$true}
        $profileState=[ordered]@{vaults=$vaults}|ConvertTo-Json -Depth 5 -Compress
        [IO.File]::WriteAllText((Join-Path $profile 'obsidian.json'),$profileState,[Text.UTF8Encoding]::new($false))
        $port = Get-SgFreePort $Config 0 $labRoot
        $arguments=@($runner,'--obsidian',$obsidian,'--playwright',$playwrightModule,'--profile',$profile,'--vault',$vault,'--plugin-id',$descriptor.PluginId,'--port',[string]$port,'--json')
        if($Headless){$arguments+='--headless'};if($InteractionCommand){$arguments+=@('--interaction-command',$InteractionCommand)};if($ClickSelector){$arguments+=@('--click-selector',$ClickSelector)};if($VisualSelector){$arguments+=@('--visual-selector',$VisualSelector)};if($screenshotPath){$arguments+=@('--screenshot',$screenshotPath)}
        $output = & $node @arguments 2>&1
        if ($LASTEXITCODE -ne 0) { throw "Obsidian lab failed: $($output -join ' ')" }
        $payload = ($output | Select-Object -Last 1) | ConvertFrom-Json -ErrorAction Stop
        $payload | Add-Member -NotePropertyName brat -NotePropertyValue $brat -Force
    } finally {
        if (Test-Path -LiteralPath $labRoot) { Assert-SgNoReparseTree $labRoot; Remove-Item -LiteralPath $labRoot -Recurse -Force }
    }
    if (-not $payload -or (Test-Path -LiteralPath $labRoot)) { throw 'Obsidian Lab cleanup could not be proven.' }
    $payload | Add-Member -NotePropertyName profile -NotePropertyValue $profile -Force
    $payload | Add-Member -NotePropertyName vault -NotePropertyValue $vault -Force
    $payload | Add-Member -NotePropertyName cleanup -NotePropertyValue 'passed' -Force
    if($Json){[Console]::Out.WriteLine(($payload|ConvertTo-Json -Depth 8 -Compress))}else{Write-SgInfo "$($payload.name) $($payload.version) | load: $($payload.hostLoad) | interaction: $($payload.interaction.state) | diagnostics: $($payload.diagnostics.state)";if($payload.visual.screenshotStatus -eq 'captured'){Write-SgInfo "Screenshot: $($payload.visual.screenshotPath)"}}
    return $payload
}

function Get-SgNodePackageManager([string]$ProjectPath, [string]$WorkspaceRoot = '') {
    # The install root decides the manager: a pnpm lock selects pnpm, while npm or yarn workspaces install with npm.
    $installRoot = if ($WorkspaceRoot) { $WorkspaceRoot } else { $ProjectPath }
    $installPnpmLock = Test-Path -LiteralPath (Join-Path $installRoot 'pnpm-lock.yaml') -PathType Leaf
    $installNpmLock = (Test-Path -LiteralPath (Join-Path $installRoot 'package-lock.json') -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $installRoot 'npm-shrinkwrap.json') -PathType Leaf)
    $installPackage = Read-SgNodePackage $installRoot
    $installDeclaration = if ($installPackage -and $installPackage.PSObject.Properties['packageManager']) { ([string]$installPackage.packageManager).Trim() } else { '' }
    $installUsesPnpm = $installPnpmLock -or $installDeclaration.StartsWith('pnpm@', [StringComparison]::OrdinalIgnoreCase) -or ($WorkspaceRoot -and (Test-Path -LiteralPath (Join-Path $WorkspaceRoot 'pnpm-workspace.yaml') -PathType Leaf))
    # A pnpm declaration or workspace file cannot be satisfied by an npm lock that has no pnpm lock beside it.
    if ($installUsesPnpm -and $installNpmLock -and -not $installPnpmLock) { throw "packageManager and lockfile conflict at Node dependency root: $installRoot" }
    $pnpmLock = $installPnpmLock
    if (-not $pnpmLock) {
        $npm = Get-SgCommandPath @('npm.cmd','npm.exe')
        if (-not $npm) { throw 'npm is required but unavailable.' }
        return [pscustomobject]@{ Manager=[IO.Path]::GetFullPath($npm); PrefixArguments=@(); Name='npm'; Pinned=$false }
    }

    $package = Read-SgNodePackage $ProjectPath
    $declaration = if ($package -and $package.PSObject.Properties['packageManager']) { ([string]$package.packageManager).Trim() } else { '' }
    # A pnpm workspace pins its manager in the root package.json when the project does not.
    if (-not $declaration -and $WorkspaceRoot) {
        $rootPackage = Read-SgNodePackage $WorkspaceRoot
        $declaration = if ($rootPackage -and $rootPackage.PSObject.Properties['packageManager']) { ([string]$rootPackage.packageManager).Trim() } else { '' }
    }
    if ($declaration) {
        if ($declaration -notmatch '^pnpm@(?<version>[0-9]+[.][0-9]+[.][0-9]+(?:-[0-9A-Za-z.-]+)?)$') {
            throw "Unsupported packageManager declaration '$declaration'; expected an exact pnpm@x.y.z version."
        }
        $corepack = Get-SgCommandPath @('corepack.cmd','corepack.exe')
        if (-not $corepack) { throw "Corepack is required by packageManager '$declaration' but is unavailable." }
        return [pscustomobject]@{ Manager=[IO.Path]::GetFullPath($corepack); PrefixArguments=@($declaration); Name='pnpm'; Pinned=$true }
    }

    $pnpm = Get-SgCommandPath @('pnpm.cmd','pnpm.exe')
    if (-not $pnpm) { throw 'pnpm is required by pnpm-lock.yaml but is unavailable.' }
    return [pscustomobject]@{ Manager=[IO.Path]::GetFullPath($pnpm); PrefixArguments=@(); Name='pnpm'; Pinned=$false }
}

# Files and folders one of which every surface kind needs at its own level (runtime selection, package.json,
# extension manifests and their build outputs, pubspec.yaml, Python manifests). A surface walk visits
# mostly source folders with none of them, so those are rejected without the full detection.
$script:SgSurfaceMarkerFiles = @('.shipglows.runtime.json','package.json','manifest.json','pubspec.yaml','pyproject.toml','requirements.txt')
$script:SgSurfaceMarkerDirectories = @('dist','build','output','.output')

function Test-SgSurfaceMarkerPresent([string]$ProjectPath) {
    foreach ($name in $script:SgSurfaceMarkerFiles) { if ([IO.File]::Exists((Join-Path $ProjectPath $name))) { return $true } }
    foreach ($name in $script:SgSurfaceMarkerDirectories) { if ([IO.Directory]::Exists((Join-Path $ProjectPath $name))) { return $true } }
    return $false
}

function Get-SgProjectKind([string]$ProjectPath) {
    $unsupported = "Unsupported or ambiguous project. Supported kinds: Obsidian plugins, Astro, Vite, browser extensions, Node servers declared by a .shipglows.node.json server block, Python/FastAPI with uv/requirements, Flutter."
    if (-not (Test-SgSurfaceMarkerPresent $ProjectPath)) { throw $unsupported }
    $selectionPath = Join-Path $ProjectPath '.shipglows.runtime.json'
    if (Test-Path -LiteralPath $selectionPath -PathType Leaf) {
        $selection = Get-Content -LiteralPath $selectionPath -Raw | ConvertFrom-Json
        if ($selection.surface -eq 'tauri') {
            if (-not (Test-Path -LiteralPath (Join-Path $ProjectPath 'src-tauri\tauri.conf.json') -PathType Leaf)) { throw 'The selected Tauri surface has no tauri.conf.json.' }
            return 'tauri'
        }
        if ($selection.surface -ne 'browser-extension') { throw 'Unsupported runtime surface selection. Expected tauri or browser-extension.' }
    }
    # A plain Node server is never inferred: only a .shipglows.node.json server block opts in,
    # so Astro, Vite and extension surfaces keep their classification.
    if (Test-SgNodeServerRecipe $ProjectPath) { return 'node-server' }
    if (Get-SgObsidianPluginDescriptor $ProjectPath) { return 'obsidian-plugin' }
    if (Get-SgBrowserExtensionDescriptor $ProjectPath) { return 'browser-extension' }
    $package = Join-Path $ProjectPath 'package.json'
    $pubspec = Join-Path $ProjectPath 'pubspec.yaml'
    if ([IO.File]::Exists($package)) {
        $json = Read-SgNodePackage $ProjectPath
        $all = @(Get-SgNodeDependencyNames $json)
        $hasDevScript = [bool](Get-SgNodeScript $json 'dev')
        if (Test-SgBrowserExtensionPackage $json) { return 'browser-extension' }
        if ($all -contains 'astro' -and $hasDevScript) { return 'astro' }
        if ($all -contains 'vite' -and $hasDevScript) { return 'vite' }
    }
    if ([IO.File]::Exists($pubspec)) {
        if ([IO.File]::ReadAllText($pubspec) -match '(?m)^\s*flutter:\s*$') { return 'flutter-web' }
    }
    if ([IO.File]::Exists((Join-Path $ProjectPath 'pyproject.toml'))) {
        if ([IO.File]::Exists((Join-Path $ProjectPath 'uv.lock'))) { return 'python' }
        if ([IO.File]::Exists((Join-Path $ProjectPath 'requirements.txt'))) { return 'python' }
    }
    if ([IO.File]::Exists((Join-Path $ProjectPath 'requirements.txt'))) { return 'python' }
    throw $unsupported
}

function Get-SgExtensionManagerBrowser {
    # chrome:// has no Windows protocol handler, so ShellExecute falls back to the blocking
    # Open With dialog. Launch an installed Chromium browser with its own extensions URL.
    $programFilesX86 = ${env:ProgramFiles(x86)}
    foreach ($chrome in @((Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),(Join-Path $programFilesX86 'Google\Chrome\Application\chrome.exe'),(Join-Path $env:LOCALAPPDATA 'Google\Chrome\Application\chrome.exe'))) {
        if ($chrome -and (Test-Path -LiteralPath $chrome -PathType Leaf)) { return [pscustomobject]@{ Product='Chrome'; ExecutablePath=$chrome; ExtensionsUrl='chrome://extensions/' } }
    }
    foreach ($name in @('edge','vivaldi')) {
        try { $browser = Get-SgBrowserLabExecutable $name } catch { continue }
        return [pscustomobject]@{ Product=$browser.Product; ExecutablePath=$browser.ExecutablePath; ExtensionsUrl="$name`://extensions/" }
    }
    return $null
}

function Get-SgBrowserExtensionUnpackedDirectory([string]$ProjectPath) {
    # The unpacked directory is the folder that actually holds the generated manifest.json, so evidence beats a fixed guess.
    # WXT dev writes its unpacked package to .output; crxjs projects keep dist\chrome until a build proves otherwise.
    if (-not [string]::IsNullOrWhiteSpace($ProjectPath)) {
        try { if ((Get-SgBrowserExtensionFramework (Read-SgNodePackage $ProjectPath)) -eq 'wxt') { return '.output\chrome-mv3-dev' } } catch { }
        try {
            $descriptor = Get-SgBrowserExtensionDescriptor $ProjectPath
            if ($descriptor -and $descriptor.Mode -in @('built','static')) {
                $manifestRelative = ([string]$descriptor.RelativeManifestPath).Replace('/','\')
                $directory = Split-Path $manifestRelative -Parent
                return $(if ($directory) { $directory } else { '.' })
            }
        } catch { }
    }
    return 'dist\chrome'
}

function Get-SgProjectExperience([string]$Kind, [int]$Port = 0, [string]$FlutterDevice = '', [string]$FlutterMode = '', [string]$ProjectPath = '') {
    $portValue = if ($Port -gt 0) { ":$Port" } else { 'pending' }
    $modeSuffix = if ($FlutterMode) { " | $FlutterMode" } else { '' }
    switch ($Kind) {
        'tauri' {
            if ($FlutterDevice -eq 'android') {
                return [pscustomobject]@{
                    Label = 'Tauri Android app'
                    PortLabel = "App / HMR $portValue (adb reverse)"
                    Artifact = 'managed Tauri Android session'
                    StartOutcome = 'Tauri Android development session with shared Vite frontend'
                    StartNextAction = 'Follow the build logs until the app opens on the phone; frontend edits hot reload.'
                    OpenAction = 'Restore the USB link (adb reverse) after a cable replug.'
                    OpenNextAction = 'Validate the app, then run s stop -ProjectPath <path> when finished.'
                }
            }
            return [pscustomobject]@{
                Label = 'Tauri desktop app'
                PortLabel = "App / HMR $portValue"
                Artifact = 'native development app'
                StartOutcome = 'Tauri development session with shared Vite frontend'
                StartNextAction = 'Follow the build logs until the native application opens.'
                OpenAction = 'Open the frontend preview on the same development port.'
                OpenNextAction = 'The browser preview and native application share the frontend server.'
            }
        }
        'browser-extension' {
            $unpackedDirectory = Get-SgBrowserExtensionUnpackedDirectory $ProjectPath
            return [pscustomobject]@{
                Label = 'Chrome extension'
                PortLabel = "HMR $portValue"
                Artifact = $unpackedDirectory
                StartOutcome = "Manifest V3 build ready in $unpackedDirectory"
                StartNextAction = 'Next: run s open -ProjectPath <path> to open Chrome extension tools.'
                OpenAction = 'Open chrome://extensions and the unpacked directory.'
                OpenNextAction = "In Chrome, enable Developer mode, choose Load unpacked, and select $unpackedDirectory."
            }
        }
        'node-server' {
            return [pscustomobject]@{
                Label = 'Node server'
                PortLabel = "URL $portValue"
                Artifact = $(if ($Port -gt 0) { "http://127.0.0.1:$Port" } else { 'local URL pending' })
                StartOutcome = $(if ($Port -gt 0) { "Node server ready at http://127.0.0.1:$Port" } else { 'Local URL pending first start' })
                StartNextAction = 'Call the server on its assigned loopback URL; run s logs -ProjectPath <path> to follow it.'
                OpenAction = 'Open the managed local URL.'
                OpenNextAction = 'Use the local server, then run s stop -ProjectPath <path> when finished.'
            }
        }
        'obsidian-plugin' {
            return [pscustomobject]@{
                Label = 'Obsidian plugin'
                PortLabel = 'Local vault'
                Artifact = 'main.js + manifest.json'
                StartOutcome = 'Obsidian plugin artifacts ready for local validation'
                StartNextAction = 'Run s obsidian-lab -ProjectPath <path> to validate the plugin in a disposable vault.'
                OpenAction = 'Open the disposable Obsidian plugin lab.'
                OpenNextAction = 'Validate the plugin in the disposable vault; the personal Obsidian profile is not modified.'
            }
        }
        { $_ -in @('flutter','flutter-web') } {
            if ($FlutterDevice -eq 'android') {
                return [pscustomobject]@{
                    Label = 'Flutter Android app'
                    PortLabel = "Live session$modeSuffix"
                    Artifact = 'managed Flutter Android session'
                    StartOutcome = 'Managed Flutter Android session ready'
                    StartNextAction = 'Develop with live logs and reload; use the Dev shortcut to reuse this session.'
                    OpenAction = 'Restore adb reverse to the local backend ports after a cable replug.'
                    OpenNextAction = 'Validate the app, then run s stop -ProjectPath <path> when finished.'
                }
            }
            if ($FlutterDevice -eq 'windows') {
                return [pscustomobject]@{
                    Label = 'Flutter Windows app'
                    PortLabel = "Live session$modeSuffix"
                    Artifact = 'managed Flutter Windows session'
                    StartOutcome = 'Managed Flutter Windows session ready'
                    StartNextAction = 'Develop with live logs and reload; use the Dev shortcut to reuse this session.'
                    OpenAction = 'Use the managed Flutter Windows app session.'
                    OpenNextAction = 'Validate the app, then run s stop -ProjectPath <path> when finished.'
                }
            }
            return [pscustomobject]@{
                Label = 'Flutter app'
                PortLabel = "App $portValue$modeSuffix"
                Artifact = 'managed Chrome session'
                StartOutcome = 'Managed Flutter app session ready'
                StartNextAction = 'Next: run s open -ProjectPath <path> to open or focus the managed app session.'
                OpenAction = 'Open or focus the managed Chrome app session.'
                OpenNextAction = 'Validate the app, then run s stop -ProjectPath <path> when finished.'
            }
        }
        default {
            return [pscustomobject]@{
                Label = 'Web project'
                PortLabel = "URL $portValue"
                Artifact = $(if ($Port -gt 0) { "http://127.0.0.1:$Port" } else { 'local URL pending' })
                StartOutcome = $(if ($Port -gt 0) { "Local URL ready at http://127.0.0.1:$Port" } else { 'Local URL pending first start' })
                StartNextAction = 'Next: run s open -ProjectPath <path> to open the managed local URL.'
                OpenAction = 'Open the managed local URL.'
                OpenNextAction = 'Use the local project, then run s stop -ProjectPath <path> when finished.'
            }
        }
    }
}

# Flutter and Tauri record their run target separately; experience labels read either one.
function Get-SgEntryDevice([object]$Entry) {
    if (-not $Entry) { return '' }
    if ([string]$Entry.kind -eq 'tauri') { return $(if ($Entry.PSObject.Properties['tauriDevice'] -and $Entry.tauriDevice) { [string]$Entry.tauriDevice } else { '' }) }
    if ($Entry.PSObject.Properties['flutterDevice']) { return [string]$Entry.flutterDevice }
    return ''
}

# One surface runs one session per target: Tauri windows/android, Flutter chrome/web-server/windows/android,
# a single target for the other kinds. Starting a target never replaces another one implicitly.
function Get-SgDefaultSessionTarget([string]$Kind, [object]$Settings) {
    if ($Kind -eq 'tauri') { return $(if ($Settings -and $Settings.TauriDevice) { [string]$Settings.TauriDevice } else { 'windows' }) }
    if ($Kind -eq 'flutter-web') { return $(if ($Settings -and $Settings.FlutterDevice) { [string]$Settings.FlutterDevice } else { 'chrome' }) }
    if ($Kind -eq 'browser-extension') { return 'chrome' }
    if ($Kind -eq 'obsidian-plugin') { return 'obsidian' }
    return 'web'
}

function Get-SgSessionTargetFromState([string]$Kind, [object]$State) {
    if ($State -and $State.PSObject.Properties['target'] -and $State.target) { return [string]$State.target }
    if ($Kind -eq 'tauri' -and $State -and $State.PSObject.Properties['tauriDevice'] -and $State.tauriDevice) { return [string]$State.tauriDevice }
    if ($Kind -eq 'flutter-web' -and $State -and $State.PSObject.Properties['flutterDevice'] -and $State.flutterDevice) { return [string]$State.flutterDevice }
    if ($Kind -eq 'flutter-web' -and $State -and $State.PSObject.Properties['flutterDeviceId'] -and $State.flutterDeviceId) {
        # An Android device id is a serial; the other targets record their own name.
        return $(if ([string]$State.flutterDeviceId -in @('windows','chrome','web-server')) { [string]$State.flutterDeviceId } else { 'android' })
    }
    return Get-SgDefaultSessionTarget $Kind $null
}

function New-SgSessionRecord([string]$Target) {
    [pscustomobject]@{ target=$Target; status='stopped'; port=0; portRole='none'; pid=0; startTimeUtc=$null; executablePath=$null; commandSignature=$null; jobName=$null; logPath=$null; errorLogPath=$null; lastError=$null; reservationToken=$null; reservationTimeUtc=$null; startedAtUtc=$null; stoppedAtUtc=$null; lastEvent=$null }
}

# Registries written before targets existed keep their runtime state at the surface level; it becomes the
# session of the target it describes. Entries that never ran get no session.
# The session a surface-level runtime state describes, or nothing when the surface never ran.
function Test-SgSurfaceHasRun([object]$Entry) {
    $properties = $Entry.PSObject.Properties
    $pidProperty = $properties['pid']; $statusProperty = $properties['status']; $logProperty = $properties['logPath']; $launchProperty = $properties['flutterLaunchDirectory']
    return ($pidProperty -and [int]$pidProperty.Value -gt 0) -or ($statusProperty -and [string]$statusProperty.Value -notin @('','stopped','discovered')) -or ($logProperty -and $logProperty.Value) -or ($launchProperty -and $launchProperty.Value)
}

function New-SgLegacySession([object]$Entry, [switch]$Force) {
    if (-not $Force -and -not (Test-SgSurfaceHasRun $Entry)) { return $null }
    $values = [ordered]@{ target=(Get-SgSessionTargetFromState ([string]$Entry.kind) $Entry); status='stopped'; port=0; portRole='none'; pid=0; startTimeUtc=$null; executablePath=$null; commandSignature=$null; jobName=$null; logPath=$null; errorLogPath=$null; lastError=$null; reservationToken=$null; reservationTimeUtc=$null; startedAtUtc=$null; stoppedAtUtc=$null; lastEvent=$null }
    foreach ($property in $Entry.PSObject.Properties) {
        $name = $property.Name
        if ($name -ne 'target' -and $name -ne 'portRole' -and $script:SgSessionFieldSet.Contains($name)) { $values[$name] = $property.Value }
    }
    $values['portRole'] = if ([int]$values['port'] -gt 0) { 'primary' } else { 'none' }
    return [pscustomobject]$values
}

function ConvertTo-SgSessionEntry([object]$Entry, [switch]$NoAdoption) {
    if (-not $Entry) { return }
    $sessionsProperty = $Entry.PSObject.Properties['sessions']
    if (-not $sessionsProperty) {
        $session = New-SgLegacySession $Entry
        $Entry.PSObject.Properties.Add([psnoteproperty]::new('sessions', $(if ($session) { ,@($session) } else { ,@() })))
        return
    }
    $sessions = @(foreach ($item in @($sessionsProperty.Value)) { if ($null -ne $item -and $item.PSObject.Properties['target'] -and $item.target) { $item } })
    $sessionsProperty.Value = $sessions
    # Every write leaves the surface-level fields equal to the primary session. A surface copy that differs
    # was written by a pre-target writer (an older CLI still running during an update); it is adopted into
    # its target's session instead of being lost. Inside a mutation the copy lags on purpose: no adoption.
    if ($NoAdoption) { return }
    $primary = if ($sessions.Count -eq 1) { $sessions[0] } elseif ($sessions.Count -gt 1) { Select-SgPrimarySession $sessions } else { $null }
    $diverged = -not $primary -and (Test-SgSurfaceHasRun $Entry)
    if ($primary) {
        $primaryProperties = $primary.PSObject.Properties
        foreach ($field in @('status','pid','startTimeUtc','lastError','reservationToken')) {
            $surface = $Entry.PSObject.Properties[$field]
            $own = $primaryProperties[$field]
            if ($surface -and [string]$surface.Value -cne [string]$(if ($own) { $own.Value } else { $null })) { $diverged = $true; break }
        }
    }
    if (-not $diverged) { return }
    $target = Get-SgSessionTargetFromState ([string]$Entry.kind) $Entry
    $session = Get-SgEntrySession $Entry $target
    if (-not $session) { $session = New-SgLegacySession $Entry -Force; Set-SgEntrySession $Entry $session; return }
    foreach ($field in $script:SgSessionFields) {
        if ($field -in @('target','port','portRole')) { continue }
        $property = $Entry.PSObject.Properties[$field]
        if ($property) { Set-SgNoteProperty $session $field $property.Value }
    }
}

function Get-SgOptionalValue([object]$Object, [string]$Name) {
    if ($Object -and $Object.PSObject.Properties[$Name]) { return $Object.$Name }
    return $null
}

# Reconciliation reads every session on each status call; these helpers avoid pipelines and Add-Member.
function Set-SgNoteProperty([object]$Object, [string]$Name, [object]$Value) {
    $property = $Object.PSObject.Properties[$Name]
    if ($property) { $property.Value = $Value } else { $Object.PSObject.Properties.Add([psnoteproperty]::new($Name, $Value)) }
}

function Get-SgEntrySessions([object]$Entry) {
    if (-not $Entry) { return @() }
    $property = $Entry.PSObject.Properties['sessions']
    # An entry that never went through the registry reader is read as its surface-level session, unchanged.
    if (-not $property) { $legacy = New-SgLegacySession $Entry; return $(if ($legacy) { @($legacy) } else { @() }) }
    if ($null -eq $property.Value) { return @() }
    return @(foreach ($session in @($property.Value)) { if ($null -ne $session) { $session } })
}

function Get-SgEntrySession([object]$Entry, [string]$Target) {
    foreach ($session in @(Get-SgEntrySessions $Entry)) { if ([string]$session.target -eq $Target) { return $session } }
    return $null
}

function Set-SgEntrySession([object]$Entry, [object]$Session) {
    $target = [string]$Session.target
    $others = @(foreach ($existing in @(Get-SgEntrySessions $Entry)) { if ([string]$existing.target -ne $target) { $existing } })
    Set-SgNoteProperty $Entry 'sessions' (@($others) + @($Session))
}

function Copy-SgSessionFields([object]$Source, [object]$Session) {
    $targetProperties = $Session.PSObject.Properties
    foreach ($property in $Source.PSObject.Properties) {
        if (-not $script:SgSessionFieldSet.Contains($property.Name)) { continue }
        $existing = $targetProperties[$property.Name]
        if ($existing) { $existing.Value = $property.Value } else { $targetProperties.Add([psnoteproperty]::new($property.Name, $property.Value)) }
    }
}

# A session view is the surface with one session overlaid: the shape every process, readiness and stop
# helper already reads. A missing session yields a stopped view, never another target's process.
function Get-SgSessionView([object]$Entry, [object]$Session, [string]$Target = '') {
    if (-not $Session) { $Session = New-SgSessionRecord $(if ($Target) { $Target } else { Get-SgSessionTargetFromState ([string]$Entry.kind) $null }) }
    $view = $Session.PSObject.Copy()
    $viewProperties = $view.PSObject.Properties
    foreach ($property in $Entry.PSObject.Properties) {
        $name = $property.Name
        if ($name -eq 'sessions' -or $viewProperties[$name]) { continue }
        # A surface-level runtime field the session lacks belongs to another target: it is blanked.
        $value = if (-not $script:SgSessionFieldSet.Contains($name) -or $name -eq 'port') { $property.Value } elseif ($name -eq 'pid' -or $name -eq 'flutterDaemonPid') { 0 } else { $null }
        $viewProperties.Add([psnoteproperty]::new($name, $value))
    }
    return $view
}

function ConvertTo-SgSessionTicks([object]$Value) {
    if ($null -eq $Value -or [string]::IsNullOrWhiteSpace([string]$Value)) { return [long]0 }
    try { return [long](ConvertTo-SgUtcStartTicks $Value) } catch { return [long]0 }
}

function Get-SgSessionRecency([object]$Session) {
    $ticks = [long]0
    foreach ($field in @('startedAtUtc','stoppedAtUtc','reservationTimeUtc','startTimeUtc')) {
        $property = $Session.PSObject.Properties[$field]
        if ($property -and $property.Value) { $ticks = [Math]::Max($ticks, (ConvertTo-SgSessionTicks $property.Value)) }
    }
    return $ticks
}

function Get-SgSessionStatusRank([object]$Session) {
    switch ([string]$Session.status) { 'running' { 0 } 'starting' { 1 } 'reserved' { 1 } 'error' { 2 } default { 3 } }
}

function Select-SgPrimarySession([object[]]$Sessions) {
    $candidates = @(foreach ($session in @($Sessions)) { if ($null -ne $session) { $session } })
    if ($candidates.Count -le 1) { return $(if ($candidates.Count -eq 1) { $candidates[0] } else { $null }) }
    $best = $null; $bestRank = [int]::MaxValue; $bestRecency = [long]-1
    foreach ($session in $candidates) {
        if ($null -eq $session) { continue }
        $rank = Get-SgSessionStatusRank $session
        $recency = Get-SgSessionRecency $session
        if ($rank -lt $bestRank -or ($rank -eq $bestRank -and $recency -gt $bestRecency)) { $best = $session; $bestRank = $rank; $bestRecency = $recency }
    }
    return $best
}

function Update-SgSurfaceProjection([object]$Entry) {
    ConvertTo-SgSessionEntry $Entry -NoAdoption
    $sessions = @($Entry.sessions)
    $primary = if ($sessions.Count -eq 1) { $sessions[0] } else { Select-SgPrimarySession $sessions }
    if (-not $primary) { return }
    $roleProperty = $primary.PSObject.Properties['portRole']
    $role = if ($roleProperty) { [string]$roleProperty.Value } else { '' }
    $surfaceProperties = $Entry.PSObject.Properties
    foreach ($property in $primary.PSObject.Properties) {
        # The surface port is its persistent preference: secondary, shared and no-port sessions never move it.
        if ($property.Name -eq 'port' -and ([int]$property.Value -le 0 -or $role -notin @('','primary'))) { continue }
        $existing = $surfaceProperties[$property.Name]
        if ($existing) { $existing.Value = $property.Value } else { $surfaceProperties.Add([psnoteproperty]::new($property.Name, $property.Value)) }
    }
}

function Test-SgReservationFresh([object]$State, [int]$Minutes = 5, [hashtable]$SnapshotByPid = $null) {
    if (-not $State -or -not $State.PSObject.Properties['reservationTimeUtc'] -or -not $State.reservationTimeUtc) { return $false }
    # Dependency setup can outlast the grace period before any server PID exists.
    # PID plus start time proves that the CLI that reserved this target still owns the launch.
    $owner = Get-SgOptionalValue $State 'reservationOwner'
    if ($owner -and (Get-SgOptionalValue $State 'reservationToken') -and (Get-SgOptionalValue $owner 'startTimeUtc')) {
        try { if (Test-SgProcessIdentity $owner $SnapshotByPid) { return $true } } catch { }
    }
    try { return (([datetime]::UtcNow - [datetime]::Parse([string]$State.reservationTimeUtc).ToUniversalTime()).TotalMinutes -lt $Minutes) } catch { return $false }
}

function Test-SgSessionLive([object]$Entry, [object]$Session, [hashtable]$SnapshotByPid = $null) {
    if (-not $Session) { return $false }
    if ([int]$Session.pid -gt 0 -and (Test-SgProcessIdentity (Get-SgSessionView $Entry $Session) $SnapshotByPid)) { return $true }
    return [string]$Session.status -in @('reserved','starting') -and (Test-SgReservationFresh $Session -SnapshotByPid $SnapshotByPid)
}

function Get-SgLiveSessions([object]$Entry) {
    return @(Get-SgEntrySessions $Entry | Where-Object { Test-SgSessionLive $Entry $_ })
}

# The session a start without an explicit target reuses: the live one, else (Flutter only, when
# .shipglows.env declares no device) the most recently used target, so a session that ended in
# error comes back on its own device instead of the built-in default.
function Select-SgReusableSession([object]$Entry, [object]$Settings) {
    if (-not $Entry) { return $null }
    $live = Select-SgPrimarySession @(Get-SgLiveSessions $Entry)
    if ($live -or [string]$Entry.kind -ne 'flutter-web' -or ($Settings -and (Get-SgOptionalValue $Settings 'FlutterDeviceDeclared'))) { return $live }
    $best = $null; $bestRecency = [long]0
    foreach ($session in @(Get-SgEntrySessions $Entry)) { $recency = Get-SgSessionRecency $session; if ($recency -gt $bestRecency) { $best = $session; $bestRecency = $recency } }
    return $best
}

# The target a start request addresses: the explicit device, else the live target it reuses, else the default.
function Resolve-SgStartTarget([object]$Config, [string]$ProjectPath, [string]$FlutterDevice = '', [string]$TauriDevice = '') {
    if ($TauriDevice) { return $TauriDevice }
    if ($FlutterDevice) { return $FlutterDevice }
    $entry = @((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $ProjectPath }) | Select-Object -First 1
    try {
        $settings = Get-SgRuntimeSettings $ProjectPath
        $reused = Select-SgReusableSession $entry $settings
        if ($reused) { return [string]$reused.target }
        $kind = if ($entry) { [string]$entry.kind } else { Get-SgProjectKind $ProjectPath }
        return Get-SgDefaultSessionTarget $kind $settings
    } catch { return 'default' }
}

function Get-SgSessionDependents([object]$Entry, [string]$Target) {
    return @(Get-SgEntrySessions $Entry | Where-Object { [string]$_.target -ne $Target -and $_.PSObject.Properties['frontendOwner'] -and [string]$_.frontendOwner -eq $Target })
}

function Get-SgSessionDigest([string]$Text) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text)))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Get-SgSessionMutexName([object]$Config, [string]$ProjectPath, [string]$Target) {
    return 'Local\ShipGlowsTarget-' + (Get-SgSessionDigest ($Config.RegistryPath + '|' + $ProjectPath.ToLowerInvariant() + '|' + $Target.ToLowerInvariant()))
}

# The holder of a target lock records itself, as the registry lock holder does, so a refused start can name it.
function Get-SgSessionMutexOwnerPath([object]$Config, [string]$ProjectPath, [string]$Target) {
    return Join-Path $Config.RuntimeDirectory ('target-' + (Get-SgSessionDigest ($Config.RegistryPath + '|' + $ProjectPath.ToLowerInvariant() + '|' + $Target.ToLowerInvariant())) + '.lock.owner.json')
}

function Get-SgMutexBusyDetail([string]$OwnerPath) {
    if (-not $OwnerPath) { return '' }
    $owner = $null
    try { $owner = [IO.File]::ReadAllText($OwnerPath) | ConvertFrom-Json -ErrorAction Stop } catch { $owner = $null }
    if (-not $owner -or -not $owner.PSObject.Properties['pid']) { return ' Its holder did not record itself (older ShipGlows CLI or external process).' }
    $detail = "pid $([int]$owner.pid), command: $([string]$owner.command), since $([string]$owner.acquiredAtUtc)"
    if (-not (Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue)) { return " The last recorded holder has exited ($detail)." }
    return " Held by $detail."
}

function Write-SgMutexOwner([string]$OwnerPath) {
    # Diagnostics must never fail the locked operation.
    try {
        $command = Protect-SgDiagnosticText ((@([Environment]::GetCommandLineArgs()) -join ' '))
        if ($command.Length -gt 300) { $command = $command.Substring(0, 300) + '...' }
        $owner = [pscustomobject]@{ pid=$PID; command=$command; acquiredAtUtc=[DateTime]::UtcNow.ToString('o') }
        [IO.File]::WriteAllText($OwnerPath, ($owner | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
    } catch { }
}

function Invoke-SgNamedMutex([string]$SgMutexName, [string]$SgMutexBusyMessage, [scriptblock]$SgMutexAction, [int]$SgMutexTimeoutMilliseconds = 30000, [string]$SgMutexOwnerPath = '') {
    $sgMutex = New-Object Threading.Mutex($false, $SgMutexName)
    $sgMutexLocked = $false
    try {
        try { $sgMutexLocked = $sgMutex.WaitOne($SgMutexTimeoutMilliseconds) } catch [Threading.AbandonedMutexException] { $sgMutexLocked = $true }
        if (-not $sgMutexLocked) { throw ($SgMutexBusyMessage + (Get-SgMutexBusyDetail $SgMutexOwnerPath)) }
        if ($SgMutexOwnerPath) { Write-SgMutexOwner $SgMutexOwnerPath }
        return & $SgMutexAction
    } finally {
        if ($sgMutexLocked) {
            if ($SgMutexOwnerPath) { try { [IO.File]::Delete($SgMutexOwnerPath) } catch { } }
            $sgMutex.ReleaseMutex()
        }
        $sgMutex.Dispose()
    }
}

# Each launch writes its own stdout/stderr/setup logs under <surface>\<target>\<launch>; older launches of the
# same target are pruned beyond the retention count, so concurrent targets never overwrite each other.
function New-SgSessionLogDirectory([object]$Config, [object]$Entry, [string]$Target, [string]$Token) {
    if ($Target -notmatch '^[a-z0-9-]{1,32}$') { throw "Invalid session target name: $Target" }
    $targetRoot = Join-Path (Join-Path $Config.LogDirectory (Get-SgProjectLogKey $Entry)) $Target
    Ensure-SgDirectory $targetRoot
    $directory = Join-Path $targetRoot ('{0}-{1}' -f (Get-Date).ToString('yyyyMMdd-HHmmss'), $Token.Substring(0, 8))
    Ensure-SgDirectory $directory
    $expired = @(Get-ChildItem -LiteralPath $targetRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d{8}-\d{6}-[a-f0-9]{8}$' -and $_.FullName -ne $directory } | Sort-Object -Property CreationTimeUtc -Descending | Select-Object -Skip ([Math]::Max(0, $script:SgSessionLogRetention - 1)))
    foreach ($item in $expired) { Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    return $directory
}

function Format-SgSessionTime([object]$Value) {
    $ticks = ConvertTo-SgSessionTicks $Value
    if ($ticks -le 0) { return '' }
    $local = ([datetime]::new($ticks, [DateTimeKind]::Utc)).ToLocalTime()
    if ($local.Date -eq (Get-Date).Date) { return $local.ToString('HH:mm:ss') }
    return $local.ToString('yyyy-MM-dd HH:mm')
}

function Get-SgSessionPortLabel([object]$Session) {
    $port = [int]$Session.port
    if ($port -le 0 -or [string](Get-SgOptionalValue $Session 'portRole') -eq 'none') { return 'no port' }
    $mode = if ($Session.PSObject.Properties['frontendMode']) { [string]$Session.frontendMode } else { '' }
    if ($mode -eq 'shared') { return ":$port shared frontend of $([string]$Session.frontendOwner)" }
    if ($Session.PSObject.Properties['portRole'] -and [string]$Session.portRole -eq 'secondary') { return ":$port own (secondary port)" }
    return ":$port"
}

# One line per target: what runs, where, since when, and the last lifecycle event of stopped targets.
function Format-SgSessionStatusLines([object]$Entry) {
    $lines = @()
    foreach ($session in @(Get-SgEntrySessions $Entry | Sort-Object -Property @{Expression={ Get-SgSessionStatusRank $_ }}, @{Expression={ [string]$_.target }})) {
        $status = if ($session.status) { [string]$session.status } else { 'stopped' }
        $parts = @(('{0,-10} {1,-8}' -f [string]$session.target, $status))
        if ($status -in @('reserved','starting','running','error')) {
            $parts += Get-SgSessionPortLabel $session
            $since = Format-SgSessionTime $(if ($session.PSObject.Properties['startedAtUtc'] -and $session.startedAtUtc) { $session.startedAtUtc } else { $session.startTimeUtc })
            if ($since) { $parts += "since $since" }
            if ([int]$session.pid -gt 0) { $parts += "pid $([int]$session.pid)" }
            $device = if ($session.PSObject.Properties['tauriDeviceId'] -and $session.tauriDeviceId) { [string]$session.tauriDeviceId } elseif ($session.PSObject.Properties['flutterDeviceId'] -and $session.flutterDeviceId -and [string]$session.flutterDeviceId -ne [string]$session.target) { [string]$session.flutterDeviceId } else { '' }
            if ($device) { $parts += "device $device" }
            if ($status -eq 'error' -and $session.lastError) { $parts += [string]$session.lastError }
        } else {
            $stopped = Format-SgSessionTime $(if ($session.PSObject.Properties['stoppedAtUtc']) { $session.stoppedAtUtc } else { $null })
            if ($stopped) { $parts += "at $stopped" }
        }
        if ($session.PSObject.Properties['lastEvent'] -and $session.lastEvent) { $parts += [string]$session.lastEvent }
        $logs = Get-SgSessionLogFiles $session
        if ($logs.Directory) { $parts += "logs $($logs.Directory)" }
        $lines += ($parts -join ' | ')
        if ($status -eq 'running') {
            if ($session.PSObject.Properties['vmServiceUri'] -and $session.vmServiceUri) { $lines += "  VM service  $([string]$session.vmServiceUri)" }
            if ($session.PSObject.Properties['devToolsUri'] -and $session.devToolsUri) { $lines += "  DevTools    $([string]$session.devToolsUri)" }
        }
    }
    return $lines
}

function Format-SgProjectStatus([object]$Entry) {
    if (-not $Entry) { return 'unknown project' }
    $activeSessions = @(Get-SgEntrySessions $Entry | Where-Object { [string]$_.status -in @('reserved','starting','running') })
    if ($activeSessions.Count -gt 1) {
        $kind = [string]$Entry.kind
        $status = [string](Select-SgPrimarySession $activeSessions).status
        $labels = @($activeSessions | Sort-Object -Property @{Expression={ [string]$_.target }} | ForEach-Object {
            $experience = Get-SgProjectExperience $kind ([int]$_.port) ([string]$_.target) $((@($(if ($_.PSObject.Properties['flutterMode']) { [string]$_.flutterMode }), $(if (($_.PSObject.Properties['flutterEnvironment'] -and [string]$_.flutterEnvironment -eq 'prd') -or ($_.PSObject.Properties['tauriEnvironment'] -and [string]$_.tauriEnvironment -eq 'prd')) { 'prd backend' })) | Where-Object { $_ }) -join ' | ') ([string]$Entry.path)
            "$($experience.Label) $(Get-SgSessionPortLabel $_)"
        })
        return "$status | $($labels -join ' + ')"
    }
    $kind = if ($Entry.PSObject.Properties['kind'] -and $Entry.kind) { [string]$Entry.kind } else { 'unknown' }
    $port = if ($Entry.PSObject.Properties['port']) { [int]$Entry.port } else { 0 }
    $status = if ($Entry.PSObject.Properties['status'] -and $Entry.status) { [string]$Entry.status } else { 'discovered' }
    if ($activeSessions.Count -eq 0 -and (Test-SgProjectSurfaceMissing $Entry)) { $status = 'missing' }
    $flutterDevice = Get-SgEntryDevice $Entry
    $flutterMode = if ($kind -in @('flutter','flutter-web') -and $Entry.PSObject.Properties['flutterMode']) { [string]$Entry.flutterMode } else { '' }
    $projectPath = if ($Entry.PSObject.Properties['path'] -and $Entry.path) { [string]$Entry.path } else { '' }
    $experience = Get-SgProjectExperience $kind $port $flutterDevice $flutterMode $projectPath
    if ($kind -eq 'obsidian-plugin') {
        $surfaceState = if ($Entry.PSObject.Properties['surfaceState'] -and $Entry.surfaceState) { [string]$Entry.surfaceState } else { 'detected' }
        $validationState = if ($Entry.PSObject.Properties['validationState'] -and $Entry.validationState) { [string]$Entry.validationState } else { 'validation-unavailable' }
        return "$status | $($experience.Label) | $surfaceState | $validationState | $($experience.Artifact)"
    }
    $artifact = if ($kind -in @('browser-extension','obsidian-plugin')) { " | $($experience.Artifact)" } else { '' }
    return "$status | $($experience.Label) | $($experience.PortLabel)$artifact"
}

function Get-SgProjectDescriptors([string]$ProjectPath) {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    $candidates = @()
    $queue = New-Object System.Collections.Generic.Queue[object]
    [void]$queue.Enqueue([pscustomobject]@{ Path = $root; Depth = 0 })
    # Generated, vendored and public folders are never surfaces (skills/references/project-tree-model.md).
    while ($queue.Count -gt 0) {
        $item = $queue.Dequeue()
        try {
            $kind = Get-SgProjectKind ([string]$item.Path)
            $candidates += [pscustomobject]@{ RootPath = $root; LaunchPath = [string]$item.Path; Kind = $kind; Depth = [int]$item.Depth }
        } catch {
            if ($_.Exception.Message -notlike 'Unsupported or ambiguous project.*') { throw }
        }
        if ([int]$item.Depth -ge 3) { continue }
        foreach ($dir in @(Get-ChildItem -LiteralPath ([string]$item.Path) -Directory -Force -ErrorAction SilentlyContinue)) {
            if ($script:SgPruneDirs.Contains($dir.Name)) { continue }
            if ($dir.Name -match '^\.' ) { continue }
            if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            [void]$queue.Enqueue([pscustomobject]@{ Path = $dir.FullName; Depth = ([int]$item.Depth + 1) })
        }
    }
    $selected = @($candidates | Sort-Object -Property Depth,LaunchPath)
    if ($selected.Count -eq 0) { throw "No supported Windows launch target was detected at or below: $root" }
    return $selected
}

function Get-SgProjectDescriptor([string]$ProjectPath) {
    $descriptors = @(Get-SgProjectDescriptors $ProjectPath)
    if ($descriptors.Count -gt 1) { throw "Multiple runnable surfaces were detected. Choose one surface instead of the monorepo root: $ProjectPath" }
    return $descriptors[0]
}

# Log folder per project path: display names such as "site" repeat across monorepos.
function Get-SgProjectLogKey([object]$Entry) {
    $name = [string]$Entry.name
    if ([string]::IsNullOrWhiteSpace($name)) { $name = 'project' }
    $safeName = ($name -replace '[^A-Za-z0-9._-]', '-').Trim('-')
    if (-not $safeName) { $safeName = 'project' }
    $normalizedPath = [IO.Path]::GetFullPath([string]$Entry.path).TrimEnd('\','/').ToLowerInvariant()
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $digest = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($normalizedPath)) } finally { $sha.Dispose() }
    $hash = ([BitConverter]::ToString($digest, 0, 4) -replace '-', '').ToLowerInvariant()
    return "$safeName-$hash"
}

function Get-SgRuntimeSettings([string]$ProjectPath) {
    $defaultFlutterDevice = if (Test-Path -LiteralPath (Join-Path $ProjectPath 'windows') -PathType Container) { 'windows' } else { 'chrome' }
    $settings = [pscustomobject]@{ Port = 0; AutoRepair = $true; FlutterDevice = $defaultFlutterDevice; FlutterDeviceDeclared = $false; FlutterDeviceId = $null; FlutterMode = 'debug'; FlutterEnvironment = 'dev'; TauriEnvironment = 'dev'; TauriDevice = 'windows'; TauriDeviceId = $null; DartDefineFile = $null; ObsidianVault = $null; ObsidianSyncMode = 'copy'; ReadyTimeoutSeconds = 0 }
    $file = Join-Path $ProjectPath '.shipglows.env'
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return $settings }
    foreach ($rawLine in @(Get-Content -LiteralPath $file)) {
        $line = ([string]$rawLine).Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        if ($line -match '^SHIPGLOWS_ENV_PORT=(.+)$') {
            $value = $Matches[1].Trim()
            if ($value -notmatch '^\d+$' -or [int]$value -lt 1024 -or [int]$value -gt 65535) { throw "Invalid SHIPGLOWS_ENV_PORT in $file; expected a port between 1024 and 65535." }
            $settings.Port = [int]$value
        } elseif ($line -match '^SHIPGLOWS_READY_TIMEOUT_SECONDS=(.+)$') {
            $value = $Matches[1].Trim()
            if ($value -notmatch '^\d+$' -or [int]$value -lt 30 -or [int]$value -gt 1800) { throw "Invalid SHIPGLOWS_READY_TIMEOUT_SECONDS in $file; expected seconds between 30 and 1800." }
            $settings.ReadyTimeoutSeconds = [int]$value
        } elseif ($line -match '^SHIPGLOWS_AUTO_REPAIR=(true|false)$') {
            $settings.AutoRepair = $Matches[1] -eq 'true'
        } elseif ($line -match '^SHIPGLOWS_FLUTTER_DEVICE=(windows|android|chrome|web-server)$') {
            $settings.FlutterDevice = $Matches[1]; $settings.FlutterDeviceDeclared = $true
        } elseif ($line -match '^SHIPGLOWS_FLUTTER_DEVICE_ID=([A-Za-z0-9._:-]{1,128})$') {
            $settings.FlutterDeviceId = $Matches[1]
        } elseif ($line -match '^SHIPGLOWS_FLUTTER_MODE=(debug|profile)$') {
            $settings.FlutterMode = $Matches[1]
        } elseif ($line -match '^SHIPGLOWS_TAURI_DEVICE=(windows|android)$') {
            $settings.TauriDevice = $Matches[1]
        } elseif ($line -match '^SHIPGLOWS_TAURI_DEVICE_ID=([A-Za-z0-9._:-]{1,128})$') {
            $settings.TauriDeviceId = $Matches[1]
        } elseif ($line -match '^SHIPGLOWS_DART_DEFINE_FILE=(.+)$') {
            # A declared recipe replaces legacy per-checkout generated config.
            if (Test-Path -LiteralPath (Join-Path $ProjectPath '.shipglows.flutter.json') -PathType Leaf) { continue }
            $relative = $Matches[1].Trim()
            if ([IO.Path]::IsPathRooted($relative)) { throw "SHIPGLOWS_DART_DEFINE_FILE in $file must be relative to the project." }
            $resolved = [IO.Path]::GetFullPath((Join-Path $ProjectPath $relative))
            $root = [IO.Path]::GetFullPath($ProjectPath).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
            if (-not $resolved.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $resolved -PathType Leaf)) { throw "SHIPGLOWS_DART_DEFINE_FILE in $file must resolve to an existing file inside the project." }
            $settings.DartDefineFile = $resolved
        } elseif ($line -match '^SHIPGLOWS_OBSIDIAN_VAULT=(.+)$') {
            $declared = [Environment]::ExpandEnvironmentVariables($Matches[1].Trim())
            if (-not [IO.Path]::IsPathRooted($declared)) { throw "SHIPGLOWS_OBSIDIAN_VAULT in $file must be an absolute path to one explicit vault." }
            $settings.ObsidianVault = [IO.Path]::GetFullPath($declared).TrimEnd('\','/')
        } elseif ($line -eq 'SHIPGLOWS_OBSIDIAN_SYNC_MODE=copy') {
            $settings.ObsidianSyncMode = 'copy'
        } else {
            throw "Unsupported line in ${file}: $line. Allowed keys: SHIPGLOWS_ENV_PORT, SHIPGLOWS_READY_TIMEOUT_SECONDS, SHIPGLOWS_AUTO_REPAIR, SHIPGLOWS_FLUTTER_DEVICE, SHIPGLOWS_FLUTTER_DEVICE_ID, SHIPGLOWS_FLUTTER_MODE, SHIPGLOWS_TAURI_DEVICE, SHIPGLOWS_TAURI_DEVICE_ID, SHIPGLOWS_DART_DEFINE_FILE, SHIPGLOWS_OBSIDIAN_VAULT, and SHIPGLOWS_OBSIDIAN_SYNC_MODE=copy."
        }
    }
    return $settings
}

function Get-SgBackendPortRange([object]$Config) {
    $start = if ($Config -and $Config.PSObject.Properties['BackendPortStart'] -and [int]$Config.BackendPortStart -gt 0) { [int]$Config.BackendPortStart } else { $script:DefaultBackendPortStart }
    $end = if ($Config -and $Config.PSObject.Properties['BackendPortEnd'] -and [int]$Config.BackendPortEnd -gt 0) { [int]$Config.BackendPortEnd } else { $script:DefaultBackendPortEnd }
    return @($start..$end)
}

function Get-SgEntryBackendPorts([object]$Entry) {
    $ports = New-Object 'System.Collections.Generic.List[int]'
    if ($null -eq $Entry) { return @() }
    $backend = Get-SgOptionalValue $Entry 'backend'
    if ($backend -and [string](Get-SgOptionalValue $backend 'mode') -eq 'local') {
        $recordedPort = Get-SgOptionalValue $backend 'port'
        if ($null -ne $recordedPort -and [int]$recordedPort -gt 0) { $ports.Add([int]$recordedPort) }
        $extraPorts = Get-SgOptionalValue $backend 'extraPorts'
        if ($null -ne $extraPorts) {
            foreach ($extra in @($extraPorts)) {
                if ($null -ne $extra -and [int]$extra -gt 0) { $ports.Add([int]$extra) }
            }
        }
    }
    if ($ports.Count -eq 0) {
        $projectPath = [string](Get-SgOptionalValue $Entry 'path')
        if ($projectPath) {
            try {
                $manifestPath = Join-Path $projectPath '.shipglows.backend.json'
                if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
                    $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json -ErrorAction Stop
                    if ([string]$manifest.mode -eq 'local' -and $manifest.readiness -and $manifest.readiness.url) {
                        $uri = $null
                        if ([uri]::TryCreate([string]$manifest.readiness.url, [UriKind]::Absolute, [ref]$uri) -and $uri.Scheme -in @('http','https') -and $uri.IsLoopback -and -not $uri.IsDefaultPort -and $uri.Port -gt 0) {
                            $ports.Add([int]$uri.Port)
                        }
                    }
                }
            } catch { }
        }
    }
    return @($ports | Sort-Object -Unique)
}

# Ports held by other surfaces (their persistent port, local backend ports and active sessions) and by the owner's other targets.
function Get-SgReservedPorts([object[]]$Projects, [string]$OwnerPath = '', [string]$OwnerTarget = '', [switch]$VerifySiblings) {
    $ports = New-Object 'System.Collections.Generic.List[int]'
    foreach ($project in @($Projects)) {
        $own = $OwnerPath -and [string]$project.path -eq $OwnerPath
        if (-not $own -and $project.PSObject.Properties['port'] -and [int]$project.port -gt 0) { $ports.Add([int]$project.port) }
        if (-not $own) {
            foreach ($backendPort in @(Get-SgEntryBackendPorts $project)) {
                if ($backendPort -gt 0) { $ports.Add($backendPort) }
            }
        }
        foreach ($session in @(Get-SgEntrySessions $project)) {
            if ([string]$session.status -notin @('reserved','starting','running')) { continue }
            if ($own -and $OwnerTarget -and [string]$session.target -eq $OwnerTarget) { continue }
            if ($own -and $VerifySiblings -and -not (Test-SgSessionLive $project $session)) { continue }
            # The hidden Flutter web server behind an API proxy holds its own port.
            $flutterWebPort = [int](Get-SgOptionalValue $session 'flutterWebPort')
            if ($flutterWebPort -gt 0) { $ports.Add($flutterWebPort) }
            if ([int]$session.port -le 0 -or [string](Get-SgOptionalValue $session 'portRole') -eq 'none') { continue }
            $ports.Add([int]$session.port)
        }
    }
    return @($ports | Sort-Object -Unique)
}

function Get-SgFreePort([object]$Config, [int]$RequestedPort = 0, [string]$OwnerPath = '', [string]$OwnerTarget = '') {
    $reserved = @(Get-SgReservedPorts (Read-SgRegistry $Config).projects $OwnerPath $OwnerTarget)
    $candidates = if ($RequestedPort -gt 0) { @($RequestedPort) } else { $Config.PortStart..$Config.PortEnd }
    foreach ($port in $candidates) {
        if ($reserved -contains $port) { continue }
        if (Test-SgPortAllocatable $port) { return $port }
    }
    throw "No free localhost port is available in the requested range."
}

# A web surface with API routes has an api/ directory, or vercel.json declaring functions.
function Test-SgApiSurface([string]$LaunchPath) {
    if (Test-Path -LiteralPath (Join-Path $LaunchPath 'api') -PathType Container) { return $true }
    $vercel = Join-Path $LaunchPath 'vercel.json'
    if (-not (Test-Path -LiteralPath $vercel -PathType Leaf)) { return $false }
    try { return [bool]((Get-Content -LiteralPath $vercel -Raw | ConvertFrom-Json).PSObject.Properties['functions']) } catch { return $false }
}

# The Flutter web server behind the API proxy listens on a free port other than the public one.
function Get-SgApiFlutterPort([object]$Config, [int]$ProxyPort) {
    $reserved = @(Get-SgReservedPorts (Read-SgRegistry $Config).projects)
    foreach ($candidate in $Config.PortStart..$Config.PortEnd) {
        if ($candidate -eq $ProxyPort -or $reserved -contains $candidate) { continue }
        if (Test-SgPortAllocatable $candidate) { return $candidate }
    }
    throw 'No free localhost port is available for the Flutter web server behind the API proxy.'
}

# Windows (Hyper-V, WSL, Docker, WinNAT) reserves TCP port ranges that no process can bind, even though
# nothing listens there. The ranges change across reboots, so they are read live and cached for a few seconds.
$script:SgExcludedPortCache = $null
$script:SgExcludedPortCacheTicks = 0
function Get-SgExcludedPortRanges([switch]$Refresh) {
    $now = [Environment]::TickCount64
    if (-not $Refresh -and $null -ne $script:SgExcludedPortCache -and ($now - $script:SgExcludedPortCacheTicks) -lt 5000) { return @($script:SgExcludedPortCache) }
    $ranges = New-Object 'System.Collections.Generic.List[object]'
    try {
        # Locale-independent: only the lines made of two integers are range rows.
        foreach ($line in @(& netsh.exe int ipv4 show excludedportrange protocol=tcp 2>$null)) {
            if ([string]$line -match '^\s*(\d+)\s+(\d+)\s*\*?\s*$') {
                $ranges.Add([pscustomobject]@{ Start = [int]$Matches[1]; End = [int]$Matches[2] })
            }
        }
    } catch { $ranges.Clear() }
    $script:SgExcludedPortCache = $ranges.ToArray()
    $script:SgExcludedPortCacheTicks = $now
    return @($script:SgExcludedPortCache)
}

# Windows hands out ephemeral ports (any bind to port 0: Dart DDS, Flutter debug services, browsers)
# from its dynamic TCP range. The default is 49152-65535; some software lowers it (seen: 1024-15000),
# which lets those processes take managed ports. Locale-independent: the two "label : number" lines
# are the start port then the number of ports.
$script:SgDynamicPortFix = 'netsh int ipv4 set dynamicport tcp start=49152 num=16384; netsh int ipv6 set dynamicport tcp start=49152 num=16384'
function ConvertFrom-SgDynamicPortOutput([string[]]$Lines) {
    $numbers = @(@($Lines) | ForEach-Object { if ([string]$_ -match ':\s*(\d+)\s*$') { [int]$Matches[1] } })
    if ($numbers.Count -lt 2 -or $numbers[1] -le 0) { return $null }
    return [pscustomobject]@{ Start = $numbers[0]; Count = $numbers[1]; End = $numbers[0] + $numbers[1] - 1 }
}

$script:SgDynamicPortCache = $null
$script:SgDynamicPortCacheTicks = 0
function Get-SgDynamicPortRange([switch]$Refresh) {
    $now = [Environment]::TickCount64
    if (-not $Refresh -and $script:SgDynamicPortCacheTicks -ne 0 -and ($now - $script:SgDynamicPortCacheTicks) -lt 5000) { return $script:SgDynamicPortCache }
    $range = $null
    try { $range = ConvertFrom-SgDynamicPortOutput @(& netsh.exe int ipv4 show dynamicport tcp 2>$null) } catch { $range = $null }
    $script:SgDynamicPortCache = $range
    $script:SgDynamicPortCacheTicks = $now
    return $range
}

# The part of the managed range that Windows may hand out as ephemeral ports, with the elevated fix; or $null.
function Get-SgDynamicPortOverlap([int]$PortStart, [int]$PortEnd, [object]$Range) {
    if ($null -eq $Range -or $Range.End -lt $PortStart -or $Range.Start -gt $PortEnd) { return $null }
    return [pscustomobject]@{ Start = [Math]::Max($PortStart, $Range.Start); End = [Math]::Min($PortEnd, $Range.End); DynamicStart = $Range.Start; DynamicEnd = $Range.End; Command = $script:SgDynamicPortFix }
}

# Explains a busy port that Windows can give to any program as an ephemeral port; '' otherwise.
function Get-SgDynamicPortHint([int]$Port) {
    $range = Get-SgDynamicPortRange
    if ($null -eq $range -or $Port -lt $range.Start -or $Port -gt $range.End) { return '' }
    return " Port $Port is inside the Windows dynamic TCP port range $($range.Start)-$($range.End), so any program binding port 0 (Dart DDS, Flutter debug services) can take it; restore the Windows default from an elevated PowerShell with: $($script:SgDynamicPortFix)"
}

# The Windows-excluded range containing the port, or $null.
function Get-SgPortExclusion([int]$Port) {
    foreach ($range in @(Get-SgExcludedPortRanges)) { if ($Port -ge $range.Start -and $Port -le $range.End) { return $range } }
    return $null
}

# Registered ports (surface and sessions) that Windows currently refuses to bind.
function Get-SgPortExclusionReport([object]$Config) {
    $ranges = @(Get-SgExcludedPortRanges -Refresh)
    $affected = New-Object 'System.Collections.Generic.List[object]'
    foreach ($project in @((Read-SgRegistry $Config).projects)) {
        $ports = @()
        if ($project.PSObject.Properties['port'] -and [int]$project.port -gt 0) { $ports += [int]$project.port }
        foreach ($session in @(Get-SgEntrySessions $project)) { if ([int]$session.port -gt 0) { $ports += [int]$session.port } }
        foreach ($port in @($ports | Sort-Object -Unique)) {
            $range = Get-SgPortExclusion $port
            if ($range) { $affected.Add([pscustomobject]@{ Name = [string]$project.name; Path = [string]$project.path; Port = $port; Range = "$($range.Start)-$($range.End)"; Status = [string]$project.status }) }
        }
    }
    $dynamic = Get-SgDynamicPortRange -Refresh
    return [pscustomobject]@{ Ranges = $ranges; Affected = $affected.ToArray(); PortStart = $Config.PortStart; PortEnd = $Config.PortEnd; DynamicRange = $dynamic; DynamicOverlap = (Get-SgDynamicPortOverlap $Config.PortStart $Config.PortEnd $dynamic) }
}

# True when nothing accepts connections on the port. Get-NetTCPConnection can miss live
# listeners (seen with a Flutter web server on 127.0.0.1), so a short loopback connect
# confirms; the timeout avoids the Windows retry delay on a refused localhost connect.
function Test-SgPortAvailable([int]$Port) {
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1) { return $false }
    }
    $tcp = New-Object Net.Sockets.TcpClient
    try {
        $pending = $tcp.ConnectAsync([Net.IPAddress]::Loopback, $Port)
        return -not ($pending.Wait(250) -and $tcp.Connected)
    } catch {
        return $true
    } finally {
        $tcp.Dispose()
    }
}

# Allocation also needs the loopback address to be bindable: a socket that already uses the
# port (for example an outbound connection given it as an ephemeral port) accepts no
# connection but still makes the dev server's listen fail. Bind only: no listen, no firewall prompt.
function Test-SgPortAllocatable([int]$Port) {
    if (Get-SgPortExclusion $Port) { return $false }
    if (-not (Test-SgPortAvailable $Port)) { return $false }
    $socket = New-Object Net.Sockets.Socket ([Net.Sockets.AddressFamily]::InterNetwork), ([Net.Sockets.SocketType]::Stream), ([Net.Sockets.ProtocolType]::Tcp)
    try {
        $socket.Bind((New-Object Net.IPEndPoint ([Net.IPAddress]::Loopback), $Port))
        return $true
    } catch {
        return $false
    } finally {
        $socket.Dispose()
    }
}

# A restarted surface releases its own port asynchronously (old process exiting, bundler relaunching).
# Wait a bounded time until the port is allocatable again. Runs outside the registry lock; it never
# reuses a port, it only delays the reservation until the previous owner has let go.
$script:SgPortReleaseTimeoutMs = 10000
$script:SgPortReleaseIntervalMs = 250
function Wait-SgPortReleased([int]$Port) {
    $deadline = [DateTime]::UtcNow.AddMilliseconds($script:SgPortReleaseTimeoutMs)
    while ($true) {
        if (Test-SgPortAllocatable $Port) { return $true }
        if ([DateTime]::UtcNow -ge $deadline) { return $false }
        Start-Sleep -Milliseconds $script:SgPortReleaseIntervalMs
    }
}

# Best-effort description of the process listening on a port, for error messages.
function Get-SgPortHolderLabel([int]$Port) {
    try {
        $ownerPid = 0
        $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($listener) { $ownerPid = [int]$listener.OwningProcess }
        else {
            # Get-NetTCPConnection can miss live listeners; netstat sees them.
            $line = @(& netstat.exe -ano -p TCP 2>$null | Where-Object { $_ -match "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+\d+\s*$" }) | Select-Object -First 1
            if ($line -and $line -match '(\d+)\s*$') { $ownerPid = [int]$Matches[1] }
        }
        if ($ownerPid -le 0) { return '' }
        $process = Get-Process -Id $ownerPid -ErrorAction SilentlyContinue
        if (-not $process) { return " (held by a process no longer running, pid $ownerPid)" }
        $details = "pid $ownerPid"
        try { $details += ", started $($process.StartTime.ToUniversalTime().ToString('o'))" } catch { }
        try {
            $commandLine = Protect-SgDiagnosticText ([string](Get-CimInstance Win32_Process -Filter "ProcessId=$ownerPid" -ErrorAction Stop).CommandLine)
            if ($commandLine.Length -gt 200) { $commandLine = $commandLine.Substring(0, 200) + '...' }
            if ($commandLine) { $details += ", command: $commandLine" }
        } catch { }
        return " (held by $($process.ProcessName) $details)"
    } catch { return '' }
}

function Reserve-SgProjectPort([object]$Config, [string]$ProjectPath, [int]$RequestedPort = 0, [bool]$Explicit = $false, [switch]$NoPort, [switch]$PreservePort, [string]$Target = '', [int]$SharedPort = 0, [string]$PortRole = '') {
    if ($RequestedPort -ne 0 -and ($RequestedPort -lt 1024 -or $RequestedPort -gt 65535)) { throw 'Requested port must be 0 or between 1024 and 65535.' }
    $token = [guid]::NewGuid().ToString('N')
    $ownerProcess = Get-Process -Id $PID -ErrorAction Stop
    $reservationOwner = [pscustomobject]@{ pid=$PID; startTimeUtc=$ownerProcess.StartTime.ToUniversalTime().ToString('o'); executablePath=$null; commandSignature=$null }
    $result = Invoke-SgRegistryMutation $Config {
        param($data)
        $entry = $data.projects | Where-Object { $_.path -eq $ProjectPath } | Select-Object -First 1
        if (-not $entry) { throw "Project is not registered: $ProjectPath" }
        $sessionTarget = if ($Target) { $Target } else { Get-SgSessionTargetFromState ([string]$entry.kind) (Select-SgPrimarySession @(Get-SgEntrySessions $entry)) }

        # Reservations of launches that crashed before recording a process cannot hold a port or a target.
        foreach ($item in @($data.projects)) {
            foreach ($session in @(Get-SgEntrySessions $item)) {
                if ($session.status -in @('reserved','starting') -and $session.PSObject.Properties['reservationTimeUtc'] -and $session.reservationTimeUtc -and -not (Test-SgReservationFresh $session) -and -not (Test-SgProcessIdentity (Get-SgSessionView $item $session))) {
                    $session.status = 'stopped'
                    $session | Add-Member -NotePropertyName reservationToken -NotePropertyValue $null -Force
                    $session | Add-Member -NotePropertyName reservationTimeUtc -NotePropertyValue $null -Force
                    Set-SgNoteProperty $session 'reservationOwner' $null
                }
            }
        }
        $selected = 0
        $role = 'none'
        if ($SharedPort -gt 0) {
            $selected = $SharedPort
            $role = 'shared'
        } elseif ($NoPort) {
            # Native Flutter targets listen on no port but carry the surface port for a later Web launch.
            if ($PreservePort -and $entry.PSObject.Properties['port']) { $selected = [int]$entry.port }
        } else {
            $siblingPorts = @(Get-SgReservedPorts @($entry) $ProjectPath $sessionTarget -VerifySiblings)
            $otherPorts = @(Get-SgReservedPorts @($data.projects | Where-Object { $_.path -ne $ProjectPath }))
            $existingPort = if ($entry.PSObject.Properties['port']) { [int]$entry.port } else { 0 }
            $candidates = if ($RequestedPort -gt 0) {
                @($RequestedPort)
            } elseif ($existingPort -gt 0) {
                @($existingPort) + @($Config.PortStart..$Config.PortEnd | Where-Object { $_ -ne $existingPort })
            } else {
                @($Config.PortStart..$Config.PortEnd)
            }
            # A port inside a Windows-excluded range can never be bound: move to a free port instead of failing.
            if ($RequestedPort -gt 0) {
                $excludedRange = Get-SgPortExclusion $RequestedPort
                if ($excludedRange) {
                    Write-SgWarn "Port $RequestedPort is reserved by Windows (excluded range $($excludedRange.Start)-$($excludedRange.End)); assigning a free port outside the excluded ranges."
                    $Explicit = $false
                    $candidates = @($Config.PortStart..$Config.PortEnd)
                }
            }
            foreach ($candidate in $candidates) {
                if ($siblingPorts -contains $candidate) {
                    if ($Explicit) {
                        $holder = @(Get-SgEntrySessions $entry | Where-Object { [int]$_.port -eq $candidate -and [string]$_.target -ne $sessionTarget }) | Select-Object -First 1
                        throw "Port $candidate is held by the $([string]$holder.target) target of $($entry.name)."
                    }
                    continue
                }
                if ($otherPorts -contains $candidate -or -not (Test-SgPortAllocatable $candidate)) {
                    if ($Explicit) {
                        $reason = if ($otherPorts -contains $candidate) { 'reserved by another registered surface' }
                            elseif (-not (Test-SgPortAvailable $candidate)) { 'in use by a listening process' }
                            else { 'not bindable on 127.0.0.1' }
                        $dynamicHint = if ($reason -ne 'reserved by another registered surface') { Get-SgDynamicPortHint $candidate } else { '' }
                        throw "Configured port $candidate is unavailable: $reason$(Get-SgPortHolderLabel $candidate).$dynamicHint"
                    }
                    continue
                }
                $selected = $candidate
                break
            }
            if ($selected -le 0) { throw 'No free localhost port is available in the requested range.' }
            $role = if ($PortRole) { $PortRole } else { 'primary' }
        }
        $session = New-SgSessionRecord $sessionTarget
        $session.port = $selected
        $session.portRole = $role
        $session.status = 'reserved'
        $session.reservationToken = $token
        $session.reservationTimeUtc = (Get-Date).ToUniversalTime().ToString('o')
        Set-SgNoteProperty $session 'reservationOwner' $reservationOwner
        Set-SgEntrySession $entry $session
        # Obsidian keeps no surface port; native Flutter targets keep the surface port for a later Web launch.
        if ($NoPort -and -not $PreservePort -and $SharedPort -le 0) { $entry.port = 0 }
    }
    $reservedEntry = $result.projects | Where-Object { $_.path -eq $ProjectPath } | Select-Object -First 1
    $reservedSession = @(Get-SgEntrySessions $reservedEntry | Where-Object { $_.PSObject.Properties['reservationToken'] -and $_.reservationToken -eq $token }) | Select-Object -First 1
    if (-not $reservedSession) { throw "Port reservation could not be persisted for: $ProjectPath" }
    return [pscustomobject]@{ Port = [int]$reservedSession.port; Token = $token; Target = [string]$reservedSession.target }
}

function Find-SgReservedSession([object]$Entry, [string]$Token, [object]$EntryData = $null) {
    if (-not $Entry) { return $null }
    $session = @(Get-SgEntrySessions $Entry | Where-Object { $_.PSObject.Properties['reservationToken'] -and $_.reservationToken -and $_.reservationToken -eq $Token }) | Select-Object -First 1
    if ($session -or -not $EntryData -or -not $EntryData.PSObject.Properties['pid'] -or [int]$EntryData.pid -le 0 -or -not $EntryData.PSObject.Properties['startTimeUtc'] -or -not $EntryData.startTimeUtc) { return $session }
    # A concurrent reconciliation may clear the token of a live launch; the exact recorded process identity still proves ownership.
    $launchTicks = ConvertTo-SgUtcStartTicks $EntryData.startTimeUtc
    return @(Get-SgEntrySessions $Entry | Where-Object {
        $sameProcess = $false
        if ([int]$_.pid -eq [int]$EntryData.pid -and $_.PSObject.Properties['startTimeUtc'] -and $_.startTimeUtc) {
            try { $sameProcess = (ConvertTo-SgUtcStartTicks $_.startTimeUtc) -eq $launchTicks } catch { $sameProcess = $false }
        }
        $sameProcess
    }) | Select-Object -First 1
}

function Set-SgReservationState([object]$Config, [string]$ProjectPath, [string]$Token, [string]$Status, [object]$EntryData = $null) {
    Invoke-SgRegistryMutation $Config {
        param($data)
        $entry = $data.projects | Where-Object { $_.path -eq $ProjectPath } | Select-Object -First 1
        $session = Find-SgReservedSession $entry $Token $EntryData
        if (-not $session) { throw "Port reservation was lost for: $ProjectPath" }
        if ($EntryData) { Copy-SgSessionFields $EntryData $session }
        $session.status = $Status
        if ($Status -notin @('reserved','starting')) {
            $session | Add-Member -NotePropertyName reservationToken -NotePropertyValue $null -Force
            $session | Add-Member -NotePropertyName reservationTimeUtc -NotePropertyValue $null -Force
            Set-SgNoteProperty $session 'reservationOwner' $null
        }
    } | Out-Null
}

function Release-SgProjectPort([object]$Config, [string]$ProjectPath, [string]$Token, [string]$ErrorMessage = '') {
    Invoke-SgRegistryMutation $Config {
        param($data)
        $entry = $data.projects | Where-Object { $_.path -eq $ProjectPath } | Select-Object -First 1
        $session = Find-SgReservedSession $entry $Token
        if (-not $session) { return }
        $session.status = 'error'
        foreach ($pair in @(@('lastError',$ErrorMessage),@('pid',0),@('startTimeUtc',$null),@('reservationToken',$null),@('reservationTimeUtc',$null),@('reservationOwner',$null),@('stoppedAtUtc',[DateTime]::UtcNow.ToString('o')))) {
            $session | Add-Member -NotePropertyName $pair[0] -NotePropertyValue $pair[1] -Force
        }
    } | Out-Null
}

function Get-SgProcessSnapshot([int]$Pid) {
    if ($Pid -le 0) { return $null }
    $process = Get-Process -Id $Pid -ErrorAction SilentlyContinue
    if (-not $process) { return $null }
    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $Pid" -ErrorAction SilentlyContinue
    $start = $null
    try { $start = $process.StartTime.ToUniversalTime().ToString('o') } catch { }
    [pscustomobject]@{
        Pid = $Pid
        StartTimeUtc = $start
        ExecutablePath = if ($cim) { $cim.ExecutablePath } else { $null }
        CommandLine = if ($cim) { $cim.CommandLine } else { $null }
    }
}

function Get-SgProcessSnapshotMap([int[]]$Pids, [int[]]$CommandLinePids) {
    $result = @{}
    $ids = @($Pids | Where-Object { $_ -gt 0 } | Sort-Object -Unique)
    if ($ids.Count -eq 0) { return $result }
    $processById = @{}
    foreach ($process in @(Get-Process -Id $ids -ErrorAction SilentlyContinue)) { $processById[[int]$process.Id] = $process }
    if ($processById.Count -eq 0) { return $result }
    # Existing callers request full snapshots; reconciliation supplies only the
    # PIDs whose recorded signatures actually require a command line.
    $commandIds = if ($PSBoundParameters.ContainsKey('CommandLinePids')) { @($CommandLinePids) } else { @($processById.Keys) }
    $nativePaths = @{}
    $queryIds = @()
    foreach ($id in @($processById.Keys)) {
        $path = $null
        try { $path = $processById[$id].Path } catch { }
        $nativePaths[$id] = $path
        if (-not $path -or $id -in $commandIds) { $queryIds += $id }
    }
    $cimById = @{}
    if ($queryIds.Count -gt 0) {
        $filter = (@($queryIds | ForEach-Object { "ProcessId = $_" }) -join ' OR ')
        foreach ($cim in @(Get-CimInstance Win32_Process -Filter $filter -Property ProcessId,ExecutablePath,CommandLine -ErrorAction SilentlyContinue)) { $cimById[[int]$cim.ProcessId] = $cim }
    }
    foreach ($id in @($processById.Keys)) {
        $process = $processById[$id]
        $cim = if ($cimById.ContainsKey($id)) { $cimById[$id] } else { $null }
        $start = $null
        try { $start = $process.StartTime.ToUniversalTime().ToString('o') } catch { }
        $result[$id] = [pscustomobject]@{
            Pid = $id
            StartTimeUtc = $start
            ExecutablePath = if ($nativePaths[$id]) { $nativePaths[$id] } elseif ($cim) { $cim.ExecutablePath } else { $null }
            CommandLine = if ($cim) { $cim.CommandLine } else { $null }
        }
    }
    return $result
}

function ConvertTo-SgUtcStartTicks([object]$Value) {
    if ($null -eq $Value) { throw 'Process start time is missing.' }
    if ($Value -is [datetime]) { return ([datetime]$Value).ToUniversalTime().Ticks }
    $parsed = [DateTimeOffset]::MinValue
    if (-not [DateTimeOffset]::TryParse([string]$Value, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind, [ref]$parsed)) {
        throw 'Process start time is invalid.'
    }
    return $parsed.UtcDateTime.Ticks
}

function Test-SgProcessIdentity([object]$Entry, [hashtable]$SnapshotByPid = $null) {
    $pidValue = [int]$Entry.pid
    $current = if ($null -ne $SnapshotByPid) { if ($SnapshotByPid.ContainsKey($pidValue)) { $SnapshotByPid[$pidValue] } else { $null } } else { Get-SgProcessSnapshot $pidValue }
    if (-not $current) { return $false }
    if ($Entry.startTimeUtc) {
        try {
            if ((ConvertTo-SgUtcStartTicks $current.StartTimeUtc) -ne (ConvertTo-SgUtcStartTicks $Entry.startTimeUtc)) { return $false }
        } catch { return $false }
    }
    if ($Entry.executablePath -and (-not $current.ExecutablePath -or [IO.Path]::GetFullPath($Entry.executablePath) -ne [IO.Path]::GetFullPath($current.ExecutablePath))) { return $false }
    if ($Entry.commandSignature -and (-not $current.CommandLine -or $current.CommandLine -notlike "*$($Entry.commandSignature)*")) { return $false }
    return $true
}

function Get-SgRunnableIdentity([object]$Entry) {
    if (-not $Entry) { return $null }
    $candidate = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } elseif ($Entry.PSObject.Properties['path'] -and $Entry.path) { [string]$Entry.path } else { $null }
    if ([string]::IsNullOrWhiteSpace($candidate)) { return $null }
    return [IO.Path]::GetFullPath($candidate).TrimEnd('\','/').ToLowerInvariant()
}

function Get-SgCanonicalSurfaceName([string]$RootPath, [string]$LaunchPath) {
    $root = [IO.Path]::GetFullPath($RootPath).TrimEnd('\','/')
    $launch = [IO.Path]::GetFullPath($LaunchPath).TrimEnd('\','/')
    $rootName = Split-Path $root -Leaf
    if ($launch.Equals($root, [StringComparison]::OrdinalIgnoreCase)) { return $rootName }
    $prefix = $root + [IO.Path]::DirectorySeparatorChar
    if (-not $launch.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw "Launch path is outside its project root: $launch" }
    return "$rootName-$($launch.Substring($prefix.Length) -replace '[\\/]', '-')"
}

function Get-SgDisplayName([object]$Entry, [string]$Workspace = '') {
    $fallback = if ($Entry.PSObject.Properties['name'] -and $Entry.name) { [string]$Entry.name } else { 'unknown' }
    if ($Workspace) {
        try {
            $workspacePath = [IO.Path]::GetFullPath($Workspace).TrimEnd('\','/')
            $launchPath = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [IO.Path]::GetFullPath([string]$Entry.launchPath).TrimEnd('\','/') } else { [IO.Path]::GetFullPath([string]$Entry.path).TrimEnd('\','/') }
            if ($launchPath.Equals($workspacePath, [StringComparison]::OrdinalIgnoreCase)) { return '.' }
            $workspacePrefix = $workspacePath + [IO.Path]::DirectorySeparatorChar
            if ($launchPath.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) {
                return $launchPath.Substring($workspacePrefix.Length).Replace('\','/')
            }
            return $launchPath
        } catch { return $fallback }
    }
    if (-not ($Entry.PSObject.Properties['rootPath'] -and $Entry.rootPath)) { return $fallback }
    try {
        $root = [IO.Path]::GetFullPath([string]$Entry.rootPath).TrimEnd('\','/')
        $launch = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [IO.Path]::GetFullPath([string]$Entry.launchPath).TrimEnd('\','/') } else { [IO.Path]::GetFullPath([string]$Entry.path).TrimEnd('\','/') }
        return Get-SgCanonicalSurfaceName $root $launch
    } catch {
        return $fallback
    }
}

function Add-SgDiscoveredMetadata([object]$RegisteredEntry, [object]$Candidate) {
    if (-not $RegisteredEntry -or -not $Candidate) { return $RegisteredEntry }
    if ($Candidate.PSObject.Properties['rootPath'] -and $Candidate.rootPath) {
        $RegisteredEntry | Add-Member -NotePropertyName rootPath -NotePropertyValue ([string]$Candidate.rootPath) -Force
    }
    if ($Candidate.PSObject.Properties['launchPath'] -and $Candidate.launchPath) {
        $RegisteredEntry | Add-Member -NotePropertyName launchPath -NotePropertyValue ([string]$Candidate.launchPath) -Force
    }
    return $RegisteredEntry
}

function ConvertTo-SgGitHubRepositoryIdentity([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return $null }
    $candidate = $Value.Trim()
    $repositoryPath = $null

    if ($candidate -match '^(?<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/(?<repository>[A-Za-z0-9._-]+?)(?:[.]git)?$') {
        $repositoryPath = "$($Matches.owner)/$($Matches.repository)"
    } elseif ($candidate -match '^(?i)git@github[.]com:(?<path>[^?#]+)$') {
        $repositoryPath = [string]$Matches.path
    } else {
        $uri = $null
        if (-not [uri]::TryCreate($candidate, [UriKind]::Absolute, [ref]$uri)) { return $null }
        if (-not $uri.Host.Equals('github.com', [StringComparison]::OrdinalIgnoreCase)) { return $null }
        if ($uri.Scheme -notin @('https','ssh')) { return $null }
        if ($uri.Query -or $uri.Fragment) { return $null }
        $repositoryPath = $uri.AbsolutePath.Trim('/')
    }

    $repositoryPath = $repositoryPath -replace '[.]git$',''
    if ($repositoryPath -notmatch '^(?<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/(?<repository>[A-Za-z0-9._-]+)$') { return $null }
    return "$($Matches.owner)/$($Matches.repository)".ToLowerInvariant()
}

function Get-SgGitHubRepositoryIndexPath([object]$Config) {
    $runtimeDirectory = if ($Config.PSObject.Properties['RuntimeDirectory'] -and $Config.RuntimeDirectory) {
        [IO.Path]::GetFullPath([string]$Config.RuntimeDirectory)
    } else {
        Split-Path -Parent (Get-SgProjectIndexPath $Config)
    }
    return Join-Path $runtimeDirectory 'github-repository-index.json'
}

function Add-SgGitHubRepositoryIndexFileState([System.Collections.Generic.List[object]]$State, [string]$Path) {
    $fullPath = [IO.Path]::GetFullPath($Path)
    $file = Get-Item -LiteralPath $fullPath -Force -ErrorAction SilentlyContinue
    if ($file -and -not $file.PSIsContainer) {
        [void]$State.Add([pscustomobject]@{
            path = $fullPath.ToLowerInvariant()
            exists = $true
            length = [long]$file.Length
            lastWriteUtcTicks = [long]$file.LastWriteTimeUtc.Ticks
        })
    } else {
        [void]$State.Add([pscustomobject]@{ path = $fullPath.ToLowerInvariant(); exists = $false })
    }
}

function Get-SgGitHubRepositoryIndexSignature([string[]]$RepositoryPaths) {
    $state = New-Object 'System.Collections.Generic.List[object]'
    foreach ($repositoryPath in @($RepositoryPaths | Sort-Object -Unique)) {
        $markerPath = Join-Path $repositoryPath '.git'
        $marker = Get-Item -LiteralPath $markerPath -Force -ErrorAction SilentlyContinue
        if (-not $marker) { continue }
        $gitDirectories = New-Object 'System.Collections.Generic.List[string]'
        [void]$state.Add([pscustomobject]@{
            path = [IO.Path]::GetFullPath($markerPath).ToLowerInvariant()
            isDirectory = [bool]$marker.PSIsContainer
            length = if ($marker.PSIsContainer) { 0L } else { [long]$marker.Length }
            lastWriteUtcTicks = [long]$marker.LastWriteTimeUtc.Ticks
        })
        if ($marker.PSIsContainer) {
            [void]$gitDirectories.Add([IO.Path]::GetFullPath($marker.FullName))
        } else {
            $pointer = try { [IO.File]::ReadAllText($marker.FullName).Trim() } catch { '' }
            if ($pointer -match '(?im)^\s*gitdir:\s*(?<path>.+?)\s*$') {
                $gitDirectory = [string]$Matches.path
                if (-not [IO.Path]::IsPathRooted($gitDirectory)) { $gitDirectory = Join-Path $repositoryPath $gitDirectory }
                try { [void]$gitDirectories.Add([IO.Path]::GetFullPath($gitDirectory)) } catch { }
            }
        }
        $commonDirectories = New-Object 'System.Collections.Generic.List[string]'
        foreach ($gitDirectory in $gitDirectories) {
            [void]$commonDirectories.Add($gitDirectory)
            Add-SgGitHubRepositoryIndexFileState $state (Join-Path $gitDirectory 'config')
            Add-SgGitHubRepositoryIndexFileState $state (Join-Path $gitDirectory 'config.worktree')
            $commonDirectoryFile = Join-Path $gitDirectory 'commondir'
            Add-SgGitHubRepositoryIndexFileState $state $commonDirectoryFile
            if (Test-Path -LiteralPath $commonDirectoryFile -PathType Leaf) {
                $commonDirectory = try { [IO.File]::ReadAllText($commonDirectoryFile).Trim() } catch { '' }
                if ($commonDirectory) {
                    if (-not [IO.Path]::IsPathRooted($commonDirectory)) { $commonDirectory = Join-Path $gitDirectory $commonDirectory }
                    try { [void]$commonDirectories.Add([IO.Path]::GetFullPath($commonDirectory)) } catch { }
                }
            }
        }
        foreach ($commonDirectory in @($commonDirectories | Sort-Object -Unique)) {
            Add-SgGitHubRepositoryIndexFileState $state (Join-Path $commonDirectory 'config')
            Add-SgGitHubRepositoryIndexFileState $state (Join-Path $commonDirectory 'config.worktree')
        }
    }
    $serialized = ConvertTo-Json -InputObject @($state.ToArray()) -Depth 5 -Compress
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($serialized))).Replace('-','').ToLowerInvariant()
    } finally {
        $sha.Dispose()
    }
}

function Get-SgGitHubWorkspaceRepositoryList([string]$Workspace) {
    # Cheap fingerprint of the workspace: top-level directories that carry a
    # .git marker. One directory listing, no Git invocation, no .git metadata read.
    $list = New-Object 'System.Collections.Generic.List[string]'
    try {
        foreach ($directory in @(Get-ChildItem -LiteralPath $Workspace -Directory -Force -ErrorAction Stop)) {
            if ($directory.Name.StartsWith('.') -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
            $full = [IO.Path]::GetFullPath($directory.FullName).TrimEnd('\','/')
            if (Test-Path -LiteralPath (Join-Path $full '.git')) { [void]$list.Add($full.ToLowerInvariant()) }
        }
    } catch [UnauthorizedAccessException] { }
    return @($list | Sort-Object -Unique)
}

function Test-SgGitHubRepositoryIdentityIndex([object]$Config, [object]$Index, [string]$Signature, [switch]$AllowCachedSignature, [string[]]$WorkspaceRepositories = @()) {
    if (-not $Index -or $Index.schemaVersion -ne 1 -or (-not $AllowCachedSignature -and [string]$Index.signature -ne $Signature) -or $null -eq $Index.repositories) { return $false }
    if ($AllowCachedSignature) {
        # The cached signature is only trusted while the set of workspace
        # repositories is unchanged: a repository cloned outside this module
        # must disappear from the clone picker in the same process.
        if (-not $Index.PSObject.Properties['workspaceRepositories']) { return $false }
        $indexed = @($Index.workspaceRepositories | ForEach-Object { [string]$_ } | Sort-Object -Unique)
        $current = @($WorkspaceRepositories | Sort-Object -Unique)
        if (($indexed -join "`n") -cne ($current -join "`n")) { return $false }
    }
    $workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/')
    $indexedWorkspace = try { [IO.Path]::GetFullPath([string]$Index.workspace).TrimEnd('\','/') } catch { return $false }
    if (-not $workspace.Equals($indexedWorkspace, [StringComparison]::OrdinalIgnoreCase)) { return $false }
    try { $generatedAt = ConvertFrom-SgRoundTripTimestamp $Index.generatedAt } catch { return $false }
    $age = ([DateTimeOffset]::UtcNow - $generatedAt).TotalMinutes
    if ($age -lt 0 -or $age -ge $script:ProjectIndexTtlMinutes) { return $false }
    foreach ($identity in @($Index.repositories)) {
        $normalized = ConvertTo-SgGitHubRepositoryIdentity ([string]$identity)
        if (-not $normalized -or -not $normalized.Equals([string]$identity, [StringComparison]::Ordinal)) { return $false }
    }
    return $true
}

function Read-SgGitHubRepositoryIdentityIndex([object]$Config, [string]$Signature, [switch]$AllowCachedSignature, [string[]]$WorkspaceRepositories = @()) {
    $path = Get-SgGitHubRepositoryIndexPath $Config
    $key = "$([IO.Path]::GetFullPath([string]$Config.Workspace).ToLowerInvariant())|$($path.ToLowerInvariant())"
    if (Test-Path -LiteralPath "$path.stale" -PathType Leaf) {
        [void]$script:GitHubRepositoryIdentityMemory.Remove($key)
        return $null
    }
    if ($script:GitHubRepositoryIdentityMemory.ContainsKey($key)) {
        $memoryIndex = $script:GitHubRepositoryIdentityMemory[$key]
        if (Test-SgGitHubRepositoryIdentityIndex $Config $memoryIndex $Signature -AllowCachedSignature:$AllowCachedSignature -WorkspaceRepositories $WorkspaceRepositories) { return $memoryIndex }
        [void]$script:GitHubRepositoryIdentityMemory.Remove($key)
    }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try {
        $index = (Get-Content -LiteralPath $path -Raw -ErrorAction Stop) | ConvertFrom-Json -ErrorAction Stop
        if (Test-SgGitHubRepositoryIdentityIndex $Config $index $Signature -AllowCachedSignature:$AllowCachedSignature -WorkspaceRepositories $WorkspaceRepositories) {
            $script:GitHubRepositoryIdentityMemory[$key] = $index
            return $index
        }
    } catch { }
    return $null
}

function Write-SgGitHubRepositoryIdentityIndex([object]$Config, [string]$Signature, [string[]]$Repositories, [string[]]$WorkspaceRepositories = @()) {
    $path = Get-SgGitHubRepositoryIndexPath $Config
    $key = "$([IO.Path]::GetFullPath([string]$Config.Workspace).ToLowerInvariant())|$($path.ToLowerInvariant())"
    $index = [pscustomobject]@{
        schemaVersion = 1
        workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/')
        generatedAt = [DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)
        signature = $Signature
        repositories = @($Repositories | Sort-Object -Unique)
        workspaceRepositories = @($WorkspaceRepositories | Sort-Object -Unique)
    }
    $script:GitHubRepositoryIdentityMemory[$key] = $index
    $temp = "$path.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        Ensure-SgDirectory (Split-Path -Parent $path)
        $json = ConvertTo-Json -InputObject $index -Depth 5
        [IO.File]::WriteAllText($temp, $json, [Text.UTF8Encoding]::new($false))
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            try { [IO.File]::Replace($temp, $path, $null) }
            catch { Move-Item -LiteralPath $temp -Destination $path -Force -ErrorAction Stop }
        } else {
            [IO.File]::Move($temp, $path)
        }
        Remove-Item -LiteralPath "$path.stale" -Force -ErrorAction SilentlyContinue
    } catch {
        # The index is an optimization; the freshly computed identities remain usable.
    } finally {
        if (Test-Path -LiteralPath $temp -PathType Leaf) { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }
    }
}

function Clear-SgGitHubRepositoryIdentityIndex([object]$Config) {
    $path = Get-SgGitHubRepositoryIndexPath $Config
    $key = "$([IO.Path]::GetFullPath([string]$Config.Workspace).ToLowerInvariant())|$($path.ToLowerInvariant())"
    [void]$script:GitHubRepositoryIdentityMemory.Remove($key)
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        try { [IO.File]::WriteAllText("$path.stale", 'stale', [Text.UTF8Encoding]::new($false)) } catch { }
    }
}

function Get-SgInstalledGitHubRepositoryIdentities([object]$Config, [string]$GitPath = '') {
    $workspace = ConvertTo-SgCanonicalPath ([string]$Config.Workspace)
    if ([string]::IsNullOrWhiteSpace($GitPath)) {
        $gitCommand = Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $gitCommand) { return @() }
        $GitPath = [string]$gitCommand.Source
    }
    if (-not (Test-Path -LiteralPath $GitPath -PathType Leaf)) { return @() }

    # Prefer the five-minute identity cache before inspecting every repository's
    # .git metadata. Clone and catalog invalidation still marks it stale, and
    # the cheap workspace repository list guards against clones made outside
    # this module (a manual `git clone` into the workspace).
    $workspaceRepositories = Get-SgGitHubWorkspaceRepositoryList $workspace
    $cachedIndex = Read-SgGitHubRepositoryIdentityIndex $Config '' -AllowCachedSignature -WorkspaceRepositories $workspaceRepositories
    if ($cachedIndex) { return @($cachedIndex.repositories) }

    $candidatePaths = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    try {
        foreach ($directory in @(Get-ChildItem -LiteralPath $workspace -Directory -Force -ErrorAction Stop)) {
            if ($directory.Name.StartsWith('.') -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
            [void]$candidatePaths.Add([IO.Path]::GetFullPath($directory.FullName).TrimEnd('\','/'))
        }
    } catch [UnauthorizedAccessException] { }
    # The clone picker only needs project paths to exclude already installed
    # repositories; reconciling every managed process here delays the picker.
    foreach ($entry in @(Get-SgProjectCatalog $Config -SkipProcessReconciliation)) {
        $rootPath = if ($entry.PSObject.Properties['rootPath'] -and $entry.rootPath) { [string]$entry.rootPath } elseif ($entry.PSObject.Properties['path']) { [string]$entry.path } else { '' }
        if ($rootPath) {
            try { [void]$candidatePaths.Add([IO.Path]::GetFullPath($rootPath).TrimEnd('\','/')) } catch { }
        }
    }

    $workspacePrefix = $workspace.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    $repositoryPaths = @($candidatePaths | Where-Object {
        ($_.Equals($workspace, [StringComparison]::OrdinalIgnoreCase) -or $_.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) -and
        (Test-Path -LiteralPath (Join-Path $_ '.git'))
    } | Sort-Object -Unique)
    $signature = Get-SgGitHubRepositoryIndexSignature $repositoryPaths
    if ($signature) {
        $cachedIndex = Read-SgGitHubRepositoryIdentityIndex $Config $signature
        if ($cachedIndex) { return @($cachedIndex.repositories) }
    }
    $identities = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        foreach ($candidatePath in $repositoryPaths) {
            $originOutput = @(& $GitPath -C $candidatePath remote get-url origin 2>$null)
            $originExitCode = $LASTEXITCODE
            $origin = $originOutput | Select-Object -First 1
            if ($originExitCode -ne 0) { continue }
            $identity = ConvertTo-SgGitHubRepositoryIdentity ([string]$origin)
            if ($identity) { [void]$identities.Add($identity) }
        }
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    $result = @($identities | Sort-Object)
    if ($signature) { Write-SgGitHubRepositoryIdentityIndex $Config $signature $result -WorkspaceRepositories $workspaceRepositories }
    return $result
}

function Select-SgGitHubCloneCandidates([object[]]$Repositories, [string[]]$InstalledRepositoryIdentities = @()) {
    $installed = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    foreach ($identity in @($InstalledRepositoryIdentities)) {
        $normalized = ConvertTo-SgGitHubRepositoryIdentity ([string]$identity)
        if ($normalized) { [void]$installed.Add($normalized) }
    }
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $available = New-Object 'System.Collections.Generic.List[object]'
    foreach ($repository in @($Repositories)) {
        if (-not $repository) { continue }
        $value = if ($repository.PSObject.Properties['nameWithOwner']) { [string]$repository.nameWithOwner } elseif ($repository.PSObject.Properties['url']) { [string]$repository.url } else { '' }
        $identity = ConvertTo-SgGitHubRepositoryIdentity $value
        if (-not $identity -or $installed.Contains($identity) -or -not $seen.Add($identity)) { continue }
        [void]$available.Add($repository)
    }
    return @($available.ToArray())
}

function Get-SgProjectIndexPath([object]$Config) {
    if ($Config.PSObject.Properties['ProjectIndexPath'] -and $Config.ProjectIndexPath) {
        return [IO.Path]::GetFullPath([string]$Config.ProjectIndexPath)
    }
    return Join-Path ([IO.Path]::GetFullPath([string]$Config.RuntimeDirectory)) 'project-index.json'
}

function Get-SgProjectCatalogCacheKey([object]$Config) {
    $workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/').ToLowerInvariant()
    return "$workspace|$((Get-SgProjectIndexPath $Config).ToLowerInvariant())"
}

function ConvertFrom-SgRoundTripTimestamp([object]$Value) {
    if ($Value -is [DateTimeOffset]) { return ([DateTimeOffset]$Value).ToUniversalTime() }
    if ($Value -is [DateTime]) { return ([DateTimeOffset]([DateTime]$Value)).ToUniversalTime() }
    $parsed = [DateTimeOffset]::MinValue
    $text = [Convert]::ToString($Value, [Globalization.CultureInfo]::InvariantCulture)
    if (-not [DateTimeOffset]::TryParseExact($text, 'o', [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind, [ref]$parsed)) {
        throw 'Timestamp is not an invariant round-trip value.'
    }
    return $parsed.ToUniversalTime()
}

function Test-SgProjectIndex([object]$Config, [object]$Index, [switch]$AllowStale) {
    if (-not $Index -or $Index.schemaVersion -ne $script:ProjectIndexSchemaVersion -or [string]$Index.scannerVersion -ne $script:ProjectScannerVersion -or $null -eq $Index.projects) { return $false }
    $workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/')
    $indexedWorkspace = try { [IO.Path]::GetFullPath([string]$Index.workspace).TrimEnd('\','/') } catch { return $false }
    if (-not $workspace.Equals($indexedWorkspace, [StringComparison]::OrdinalIgnoreCase)) { return $false }
    try { $generatedAt = ConvertFrom-SgRoundTripTimestamp $Index.generatedAt } catch { return $false }
    $age = ([DateTimeOffset]::UtcNow - $generatedAt).TotalMinutes
    return $age -ge 0 -and ($AllowStale -or $age -lt $script:ProjectIndexTtlMinutes)
}

function Get-SgProjectIndexStalePath([object]$Config) {
    return "$(Get-SgProjectIndexPath $Config).stale"
}

function Read-SgProjectIndex([object]$Config, [switch]$AllowStale) {
    $path = Get-SgProjectIndexPath $Config
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try {
        $index = (Get-Content -LiteralPath $path -Raw -ErrorAction Stop) | ConvertFrom-Json -ErrorAction Stop
        if (Test-SgProjectIndex $Config $index -AllowStale:$AllowStale) { return $index }
    } catch { }
    return $null
}

function Write-SgProjectIndex([object]$Config, [object[]]$Projects) {
    $path = Get-SgProjectIndexPath $Config
    $directory = Split-Path -Parent $path
    Ensure-SgDirectory $directory
    $lockPath = "$path.lock"
    $lock = $null
    $temp = "$path.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        $deadline = (Get-Date).AddSeconds(15)
        do {
            try { $lock = [IO.File]::Open($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
            catch [IO.IOException] {
                if ((Get-Date) -ge $deadline) { throw }
                Start-Sleep -Milliseconds 20
            }
        } while (-not $lock)
        $index = [pscustomobject]@{
            schemaVersion = $script:ProjectIndexSchemaVersion
            workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/')
            scannerVersion = $script:ProjectScannerVersion
            generatedAt = [DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)
            projects = @($Projects)
        }
        $index | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $temp -Encoding UTF8 -ErrorAction Stop
        $parsed = (Get-Content -LiteralPath $temp -Raw -ErrorAction Stop) | ConvertFrom-Json -ErrorAction Stop
        if (-not (Test-SgProjectIndex $Config $parsed)) { throw 'Project index validation failed.' }
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $backup = "$path.bak"
            try { [IO.File]::Replace($temp, $path, $backup) }
            finally { Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue }
        } else {
            Move-Item -LiteralPath $temp -Destination $path -Force
        }
        Remove-Item -LiteralPath (Get-SgProjectIndexStalePath $Config) -Force -ErrorAction SilentlyContinue
        return $index
    } finally {
        if ($lock) { $lock.Dispose() }
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }
    }
}

function Clear-SgProjectCatalogCache([object]$Config) {
    Clear-SgGitHubRepositoryIdentityIndex $Config
    $key = Get-SgProjectCatalogCacheKey $Config
    [void]$script:ProjectCatalogMemory.Remove($key)
    $path = Get-SgProjectIndexPath $Config
    $directory = Split-Path -Parent $path
    Ensure-SgDirectory $directory
    $lock = $null
    try {
        $deadline = (Get-Date).AddSeconds(15)
        do {
            try { $lock = [IO.File]::Open("$path.lock", [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
            catch [IO.IOException] {
                if ((Get-Date) -ge $deadline) { throw }
                Start-Sleep -Milliseconds 20
            }
        } while (-not $lock)
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            [IO.File]::WriteAllText((Get-SgProjectIndexStalePath $Config), 'stale', [Text.UTF8Encoding]::new($false))
        }
    } finally {
        if ($lock) { $lock.Dispose() }
    }
}

function Clear-SgProjectCatalogMemoryCache([object]$Config) {
    [void]$script:ProjectCatalogMemory.Remove((Get-SgProjectCatalogCacheKey $Config))
}

function Test-SgProjectCatalogRefreshRequired([object]$Config, [switch]$DiskOnly) {
    if (Test-Path -LiteralPath (Get-SgProjectIndexStalePath $Config) -PathType Leaf) { return $true }
    $key = Get-SgProjectCatalogCacheKey $Config
    if (-not $DiskOnly -and $script:ProjectCatalogMemory.ContainsKey($key)) {
        return -not (Test-SgProjectIndex $Config $script:ProjectCatalogMemory[$key])
    }
    return -not [bool](Read-SgProjectIndex $Config)
}

function Find-SgWorkspaceProjectCandidates([object]$Config) {
    $workspace = ConvertTo-SgCanonicalPath ([string]$Config.Workspace)
    $manifests = @{'package.json'=$true;'pyproject.toml'=$true;'requirements.txt'=$true;'pubspec.yaml'=$true}
    # Keep the workspace depth and hidden-directory boundary identical whether
    # ripgrep or the native walker is available.
    $ripgrep = Get-Command rg -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($ripgrep) {
        $arguments = @(
            '--files','--no-messages','--no-ignore','--maxdepth',[string]($script:ProjectCatalogMaxWorkspaceDepth + 1),
            '-g','package.json','-g','pyproject.toml','-g','requirements.txt','-g','pubspec.yaml',
            '-g','!**/.*',
            '-g','!**/.git/**','-g','!**/node_modules/**','-g','!**/venv/**','-g','!**/.venv/**',
            '-g','!**/__pycache__/**','-g','!**/target/**','-g','!**/.next/**','-g','!**/.nuxt/**',
            '-g','!**/dist/**','-g','!**/.cache/**','-g','!**/.pnpm/**','-g','!**/.yarn/**',
            '-g','!**/vendor/**','-g','!**/third_party/**','-g','!**/public/**','-g','!**/build/**',
            $workspace
        )
        $manifestPaths = @(& $ripgrep.Source @arguments)
        if ($LASTEXITCODE -notin @(0,1)) { throw "Project discovery failed with ripgrep exit code $LASTEXITCODE." }
        $seen = @{}
        $projects = New-Object 'System.Collections.Generic.List[object]'
        foreach ($manifestPath in $manifestPaths) {
            $path = ConvertTo-SgCanonicalPath (Split-Path -Parent $manifestPath)
            $relative = $path.Substring($workspace.Length).TrimStart('\','/')
            $segments = @($relative -split '[\\/]' | Where-Object { $_ -and $_ -ne '.' })
            if ($segments.Count -gt $script:ProjectCatalogMaxWorkspaceDepth) { continue }
            $identity = $path.ToLowerInvariant()
            if ($seen.ContainsKey($identity)) { continue }
            $seen[$identity] = $true

            $rootPath = $path
            if ($path.StartsWith($workspace + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or
                $path.Equals($workspace, [StringComparison]::OrdinalIgnoreCase)) {
                $cursor = $workspace
                foreach ($segment in $segments) {
                    if ([IO.Directory]::Exists([IO.Path]::Combine($cursor, '.git')) -or
                        ($manifests.Keys | Where-Object { [IO.File]::Exists([IO.Path]::Combine($cursor, $_)) } | Select-Object -First 1)) {
                        $rootPath = $cursor
                        break
                    }
                    $cursor = [IO.Path]::Combine($cursor, $segment)
                }
            }
            try {
                [void]$projects.Add([pscustomobject]@{
                    name = Get-SgCanonicalSurfaceName $rootPath $path
                    path = $path
                    rootPath = $rootPath
                    launchPath = $path
                    kind = Get-SgProjectKind $path
                    status = 'discovered'
                    port = 0
                    logPath = $null
                    errorLogPath = $null
                })
            } catch {
                if ($_.Exception.Message -notlike 'Unsupported or ambiguous project.*') { throw }
            }
        }
        return @($projects.ToArray() | Sort-Object -Property path)
    }

    $paths = New-Object 'System.Collections.Generic.Queue[string]'
    $roots = New-Object 'System.Collections.Generic.Queue[string]'
    $depths = New-Object 'System.Collections.Generic.Queue[int]'
    $paths.Enqueue($workspace); $roots.Enqueue(''); $depths.Enqueue(0)
    $seen = @{}
    $projects = New-Object 'System.Collections.Generic.List[object]'
    while ($paths.Count -gt 0) {
        $path = $paths.Dequeue()
        $rootPath = $roots.Dequeue()
        $depth = $depths.Dequeue()
        if (-not [IO.Directory]::Exists($path)) { continue }
        $hasManifest = $false
        try {
            foreach ($filePath in [IO.Directory]::EnumerateFiles($path)) {
                if ($manifests.ContainsKey([IO.Path]::GetFileName($filePath))) { $hasManifest = $true; break }
            }
        } catch [UnauthorizedAccessException] {
            continue
        } catch [IO.IOException] {
            continue
        }
        $isRepositoryRoot = [IO.Directory]::Exists([IO.Path]::Combine($path, '.git'))
        if (-not $rootPath -and ($isRepositoryRoot -or $hasManifest)) { $rootPath = $path }

        if ($hasManifest) {
            try {
                $kind = Get-SgProjectKind $path
                $identity = $path.ToLowerInvariant()
                if (-not $seen.ContainsKey($identity)) {
                    $seen[$identity] = $true
                    [void]$projects.Add([pscustomobject]@{
                        name = Get-SgCanonicalSurfaceName $(if ($rootPath) { $rootPath } else { $path }) $path
                        path = $path
                        rootPath = $(if ($rootPath) { $rootPath } else { $path })
                        launchPath = $path
                        kind = $kind
                        status = 'discovered'
                        port = 0
                        logPath = $null
                        errorLogPath = $null
                    })
                }
            } catch {
                if ($_.Exception.Message -notlike 'Unsupported or ambiguous project.*') { throw }
            }
        }

        try { $directories = [IO.Directory]::EnumerateDirectories($path) }
        catch [UnauthorizedAccessException] { continue }
        catch [IO.IOException] { continue }
        if ($depth -ge $script:ProjectCatalogMaxWorkspaceDepth) { continue }
        foreach ($directoryPath in $directories) {
            $directoryName = [IO.Path]::GetFileName($directoryPath)
            if ($directoryName.StartsWith('.') -or $script:SgPruneDirs.Contains($directoryName)) { continue }
            try { $attributes = [IO.File]::GetAttributes($directoryPath) } catch { continue }
            if ($attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            $paths.Enqueue($directoryPath); $roots.Enqueue($rootPath); $depths.Enqueue($depth + 1)
        }
    }
    return @($projects.ToArray() | Sort-Object -Property path)
}

function Get-SgWorkspaceProjectCandidates([object]$Config, [switch]$ForceRefresh) {
    $key = Get-SgProjectCatalogCacheKey $Config
    if (-not $ForceRefresh -and $script:ProjectCatalogMemory.ContainsKey($key)) {
        $memoryIndex = $script:ProjectCatalogMemory[$key]
        if (Test-SgProjectIndex $Config $memoryIndex -AllowStale) { return @($memoryIndex.projects) }
        [void]$script:ProjectCatalogMemory.Remove($key)
    }
    if (-not $ForceRefresh) {
        $persisted = Read-SgProjectIndex $Config -AllowStale
        if ($persisted) { $script:ProjectCatalogMemory[$key] = $persisted; return @($persisted.projects) }
    }
    $projects = @(Find-SgWorkspaceProjectCandidates $Config)
    $index = Write-SgProjectIndex $Config $projects
    $script:ProjectCatalogMemory[$key] = $index
    return $projects
}

function Get-SgProjectCatalog([object]$Config, [switch]$ForceRefresh, [switch]$SkipProcessReconciliation) {
    $registry = if ($SkipProcessReconciliation) { Read-SgRegistry $Config } else { Reconcile-SgRegistry $Config }
    $registeredByIdentity = @{}
    $items = New-Object 'System.Collections.Generic.List[object]'
    foreach ($entry in @($registry.projects)) {
        $identity = Get-SgRunnableIdentity $entry
        if (-not $identity -or $registeredByIdentity.ContainsKey($identity)) { continue }
        $registeredByIdentity[$identity] = $entry
        $entry | Add-Member -NotePropertyName Id -NotePropertyValue $identity -Force
        $entry | Add-Member -NotePropertyName IsRegistered -NotePropertyValue $true -Force
        $entry | Add-Member -NotePropertyName Name -NotePropertyValue (Get-SgDisplayName $entry $Config.Workspace) -Force
        [void]$items.Add($entry)
    }
    foreach ($candidate in @(Get-SgWorkspaceProjectCandidates $Config -ForceRefresh:$ForceRefresh)) {
        $identity = Get-SgRunnableIdentity $candidate
        if (-not $identity) { continue }
        if ($registeredByIdentity.ContainsKey($identity)) {
            Add-SgDiscoveredMetadata $registeredByIdentity[$identity] $candidate | Out-Null
            $registeredByIdentity[$identity] | Add-Member -NotePropertyName Name -NotePropertyValue (Get-SgDisplayName $candidate $Config.Workspace) -Force
            continue
        }
        $candidate | Add-Member -NotePropertyName Id -NotePropertyValue $identity -Force
        $candidate | Add-Member -NotePropertyName IsRegistered -NotePropertyValue $false -Force
        $candidate | Add-Member -NotePropertyName Name -NotePropertyValue (Get-SgDisplayName $candidate $Config.Workspace) -Force
        [void]$items.Add($candidate)
    }
    return @($items.ToArray() | Sort-Object -Property Name,Id)
}

function Get-SgProjectCatalogForDisplay([object]$Config) {
    # Discovery is refreshed silently while the menu is open. Display calls use
    # that prepared snapshot and only reconcile the inexpensive process state.
    return @(Get-SgProjectCatalog $Config)
}

function Get-SgCliProjectCatalogPath([object]$Config) {
    # Same override as the Linux CLI (cli/config.sh).
    if ($env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE) { return [IO.Path]::GetFullPath($env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE) }
    return Join-Path ([IO.Path]::GetFullPath([string]$Config.RuntimeDirectory)) 'cli-project-catalog.v1.json'
}

function ConvertTo-SgCliProjectPreviewSlug([string]$FolderName, [Collections.Generic.HashSet[string]]$UsedSlugs) {
    $reserved = @('app','api','runner','www')
    $base = ([regex]::Replace($FolderName.ToLowerInvariant(), '[^a-z0-9]+', '-')).Trim('-')
    if ($base.Length -lt 2) { $base = "prj-$(if ($base) { $base } else { 'repo' })" }
    if ($base.Length -gt 55) { $base = $base.Substring(0, 55).TrimEnd('-') }
    if ($base -in $reserved) { $base = "$base-local" }
    $candidate = $base
    $suffix = 2
    while ($UsedSlugs.Contains($candidate) -or $candidate -in $reserved) { $candidate = "$base-$suffix"; $suffix++ }
    [void]$UsedSlugs.Add($candidate)
    return $candidate
}

# Publishes shipglows.cli-project-catalog.v1, the catalogue the Linux CLI writes
# with refresh_cli_project_catalog (cli/lib.sh), for local consumers such as the
# ShipGlows app runner. A project is a top-level Git checkout of the workspace.
# Identifiers hash the lowercased folder name, not the path as on Linux: they
# continue the identifiers the app runner issued before the CLI owned this file,
# so existing local conversations stay attached to their project.
function Write-SgCliProjectCatalog([object]$Config, [int]$MaxProjects = 256, [int]$MaxBytes = 1048576) {
    $workspace = [IO.Path]::GetFullPath([string]$Config.Workspace).TrimEnd('\','/')
    $path = Get-SgCliProjectCatalogPath $Config
    $names = New-Object 'System.Collections.Generic.List[string]'
    if ([IO.Directory]::Exists($workspace)) {
        foreach ($directory in [IO.Directory]::EnumerateDirectories($workspace)) {
            $name = [IO.Path]::GetFileName($directory)
            if ($name.StartsWith('.') -or $name -eq 'node_modules') { continue }
            $git = [IO.Path]::Combine($directory, '.git')
            if (-not ([IO.Directory]::Exists($git) -or [IO.File]::Exists($git))) { continue }
            if ($name.Length -gt 255 -or $name -match '[\u0000-\u001f|]') { continue }
            [void]$names.Add($name)
        }
    }
    $names.Sort([StringComparer]::InvariantCulture)
    if ($MaxProjects -lt 1 -or $names.Count -gt $MaxProjects) { throw 'CLI project catalogue exceeds its project limit.' }

    # Like the Linux catalogue, a checkout keeps the identifier and slug it was
    # already published with, so a folder added later never renames a project.
    $previous = [Collections.Generic.Dictionary[string,object]]::new([StringComparer]::OrdinalIgnoreCase)
    try {
        if ([IO.File]::Exists($path)) {
            $published = [IO.File]::ReadAllText($path) | ConvertFrom-Json
            if ($published.schemaVersion -ceq 'shipglows.cli-project-catalog.v1') {
                foreach ($entry in @($published.projects)) {
                    if ([string]$entry.id -cmatch '^prj_[a-f0-9]{32}$' -and [string]$entry.previewSlug -cmatch '^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$' -and [string]$entry.previewSlug -notin @('app','api','runner','www') -and $entry.cwd) {
                        $previous[[string]$entry.cwd] = $entry
                    }
                }
            }
        }
    } catch { $previous.Clear() }

    $usedSlugs = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $usedIds = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $kept = @{}
    foreach ($name in $names) {
        $entry = $null
        if ($previous.TryGetValue([IO.Path]::Combine($workspace, $name), [ref]$entry) -and $usedSlugs.Add([string]$entry.previewSlug)) {
            if ($usedIds.Add([string]$entry.id)) { $kept[$name] = $entry } else { [void]$usedSlugs.Remove([string]$entry.previewSlug) }
        }
    }
    $projects = New-Object 'System.Collections.Generic.List[object]'
    foreach ($name in $names) {
        $hash = [Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes("shipglows-local-dev:$($name.ToLowerInvariant())"))
        [void]$projects.Add([ordered]@{
            id = if ($kept.ContainsKey($name)) { [string]$kept[$name].id } else { 'prj_' + [Convert]::ToHexString($hash).ToLowerInvariant().Substring(0, 32) }
            displayName = $name
            previewSlug = if ($kept.ContainsKey($name)) { [string]$kept[$name].previewSlug } else { ConvertTo-SgCliProjectPreviewSlug $name $usedSlugs }
            status = 'stopped'
            source = 'github'
            cwd = [IO.Path]::Combine($workspace, $name)
            port = $null
            tmuxSession = $null
        })
    }
    $sorted = [object[]]$projects.ToArray()
    [Array]::Sort($sorted, [Comparison[object]]{ param($left, $right) [string]::CompareOrdinal([string]$left.id, [string]$right.id) })
    for ($index = 1; $index -lt $sorted.Count; $index++) {
        if ($sorted[$index].id -ceq $sorted[$index - 1].id) { throw 'CLI project catalogue has a duplicate project identifier.' }
    }
    $catalog = [ordered]@{
        schemaVersion = 'shipglows.cli-project-catalog.v1'
        generatedAt = [DateTime]::UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", [Globalization.CultureInfo]::InvariantCulture)
        projects = $sorted
    }
    $json = (ConvertTo-Json -InputObject $catalog -Depth 4) + "`n"
    if ([Text.Encoding]::UTF8.GetByteCount($json) -gt $MaxBytes) { throw 'CLI project catalogue exceeds its size limit.' }

    Ensure-SgDirectory (Split-Path -Parent $path)
    $temporary = "$path.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temporary, $json, [Text.UTF8Encoding]::new($false))
        [IO.File]::Move($temporary, $path, $true)
    } finally {
        Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
    }
    return $path
}

function New-SgProjectChoiceMap([object[]]$Items) {
    $map = @{}
    foreach ($item in @($Items)) {
        $label = [string]$item.Name
        $identity = Get-SgRunnableIdentity $item
        if (-not $label -or -not $identity) { throw 'Every project choice requires a display name and runnable identity.' }
        if ($map.ContainsKey($label)) { throw "Duplicate project choice label: $label" }
        $map[$label] = $identity
    }
    return $map
}

function Test-SgProjectSurfaceMissing([object]$Entry) {
    # A registered surface whose folder disappeared or no longer matches its registered manifest stays visible as missing until s unregister removes it.
    if (-not $Entry) { return $false }
    $path = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } elseif ($Entry.PSObject.Properties['path'] -and $Entry.path) { [string]$Entry.path } else { '' }
    if (-not $path) { return $false }
    if (-not (Test-Path -LiteralPath $path -PathType Container)) { return $true }
    return -not (Test-SgProjectCatalogEntry $Entry)
}

function Get-SgMissingProjects([object]$Config) {
    return @((Reconcile-SgRegistry $Config).projects | Where-Object { Test-SgProjectSurfaceMissing $_ })
}

function Test-SgProjectCatalogEntry([object]$Entry) {
    if (-not $Entry) { return $false }
    $path = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } else { [string]$Entry.path }
    if (-not (Test-Path -LiteralPath $path -PathType Container)) { return $false }
    try { return (Get-SgProjectKind $path) -eq [string]$Entry.kind } catch { return $false }
}

function Resolve-SgProjectCatalogEntry([object]$Config, [string]$Identity, [switch]$RequireRegistered) {
    if ([string]::IsNullOrWhiteSpace($Identity)) { throw 'Project identity is required.' }
    $entry = @(Get-SgProjectCatalog $Config | Where-Object { $_.Id -eq $Identity }) | Select-Object -First 1
    if ($entry -and (Test-SgProjectCatalogEntry $entry)) {
        if ($RequireRegistered -and -not $entry.IsRegistered) { throw "Project is not registered: $($entry.path)" }
        return $entry
    }
    Clear-SgProjectCatalogCache $Config
    $entry = @(Get-SgProjectCatalog $Config -ForceRefresh | Where-Object { $_.Id -eq $Identity }) | Select-Object -First 1
    if (-not $entry -or -not (Test-SgProjectCatalogEntry $entry)) { throw "Project surface is no longer available: $Identity" }
    if ($RequireRegistered -and -not $entry.IsRegistered) { throw "Project is not registered: $($entry.path)" }
    return $entry
}

function Sync-SgDiscoveredProjectMetadata([object]$Config, [object]$Candidate) {
    $identity = Get-SgRunnableIdentity $Candidate
    if (-not $identity -or -not ($Candidate.PSObject.Properties['rootPath'] -and $Candidate.rootPath)) { return $null }
    $rootPath = [IO.Path]::GetFullPath([string]$Candidate.rootPath).TrimEnd('\','/')
    $launchPath = [IO.Path]::GetFullPath([string]$Candidate.launchPath).TrimEnd('\','/')
    $name = Get-SgCanonicalSurfaceName $rootPath $launchPath
    $result = Invoke-SgRegistryMutation $Config {
        param($data)
        $entry = $data.projects | Where-Object { (Get-SgRunnableIdentity $_) -eq $identity } | Select-Object -First 1
        if ($entry) {
            $entry | Add-Member -NotePropertyName rootPath -NotePropertyValue $rootPath -Force
            $entry | Add-Member -NotePropertyName launchPath -NotePropertyValue $launchPath -Force
            $entry | Add-Member -NotePropertyName name -NotePropertyValue $name -Force
        }
    }
    return $result.projects | Where-Object { (Get-SgRunnableIdentity $_) -eq $identity } | Select-Object -First 1
}

function Read-SgNodeRecipe([string]$ProjectPath) {
    # Optional launch recipe for Node surfaces: a Doppler development scope and the
    # keys it may inject (the public allowlist, or the whole development/staging
    # config with inject: all). Secret values never enter launch artifacts.
    $path = Join-Path $ProjectPath '.shipglows.node.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $item = Get-Item -LiteralPath $path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Node launch recipe cannot be a reparse point.' }
    if ($item.Length -gt 65536) { throw 'Node launch recipe exceeds 64 KiB.' }
    try { $recipe = [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop } catch { throw 'Node launch recipe is not valid JSON.' }
    if ($null -ne $recipe -and $recipe -isnot [array] -and @($recipe.PSObject.Properties.Name) -ccontains 'server') { Confirm-SgNodeServerBlock $recipe }
    if ($null -ne $recipe -and $recipe -isnot [array] -and @($recipe.PSObject.Properties.Name) -ccontains 'sops') { return (Confirm-SgSopsNodeRecipe $ProjectPath $recipe) }
    $hasInject = $null -ne $recipe -and $recipe -isnot [array] -and @($recipe.PSObject.Properties.Name) -ccontains 'inject'
    $keys = if ($hasInject) { @('doppler','inject','publicEnvironment','schemaVersion') } else { @('doppler','publicEnvironment','schemaVersion') }
    if ($null -ne $recipe -and $recipe -isnot [array] -and $recipe.PSObject.Properties['server']) { $keys = @($keys + 'server' | Sort-Object) }
    if ($null -eq $recipe -or $recipe -is [array] -or (@($recipe.PSObject.Properties.Name | Sort-Object) -join ',') -cne ($keys -join ',')) { throw 'Node launch recipe fields are invalid.' }
    if ($recipe.schemaVersion -cne 'shipglows.node-recipe.v1') { throw 'Unsupported Node launch recipe version.' }
    if ($hasInject -and ($recipe.inject -isnot [string] -or $recipe.inject -cnotin @('public','all'))) { throw 'Node recipe inject must be "public" or "all".' }
    $injectAll = $hasInject -and $recipe.inject -ceq 'all'
    $recipe | Add-Member -NotePropertyName injectAll -NotePropertyValue $injectAll -Force
    if ($recipe.publicEnvironment -isnot [array]) { throw 'Node recipe publicEnvironment must be an array.' }
    foreach ($key in $recipe.publicEnvironment) {
        if ($key -isnot [string] -or $key -cnotmatch '^[A-Z][A-Z0-9_]{0,95}$' -or $key -match '(SECRET|PASSWORD|TOKEN|PRIVATE_KEY)') { throw 'Node recipe publicEnvironment contains a non-public or invalid key.' }
    }
    if (@($recipe.publicEnvironment | Select-Object -Unique).Count -ne $recipe.publicEnvironment.Count) { throw 'Node recipe publicEnvironment contains duplicate keys.' }
    $dopplerNone = $recipe.doppler -is [string] -and $recipe.doppler -ceq 'NONE'
    # A production scope is accepted only with an explicit productionPublicOnly: true
    # opt-in; the launcher still injects nothing beyond publicEnvironment.
    $productionScope = -not $dopplerNone -and $null -ne $recipe.doppler -and $recipe.doppler -isnot [string] -and @($recipe.doppler.PSObject.Properties.Name) -ccontains 'productionPublicOnly'
    $dopplerFields = if ($productionScope) { 'config,productionPublicOnly,project' } else { 'config,project' }
    $configPattern = if ($productionScope) { '^(prd|prod|production)(_[a-zA-Z0-9_-]+)?$' } else { '^(dev|stg|staging)(_[a-zA-Z0-9_-]+)?$' }
    if (-not $dopplerNone -and ($null -eq $recipe.doppler -or $recipe.doppler -is [string] -or (@($recipe.doppler.PSObject.Properties.Name | Sort-Object) -join ',') -cne $dopplerFields -or $recipe.doppler.project -isnot [string] -or $recipe.doppler.project -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$' -or $recipe.doppler.config -isnot [string] -or $recipe.doppler.config -cnotmatch $configPattern -or ($productionScope -and ($recipe.doppler.productionPublicOnly -isnot [bool] -or -not $recipe.doppler.productionPublicOnly)))) { throw 'Node recipe must declare Doppler as NONE or provide an exact development/staging project and config (a production config requires productionPublicOnly: true).' }
    if ($injectAll) {
        # Whole-config injection is a development convenience: never production, never with Doppler NONE,
        # and never next to an allowlist that would look like a filter.
        if ($dopplerNone -or $productionScope) { throw 'Node recipe inject "all" requires a development/staging Doppler config.' }
        if ($recipe.publicEnvironment.Count -ne 0) { throw 'Node recipe inject "all" requires an empty publicEnvironment.' }
    } elseif (-not $dopplerNone -and $recipe.publicEnvironment.Count -eq 0) { throw 'Node recipe with Doppler must list the public keys it injects.' }
    return $recipe
}

function Add-SgNodeRecipeLauncher([string]$ProjectPath, [string]$Command, [string[]]$PreserveEnvironment = @()) {
    # Wrap the managed `call "<tool>" ...` command so Doppler injects only the declared keys,
    # or the whole development/staging config when the recipe opts into inject: all.
    # PreserveEnvironment names managed values (the assigned PORT) that a secret never overrides.
    $recipe = Read-SgNodeRecipe $ProjectPath
    $preserve = @($PreserveEnvironment | Where-Object { $_ -cmatch '^[A-Z][A-Z0-9_]{0,95}$' })
    if ($recipe -and $recipe.PSObject.Properties['sopsFile']) {
        $keys = if ($recipe.injectAll) { @() } else { @($recipe.publicEnvironment) }
        return (ConvertTo-SgSopsLaunchCommand $recipe.sopsFile $keys $Command 'Node' $preserve)
    }
    if (-not $recipe -or ($recipe.doppler -is [string] -and $recipe.doppler -ceq 'NONE')) { return $Command }
    $doppler = Get-SgCommandPath @('doppler.exe')
    if (-not $doppler) { throw 'The declared Node recipe requires Doppler. No unauthenticated fallback is allowed.' }
    if (-not $Command.StartsWith('call "')) { throw 'Node launch command cannot be wrapped by its Doppler recipe.' }
    $only = if ($recipe.injectAll) { '' } else { "--only-secrets $(@($recipe.publicEnvironment) -join ',') " }
    $keep = if ($preserve.Count -gt 0) { "--preserve-env=$($preserve -join ',') " } else { '' }
    return "call `"$doppler`" run --project $($recipe.doppler.project) --config $($recipe.doppler.config) $only$keep--no-fallback --no-check-version --silent -- " + $Command.Substring(5)
}

function Confirm-SgNodeServerBlock([object]$Recipe) {
    # Opt-in plain Node server: the package.json script ShipGlows runs (with PORT set to the
    # assigned port) and an optional loopback path that must answer 2xx before the session is ready.
    $server = $Recipe.server
    if ($null -eq $server -or $server -is [string] -or $server -is [array] -or $server -is [ValueType]) { throw 'Node recipe server must be an object such as { "script": "start", "readiness": "/health" }.' }
    $fields = @($server.PSObject.Properties | ForEach-Object { $_.Name } | Sort-Object) -join ','
    if ($fields -cnotin @('script','readiness,script')) { throw 'Node recipe server fields are invalid; expected script and an optional readiness path.' }
    if ($server.script -isnot [string] -or $server.script -cnotmatch '^[A-Za-z0-9][A-Za-z0-9:._-]{0,63}$') { throw 'Node recipe server script must name a package.json script such as start.' }
    if ($server.PSObject.Properties['readiness'] -and ($server.readiness -isnot [string] -or $server.readiness -cnotmatch '^/[A-Za-z0-9._~/-]{0,127}$' -or $server.readiness -match '(^|/)\.\.(/|$)')) { throw 'Node recipe server readiness must be a local path such as /health.' }
}

function Test-SgNodeServerRecipe([string]$ProjectPath) {
    # Cheap detection of the explicit opt-in: a .shipglows.node.json with a server block next to
    # package.json. Full validation happens at launch, so a broken file never hides other surfaces.
    $path = Join-Path $ProjectPath '.shipglows.node.json'
    if (-not [IO.File]::Exists($path) -or -not [IO.File]::Exists((Join-Path $ProjectPath 'package.json'))) { return $false }
    try {
        $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt 65536) { return $false }
        $recipe = [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop
    } catch { return $false }
    return $null -ne $recipe -and $recipe -isnot [array] -and $recipe -isnot [string] -and @($recipe.PSObject.Properties.Name) -ccontains 'server'
}

function Get-SgNodeServerReadinessPath([string]$ProjectPath) {
    $recipe = Read-SgNodeRecipe $ProjectPath
    if ($recipe -and $recipe.PSObject.Properties['server'] -and $recipe.server.PSObject.Properties['readiness']) { return [string]$recipe.server.readiness }
    return ''
}

function Get-SgSopsCheckoutRoot([string]$ProjectPath) {
    $current = [IO.Path]::GetFullPath($ProjectPath).TrimEnd('\')
    while ($current) {
        if (Test-Path -LiteralPath (Join-Path $current '.git')) { return $current }
        $parent = Split-Path $current -Parent
        if (-not $parent -or $parent -eq $current) { break }
        $current = $parent
    }
    return $null
}

function Resolve-SgSopsSecretsFile([string]$ProjectPath, [object]$Declaration, [string]$Label) {
    # A SOPS development secrets file: an encrypted dotenv named after its config under a secrets
    # folder of the same Git checkout. Every value must be encrypted; production files are refused.
    if ($null -eq $Declaration -or $Declaration -is [string] -or $Declaration -is [array] -or (@($Declaration.PSObject.Properties.Name) -join ',') -cne 'file' -or $Declaration.file -isnot [string]) { throw "$Label recipe must declare sops as { `"file`": `"secrets/dev.sops.env`" }." }
    $relative = [string]$Declaration.file
    if ($relative -cnotmatch '^(\.\./){0,3}secrets/(dev|stg|staging)(_[a-z0-9-]+)?\.sops\.env$') { throw "$Label recipe sops file must be a development/staging secrets/<config>.sops.env path." }
    $full = [IO.Path]::GetFullPath((Join-Path $ProjectPath $relative.Replace('/','\')))
    $checkout = Get-SgSopsCheckoutRoot $ProjectPath
    if (-not $checkout -or -not $full.StartsWith($checkout.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "$Label recipe sops file must stay inside the project's Git checkout." }
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { throw "$Label recipe sops file was not found: $relative" }
    $item = Get-Item -LiteralPath $full -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "$Label recipe sops file cannot be a reparse point." }
    if ($item.Length -gt 1048576) { throw "$Label recipe sops file exceeds 1 MiB." }
    $encrypted = $false
    foreach ($line in [IO.File]::ReadAllLines($full)) {
        if ($line -match '^\s*(#.*)?$') { continue }
        if ($line -cmatch '^sops_mac=ENC\[') { $encrypted = $true; continue }
        if ($line -cmatch '^sops_[a-z0-9_]+=') { continue }
        if ($line -cnotmatch '^[A-Za-z_][A-Za-z0-9_]*=ENC\[AES256_GCM,') { throw "$Label recipe sops file holds an unencrypted value; re-encrypt it with sops." }
    }
    if (-not $encrypted) { throw "$Label recipe sops file is not SOPS-encrypted." }
    return $full
}

function Confirm-SgSopsNodeRecipe([string]$ProjectPath, [object]$Recipe) {
    # Same contract as the Doppler recipe, with an encrypted file in place of the Doppler scope.
    $hasInject = @($Recipe.PSObject.Properties.Name) -ccontains 'inject'
    $keys = if ($hasInject) { @('inject','publicEnvironment','schemaVersion','sops') } else { @('publicEnvironment','schemaVersion','sops') }
    if ($Recipe.PSObject.Properties['server']) { $keys = @($keys + 'server' | Sort-Object) }
    if ((@($Recipe.PSObject.Properties.Name | Sort-Object) -join ',') -cne ($keys -join ',')) { throw 'Node launch recipe fields are invalid.' }
    if ($Recipe.schemaVersion -cne 'shipglows.node-recipe.v1') { throw 'Unsupported Node launch recipe version.' }
    if ($hasInject -and ($Recipe.inject -isnot [string] -or $Recipe.inject -cnotin @('public','all'))) { throw 'Node recipe inject must be "public" or "all".' }
    if ($Recipe.publicEnvironment -isnot [array]) { throw 'Node recipe publicEnvironment must be an array.' }
    foreach ($key in $Recipe.publicEnvironment) {
        if ($key -isnot [string] -or $key -cnotmatch '^[A-Z][A-Z0-9_]{0,95}$' -or $key -match '(SECRET|PASSWORD|TOKEN|PRIVATE_KEY)') { throw 'Node recipe publicEnvironment contains a non-public or invalid key.' }
    }
    if (@($Recipe.publicEnvironment | Select-Object -Unique).Count -ne $Recipe.publicEnvironment.Count) { throw 'Node recipe publicEnvironment contains duplicate keys.' }
    $injectAll = $hasInject -and $Recipe.inject -ceq 'all'
    if ($injectAll -and $Recipe.publicEnvironment.Count -ne 0) { throw 'Node recipe inject "all" requires an empty publicEnvironment.' }
    if (-not $injectAll -and $Recipe.publicEnvironment.Count -eq 0) { throw 'Node recipe with sops must list the public keys it injects.' }
    $Recipe | Add-Member -NotePropertyName injectAll -NotePropertyValue $injectAll -Force
    $Recipe | Add-Member -NotePropertyName sopsFile -NotePropertyValue (Resolve-SgSopsSecretsFile $ProjectPath $Recipe.sops 'Node') -Force
    return $Recipe
}

function ConvertTo-SgSopsLaunchCommand([string]$SecretsFile, [string[]]$Keys, [string]$Command, [string]$Label, [string[]]$PreserveEnvironment = @()) {
    # Wrap a managed `call "<tool>" ... & rem <signature>` command: ShipGlows.SecretRun.ps1 decrypts the
    # file in memory and starts the original command with those values. The command travels base64-encoded
    # (no nested quoting) and the signature stays on the outer command line for process discovery.
    $sops = Get-SgCommandPath @('sops.exe')
    if (-not $sops) { throw "The declared $Label recipe requires sops. No unauthenticated fallback is allowed." }
    if (-not $Command.StartsWith('call "')) { throw "$Label launch command cannot be wrapped by its sops recipe." }
    $body = $Command.Substring(5)
    $marker = $body.LastIndexOf(' & rem ')
    if ($marker -lt 1) { throw "$Label launch command has no managed signature." }
    $helper = Join-Path $PSScriptRoot 'ShipGlows.SecretRun.ps1'
    if (-not (Test-Path -LiteralPath $helper -PathType Leaf)) { throw 'The ShipGlows secrets helper is missing from the runtime.' }
    $pwsh = Resolve-SgPowerShellExecutable
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($body.Substring(0, $marker)))
    $declared = @($Keys | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $only = if ($declared.Count -gt 0) { " -Keys $($declared -join ',')" } else { '' }
    $kept = @($PreserveEnvironment | Where-Object { $_ -cmatch '^[A-Z][A-Z0-9_]{0,95}$' })
    $keep = if ($kept.Count -gt 0) { " -PreserveKeys $($kept -join ',')" } else { '' }
    return "call `"$pwsh`" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$helper`" -SopsPath `"$sops`" -SecretsFile `"$SecretsFile`"$only$keep -CommandBase64 $encoded" + $body.Substring($marker)
}

function Read-SgPythonRecipe([string]$ProjectPath) {
    # Optional launch recipe for Python/FastAPI surfaces: the uvicorn application and a
    # Doppler development/staging scope injected whole into the API process. Production
    # configs are refused outright; secret values never enter launch artifacts.
    $path = Join-Path $ProjectPath '.shipglows.python.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $item = Get-Item -LiteralPath $path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Python launch recipe cannot be a reparse point.' }
    if ($item.Length -gt 65536) { throw 'Python launch recipe exceeds 64 KiB.' }
    try { $recipe = [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop } catch { throw 'Python launch recipe is not valid JSON.' }
    if ($null -eq $recipe -or $recipe -is [array] -or (@($recipe.PSObject.Properties.Name | Sort-Object) -join ',') -cne 'app,doppler,schemaVersion') { throw 'Python launch recipe fields are invalid.' }
    if ($recipe.schemaVersion -cne 'shipglows.python-recipe.v1') { throw 'Unsupported Python launch recipe version.' }
    if ($recipe.app -isnot [string] -or $recipe.app -cnotmatch '^[A-Za-z_][A-Za-z0-9_]{0,63}(\.[A-Za-z_][A-Za-z0-9_]{0,63}){0,7}:[A-Za-z_][A-Za-z0-9_]{0,63}$') { throw 'Python recipe app must be a uvicorn target such as api.main:app.' }
    $modulePath = Join-Path $ProjectPath ($recipe.app.Split(':')[0].Replace('.','\'))
    if (-not (Test-Path -LiteralPath "$modulePath.py" -PathType Leaf) -and -not (Test-Path -LiteralPath (Join-Path $modulePath '__init__.py') -PathType Leaf)) { throw "Python recipe app module '$($recipe.app.Split(':')[0])' was not found in the project." }
    $dopplerNone = $recipe.doppler -is [string] -and $recipe.doppler -ceq 'NONE'
    if (-not $dopplerNone -and ($null -eq $recipe.doppler -or $recipe.doppler -is [string] -or (@($recipe.doppler.PSObject.Properties.Name | Sort-Object) -join ',') -cne 'config,project' -or $recipe.doppler.project -isnot [string] -or $recipe.doppler.project -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$' -or $recipe.doppler.config -isnot [string] -or $recipe.doppler.config -cnotmatch '^(dev|stg|staging)(_[a-zA-Z0-9_-]+)?$')) { throw 'Python recipe must declare Doppler as NONE or provide an exact development/staging project and config.' }
    return $recipe
}

function Add-SgPythonRecipeLauncher([string]$ProjectPath, [string]$Command) {
    # Wrap the managed `call "<python>" ...` command so Doppler injects the declared development config.
    $recipe = Read-SgPythonRecipe $ProjectPath
    if (-not $recipe -or ($recipe.doppler -is [string] -and $recipe.doppler -ceq 'NONE')) { return $Command }
    $doppler = Get-SgCommandPath @('doppler.exe')
    if (-not $doppler) { throw 'The declared Python recipe requires Doppler. No unauthenticated fallback is allowed.' }
    if (-not $Command.StartsWith('call "')) { throw 'Python launch command cannot be wrapped by its Doppler recipe.' }
    return "call `"$doppler`" run --project $($recipe.doppler.project) --config $($recipe.doppler.config) --no-fallback --no-check-version --silent -- " + $Command.Substring(5)
}

function Get-SgCommandSignature([string]$ProjectPath, [string]$Kind, [int]$Port) {
    return "ShipGlows:${Kind}:${Port}:$([IO.Path]::GetFullPath($ProjectPath))"
}

function Get-SgPnpmWorkspaceRelativePath([string]$RootPath, [string]$ProjectPath) {
    $projectFull = [IO.Path]::GetFullPath($ProjectPath).TrimEnd('\','/')
    return $projectFull.Substring($RootPath.Length).Trim('\','/').Replace('\','/')
}

function Get-SgPnpmWorkspacePatterns([string]$WorkspaceFile) {
    # Reads the top-level packages: list only; anything else is ignored so the caller can decide how to treat an unparsed file.
    $patterns = New-Object Collections.Generic.List[string]
    $inPackages = $false
    foreach ($line in [IO.File]::ReadAllLines($WorkspaceFile)) {
        if ($line -match '^\s*(#|$)') { continue }
        if ($line -match '^packages\s*:\s*(#.*)?$') { $inPackages = $true; continue }
        if ($line -match '^[^\s-]') { $inPackages = $false; continue }
        if ($inPackages -and $line -match '^\s*-\s*(?:"([^"]+)"|''([^'']+)''|([^\s#''"]+))\s*(?:#.*)?$') {
            $value = if ($Matches[1]) { $Matches[1] } elseif ($Matches[2]) { $Matches[2] } else { $Matches[3] }
            $negate = $value.StartsWith('!')
            $body = $value.TrimStart('!').Replace('\','/')
            while ($body.StartsWith('./')) { $body = $body.Substring(2) }
            $patterns.Add(($(if ($negate) { '!' } else { '' }) + $body.TrimEnd('/')))
        }
    }
    return @($patterns)
}

function Test-SgPnpmWorkspaceGlob([string]$Pattern, [string]$RelativePath) {
    # Supports the pnpm subset used for workspace packages: "*" (one segment), "**" (any depth) and literal segments.
    $regex = '(?i)^'
    $index = 0
    while ($index -lt $Pattern.Length) {
        $rest = $Pattern.Substring($index)
        if ($rest.StartsWith('**/')) { $regex += '(?:.*/)?'; $index += 3; continue }
        if ($rest.StartsWith('**')) { $regex += '.*'; $index += 2; continue }
        if ($Pattern[$index] -eq '*') { $regex += '[^/]*'; $index++; continue }
        $regex += [regex]::Escape([string]$Pattern[$index])
        $index++
    }
    return [regex]::IsMatch($RelativePath, $regex + '$')
}

function Get-SgNodePackageWorkspacePatterns([string]$RootPath) {
    # npm and yarn declare workspaces in package.json as an array or as { packages: [...] }; a leading '!' excludes, as in pnpm.
    $patterns = New-Object Collections.Generic.List[string]
    $package = Read-SgNodePackage $RootPath
    if (-not $package -or -not $package.PSObject.Properties['workspaces'] -or -not $package.workspaces) { return @() }
    $value = $package.workspaces
    $entries = if ($value.PSObject.Properties['packages']) { @($value.packages) } else { @($value) }
    foreach ($entry in $entries) {
        $text = ([string]$entry).Trim()
        $body = $text.TrimStart('!').Replace('\','/')
        while ($body.StartsWith('./')) { $body = $body.Substring(2) }
        $body = $body.TrimEnd('/')
        if ($body) { $patterns.Add($(if ($text.StartsWith('!')) { '!' } else { '' }) + $body) }
    }
    return @($patterns)
}

function Test-SgPnpmWorkspaceMembership([string]$RootPath, [string]$ProjectPath) {
    # A pnpm root needs both its lock and its workspace file; an npm or yarn root is any package.json that declares workspaces.
    $pnpmRoot = (Test-Path -LiteralPath (Join-Path $RootPath 'pnpm-lock.yaml') -PathType Leaf) -and (Test-Path -LiteralPath (Join-Path $RootPath 'pnpm-workspace.yaml') -PathType Leaf)
    $packagePatterns = @(Get-SgNodePackageWorkspacePatterns $RootPath)
    if (-not $pnpmRoot -and $packagePatterns.Count -eq 0) { return $false }
    $relative = Get-SgPnpmWorkspaceRelativePath $RootPath $ProjectPath
    if (-not $relative) { return $false }
    $patterns = New-Object Collections.Generic.List[string]
    if ($pnpmRoot) { $patterns.AddRange([string[]]@(Get-SgPnpmWorkspacePatterns (Join-Path $RootPath 'pnpm-workspace.yaml'))) }
    $patterns.AddRange([string[]]$packagePatterns)
    # When the packages list cannot be read, a project inside a root with a pnpm lock is accepted.
    if ($patterns.Count -eq 0) { return $pnpmRoot }
    $included = $false
    foreach ($pattern in $patterns) {
        if ($pattern.StartsWith('!')) {
            if (Test-SgPnpmWorkspaceGlob $pattern.Substring(1) $relative) { return $false }
        } elseif (Test-SgPnpmWorkspaceGlob $pattern $relative) { $included = $true }
    }
    return $included
}

function Get-SgPnpmWorkspaceRoot([string]$ProjectPath) {
    $directory = [IO.Path]::GetFullPath($ProjectPath).TrimEnd('\','/')
    # A repository boundary ends the search so a project never adopts a workspace from outside its repo.
    if (Test-Path -LiteralPath (Join-Path $directory '.git')) { return $null }
    for ($level = 1; $level -le 5; $level++) {
        $parent = [IO.Path]::GetDirectoryName($directory)
        if (-not $parent -or $parent -eq $directory) { return $null }
        $directory = $parent
        if (Test-SgPnpmWorkspaceMembership $directory $ProjectPath) { return $directory }
        if (Test-Path -LiteralPath (Join-Path $directory '.git')) { return $null }
    }
    return $null
}

function Get-SgNodeDependencyWorkspace([string]$ProjectPath) {
    # Only a project without its own pnpm or npm lock is installed from a surrounding pnpm workspace.
    if (Test-Path -LiteralPath (Join-Path $ProjectPath 'pnpm-lock.yaml') -PathType Leaf) { return $null }
    if ((Test-Path -LiteralPath (Join-Path $ProjectPath 'package-lock.json') -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $ProjectPath 'npm-shrinkwrap.json') -PathType Leaf)) { return $null }
    return Get-SgPnpmWorkspaceRoot $ProjectPath
}

function ConvertFrom-SgPubYamlScalar([string]$Value) {
    $text = $Value.Trim()
    if ($text.Length -ge 2 -and (($text[0] -eq '"' -and $text[-1] -eq '"') -or ($text[0] -eq "'" -and $text[-1] -eq "'"))) { $text = $text.Substring(1, $text.Length - 2) }
    return $text
}

# Reads the `path:` entries of one pubspec's dependencies, dev_dependencies and
# dependency_overrides (block or inline map form), resolved against that pubspec.
# A git dependency's nested `path:` sits deeper than the package properties and is ignored.
function Get-SgPubPathDependencyDirectories([string]$PubspecPath) {
    $directory = Split-Path -Parent $PubspecPath
    $sections = @('dependencies','dev_dependencies','dependency_overrides')
    $directories = New-Object Collections.Generic.List[string]
    $section = $null; $packageIndent = -1; $propertyIndent = -1; $package = $null
    foreach ($rawLine in [IO.File]::ReadAllLines($PubspecPath)) {
        $line = ($rawLine -replace '(^|\s)#.*$', '').TrimEnd()
        if (-not $line.Trim()) { continue }
        $indent = $line.Length - $line.TrimStart().Length
        if ($indent -eq 0) {
            $section = if ($line -match '^([a-z_]+)\s*:\s*$' -and $Matches[1] -in $sections) { $Matches[1] } else { $null }
            $packageIndent = -1; $package = $null
            continue
        }
        if (-not $section) { continue }
        $declared = $null
        if ($packageIndent -lt 0 -or $indent -le $packageIndent) {
            $packageIndent = $indent; $propertyIndent = -1; $package = $null
            if ($line -match '^\s*([A-Za-z0-9_]+)\s*:\s*(.*)$') {
                $package = $Matches[1]
                if ($Matches[2] -match '^\{(?:.*[,\s])?path\s*:\s*([^,}]+)') { $declared = $Matches[1] }
            }
        } elseif ($package) {
            if ($propertyIndent -lt 0) { $propertyIndent = $indent }
            if ($indent -eq $propertyIndent -and $line -match '^\s*path\s*:\s*(.+)$') { $declared = $Matches[1] }
        }
        if (-not $declared) { continue }
        # An unparsable path is left for pub get to report.
        try { $directories.Add([IO.Path]::GetFullPath([IO.Path]::Combine($directory, (ConvertFrom-SgPubYamlScalar $declared))).TrimEnd('\','/')) } catch { continue }
    }
    return @($directories)
}

# Pub resolves path packages from their own pubspec, so a change there (for
# example a new transitive path package) needs a pub get even when the
# project's pubspec.yaml and pubspec.lock are untouched.
function Get-SgPubPathDependencyClosure([string]$ProjectPath) {
    $root = [IO.Path]::GetFullPath($ProjectPath).TrimEnd('\','/')
    $seen = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    [void]$seen.Add($root)
    $pending = New-Object 'Collections.Generic.Queue[string]'
    $pending.Enqueue($root)
    $closure = New-Object Collections.Generic.List[string]
    while ($pending.Count -gt 0) {
        $current = $pending.Dequeue()
        # Only the root's pubspec_overrides.yaml is honored by pub.
        $manifests = @('pubspec.yaml') + $(if ($current -eq $root) { @('pubspec_overrides.yaml') } else { @() })
        foreach ($manifest in $manifests) {
            $pubspec = Join-Path $current $manifest
            # A missing path package cannot be fingerprinted; pub get reports it.
            if (-not (Test-Path -LiteralPath $pubspec -PathType Leaf)) { continue }
            foreach ($dependency in @(Get-SgPubPathDependencyDirectories $pubspec)) {
                if ($seen.Add($dependency)) { $closure.Add($dependency); $pending.Enqueue($dependency) }
            }
        }
    }
    return @($closure)
}

function Get-SgDependencyRelativeLabel([string]$BaseDirectory, [string]$Path) {
    $base = New-Object Uri (($BaseDirectory.TrimEnd('\','/') + '\').ToLowerInvariant())
    $target = New-Object Uri (($Path.TrimEnd('\','/') + '\').ToLowerInvariant())
    return [Uri]::UnescapeDataString($base.MakeRelativeUri($target).ToString()).TrimEnd('/')
}

function Get-SgDependencyInputs([string]$ProjectPath, [string]$Kind) {
    $node = $Kind -in @('astro','vite','browser-extension','tauri','obsidian-plugin','node-server')
    $names = if ($node) {
        @('package.json','pnpm-lock.yaml','package-lock.json','npm-shrinkwrap.json')
    } elseif ($Kind -eq 'python') {
        @('pyproject.toml','uv.lock','requirements.txt')
    } else {
        @('pubspec.yaml','pubspec.lock','pubspec_overrides.yaml')
    }
    $paths = @($names | ForEach-Object { Join-Path $ProjectPath $_ } | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
    if ($node) {
        $workspaceRoot = Get-SgNodeDependencyWorkspace $ProjectPath
        if ($workspaceRoot) {
            foreach ($name in @('package.json','pnpm-lock.yaml','pnpm-workspace.yaml','package-lock.json','npm-shrinkwrap.json')) {
                $path = Join-Path $workspaceRoot $name
                if (Test-Path -LiteralPath $path -PathType Leaf) { $paths += $path }
            }
        }
    }
    $projectBase = $ProjectPath.TrimEnd('\','/')
    $inputs = @($paths | ForEach-Object {
        # Workspace-root inputs live outside the project; label them by their own path so they cannot collide with project files.
        $label = if ($_.StartsWith("$projectBase\", [StringComparison]::OrdinalIgnoreCase)) { $_.Substring($projectBase.Length).TrimStart('\','/').ToLowerInvariant() } else { 'workspace-root/' + (Split-Path -Leaf $_).ToLowerInvariant() }
        [pscustomobject]@{Label=$label;Path=$_}
    })
    if (-not $node -and $Kind -ne 'python') {
        foreach ($dependency in @(Get-SgPubPathDependencyClosure $ProjectPath)) {
            $directoryLabel = 'path-dependency/' + (Get-SgDependencyRelativeLabel $projectBase $dependency)
            foreach ($name in @('pubspec.yaml','pubspec.lock')) {
                $path = Join-Path $dependency $name
                if (Test-Path -LiteralPath $path -PathType Leaf) { $inputs += [pscustomobject]@{Label="$directoryLabel/$name";Path=$path} }
            }
        }
    }
    return @($inputs | Sort-Object Path)
}

function Get-SgDependencyInputHashes([string]$ProjectPath, [string]$Kind) {
    $hashes = [ordered]@{}
    foreach ($entry in @(Get-SgDependencyInputs $ProjectPath $Kind)) { $hashes[$entry.Label] = (Get-FileHash -LiteralPath $entry.Path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant() }
    return $hashes
}

function New-SgDependencyPlan([string]$ProjectPath, [string]$Kind) {
    if ($Kind -in @('astro','vite','browser-extension','tauri','obsidian-plugin','node-server')) {
        $workspaceRoot = Get-SgNodeDependencyWorkspace $ProjectPath
        if ($workspaceRoot) {
            $packageManager=Get-SgNodePackageManager $ProjectPath $workspaceRoot
            if ($packageManager.Name -eq 'npm') {
                # npm and yarn workspaces install every member from the root lockfile; there is no per-member filter.
                $rootNpmLock=(Test-Path -LiteralPath (Join-Path $workspaceRoot 'package-lock.json') -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $workspaceRoot 'npm-shrinkwrap.json') -PathType Leaf)
                [string[]]$npmArguments=if($rootNpmLock){@('ci')}else{@('install')}
                return [pscustomobject]@{Manager=$packageManager.Manager;Arguments=$npmArguments;BootstrapArguments=@();ArtifactStrategy="node-$Kind-npm-workspace";SuppressNpmLock=(-not$rootNpmLock);WorkingDirectory=$workspaceRoot}
            }
            $relative=Get-SgPnpmWorkspaceRelativePath $workspaceRoot $ProjectPath
            [string[]]$arguments=@($packageManager.PrefixArguments)+@('install','--frozen-lockfile','--filter',"./$relative")
            $managerLabel=if($packageManager.Pinned){'corepack-pnpm'}else{$packageManager.Name}
            return [pscustomobject]@{Manager=$packageManager.Manager;Arguments=$arguments;BootstrapArguments=@();ArtifactStrategy="node-$Kind-$managerLabel-workspace";SuppressNpmLock=$false;WorkingDirectory=$workspaceRoot}
        }
        $pnpmLock=Test-Path -LiteralPath (Join-Path $ProjectPath 'pnpm-lock.yaml') -PathType Leaf
        $npmLock=(Test-Path -LiteralPath (Join-Path $ProjectPath 'package-lock.json') -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $ProjectPath 'npm-shrinkwrap.json') -PathType Leaf)
        $packageManager=Get-SgNodePackageManager $ProjectPath
        [string[]]$arguments=if($pnpmLock){@($packageManager.PrefixArguments)+@('install','--frozen-lockfile')}elseif($npmLock){@('ci')}else{@('install')}
        $managerLabel=if($packageManager.Pinned){'corepack-pnpm'}else{$packageManager.Name}
        return [pscustomobject]@{Manager=$packageManager.Manager;Arguments=$arguments;BootstrapArguments=@();ArtifactStrategy="node-$Kind-$managerLabel";SuppressNpmLock=(-not$pnpmLock-and-not$npmLock);WorkingDirectory=$ProjectPath}
    }
    if($Kind-eq'python'){
        $manager=Get-SgCommandPath @('uv.exe','uv.cmd','uv');if(-not$manager){throw 'uv is required for Python projects. Install uv, then retry.'}
        $venv=Join-Path $ProjectPath '.venv';$python=Join-Path $venv 'Scripts\python.exe'
        if(Test-Path -LiteralPath (Join-Path $ProjectPath 'uv.lock') -PathType Leaf){$arguments=@('sync','--locked');$bootstrap=@();$artifact='python-uv-lock'}
        elseif(Test-Path -LiteralPath (Join-Path $ProjectPath 'requirements.txt') -PathType Leaf){$arguments=@('pip','install','--python',$python,'-r',(Join-Path $ProjectPath 'requirements.txt'));$bootstrap=@('venv',$venv);$artifact='python-requirements-venv'}
        else{throw 'Python project requires uv.lock or requirements.txt in V1.'}
        return [pscustomobject]@{Manager=[IO.Path]::GetFullPath($manager);Arguments=[string[]]$arguments;BootstrapArguments=[string[]]$bootstrap;ArtifactStrategy=$artifact;SuppressNpmLock=$false;WorkingDirectory=$ProjectPath}
    }
    $manager=Get-SgFlutterCommandPath;if(-not$manager){throw 'Flutter SDK is not available on PATH.'}
    return [pscustomobject]@{Manager=[IO.Path]::GetFullPath($manager);Arguments=[string[]]@('pub','get');BootstrapArguments=@();ArtifactStrategy='flutter-package-config';SuppressNpmLock=$false;WorkingDirectory=$ProjectPath}
}

function Get-SgDependencyDigest([string]$ProjectPath, [string]$Kind, [object]$Plan, [Collections.IDictionary]$InputHashes = $null) {
    if ($null -eq $InputHashes) { $InputHashes = Get-SgDependencyInputHashes $ProjectPath $Kind }
    if ($InputHashes.Count -eq 0) { throw "No dependency manifest found for $Kind." }
    $projectBase = $ProjectPath.TrimEnd('\','/')
    $builder = New-Object Text.StringBuilder
    [void]$builder.AppendLine('schemaVersion=2')
    [void]$builder.AppendLine("kind=$Kind")
    [void]$builder.AppendLine("manager=$([string]$Plan.Manager)")
    [void]$builder.AppendLine("arguments=$(@($Plan.Arguments)|ConvertTo-Json -Compress)")
    [void]$builder.AppendLine("bootstrapArguments=$(@($Plan.BootstrapArguments)|ConvertTo-Json -Compress)")
    [void]$builder.AppendLine("artifactStrategy=$([string]$Plan.ArtifactStrategy)")
    $workingDirectory = if ($Plan.PSObject.Properties['WorkingDirectory']) { [string]$Plan.WorkingDirectory } else { '' }
    if ($workingDirectory -and $workingDirectory.TrimEnd('\','/') -ne $projectBase) { [void]$builder.AppendLine("workingDirectory=$($workingDirectory.TrimEnd('\','/').ToLowerInvariant())") }
    foreach ($label in @($InputHashes.Keys)) { [void]$builder.AppendLine("$label=$($InputHashes[$label])") }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($builder.ToString())))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Test-SgDependencyArtifacts([string]$ProjectPath, [string]$Kind) {
    if ($Kind -eq 'browser-extension') {
        # A plain extension (no WXT, no crxjs) built by its own Node scripts may declare no
        # dependency at all: npm then writes no node_modules, and nothing else is expected.
        $extensionPackage = Read-SgNodePackage $ProjectPath
        if (-not (Get-SgBrowserExtensionFramework $extensionPackage) -and @(Get-SgNodeDependencyNames $extensionPackage).Count -eq 0) { return $true }
    }
    if ($Kind -in @('astro','vite','browser-extension','tauri','obsidian-plugin','node-server')) {
        # Workspace members may own no node_modules; an npm workspace hoists every package to the root, and a pnpm workspace root holds .modules.yaml.
        $nodeModules = Join-Path $ProjectPath 'node_modules'
        $workspaceRoot=Get-SgNodeDependencyWorkspace $ProjectPath
        $installModules=if($workspaceRoot){Join-Path $workspaceRoot 'node_modules'}else{$nodeModules}
        if (-not (Test-Path -LiteralPath $installModules -PathType Container)) { return $false }
        # pnpm workspaces write .modules.yaml to the root node_modules; the project keeps its own symlinked node_modules.
        if($workspaceRoot -and -not (Test-Path -LiteralPath (Join-Path $workspaceRoot 'pnpm-lock.yaml') -PathType Leaf)){$managerArtifact=Test-Path -LiteralPath (Join-Path $installModules '.package-lock.json') -PathType Leaf}
        elseif($workspaceRoot){$managerArtifact=(Test-Path -LiteralPath (Join-Path $installModules '.modules.yaml') -PathType Leaf)-or(Test-Path -LiteralPath (Join-Path $nodeModules '.modules.yaml') -PathType Leaf)}
        elseif(Test-Path -LiteralPath (Join-Path $ProjectPath 'pnpm-lock.yaml') -PathType Leaf){$managerArtifact=Test-Path -LiteralPath (Join-Path $nodeModules '.modules.yaml') -PathType Leaf}
        else{$managerArtifact=Test-Path -LiteralPath (Join-Path $nodeModules '.package-lock.json') -PathType Leaf}
        $frameworkExists={ param([string]$Relative) (Test-Path -LiteralPath (Join-Path $nodeModules $Relative) -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $installModules $Relative) -PathType Leaf) }
        if($Kind-eq'browser-extension'){
            # WXT projects install wxt; only crxjs projects carry @crxjs/vite-plugin.
            $frameworkPackage=if((Get-SgBrowserExtensionFramework (Read-SgNodePackage $ProjectPath))-eq'wxt'){'wxt'}else{'@crxjs\vite-plugin'}
            $frameworkArtifact=& $frameworkExists (Join-Path $frameworkPackage 'package.json')
        }elseif($Kind-eq'node-server'){$frameworkArtifact=$true}elseif($Kind-eq'tauri'){$frameworkArtifact=& $frameworkExists '@tauri-apps\cli\package.json'}elseif($Kind-eq'obsidian-plugin'){$frameworkArtifact=& $frameworkExists 'obsidian\package.json'}else{$frameworkArtifact=& $frameworkExists (Join-Path $Kind 'package.json')}
        return $managerArtifact -and $frameworkArtifact
    }
    if ($Kind -eq 'python') { return Test-Path -LiteralPath (Join-Path $ProjectPath '.venv\Scripts\python.exe') -PathType Leaf }
    return Test-Path -LiteralPath (Join-Path $ProjectPath '.dart_tool\package_config.json') -PathType Leaf
}

function Get-SgDependencyStatePath([object]$Config, [string]$ProjectPath) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $identity = ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes(([IO.Path]::GetFullPath($ProjectPath).ToLowerInvariant()))))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
    return Join-Path (Join-Path ([IO.Path]::GetFullPath([string]$Config.RuntimeDirectory)) 'dependency-state') "$identity.json"
}

function Test-SgDependencyState([string]$StatePath, [string]$Digest, [string]$ProjectPath, [string]$Kind) {
    if (-not (Test-SgDependencyArtifacts $ProjectPath $Kind) -or -not (Test-Path -LiteralPath $StatePath -PathType Leaf)) { return $false }
    try {
        $state = Get-Content -LiteralPath $StatePath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        return [int]$state.schemaVersion -eq 2 -and [string]$state.digest -ceq $Digest -and [string]$state.kind -ceq $Kind -and [string]$state.projectPath -ceq ([IO.Path]::GetFullPath($ProjectPath))
    } catch { return $false }
}

# Names the dependency inputs whose hash differs from the last recorded
# success, so a re-run explains itself. States written before inputs were
# recorded yield no summary.
function Get-SgDependencyChangeSummary([string]$StatePath, [Collections.IDictionary]$InputHashes) {
    if (-not (Test-Path -LiteralPath $StatePath -PathType Leaf)) { return $null }
    try { $state = Get-Content -LiteralPath $StatePath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop } catch { return $null }
    if (-not $state.PSObject.Properties['inputs'] -or -not $state.inputs) { return $null }
    $previous = @{}
    foreach ($property in $state.inputs.PSObject.Properties) { $previous[$property.Name] = [string]$property.Value }
    $changed = @(@(@($InputHashes.Keys) + @($previous.Keys)) | Sort-Object -Unique | Where-Object { [string]$InputHashes[$_] -cne [string]$previous[$_] })
    if ($changed.Count -eq 0) { return $null }
    $pathDependencies = @($changed | Where-Object { $_ -like 'path-dependency/*' } | ForEach-Object { ($_ -replace '^path-dependency/', '') -replace '/[^/]+$', '' } | Select-Object -Unique)
    if ($pathDependencies.Count -gt 0) { return "path dependency $($pathDependencies -join ', ') modified" }
    return "$($changed -join ', ') modified"
}

function Write-SgDependencyState([string]$StatePath, [string]$Digest, [string]$ProjectPath, [string]$Kind, [Collections.IDictionary]$InputHashes = $null) {
    $temp = "$StatePath.$([guid]::NewGuid().ToString('N')).tmp"
    $state = [ordered]@{ schemaVersion=2; projectPath=[IO.Path]::GetFullPath($ProjectPath); kind=$Kind; digest=$Digest; completedAt=[DateTimeOffset]::UtcNow.ToString('o',[Globalization.CultureInfo]::InvariantCulture) }
    if ($InputHashes) { $state['inputs'] = $InputHashes }
    try {
        [IO.File]::WriteAllText($temp, ($state | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding($false)))
        if (Test-Path -LiteralPath $StatePath -PathType Leaf) {
            $backup = "$StatePath.bak"
            try { [IO.File]::Replace($temp, $StatePath, $backup) } finally { Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue }
        } else { Move-Item -LiteralPath $temp -Destination $StatePath -Force }
    } finally { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }
}

function Write-SgDependencyLogRecord([IO.TextWriter]$Writer, [object]$Record) {
    $Writer.WriteLine([string]$Record)
    Write-Output $Record
}

# pnpm refuses to reuse a node_modules created by another pnpm version or
# layout setting (for example a global pnpm versus the corepack-pinned one).
# Name that case and its remedy instead of a bare failure; deleting
# node_modules stays the operator's decision.
$script:SgPnpmLayoutMismatchCodes = @('ERR_PNPM_VIRTUAL_STORE_DIR_MAX_LENGTH_DIFF','ERR_PNPM_UNEXPECTED_STORE','ERR_PNPM_UNEXPECTED_VIRTUAL_STORE')

function Get-SgDependencyFailureMessage([string]$Kind, [string]$WorkingDirectory, [string]$LogPath, [string[]]$Output) {
    if (@($Output | Where-Object { $_ -like '*requires symlink support*' }).Count -gt 0) { return "Dependency setup failed for ${Kind}: Flutter plugins need symlink support. $script:SgDeveloperModeRemedy See $LogPath." }
    $code = $script:SgPnpmLayoutMismatchCodes | Where-Object { $mismatch = $_; @($Output | Where-Object { $_ -like "*$mismatch*" }).Count -gt 0 } | Select-Object -First 1
    if (-not $code) { return "Dependency setup failed for $Kind. See $LogPath." }
    $nodeModules = Join-Path $WorkingDirectory 'node_modules'
    return "Dependency setup failed for ${Kind}: $nodeModules was created by a different pnpm version or configuration ($code). Delete that node_modules directory, then retry. See $LogPath."
}

$script:SgDeveloperModeRemedy = 'Enable Windows Developer Mode (Settings > System > For developers, or run: start ms-settings:developers), then retry.'

# Flutter links plugin sources under windows\flutter\ephemeral\.plugin_symlinks
# during pub get whenever the project has a windows\ folder, whatever the target.
function Test-SgSymlinkCapability {
    try { if ([int](Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock' -Name AllowDevelopmentWithoutDevLicense -ErrorAction Stop) -eq 1) { return $true } } catch {}
    return ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Assert-SgFlutterSymlinkSupport([string]$ProjectPath, [string]$Label) {
    if (-not (Test-Path -LiteralPath (Join-Path $ProjectPath 'windows') -PathType Container)) { return }
    if (Test-SgSymlinkCapability) { return }
    throw "$Label cannot start: Windows Developer Mode is off, and Flutter needs it to link plugins. $script:SgDeveloperModeRemedy"
}

function Get-SgDependencyKindLabel([string]$Kind, [string]$FlutterDevice) {
    if ($Kind -ne 'flutter-web') { return $Kind }
    if ($FlutterDevice) { return "Flutter ($FlutterDevice)" }
    return 'Flutter'
}

# Inputs the setup command itself may legitimately rewrite. Locked installs (pnpm --frozen-lockfile,
# npm ci, uv sync --locked) write none; flutter pub get re-resolves the project's own pubspec.lock.
function Get-SgDependencySetupOutputLabels([string]$Kind) {
    if ($Kind -in @('astro','vite','browser-extension','tauri','obsidian-plugin','node-server','python')) { return @() }
    return @('pubspec.lock')
}

function Select-SgDependencyInputHashes([Collections.IDictionary]$InputHashes, [string[]]$ExcludedLabels) {
    $selected = [ordered]@{}
    foreach ($label in @($InputHashes.Keys)) { if ($label -notin $ExcludedLabels) { $selected[$label] = $InputHashes[$label] } }
    return $selected
}

function Invoke-SgDependencySetup([object]$Config, [string]$ProjectPath, [string]$Kind, [string]$LogPath, [string]$Label = '') {
    if (-not $Label) { $Label = $Kind }
    $statePath = Get-SgDependencyStatePath $Config $ProjectPath
    Ensure-SgDirectory (Split-Path -Parent $statePath)
    $lock = $null
    $logWriter = $null
    $suppressNpmLock = $false
    try {
        # Concurrent targets of one surface share its dependencies: a second target waits for the first setup.
        $deadline = (Get-Date).AddSeconds(900)
        $waitAnnounced = $false
        do {
            try { $lock = [IO.File]::Open("$statePath.lock", [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
            catch [IO.IOException] {
                if ((Get-Date) -ge $deadline) { throw 'Dependency setup lock timed out.' }
                if (-not $waitAnnounced) { Write-SgInfo 'Waiting for the dependency setup of another target of this project.'; $waitAnnounced = $true }
                Start-Sleep -Milliseconds 200
            }
        } while (-not $lock)
        $plan = New-SgDependencyPlan $ProjectPath $Kind
        $inputHashes = Get-SgDependencyInputHashes $ProjectPath $Kind
        $digest = Get-SgDependencyDigest $ProjectPath $Kind $plan $inputHashes
        if (Test-SgDependencyState $statePath $digest $ProjectPath $Kind) { Write-SgInfo "Dependencies unchanged: $ProjectPath"; return $false }
        $changeSummary = Get-SgDependencyChangeSummary $statePath $inputHashes
        if ($changeSummary) { Write-SgInfo "Dependencies changed: $changeSummary" }
        # From this point onward the previous success record no longer
        # describes a safely reusable installation. Keep failures fail-closed.
        Remove-Item -LiteralPath $statePath -Force -ErrorAction SilentlyContinue
        Ensure-SgDirectory (Split-Path -Parent $LogPath)
        # setup.log describes the current dependency attempt. Start it with one
        # deterministic encoding instead of appending PS 5.1 UTF-16 to history.
        $logWriter = New-Object IO.StreamWriter($LogPath, $false, (New-Object Text.UTF8Encoding($false)))
        $logWriter.AutoFlush = $true
        $pm=[string]$plan.Manager
        [string[]]$setupArguments=@($plan.Arguments)
        $suppressNpmLock=[bool]$plan.SuppressNpmLock
        if(@($plan.BootstrapArguments).Count-gt0-and-not(Test-Path -LiteralPath (Join-Path $ProjectPath '.venv\Scripts\python.exe') -PathType Leaf)){
            $previousErrorActionPreference=$ErrorActionPreference
            try{$ErrorActionPreference='Continue';& $pm @($plan.BootstrapArguments) 2>&1|ForEach-Object{Write-SgDependencyLogRecord $logWriter $_};if($LASTEXITCODE-ne0){throw 'uv venv failed.'}}
            finally{$ErrorActionPreference=$previousErrorActionPreference}
        }
        # A pnpm workspace filter is relative to the workspace root, so the install must run there.
        Push-Location ([string]$plan.WorkingDirectory)
        $previousErrorActionPreference = $ErrorActionPreference
        $previousNpmPackageLock = $env:npm_config_package_lock
        try {
            # Package managers may report normal progress on stderr; use their
            # exit code so this is stable with $ErrorActionPreference = 'Stop'.
            $ErrorActionPreference = 'Continue'
            if ($suppressNpmLock) { $env:npm_config_package_lock = 'false' }
            $setupOutput = New-Object Collections.Generic.List[string]
            & $pm @setupArguments 2>&1 | ForEach-Object { $setupOutput.Add([string]$_); Write-SgDependencyLogRecord $logWriter $_ }
            if ($LASTEXITCODE -ne 0) { throw (Get-SgDependencyFailureMessage $Label ([string]$plan.WorkingDirectory) $LogPath $setupOutput) }
        }
        finally { $env:npm_config_package_lock = $previousNpmPackageLock; $ErrorActionPreference = $previousErrorActionPreference; Pop-Location }
        if (-not (Test-SgDependencyArtifacts $ProjectPath $Kind)) { throw "Dependency setup completed without the expected $Label artifacts." }
        $completedPlan = New-SgDependencyPlan $ProjectPath $Kind
        $completedInputHashes = Get-SgDependencyInputHashes $ProjectPath $Kind
        $completedDigest = Get-SgDependencyDigest $ProjectPath $Kind $completedPlan $completedInputHashes
        # pub get rewrites the project's pubspec.lock whenever a path package changed; that output is
        # recorded, not treated as a concurrent edit. Every other input must be unchanged.
        $setupOutputs = @(Get-SgDependencySetupOutputLabels $Kind)
        if ((Get-SgDependencyDigest $ProjectPath $Kind $completedPlan (Select-SgDependencyInputHashes $completedInputHashes $setupOutputs)) -cne (Get-SgDependencyDigest $ProjectPath $Kind $plan (Select-SgDependencyInputHashes $inputHashes $setupOutputs))) { throw 'Dependency inputs changed during setup; durable state was not recorded. Retry with stable manifests and lockfiles.' }
        Write-SgDependencyState $statePath $completedDigest $ProjectPath $Kind $completedInputHashes
        return $true
    } finally { if ($logWriter) { $logWriter.Dispose() }; if ($lock) { $lock.Dispose() } }
}

function Repair-SgStaleAstroDevLock([string]$ProjectPath, [scriptblock]$SnapshotResolver = $null) {
    $lockPath = Join-Path $ProjectPath '.astro\dev.json'
    if (-not (Test-Path -LiteralPath $lockPath -PathType Leaf)) { return $false }
    try {
        $raw = [IO.File]::ReadAllText($lockPath)
        if ($raw.Length -gt 4096) { return $false }
        $lock = $raw | ConvertFrom-Json -ErrorAction Stop
        if (-not $lock.PSObject.Properties['pid'] -or [int]$lock.pid -le 0) { return $false }
        $snapshot = if ($SnapshotResolver) { & $SnapshotResolver ([int]$lock.pid) } else { Get-SgProcessSnapshot ([int]$lock.pid) }
        if (-not $snapshot) { return $false }
        $executable = [IO.Path]::GetFileName([string]$snapshot.ExecutablePath)
        $commandLine = [string]$snapshot.CommandLine
        $isAstroNode = $executable -ieq 'node.exe' -and $commandLine -match '(?i)(?:^|[\\/])astro(?:[\\/]|[.](?:m?js)\b)'
        if ($isAstroNode) { return $false }
        [IO.File]::Delete($lockPath)
        Write-SgInfo "Removed stale Astro lock whose PID now belongs to another process: $($lock.pid)"
        return $true
    } catch {
        Write-SgWarn "Astro lock inspection was inconclusive: $($_.Exception.Message)"
        return $false
    }
}

function Rotate-SgLogFile([string]$Path, [long]$MaxBytes = 5242880) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    $file = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($file.Length -le $MaxBytes) { return }
    $rotated = "$Path.previous"
    Move-Item -LiteralPath $Path -Destination $rotated -Force
}

# A production-backend Tauri desktop session never runs Doppler: the project declares, in
# .shipglows.tauri.json, a Doppler-free frontend command and the public values for prd.
function Read-SgTauriRecipe([string]$ProjectPath) {
    $file = Join-Path $ProjectPath '.shipglows.tauri.json'
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw 'A production-backend Tauri session requires a declared .shipglows.tauri.json with a prd section (beforeDevCommand and publicEnv).' }
    try { $document = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json -AsHashtable } catch { throw "Invalid .shipglows.tauri.json: $($_.Exception.Message)" }
    if ($document['schemaVersion'] -ne 1 -or $document['prd'] -isnot [System.Collections.IDictionary]) { throw '.shipglows.tauri.json needs schemaVersion 1 and a prd object.' }
    $prd = $document['prd']
    $command = [string]$prd['beforeDevCommand']
    if (-not $command -or $command -match '(?i)\bdoppler\b') { throw '.shipglows.tauri.json prd.beforeDevCommand must be a frontend command that never uses Doppler.' }
    $public = $prd['publicEnv']
    if ($public -isnot [System.Collections.IDictionary] -or $public.Count -eq 0) { throw '.shipglows.tauri.json prd.publicEnv must declare the public values of the production backend.' }
    $values = [ordered]@{}
    foreach ($key in $public.Keys) {
        if ([string]$key -cnotmatch '^VITE_[A-Z0-9_]{1,80}$') { throw "Production Tauri value $key must be a public VITE_ name." }
        if ([string]$public[$key] -notmatch '^[A-Za-z0-9:/._-]{1,300}$') { throw "Production Tauri value $key must be a plain public value (letters, digits, : / . _ -)." }
        $values[[string]$key] = [string]$public[$key]
    }
    return [pscustomobject]@{ BeforeDevCommand = $command; PublicEnv = $values }
}

function Get-SgLaunchSpec([string]$ProjectPath, [string]$Kind, [int]$Port, [bool]$FlutterVisible = $false, [string]$FlutterProfilePath = '', [string]$FlutterDevice = 'chrome', [string]$DartDefineFile = '', [string]$FlutterLaunchDirectory = '', [string]$FlutterLaunchIdentity = '', [string]$FlutterMode = 'debug', [string]$TauriDevice = '', [string]$TauriDeviceName = '', [ValidateSet('','own','shared')][string]$TauriFrontend = '', [string]$TauriSessionDirectory = '', [int]$ApiProxyPort = 0, [int[]]$AndroidReversePorts = @(), [ValidateSet('dev','prd')][string]$TauriEnvironment = 'dev', [string[]]$PreserveNodeEnvironment = @()) {
    if ($Kind -eq 'tauri') {
        $android = $TauriDevice -eq 'android'
        $tauri = Get-Content -LiteralPath (Join-Path $ProjectPath 'src-tauri\tauri.conf.json') -Raw | ConvertFrom-Json
        $devUrl = [uri]$tauri.build.devUrl
        if ($devUrl.Host -notin @('127.0.0.1','localhost')) { throw "Tauri devUrl must use the assigned local port $Port." }
        if (-not $tauri.build.beforeDevCommand) { throw 'Tauri must declare beforeDevCommand to own its frontend server.' }
        # A second concurrent target either attaches to the frontend another target already serves (shared:
        # Tauri's JSON merge patch drops beforeDevCommand) or runs its own frontend on another port (own).
        $frontendPatch = $null
        if ($TauriFrontend -eq 'shared') {
            if ($devUrl.Port -ne $Port) { throw "A shared Tauri frontend must use the devUrl port $($devUrl.Port)." }
            $frontendPatch = [ordered]@{ build = [ordered]@{ beforeDevCommand = $null } }
        } elseif ($TauriFrontend -eq 'own' -and $devUrl.Port -ne $Port) {
            $builder = [UriBuilder]::new($devUrl)
            $builder.Port = $Port
            $frontendPatch = [ordered]@{ build = [ordered]@{ devUrl = $builder.Uri.AbsoluteUri } }
        } elseif ($devUrl.Port -ne $Port) { throw "Tauri devUrl must use the assigned local port $Port." }
        $devConfig = Join-Path $ProjectPath 'src-tauri\tauri.dev.conf.json'
        $configArgument = if (-not $android -and (Test-Path -LiteralPath $devConfig -PathType Leaf)) { ' --config "src-tauri\tauri.dev.conf.json"' } else { '' }
        $recipePrefix = ''
        if ($TauriEnvironment -eq 'prd') {
            if ($android) { throw 'A production-backend Tauri session supports the desktop target only.' }
            if ($TauriFrontend -eq 'shared') { throw 'A production-backend Tauri session needs its own frontend; it cannot attach to a frontend started with the dev configuration.' }
            $recipe = Read-SgTauriRecipe $ProjectPath
            if (-not $frontendPatch) { $frontendPatch = [ordered]@{} }
            if (-not $frontendPatch.Contains('build')) { $frontendPatch['build'] = [ordered]@{} }
            $frontendPatch['build']['beforeDevCommand'] = $recipe.BeforeDevCommand
            $recipePrefix = (@($recipe.PublicEnv.GetEnumerator() | ForEach-Object { 'set "' + $_.Key + '=' + $_.Value + '" && ' }) -join '')
        }
        if ($frontendPatch) {
            if (-not $TauriSessionDirectory) { throw 'A Tauri frontend override requires its session directory.' }
            # Tauri reads one merged override: the desktop dev overlay first, then the frontend patch.
            $merged = if ($configArgument) { Get-Content -LiteralPath $devConfig -Raw | ConvertFrom-Json -AsHashtable } else { [ordered]@{} }
            Merge-SgJsonObject $merged $frontendPatch
            $sessionConfig = Join-Path $TauriSessionDirectory 'tauri.session.conf.json'
            if ($sessionConfig -match '["%&|^<>!]') { throw 'The Tauri session configuration path cannot be passed safely to cmd.exe.' }
            [IO.File]::WriteAllText($sessionConfig, ($merged | ConvertTo-Json -Depth 20), (New-Object Text.UTF8Encoding($false)))
            $configArgument = " --config `"$sessionConfig`""
        }
        $manager = Get-SgNodePackageManager $ProjectPath (Get-SgNodeDependencyWorkspace $ProjectPath)
        $prefix = if (@($manager.PrefixArguments).Count) { ' ' + (@($manager.PrefixArguments) -join ' ') } else { '' }
        $cargo = Get-SgCommandPath @('cargo.exe')
        if (-not $cargo) {
            $candidate = Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'
            if (Test-Path -LiteralPath $candidate -PathType Leaf) { $cargo = $candidate }
        }
        if (-not $cargo) { throw 'Tauri requires native cargo.exe; a cargo.cmd wrapper is not sufficient.' }
        $cargoDirectory = Split-Path $cargo -Parent
        $toolchainConfig = Join-Path $env:LOCALAPPDATA $(if ($android) { 'ShipGlows\Toolchains\tauri-android\mise.toml' } else { 'ShipGlows\Toolchains\tauri-windows\mise.toml' })
        $toolchainPrefix = ''
        if ((Test-Path -LiteralPath $toolchainConfig) -and -not (Test-Path -LiteralPath (Join-Path $ProjectPath 'rust-toolchain.toml')) -and -not (Test-Path -LiteralPath (Join-Path $ProjectPath 'rust-toolchain'))) {
            $toolchainText = Get-Content -LiteralPath $toolchainConfig -Raw
            if ($toolchainText -match 'rust\s*=\s*\{\s*version\s*=\s*"([0-9.]+)"') { $toolchainPrefix = "set `"RUSTUP_TOOLCHAIN=$($Matches[1])`" && " }
        }
        if ($android) {
            # The generated Android project is bound to the base identifier, so the desktop dev
            # overlay (which renames it) is not applied. Without --host Tauri rewrites devUrl to the
            # LAN address, which the loopback-only frontend never answers; the phone reaches the
            # loopback port through the adb reverse set up by Start-SgProjectCore instead.
            if ($TauriDeviceName -and $TauriDeviceName -notmatch '^[^"%&|^<>!\r\n]{1,128}$') { throw 'Invalid Tauri Android device name.' }
            $deviceArgument = if ($TauriDeviceName) { " `"$TauriDeviceName`"" } else { '' }
            # Gradle calls `pnpm tauri android android-studio-script` back; under a Corepack parent
            # that nested pnpm refuses to switch to the pinned version, so pnpm runs directly and
            # selects the packageManager version itself.
            $runner = "`"$($manager.Manager)`"$prefix"
            if ($manager.Name -eq 'pnpm' -and $manager.Pinned) {
                $pnpm = Get-SgCommandPath @('pnpm.cmd','pnpm.exe')
                if (-not $pnpm) { throw 'Tauri Android needs pnpm on PATH: its Gradle build calls pnpm back outside Corepack.' }
                $runner = "`"$pnpm`""
            }
            $command = "set `"PATH=$cargoDirectory;%PATH%`" && ${toolchainPrefix}call $runner exec tauri android dev --host 127.0.0.1$configArgument$deviceArgument"
            return [pscustomobject]@{ FilePath=$env:ComSpec; Arguments=@('/d','/s','/c',"`"$command`""); Signature='tauri android dev'; Interactive=$false; FlutterSdkRoot=$null }
        }
        $command ="set `"PATH=$cargoDirectory;%PATH%`" && ${recipePrefix}${toolchainPrefix}call `"$($manager.Manager)`"$prefix exec tauri dev$configArgument"
        return [pscustomobject]@{ FilePath=$env:ComSpec; Arguments=@('/d','/s','/c',"`"$command`""); Signature='tauri dev'; Interactive=$false; FlutterSdkRoot=$null }
    }
    $signature = Get-SgCommandSignature $ProjectPath $Kind $Port
    if ($Kind -eq 'obsidian-plugin') {
        $descriptor = Get-SgObsidianPluginDescriptor $ProjectPath
        if (-not $descriptor) { throw 'Obsidian plugin metadata is no longer valid.' }
        if (-not $descriptor.DevelopmentScriptName) {
            $suggestion = if ($descriptor.BuildScriptName) { "The project only declares '$($descriptor.BuildScriptName)'; add or declare a reviewed watch script before using s start." } else { 'Declare a reviewed dev, watch, or start script before using s start.' }
            throw "Obsidian plugin watch workflow unavailable. $suggestion"
        }
        $packageManager = Get-SgNodePackageManager $ProjectPath
        $file = $env:ComSpec
        $prefix = if (@($packageManager.PrefixArguments).Count -gt 0) { ' ' + (@($packageManager.PrefixArguments) -join ' ') } else { '' }
        $command = "call `"$($packageManager.Manager)`"$prefix run $($descriptor.DevelopmentScriptName) & rem $signature"
        $args = @('/d','/s','/c',"`"$command`"")
        return [pscustomobject]@{ FilePath=$file; Arguments=$args; Signature=$signature; Interactive=$false; FlutterSdkRoot=$null }
    }
    if ($Kind -eq 'astro') {
        $pnpm = [bool](Get-SgNodeDependencyWorkspace $ProjectPath) -or [bool](Test-Path -LiteralPath (Join-Path $ProjectPath 'pnpm-lock.yaml'))
        if ($pnpm) {
            $packageManager = Get-SgCommandPath @('pnpm.cmd','pnpm.exe')
            if (-not $packageManager) { throw 'pnpm is required by pnpm-lock.yaml but is unavailable.' }
            $file = $env:ComSpec
            $command = "call `"$packageManager`" exec astro dev --host 127.0.0.1 --port $Port & rem $signature"
            $command = Add-SgNodeRecipeLauncher $ProjectPath $command $PreserveNodeEnvironment
            $args = @('/d','/s','/c',"`"$command`"")
        } else {
            $packageManager = Get-SgCommandPath @('npm.cmd','npm.exe')
            if (-not $packageManager) { throw 'npm is required but is unavailable.' }
            $file = $env:ComSpec
            $command = "call `"$packageManager`" run dev -- --host 127.0.0.1 --port $Port & rem $signature"
            $command = Add-SgNodeRecipeLauncher $ProjectPath $command $PreserveNodeEnvironment
            $args = @('/d','/s','/c',"`"$command`"")
        }
    } elseif ($Kind -in @('vite','browser-extension')) {
        $packageManager = Get-SgNodePackageManager $ProjectPath (Get-SgNodeDependencyWorkspace $ProjectPath)
        $file = $env:ComSpec
        $prefix = if (@($packageManager.PrefixArguments).Count -gt 0) { ' ' + (@($packageManager.PrefixArguments) -join ' ') } else { '' }
        if ($Kind -eq 'browser-extension') {
            $extensionPackage = Read-SgNodePackage $ProjectPath
            $extensionFramework = Get-SgBrowserExtensionFramework $extensionPackage
            $developmentScript = if (Get-SgNodeScript $extensionPackage 'dev:chrome') { 'dev:chrome' } elseif ($extensionFramework -eq 'wxt' -and (Get-SgNodeScript $extensionPackage 'dev')) { 'dev' } else { throw 'Browser extension development script is unavailable. Declare a reviewed dev:chrome script, or a WXT dev script.' }
            $optionSeparator = if ($packageManager.Name -eq 'pnpm') { '' } else { ' --' }
            $browserArguments = if ($extensionFramework -eq 'wxt') { ' --browser chrome --mv3' } else { '' }
            $command = "call `"$($packageManager.Manager)`"$prefix run $developmentScript$optionSeparator$browserArguments --host 127.0.0.1 --port $Port & rem $signature"
        } elseif ($packageManager.Name -eq 'pnpm') {
            $command = "call `"$($packageManager.Manager)`"$prefix exec vite --host 127.0.0.1 --port $Port & rem $signature"
        } else {
            $command = "call `"$($packageManager.Manager)`" run dev -- --host 127.0.0.1 --port $Port & rem $signature"
        }
        $command = Add-SgNodeRecipeLauncher $ProjectPath $command $PreserveNodeEnvironment
        $args = @('/d','/s','/c',"`"$command`"")
    } elseif ($Kind -eq 'node-server') {
        # The declared package.json script runs through the project's own package manager; the
        # assigned port reaches it as PORT, which a Doppler or sops value never overrides.
        $recipe = Read-SgNodeRecipe $ProjectPath
        if (-not $recipe -or -not $recipe.PSObject.Properties['server']) { throw 'A Node server needs a .shipglows.node.json server block.' }
        $scriptName = [string]$recipe.server.script
        if (-not (Get-SgNodeScript (Read-SgNodePackage $ProjectPath) $scriptName)) { throw "Node recipe server script '$scriptName' is not declared in package.json." }
        $packageManager = Get-SgNodePackageManager $ProjectPath (Get-SgNodeDependencyWorkspace $ProjectPath)
        $file = $env:ComSpec
        $prefix = if (@($packageManager.PrefixArguments).Count -gt 0) { ' ' + (@($packageManager.PrefixArguments) -join ' ') } else { '' }
        $command = "call `"$($packageManager.Manager)`"$prefix run $scriptName & rem $signature"
        $preserveKeys = @(@('PORT') + @($PreserveNodeEnvironment) | Where-Object { $_ } | Select-Object -Unique)
        $command = Add-SgNodeRecipeLauncher $ProjectPath $command $preserveKeys
        $args = @('/d','/s','/c',"`"$command`"")
    } elseif ($Kind -eq 'python') {
        $pythonRecipe = Read-SgPythonRecipe $ProjectPath
        $target = if ($pythonRecipe) { $pythonRecipe.app } elseif (Test-Path -LiteralPath (Join-Path $ProjectPath 'app\main.py')) { 'app.main:app' } elseif (Test-Path -LiteralPath (Join-Path $ProjectPath 'main.py')) { 'main:app' } else { throw 'FastAPI entrypoint not found. Declare app in .shipglows.python.json, or provide app/main.py or main.py with app.' }
        $file = $env:ComSpec
        if (Test-Path -LiteralPath (Join-Path $ProjectPath 'uv.lock') -PathType Leaf) {
            $uv = Get-SgCommandPath @('uv.exe','uv.cmd','uv'); if (-not $uv) { throw 'uv is required for Python launch.' }
            $command = "call `"$uv`" run --locked uvicorn $target --host 127.0.0.1 --port $Port & rem $signature"
        } else {
            $python = Join-Path $ProjectPath '.venv\Scripts\python.exe'
            if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Python virtual environment not found. Dependency setup must create .venv before launch.' }
            $command = "call `"$python`" -m uvicorn $target --host 127.0.0.1 --port $Port & rem $signature"
        }
        $command = Add-SgPythonRecipeLauncher $ProjectPath $command
        $args = @('/d','/s','/c',"`"$command`"")
    } else {
        $flutter = Get-SgFlutterCommandPath; if (-not $flutter) { throw 'Flutter SDK is unavailable on PATH and at the ShipGlows-managed location.' }
        $supervisor = Join-Path $PSScriptRoot 'ShipGlows.FlutterSupervisor.ps1'
        if (-not (Test-Path -LiteralPath $supervisor -PathType Leaf)) { throw 'ShipGlows Flutter supervisor is missing.' }
        if ([string]::IsNullOrWhiteSpace($FlutterLaunchDirectory) -or [string]::IsNullOrWhiteSpace($FlutterLaunchIdentity)) { throw 'Managed Flutter launch identity is required.' }
        $file = Resolve-SgPowerShellExecutable
        $args = @('-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',"`"$supervisor`"",'-LaunchDirectory',"`"$FlutterLaunchDirectory`"",'-ProjectPath',"`"$ProjectPath`"",'-FlutterPath',"`"$flutter`"")
        if ($FlutterDevice -in @('chrome','web-server')) { $args += @('-Port',[string]$Port) }
        if ($ApiProxyPort -gt 0) { $args += @('-ApiProxyPort',[string]$ApiProxyPort) }
        if ($FlutterMode -notin @('debug','profile')) { throw 'Managed Flutter sessions support only debug or profile mode; release builds use the artifact publisher.' }
        $args += @('-Device',$FlutterDevice,'-LaunchIdentity',$FlutterLaunchIdentity,'-Mode',$FlutterMode)
        if ($FlutterDevice -eq 'chrome') { $args += @('-ProfilePath',"`"$FlutterProfilePath`""); if ($FlutterVisible) { $args += '-Visible' } }
        if ($DartDefineFile) { $args += @('-DartDefineFile',"`"$DartDefineFile`"") }
        # The supervisor keeps these ports reversed onto the device while the session lives.
        $reversePorts = @($AndroidReversePorts | Where-Object { $_ -gt 0 })
        if ($reversePorts.Count -gt 0) { $args += @('-AdbPath',"`"$(Get-SgAdbPath)`"",'-ReversePorts',($reversePorts -join ',')) }
        $signature = $FlutterLaunchIdentity
    }
    if (-not $file) { throw "Launch tool missing for $Kind." }
    [pscustomobject]@{ FilePath = $file; Arguments = $args; Signature = $signature; Interactive = $false; FlutterSdkRoot=$(if($Kind-eq'flutter-web'){Split-Path (Split-Path $flutter -Parent) -Parent}else{$null}) }
}

function ConvertTo-SgPowerShellLiteral([string]$Value) {
    return "'$(if($null-eq$Value){''}else{$Value.Replace("'","''")})'"
}

function Resolve-SgPowerShellExecutable([string[]]$KnownCandidates=@()) {
    $candidates=New-Object 'System.Collections.Generic.List[string]'
    if(@($KnownCandidates).Count-gt0){foreach($candidate in @($KnownCandidates)){if($candidate){[void]$candidates.Add([string]$candidate)}}}
    elseif($env:SHIPGLOWS_MANAGED_PWSH){[void]$candidates.Add($env:SHIPGLOWS_MANAGED_PWSH)}
    foreach($candidate in $candidates){
        if([string]::IsNullOrWhiteSpace($candidate)-or-not[IO.Path]::IsPathRooted($candidate)){continue}
        try{$resolved=[IO.Path]::GetFullPath($candidate)}catch{continue}
        if([IO.Path]::GetFileName($resolved)-ne'pwsh.exe'){continue}
        if(-not $env:SHIPGLOWS_MANAGED_PWSH -or $resolved-ne[IO.Path]::GetFullPath($env:SHIPGLOWS_MANAGED_PWSH)){continue}
        if(Test-Path -LiteralPath $resolved -PathType Leaf){return $resolved}
    }
    throw 'The ShipGlows-managed PowerShell runtime could not be resolved for detached process launch.'
}

function Get-SgJobNativeSource {
    return @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class ShipGlowsJobNative {
    [StructLayout(LayoutKind.Sequential)] public struct BasicAccounting { public long TotalUserTime; public long TotalKernelTime; public long ThisPeriodTotalUserTime; public long ThisPeriodTotalKernelTime; public uint TotalPageFaultCount; public uint TotalProcesses; public uint ActiveProcesses; public uint TotalTerminatedProcesses; }
    [StructLayout(LayoutKind.Sequential)] public struct BasicLimits { public long PerProcessUserTimeLimit; public long PerJobUserTimeLimit; public uint LimitFlags; public UIntPtr MinimumWorkingSetSize; public UIntPtr MaximumWorkingSetSize; public uint ActiveProcessLimit; public UIntPtr Affinity; public uint PriorityClass; public uint SchedulingClass; }
    [StructLayout(LayoutKind.Sequential)] public struct IoCounters { public ulong ReadOperationCount; public ulong WriteOperationCount; public ulong OtherOperationCount; public ulong ReadTransferCount; public ulong WriteTransferCount; public ulong OtherTransferCount; }
    [StructLayout(LayoutKind.Sequential)] public struct ExtendedLimits { public BasicLimits BasicLimitInformation; public IoCounters IoInfo; public UIntPtr ProcessMemoryLimit; public UIntPtr JobMemoryLimit; public UIntPtr PeakProcessMemoryUsed; public UIntPtr PeakJobMemoryUsed; }
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool SetInformationJobObject(IntPtr job, int infoClass, ref ExtendedLimits info, uint length);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool QueryInformationJobObject(IntPtr job, int infoClass, ref BasicAccounting info, uint length, IntPtr returnLength);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr OpenJobObject(uint access, bool inherit, string name);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool TerminateJobObject(IntPtr job, uint exitCode);
    [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr handle);
    public static IntPtr CreateKillOnClose(string name) {
        IntPtr job=CreateJobObject(IntPtr.Zero,name); if(job==IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error(),"CreateJobObject failed");
        ExtendedLimits info=new ExtendedLimits(); info.BasicLimitInformation.LimitFlags=0x00002000;
        if(!SetInformationJobObject(job,9,ref info,(uint)Marshal.SizeOf(typeof(ExtendedLimits)))) { int error=Marshal.GetLastWin32Error(); CloseHandle(job); throw new Win32Exception(error,"SetInformationJobObject failed"); }
        return job;
    }
    public static void AssignCurrent(IntPtr job) { if(!AssignProcessToJobObject(job,GetCurrentProcess())) throw new Win32Exception(Marshal.GetLastWin32Error(),"AssignProcessToJobObject failed"); }
    public static uint ActiveProcessCount(IntPtr job) { BasicAccounting info=new BasicAccounting(); if(!QueryInformationJobObject(job,1,ref info,(uint)Marshal.SizeOf(typeof(BasicAccounting)),IntPtr.Zero)) throw new Win32Exception(Marshal.GetLastWin32Error(),"QueryInformationJobObject failed"); return info.ActiveProcesses; }
    public static bool Terminate(string name) { IntPtr job=OpenJobObject(0x0008,false,name); if(job==IntPtr.Zero) return false; try { if(!TerminateJobObject(job,1)) throw new Win32Exception(Marshal.GetLastWin32Error(),"TerminateJobObject failed"); return true; } finally { CloseHandle(job); } }
}
'@
}

function Initialize-SgJobNativeApi {
    if (-not ('ShipGlowsJobNative' -as [type])) { Add-Type -TypeDefinition (Get-SgJobNativeSource) -Language CSharp -ErrorAction Stop }
}

function Stop-SgManagedJob([object]$Entry) {
    if (-not $Entry.PSObject.Properties['jobName'] -or [string]::IsNullOrWhiteSpace([string]$Entry.jobName)) { return $false }
    if ([string]$Entry.jobName -notmatch '^Local\\ShipGlows-[a-f0-9]{32}$') { throw 'Managed job identity is invalid.' }
    Initialize-SgJobNativeApi
    return [ShipGlowsJobNative]::Terminate([string]$Entry.jobName)
}

function Start-SgDetachedProcess([string]$FilePath,[string[]]$ArgumentList,[string]$WorkingDirectory,[string]$RedirectStandardOutput,[string]$RedirectStandardError,[hashtable]$EnvironmentVariables,[string]$SecretTokenPath='') {
    $argumentLiterals=@($ArgumentList|ForEach-Object{ConvertTo-SgPowerShellLiteral ([string]$_)})-join','
    $lines=New-Object 'System.Collections.Generic.List[string]'
    [void]$lines.Add("`$ErrorActionPreference='Stop'")
    $jobName = "Local\ShipGlows-$([guid]::NewGuid().ToString('N'))"
    [void]$lines.Add("if(-not('ShipGlowsJobNative' -as [type])){Add-Type -TypeDefinition $(ConvertTo-SgPowerShellLiteral (Get-SgJobNativeSource)) -Language CSharp -ErrorAction Stop}")
    [void]$lines.Add("`$job=[ShipGlowsJobNative]::CreateKillOnClose($(ConvertTo-SgPowerShellLiteral $jobName))")
    [void]$lines.Add('try {')
    [void]$lines.Add('[ShipGlowsJobNative]::AssignCurrent($job)')
    [void]$lines.Add("Set-Location -LiteralPath $(ConvertTo-SgPowerShellLiteral $WorkingDirectory)")
    foreach($name in @($EnvironmentVariables.Keys|Sort-Object)){
        if($name-eq'SHIPGLOWS_SUPERVISOR_TOKEN'){
            if([string]::IsNullOrWhiteSpace($SecretTokenPath)){throw 'Detached Flutter launch requires its protected token path.'}
            [void]$lines.Add("[Environment]::SetEnvironmentVariable('SHIPGLOWS_SUPERVISOR_TOKEN',[IO.File]::ReadAllText($(ConvertTo-SgPowerShellLiteral $SecretTokenPath)),'Process')")
        }else{
            [void]$lines.Add("[Environment]::SetEnvironmentVariable($(ConvertTo-SgPowerShellLiteral $name),$(ConvertTo-SgPowerShellLiteral ([string]$EnvironmentVariables[$name])),'Process')")
        }
    }
    [void]$lines.Add("[string[]]`$launchArguments=@($argumentLiterals)")
    [void]$lines.Add("`$managedProcess=Start-Process -FilePath $(ConvertTo-SgPowerShellLiteral $FilePath) -ArgumentList `$launchArguments -WorkingDirectory $(ConvertTo-SgPowerShellLiteral $WorkingDirectory) -RedirectStandardOutput $(ConvertTo-SgPowerShellLiteral $RedirectStandardOutput) -RedirectStandardError $(ConvertTo-SgPowerShellLiteral $RedirectStandardError) -PassThru -Wait -WindowStyle Hidden")
    # Start-Process can return no handle when the supervisor is torn down while its stop request times out.
    [void]$lines.Add("if(`$null-eq`$managedProcess){[IO.File]::AppendAllText($(ConvertTo-SgPowerShellLiteral $RedirectStandardError),('Managed supervisor process handle is unavailable after launch.'+[Environment]::NewLine));`$managedExitCode=1}else{`$managedExitCode=`$managedProcess.ExitCode;`$managedProcess.Dispose()};while([ShipGlowsJobNative]::ActiveProcessCount(`$job)-gt1){Start-Sleep -Milliseconds 200};exit `$managedExitCode")
    [void]$lines.Add("} catch { [IO.File]::AppendAllText($(ConvertTo-SgPowerShellLiteral $RedirectStandardError),(`$_.Exception.Message+[Environment]::NewLine)); exit 1 } finally { if(`$job-ne[IntPtr]::Zero){[void][ShipGlowsJobNative]::CloseHandle(`$job)} }")
    $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes(($lines-join[Environment]::NewLine)))
    $powershell=Resolve-SgPowerShellExecutable
    $commandLine="`"$powershell`" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
    $startup=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}
    $creation=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$commandLine;CurrentDirectory=$WorkingDirectory;ProcessStartupInformation=$startup}
    if(-not$creation-or[int]$creation.ReturnValue-ne0-or[int]$creation.ProcessId-le0){$code=if($creation){[int]$creation.ReturnValue}else{-1};throw "Detached process creation failed with Win32 code $code."}
    $identityLength=[Math]::Min(96,$encoded.Length)
    return [pscustomobject]@{Id=[int]$creation.ProcessId;CommandSignature=$encoded.Substring($encoded.Length-$identityLength);JobName=$jobName}
}

function Complete-SgManagedProcessExit([object]$Config, [string]$ProjectPath, [int]$Pid, [string]$StartTimeUtc) {
    if ([string]::IsNullOrWhiteSpace($ProjectPath) -or $Pid -le 0 -or [string]::IsNullOrWhiteSpace($StartTimeUtc)) { return }
    # The mutation runs in a child scope: it reports through this shared table.
    $exited = @{ Owner = $null; Dependents = New-Object System.Collections.Generic.List[string] }
    Invoke-SgRegistryMutation $Config {
        param($registry)
        $entry = @($registry.projects | Where-Object { $_.path -eq $ProjectPath })[0]
        $session = if ($entry) { @(Get-SgEntrySessions $entry | Where-Object { [int]$_.pid -eq $Pid -and [string]$_.startTimeUtc -eq $StartTimeUtc }) | Select-Object -First 1 } else { $null }
        if (-not $session) { return }
        # An explicit stop clears the PID first. This watcher therefore only
        # records an unrequested exit of the exact process it was assigned to.
        if ($session.status -in @('starting', 'running')) {
            $now = [DateTime]::UtcNow
            $session.status = 'error'
            foreach ($pair in @(@('pid',0),@('startTimeUtc',$null),@('reservationToken',$null),@('reservationTimeUtc',$null),@('reservationOwner',$null),@('stoppedAtUtc',$now.ToString('o')),@('lastEvent','exited unexpectedly'),@('lastError','Managed application process exited unexpectedly. Inspect the project logs before restarting.'))) {
                $session | Add-Member -NotePropertyName $pair[0] -NotePropertyValue $pair[1] -Force
            }
            foreach ($dependent in @(Get-SgSessionDependents $entry ([string]$session.target) | Where-Object { [string]$_.status -in @('starting','running') })) {
                $dependent | Add-Member -NotePropertyName lastEvent -NotePropertyValue "shared frontend owner $([string]$session.target) exited at $($now.ToLocalTime().ToString('HH:mm:ss'))" -Force
                $exited.Dependents.Add([string]$dependent.target)
            }
            $exited.Owner = [string]$session.target
        }
    } | Out-Null
    # A target sharing the exited owner's frontend can no longer serve anything: it is stopped with the
    # usual extinction proof instead of leaving its supervisor alive behind an error status. Logs stay on disk.
    foreach ($target in @($exited.Dependents)) {
        try { [void](Stop-SgProject $Config $ProjectPath -PreserveBackend -Target $target -Reason "shared frontend owner $($exited.Owner) exited") }
        catch { Write-SgWarn "Could not stop the $target target after its shared frontend exited: $($_.Exception.Message)" }
    }
}

function Start-SgManagedProcessExitMonitor([object]$Config, [string]$ProjectPath, [int]$Pid, [string]$StartTimeUtc) {
    if ($Pid -le 0 -or [string]::IsNullOrWhiteSpace($StartTimeUtc)) { throw 'A managed process exit monitor requires a verified process identity.' }
    $modulePath = $MyInvocation.MyCommand.Module.Path
    $configLiteral = ConvertTo-SgPowerShellLiteral $Config.RuntimeDirectory
    $projectLiteral = ConvertTo-SgPowerShellLiteral $ProjectPath
    $startLiteral = ConvertTo-SgPowerShellLiteral $StartTimeUtc
    $moduleLiteral = ConvertTo-SgPowerShellLiteral $modulePath
    $script = @(
        "`$ErrorActionPreference='Stop'",
        "Wait-Process -Id $Pid -ErrorAction SilentlyContinue",
        "Import-Module $moduleLiteral -Force -DisableNameChecking",
        "`$config=Get-SgDevConfig; if([IO.Path]::GetFullPath(`$config.RuntimeDirectory)-ine[IO.Path]::GetFullPath($configLiteral)){exit 0}",
        "Complete-SgManagedProcessExit `$config $projectLiteral $Pid $startLiteral"
    ) -join '; '
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
    $powershell = Resolve-SgPowerShellExecutable
    $creation = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = "`"$powershell`" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
        CurrentDirectory = $Config.RuntimeDirectory
        ProcessStartupInformation = (New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 })
    }
    if (-not $creation -or [int]$creation.ReturnValue -ne 0 -or [int]$creation.ProcessId -le 0) { throw 'Managed process exit monitor could not be created.' }
}

# Every managed PowerShell process, classified against the registry for s doctor and s unlock.
# Each running session normally owns two: its job supervisor and the exit watcher above, which
# is detached (WMI-created) by design. Only a process that matches no live owner is an orphan.
function Get-SgRuntimeProcessReport([object]$Config) {
    $hostRoot = [IO.Path]::GetDirectoryName((Resolve-SgPowerShellExecutable))
    $all = @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,ExecutablePath,CommandLine,CreationDate -ErrorAction SilentlyContinue)
    $alive = @{}; foreach ($process in $all) { $alive[[int]$process.ProcessId] = $process }
    $owned = @{}; $ended = @{}
    foreach ($project in @((Read-SgRegistry $Config).projects)) {
        foreach ($session in @(Get-SgEntrySessions $project)) {
            if ([int]$session.pid -le 0) { continue }
            $label = "$($project.name) ($($session.target))"
            if ([string]$session.status -in @('starting','running')) { $owned[[int]$session.pid] = $label }
            # An ended session that still records a live pid is cleaned by s stop, which proves extinction.
            else { $ended[[int]$session.pid] = "$label is $($session.status); run s stop -ProjectPath `"$($project.path)`"" }
        }
    }
    # The calling s command and its launchers are never reported.
    $self = @{}; $cursor = $PID
    while ($cursor -gt 0 -and $alive.ContainsKey($cursor) -and -not $self.ContainsKey($cursor)) { $self[$cursor] = $true; $cursor = [int]$alive[$cursor].ParentProcessId }
    $lock = Get-SgRegistryLockState $Config
    $rows = foreach ($process in $all) {
        $id = [int]$process.ProcessId
        $path = [string]$process.ExecutablePath
        if ($self.ContainsKey($id) -or -not $path -or -not $path.StartsWith($hostRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { continue }
        $command = [string]$process.CommandLine
        $script = $command
        $encoded = [regex]::Match($command, '-EncodedCommand\s+(\S+)')
        if ($encoded.Success) { try { $script = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String($encoded.Groups[1].Value)) } catch { } }
        $role = 'other'; $state = 'active'; $detail = ''
        $watched = [regex]::Match($script, 'Wait-Process -Id (\d+)')
        if ($script -match 'Complete-SgManagedProcessExit' -and $watched.Success) {
            $role = 'exit-watcher'; $target = [int]$watched.Groups[1].Value
            if ($alive.ContainsKey($target)) { $state = 'healthy'; $detail = "waits for pid $target$(if ($owned.ContainsKey($target)) { " = $($owned[$target])" })" }
            else { $state = 'orphan'; $detail = "its pid $target already exited" }
        } elseif ($script -match 'ShipGlowsJobNative') {
            $role = 'supervisor'
            if ($owned.ContainsKey($id)) { $state = 'healthy'; $detail = $owned[$id] }
            elseif ($ended.ContainsKey($id)) { $state = 'stale'; $detail = $ended[$id] }
            else { $state = 'orphan'; $detail = 'no registry session owns it' }
        } elseif ($command -match 'ShipGlows\.FlutterSupervisor\.ps1') {
            $role = 'flutter-supervisor'; $parent = [int]$process.ParentProcessId
            if ($owned.ContainsKey($parent)) { $state = 'healthy'; $detail = $owned[$parent] }
            elseif ($ended.ContainsKey($parent)) { $state = 'stale'; $detail = $ended[$parent] }
            else { $state = 'orphan'; $detail = 'its managed supervisor is gone' }
        } elseif ($command -match 'shipglows-devserver\.ps1') {
            $role = 'cli'; $detail = 's command'
        }
        $started = if ($process.CreationDate) { [DateTime]$process.CreationDate } else { Get-Date }
        # A start registers its supervisor a moment after creating it.
        if ($state -eq 'orphan' -and ((Get-Date) - $started).TotalSeconds -lt 60) { $state = 'starting' }
        [pscustomobject]@{ Pid = $id; Role = $role; State = $state; StartedAt = $started; Detail = $detail; LockHolder = ($lock.Busy -and $lock.OwnerPid -eq $id) }
    }
    return [pscustomobject]@{ Lock = $lock; Processes = @($rows | Sort-Object StartedAt) }
}

# A live web process launched by Start-SgProjectCore stays 'starting' while that start
# still owns its readiness wait (bounded by Wait-SgProjectReady's 1800 s cap), so a
# concurrent status read does not report a slow dev-server boot as an error.
function Test-SgStartupGraceActive([object]$Entry, [int]$GraceSeconds = 1800) {
    if (-not $Entry -or [string]$Entry.status -notin @('starting','error')) { return $false }
    if (-not $Entry.PSObject.Properties['startTimeUtc'] -or -not $Entry.startTimeUtc) { return $false }
    try { $started = ([DateTimeOffset]::Parse([string]$Entry.startTimeUtc, [Globalization.CultureInfo]::InvariantCulture)).UtcDateTime } catch { return $false }
    return (([datetime]::UtcNow - $started).TotalSeconds -lt $GraceSeconds)
}

function Test-SgHttpReady([int]$Port) {
    # Windows takes about 2 s to refuse a loopback connect to a closed port (SYN retries), and this probe
    # runs for every live web session on each status read: a port nobody listens on answers at once.
    try {
        # One reconciliation pass reads the listener table once for all its sessions.
        $passCache = $script:SgReconcileProbeCache
        $ports = if ($passCache -is [hashtable] -and $passCache.ContainsKey('listening-ports')) { $passCache['listening-ports'] } else { $null }
        if ($null -eq $ports) {
            $ports = [Collections.Generic.HashSet[int]]::new()
            foreach ($listener in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()) { [void]$ports.Add($listener.Port) }
            if ($passCache -is [hashtable]) { $passCache['listening-ports'] = $ports }
        }
        if (-not $ports.Contains($Port)) { return $false }
    } catch { }
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port" -TimeoutSec 2 -ErrorAction Stop | Out-Null
        return $true
    } catch {
        $tcp = New-Object Net.Sockets.TcpClient
        try {
            $tcp.Connect('127.0.0.1', $Port)
            return $tcp.Connected
        } catch {
            return $false
        } finally {
            $tcp.Dispose()
        }
    }
}

function Test-SgHttpPathReady([int]$Port, [string]$Path) {
    # A declared readiness path must answer 2xx: an open socket alone is not readiness.
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port$Path" -TimeoutSec 2 -MaximumRedirection 0 -ErrorAction Stop
        return [int]$response.StatusCode -ge 200 -and [int]$response.StatusCode -lt 300
    } catch { return $false }
}

function Wait-SgHttpReady([int]$Port, [int]$TimeoutSeconds = 60) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-SgHttpReady $Port) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Protect-SgOwnerOnlyPath([string]$Path) {
    $item=Get-Item -LiteralPath $Path -Force -ErrorAction Stop;if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Managed runtime path must not be a reparse point: $Path"}
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User;$acl=Get-Acl -LiteralPath $Path;$acl.SetAccessRuleProtection($true,$false);foreach($rule in @($acl.Access)){$acl.RemoveAccessRuleAll($rule)}
    $inheritance=if($item.PSIsContainer){[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'}else{[Security.AccessControl.InheritanceFlags]::None};$access=New-Object Security.AccessControl.FileSystemAccessRule($sid,[Security.AccessControl.FileSystemRights]::FullControl,$inheritance,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow);$acl.AddAccessRule($access);Set-Acl -LiteralPath $Path -AclObject $acl
}
function Test-SgOwnerOnlyPath([string]$Path) { try{$acl=Get-Acl -LiteralPath $Path;$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$allowed=@($acl.Access|Where-Object{$_.AccessControlType -eq 'Allow'});return [bool]($acl.AreAccessRulesProtected -and $allowed.Count -eq 1 -and $allowed[0].IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq $sid)}catch{return $false} }
function Assert-SgNoReparseTree([string]$Path) { $root=Get-Item -LiteralPath $Path -Force -ErrorAction Stop;if($root.Attributes-band[IO.FileAttributes]::ReparsePoint){throw 'Managed Flutter IPC path is a reparse point.'};foreach($item in @(Get-ChildItem -LiteralPath $Path -Force -Recurse -ErrorAction Stop)){if($item.Attributes-band[IO.FileAttributes]::ReparsePoint){throw 'Managed Flutter IPC tree contains a reparse point.'}} }

function Get-SgFlutterMachineState([string]$LogPath) {
    $appIds = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::Ordinal)
    $started = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::Ordinal)
    $stopped = @{}
    if (Test-Path -LiteralPath $LogPath -PathType Leaf) {
        foreach ($line in @(Get-Content -LiteralPath $LogPath -ErrorAction SilentlyContinue)) {
            if ([string]::IsNullOrWhiteSpace($line)) { continue }
            try { $messages = @(([string]$line | ConvertFrom-Json -ErrorAction Stop)) } catch { continue }
            foreach ($message in $messages) {
                if (-not $message -or -not $message.event -or -not $message.params) { continue }
                $appId = [string]$message.params.appId
                if ([string]::IsNullOrWhiteSpace($appId)) { continue }
                switch ([string]$message.event) {
                    'app.start' { [void]$appIds.Add($appId) }
                    'app.started' { [void]$started.Add($appId) }
                    'app.stop' { $stopped[$appId] = if ($message.params.error) { [string]$message.params.error } else { 'Flutter stopped before startup completed.' } }
                }
            }
        }
    }
    foreach ($appId in $appIds) {
        if ($stopped.ContainsKey($appId)) { return [pscustomobject]@{ Ready=$false; AppId=$appId; Error=[string]$stopped[$appId] } }
        if ($started.Contains($appId)) { return [pscustomobject]@{ Ready=$true; AppId=$appId; Error=$null } }
    }
    return [pscustomobject]@{ Ready=$false; AppId=$null; Error=$null }
}

function Wait-SgFlutterReady([string]$LogPath, [int]$TimeoutSeconds = 90) {
    $deadline = (Get-Date).AddSeconds([Math]::Max(0, $TimeoutSeconds))
    do {
        $state = Get-SgFlutterMachineState $LogPath
        if ($state.Ready -or $state.Error) { return $state }
        if ((Get-Date) -ge $deadline) { break }
        Start-Sleep -Milliseconds 250
    } while ($true)
    return [pscustomobject]@{ Ready=$false; AppId=$null; Error='Flutter application startup timed out before app.started.' }
}

function Protect-SgDiagnosticText([string]$Text) {
    if ($null -eq $Text) { return '' }
    $result = [string]$Text
    $quotedOrAtom = '(?:"[^"\r\n]*"|''[^''\r\n]*''|[^\s,;]+)'
    $result = [regex]::Replace($result, '(?i)\b(authorization)(\s*(?::|=)?\s*)(bearer|basic)(\s+)'+$quotedOrAtom, '$1$2$3$4[REDACTED]')
    $result = [regex]::Replace($result, '(?i)\b(bearer)(\s+)'+$quotedOrAtom, '$1$2[REDACTED]')
    $key = '(?i)\b(token|secret|password|api[-_]?key|dart-define)\b'
    $result = [regex]::Replace($result, $key+'(\s*(?::|=)\s*)'+$quotedOrAtom, '$1$2[REDACTED]')
    $result = [regex]::Replace($result, $key+'(\s+)(?:"[^"\r\n]*"|''[^''\r\n]*'')', '$1$2[REDACTED]')
    $result = [regex]::Replace($result, $key+'(\s+)(?!(?:is|was|missing|invalid|validation|required|failed|not|unset|empty)\b)[^\s,;]+', '$1$2[REDACTED]')
    $result = [regex]::Replace($result, '(?i)(https?://)[^@\s/]+@', '$1')
    $result = [regex]::Replace($result, '\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{16,}|xox[baprs]-[A-Za-z0-9-]+)', '[REDACTED]')
    return $result
}

function Get-SgStartupFailure([string]$ErrorLogPath, [string]$Fallback = 'Process exited during startup.') {
    if ([string]::IsNullOrWhiteSpace($ErrorLogPath) -or -not (Test-Path -LiteralPath $ErrorLogPath -PathType Leaf)) { return $Fallback }
    try {
        $tail = (Get-SgBoundedFileTail $ErrorLogPath 8192).Trim()
        $tail = Protect-SgDiagnosticText $tail
        if ($tail.Length -gt 1200) { $tail = $tail.Substring($tail.Length - 1200) }
        if ($tail) { return "Process exited during startup: $tail" }
    } catch { }
    return $Fallback
}

# Terminal Gradle/adb failure in the tail of this launch's logs (they are per-launch files), or ''.
# Case-sensitive and conservative. Default pattern (Tauri): `tauri android dev` stays alive after
# Gradle or adb fails, so without it the start waits for the 30-minute build deadline.
# -Machine (Flutter --machine logs): lines may be JSON events (app.log, daemon.logMessage), so their
# text is unwrapped before matching and the excerpt starts a few lines before the hit.
function Get-SgAndroidBuildLogFailure([string[]]$LogPath, [string]$Pattern = '(?:INSTALL_FAILED_[A-Z_]+|BUILD FAILED|Execution failed for task|adb: failed to install)', [switch]$Machine) {
    foreach ($path in @($LogPath)) {
        if ([string]::IsNullOrWhiteSpace($path) -or -not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        try {
            $tail = Get-SgBoundedFileTail $path 16384
            if (-not $Machine) {
                $hit = [regex]::Match($tail, '(?m)^.*'+$Pattern+'.*$')
                if (-not $hit.Success) { continue }
                $excerpt = (Protect-SgDiagnosticText $tail.Substring($hit.Index)).Trim()
                if ($excerpt.Length -gt 600) { $excerpt = $excerpt.Substring(0, 600) }
                return "$excerpt (log: $path)"
            }
            $lines = New-Object 'Collections.Generic.List[string]'
            foreach ($raw in ($tail -split '\r?\n')) {
                $line = $raw.Trim()
                if (-not $line) { continue }
                $text = $null
                if ($line.StartsWith('[') -or $line.StartsWith('{')) {
                    try {
                        foreach ($event in @($line | ConvertFrom-Json -ErrorAction Stop)) {
                            $params = $event.PSObject.Properties['params']
                            foreach ($name in 'log','message','error') {
                                if ($params -and $params.Value -and $params.Value.PSObject.Properties[$name] -and $params.Value.$name -is [string] -and $params.Value.$name.Trim()) { $text = $params.Value.$name; break }
                            }
                        }
                    } catch { }
                }
                foreach ($part in (@(if ($null -ne $text) { $text } else { $line }) -split '\r?\n')) { if ($part.Trim()) { $lines.Add($part.Trim()) } }
            }
            $index = -1
            for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -cmatch $Pattern) { $index = $i; break } }
            if ($index -lt 0) { continue }
            $first = [Math]::Max(0, $index - 3); $last = [Math]::Min($lines.Count - 1, $index + 2)
            $excerpt = (Protect-SgDiagnosticText ($lines[$first..$last] -join ' | ')).Trim()
            if ($excerpt.Length -gt 600) { $excerpt = $excerpt.Substring(0, 600) }
            return "$excerpt (log: $path)"
        } catch { }
    }
    return ''
}

function Wait-SgProjectReady([string]$Kind,[int]$Port, [string]$LogPath, [int]$TimeoutSeconds = 90, [object]$ProcessEntry = $null, [string]$ErrorLogPath = '', [object]$TauriAndroid = $null, [string]$TauriDesktopLaunchPath = '', [string]$ReadinessPath = '') {
    if ($Kind -eq 'flutter-web') { return Wait-SgFlutterReady $LogPath $TimeoutSeconds }
    $deadline = (Get-Date).AddSeconds([Math]::Min([Math]::Max(0, $TimeoutSeconds), 1800))
    $androidInstalledAt = $null
    do {
        if ($ProcessEntry -and -not (Test-SgProcessIdentity $ProcessEntry)) {
            return [pscustomobject]@{ Ready=$false; AppId=$null; Error=(Get-SgStartupFailure $ErrorLogPath) }
        }
        $answered = if ($ReadinessPath) { Test-SgHttpPathReady $Port $ReadinessPath } else { Test-SgHttpReady $Port }
        if ($answered -and (-not $ProcessEntry -or (Test-SgProcessIdentity $ProcessEntry))) {
            if ($Kind -eq 'tauri') {
                Start-Sleep -Milliseconds 1200
                if ($ProcessEntry -and -not (Test-SgProcessIdentity $ProcessEntry)) {
                    return [pscustomobject]@{ Ready=$false; AppId=$null; Error=(Get-SgStartupFailure $ErrorLogPath) }
                }
                if (-not (Test-SgHttpReady $Port)) {
                    return [pscustomobject]@{ Ready=$false; AppId=$null; Error=(Get-SgStartupFailure $ErrorLogPath 'Tauri dev server stopped during startup.') }
                }
                # The frontend is up long before the Rust/Gradle build installs the app on the phone.
                # Running is not enough: the copy must be this build, so a readable install stamp has to change.
                # One adb read per pass serves both checks below; '' means unreadable.
                $androidStamp = if ($TauriAndroid) { Get-SgAndroidPackageInstallStamp $TauriAndroid.Adb $TauriAndroid.Serial $TauriAndroid.AppId } else { '' }
                $androidBaseline = if ($TauriAndroid) { [string](Get-SgOptionalValue $TauriAndroid 'InstallStamp') } else { '' }
                if ($TauriAndroid -and -not ((Test-SgTauriAndroidAppRunning $TauriAndroid.Adb $TauriAndroid.Serial $TauriAndroid.AppId) -and -not ($androidStamp -and $androidStamp -eq $androidBaseline))) {
                    # A Gradle/adb failure leaves `tauri android dev` alive: fail on its log marker, not at the deadline.
                    $buildFailure = Get-SgAndroidBuildLogFailure @($ErrorLogPath, $LogPath)
                    if ($buildFailure) {
                        return [pscustomobject]@{ Ready=$false; AppId=$null; Error="The Android build or install failed for $($TauriAndroid.Serial): $buildFailure" }
                    }
                    # Once the new build is installed, an app that never runs crashed at launch: fail
                    # quickly instead of waiting for the long build deadline.
                    # An unreadable stamp (adb failure) is not proof of a new install.
                    if (-not $androidInstalledAt -and $androidStamp -and $androidStamp -ne $androidBaseline) { $androidInstalledAt = Get-Date }
                    if ($androidInstalledAt -and ((Get-Date) - $androidInstalledAt).TotalSeconds -ge 90) {
                        return [pscustomobject]@{ Ready=$false; AppId=$null; Error="The app was installed on $($TauriAndroid.Serial) but is not running after 90 s; it may crash at launch (see adb logcat)." }
                    }
                    if ((Get-Date) -ge $deadline) { break }
                    Start-Sleep -Seconds 3
                    continue
                }
                # A shared frontend answers before this target's Rust build ends; readiness is the native app itself.
                if ($TauriDesktopLaunchPath -and $ProcessEntry -and -not (Test-SgTauriDesktopAppRunning ([int]$ProcessEntry.pid) $TauriDesktopLaunchPath)) {
                    if ((Get-Date) -ge $deadline) { break }
                    Start-Sleep -Seconds 2
                    continue
                }
            }
            return [pscustomobject]@{ Ready=$true; AppId=$null; Error=$null }
        }
        if ((Get-Date) -ge $deadline) { break }
        Start-Sleep -Milliseconds 250
    } while ($true)
    $timeoutError = if ($ReadinessPath) { "Application readiness timed out: GET http://127.0.0.1:$Port$ReadinessPath never answered 2xx." } else { 'Application readiness timed out.' }
    return [pscustomobject]@{ Ready=$false; AppId=$null; Error=$timeoutError }
}

function Get-SgBrowserExtensionManifestPaths([string]$ProjectPath) {
    $descriptor = Get-SgBrowserExtensionDescriptor $ProjectPath 'Chromium'
    if ($descriptor -and $descriptor.ManifestPath) { return @([string]$descriptor.ManifestPath) }
    return @()
}

function Test-SgBrowserExtensionManifest([string]$Path, [DateTime]$FreshSinceUtc) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    try {
        $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt 1048576 -or $item.LastWriteTimeUtc -lt $FreshSinceUtc) { return $false }
        $manifest = [IO.File]::ReadAllText($Path) | ConvertFrom-Json -ErrorAction Stop
        foreach ($requiredProperty in @('manifest_version','name','version')) {
            if (-not $manifest.PSObject.Properties[$requiredProperty]) { return $false }
        }
        return [int]$manifest.manifest_version -eq 3 -and -not [string]::IsNullOrWhiteSpace([string]$manifest.name) -and -not [string]::IsNullOrWhiteSpace([string]$manifest.version)
    } catch { return $false }
}

function Wait-SgBrowserExtensionReady([string]$ProjectPath, [int]$Port, [int]$TimeoutSeconds = 240, [object]$ProcessEntry = $null, [string]$ErrorLogPath = '', [string]$LogPath = '') {
    $freshSince = [DateTime]::UtcNow.AddSeconds(-2)
    if ($ProcessEntry -and $ProcessEntry.PSObject.Properties['startTimeUtc'] -and $ProcessEntry.startTimeUtc) {
        try { $freshSince = ([DateTimeOffset]::Parse([string]$ProcessEntry.startTimeUtc, [Globalization.CultureInfo]::InvariantCulture)).UtcDateTime.AddSeconds(-2) } catch { }
    }
    $deadline = (Get-Date).AddSeconds([Math]::Max(0, $TimeoutSeconds))
    do {
        if ($ProcessEntry -and -not (Test-SgProcessIdentity $ProcessEntry)) {
            return [pscustomobject]@{ Ready=$false; AppId=$null; ManifestPath=$null; Error=(Get-SgStartupFailure $ErrorLogPath) }
        }
        # Vite moves to the next port when its own is taken; the extension would then miss its HMR server.
        if ($LogPath -and (Test-Path -LiteralPath $LogPath -PathType Leaf)) {
            $logTail = try { Get-SgBoundedFileTail $LogPath 65536 } catch { '' }
            if ($logTail -match "Port $Port is in use") {
                return [pscustomobject]@{ Ready=$false; AppId=$null; ManifestPath=$null; Error="Port $Port is already used by another process, so the dev server moved to another port and the extension cannot reach its HMR server. Free port $Port or start with another port." }
            }
        }
        if (-not (Test-SgPortAvailable $Port)) {
            foreach ($manifestPath in @(Get-SgBrowserExtensionManifestPaths $ProjectPath)) {
                if (Test-SgBrowserExtensionManifest $manifestPath $freshSince) {
                    return [pscustomobject]@{ Ready=$true; AppId=$null; ManifestPath=$manifestPath; Error=$null }
                }
            }
        }
        if ((Get-Date) -ge $deadline) { break }
        Start-Sleep -Milliseconds 250
    } while ($true)
    return [pscustomobject]@{ Ready=$false; AppId=$null; ManifestPath=$null; Error='Browser extension readiness timed out before a fresh Manifest V3 package and HMR listener were available.' }
}

function Update-SgFlutterReadinessWindow([bool]$WasActiveProgress,[bool]$IsActiveProgress,[datetime]$Deadline,[int]$TimeoutSeconds,[datetime]$Now=(Get-Date)) {
    if($WasActiveProgress-and-not$IsActiveProgress){$Deadline=$Now.AddSeconds([Math]::Max(0,$TimeoutSeconds))}
    [pscustomobject]@{ActiveProgress=$IsActiveProgress;Deadline=$Deadline}
}

# Latest file write under any of the given directories (missing ones are skipped). ShallowPath
# roots are walked only ShallowDepth levels deep, counting directory and file writes, so a huge
# tree such as the extracted Gradle distributions stays cheap enough to poll every few seconds.
function Get-SgLatestWriteUtc([string[]]$Path,[string[]]$ShallowPath=@(),[int]$ShallowDepth=2) {
    $latest=[datetime]::MinValue
    foreach($root in @($Path)){
        if(-not$root-or-not[IO.Directory]::Exists($root)){continue}
        try{foreach($file in ([IO.DirectoryInfo]$root).EnumerateFiles('*',[IO.SearchOption]::AllDirectories)){if($file.LastWriteTimeUtc-gt$latest){$latest=$file.LastWriteTimeUtc}}}catch{}
    }
    foreach($root in @($ShallowPath)){
        if(-not$root-or-not[IO.Directory]::Exists($root)){continue}
        $pending=New-Object 'Collections.Generic.Queue[object]';$pending.Enqueue(@{Dir=[IO.DirectoryInfo]$root;Depth=0})
        while($pending.Count-gt0){
            $item=$pending.Dequeue();$dir=$item.Dir
            try{
                if($dir.LastWriteTimeUtc-gt$latest){$latest=$dir.LastWriteTimeUtc}
                foreach($file in $dir.EnumerateFiles()){if($file.LastWriteTimeUtc-gt$latest){$latest=$file.LastWriteTimeUtc}}
                if([int]$item.Depth-lt$ShallowDepth){foreach($child in $dir.EnumerateDirectories()){$pending.Enqueue(@{Dir=$child;Depth=([int]$item.Depth+1)})}}
            }catch{}
        }
    }
    $latest
}

function Get-SgGradleUserHome { if($env:GRADLE_USER_HOME){[string]$env:GRADLE_USER_HOME}else{Join-Path $env:USERPROFILE '.gradle'} }

# Android build progress: Gradle writes intermediates under build\, project caches under
# android\.gradle, the Dart kernel under .dart_tool\flutter_build and the supervisor logs; a
# first build also fills the Gradle user home (distribution under wrapper\dists, dependencies
# under caches\modules-2, daemon logs under daemon). The extracted distributions are only
# walked shallowly: the whole tree holds tens of thousands of files.
function Get-SgFlutterAndroidBuildActivity([string]$LaunchPath,[string]$LaunchDirectory) {
    $gradleHome=Get-SgGradleUserHome
    [pscustomobject]@{
        Path=@((Join-Path $LaunchPath 'build'),(Join-Path $LaunchPath 'android\.gradle'),(Join-Path $LaunchPath '.dart_tool\flutter_build'),$LaunchDirectory,(Join-Path $gradleHome 'caches\modules-2'),(Join-Path $gradleHome 'daemon'))
        ShallowPath=@((Join-Path $gradleHome 'wrapper\dists'))
    }
}

# Why a first Android build will be slow, or '' when previous Gradle output and the wrapper
# distribution named by android\gradle\wrapper\gradle-wrapper.properties are already present.
function Get-SgFlutterAndroidColdBuildReason([string]$LaunchPath) {
    if(-not(Test-Path -LiteralPath (Join-Path $LaunchPath 'build\app') -PathType Container)){return 'no previous Gradle output under build\app'}
    $properties=Join-Path $LaunchPath 'android\gradle\wrapper\gradle-wrapper.properties'
    if(Test-Path -LiteralPath $properties -PathType Leaf){
        try{
            $line=@(Get-Content -LiteralPath $properties -ErrorAction Stop|Where-Object{$_-match'^\s*distributionUrl\s*='})|Select-Object -First 1
            if($line-and$line-match'/(gradle-[A-Za-z0-9.-]+)\.zip\s*$'){
                $name=$Matches[1];$dist=Join-Path (Get-SgGradleUserHome) "wrapper\dists\$name"
                if(-not(Test-Path -LiteralPath $dist -PathType Container)-or@(Get-ChildItem -LiteralPath $dist -Filter '*.ok' -File -Recurse -Depth 1 -ErrorAction SilentlyContinue).Count-eq0){return "Gradle distribution $name is not downloaded yet"}
            }
        }catch{}
    }
    ''
}

function Update-SgFlutterBuildStallDeadline([datetime]$StallDeadline,[datetime]$LastActivityUtc,[datetime]$LatestWriteUtc,[int]$StallTimeoutSeconds,[datetime]$Now=(Get-Date)) {
    if($LatestWriteUtc-gt$LastActivityUtc){$LastActivityUtc=$LatestWriteUtc;$StallDeadline=$Now.AddSeconds([Math]::Max(0,$StallTimeoutSeconds))}
    [pscustomobject]@{LastActivityUtc=$LastActivityUtc;StallDeadline=$StallDeadline}
}

# With BuildActivityPath, an active build is only cut after BuildStallTimeoutSeconds without
# any file write under those paths, or when ActiveProgressTimeoutSeconds (hard cap) is reached.
# Windows passes build\windows (native MSBuild) and .dart_tool\flutter_build (Dart kernel
# compile): a large Dart compile writes nothing under build\windows for minutes. Android passes
# Get-SgFlutterAndroidBuildActivity (Gradle output, caches and user home). BuildLabel names the
# target in the failure message ('' gives a plain "Flutter build"); BuildHint is appended to build failures.
# A cable or USB port that keeps dropping is a likelier cause than the build itself. One drop is a
# normal replug or adb restart, so it is only blamed from the second one.
function Get-SgFlutterAdbLinkNote([object]$State) {
    if(-not$State-or-not$State.PSObject.Properties['AdbLossCount']-or-not$State.PSObject.Properties['AdbLastLossAtUtc']){return ''}
    $count=0;if(-not[int]::TryParse([string]$State.AdbLossCount,[ref]$count)-or$count-lt2){return ''}
    $at='';$parsed=[datetimeoffset]::MinValue;if([datetimeoffset]::TryParse([string]$State.AdbLastLossAtUtc,[Globalization.CultureInfo]::InvariantCulture,[Globalization.DateTimeStyles]::AssumeUniversal,[ref]$parsed)){$at=" (last at $($parsed.ToLocalTime().ToString('HH:mm:ss')))"}
    $serial=if($State.PSObject.Properties['AdbSerial']-and$State.AdbSerial-match'^[A-Za-z0-9._:-]{1,128}$'){[string]$State.AdbSerial}else{'the device'}
    " The adb link to $serial dropped $count times during the build$at; check the cable or USB port."
}

# Terminal messages Flutter prints once it gives up (flutter_tools gradle.dart:654/1054 `Gradle task <t> failed with exit code <n>`,
# resident_runner.dart:420 `Error launching application on <device>.`). Raw adb/Gradle lines (INSTALL_FAILED_*, BUILD FAILED, ADB exited,
# Package install error) are retried by Flutter (uninstall then reinstall; Gradle maxRetries) and are deliberately not matched.
$script:SgFlutterAndroidTerminalPattern = 'Gradle task \S+ failed with exit code \d+|Error launching application on '

function Wait-SgFlutterSupervisorReady([string]$StatePath, [int]$TimeoutSeconds = 90, [object]$ProcessEntry = $null, [int]$ActiveProgressTimeoutSeconds = 600, [string[]]$BuildActivityPath = @(), [int]$BuildStallTimeoutSeconds = 300, [string[]]$BuildActivityShallowPath = @(), [string]$BuildLabel = '', [string]$BuildHint = '', [string[]]$FailureLogPath = @()) {
    $deadline=(Get-Date).AddSeconds([Math]::Max(0,$TimeoutSeconds))
    $progressDeadline=(Get-Date).AddSeconds([Math]::Max($TimeoutSeconds,$ActiveProgressTimeoutSeconds))
    $activeProgress=$false;$stalled=$false;$lastState=$null
    $stallDeadline=(Get-Date).AddSeconds([Math]::Max(0,$BuildStallTimeoutSeconds));$lastActivityUtc=Get-SgLatestWriteUtc $BuildActivityPath $BuildActivityShallowPath;$nextActivityScan=Get-Date
    $hasActivityPath=@(@($BuildActivityPath)+@($BuildActivityShallowPath)|Where-Object{$_}).Count-gt0
    $failureLogLength=@{}
    do {
        if(Test-Path -LiteralPath $StatePath -PathType Leaf){try{$state=Get-SgBoundedFileTail $StatePath 262144|ConvertFrom-Json -ErrorAction Stop;$lastState=$state;if($state.status -eq 'running' -and $state.appId){return [pscustomobject]@{Ready=$true;AppId=[string]$state.appId;Error=$null;DaemonPid=[int]$state.daemonPid}};if($state.status -eq 'error'){return [pscustomobject]@{Ready=$false;AppId=$null;Error=$($failure=if($state.lastError){Protect-SgDiagnosticText ([string]$state.lastError)}else{'Flutter supervisor failed.'};$failure+(Get-SgFlutterAdbLinkNote $state));DaemonPid=[int]$state.daemonPid}};$currentProgress=[bool](($state.PSObject.Properties['progressActive']-and[bool]$state.progressActive)-or[string]$state.status-eq'building');$timing=Update-SgFlutterReadinessWindow $activeProgress $currentProgress $deadline $TimeoutSeconds;$deadline=$timing.Deadline;$activeProgress=$timing.ActiveProgress}catch{}}
        if($ProcessEntry-and-not(Test-SgProcessIdentity $ProcessEntry)){return [pscustomobject]@{Ready=$false;AppId=$null;Error=('Flutter supervisor exited during startup.'+(Get-SgFlutterAdbLinkNote $lastState));DaemonPid=0}}
        # Flutter stays alive (or exits late) after an Android build/install failure: only its terminal messages end the wait early. Logs are rescanned only when they grew.
        $logChanged=$false;foreach($failurePath in @($FailureLogPath|Where-Object{$_})){$length=-1;try{$length=(Get-Item -LiteralPath $failurePath -ErrorAction Stop).Length}catch{};if($failureLogLength[$failurePath]-ne$length){$failureLogLength[$failurePath]=$length;$logChanged=$true}}
        if($logChanged){$buildFailure=Get-SgAndroidBuildLogFailure $FailureLogPath $script:SgFlutterAndroidTerminalPattern -Machine;if($buildFailure){return [pscustomobject]@{Ready=$false;AppId=$null;Error=("The Flutter Android build or install failed: $buildFailure"+(Get-SgFlutterAdbLinkNote $lastState));DaemonPid=0}}}
        $now=Get-Date
        if($hasActivityPath-and$now-ge$nextActivityScan){$nextActivityScan=$now.AddSeconds(5);$activity=Update-SgFlutterBuildStallDeadline $stallDeadline $lastActivityUtc (Get-SgLatestWriteUtc $BuildActivityPath $BuildActivityShallowPath) $BuildStallTimeoutSeconds $now;$stallDeadline=$activity.StallDeadline;$lastActivityUtc=$activity.LastActivityUtc}
        if($activeProgress-and$hasActivityPath-and$now-ge$stallDeadline){$stalled=$true;break}
        if(((-not$activeProgress)-and$now-ge$deadline)-or($activeProgress-and$now-ge$progressDeadline)){break};Start-Sleep -Milliseconds 250
    }while($true)
    $hint=if($BuildHint){" $BuildHint"}else{''};$target=if($BuildLabel){" $BuildLabel"}else{''};$linkNote=Get-SgFlutterAdbLinkNote $lastState
    [pscustomobject]@{Ready=$false;AppId=$null;Error=$(if($stalled){"Flutter$target build stalled: no build output for $BuildStallTimeoutSeconds seconds before app.started.$hint"}elseif($activeProgress){"Flutter$target build timed out after $ActiveProgressTimeoutSeconds seconds before app.started.$hint"}else{"Flutter supervisor timed out before app.started.$hint"})+$linkNote;DaemonPid=0}
}

# Flutter readiness per target. Windows and Android builds get a progress-aware window: the wait
# only ends after a stall without build output or at the 30-minute hard cap. Android's stall
# window is longer because a first build downloads the Gradle distribution as one large file.
function Wait-SgFlutterStartupReady([string]$LaunchDirectory,[string]$LaunchPath,[object]$Entry,[string]$ResolvedDevice,[string]$RequestedDevice) {
    $statePath=Join-Path $LaunchDirectory 'state.json'
    if($ResolvedDevice-eq'windows'){return Wait-SgFlutterSupervisorReady $statePath 90 $Entry 1800 @((Join-Path $LaunchPath 'build\windows'),(Join-Path $LaunchPath '.dart_tool\flutter_build')) 300 -BuildLabel 'Windows'}
    if($RequestedDevice-eq'android'){
        $cold=Get-SgFlutterAndroidColdBuildReason $LaunchPath
        if($cold){Write-SgInfo "First Flutter Android build ($cold): Gradle may download its distribution, dependencies and Android SDK components, which can take well over 10 minutes. ShipGlows keeps waiting while Gradle writes build output (cut after 10 minutes without output, hard cap 30 minutes)."}
        $activity=Get-SgFlutterAndroidBuildActivity $LaunchPath $LaunchDirectory
        return Wait-SgFlutterSupervisorReady $statePath 90 $Entry 1800 $activity.Path 600 -BuildActivityShallowPath $activity.ShallowPath -BuildLabel 'Android' -BuildHint 'A first Android build downloads the Gradle distribution, dependencies and Android SDK components; check the session logs with s status.' -FailureLogPath @((Join-Path $LaunchDirectory 'flutter.stderr.log'),(Join-Path $LaunchDirectory 'flutter.stdout.log'))
    }
    Wait-SgFlutterSupervisorReady $statePath 90 $Entry 600 -BuildLabel $(if($ResolvedDevice-in@('chrome','web-server')){'web'}else{[string]$ResolvedDevice}) -BuildHint $(if($ResolvedDevice-eq'web-server'){'Repeated HTTP requests to the web port hold the Flutter compile back during startup: stop any client polling it (script, open tab, monitor), then start again.'}else{''})
}

function Invoke-SgFlutterSupervisorCommand([object]$Entry,[ValidateSet('reload','restart','stop','open')][string]$Method,[int]$TimeoutSeconds=10) {
    # The supervisor can spend 10 seconds awaiting app.stop before publishing
    # its response. Do not enter forced cleanup while that request is pending.
    if($Method -in @('stop','open')){$TimeoutSeconds=[Math]::Max($TimeoutSeconds,12)}
    if(-not $Entry.PSObject.Properties['flutterLaunchDirectory'] -or -not $Entry.PSObject.Properties['flutterTokenPath']){throw 'Flutter supervisor identity is unavailable.'}
    $launch=[IO.Path]::GetFullPath([string]$Entry.flutterLaunchDirectory);$tokenPath=[IO.Path]::GetFullPath([string]$Entry.flutterTokenPath)
    if(-not $tokenPath.StartsWith($launch.TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or -not(Test-Path -LiteralPath $tokenPath -PathType Leaf)){throw 'Flutter supervisor token identity is invalid.'};Assert-SgNoReparseTree $launch;if(-not(Test-SgOwnerOnlyPath $launch)-or-not(Test-SgOwnerOnlyPath $tokenPath)){throw 'Flutter supervisor IPC ACL is not owner-only.'}
    $token=[IO.File]::ReadAllText($tokenPath).Trim();if($token -notmatch '^[a-f0-9]{64}$'){throw 'Flutter supervisor token is invalid.'}
    $id=[guid]::NewGuid().ToString('N');$commandDir=Join-Path $launch 'commands';$response=Join-Path (Join-Path $launch 'responses') "$id.json";Ensure-SgDirectory $commandDir
    $target=Join-Path $commandDir "$id.json";$temp="$target.tmp";$json=[ordered]@{token=$token;id=$id;method=$Method}|ConvertTo-Json -Compress;[IO.File]::WriteAllText($temp,$json,(New-Object Text.UTF8Encoding($false)));Move-Item -LiteralPath $temp -Destination $target -Force
    try{$deadline=(Get-Date).AddSeconds($TimeoutSeconds);while((Get-Date)-lt $deadline){if(Test-Path -LiteralPath $response -PathType Leaf){$info=Get-Item -LiteralPath $response;if($info.Length-gt65536){throw 'Flutter supervisor response exceeds 64 KiB.'};try{$result=Get-Content -LiteralPath $response -Raw|ConvertFrom-Json -ErrorAction Stop}finally{Remove-Item -LiteralPath $response -Force -ErrorAction SilentlyContinue};$names=@($result.PSObject.Properties.Name);if($result -is[array]-or-not($result.PSObject.Properties['ok'])-or$result.ok-isnot[bool]){throw 'Malformed Flutter supervisor response.'};if($result.ok){if(($names|Sort-Object)-join',' -ne 'method,ok'-or[string]$result.method-cne$Method){throw 'Mismatched Flutter supervisor response.'};return $result}else{if(($names|Sort-Object)-join',' -ne 'error,ok'){throw 'Malformed Flutter supervisor response.'};throw $(if($result.error-is[string]-and$result.error.Length-gt0-and$result.error.Length-le512){"Flutter supervisor command failed: $($result.error)"}else{'Flutter supervisor command failed.'})}};Start-Sleep -Milliseconds 100};throw "Flutter supervisor $Method command timed out."}finally{if(Test-Path -LiteralPath $target -PathType Leaf){Remove-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue};if(Test-Path -LiteralPath $temp -PathType Leaf){Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue}}
}

function Invoke-SgFlutterProjectReload([object]$Config,[string]$ProjectPath,[int]$TimeoutSeconds=10,[string]$Target='',[switch]$Full) {
    # Hot reload is identity-bound: the registered process, supervisor state, daemon and app must all
    # match before the existing authenticated reload IPC is used. It never stops, starts or rebuilds.
    # Without a target every running Flutter target of the surface reloads. -Full sends a hot restart
    # (state rebuilt from main(), e.g. after route changes) through the same identity checks.
    $result={ param([string]$Status,[string]$Reason,[string]$Name=$null); [pscustomobject]@{Status=$Status;Reason=$Reason;Name=$Name} }
    if([string]::IsNullOrWhiteSpace($ProjectPath)){return (& $result 'unavailable' 'ProjectPath is required.')}
    try{$path=ConvertTo-SgCanonicalPath $ProjectPath}catch{return (& $result 'unavailable' 'The project path is invalid.')}
    $entry=@((Reconcile-SgRegistry $Config).projects|Where-Object{$_.path -eq $path})|Select-Object -First 1
    if(-not $entry){return (& $result 'unavailable' 'The project is not registered.')}
    if($entry.kind -ne 'flutter-web'){return (& $result 'unavailable' 'The registered project is not a managed Flutter session.')}
    $sessions=@(Get-SgEntrySessions $entry|Where-Object{-not $Target -or [string]$_.target -eq $Target})
    $running=@($sessions|Where-Object{[string]$_.status -eq 'running'})
    if($running.Count -eq 0){$latest=Select-SgPrimarySession $sessions;$status=if($latest){[string]$latest.status}else{'stopped'};return (& $result 'unavailable' "The Flutter session is not ready (status=$status).")}
    $outcomes=@($running|ForEach-Object{Invoke-SgFlutterSessionReload (Get-SgSessionView $entry $_) $TimeoutSeconds -Full:$Full})
    if($outcomes.Count -eq 1){return $outcomes[0]}
    $targets=@($running|ForEach-Object{[string]$_.target}) -join ', '
    $failed=@(for($index=0;$index -lt $outcomes.Count;$index++){if($outcomes[$index].Status -ne 'succeeded'){[pscustomobject]@{Target=[string]$running[$index].target;Outcome=$outcomes[$index]}}})
    if($failed.Count -eq 0){return (& $result 'succeeded' $null "$([string]$entry.name) [$targets]")}
    return (& $result $failed[0].Outcome.Status ("$($failed[0].Target): $($failed[0].Outcome.Reason)") "$([string]$entry.name) [$targets]")
}

function Invoke-SgFlutterSessionReload([object]$entry,[int]$TimeoutSeconds=10,[switch]$Full) {
    $result={ param([string]$Status,[string]$Reason,[string]$Name=$null); [pscustomobject]@{Status=$Status;Reason=$Reason;Name=$Name} }
    if($entry.status -ne 'running'){return (& $result 'unavailable' "The Flutter session is not ready (status=$($entry.status)).")}
    if($entry.PSObject.Properties['flutterMode'] -and [string]$entry.flutterMode -eq 'profile'){return (& $result 'unavailable' "Flutter profile sessions support neither hot reload nor hot restart (Flutter: 'Restart is not supported in profile mode'). Rebuild with s restart -ProjectPath <path> -FlutterMode profile, or start a debug session for iterative work.")}
    if(-not $entry.PSObject.Properties['flutterAppId'] -or [string]::IsNullOrWhiteSpace([string]$entry.flutterAppId)){return (& $result 'unavailable' 'The Flutter application identity is unavailable.')}
    if(-not (Test-SgProcessIdentity $entry)){return (& $result 'unavailable' 'The managed Flutter supervisor is not running.')}
    if(-not $entry.PSObject.Properties['flutterLaunchDirectory'] -or -not $entry.flutterLaunchDirectory){return (& $result 'unavailable' 'The Flutter supervisor identity is unavailable.')}
    try{Assert-SgNoReparseTree ([string]$entry.flutterLaunchDirectory)}catch{return (& $result 'unavailable' 'The Flutter supervisor identity is invalid.')}
    $state=Get-SgFlutterSupervisorState $entry
    if(-not $state){return (& $result 'unavailable' 'The Flutter supervisor readiness state is unavailable.')}
    if(-not $state.PSObject.Properties['status'] -or [string]$state.status -ne 'running' -or -not $state.PSObject.Properties['ready'] -or $state.ready -isnot [bool] -or -not $state.ready){return (& $result 'unavailable' 'The Flutter application is not ready.')}
    if(-not $state.PSObject.Properties['appId'] -or [string]$state.appId -cne [string]$entry.flutterAppId){return (& $result 'unavailable' 'The Flutter application identity is stale.')}
    if($entry.PSObject.Properties['flutterDaemonPid'] -and [int]$entry.flutterDaemonPid -gt 0 -and $state.PSObject.Properties['daemonPid'] -and [int]$state.daemonPid -ne [int]$entry.flutterDaemonPid){return (& $result 'unavailable' 'The Flutter daemon identity is stale.')}
    try{[void](Invoke-SgFlutterSupervisorCommand $entry $(if($Full){'restart'}else{'reload'}) $TimeoutSeconds);return (& $result 'succeeded' $null ([string]$entry.name))}
    catch{$reason=Protect-SgDiagnosticText $_.Exception.Message;$logs=Get-SgSessionLogFiles $entry;if($logs.Err){$reason+=" Log: $($logs.Err)"};return (& $result 'failed' $reason)}
}

function Get-SgBoundedFileTail([string]$Path,[int]$MaxBytes=262144) {
    $share=[IO.FileShare]::ReadWrite-bor[IO.FileShare]::Delete;$stream=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,$share);try{$count=[int][Math]::Min([int64][Math]::Max(0,$MaxBytes),$stream.Length);[void]$stream.Seek(-$count,[IO.SeekOrigin]::End);$buffer=New-Object byte[] $count;$read=0;while($read-lt$count){$n=$stream.Read($buffer,$read,$count-$read);if($n-le0){break};$read+=$n};[Text.Encoding]::UTF8.GetString($buffer,0,$read)}finally{$stream.Dispose()}
}

function Copy-SgFlutterDiagnostics([object]$Entry,[string]$DurableOut,[string]$DurableErr) {
    if(-not$Entry-or-not$Entry.PSObject.Properties['flutterLaunchDirectory']){return}
    $launch=[string]$Entry.flutterLaunchDirectory;if(-not(Test-Path -LiteralPath $launch -PathType Container)){return};Assert-SgNoReparseTree $launch
    # One copy per launch: a stop retried after a pending cleanup never duplicates the post-mortem.
    $marker=Join-Path $launch 'diagnostics.copied';if(Test-Path -LiteralPath $marker -PathType Leaf){return};[IO.File]::WriteAllText($marker,'')
    foreach($pair in @(@('flutter.stdout.log',$DurableOut),@('flutter.stderr.log',$DurableErr),@('flutter.reload.log',(Join-Path (Split-Path -Parent $DurableOut) 'reload.log')))){$source=Join-Path $launch $pair[0];if(Test-Path -LiteralPath $source -PathType Leaf){$text=Protect-SgDiagnosticText (Get-SgBoundedFileTail $source 262144);Add-Content -LiteralPath $pair[1] -Value $text}}
    $statePath=Join-Path $launch 'state.json';if(Test-Path -LiteralPath $statePath -PathType Leaf){try{if((Get-Item -LiteralPath $statePath).Length-gt262144){throw 'Oversized Flutter supervisor state.'};$state=(Get-SgBoundedFileTail $statePath 262144)|ConvertFrom-Json -ErrorAction Stop;$lastError=Protect-SgDiagnosticText ([string]$state.lastError);$protocolError=Protect-SgDiagnosticText ([string]$state.lastProtocolError);$summary=[ordered]@{status=[string]$state.status;lastError=$lastError;lastEvent=[string]$state.lastEvent;lastProtocolError=$protocolError;flutterExitCode=$(if($null-ne$state.flutterExitCode){[int]$state.flutterExitCode}else{$null});exitReason=[string]$state.exitReason;appId=[string]$state.appId;daemonPid=[int]$state.daemonPid}|ConvertTo-Json -Compress;Add-Content -LiteralPath $DurableOut -Value $summary}catch{Add-Content -LiteralPath $DurableErr -Value 'Flutter supervisor state could not be preserved.'}}
}

function Test-SgFlutterStartupRetryable([string]$Message) {return [bool](-not[string]::IsNullOrWhiteSpace($Message)-and$Message-match'(?i)(error waiting for a debug connection|log reader stopped unexpectedly|application stopped before app\.started)')}
function Move-SgFlutterRetryDiagnostics([string]$OutPath,[string]$ErrorPath) {foreach($path in @($OutPath,$ErrorPath)){if(Test-Path -LiteralPath $path -PathType Leaf){Move-Item -LiteralPath $path -Destination ($path+'.startup-previous') -Force}}}

function Get-SgFlutterSupervisorState([object]$Entry) {
    if(-not$Entry-or-not$Entry.PSObject.Properties['flutterLaunchDirectory']-or-not$Entry.flutterLaunchDirectory){return $null}
    $statePath=Join-Path ([string]$Entry.flutterLaunchDirectory) 'state.json'
    try{if(-not(Test-Path -LiteralPath $statePath -PathType Leaf)-or(Get-Item -LiteralPath $statePath).Length-gt262144){return $null};$state=Get-SgBoundedFileTail $statePath 262144|ConvertFrom-Json -ErrorAction Stop;if($state-is[array]){return $null};return $state}catch{return $null}
}

# Mirrors the VM service, DevTools and DTD URIs the supervisor parsed from flutter run --machine; a missing state clears them.
function Set-SgFlutterDebugEndpoints([object]$Entry,[object]$State) {
    foreach($pair in @(@('vmServiceUri','VmServiceUri'),@('devToolsUri','DevToolsUri'),@('dtdUri','DtdUri'))){
        $value=if($State-and$State.PSObject.Properties[$pair[1]]-and$State.($pair[1])-is[string]-and([string]$State.($pair[1])).Length-le2048-and[string]$State.($pair[1])-match'^(wss?|https?)://(127\.0\.0\.1|localhost|\[::1\])[:/]'){[string]$State.($pair[1])}else{$null}
        $Entry|Add-Member -NotePropertyName $pair[0] -NotePropertyValue $value -Force
    }
}

# The live Flutter logs are the supervisor's flutter.stdout.log / flutter.stderr.log; the durable session logs only receive their post-mortem copy.
function Get-SgSessionLogFiles([object]$Session) {
    $launch=if($Session.PSObject.Properties['flutterLaunchDirectory']-and$Session.flutterLaunchDirectory){[string]$Session.flutterLaunchDirectory}else{''}
    if($launch-and(Test-Path -LiteralPath (Join-Path $launch 'flutter.stdout.log') -PathType Leaf)){return [pscustomobject]@{Directory=$launch;Out=(Join-Path $launch 'flutter.stdout.log');Err=(Join-Path $launch 'flutter.stderr.log');Live=$true}}
    $out=if($Session.PSObject.Properties['logPath']-and$Session.logPath){[string]$Session.logPath}else{''};$err=if($Session.PSObject.Properties['errorLogPath']-and$Session.errorLogPath){[string]$Session.errorLogPath}else{''}
    $directory=if($err){Split-Path -Parent $err}elseif($out){Split-Path -Parent $out}else{''}
    return [pscustomobject]@{Directory=$directory;Out=$out;Err=$err;Live=$false}
}

function Copy-SgFlutterSessionDiagnostics([object]$Entry) {
    if(-not$Entry.PSObject.Properties['logPath']-or-not$Entry.logPath-or-not$Entry.PSObject.Properties['errorLogPath']-or-not$Entry.errorLogPath){return}
    try{Copy-SgFlutterDiagnostics $Entry ([string]$Entry.logPath) ([string]$Entry.errorLogPath)}catch{Write-SgWarn "Flutter logs could not be preserved: $($_.Exception.Message)"}
}

function Get-SgOwnedFlutterNativePids([object]$Entry) {
    if(-not$Entry-or$Entry.kind-ne'flutter-web'){return @()};$device=if($Entry.PSObject.Properties['flutterDeviceId']){[string]$Entry.flutterDeviceId}elseif($Entry.PSObject.Properties['flutterDevice']){[string]$Entry.flutterDevice}else{''};if($device-ne'windows'){return @()}
    $projectValue=if($Entry.PSObject.Properties['launchPath']-and$Entry.launchPath){[string]$Entry.launchPath}elseif($Entry.PSObject.Properties['path']-and$Entry.path){[string]$Entry.path}else{return @()}
    $project=[IO.Path]::GetFullPath($projectValue).TrimEnd('\','/')
    $cmake=Join-Path $project 'windows\CMakeLists.txt';if(-not(Test-Path -LiteralPath $cmake -PathType Leaf)){return @()}
    try{$cmakeText=[IO.File]::ReadAllText($cmake);$match=[regex]::Match($cmakeText,'(?im)^\s*set\s*\(\s*BINARY_NAME\s+"([A-Za-z0-9._-]+)"\s*\)\s*$');if(-not$match.Success){return @()};$expectedLeaf=$match.Groups[1].Value+'.exe'}catch{return @()}
    $runnerRoot=[IO.Path]::GetFullPath((Join-Path $project 'build\windows')).TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar
    # The managed session owns only the runner of its own build mode: Debug by default, Profile for a profile session; a Release runner is never a managed process.
    $runnerDirectory=if($Entry.PSObject.Properties['flutterMode']-and[string]$Entry.flutterMode-eq'profile'){'Profile'}else{'Debug'}
    $runnerPattern='(?i)[\\/]runner[\\/]'+$runnerDirectory+'[\\/][^\\/]+\.exe$'
    $started=$null;if($Entry.PSObject.Properties['startTimeUtc']-and$Entry.startTimeUtc){try{$started=([DateTimeOffset]::Parse([string]$Entry.startTimeUtc,[Globalization.CultureInfo]::InvariantCulture)).UtcDateTime.AddSeconds(-5)}catch{}}
    $owned=@()
    foreach($process in @(Get-SgReconcilePassProcesses)){
        try{$executable=[IO.Path]::GetFullPath([string]$process.ExecutablePath)}catch{continue}
        if(-not$executable.StartsWith($runnerRoot,[StringComparison]::OrdinalIgnoreCase)-or$executable-notmatch$runnerPattern-or-not([IO.Path]::GetFileName($executable).Equals($expectedLeaf,[StringComparison]::OrdinalIgnoreCase))){continue}
        if($started-and$process.PSObject.Properties['CreationDate']-and$process.CreationDate){try{if(([datetime]$process.CreationDate).ToUniversalTime()-lt$started){continue}}catch{continue}}
        $owned+=[int]$process.ProcessId
    }
    return @($owned|Sort-Object -Unique)
}

function Stop-SgOwnedFlutterNative([object]$Entry) {$owned=@(Get-SgOwnedFlutterNativePids $Entry);foreach($ownedPid in $owned){Stop-SgProcessTree $ownedPid};return $owned.Count-gt0}

function Wait-SgFlutterOwnedExtinction([object]$Entry,[int]$TimeoutSeconds=8,[int]$QuietMilliseconds=1000) {
    $deadline=(Get-Date).AddSeconds([Math]::Max(0,$TimeoutSeconds));$quietSince=$null
    do{
        $identityLive=Test-SgProcessIdentity $Entry;$launch=@(Get-SgOwnedFlutterLaunchPids $Entry);$browser=@(Get-SgOwnedFlutterBrowserPids $Entry);$listener=@(Get-SgOwnedFlutterListenerPids $Entry);$native=@(Get-SgOwnedFlutterNativePids $Entry)
        if(-not$identityLive){if($launch.Count-gt0){[void](Stop-SgOwnedFlutterLaunch $Entry)};if($browser.Count-gt0){[void](Stop-SgOwnedFlutterBrowser $Entry)};if($listener.Count-gt0){[void](Stop-SgOwnedFlutterListener $Entry)};if($native.Count-gt0){[void](Stop-SgOwnedFlutterNative $Entry)}}
        if(-not$identityLive-and$launch.Count-eq0-and$browser.Count-eq0-and$listener.Count-eq0-and$native.Count-eq0){if(-not$quietSince){$quietSince=Get-Date}elseif(((Get-Date)-$quietSince).TotalMilliseconds-ge[Math]::Max(0,$QuietMilliseconds)){return $true}}else{$quietSince=$null}
        if((Get-Date)-ge$deadline){return $false};Start-Sleep -Milliseconds 100
    }while($true)
}

function Remove-SgFlutterLaunchArtifacts([object]$Config,[object]$Entry) {
    if(-not$Entry-or-not$Entry.PSObject.Properties['flutterLaunchDirectory']-or-not$Entry.flutterLaunchDirectory){return $true};$launch=[IO.Path]::GetFullPath([string]$Entry.flutterLaunchDirectory);$base=[IO.Path]::GetFullPath((Join-Path $Config.RuntimeDirectory 'flutter-launch')).TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar
    if(-not$launch.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)-or(Split-Path $launch -Leaf)-notmatch'^[a-f0-9]{32}$'){throw 'Refusing Flutter launch cleanup outside the managed runtime identity.'};if(-not(Test-Path -LiteralPath $launch)){return $true};Assert-SgNoReparseTree $launch
    if(Test-SgProcessIdentity $Entry -or @(Get-SgOwnedFlutterLaunchPids $Entry).Count -gt 0 -or @(Get-SgOwnedFlutterBrowserPids $Entry).Count -gt 0 -or @(Get-SgOwnedFlutterListenerPids $Entry).Count -gt 0 -or @(Get-SgOwnedFlutterNativePids $Entry).Count -gt 0){throw 'Refusing Flutter launch cleanup while owned processes remain.'};Remove-Item -LiteralPath $launch -Recurse -Force;return -not(Test-Path -LiteralPath $launch)
}

function Get-SgListeningTcpPortSet {
    $ports = @{}
    try { foreach ($endpoint in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()) { $ports[[int]$endpoint.Port] = $true } } catch { return $null }
    return $ports
}

function Test-SgTcpPortListening([int]$Port) {
    try { foreach ($endpoint in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()) { if ($endpoint.Port -eq $Port) { return $true } }; return $false } catch { return $true }
}

# Reconciliation probes (process scans, HTTP) run once in an unlocked dry pass; the locked pass
# reuses every result whose inputs did not change, so registry.lock is never held across a probe.
$script:SgReconcileProbeCache = $null
function Invoke-SgReconcileProbe([string]$Key, [scriptblock]$Probe) {
    $cache = $script:SgReconcileProbeCache
    if ($null -eq $cache) { return & $Probe }
    if (-not $cache.ContainsKey($Key)) { $cache[$Key] = @(& $Probe) }
    return $cache[$Key]
}

# One process list and one listener list per reconciliation pass: every ended Flutter session asks
# for them, and enumerating them once per session made each status read cost tens of seconds. The
# locked pass starts empty, so a session changed since the dry pass is probed against fresh lists.
$script:SgReconcilePassCache = $null
function Get-SgReconcilePassProcesses {
    $cache = $script:SgReconcilePassCache
    if ($null -eq $cache) { return @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue) }
    if (-not $cache.ContainsKey('processes')) { $cache['processes'] = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue) }
    return $cache['processes']
}
function Get-SgReconcilePassListeners([int]$Port) {
    $cache = $script:SgReconcilePassCache
    if ($null -eq $cache) { return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) }
    if (-not $cache.ContainsKey('listeners')) { $cache['listeners'] = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue) }
    return @($cache['listeners'] | Where-Object { [int]$_.LocalPort -eq $Port })
}

function Reconcile-SgRegistry([object]$Config) {
    $previousCache = $script:SgReconcileProbeCache
    $previousPassCache = $script:SgReconcilePassCache
    $script:SgReconcileProbeCache = @{}
    $script:SgReconcilePassCache = @{}
    try {
        # Best effort: a failed dry pass only leaves its probes to the locked pass.
        try { & $script:SgReconcileMutation (Read-SgRegistry $Config -SkipMigration) | Out-Null } catch { }
        $script:SgReconcilePassCache = @{}
        return Invoke-SgRegistryMutation $Config -SkipProjection -Mutation $script:SgReconcileMutation
    } finally {
        $script:SgReconcileProbeCache = $previousCache
        $script:SgReconcilePassCache = $previousPassCache
    }
}

$script:SgReconcileMutation = {
        param($registry)
        # A status read never migrates a pre-target surface: it is reconciled in place as its own single
        # session and migrates with its next lifecycle change. Migrated surfaces adopt older-CLI writes here.
        foreach ($project in @($registry.projects)) { if ($project.PSObject.Properties['sessions']) { ConvertTo-SgSessionEntry $project } }
        $allSessions = @(foreach ($project in @($registry.projects)) { if ($project.PSObject.Properties['sessions']) { @($project.sessions) } else { $project } })
        $signaturePids = @($allSessions | Where-Object { $_.PSObject.Properties['commandSignature'] -and $_.commandSignature } | ForEach-Object { [int]$_.pid })
        $sessionPids = @($allSessions | ForEach-Object { [int]$_.pid; $owner = Get-SgOptionalValue $_ 'reservationOwner'; if ($owner) { [int]$owner.pid } })
        $processSnapshots = Invoke-SgReconcileProbe "snapshot|$(@($sessionPids | Sort-Object) -join ',')|$(@($signaturePids | Sort-Object) -join ',')" { Get-SgProcessSnapshotMap $sessionPids -CommandLinePids $signaturePids }
        if ($null -eq $processSnapshots) { $processSnapshots = @{} }
        $byIdentity = @{}
        $normalized = New-Object 'System.Collections.Generic.List[object]'
        $reconciledInPlace = @{}
        foreach ($surface in @($registry.projects)) {
            $identity = Get-SgRunnableIdentity $surface
            if (-not $identity) { continue }

            $launchPath = [IO.Path]::GetFullPath($(if ($surface.PSObject.Properties['launchPath'] -and $surface.launchPath) { [string]$surface.launchPath } else { [string]$surface.path })).TrimEnd('\','/')
            $oldPath = [IO.Path]::GetFullPath([string]$surface.path).TrimEnd('\','/')
            $rootPath = if ($surface.PSObject.Properties['rootPath'] -and $surface.rootPath) {
                [IO.Path]::GetFullPath([string]$surface.rootPath).TrimEnd('\','/')
            } elseif (-not $oldPath.Equals($launchPath, [StringComparison]::OrdinalIgnoreCase)) {
                $oldPath
            } else {
                $oldPath
            }
            $surface | Add-Member -NotePropertyName rootPath -NotePropertyValue $rootPath -Force
            $surface | Add-Member -NotePropertyName launchPath -NotePropertyValue $launchPath -Force
            $surface.path = $launchPath

            $live = $false
            $liveSessions = @()
            $legacySurface = -not $surface.PSObject.Properties['sessions']
            # @() around the whole if: Windows PowerShell 5.1 unrolls a one-element array assigned from an if,
            # and its strict mode then refuses .Count on the single object left.
            $surfaceSessions = @(if ($legacySurface) { $surface } else { $surface.sessions })
            foreach ($session in $surfaceSessions) {
                # A surface with a single session already mirrors it, so that copy is reconciled in place
                # (no per-session view on every status call); several targets get one view each.
                $entry = if ($surfaceSessions.Count -eq 1) { $surface } else { Get-SgSessionView $surface $session }
                if ($surfaceSessions.Count -eq 1 -and -not $legacySurface) { $reconciledInPlace[$identity] = $true }
                # Flutter ownership probes are reused only for an unchanged session record.
                $probeKey = if ($entry.kind -eq 'flutter-web') { $entry | ConvertTo-Json -Compress -Depth 10 } else { '' }
                $wasActive = $entry.status -in @('reserved','starting','running')
                $sessionLive = Test-SgProcessIdentity $entry $processSnapshots
                $freshReservation = $false
                if (-not $sessionLive -and $entry.status -in @('reserved','starting')) {
                    $freshReservation = Test-SgReservationFresh $entry -SnapshotByPid $processSnapshots
                }
                if ($sessionLive) {
                    $live = $true; $liveSessions += $session
                    if($entry.kind-eq'flutter-web'){$flutterState=Get-SgFlutterSupervisorState $entry;$nativeRequired=($entry.PSObject.Properties['flutterDeviceId']-and[string]$entry.flutterDeviceId-eq'windows');if($flutterState-and$flutterState.status-eq'running'-and$flutterState.appId-and(-not$nativeRequired-or@(Invoke-SgReconcileProbe "native-running|$([string]$flutterState.appId)|$probeKey" {Get-SgOwnedFlutterNativePids $entry}).Count-gt0)){$entry.status='running';$entry|Add-Member -NotePropertyName flutterStartupState -NotePropertyValue 'running' -Force;$entry|Add-Member -NotePropertyName flutterAppId -NotePropertyValue ([string]$flutterState.appId) -Force;$entry|Add-Member -NotePropertyName flutterDaemonPid -NotePropertyValue ([int]$flutterState.daemonPid) -Force;$entry|Add-Member -NotePropertyName lastError -NotePropertyValue $null -Force}elseif($flutterState-and$flutterState.status-in@('error','stopped')){$entry.status=[string]$flutterState.status;$entry|Add-Member -NotePropertyName flutterStartupState -NotePropertyValue ([string]$flutterState.status) -Force;if($flutterState.lastError){$entry|Add-Member -NotePropertyName lastError -NotePropertyValue (Protect-SgDiagnosticText ([string]$flutterState.lastError)) -Force}}elseif($flutterState-and$flutterState.status-eq'running'-and$nativeRequired){$entry.status='error';$entry|Add-Member -NotePropertyName flutterStartupState -NotePropertyValue 'error' -Force;$entry|Add-Member -NotePropertyName lastError -NotePropertyValue 'Flutter Windows runner is no longer active.' -Force}else{$entry.status='starting';$entry|Add-Member -NotePropertyName flutterStartupState -NotePropertyValue 'starting' -Force}}elseif($entry.kind-in@('astro','vite','browser-extension','tauri')-and[int]$entry.port-gt0){if(Invoke-SgReconcileProbe "http|$([int]$entry.port)" {Test-SgHttpReady ([int]$entry.port)}){$entry.status='running';$entry|Add-Member -NotePropertyName lastError -NotePropertyValue $null -Force}elseif(Test-SgStartupGraceActive $entry){$entry.status='starting';$entry|Add-Member -NotePropertyName lastError -NotePropertyValue $null -Force}else{$entry.status='error';$entry|Add-Member -NotePropertyName lastError -NotePropertyValue $(if($entry.PSObject.Properties['frontendMode']-and[string]$entry.frontendMode-eq'shared'){"The shared frontend of the $([string]$entry.frontendOwner) target on :$([int]$entry.port) is not responding."}else{'Managed process is alive, but its local service port is not responding.'}) -Force}}else{$entry.status = 'running'}
                    # A live launch that is still starting owns its reservation until Start-SgProjectCore commits it.
                    if ($entry.status -ne 'starting') {
                        if ($entry.PSObject.Properties['reservationToken']) { $entry.reservationToken = $null }
                        if ($entry.PSObject.Properties['reservationTimeUtc']) { $entry.reservationTimeUtc = $null }
                        Set-SgNoteProperty $entry 'reservationOwner' $null
                    }
                } elseif (-not $freshReservation) {
                    $flutterResidual=$entry.kind-eq'flutter-web'-and(@(Invoke-SgReconcileProbe "native|$probeKey" {Get-SgOwnedFlutterNativePids $entry}).Count-gt0-or@(Invoke-SgReconcileProbe "listener|$probeKey" {Get-SgOwnedFlutterListenerPids $entry}).Count-gt0-or@(Invoke-SgReconcileProbe "browser|$probeKey" {Get-SgOwnedFlutterBrowserPids $entry}).Count-gt0)
                    if($flutterResidual){$entry.status='error';$entry|Add-Member -NotePropertyName lastError -NotePropertyValue 'Owned Flutter process remains after supervisor exit.' -Force}elseif($entry.status-ne'error'){$entry.status = 'stopped'}
                    if($entry.kind-eq'flutter-web'){$entry|Add-Member -NotePropertyName flutterStartupState -NotePropertyValue ([string]$entry.status) -Force}
                    if(-not$flutterResidual){$entry.pid=0;$entry|Add-Member -NotePropertyName startTimeUtc -NotePropertyValue $null -Force}
                    if ($entry.PSObject.Properties['reservationToken']) { $entry.reservationToken = $null }
                    if ($entry.PSObject.Properties['reservationTimeUtc']) { $entry.reservationTimeUtc = $null }
                    Set-SgNoteProperty $entry 'reservationOwner' $null
                }
                if($entry.kind-eq'flutter-web'){Set-SgFlutterDebugEndpoints $entry $(if($sessionLive-and$entry.status-eq'running'){Get-SgFlutterSupervisorState $entry}else{$null})}
                if ($legacySurface) { continue }
                if ($wasActive -and $entry.status -in @('stopped','error') -and -not ($entry.PSObject.Properties['stoppedAtUtc'] -and $entry.stoppedAtUtc)) { $entry | Add-Member -NotePropertyName stoppedAtUtc -NotePropertyValue ([DateTime]::UtcNow.ToString('o')) -Force }
                foreach ($field in $script:SgLiveStateFields) {
                    $changed = $entry.PSObject.Properties[$field]
                    if (-not $changed) { continue }
                    $stored = $session.PSObject.Properties[$field]
                    if ($stored) { $stored.Value = $changed.Value } else { $session | Add-Member -NotePropertyName $field -NotePropertyValue $changed.Value -Force }
                }
            }
            $entry = $surface

            if ($entry.PSObject.Properties['backend'] -and $entry.backend -and $entry.backend.mode -eq 'local' -and ($entry.backend.status -eq 'error' -or ($entry.backend.status -eq 'ready' -and -not (Test-SgProcessIdentity $entry.backend.process)))) {
                $entry.backend.status = if (@(Get-SgEntrySessions $entry | Where-Object { [string]$_.status -ne 'stopped' }).Count -eq 0) { 'stopped' } else { 'error' }
                foreach ($session in $liveSessions) { $session.status = 'error'; $session | Add-Member -NotePropertyName lastError -NotePropertyValue 'Required backend supervisor is no longer active.' -Force }
                # The sessions changed after the in-place pass: the surface copy is projected again.
                $reconciledInPlace.Remove($identity)
            }
            if (-not $byIdentity.ContainsKey($identity)) {
                $byIdentity[$identity] = [pscustomobject]@{ Entry = $entry; Live = $live }
                [void]$normalized.Add($entry)
                continue
            }

            $kept = $byIdentity[$identity]
            $mergeSource = $entry
            if ($live -and -not $kept.Live) {
                $mergeSource = $kept.Entry
                [void]$normalized.Remove($kept.Entry)
                [void]$normalized.Add($entry)
                $byIdentity[$identity] = [pscustomobject]@{ Entry = $entry; Live = $true }
                $kept = $byIdentity[$identity]
            }
            $winner = $kept.Entry
            $reconciledInPlace.Remove($identity)
            foreach ($property in @('name','kind','port','pid','startTimeUtc','executablePath','commandSignature','jobName','logPath','errorLogPath','lastError','reservationToken','reservationTimeUtc','reservationOwner')) {
                $winnerValue = if ($winner.PSObject.Properties[$property]) { $winner.$property } else { $null }
                $candidateValue = if ($mergeSource.PSObject.Properties[$property]) { $mergeSource.$property } else { $null }
                $winnerMissing = $null -eq $winnerValue -or $winnerValue -eq '' -or (($property -in @('port','pid')) -and [int]$winnerValue -eq 0)
                if ($winnerMissing -and $null -ne $candidateValue -and $candidateValue -ne '') {
                    $winner | Add-Member -NotePropertyName $property -NotePropertyValue $candidateValue -Force
                }
            }
            if ($mergeSource.PSObject.Properties['sessions'] -or $winner.PSObject.Properties['sessions']) {
                foreach ($session in @(Get-SgEntrySessions $mergeSource)) {
                    if (-not (Get-SgEntrySession $winner ([string]$session.target))) { Set-SgEntrySession $winner $session }
                }
            }
        }
        $registry.projects = $normalized.ToArray()
        # A surface reconciled in place already mirrors its single session; pre-target surfaces have none.
        foreach ($item in @($registry.projects)) {
            if (-not $item.PSObject.Properties['sessions'] -or $reconciledInPlace.ContainsKey((Get-SgRunnableIdentity $item))) { continue }
            Update-SgSurfaceProjection $item
        }
}

function Get-SgProjectEnvironmentPath([string]$ProjectPath) {
    return Join-Path (ConvertTo-SgCanonicalPath $ProjectPath) 'ENVIRONMENT.md'
}

function Get-SgProjectEnvironmentBlock([string]$Content) {
    $text = if ($null -eq $Content) { '' } else { [string]$Content }
    $beginCount = [regex]::Matches($text, [regex]::Escape($script:ProjectEnvironmentBegin)).Count
    $endCount = [regex]::Matches($text, [regex]::Escape($script:ProjectEnvironmentEnd)).Count
    if ($beginCount -eq 0 -and $endCount -eq 0) { return [pscustomobject]@{ Exists=$false; Schema=$null; Match=$null } }
    if ($beginCount -ne 1 -or $endCount -ne 1) { throw 'ShipGlows project environment markers are incomplete or duplicated; the file was preserved.' }
    $pattern = '(?ms)^' + [regex]::Escape($script:ProjectEnvironmentBegin) + '\r?\n.*?^' + [regex]::Escape($script:ProjectEnvironmentEnd) + '\r?\n?'
    $blocks = [regex]::Matches($text, $pattern)
    if ($blocks.Count -ne 1) { throw 'ShipGlows project environment markers are incomplete or duplicated; the file was preserved.' }
    $schemaPattern = '(?m)^- Environment schema: `([^`]+)`\r?$'
    $schemas = [regex]::Matches($blocks[0].Value, $schemaPattern)
    if ($schemas.Count -gt 1) { throw 'ShipGlows project environment schema is duplicated; the file was preserved.' }
    $schema = if ($schemas.Count -eq 0) { 'legacy/v0' } else { [string]$schemas[0].Groups[1].Value }
    if ($schema -notin @('legacy/v0','shipglows-project-environment/v1',$script:ProjectEnvironmentSchema)) { throw "Unsupported ShipGlows project environment schema '$schema'; the file was preserved." }
    return [pscustomobject]@{ Exists=$true; Schema=$schema; Match=$blocks[0] }
}

function Remove-SgLegacyProjectServerState([string]$ProjectPath) {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    $legacyPath = Join-Path (Join-Path $root '.shipglows') 'server.env'
    $legacyFileIsUserOwned = $false
    if (Test-Path -LiteralPath $legacyPath -PathType Leaf) {
        $legacyContent = [IO.File]::ReadAllText($legacyPath)
        if ($legacyContent -match '(?m)^# ShipGlows CLI managed\. Do not edit\.\r?$' -and
            $legacyContent -match '(?m)^SHIPGLOWS_SERVER_MANAGER=shipglows-devserver\r?$') {
            Remove-Item -LiteralPath $legacyPath -Force
            $legacyDirectory = Split-Path -Parent $legacyPath
            if ((Test-Path -LiteralPath $legacyDirectory -PathType Container) -and
                @(Get-ChildItem -LiteralPath $legacyDirectory -Force).Count -eq 0) {
                Remove-Item -LiteralPath $legacyDirectory -Force
            }
        } else {
            $legacyFileIsUserOwned = $true
        }
    }

    if ($legacyFileIsUserOwned) { return }

    $git = Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $git) { return }
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $gitPath = (& $git.Source -C $root rev-parse --git-path info/exclude 2>$null | Select-Object -First 1)
        $repositoryRoot = (& $git.Source -C $root rev-parse --show-toplevel 2>$null | Select-Object -First 1)
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ([string]::IsNullOrWhiteSpace($gitPath) -or [string]::IsNullOrWhiteSpace($repositoryRoot)) { return }
    $excludePath = [string]$gitPath
    if (-not [IO.Path]::IsPathRooted($excludePath)) { $excludePath = Join-Path $root $excludePath }
    if (-not (Test-Path -LiteralPath $excludePath -PathType Leaf)) { return }
    $canonicalRoot = [IO.Path]::GetFullPath($root).TrimEnd('\','/')
    $canonicalRepository = [IO.Path]::GetFullPath([string]$repositoryRoot).TrimEnd('\','/')
    $prefix = if ($canonicalRoot.Length -gt $canonicalRepository.Length) { $canonicalRoot.Substring($canonicalRepository.Length).Trim('\','/').Replace('\','/') + '/' } else { '' }
    $legacyEntry = '/' + $prefix + '.shipglows/server.env'
    $lines = @(Get-Content -LiteralPath $excludePath)
    $next = New-Object System.Collections.Generic.List[string]
    for ($index = 0; $index -lt $lines.Count; $index++) {
        if ($lines[$index] -eq $legacyEntry) {
            if ($next.Count -gt 0 -and $next[$next.Count - 1] -eq '# ShipGlows local runtime') { $next.RemoveAt($next.Count - 1) }
            continue
        }
        $next.Add([string]$lines[$index])
    }
    if (($next -join "`n") -cne ($lines -join "`n")) {
        [IO.File]::WriteAllLines($excludePath, @($next), [Text.UTF8Encoding]::new($false))
    }
}

function Write-SgProjectEnvironment([string]$ProjectPath, [int]$Port = 0, [string]$Kind = '', [switch]$ReplaceDurablePort) {
    if ($Port -ne 0 -and ($Port -lt 1024 -or $Port -gt 65535)) { throw 'ShipGlows project port must be 0 or between 1024 and 65535.' }
    $path = Get-SgProjectEnvironmentPath $ProjectPath
    $existing = if (Test-Path -LiteralPath $path -PathType Leaf) { [IO.File]::ReadAllText($path) } else { '' }
    $managed = Get-SgProjectEnvironmentBlock $existing
    $effectivePort = $Port
    if (-not $ReplaceDurablePort -and $effectivePort -eq 0 -and $managed.Exists -and $managed.Match.Value -match '(?m)^- Assigned port: `(\d+)`\r?$') {
        $durablePort = [int]$Matches[1]
        if ($durablePort -lt 1024 -or $durablePort -gt 65535) { throw "Invalid assigned port in $path." }
        $effectivePort = $durablePort
    }
    $portValue = if ($Kind -eq 'obsidian-plugin') { 'not applicable (Obsidian plugin)' } elseif ($effectivePort -gt 0) { [string]$effectivePort } else { 'pending first ShipGlows start' }
    if ([string]::IsNullOrWhiteSpace($Kind)) { try { $Kind = Get-SgProjectKind $ProjectPath } catch { $Kind = 'unknown' } }
    $urlValue = if ($Kind -eq 'browser-extension') { 'not applicable (browser extension)' } elseif ($Kind -eq 'obsidian-plugin') { 'not applicable (Obsidian plugin)' } elseif ($effectivePort -gt 0) { "http://127.0.0.1:$effectivePort" } else { 'pending first ShipGlows start' }
    $extensionGuidance = if ($Kind -eq 'browser-extension') {
        $unpackedDirectory = (Get-SgBrowserExtensionUnpackedDirectory $ProjectPath).Replace('\','/')
(@"
- Browser target: ``Chrome``
- Unpacked Chrome directory: ``$unpackedDirectory``
- Extension workflow: ``s start -ProjectPath .`` -> ``s open -ProjectPath .`` -> Chrome Developer mode -> Load unpacked -> ``$($unpackedDirectory.Replace('/','\'))`` -> ``s stop -ProjectPath .``
- Chrome profile boundary: ShipGlows opens the extension manager and generated directory but never installs the extension automatically in a personal profile.
"@).TrimEnd() + "`n"
    } else { '' }
    $obsidianGuidance = if ($Kind -eq 'obsidian-plugin') {
(@"
- Obsidian vault: declare one absolute path with ``SHIPGLOWS_OBSIDIAN_VAULT`` in ``.shipglows.env``.
- Artifact sync: ``SHIPGLOWS_OBSIDIAN_SYNC_MODE=copy``; ShipGlows never creates links or selects a personal vault.
- Plugin workflow: ``s start -ProjectPath .`` -> ``s open -ProjectPath .`` or ``s obsidian-lab -ProjectPath .``.
- Load validation: watcher/build and exact artifact copy are reported separately from Obsidian's actual plugin load state.
"@).TrimEnd() + "`n"
    } else { '' }
    $serverGuidance = if ($Kind -eq 'node-server') {
        $readinessPath = try { Get-SgNodeServerReadinessPath $ProjectPath } catch { '' }
        $scriptName = try { [string](Read-SgNodeRecipe $ProjectPath).server.script } catch { '' }
        $lines = @()
        if ($scriptName) { $lines += "- Server script: ``$scriptName`` (package.json), with ``PORT`` set to the assigned port" }
        if ($readinessPath) { $lines += "- Readiness check: ``GET $readinessPath`` must answer 2xx" }
        if ($lines.Count -gt 0) { ($lines -join "`n") + "`n" } else { '' }
    } else { '' }
    $block = @'
<!-- >>> ShipGlows development environment >>> -->
## ShipGlows development environment

- Environment schema: `{2}`
- Server manager: `shipglows-devserver`
- Project kind: `{3}`
- Assigned port: `{0}`
- Canonical local URL: `{1}`
{4}{5}- Live status authority: Windows ShipGlows DevServer registry

Use the assigned URL for ordinary web projects. Browser extensions use their generated unpacked directory and browser extension manager instead of a normal page URL. Do not substitute framework defaults such as Astro/Vite `4321` or a port from another project. Read the ShipGlows registry for `running` or `stopped`; this durable document is not rewritten on start or stop.
<!-- <<< ShipGlows development environment <<< -->
'@ -f $portValue,$urlValue,$script:ProjectEnvironmentSchema,$Kind,$extensionGuidance,($obsidianGuidance + $serverGuidance)
    $remainderText = if ($managed.Exists) { $existing.Remove($managed.Match.Index, $managed.Match.Length) } else { $existing }
    $remainder = $remainderText.Trim([char[]]"`r`n")
    $next = if ($remainder) { "$remainder`n`n$($block.Trim())`n" } else { "$($block.Trim())`n" }
    if ($next.Replace("`r`n","`n") -cne $existing.Replace("`r`n","`n")) {
        [IO.File]::WriteAllText($path, $next, [Text.UTF8Encoding]::new($false))
    }
    Remove-SgLegacyProjectServerState $ProjectPath
    return $path
}

function Get-SgProjectEnvironment([string]$ProjectPath) {
    $path = Get-SgProjectEnvironmentPath $ProjectPath
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $content = [IO.File]::ReadAllText($path)
    $managed = Get-SgProjectEnvironmentBlock $content
    if (-not $managed.Exists -or $managed.Match.Value -notmatch '(?m)^- Server manager: `shipglows-devserver`\r?$') { return $null }
    $port = 0
    if ($managed.Match.Value -match '(?m)^- Assigned port: `(\d+)`\r?$') { $port = [int]$Matches[1] }
    if ($port -ne 0 -and ($port -lt 1024 -or $port -gt 65535)) { throw "Invalid assigned port in $path." }
    $kind = if ($managed.Match.Value -match '(?m)^- Project kind: `([^`]+)`\r?$') { [string]$Matches[1] } else { '' }
    $url = if ($kind -notin @('browser-extension','obsidian-plugin') -and $port -gt 0) { "http://127.0.0.1:$port" } else { '' }
    [pscustomobject]@{ Path=$path; Port=$port; Url=$url; Kind=$kind; Manager='shipglows-devserver'; Schema=$managed.Schema }
}

function Register-SgProject([object]$Config, [string]$ProjectPath, [switch]$SkipReconcile) {
    $root = ConvertTo-SgCanonicalPath $ProjectPath
    if (-not (Test-SgProjectPath $root $Config.Workspace)) { throw "Project must be inside the ShipGlows workspace: $($Config.Workspace)" }
    # A batch caller reconciles once: each pass enumerates the machine's processes (5 to 8 s measured).
    if (-not $SkipReconcile) { [void](Reconcile-SgRegistry $Config) }
    $descriptors = @(Get-SgProjectDescriptors $root)
    $registry = Invoke-SgRegistryMutation $Config {
        param($data)
        foreach ($descriptor in $descriptors) {
            $launchPath = [IO.Path]::GetFullPath([string]$descriptor.LaunchPath).TrimEnd('\','/')
            $durableEnvironment = Get-SgProjectEnvironment $launchPath
            $durablePort = if ($durableEnvironment -and $durableEnvironment.Port -gt 0) { [int]$durableEnvironment.Port } else { 0 }
            $existing = @($data.projects | Where-Object { (Get-SgRunnableIdentity $_) -eq $launchPath.ToLowerInvariant() })
            $portInUse = $durablePort -gt 0 -and @($data.projects | Where-Object { (Get-SgRunnableIdentity $_) -ne $launchPath.ToLowerInvariant() -and [int]$_.port -eq $durablePort }).Count -gt 0
            $initialPort = if ($portInUse) { 0 } else { $durablePort }
            $name = Get-SgCanonicalSurfaceName $root $launchPath
            if ($existing.Count -eq 0) {
                $newEntry = [pscustomobject]@{
                    name = $name; path = $launchPath; rootPath = $root; launchPath = $launchPath; kind = $descriptor.Kind
                    port = $initialPort; status = 'stopped'; pid = 0; startTimeUtc = $null; executablePath = $null
                    commandSignature = $null; logPath = $null; errorLogPath = $null; lastError = $null
                    reservationToken = $null; reservationTimeUtc = $null; reservationOwner = $null
                }
                if ($descriptor.Kind -eq 'obsidian-plugin') {
                    $plugin = Get-SgObsidianPluginDescriptor $launchPath
                    $newEntry | Add-Member -NotePropertyName surfaceState -NotePropertyValue ([string]$plugin.SurfaceState) -Force
                    $newEntry | Add-Member -NotePropertyName pluginId -NotePropertyValue ([string]$plugin.PluginId) -Force
                }
                $data.projects += $newEntry
            } else {
                $existing[0] | Add-Member -NotePropertyName rootPath -NotePropertyValue $root -Force
                $existing[0] | Add-Member -NotePropertyName launchPath -NotePropertyValue $launchPath -Force
                $existing[0] | Add-Member -NotePropertyName name -NotePropertyValue $name -Force
                $existing[0].path = $launchPath
                $existing[0].kind = $descriptor.Kind
                if ($descriptor.Kind -eq 'obsidian-plugin') {
                    $plugin = Get-SgObsidianPluginDescriptor $launchPath
                    $existing[0] | Add-Member -NotePropertyName surfaceState -NotePropertyValue ([string]$plugin.SurfaceState) -Force
                    $existing[0] | Add-Member -NotePropertyName pluginId -NotePropertyValue ([string]$plugin.PluginId) -Force
                }
                if ([int]$existing[0].port -le 0 -and $initialPort -gt 0) { $existing[0].port = $initialPort }
            }
        }
    }
    Clear-SgProjectCatalogCache $Config
    $launchPaths = @($descriptors | ForEach-Object { [IO.Path]::GetFullPath([string]$_.LaunchPath).TrimEnd('\','/') })
    $registered = @($registry.projects | Where-Object { $_.path -in $launchPaths })
    foreach ($entry in $registered) {
        $durable = Get-SgProjectEnvironment $entry.path
        $durableCollision = [int]$entry.port -le 0 -and $durable -and $durable.Port -gt 0 -and @($registry.projects | Where-Object { $_.path -ne $entry.path -and [int]$_.port -eq [int]$durable.Port }).Count -gt 0
        [void](Write-SgProjectEnvironment $entry.path ([int]$entry.port) ([string]$entry.kind) -ReplaceDurablePort:$durableCollision)
    }
    return $registered
}

function Sync-SgRegisteredProjectEnvironments([object]$Config) {
    $roots = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $paths = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    [void](Reconcile-SgRegistry $Config)
    foreach ($entry in @((Read-SgRegistry $Config).projects)) {
        $candidate = if ($entry.PSObject.Properties['rootPath'] -and $entry.rootPath) { [string]$entry.rootPath } else { [string]$entry.path }
        if ([string]::IsNullOrWhiteSpace($candidate) -or -not (Test-Path -LiteralPath $candidate -PathType Container)) { continue }
        $root = [IO.Path]::GetFullPath($candidate).TrimEnd('\','/')
        if (-not $roots.Add($root)) { continue }
        try {
            foreach ($registered in @(Register-SgProject $Config $root -SkipReconcile)) { [void]$paths.Add([IO.Path]::GetFullPath([string]$registered.path)) }
        } catch {
            if ($_.Exception.Message -notlike 'No supported Windows launch target was detected at or below:*') { throw }
            Write-SgWarn "Skipping stale registered project root with no supported launch target: $root"
        }
    }
    return @($paths)
}

function Invoke-SgFlutterAndroidTool([string]$File, [string[]]$Arguments, [int]$TimeoutSeconds = 30) {
    $modulePath=Join-Path $PSScriptRoot 'ShipGlows.MobileToolchain.psm1'
    if (-not (Test-Path -LiteralPath $modulePath -PathType Leaf)) { throw 'ShipGlows mobile toolchain transport is unavailable.' }
    Import-Module $modulePath -Force -DisableNameChecking
    return ShipGlows.MobileToolchain\Invoke-SgBoundedProcess -File $File -Arguments $Arguments -TimeoutSeconds $TimeoutSeconds
}

function Get-SgFlutterAndroidDevices([string]$FlutterPath, [scriptblock]$Runner = $null) {
    if (-not $Runner) { $Runner = { param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 30 } }
    $result=& $Runner $FlutterPath @('devices','--machine')
    if (-not $result) { throw 'Flutter could not enumerate Android devices: flutter devices --machine returned no result.' }
    if ($result.PSObject.Properties['TimedOut'] -and $result.TimedOut) { throw 'Flutter could not enumerate Android devices: flutter devices --machine timed out.' }
    if ([int]$result.ExitCode -ne 0) {
        $detail=([string]$result.Output).Trim()
        if ($detail.Length -gt 300) { $detail=$detail.Substring($detail.Length-300) }
        throw "Flutter could not enumerate Android devices: flutter devices --machine exited with code $([int]$result.ExitCode). $detail".TrimEnd()
    }
    try { $devices=@(([string]$result.Output | ConvertFrom-Json -ErrorAction Stop)) } catch { throw 'Flutter returned invalid device inventory JSON.' }
    return @($devices | Where-Object { $_.targetPlatform -match '^android-' -and [string]$_.id -match '^[A-Za-z0-9._:-]{1,128}$' })
}

# Serials in the usable `device` state, from `adb devices` output.
function ConvertFrom-SgAdbDeviceList([string]$Output) {
    return @($Output -split "`r?`n" | ForEach-Object { if ($_ -match '^([A-Za-z0-9._:-]{1,128})\s+device$') { $Matches[1] } })
}

# Devices to choose from for a Flutter Android launch. adb answers in a fraction of a second where
# `flutter devices` takes seconds and can pass its bound on a loaded machine, and its serials are the
# ids `flutter run -d` takes: Flutter's own discovery reads this list and drops the same unauthorized
# and offline entries. `flutter devices` remains the answer when adb is missing or does not reply.
function Get-SgFlutterAndroidTargets([string]$FlutterPath, [scriptblock]$Runner) {
    $adb=try { Get-SgAdbPath } catch { '' }
    $list=if ($adb) { & $Runner $adb @('devices') } else { $null }
    if ($list -and [int]$list.ExitCode -eq 0 -and [string]$list.Output -match '(?m)^List of devices attached') {
        return @(ConvertFrom-SgAdbDeviceList ([string]$list.Output) | ForEach-Object { [pscustomobject]@{ id=$_; name=$_; emulator=($_ -match '^emulator-') } })
    }
    return @(Get-SgFlutterAndroidDevices $FlutterPath $Runner)
}

# Before an Android build: Flutter must hand Gradle a JDK the project's Gradle can run. With
# AutoRepair the ShipGlows JDK (or a compatible JAVA_HOME) is pinned through `flutter config
# --jdk-dir`; otherwise the launch stops with the exact command. Projects without a Gradle wrapper
# are not judged. Returns the verdict for status reporting.
function Assert-SgFlutterAndroidJdk([string]$LaunchPath,[string]$FlutterPath,[bool]$AutoRepair=$true,[scriptblock]$Runner=$null) {
    $modulePath=Join-Path $PSScriptRoot 'ShipGlows.MobileToolchain.psm1'
    if (-not (Test-Path -LiteralPath $modulePath -PathType Leaf)) { throw 'ShipGlows mobile toolchain transport is unavailable.' }
    if (-not (Get-Module ShipGlows.MobileToolchain)) { Import-Module $modulePath -DisableNameChecking }
    $verdict=ShipGlows.MobileToolchain\Get-SgFlutterAndroidJdkVerdict $LaunchPath
    if($verdict.Compatible){return $verdict}
    $remedy=if($verdict.Candidate){"flutter config --jdk-dir `"$($verdict.Candidate)`""}else{"install a JDK within $($verdict.Range) (the ShipGlows installer provides JDK 17 and pins it) and run flutter config --jdk-dir <that JDK>"}
    if(-not$verdict.Candidate-or-not$AutoRepair){throw "$($verdict.Problem) Fix: $remedy. Gradle refuses the build otherwise (`"Java $($verdict.Effective.Major) incompatible with Gradle $($verdict.Gradle)`")."}
    if(-not$Runner){$Runner={param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 90}}
    Write-SgWarn "$($verdict.Problem) Pinning Flutter to $($verdict.Candidate) (auto-repair): $remedy"
    $result=& $Runner $FlutterPath @('config','--jdk-dir',$verdict.Candidate)
    if(-not$result-or($result.PSObject.Properties['TimedOut']-and$result.TimedOut)-or[int]$result.ExitCode-ne0){throw "Flutter JDK pinning failed; run it yourself: $remedy"}
    $verdict.Compatible=$true;$verdict.Problem=''
    $verdict
}

# A Flutter project created without the android platform has no Android application to build: refuse before
# any toolchain check, emulator or supervisor starts, instead of timing out waiting for app.started.
function Assert-SgFlutterAndroidProject([string]$LaunchPath) {
    if (-not (Test-Path -LiteralPath (Join-Path $LaunchPath 'android') -PathType Container)) {
        throw "This Flutter project has no android folder, so there is no Android application to run. Create it with: flutter create --platforms=android . (from $LaunchPath)"
    }
}

# Before an Android build: the installed Android SDK must already hold the platform (compileSdk)
# and NDK the project's Gradle build asks for, or Gradle downloads them inside the build and the
# startup looks stalled. Nothing is installed automatically: SDK packages need license consent.
function Assert-SgFlutterAndroidSdk([string]$LaunchPath,[string]$FlutterPath) {
    $modulePath=Join-Path $PSScriptRoot 'ShipGlows.MobileToolchain.psm1'
    if (-not (Test-Path -LiteralPath $modulePath -PathType Leaf)) { throw 'ShipGlows mobile toolchain transport is unavailable.' }
    if (-not (Get-Module ShipGlows.MobileToolchain)) { Import-Module $modulePath -DisableNameChecking }
    $verdict=ShipGlows.MobileToolchain\Get-SgFlutterAndroidSdkVerdict $LaunchPath (ShipGlows.MobileToolchain\Get-SgFlutterSdkRoot $FlutterPath $LaunchPath)
    if(-not$verdict.Ready){throw $verdict.Problem}
    $verdict
}

function Resolve-SgFlutterAndroidDevice([string]$FlutterPath, [string]$RequestedDeviceId = '', [string]$AvdName = 'ShipGlows_API_36', [scriptblock]$Runner = $null, [scriptblock]$Waiter = $null, [int]$TimeoutSeconds = 180) {
    if ($RequestedDeviceId -and $RequestedDeviceId -notmatch '^[A-Za-z0-9._:-]{1,128}$') { throw 'Invalid requested Flutter Android device identifier.' }
    if ($AvdName -notmatch '^[A-Za-z0-9._-]{1,64}$') { throw 'Invalid Android emulator name.' }
    if (-not $Runner) { $Runner = { param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 30 } }
    if (-not $Waiter) { $Waiter = { param($Milliseconds) Start-Sleep -Milliseconds $Milliseconds } }
    $devices=@(Get-SgFlutterAndroidTargets $FlutterPath $Runner)
    if ($RequestedDeviceId) {
        $requested=@($devices | Where-Object { [string]$_.id -ceq $RequestedDeviceId }) | Select-Object -First 1
        if (-not $requested) { throw "Requested Android device is not connected: $RequestedDeviceId" }
        return [string]$requested.id
    }
    if ($devices.Count -gt 0) {
        $preferred=@($devices | Where-Object { $_.emulator -eq $true } | Sort-Object name,id | Select-Object -First 1)
        if ($preferred.Count -eq 0) { $preferred=@($devices | Sort-Object name,id | Select-Object -First 1) }
        return [string]$preferred[0].id
    }
    $launch=& $Runner $FlutterPath @('emulators','--launch',$AvdName)
    if (-not $launch -or [int]$launch.ExitCode -ne 0) { throw "Android emulator could not start: $AvdName" }
    $deadline=[datetime]::UtcNow.AddSeconds([Math]::Max(1,$TimeoutSeconds))
    $lastFailure=''
    do {
        & $Waiter 1000
        # The wait keeps Flutter's view of readiness. A boot loads the machine, so one failed inventory does not end it.
        try { $devices=@(Get-SgFlutterAndroidDevices $FlutterPath $Runner) } catch { $devices=@(); $lastFailure=" Last inventory failure: $($_.Exception.Message)" }
        if ($devices.Count -gt 0) { $first=@($devices | Sort-Object name,id)[0]; return [string]$first.id }
    } while ([datetime]::UtcNow -lt $deadline)
    throw "Android emulator did not become ready within $TimeoutSeconds seconds: $AvdName.$lastFailure"
}

# 'stopped' or 'error' when a Flutter session's own state says its application ended, even if the
# supervisor process is still alive; '' while it is starting, building or running.
function Get-SgFlutterEndedStatus([object]$View) {
    $state = Get-SgFlutterSupervisorState $View
    $status = if ($state -and $state.PSObject.Properties['status']) { [string]$state.status } elseif ($View.PSObject.Properties['status']) { [string]$View.status } else { '' }
    if ($status -in @('stopped','error')) { return $status }
    ''
}

# applicationId of the project's Android app module, read from android\app\build.gradle(.kts); '' when unknown.
function Get-SgFlutterAndroidApplicationId([string]$LaunchPath) {
    $script=@((Join-Path $LaunchPath 'android\app\build.gradle.kts'),(Join-Path $LaunchPath 'android\app\build.gradle'))|Where-Object{Test-Path -LiteralPath $_ -PathType Leaf}|Select-Object -First 1
    if(-not$script){return ''}
    try{$text=[regex]::Replace((Get-Content -LiteralPath $script -Raw -ErrorAction Stop),'(?m)//.*$','');if($text-match'(?m)^\s*applicationId\s*=?\s*"([A-Za-z0-9_.]+)"'){return [string]$Matches[1]}}catch{}
    ''
}

# A raw adb session can leave settings global policy_control=immersive.navigation=*, which hides
# the system navigation bar on a physical phone until the next swipe. Emulators are left alone.
# Other clauses (immersive.status, immersive.full) stay. Never throws; a missing phone does not
# block start or stop.
function Restore-SgPhysicalAndroidNavigationBar([string]$Serial,[scriptblock]$Runner=$null) {
    if($Serial-notmatch'^[A-Za-z0-9._:-]{1,128}$'-or$Serial-match'^emulator-'-or$Serial-in@('windows','chrome','web-server','android')){return}
    try {
        $adb=Get-SgAdbPath
        if(-not$Runner){$Runner={param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 15}}
        $current=& $Runner $adb @('-s',$Serial,'shell','settings','get','global','policy_control')
        if(-not$current-or[int]$current.ExitCode-ne0){return}
        $raw=([string]$current.Output).Trim()
        if(-not$raw-or$raw-eq'null'){return}
        $clauses=@($raw-split':'|ForEach-Object{$_.Trim()}|Where-Object{$_})
        $kept=@($clauses|Where-Object{$_-notmatch'^immersive\.navigation='})
        if($kept.Count-eq$clauses.Count){return}
        if($kept.Count-eq0){[void](& $Runner $adb @('-s',$Serial,'shell','settings','delete','global','policy_control'))}
        else{[void](& $Runner $adb @('-s',$Serial,'shell','settings','put','global','policy_control',($kept-join':')))}
        Write-SgInfo "android ${Serial}: navigation bar restored (immersive.navigation removed)."
    } catch { Write-SgWarn "android ${Serial}: navigation bar restore skipped: $($_.Exception.Message)" }
}

# After a stop, the Android app of a Flutter session must be gone from the device before the next
# build installs and launches it, or the new session sees "Application finished" mid-build. Forces
# the stop by applicationId and waits for pidof to come back empty. $true when the app is proven
# gone or cannot be observed (no serial, no applicationId, no adb, device absent); $false only when
# the app is still running after TimeoutSeconds.
function Wait-SgFlutterAndroidAppStopped([object]$View,[string]$LaunchPath,[int]$TimeoutSeconds=15,[scriptblock]$Runner=$null,[scriptblock]$Waiter=$null) {
    $serial=[string](Get-SgOptionalValue $View 'flutterDeviceId')
    if(-not$serial-or$serial-in@('windows','chrome','web-server','android')){return $true}
    if(-not$Runner){$Runner={param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 15}}
    Restore-SgPhysicalAndroidNavigationBar $serial $Runner
    $appId=Get-SgFlutterAndroidApplicationId $LaunchPath
    if(-not$appId){return $true}
    $adb=try{Get-SgAdbPath}catch{''}
    if(-not$adb){return $true}
    if(-not$Waiter){$Waiter={param($Milliseconds) Start-Sleep -Milliseconds $Milliseconds}}
    $probe={$result=& $Runner $adb @('-s',$serial,'shell','pidof',$appId);if(-not$result-or[int]$result.ExitCode-ne0){return 'absent'};if(([string]$result.Output).Trim()-match'^\d+'){'running'}else{'gone'}}
    if((& $probe)-ne'running'){return $true}
    [void](& $Runner $adb @('-s',$serial,'shell','am','force-stop',$appId))
    $deadline=[datetime]::UtcNow.AddSeconds([Math]::Max(1,$TimeoutSeconds))
    do{& $Waiter 500;if((& $probe)-ne'running'){return $true}}while([datetime]::UtcNow-lt$deadline)
    $false
}

function Get-SgAdbPath {
    $adb = Get-SgCommandPath @('adb.exe')
    if (-not $adb) {
        foreach ($sdk in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }) {
            $candidate = Join-Path $sdk 'platform-tools\adb.exe'
            if (Test-Path -LiteralPath $candidate -PathType Leaf) { $adb = $candidate; break }
        }
    }
    if (-not $adb) { throw 'adb is unavailable; install the Android platform tools through the ShipGlows installer.' }
    return $adb
}

# The name Tauri matches for a device: the AVD name for an emulator, the Bluetooth name
# (dumpsys bluetooth_manager) for a physical phone. Empty when it cannot be read.
function Get-SgAndroidDeviceName([scriptblock]$Runner, [string]$Adb, [string]$Serial) {
    if ($Serial -match '^emulator-') {
        $avd = & $Runner $Adb @('-s',$Serial,'emu','avd','name')
        if ($avd -and [int]$avd.ExitCode -eq 0) {
            return [string](@(([string]$avd.Output) -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -ne 'OK' }) | Select-Object -First 1)
        }
        return ''
    }
    $bluetooth = & $Runner $Adb @('-s',$Serial,'shell','dumpsys','bluetooth_manager')
    if ($bluetooth -and [int]$bluetooth.ExitCode -eq 0 -and ([string]$bluetooth.Output) -match '(?m)^\s*name:\s*(.+?)\s*$') { return $Matches[1] }
    return ''
}

# Tauri (cargo-mobile2) waits for init.svc.bootanim=stopped before installing on an emulator, with
# no deadline. An AVD resumed from a quick-boot snapshot never ran the boot animation, so that
# property stays empty: the APK builds and is never installed. Refuse that state up front.
function Assert-SgTauriEmulatorBootReady([scriptblock]$Runner, [string]$Adb, [string]$Serial) {
    if ($Serial -notmatch '^emulator-') { return }
    $read = {
        param([string]$Property)
        $result = & $Runner $Adb @('-s',$Serial,'shell','getprop',$Property)
        if ($result -and [int]$result.ExitCode -eq 0) { return ([string]$result.Output).Trim() }
        return $null
    }
    $booted = & $read 'sys.boot_completed'
    $bootAnimation = & $read 'init.svc.bootanim'
    if ($booted -eq '1' -and $null -ne $bootAnimation -and $bootAnimation -ne 'stopped') {
        throw "$Serial resumed from a quick-boot snapshot: Tauri would build the app and wait forever before installing it (init.svc.bootanim is '$bootAnimation', not 'stopped'). Cold-boot the emulator (Android Studio > Device Manager > Cold Boot Now, or emulator -avd <name> -no-snapshot-load), then retry."
    }
}

# Tauri selects its Android target by device name, so the adb serial is resolved to that
# name. With several devices the serial must be given: a wireless phone reconnects on its
# own and would otherwise be picked over the emulator. Emulators are never launched here.
function Resolve-SgTauriAndroidDevice([string]$RequestedSerial = '', [scriptblock]$Runner = $null) {
    if ($RequestedSerial -and $RequestedSerial -notmatch '^[A-Za-z0-9._:-]{1,128}$') { throw 'Invalid requested Tauri Android device serial.' }
    if (-not $Runner) { $Runner = { param($File,$Arguments) Invoke-SgFlutterAndroidTool $File $Arguments 30 } }
    $adb = Get-SgAdbPath
    $list = & $Runner $adb @('devices')
    if (-not $list -or [int]$list.ExitCode -ne 0) { throw 'adb could not enumerate Android devices.' }
    $serials = @(ConvertFrom-SgAdbDeviceList ([string]$list.Output))
    if ($RequestedSerial) {
        if ($serials -cnotcontains $RequestedSerial) { throw "Requested Android device is not connected or not authorized: $RequestedSerial" }
        $serial = $RequestedSerial
    } else {
        if ($serials.Count -gt 1) { throw "Several Android devices are connected ($((@($serials | Sort-Object)) -join ', ')); choose one with -TauriDeviceId <serial>." }
        $serial = @($serials) | Select-Object -First 1
        if (-not $serial) { throw 'No authorized Android device is connected. Enable USB debugging, accept the prompt on the phone, then retry.' }
    }
    Assert-SgTauriEmulatorBootReady $Runner $adb $serial
    # With a single device Tauri picks it without a name; otherwise the name must be readable
    # and unique, or Tauri could build for another device than the one adb reverse targets.
    $name = ''
    if ($serials.Count -gt 1) {
        $name = Get-SgAndroidDeviceName $Runner $adb $serial
        if (-not $name) { throw "Several Android devices are connected and the name Tauri needs for $serial could not be read; disconnect the others and retry." }
        foreach ($other in @($serials | Where-Object { $_ -cne $serial })) {
            if ((Get-SgAndroidDeviceName $Runner $adb $other) -eq $name) { throw "Android devices $serial and $other share the name '$name'; disconnect one and retry." }
        }
    }
    return [pscustomobject]@{ Serial=$serial; Name=$name; Adb=$adb }
}

# Phone-side lastUpdateTime of the app package; it changes when the dev build is installed.
function Get-SgAndroidPackageInstallStamp([string]$Adb, [string]$Serial, [string]$AppId) {
    try {
        $result = Invoke-SgFlutterAndroidTool $Adb @('-s',$Serial,'shell','dumpsys','package',$AppId) 15
        if ($result -and [int]$result.ExitCode -eq 0 -and ([string]$result.Output) -match '(?m)^\s*lastUpdateTime=(.+?)\s*$') { return $Matches[1] }
    } catch { }
    return ''
}

# adb reverse makes PC loopback ports reachable from the device; replugging the cable drops it.
# Each port is linked and confirmed, or the command fails; it never reports a silent success.
function Restore-SgAndroidReverse([string]$Serial, [int[]]$Ports, [string]$RestartCommand) {
    if (@($Ports).Count -eq 0) { return }
    if (-not $Serial) { throw "android: no device is recorded for this session; run $RestartCommand." }
    $adb = Get-SgAdbPath
    $state = Invoke-SgFlutterAndroidTool $adb @('-s',$Serial,'get-state') 15
    if (-not $state -or [int]$state.ExitCode -ne 0 -or ([string]$state.Output).Trim() -ne 'device') {
        throw "android ${Serial}: device absent; plug it back in, accept USB debugging, then run s open again."
    }
    $linked = {
        param([int]$Port)
        $list = Invoke-SgFlutterAndroidTool $adb @('-s',$Serial,'reverse','--list') 15
        [bool]($list -and [int]$list.ExitCode -eq 0 -and ([string]$list.Output) -match "(?m)\btcp:$Port\s+tcp:$Port\s*$")
    }
    foreach ($port in @($Ports)) {
        if (& $linked $port) { Write-SgInfo "android ${Serial}: reverse :$port already active."; continue }
        $reverse = Invoke-SgFlutterAndroidTool $adb @('-s',$Serial,'reverse',"tcp:$port","tcp:$port") 15
        if (-not $reverse -or [int]$reverse.ExitCode -ne 0 -or -not (& $linked $port)) {
            throw "android ${Serial}: adb reverse tcp:$port could not be restored; replug the device, then run s open again."
        }
        Write-SgInfo "android ${Serial}: reverse :$port linked to the PC."
    }
}

# s open: replugging the cable drops adb reverse and the app can no longer load frontend chunks.
function Restore-SgTauriAndroidLink([object]$Entry) {
    $path = [string](Get-SgOptionalValue $Entry 'path')
    Restore-SgAndroidReverse ([string](Get-SgOptionalValue $Entry 'tauriDeviceId')) @([int]$Entry.port) "s restart -ProjectPath `"$path`" -TauriDevice android"
}

# On a device, localhost is the device itself: every loopback port the Flutter app is configured to
# call (public defines such as API_BASE_URL, and the declared backend readiness URL) is reversed to the PC.
function Get-SgFlutterAndroidReversePorts([string]$ProjectPath, [object]$FlutterConfiguration, [int]$BackendPort = 0) {
    $urls = @()
    if ($FlutterConfiguration -and $FlutterConfiguration.Defines) { $urls += @($FlutterConfiguration.Defines.Values | ForEach-Object { [string]$_ }) }
    try {
        $backendPath = Join-Path $ProjectPath '.shipglows.backend.json'
        if (Test-Path -LiteralPath $backendPath -PathType Leaf) { $urls += [string]((Get-Content -LiteralPath $backendPath -Raw | ConvertFrom-Json).readiness.url) }
    } catch { }
    $ports = @(foreach ($url in $urls) {
        $uri = $null
        if ($url -and [uri]::TryCreate($url,[UriKind]::Absolute,[ref]$uri) -and $uri.Scheme -in @('http','https') -and $uri.IsLoopback -and -not $uri.IsDefaultPort) { [int]$uri.Port }
    })
    if ($BackendPort -gt 0) { $ports += $BackendPort }
    return @($ports | Sort-Object -Unique)
}

# Ports reversed for a Flutter Android session; sessions recorded before the field existed fall back to the backend.
function Get-SgFlutterSessionReversePorts([object]$View) {
    $recorded = Get-SgOptionalValue $View 'adbReversePorts'
    if ($null -ne $recorded) { return @($recorded | ForEach-Object { [int]$_ } | Where-Object { $_ -gt 0 }) }
    return @(Get-SgFlutterAndroidReversePorts ([string](Get-SgOptionalValue $View 'path')) $null)
}

# s stop: the phone keeps neither the USB link to the stopped dev server nor the app using it.
function Stop-SgTauriAndroidLink([object]$Entry, [int]$Port) {
    $serial = [string](Get-SgOptionalValue $Entry 'tauriDeviceId')
    if (-not $serial) { return }
    Restore-SgPhysicalAndroidNavigationBar $serial
    try {
        $adb = Get-SgAdbPath
        if ($Port -gt 0) { [void](Invoke-SgFlutterAndroidTool $adb @('-s',$serial,'reverse','--remove',"tcp:$Port") 15) }
        $appPath = if (Get-SgOptionalValue $Entry 'launchPath') { [string]$Entry.launchPath } else { [string]$Entry.path }
        $appId = [string]((Get-Content -LiteralPath (Join-Path $appPath 'src-tauri\tauri.conf.json') -Raw | ConvertFrom-Json).identifier)
        if ($appId) { [void](Invoke-SgFlutterAndroidTool $adb @('-s',$serial,'shell','am','force-stop',$appId) 15) }
    } catch { Write-SgWarn "Android cleanup skipped on ${serial}: $($_.Exception.Message)" }
}

function Test-SgTauriAndroidAppRunning([string]$Adb, [string]$Serial, [string]$AppId) {
    try {
        $result = Invoke-SgFlutterAndroidTool $Adb @('-s',$Serial,'shell','pidof',$AppId) 10
        return [bool]($result -and [int]$result.ExitCode -eq 0 -and ([string]$result.Output).Trim() -match '^\d+')
    } catch { return $false }
}

# The desktop app is a descendant of the session's tauri dev process, built under src-tauri\target\...\debug.
function Test-SgTauriDesktopAppRunning([int]$RootPid, [string]$LaunchPath) {
    if ($RootPid -le 0) { return $false }
    $targetRoot = [IO.Path]::GetFullPath((Join-Path $LaunchPath 'src-tauri\target')).TrimEnd('\') + '\'
    $processes = @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,ExecutablePath -ErrorAction SilentlyContinue)
    $children = @{}
    foreach ($process in $processes) {
        $parent = [int]$process.ParentProcessId
        if (-not $children.ContainsKey($parent)) { $children[$parent] = New-Object 'System.Collections.Generic.List[object]' }
        $children[$parent].Add($process)
    }
    $queue = New-Object 'System.Collections.Generic.Queue[int]'
    $seen = New-Object 'System.Collections.Generic.HashSet[int]'
    $queue.Enqueue($RootPid)
    while ($queue.Count -gt 0) {
        $current = $queue.Dequeue()
        if (-not $seen.Add($current) -or -not $children.ContainsKey($current)) { continue }
        foreach ($child in $children[$current]) {
            $executable = [string]$child.ExecutablePath
            if ($executable -and $executable.StartsWith($targetRoot, [StringComparison]::OrdinalIgnoreCase) -and $executable -match '(?i)\\debug\\[^\\]+\.exe$' -and [IO.Path]::GetFileName($executable) -notmatch '(?i)^build-script-') { return $true }
            $queue.Enqueue([int]$child.ProcessId)
        }
    }
    return $false
}

function Get-SgTauriDevUrlPort([string]$LaunchPath) {
    $tauri = Get-Content -LiteralPath (Join-Path $LaunchPath 'src-tauri\tauri.conf.json') -Raw | ConvertFrom-Json
    return ([uri]$tauri.build.devUrl).Port
}

function Merge-SgJsonObject([Collections.IDictionary]$Base, [Collections.IDictionary]$Patch) {
    foreach ($key in @($Patch.Keys)) {
        $value = $Patch[$key]
        if ($value -is [Collections.IDictionary] -and $Base.Contains($key) -and $Base[$key] -is [Collections.IDictionary]) { Merge-SgJsonObject $Base[$key] $value }
        else { $Base[$key] = $value }
    }
}

# Git checkout facts read from .git without a subprocess. RepositoryRoot is the main
# checkout (null outside Git); IsLinkedWorktree marks `git worktree add` checkouts.
function Get-SgGitCheckoutInfo([string]$Path) {
    $current = [IO.Path]::GetFullPath($Path).TrimEnd('\','/')
    while ($current) {
        $dotGit = Join-Path $current '.git'
        if ([IO.Directory]::Exists($dotGit)) { return [pscustomobject]@{RepositoryRoot=$current;IsLinkedWorktree=$false} }
        if ([IO.File]::Exists($dotGit)) {
            $gitDir = ([IO.File]::ReadAllText($dotGit) -replace '^\s*gitdir:\s*','').Trim()
            if (-not [IO.Path]::IsPathRooted($gitDir)) { $gitDir = Join-Path $current $gitDir }
            $gitDir = [IO.Path]::GetFullPath($gitDir).TrimEnd('\','/')
            if ($gitDir -match '^(?<common>.+)[\\/]worktrees[\\/][^\\/]+$') { return [pscustomobject]@{RepositoryRoot=(Split-Path $Matches['common'] -Parent);IsLinkedWorktree=$true} }
            return [pscustomobject]@{RepositoryRoot=$current;IsLinkedWorktree=$false}
        }
        $parent = Split-Path $current -Parent
        if (-not $parent -or $parent -eq $current) { break }
        $current = $parent
    }
    [pscustomobject]@{RepositoryRoot=$null;IsLinkedWorktree=$false}
}

$script:SgDevShortcutMarkerPrefixes = @('ShipGlows managed Dev shortcut v2 | ','ShipGlows managed Flutter Dev shortcut v1 | ')

# Project path recorded by a ShipGlows Dev shortcut description, or $null for a foreign shortcut.
function Get-SgDevShortcutOwner([string]$Description) {
    foreach ($prefix in $script:SgDevShortcutMarkerPrefixes) {
        if ($Description.StartsWith($prefix, [StringComparison]::Ordinal)) { return $Description.Substring($prefix.Length).Trim() }
    }
    $null
}

# The Desktop holds one `<repository>-<surface> - Dev` shortcut per live dev server (Tauri,
# Astro, Vite, Flutter) of a main checkout. Builds and linked worktrees never get one.
function Install-SgDevShortcut([object]$Entry, [string]$DesktopPath = '', [string]$LauncherPath = '') {
    if (-not $Entry -or [string]$Entry.kind -notin @('tauri','astro','vite','flutter-web')) { return $null }
    $projectPath = [IO.Path]::GetFullPath([string]$Entry.path).TrimEnd('\','/')
    $checkout = Get-SgGitCheckoutInfo $projectPath
    if ($checkout.IsLinkedWorktree) { Write-SgInfo 'Dev shortcut skipped: Git worktrees never get a Desktop shortcut.'; return $null }
    $desktop = if ($DesktopPath) { [IO.Path]::GetFullPath($DesktopPath) } else { [Environment]::GetFolderPath([Environment+SpecialFolder]::Desktop) }
    if ([string]::IsNullOrWhiteSpace($desktop) -or -not (Test-Path -LiteralPath $desktop -PathType Container)) { throw 'The Windows Desktop directory is unavailable.' }
    $launcher = if ($LauncherPath) { [IO.Path]::GetFullPath($LauncherPath) } else { Join-Path $PSScriptRoot 'shipglows-dev.cmd' }
    if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) { throw 'The managed ShipGlows DevServer launcher is unavailable.' }
    $displayName = if ($checkout.RepositoryRoot) { Get-SgCanonicalSurfaceName $checkout.RepositoryRoot $projectPath } else { [string]$Entry.name }
    if ([string]::IsNullOrWhiteSpace($displayName) -or $displayName.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) { throw 'The project name cannot be used for a Windows Dev shortcut.' }
    $path = Join-Path $desktop ("$displayName - Dev.lnk")
    $shell = New-Object -ComObject WScript.Shell
    if ((Test-Path -LiteralPath $path -PathType Leaf) -and $null -eq (Get-SgDevShortcutOwner ([string]$shell.CreateShortcut($path).Description))) {
        Write-SgWarn "Dev shortcut skipped: $path is not owned by ShipGlows."
        return $null
    }
    $device = if ($Entry.PSObject.Properties['flutterDevice']) { [string]$Entry.flutterDevice } else { '' }
    $opensBrowser = $Entry.kind -in @('astro','vite') -or ($Entry.kind -eq 'flutter-web' -and $device -notin @('windows','android'))
    $temporary = Join-Path $desktop ('.shipglows-dev-shortcut-' + [guid]::NewGuid().ToString('N') + '.lnk')
    try {
        $shortcut = $shell.CreateShortcut($temporary)
        $shortcut.TargetPath = $launcher
        $shortcut.Arguments = "start -ProjectPath `"$projectPath`"" + $(if ($opensBrowser) { ' -Open' } else { '' })
        $shortcut.WorkingDirectory = $projectPath
        $shortcut.Description = "$($script:SgDevShortcutMarkerPrefixes[0])$projectPath"
        $shortcut.Save()
        Move-Item -LiteralPath $temporary -Destination $path -Force
    } finally { Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue }
    # Retire this project's managed shortcuts under older names and those left by deleted or worktree checkouts.
    foreach ($candidate in @(Get-ChildItem -LiteralPath $desktop -Filter '*.lnk' -File)) {
        if ($candidate.FullName -eq $path) { continue }
        try {
            $owner = Get-SgDevShortcutOwner ([string]$shell.CreateShortcut($candidate.FullName).Description)
            if ($null -eq $owner) { continue }
            $ownerPath = [IO.Path]::GetFullPath($owner).TrimEnd('\','/')
            if ($ownerPath -eq $projectPath -or -not (Test-Path -LiteralPath $ownerPath -PathType Container) -or (Get-SgGitCheckoutInfo $ownerPath).IsLinkedWorktree) { Remove-Item -LiteralPath $candidate.FullName -Force }
        } catch { Write-SgWarn "Stale Dev shortcut left in place: $($candidate.Name)" }
    }
    Write-SgInfo "Dev shortcut ready: $displayName - Dev"
    return $path
}

function Format-SgTauriFrontendConflict([object]$Entry, [object]$Holder, [string]$Target, [int]$Port) {
    $holderTarget = [string]$Holder.target
    $since = Format-SgSessionTime $(if (Get-SgOptionalValue $Holder 'startedAtUtc') { $Holder.startedAtUtc } else { Get-SgOptionalValue $Holder 'startTimeUtc' })
    $path = [string]$Entry.path
    return @(
        "The Tauri $holderTarget target of $($Entry.name) already serves the frontend on :$Port$(if ($since) { " (since $since)" }). Starting $Target would replace it, so nothing was changed. Choose one:",
        "  s start -ProjectPath `"$path`" -TauriDevice $Target -Frontend shared   # attach $Target to the running frontend; both apps hot reload",
        "  s start -ProjectPath `"$path`" -TauriDevice $Target -Frontend own      # give $Target its own frontend on a free port (the frontend must honor PORT)",
        "  s start -ProjectPath `"$path`" -TauriDevice $Target -Replace           # stop $holderTarget, then start $Target"
    ) -join [Environment]::NewLine
}

function Start-SgProjectCore([object]$Config, [string]$ProjectPath, [int]$RequestedPort = 0, [switch]$FlutterVisible, [switch]$RetryingFlutterStartup, [ValidateSet('','windows','android','chrome','web-server')][string]$FlutterDevice = '', [string]$FlutterDeviceId = '', [ValidateSet('','debug','profile')][string]$FlutterMode = '', [ValidateSet('','dev','prd')][string]$FlutterEnvironment = '', [ValidateSet('','windows','android')][string]$TauriDevice = '', [string]$TauriDeviceId = '', [ValidateSet('','dev','prd')][string]$TauriEnvironment = '', [switch]$Restart, [ValidateSet('','own','shared')][string]$Frontend = '', [switch]$Replace, [object]$BackendState = $null) {
    $backendOrigin = if ($BackendState -and $BackendState.PSObject.Properties['origin'] -and $BackendState.origin) { [string]$BackendState.origin } else { '' }
    $backendPort = if ($BackendState -and $BackendState.PSObject.Properties['port'] -and $null -ne $BackendState.port -and [int]$BackendState.port -gt 0) { [int]$BackendState.port } else { 0 }
    $backendPort2 = if ($BackendState -and $BackendState.PSObject.Properties['extraPorts'] -and @($BackendState.extraPorts).Count -gt 0 -and [int]@($BackendState.extraPorts)[0] -gt 0) { [int]@($BackendState.extraPorts)[0] } else { 0 }
    $requestedPath = ConvertTo-SgCanonicalPath $ProjectPath
    $entry = @((Reconcile-SgRegistry $Config).projects | Where-Object { $_.path -eq $requestedPath }) | Select-Object -First 1
    if (-not $entry) {
        $registered = @(Register-SgProject $Config $requestedPath)
        $entry = $registered | Where-Object { $_.path -eq $requestedPath } | Select-Object -First 1
        if (-not $entry -and $registered.Count -gt 1) {
            throw "This monorepo has $($registered.Count) runnable surfaces. Choose a surface from the menu instead of starting its root path."
        }
        if (-not $entry) { $entry = $registered | Select-Object -First 1 }
    }
    if (-not $entry) { throw "No runnable surface could be registered for: $requestedPath" }
    if (-not (Test-SgProjectCatalogEntry $entry)) { Clear-SgProjectCatalogCache $Config; throw "Project surface no longer matches its registered manifest: $($entry.path)" }
    $kind = [string]$entry.kind
    $launchPath = if ($entry.PSObject.Properties['launchPath'] -and $entry.launchPath) { [string]$entry.launchPath } else { [string]$entry.path }
    $settings = Get-SgRuntimeSettings $entry.path
    if ($TauriDevice) {
        if ($kind -ne 'tauri') { throw 'Tauri target selection requires a Tauri project.' }
        $settings.TauriDevice = $TauriDevice
        $settings.TauriDeviceId = $(if ($TauriDevice -eq 'android') { $TauriDeviceId } else { $null })
    } elseif ($TauriDeviceId) { throw 'TauriDeviceId requires -TauriDevice android.' }
    if ($FlutterDevice) {
        if ($kind -ne 'flutter-web') { throw 'Flutter target selection requires a Flutter project.' }
        $settings.FlutterDevice=$FlutterDevice
        $settings.FlutterDeviceId=if($FlutterDevice -eq 'android'){$FlutterDeviceId}else{$FlutterDevice}
    } elseif ($FlutterDeviceId) { throw 'FlutterDeviceId requires an explicit Android FlutterDevice.' }
    if ($FlutterMode) {
        if ($kind -ne 'flutter-web') { throw 'Flutter mode selection requires a Flutter project.' }
        $settings.FlutterMode=$FlutterMode
    }
    if ($FlutterEnvironment) {
        if ($kind -ne 'flutter-web') { throw 'Flutter environment selection requires a Flutter project.' }
        $settings.FlutterEnvironment=$FlutterEnvironment
    }
    if ($TauriEnvironment) {
        if ($kind -ne 'tauri') { throw 'Tauri environment selection requires a Tauri project.' }
        $settings.TauriEnvironment = $TauriEnvironment
    }
    if (($Frontend -or $Replace) -and $kind -ne 'tauri') { throw 'The -Frontend and -Replace choices apply to Tauri targets; the targets of other projects run side by side.' }
    if ($Frontend -and $Replace) { throw 'Choose either -Frontend or -Replace, not both.' }

    # Each target is its own session. Without an explicit target, start reuses the live one (or, for
    # Flutter, the last used one) instead of replacing it; an explicit target starts beside the others.
    $target = Get-SgDefaultSessionTarget $kind $settings
    if (-not ($TauriDevice -or $FlutterDevice)) {
        $reused = Select-SgReusableSession $entry $settings
        if ($reused) {
            $target = [string]$reused.target
            if ($kind -eq 'tauri') {
                $settings.TauriDevice = $target; $settings.TauriDeviceId = Get-SgOptionalValue $reused 'tauriDeviceId'
                if (-not $TauriEnvironment -and (Get-SgOptionalValue $reused 'tauriEnvironment')) { $settings.TauriEnvironment = [string]$reused.tauriEnvironment }
            }
            if ($kind -eq 'flutter-web') {
                $settings.FlutterDevice = $target
                $settings.FlutterDeviceId = $(if (Get-SgOptionalValue $reused 'flutterDeviceId') { [string]$reused.flutterDeviceId } else { $target })
                if (-not $FlutterMode -and (Get-SgOptionalValue $reused 'flutterMode')) { $settings.FlutterMode = [string]$reused.flutterMode }
                if (-not $FlutterEnvironment -and (Get-SgOptionalValue $reused 'flutterEnvironment')) { $settings.FlutterEnvironment = [string]$reused.flutterEnvironment }
            }
        }
    }
    $session = Get-SgEntrySession $entry $target
    $view = Get-SgSessionView $entry $session $target
    $alreadyRunning = [bool]($session -and (Test-SgProcessIdentity $view))
    $alreadyRunningBeforeStop = $alreadyRunning
    $label ="$($entry.name) [$target]"
    # A Flutter supervisor can outlive its application (phone asleep, USB unplugged, app.stop):
    # the registry says stopped or error while the process is alive. That is not a running
    # session to reuse; it is stopped first, then relaunched like any ended session.
    $endedFlutterStatus = if ($alreadyRunning -and $kind -eq 'flutter-web') { Get-SgFlutterEndedStatus $view } else { '' }
    if ($endedFlutterStatus) {
        Write-SgInfo "Previous $target session of $($entry.name) ended as '$endedFlutterStatus' while its supervisor was still alive (device asleep or unplugged?); stopping it before relaunch."
        [void](Stop-SgProjectCore $Config $entry.path -PreserveBackend -Target $target -Reason "relaunched after an ended session ($endedFlutterStatus)")
        if (Test-SgProcessIdentity $view) { throw "Cannot relaunch $label while its previous supervisor is still active." }
        $alreadyRunning = $false
    }
    if ($alreadyRunning -and -not $Restart -and $kind -eq 'tauri' -and $TauriEnvironment) {
        $liveTauriEnvironment = if (Get-SgOptionalValue $session 'tauriEnvironment') { [string]$session.tauriEnvironment } else { 'dev' }
        if ($liveTauriEnvironment -ne $TauriEnvironment) { throw "$label is running with the $liveTauriEnvironment environment, not $TauriEnvironment. Use s restart -ProjectPath `"$($entry.path)`" -TauriEnvironment $TauriEnvironment to switch it." }
    }
    if ($alreadyRunning -and -not $Restart -and $kind -ne 'flutter-web') {
        if ($kind -eq 'tauri' -and $target -eq 'android') { Restore-SgPhysicalAndroidNavigationBar ([string]$settings.TauriDeviceId) }
        Write-SgInfo "Already running: $label on $(Get-SgSessionPortLabel $view)"
        return $view
    }
    $tauriAndroid = $null
    if ($kind -eq 'tauri' -and $target -eq 'android') {
        $device = Resolve-SgTauriAndroidDevice ([string]$settings.TauriDeviceId)
        $tauriConfig = Get-Content -LiteralPath (Join-Path $entry.path 'src-tauri\tauri.conf.json') -Raw | ConvertFrom-Json
        $tauriAndroid = [pscustomobject]@{ Adb=$device.Adb; Serial=$device.Serial; Name=$device.Name; AppId=[string]$tauriConfig.identifier }
        Restore-SgPhysicalAndroidNavigationBar ([string]$device.Serial)
        Write-SgInfo "Tauri Android target: $($device.Serial)"
    }
    $obsidianDescriptor = $null
    $obsidianVault = $null
    if ($kind -eq 'obsidian-plugin') {
        $obsidianDescriptor = Get-SgObsidianPluginDescriptor $entry.path
        if (-not $obsidianDescriptor) { throw 'Obsidian plugin metadata is no longer valid.' }
        $obsidianVault = Resolve-SgObsidianVault ([string]$settings.ObsidianVault) ([string]$obsidianDescriptor.PluginId)
        if ([string]$settings.ObsidianSyncMode -ne 'copy') { throw 'Only SHIPGLOWS_OBSIDIAN_SYNC_MODE=copy is supported; links are never invented.' }
    }
    $resolvedFlutterDevice = [string]$settings.FlutterDevice
    $resolvedFlutterMode = if ([string]$settings.FlutterMode) { [string]$settings.FlutterMode } else { 'debug' }
    $resolvedFlutterEnvironment = if ([string]$settings.FlutterEnvironment) { [string]$settings.FlutterEnvironment } else { 'dev' }
    $resolvedTauriEnvironment = if ([string]$settings.TauriEnvironment) { [string]$settings.TauriEnvironment } else { 'dev' }
    if ($kind -eq 'tauri' -and $resolvedTauriEnvironment -eq 'prd') {
        if ($settings.TauriDevice -eq 'android') { throw 'A production-backend Tauri session supports the desktop target only.' }
        [void](Read-SgTauriRecipe $launchPath)
    }
    if ($kind -eq 'flutter-web') {
        Assert-SgFlutterSymlinkSupport $launchPath (Get-SgDependencyKindLabel 'flutter-web' $resolvedFlutterDevice)
    }
    if ($kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'android') {
        Assert-SgFlutterAndroidProject $launchPath
        $flutterPath=Get-SgFlutterCommandPath
        if (-not $flutterPath) { throw 'Flutter SDK is unavailable for Android device discovery.' }
        [void](Assert-SgFlutterAndroidJdk $launchPath $flutterPath ([bool]$settings.AutoRepair))
        [void](Assert-SgFlutterAndroidSdk $launchPath $flutterPath)
        $resolvedFlutterDevice=Resolve-SgFlutterAndroidDevice $flutterPath ([string]$settings.FlutterDeviceId)
        $settings.FlutterDeviceId=$resolvedFlutterDevice
        Restore-SgPhysicalAndroidNavigationBar ([string]$settings.FlutterDeviceId)
    }
    if ($alreadyRunning -and $Restart -and $kind -ne 'flutter-web') {
        [void](Stop-SgProjectCore $Config $entry.path -PreserveBackend -Target $target -Reason 'restarted')
        $alreadyRunning = $false
    }

    # Tauri targets of one surface compete for the devUrl frontend port: a second target shares it, gets its
    # own port, or replaces the holder, and only when the operator says so.
    $frontendMode = $null
    $frontendOwner = $null
    $sharedPort = 0
    $portRole = ''
    if ($kind -eq 'tauri') {
        $devUrlPort = Get-SgTauriDevUrlPort $launchPath
        $siblings = @(Get-SgLiveSessions $entry | Where-Object { [string]$_.target -ne $target })
        $holder = @($siblings | Where-Object { [string](Get-SgOptionalValue $_ 'frontendMode') -ne 'shared' -and [int]$_.port -eq $devUrlPort }) | Select-Object -First 1
        if ($Replace -and $siblings.Count -gt 0) {
            foreach ($sibling in @($siblings | Sort-Object -Property @{Expression={ if (Get-SgOptionalValue $_ 'frontendOwner') { 0 } else { 1 } }})) {
                Write-SgWarn "Replacing the Tauri $([string]$sibling.target) target of $($entry.name) as requested (-Replace)."
                [void](Stop-SgProjectCore $Config $entry.path -PreserveBackend -Target ([string]$sibling.target) -Reason "replaced by the $target target")
            }
            $holder = $null
        }
        if ($holder) {
            if ($Frontend -eq 'shared') {
                if ([string](Get-SgOptionalValue $holder 'tauriEnvironment') -eq 'prd') { throw "The $([string]$holder.target) target of $($entry.name) serves a production-backend frontend; $target cannot share it." }
                $frontendMode = 'shared'
                $frontendOwner = [string]$holder.target
                $sharedPort = $devUrlPort
                Write-SgInfo "Attaching $target to the frontend the $frontendOwner target serves on :$devUrlPort."
            } elseif ($Frontend -eq 'own') {
                $frontendMode = 'own'
                $portRole = 'secondary'
                Write-SgInfo "The $([string]$holder.target) target keeps :$devUrlPort; $target gets its own frontend port."
            } else {
                throw (Format-SgTauriFrontendConflict $entry $holder $target $devUrlPort)
            }
        } else {
            if ($Frontend -eq 'shared') { throw "No running Tauri target of $($entry.name) serves the frontend on :$devUrlPort. Start $target without -Frontend shared." }
            $frontendMode = 'own'
        }
    }

    $configuredPort = $RequestedPort
    if ($configuredPort -le 0 -and $env:SHIPGLOWS_ENV_PORT) {
        if ($env:SHIPGLOWS_ENV_PORT -notmatch '^\d+$' -or [int]$env:SHIPGLOWS_ENV_PORT -lt 1024 -or [int]$env:SHIPGLOWS_ENV_PORT -gt 65535) { throw 'SHIPGLOWS_ENV_PORT must be a port between 1024 and 65535.' }
        $configuredPort = [int]$env:SHIPGLOWS_ENV_PORT
    }
    if ($configuredPort -le 0 -and $settings.Port -gt 0) { $configuredPort = [int]$settings.Port }
    if ($configuredPort -le 0) {
        $projectEnvironment = Get-SgProjectEnvironment $entry.path
        if ($projectEnvironment -and $projectEnvironment.Port -gt 0) { $configuredPort = [int]$projectEnvironment.Port }
    }
    if ($sharedPort -gt 0) { $configuredPort = $sharedPort }
    elseif ($portRole -eq 'secondary') { $configuredPort = $(if ($RequestedPort -gt 0) { $RequestedPort } else { 0 }) }
    elseif ($kind -eq 'tauri' -and $RequestedPort -le 0) { $configuredPort = $devUrlPort }  # devUrl is the Tauri frontend's source of truth
    elseif ($configuredPort -gt 0 -and $RequestedPort -le 0 -and $kind -ne 'tauri') {
        # The surface port belongs to the target already using it; another target gets a free port.
        $portHolder = @(Get-SgLiveSessions $entry | Where-Object { [string]$_.target -ne $target -and [int]$_.port -eq $configuredPort }) | Select-Object -First 1
        if ($portHolder) {
            Write-SgInfo "Port $configuredPort is used by the $([string]$portHolder.target) target; $target gets a free port."
            $configuredPort = 0
            $portRole = 'secondary'
        }
    }
    $flutterConfiguration = $null
    if ($kind -eq 'flutter-web') {
        $sessionPort = if ($alreadyRunning -and [int]$view.port -gt 0) { [int]$view.port } elseif ($portRole -eq 'secondary') { 0 } else { [int]$entry.port }
        $configurationPort = if ($configuredPort -gt 0) { $configuredPort } else { $sessionPort }
        if ($configuredPort -le 0 -and $settings.FlutterDevice -in @('chrome','web-server')) {
            if (-not $alreadyRunning -or $configurationPort -le 0) { $configurationPort = Get-SgFreePort $Config 0 $entry.path $target }
            $configuredPort = $configurationPort
        }
        $flutterConfiguration = Get-SgFlutterConfiguration $entry.path $settings $configurationPort -BackendOrigin $backendOrigin
        if ($alreadyRunning) {
            if (-not $Restart -and (Test-SgFlutterSessionConfiguration $view $flutterConfiguration)) {
                if ((Get-SgEntryDevice $view) -eq 'android') { Restore-SgAndroidReverse ([string](Get-SgOptionalValue $view 'flutterDeviceId')) @(Get-SgFlutterAndroidReversePorts $entry.path $flutterConfiguration $backendPort) "s restart -ProjectPath `"$($entry.path)`" -FlutterDevice android" }
                Write-SgInfo "Already running with verified Flutter configuration: $label"
                return $view
            }
            [void](Resolve-SgPowerShellExecutable)
            if (-not (Get-SgFlutterCommandPath)) { throw 'Flutter SDK is unavailable; the existing session was preserved.' }
            Write-SgInfo $(if ($Restart) { "Restarting the managed $target session." } else { "Flutter target or configuration changed; restarting the managed $target session." })
            [void](Stop-SgProjectCore $Config $entry.path -PreserveBackend -Target $target -Reason 'restarted')
            if (Test-SgProcessIdentity $view) { throw 'Cannot replace Flutter configuration while the previous session is still active.' }
            if ((Get-SgEntryDevice $view) -eq 'android' -and -not (Wait-SgFlutterAndroidAppStopped $view $launchPath)) { throw "The previous Android app of $label is still running on the device; the restart was refused instead of racing it." }
        }
    }
    # A dead Flutter supervisor can leave its native runner alive (e.g. in the tray), locking the
    # build output (LNK1168). Reuse the stop cleanup, scoped to this target's own runners.
    if (-not $alreadyRunning -and -not $endedFlutterStatus -and $kind -eq 'flutter-web' -and $session -and [string]$session.status -ne 'stopped') {
        Write-SgInfo "Previous $target session of $($entry.name) ended as '$($session.status)'; cleaning its leftover processes."
        [void](Stop-SgProjectCore $Config $entry.path -PreserveBackend -Target $target -Reason 'cleaned after an unfinished session')
    }
    $explicitPort = $configuredPort -gt 0
    $previousPort = [int]$entry.port
    $flutterNative = $kind -eq 'flutter-web' -and $settings.FlutterDevice -in @('windows','android')
    $noPort = $kind -eq 'obsidian-plugin' -or $flutterNative
    # The configured port of the surface we just restarted may still be draining (old process exiting,
    # bundler relaunching). Only this target's own previous port is awaited; a port held by another
    # surface or process keeps failing fast in the reservation.
    $restartedPort = if ($session -and $alreadyRunningBeforeStop -and $view.PSObject.Properties['port']) { [int]$view.port } else { 0 }
    if ($explicitPort -and -not $noPort -and $sharedPort -le 0 -and $restartedPort -gt 0 -and $restartedPort -eq $configuredPort) {
        if (-not (Wait-SgPortReleased $configuredPort)) { Write-SgWarn "Port $configuredPort was not released within $([int]($script:SgPortReleaseTimeoutMs / 1000)) s after the restart." }
    }
    $reservation = Reserve-SgProjectPort $Config $entry.path $configuredPort $explicitPort -NoPort:$noPort -PreservePort:$flutterNative -Target $target -SharedPort $sharedPort -PortRole $portRole
    $port = $reservation.Port
    $reservationToken = $reservation.Token
    # A web-server surface with API routes keeps the public port for the API proxy; Flutter moves behind it.
    $apiProxy = $kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'web-server' -and (Test-SgApiSurface $launchPath)
    $flutterWebPort = if ($apiProxy) { Get-SgApiFlutterPort $Config $port } else { 0 }
    $sessionPortRole = if ($sharedPort -gt 0) { 'shared' } elseif ($noPort) { 'none' } elseif ($portRole) { $portRole } else { 'primary' }
    if ($kind -eq 'obsidian-plugin') { Write-SgInfo 'Obsidian plugin watch has no HTTP port.' }
    elseif ($flutterNative) { Write-SgInfo "Flutter $($settings.FlutterDevice) target needs no HTTP port reservation." }
    elseif ($sharedPort -gt 0) { Write-SgInfo "Sharing frontend port: $port" }
    elseif ($explicitPort -and $port -ne $configuredPort) { Write-SgInfo "Assigned port: $port (configured port $configuredPort is unavailable on Windows)" }
    elseif ($explicitPort) { Write-SgInfo "Using configured port: $port" }
    elseif ($previousPort -gt 0 -and $previousPort -eq $port) { Write-SgInfo "Reusing persistent port: $port" }
    else { Write-SgInfo "Assigned port: $port" }
    try {
        $logDir = New-SgSessionLogDirectory $Config $entry $target $reservationToken
    } catch {
        Release-SgProjectPort $Config $entry.path $reservationToken $_.Exception.Message
        throw
    }
    $out = Join-Path $logDir 'stdout.log'; $err = Join-Path $logDir 'stderr.log'
    $setupLog = Join-Path $logDir 'setup.log'
    $flutterProfilePath = $null
    $flutterLaunchDirectory = $null
    $flutterTokenPath = $null
    $flutterLaunchIdentity = $null
    if ($kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'chrome') {
        $flutterLaunchDirectory = Join-Path $Config.RuntimeDirectory ("flutter-launch\{0}" -f $reservationToken)
        $flutterProfilePath = Join-Path $flutterLaunchDirectory 'chrome-profile'
        Ensure-SgDirectory $flutterProfilePath
    } elseif ($kind -eq 'flutter-web') {
        $flutterLaunchDirectory = Join-Path $Config.RuntimeDirectory ("flutter-launch\{0}" -f $reservationToken)
        Ensure-SgDirectory $flutterLaunchDirectory
    }
    if ($kind -eq 'flutter-web') {
        Protect-SgOwnerOnlyPath $flutterLaunchDirectory
        $bytes=New-Object byte[] 32;[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes);$flutterToken=([BitConverter]::ToString($bytes)).Replace('-','').ToLowerInvariant()
        $flutterTokenPath=Join-Path $flutterLaunchDirectory 'token';[IO.File]::WriteAllText($flutterTokenPath,$flutterToken,(New-Object Text.UTF8Encoding($false)));Protect-SgOwnerOnlyPath $flutterTokenPath
        $flutterLaunchIdentity="ShipGlowsFlutter-$reservationToken"
        if ($flutterConfiguration -and $flutterConfiguration.HasRecipe) {
            $settings.DartDefineFile = Join-Path $flutterLaunchDirectory 'public-defines.json'
            [IO.File]::WriteAllText($settings.DartDefineFile,($flutterConfiguration.Defines | ConvertTo-Json -Compress),(New-Object Text.UTF8Encoding($false)))
            Protect-SgOwnerOnlyPath $settings.DartDefineFile
        }
    }
    $flutterReversePorts = $(if ($kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'android') { ,@(Get-SgFlutterAndroidReversePorts $entry.path $flutterConfiguration $backendPort) } else { $null })
    $preserveNodeEnv = @()
    if ($backendOrigin -and $backendPort -gt 0) {
        $preserveNodeEnv = @('SHIPGLOWS_BACKEND_PORT','SHIPGLOWS_BACKEND_ORIGIN')
        if ($backendPort2 -gt 0) { $preserveNodeEnv += 'SHIPGLOWS_BACKEND_PORT_2' }
    }
    try {
        Invoke-SgDependencySetup $Config $launchPath $kind $setupLog (Get-SgDependencyKindLabel $kind $resolvedFlutterDevice) | Out-Null
        if ($kind -eq 'astro') { [void](Repair-SgStaleAstroDevLock $launchPath) }
        $launch = Get-SgLaunchSpec $launchPath $kind $(if ($apiProxy) { $flutterWebPort } else { $port }) ([bool]$FlutterVisible) $flutterProfilePath $resolvedFlutterDevice $settings.DartDefineFile $flutterLaunchDirectory $flutterLaunchIdentity $resolvedFlutterMode $(if ($tauriAndroid) { 'android' } else { '' }) $(if ($tauriAndroid) { $tauriAndroid.Name } else { '' }) $(if ($kind -eq 'tauri') { [string]$frontendMode } else { '' }) $logDir $(if ($apiProxy) { $port } else { 0 }) -AndroidReversePorts $flutterReversePorts -TauriEnvironment $resolvedTauriEnvironment -PreserveNodeEnvironment $preserveNodeEnv
        # A previous copy left running on the phone would satisfy readiness before the new build lands.
        if ($tauriAndroid) {
            $tauriAndroid | Add-Member -NotePropertyName InstallStamp -NotePropertyValue (Get-SgAndroidPackageInstallStamp $tauriAndroid.Adb $tauriAndroid.Serial $tauriAndroid.AppId) -Force
            [void](Invoke-SgFlutterAndroidTool $tauriAndroid.Adb @('-s',$tauriAndroid.Serial,'shell','am','force-stop',$tauriAndroid.AppId) 15)
            $reverse = Invoke-SgFlutterAndroidTool $tauriAndroid.Adb @('-s',$tauriAndroid.Serial,'reverse',"tcp:$port","tcp:$port") 15
            if (-not $reverse -or [int]$reverse.ExitCode -ne 0) { throw "adb reverse tcp:$port failed on $($tauriAndroid.Serial)." }
        }
        if ($kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'android') {
            Restore-SgAndroidReverse $resolvedFlutterDevice $flutterReversePorts "s restart -ProjectPath `"$($entry.path)`" -FlutterDevice android"
        }
    } catch {
        Release-SgProjectPort $Config $entry.path $reservationToken $_.Exception.Message
        throw
    }
    $launchEnvironment = @{}
    $launchEnvironment['PATH'] = Get-SgManagedProcessPath ([Environment]::GetEnvironmentVariable('PATH', 'Process'))
    $launchEnvironment['PORT'] = [string]$port
    if ($backendOrigin -and $backendPort -gt 0) {
        $launchEnvironment['SHIPGLOWS_BACKEND_PORT'] = [string]$backendPort
        $launchEnvironment['SHIPGLOWS_BACKEND_ORIGIN'] = $backendOrigin
        if ($backendPort2 -gt 0) { $launchEnvironment['SHIPGLOWS_BACKEND_PORT_2'] = [string]$backendPort2 }
    }
    if ($kind -eq 'flutter-web') { $launchEnvironment['SHIPGLOWS_SUPERVISOR_TOKEN'] = $flutterToken }
    if ($apiProxy) {
        # Public defines of this web origin (e.g. REPLAYGLOWS_APP_URL) reach the API handlers; secrets come from Doppler.
        $publicEnvironment = [ordered]@{}
        foreach ($map in @($flutterConfiguration.Environment, $flutterConfiguration.Defines)) { foreach ($key in $map.Keys) { $publicEnvironment[$key] = [string]$map[$key] } }
        $launchEnvironment['SHIPGLOWS_API_PUBLIC_ENV'] = ConvertTo-Json -InputObject $publicEnvironment -Compress
    }
    if ($flutterConfiguration) { foreach ($key in $flutterConfiguration.Environment.Keys) { $launchEnvironment[$key] = [string]$flutterConfiguration.Environment[$key] } }
    if ($kind -eq 'astro') { $launchEnvironment['ASTRO_DEV_BACKGROUND'] = '0' }
    try {
        Set-SgReservationState $Config $entry.path $reservationToken 'starting'
        $process = Start-SgDetachedProcess $launch.FilePath $launch.Arguments $launchPath $out $err $launchEnvironment $flutterTokenPath
        Start-Sleep -Milliseconds 350
        $snapshot = Get-SgProcessSnapshot $process.Id
        if (-not $snapshot) { throw "Process exited before it could be recorded. See $err" }
    } catch {
        Release-SgProjectPort $Config $entry.path $reservationToken $_.Exception.Message
        throw
    }
    $rootPath = if ($entry.PSObject.Properties['rootPath'] -and $entry.rootPath) { [string]$entry.rootPath } else { [string]$entry.path }
    $entryData = [pscustomobject]@{ name = $entry.name; path = $entry.path; rootPath = $rootPath; launchPath = $launchPath; kind = $kind; target = $target; port = $port; portRole = $sessionPortRole; status = 'starting'; pid = $snapshot.Pid; startTimeUtc = $snapshot.StartTimeUtc; startedAtUtc = [DateTime]::UtcNow.ToString('o'); stoppedAtUtc = $null; lastEvent = $null; executablePath = $snapshot.ExecutablePath; commandSignature = $process.CommandSignature; jobName = $(if ($process.PSObject.Properties['JobName']) { $process.JobName } else { $null }); logPath = $out; errorLogPath = $err; setupLogPath = $setupLog; lastError = $null; surfaceState = $(if($kind-eq'obsidian-plugin'){'starting'}else{$null}); pluginId = $(if($obsidianDescriptor){[string]$obsidianDescriptor.PluginId}else{$null}); validationState = $(if($kind-eq'obsidian-plugin'){'validation-unavailable'}else{$null}); flutterStartupState = $(if($kind-eq'flutter-web'){'starting'}else{$null}); flutterAppId = $null; flutterDaemonPid = 0; flutterHeadless = ($kind -eq 'flutter-web' -and $settings.FlutterDevice -eq 'chrome' -and -not [bool]$FlutterVisible); flutterDevice = $(if ($kind -eq 'flutter-web') { $settings.FlutterDevice } else { $null }); flutterDeviceId = $(if ($kind -eq 'flutter-web') { $resolvedFlutterDevice } else { $null }); flutterMode = $(if ($kind -eq 'flutter-web') { $resolvedFlutterMode } else { $null }); flutterEnvironment = $(if ($kind -eq 'flutter-web') { $resolvedFlutterEnvironment } else { $null }); tauriEnvironment = $(if ($kind -eq 'tauri') { $resolvedTauriEnvironment } else { $null }); browserProfilePath = $flutterProfilePath; flutterLaunchDirectory=$flutterLaunchDirectory; flutterTokenPath=$flutterTokenPath; frontendMode = $frontendMode; frontendOwner = $frontendOwner; flutterWebPort = $(if ($apiProxy) { $flutterWebPort } else { $null }); apiProxy = $(if ($apiProxy) { 'active' } else { $null }); adbReversePorts = $flutterReversePorts }
    if($kind-eq'tauri'){$entryData|Add-Member -NotePropertyName tauriDevice -NotePropertyValue $(if($tauriAndroid){'android'}else{'windows'}) -Force;$entryData|Add-Member -NotePropertyName tauriDeviceId -NotePropertyValue $(if($tauriAndroid){$tauriAndroid.Serial}else{$null}) -Force}
    if($kind-eq'flutter-web'){$sdkRoot=if($launch.PSObject.Properties['FlutterSdkRoot']){$launch.FlutterSdkRoot}else{$null};$entryData|Add-Member -NotePropertyName flutterSdkRoot -NotePropertyValue $sdkRoot -Force;$entryData|Add-Member -NotePropertyName flutterConfigurationFingerprint -NotePropertyValue $flutterConfiguration.Fingerprint -Force}
    $retryFlutterDevice = if ($FlutterDevice) { $FlutterDevice } elseif ($kind -eq 'flutter-web') { $target } else { '' }
    Set-SgReservationState $Config $entry.path $reservationToken 'starting' $entryData
    if (-not (Test-SgProcessIdentity $entryData)) {
        if($kind-eq'flutter-web'){
            Copy-SgFlutterDiagnostics $entryData $out $err
            [void](Stop-SgOwnedFlutterNative $entryData)
            if(Wait-SgFlutterOwnedExtinction $entryData 2){try{[void](Remove-SgFlutterLaunchArtifacts $Config $entryData)}catch{Write-SgWarn "Flutter launch cleanup pending: $($_.Exception.Message)"}}else{$entryData.status='error';$entryData.flutterStartupState='error';$entryData.lastError=Get-SgStartupFailure $err;Set-SgReservationState $Config $entry.path $reservationToken 'error' $entryData;throw 'Flutter supervisor exited during startup and owned process extinction could not be proved.'}
        }
        Write-SgWarn "Process exited during startup. See $err"
        $entryData.status = 'error'
        $entryData.lastError = Get-SgStartupFailure $err
        $entryData.pid = 0
        $entryData.startTimeUtc = $null
        Release-SgProjectPort $Config $entry.path $reservationToken $entryData.lastError
        if(-not$RetryingFlutterStartup-and$resolvedFlutterDevice-eq'windows'-and(Test-SgFlutterStartupRetryable $entryData.lastError)){Move-SgFlutterRetryDiagnostics $out $err;Write-SgWarn 'Flutter debug connection failed during startup; retrying once after verified cleanup.';return Start-SgProjectCore $Config $ProjectPath $RequestedPort -FlutterVisible:$FlutterVisible -RetryingFlutterStartup -FlutterDevice $retryFlutterDevice -FlutterDeviceId $FlutterDeviceId -FlutterMode $FlutterMode -FlutterEnvironment $FlutterEnvironment}
        return $entryData
    }
    # Only the surface's primary target defines its durable URL; secondary and shared ports are per session.
    if ($sessionPortRole -in @('primary','none')) { [void](Write-SgProjectEnvironment $entry.path $(if ($sessionPortRole -eq 'primary') { $port } else { 0 }) $kind) }
    $readyTimeout = if ([int]$settings.ReadyTimeoutSeconds -gt 0) { [int]$settings.ReadyTimeoutSeconds } else { 0 }
    $tauriDesktopReadiness = if ($kind -eq 'tauri' -and -not $tauriAndroid -and $frontendMode -eq 'shared') { $launchPath } else { '' }
    $readiness = if($kind -eq 'flutter-web'){Wait-SgFlutterStartupReady $flutterLaunchDirectory $launchPath $entryData $resolvedFlutterDevice ([string]$settings.FlutterDevice)}elseif($kind-eq'browser-extension'){Wait-SgBrowserExtensionReady $launchPath $port $(if($readyTimeout){$readyTimeout}else{240}) $entryData $err $out}elseif($kind-eq'obsidian-plugin'){Wait-SgObsidianPluginReady $launchPath $(if($readyTimeout){$readyTimeout}else{90}) $entryData $err}else{Wait-SgProjectReady $kind $port $out $(if($readyTimeout){$readyTimeout}elseif($tauriAndroid -or $tauriDesktopReadiness){1800}else{300}) $entryData $err $tauriAndroid $tauriDesktopReadiness $(if($kind-eq'node-server'){Get-SgNodeServerReadinessPath $launchPath}else{''})}
    if ($readiness.Ready) {
        $entryData.status = 'running'
        if ($kind -eq 'obsidian-plugin') {
            $sync = Sync-SgObsidianPluginArtifacts $obsidianDescriptor $obsidianVault.VaultPath
            $entryData.surfaceState = 'ready'
            $entryData.validationState = 'validation-unavailable'
            $entryData | Add-Member -NotePropertyName obsidianPluginPath -NotePropertyValue ([string]$sync.TargetPath) -Force
            $entryData | Add-Member -NotePropertyName obsidianArtifactPaths -NotePropertyValue @($readiness.ArtifactPaths) -Force
        }
        if($kind-eq'flutter-web'){$entryData.flutterStartupState='running';Set-SgFlutterDebugEndpoints $entryData (Get-SgFlutterSupervisorState $entryData)}
        $entryData.flutterAppId = $readiness.AppId
        if($readiness.PSObject.Properties['DaemonPid']){$entryData.flutterDaemonPid=[int]$readiness.DaemonPid}
        # The application already runs: a busy registry delays its record, never fails the start.
        try { Set-SgReservationState $Config $entry.path $reservationToken 'running' $entryData }
        catch {
            Write-SgWarn "$($entry.name) is running, but its registry update failed: $($_.Exception.Message) Retrying once."
            try { Set-SgReservationState $Config $entry.path $reservationToken 'running' $entryData }
            catch { Write-SgWarn "Registry update still pending: $($_.Exception.Message) The next 's status' reconciles the running session." }
        }
        try { Start-SgManagedProcessExitMonitor $Config $entry.path ([int]$snapshot.Pid) ([string]$snapshot.StartTimeUtc) } catch { Write-SgWarn "Process exit monitoring could not start: $($_.Exception.Message)" }
        # The Desktop shortcut relaunches the desktop dev target, so phone and production-backend sessions never get one.
        if (-not $tauriAndroid -and $resolvedFlutterEnvironment -ne 'prd' -and $resolvedTauriEnvironment -ne 'prd') { try { [void](Install-SgDevShortcut $entryData) } catch { Write-SgWarn "Dev shortcut skipped: $($_.Exception.Message)" } }
    } else {
        $entryData.status = 'error'
        if($kind-eq'flutter-web'){$entryData.flutterStartupState='error'}
        $entryData.lastError = if ($readiness.Error) { [string]$readiness.Error } else { 'Application readiness failed.' }
        if ($kind -eq 'tauri' -and $sessionPortRole -eq 'secondary') { $entryData.lastError += " A Tauri frontend on its own port must honor the PORT environment variable (assigned :$port)." }
        $jobStopped=$false;if ($entryData.jobName) { $jobStopped=[bool](Stop-SgManagedJob $entryData) }
        if(-not$jobStopped-and(Test-SgProcessIdentity $entryData)){Stop-SgProcessTree ([int]$entryData.pid)}
        if($kind-eq'flutter-web'){
            [void](Stop-SgOwnedFlutterBrowser $entryData)
            [void](Stop-SgOwnedFlutterListener $entryData)
            [void](Stop-SgOwnedFlutterNative $entryData)
            Copy-SgFlutterDiagnostics $entryData $out $err
            if(Wait-SgFlutterOwnedExtinction $entryData 8){try{[void](Remove-SgFlutterLaunchArtifacts $Config $entryData)}catch{Write-SgWarn "Flutter launch cleanup pending: $($_.Exception.Message)"}}else{Write-SgWarn 'Flutter processes did not prove extinction; launch diagnostics were preserved.'}
        }
        if (-not (Wait-SgManagedExtinction $entryData 8)) {$entryData.status='error';Set-SgReservationState $Config $entry.path $reservationToken 'error' $entryData;throw 'Application readiness failed and managed process extinction could not be proved.' }
        $entryData.pid = 0
        $entryData.startTimeUtc = $null
        Release-SgProjectPort $Config $entry.path $reservationToken $entryData.lastError
        $diagnosticFailure=Get-SgStartupFailure $err $entryData.lastError
        if(-not$RetryingFlutterStartup-and$resolvedFlutterDevice-eq'windows'-and(Test-SgFlutterStartupRetryable $diagnosticFailure)){Move-SgFlutterRetryDiagnostics $out $err;Write-SgWarn 'Flutter debug connection failed during startup; retrying once after verified cleanup.';return Start-SgProjectCore $Config $ProjectPath $RequestedPort -FlutterVisible:$FlutterVisible -RetryingFlutterStartup -FlutterDevice $retryFlutterDevice -FlutterDeviceId $FlutterDeviceId -FlutterMode $FlutterMode -FlutterEnvironment $FlutterEnvironment}
    }
    if($kind-eq'obsidian-plugin'){
        if($entryData.status-eq'running'){Write-SgInfo "$($entry.name) running: artifacts copied to $($entryData.obsidianPluginPath); Obsidian load validation is unavailable."}
    }elseif($kind-eq'browser-extension'){
        Write-SgInfo "$($entry.name) $($entryData.status): Manifest V3 build ready in $(Get-SgBrowserExtensionUnpackedDirectory $entry.path)"
        Write-SgInfo "Next: run s open -ProjectPath `"$($entry.path)`" to open Chrome extension tools."
    }elseif($kind-eq'flutter-web' -and $settings.FlutterDevice -in @('windows','android')){
        Write-SgInfo "$($entry.name) $($entryData.status): managed Flutter $($settings.FlutterDevice) app ($resolvedFlutterMode mode$(if ($resolvedFlutterEnvironment -eq 'prd') { ', PRODUCTION backend' }))"
    }elseif($tauriAndroid){
        Write-SgInfo "$($entry.name) $($entryData.status): Tauri Android app on $($tauriAndroid.Serial), frontend http://127.0.0.1:$port via adb reverse$(if ($frontendMode -eq 'shared') { " (shared with the $frontendOwner target)" })"
    }elseif($frontendMode -eq 'shared'){
        Write-SgInfo "$($entry.name) $($entryData.status): Tauri $target app on the shared frontend http://127.0.0.1:$port of the $frontendOwner target"
    }else{Write-SgInfo "$($entry.name) $($entryData.status): http://127.0.0.1:$port"}
    $others = @(Get-SgEntrySessions (@((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $entry.path }) | Select-Object -First 1) | Where-Object { [string]$_.target -ne $target -and [string]$_.status -in @('starting','running') })
    if ($others.Count -gt 0) { Write-SgInfo ("Other active targets: " + (@($others | ForEach-Object { "$([string]$_.target) $(Get-SgSessionPortLabel $_)" }) -join ', ')) }
    return $entryData
}

function Stop-SgProcessTree([int]$RootPid) {
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $ids = New-Object System.Collections.Generic.List[int]
    $visited = New-Object 'System.Collections.Generic.HashSet[int]'
    function Add-ProcessPostOrder([int]$Parent) {
        if(-not$visited.Add($Parent)){return}
        foreach($child in @($all|Where-Object{$_.ParentProcessId-eq$Parent})){Add-ProcessPostOrder ([int]$child.ProcessId)}
        [void]$ids.Add($Parent)
    }
    Add-ProcessPostOrder $RootPid
    # $PID is read-only: the loop variable must not be named $pid.
    foreach ($treePid in @($ids)) { Stop-Process -Id $treePid -Force -ErrorAction SilentlyContinue }
}

function Get-SgTauriWindowsExecutablePaths([object]$Entry) {
    if (-not $Entry -or [string]$Entry.kind -ne 'tauri' -or (Get-SgEntryDevice $Entry) -ne 'windows') { return @() }
    $projectPath = [IO.Path]::GetFullPath($(if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } else { [string]$Entry.path }))
    $manifestPath = Join-Path $projectPath 'src-tauri\Cargo.toml'
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw "Cannot verify the Tauri Windows executable without $manifestPath." }
    $manifest = [IO.File]::ReadAllText($manifestPath).TrimStart([char]0xFEFF)
    $package = [regex]::Match($manifest, '(?ms)^\[package\]\s*(?<body>.*?)(?=^\[|\z)')
    $packageName = if ($package.Success) { [regex]::Match($package.Groups['body'].Value, '(?m)^\s*name\s*=\s*"([^"]+)"\s*(?:#.*)?$') } else { $null }
    if (-not $packageName -or -not $packageName.Success) { throw "Cannot resolve the Tauri Cargo binary name from $manifestPath." }
    $targetDirectory = Join-Path $projectPath 'src-tauri\target\debug'
    $binaryName = $packageName.Groups[1].Value.Replace('-', '_')
    return ,([IO.Path]::GetFullPath((Join-Path $targetDirectory ($binaryName + '.exe'))))
}

function Get-SgOwnedTauriWindowsPids([object]$Entry) {
    $expectedPaths = @(Get-SgTauriWindowsExecutablePaths $Entry)
    if ($expectedPaths.Count -eq 0) { return @() }
    $owned = New-Object 'System.Collections.Generic.List[int]'
    foreach ($process in @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,ExecutablePath -ErrorAction SilentlyContinue)) {
        if ([string]::IsNullOrWhiteSpace([string]$process.ExecutablePath)) { continue }
        try { $actualPath = [IO.Path]::GetFullPath([string]$process.ExecutablePath) } catch { continue }
        if (@($expectedPaths | Where-Object { $actualPath.Equals([string]$_, [StringComparison]::OrdinalIgnoreCase) }).Count -gt 0) { [void]$owned.Add([int]$process.ProcessId) }
    }
    return @($owned | Sort-Object -Unique)
}

function Stop-SgOwnedTauriWindows([object]$Entry) {
    $ownedPids = @(Get-SgOwnedTauriWindowsPids $Entry)
    foreach ($ownedPid in $ownedPids) { Stop-SgProcessTree $ownedPid }
    return $ownedPids.Count -gt 0
}

# Every process whose command line names this session's private launch directory (the supervisor and
# the browser profile inside it) belongs to the session, even after the registered host died.
function Get-SgOwnedFlutterLaunchPids([object]$Entry) {
    if (-not $Entry -or $Entry.kind -ne 'flutter-web' -or -not $Entry.PSObject.Properties['flutterLaunchDirectory'] -or [string]::IsNullOrWhiteSpace([string]$Entry.flutterLaunchDirectory)) { return @() }
    $launch = [IO.Path]::GetFullPath([string]$Entry.flutterLaunchDirectory).TrimEnd('\','/')
    if ((Split-Path $launch -Leaf) -notmatch '^[a-f0-9]{32}$') { return @() }
    $launchPattern = '(?i)' + [regex]::Escape($launch) + '(?:[\\/"''\s]|$)'
    $owned = @()
    foreach ($process in @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)) {
        if ([int]$process.ProcessId -eq $PID) { continue }
        if ([string]$process.CommandLine -match $launchPattern) { $owned += [int]$process.ProcessId }
    }
    return @($owned | Sort-Object -Unique)
}

function Stop-SgOwnedFlutterLaunch([object]$Entry) {
    $ownedPids = @(Get-SgOwnedFlutterLaunchPids $Entry)
    foreach ($ownedPid in $ownedPids) { Stop-SgProcessTree $ownedPid }
    return $ownedPids.Count -gt 0
}

function Get-SgOwnedFlutterListenerPids([object]$Entry) {
    if (-not $Entry -or $Entry.kind -ne 'flutter-web' -or [int]$Entry.port -le 0) { return @() }
    if (-not (Test-SgTcpPortListening ([int]$Entry.port))) { return @() }
    $listeners = @(Get-SgReconcilePassListeners ([int]$Entry.port))
    if ($listeners.Count -eq 0) { return @() }

    $projectPath = [IO.Path]::GetFullPath($(if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } else { [string]$Entry.path })).TrimEnd('\','/').ToLowerInvariant()
    $projectPattern = [regex]::Escape($projectPath) + '(?:[\\/"''\s]|$)'
    $signature = if ($Entry.PSObject.Properties['commandSignature']) { ([string]$Entry.commandSignature).ToLowerInvariant() } else { '' }
    $managedPaths=@();foreach($property in @('browserProfilePath','flutterLaunchDirectory')){if($Entry.PSObject.Properties[$property]-and$Entry.$property){$managedPaths+=[IO.Path]::GetFullPath([string]$Entry.$property).TrimEnd('\','/').ToLowerInvariant()}}
    $managedPatterns=@($managedPaths|ForEach-Object{'(?i)(?:^|[\s"''])'+[regex]::Escape($_)+'(?:[\s"'']|$)'})
    $processes = @(Get-SgReconcilePassProcesses)
    $byId = @{}
    foreach ($process in $processes) { $byId[[int]$process.ProcessId] = $process }

    $owned = @()
    foreach ($listener in $listeners) {
        $listenerPid = [int]$listener.OwningProcess
        if(-not$byId.ContainsKey($listenerPid)-or-not$Entry.PSObject.Properties['flutterSdkRoot']-or-not$Entry.flutterSdkRoot-or$managedPatterns.Count-eq0){continue}
        $process=$byId[$listenerPid]
        try{$executable=[IO.Path]::GetFullPath([string]$process.ExecutablePath);$sdkDartRoot=[IO.Path]::GetFullPath((Join-Path ([string]$Entry.flutterSdkRoot) 'bin\cache\dart-sdk\bin'));$allowedExecutables=@([IO.Path]::GetFullPath((Join-Path $sdkDartRoot 'dart.exe')),[IO.Path]::GetFullPath((Join-Path $sdkDartRoot 'dartvm.exe')))}catch{continue}
        $executableAllowed=@($allowedExecutables|Where-Object{$executable.Equals($_,[StringComparison]::OrdinalIgnoreCase)}).Count-eq 1
        if(-not$executableAllowed){continue}
        $commandLine=[string]$process.CommandLine;$managedEvidence=$false;foreach($managedPattern in $managedPatterns){if($commandLine-match$managedPattern){$managedEvidence=$true;break}}
        if($managedEvidence){$owned+=$listenerPid}
    }
    return @($owned | Sort-Object -Unique)
}

function Stop-SgOwnedFlutterListener([object]$Entry) {
    $ownedPids = @(Get-SgOwnedFlutterListenerPids $Entry)
    foreach ($ownedPid in $ownedPids) { Stop-SgProcessTree $ownedPid }
    return $ownedPids.Count -gt 0
}

function Get-SgOwnedFlutterBrowserPids([object]$Entry) {
    if (-not $Entry -or $Entry.kind -ne 'flutter-web' -or -not $Entry.PSObject.Properties['browserProfilePath'] -or [string]::IsNullOrWhiteSpace([string]$Entry.browserProfilePath)) { return @() }
    $profile = [IO.Path]::GetFullPath([string]$Entry.browserProfilePath).TrimEnd('\','/')
    $profilePattern = '(?i)(?:^|\s)--user-data-dir=(?:"' + [regex]::Escape($profile) + '"|' + [regex]::Escape($profile) + ')(?:\s|$)'
    $owned = @()
    foreach ($process in @(Get-SgReconcilePassProcesses)) {
        $executable = [string]$process.ExecutablePath
        $commandLine = [string]$process.CommandLine
        if ($executable -notmatch '(?i)(?:chrome|msedge)\.exe$') { continue }
        if ($commandLine -match $profilePattern) { $owned += [int]$process.ProcessId }
    }
    return @($owned | Sort-Object -Unique)
}

function Stop-SgOwnedFlutterBrowser([object]$Entry) {
    $ownedPids = @(Get-SgOwnedFlutterBrowserPids $Entry)
    foreach ($ownedPid in $ownedPids) { Stop-SgProcessTree $ownedPid }
    return $ownedPids.Count -gt 0
}

# A shared session's port belongs to the target that serves the frontend; it is never this session's service.
function Get-SgSessionServicePort([object]$Entry) {
    if ([string](Get-SgOptionalValue $Entry 'portRole') -in @('shared','none') -or [string](Get-SgOptionalValue $Entry 'frontendMode') -eq 'shared') { return 0 }
    return $(if ($Entry.PSObject.Properties['port']) { [int]$Entry.port } else { 0 })
}

function Wait-SgManagedExtinction([object]$Entry, [int]$TimeoutSeconds = 8, [int]$ServicePort = -1) {
    $deadline = (Get-Date).AddSeconds([Math]::Max(0, $TimeoutSeconds))
    $entryPort = if ($ServicePort -ge 0) { $ServicePort } else { Get-SgSessionServicePort $Entry }
    do {
        $identityGone = -not (Test-SgProcessIdentity $Entry)
        $serviceGone = $entryPort -le 0 -or (Test-SgPortAvailable $entryPort)
        $nativeGone=$Entry.kind-ne'flutter-web'-or@(Get-SgOwnedFlutterNativePids $Entry).Count-eq0
        # A Flutter session is stopped only once its supervisor tree and browser profile are gone too.
        $launchGone=$Entry.kind-ne'flutter-web'-or(@(Get-SgOwnedFlutterLaunchPids $Entry).Count-eq0-and@(Get-SgOwnedFlutterBrowserPids $Entry).Count-eq0)
        $tauriGone=$Entry.kind-ne'tauri'-or(Get-SgEntryDevice $Entry)-ne'windows'-or@(Get-SgOwnedTauriWindowsPids $Entry).Count-eq0
        if ($identityGone -and $serviceGone -and $nativeGone -and $launchGone -and $tauriGone) { return $true }
        if ((Get-Date) -ge $deadline) { return $false }
        Start-Sleep -Milliseconds 100
    } while ($true)
}

function Stop-SgSessionCore([object]$Config, [object]$Entry, [object]$Session, [string]$Reason = 'stopped') {
    $path = [string]$Entry.path
    $target = [string]$Session.target
    # PowerShell names are case-insensitive: $entry below replaces the $Entry parameter, so keep the surface.
    $surface = $Entry
    $entry = Get-SgSessionView $Entry $Session
    $label = "$($entry.name) [$target]"
    $entryPort = Get-SgSessionServicePort $entry
    # A port now served by another live target of this surface (e.g. web-server replacing a dead chrome
    # session) is not this session's service: neither its listener nor its release is checked here.
    if ($entryPort -gt 0 -and @(Get-SgLiveSessions $surface | Where-Object { [string]$_.target -ne $target -and [int](Get-SgOptionalValue $_ 'port') -eq $entryPort }).Count -gt 0) { $entryPort = 0 }
    $stopListener = { if ($entryPort -gt 0) { Stop-SgOwnedFlutterListener $entry } else { $false } }
    $alreadyStopped = $entry.status -eq 'stopped' -and [int]$entry.pid -le 0
    $cleanedFlutterArtifacts=$false
    if($entry.kind -eq 'flutter-web' -and $alreadyStopped){Copy-SgFlutterSessionDiagnostics $entry;try{$cleanedFlutterArtifacts=[bool](Remove-SgFlutterLaunchArtifacts $Config $entry)}catch{Write-SgWarn "Flutter launch cleanup pending: $($_.Exception.Message)"}}
    $stoppedBySupervisor=$false
    if($entry.kind -eq 'flutter-web' -and $entry.PSObject.Properties['flutterLaunchDirectory'] -and $entry.flutterLaunchDirectory -and (Test-SgProcessIdentity $entry)){try{[void](Invoke-SgFlutterSupervisorCommand $entry 'stop' 8);$stoppedBySupervisor=$true}catch{Write-SgWarn "Flutter supervisor stop fallback: $($_.Exception.Message)"}}
    # A supervisor that did not acknowledge stop (or outlived its registered host) is killed with its whole tree.
    $stoppedFlutterLaunch = if ($stoppedBySupervisor) { $false } else { Stop-SgOwnedFlutterLaunch $entry }
    $stoppedFlutterListener = (& $stopListener)
    $stoppedFlutterBrowser = Stop-SgOwnedFlutterBrowser $entry
    $stoppedFlutterNative = Stop-SgOwnedFlutterNative $entry
    $stoppedTauriWindows = Stop-SgOwnedTauriWindows $entry
    $noRuntimeWork = $alreadyStopped -and -not $cleanedFlutterArtifacts -and -not $stoppedBySupervisor -and -not $stoppedFlutterLaunch -and -not $stoppedFlutterListener -and -not $stoppedFlutterBrowser -and -not $stoppedFlutterNative -and -not $stoppedTauriWindows
    if ((Test-Path -LiteralPath $path -PathType Container) -and -not (Test-SgProjectCatalogEntry $entry)) { Clear-SgProjectCatalogCache $Config; throw "Project surface no longer matches its registered manifest: $path" }
    $stopped = $cleanedFlutterArtifacts -or $stoppedBySupervisor -or $stoppedFlutterLaunch -or $stoppedFlutterListener -or $stoppedFlutterBrowser -or $stoppedFlutterNative -or $stoppedTauriWindows
    $identityLive = Test-SgProcessIdentity $entry
    $serviceLive = $entryPort -gt 0 -and -not (Test-SgPortAvailable $entryPort)
    if (($identityLive -or $serviceLive) -and $entry.PSObject.Properties['jobName'] -and $entry.jobName) {
        if (Stop-SgManagedJob $entry) { $stopped = $true }
        else {
            # The job is gone (a supervisor that acknowledged stop closes it while its port drains, or the
            # session predates the current runtime). Only verified processes are terminated here; the
            # extinction proof below still refuses to mark the session stopped if anything survives.
            # After an acknowledged stop (or with the recorded process already dead) a vanished job is the normal
            # end of the session: give it a short bound to finish and warn/force only if something verified survives.
            $settled = ($stoppedBySupervisor -or -not $identityLive) -and (Wait-SgManagedExtinction $entry 3 $entryPort)
            if (-not $settled) {
                Write-SgWarn "Managed process job is unavailable for $label; falling back to the verified forced stop."
                if ($entry.kind -eq 'flutter-web') { [void](Stop-SgOwnedFlutterLaunch $entry); [void]((& $stopListener)); [void](Stop-SgOwnedFlutterBrowser $entry); [void](Stop-SgOwnedFlutterNative $entry) }
                if (Test-SgProcessIdentity $entry) { Stop-SgProcessTree ([int]$entry.pid) }
            }
            $stopped = $true
        }
    } elseif ($identityLive) {
        Stop-SgProcessTree ([int]$entry.pid)
        $stopped = $true
    } elseif (-not $stoppedBySupervisor -and -not $stoppedFlutterLaunch -and -not $stoppedFlutterListener -and -not $stoppedFlutterBrowser -and -not $stoppedFlutterNative -and [int]$entry.pid -gt 0) {
        Write-SgWarn "Stale or unverified process for $label; no process was terminated."
    }
    if (-not (Wait-SgManagedExtinction $entry 8 $entryPort)) {
        # An acknowledged stop that still leaves session processes behind gets one forced pass before refusing.
        if ($entry.kind -eq 'flutter-web') {
            [void](Stop-SgOwnedFlutterLaunch $entry); [void](Stop-SgOwnedFlutterBrowser $entry); [void]((& $stopListener)); [void](Stop-SgOwnedFlutterNative $entry)
            $jobStopped = $entry.PSObject.Properties['jobName'] -and $entry.jobName -and (Stop-SgManagedJob $entry)
            if (-not $jobStopped -and (Test-SgProcessIdentity $entry)) { Stop-SgProcessTree ([int]$entry.pid) }
            $stopped = $true
        } elseif ($entry.kind -eq 'tauri' -and (Get-SgEntryDevice $entry) -eq 'windows') {
            [void](Stop-SgOwnedTauriWindows $entry)
            $stopped = $true
        }
        if (-not (Wait-SgManagedExtinction $entry 8 $entryPort)) { throw "Could not prove process and service extinction for $label; registry state was preserved." }
    }
    # A shared-frontend session has no service port of its own, but its phone still reverses the frontend port.
    if ($entry.kind -eq 'tauri' -and $target -eq 'android' -and -not $alreadyStopped) { Stop-SgTauriAndroidLink $entry ([int](Get-SgOptionalValue $entry 'port')) }
    if ($entry.kind -eq 'flutter-web' -and -not $alreadyStopped -and (Get-SgEntryDevice $entry) -eq 'android') {
        $appPath = if (Get-SgOptionalValue $entry 'launchPath') { [string]$entry.launchPath } else { $path }
        if (-not (Wait-SgFlutterAndroidAppStopped $entry $appPath)) { Write-SgWarn "The Android app of $label is still running on the device after force-stop; the next start may see it finish mid-build." }
        $serial = [string](Get-SgOptionalValue $entry 'flutterDeviceId')
        $reversePorts = @(Get-SgOptionalValue $entry 'adbReversePorts' | Where-Object { [int]$_ -gt 0 })
        if ($serial -and $reversePorts.Count -gt 0) {
            try { $adb = Get-SgAdbPath; foreach ($port in $reversePorts) { [void](Invoke-SgFlutterAndroidTool $adb @('-s',$serial,'reverse','--remove',"tcp:$([int]$port)") 15) } }
            catch { Write-SgWarn "adb reverse cleanup skipped on ${serial}: $($_.Exception.Message)" }
        }
    }
    Invoke-SgRegistryMutation $Config {
        param($data)
        $found = @($data.projects | Where-Object { $_.path -eq $path })[0]
        $foundSession = if ($found) { Get-SgEntrySession $found $target } else { $null }
        if (-not $foundSession) { return }
        # A newer launch of this target may own the record by now; it is never marked stopped.
        if (([int]$foundSession.pid -gt 0 -and [int]$foundSession.pid -ne [int]$entry.pid) -or ((Get-SgOptionalValue $foundSession 'reservationToken') -and [string]$foundSession.reservationToken -ne [string](Get-SgOptionalValue $entry 'reservationToken'))) { return }
        foreach ($pair in @(@('status','stopped'),@('pid',0),@('startTimeUtc',$null),@('lastError',$null),@('reservationToken',$null),@('reservationTimeUtc',$null),@('reservationOwner',$null))) {
            $foundSession | Add-Member -NotePropertyName $pair[0] -NotePropertyValue $pair[1] -Force
        }
        if ($found.kind -eq 'flutter-web') { $foundSession | Add-Member -NotePropertyName flutterStartupState -NotePropertyValue 'stopped' -Force; Set-SgFlutterDebugEndpoints $foundSession $null }
        if (-not $alreadyStopped) {
            $foundSession | Add-Member -NotePropertyName stoppedAtUtc -NotePropertyValue ([DateTime]::UtcNow.ToString('o')) -Force
            $foundSession | Add-Member -NotePropertyName lastEvent -NotePropertyValue $Reason -Force
        }
    } | Out-Null
    if ($noRuntimeWork) { return $false }
    if($entry.kind -eq 'flutter-web'){Copy-SgFlutterSessionDiagnostics $entry;try{[void](Remove-SgFlutterLaunchArtifacts $Config $entry)}catch{Write-SgWarn "Flutter launch cleanup pending: $($_.Exception.Message)"}}
    return $stopped
}

# Stops one target (and the targets attached to its frontend) or, without -Target, every target of the surface.
function Stop-SgProjectCore([object]$Config, [string]$ProjectPath, [switch]$PreserveBackend, [string]$Target = '', [string]$Reason = '') {
    $path = ConvertTo-SgCanonicalPath $ProjectPath
    $entry = @((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $path })[0]
    if (-not $entry) { return $false }
    ConvertTo-SgSessionEntry $entry
    $sessions = @(Get-SgEntrySessions $entry)
    if ($sessions.Count -eq 0) {
        if ((Test-Path -LiteralPath $path -PathType Container) -and -not (Test-SgProjectCatalogEntry $entry)) { Clear-SgProjectCatalogCache $Config; throw "Project surface no longer matches its registered manifest: $path" }
        # A surface that never ran has nothing to stop; only a stale surface-level error is cleared.
        if ($entry.PSObject.Properties['lastError'] -and $entry.lastError) {
            Invoke-SgRegistryMutation $Config {
                param($data)
                $found = @($data.projects | Where-Object { $_.path -eq $path })[0]
                if ($found -and $found.PSObject.Properties['lastError']) { $found.lastError = $null }
            } | Out-Null
        }
        return $false
    }
    if ($Target) {
        $selected = @($sessions | Where-Object { [string]$_.target -eq $Target })
        if ($selected.Count -eq 0) { Write-SgInfo "$($entry.name) has no $Target session."; return $false }
        $dependents = @(Get-SgSessionDependents $entry $Target | Where-Object { Test-SgSessionLive $entry $_ })
        foreach ($dependent in $dependents) {
            Write-SgWarn "Stopping the $([string]$dependent.target) target too: it runs on the frontend of the $Target target. Start it again with s start -ProjectPath `"$path`" -TauriDevice $([string]$dependent.target)."
        }
        $ordered = @($dependents) + @($selected)
    } else {
        # Attached targets stop before the target that serves their frontend.
        $ordered = @($sessions | Sort-Object -Property @{Expression={ if (Get-SgOptionalValue $_ 'frontendOwner') { 0 } else { 1 } }})
    }
    $stoppedAny = $false
    foreach ($session in $ordered) {
        $sessionReason = if ($Target -and [string]$session.target -ne $Target) { "stopped with the frontend of the $Target target" } elseif ($Reason) { $Reason } else { 'stopped' }
        if (Stop-SgSessionCore $Config $entry $session $sessionReason) { $stoppedAny = $true }
    }
    # The surface backend stops with its last live target.
    if (-not $PreserveBackend -and $entry.PSObject.Properties['backend'] -and $entry.backend) {
        $current = @((Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $path })[0]
        if ($current -and @(Get-SgLiveSessions $current).Count -eq 0) {
            Stop-SgBackend $entry.backend
            Invoke-SgRegistryMutation $Config {
                param($data)
                $found = @($data.projects | Where-Object { $_.path -eq $path })[0]
                if ($found -and $found.PSObject.Properties['backend'] -and $found.backend) { $found.backend.status = 'stopped' }
            } | Out-Null
        }
    }
    return $stoppedAny
}

function Open-SgProject([object]$Config, [object]$Entry) {
    if (-not $Entry) { throw 'No registered project was selected.' }
    if ([string]$Entry.kind -eq 'obsidian-plugin') {
        $state = if ($Entry.PSObject.Properties['surfaceState'] -and $Entry.surfaceState) { [string]$Entry.surfaceState } else { 'detected' }
        $validation = if ($Entry.PSObject.Properties['validationState'] -and $Entry.validationState) { [string]$Entry.validationState } else { 'validation-unavailable' }
        Write-SgInfo "Obsidian plugin $state | $validation. Use s obsidian-lab -ProjectPath `"$([string]$Entry.path)`" for isolated load validation."
        return $Entry
    }
    if ($Entry.status -notin @('starting','running') -or [int]$Entry.port -le 0) {
        $name = if ($Entry.PSObject.Properties['name'] -and $Entry.name) { [string]$Entry.name } else { 'This project' }
        $path = if ($Entry.PSObject.Properties['path'] -and $Entry.path) { [string]$Entry.path } else { '<path>' }
        $experience = Get-SgProjectExperience ([string]$Entry.kind) ([int]$Entry.port) (Get-SgEntryDevice $Entry)
        throw "$name is $($Entry.status) ($($experience.Label)). Run s start -ProjectPath `"$path`" before Open / load project."
    }
    if ($Entry.kind -eq 'browser-extension') {
        $projectPath = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } else { [string]$Entry.path }
        $output = @(Get-SgBrowserExtensionManifestPaths $projectPath | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | ForEach-Object { Split-Path -Parent $_ }) | Select-Object -First 1
        if (-not $output) { throw 'The browser extension has no generated unpacked directory. Wait for the Chrome development build to finish.' }
        $browser = Get-SgExtensionManagerBrowser
        if ($browser) { Start-Process -FilePath $browser.ExecutablePath -ArgumentList $browser.ExtensionsUrl }
        else { Write-SgWarn 'No Chrome, Edge or Vivaldi installation was found; open the browser extensions page yourself.' }
        Start-Process $output
        $managerUrl = if ($browser) { $browser.ExtensionsUrl } else { 'chrome://extensions' }
        Write-SgInfo "Extension tools opened: $managerUrl and $output"
        Write-SgInfo '1. Enable Developer mode in the browser.'
        Write-SgInfo '2. Choose Load unpacked.'
        Write-SgInfo "3. Select $output. ShipGlows never installs the extension automatically in your personal Chrome profile."
        return $Entry
    }
    if ($Entry.kind -eq 'flutter-web' -and $Entry.PSObject.Properties['flutterHeadless'] -and [bool]$Entry.flutterHeadless) {
        $port = [int]$Entry.port
        [void](Invoke-SgFlutterSupervisorCommand $Entry 'open' 8)
        $deadline=(Get-Date).AddSeconds(8);while((Get-Date)-lt $deadline -and (Test-SgProcessIdentity $Entry)){Start-Sleep -Milliseconds 200}
        if(Test-SgProcessIdentity $Entry){throw 'Flutter supervisor did not stop after open; visible relaunch was refused.'}
        [void](Stop-SgOwnedFlutterListener $Entry);[void](Stop-SgOwnedFlutterBrowser $Entry)
        if(-not(Wait-SgFlutterOwnedExtinction $Entry 8)){throw 'Owned Flutter processes remain after open; visible relaunch was refused.'}
        [void](Remove-SgFlutterLaunchArtifacts $Config $Entry)
        return Start-SgProject $Config ([string]$Entry.path) $port -FlutterVisible -FlutterDevice 'chrome'
    }
    if ($Entry.kind -eq 'flutter-web' -and $Entry.PSObject.Properties['flutterDevice'] -and $Entry.flutterDevice -eq 'chrome') {
        Write-SgInfo 'Flutter is already running in its managed visible Chrome session.'
        return $Entry
    }
    if ($Entry.kind -eq 'flutter-web' -and $Entry.PSObject.Properties['flutterDevice'] -and $Entry.flutterDevice -eq 'windows') {
        Write-SgInfo 'Flutter is already running in its managed Windows app session.'
        return $Entry
    }
    if ($Entry.kind -eq 'flutter-web' -and $Entry.PSObject.Properties['flutterDevice'] -and $Entry.flutterDevice -eq 'android') {
        Restore-SgAndroidReverse ([string](Get-SgOptionalValue $Entry 'flutterDeviceId')) @(Get-SgFlutterSessionReversePorts $Entry) "s restart -ProjectPath `"$([string]$Entry.path)`" -FlutterDevice android"
        Write-SgInfo 'Flutter is already running in its managed Android app session.'
        return $Entry
    }
    if ($Entry.kind -eq 'tauri' -and (Get-SgEntryDevice $Entry) -eq 'android') {
        Restore-SgTauriAndroidLink $Entry
        return $Entry
    }
    Start-Process "http://127.0.0.1:$([int]$Entry.port)"
    return $Entry
}

function Unregister-SgProject([object]$Config, [string]$ProjectPath) {
    # A surface whose folder vanished or whose manifest moved (git mv, deletion) can still be unregistered.
    $path = ConvertTo-SgCanonicalPath $ProjectPath -AllowMissing
    $entry = (Read-SgRegistry $Config).projects | Where-Object { $_.path -eq $path } | Select-Object -First 1
    if (-not $entry) { throw "Project is not registered: $path" }
    # A stale surface is exactly what `s refresh` lists as missing: it is removed
    # without a manifest check; the live-session safeguard below still applies.
    $missing = Test-SgProjectSurfaceMissing $entry
    $liveTargets = @(Get-SgLiveSessions $entry | ForEach-Object { [string]$_.target })
    if ($liveTargets.Count -gt 0) { throw "Project is still running: $($entry.name) [$($liveTargets -join ', ')]. Stop it before unregistering." }
    # Ports are reserved by registry entries, so removing the entry releases its port.
    Invoke-SgRegistryMutation $Config {
        param($data)
        $data.projects = @($data.projects | Where-Object { $_.path -ne $path })
    } | Out-Null
    Clear-SgProjectCatalogCache $Config
    if ($missing) { Write-SgInfo "Unregistered missing project surface: $path" } else { Write-SgInfo "Unregistered project without deleting its files: $path" }
}

function Unregister-SgMissingProjects([object]$Config) {
    $missing = @(Get-SgMissingProjects $Config)
    if ($missing.Count -eq 0) { Write-SgInfo 'No missing project surface is registered.'; return }
    foreach ($entry in $missing) {
        try { Unregister-SgProject $Config ([string]$entry.path) } catch { Write-SgWarn $_.Exception.Message }
    }
}

function Show-SgDashboard([object]$Config) {
    $registry = Reconcile-SgRegistry $Config
    Write-Host ''; Write-Host 'ShipGlows DevServer Windows' -ForegroundColor Yellow; Write-Host '============================' -ForegroundColor Yellow
    $items = @($registry.projects)
    if ($items.Count -eq 0) { Write-Host 'No registered projects.'; return }
    $index = 1
    foreach ($entry in $items) { Write-Host ("[{0}] {1}  {2}  {3}  {4}" -f $index,$entry.status,$entry.kind,$entry.port,$entry.path); $index++ }
}

. (Join-Path $PSScriptRoot 'ShipGlows.Backend.ps1')

$script:SgErrorSpecTable = @{
    'INVALID_PARAM'       = @{ Message='Invalid command arguments or parameters.'; Recoverable=$true;  ReplaySafe=$true;  Sysexit=64; Recovery='Inspect `s schema` and correct the parameters.' }
    'UNSUPPORTED_COMMAND' = @{ Message='Unknown or unsupported command or shortcut.'; Recoverable=$true; ReplaySafe=$true;  Sysexit=64; Recovery='Run `s help` or `s schema` to list supported commands.' }
    'APPROVAL_REQUIRED'   = @{ Message='Interactive console confirmation is required.'; Recoverable=$true; ReplaySafe=$true; Sysexit=77; Recovery='Run in an interactive console to confirm.' }
    'NOT_FOUND'           = @{ Message='Requested project or resource was not found.'; Recoverable=$false; ReplaySafe=$true; Sysexit=65; Recovery='Register the project or verify the path via `s status`.' }
    'NOT_SUPPORTED'       = @{ Message='Operation is not supported on this target.'; Recoverable=$false; ReplaySafe=$true; Sysexit=69; Recovery='Check `s schema` for supported targets.' }
    'UNAVAILABLE'         = @{ Message='Required service or runtime is unavailable.'; Recoverable=$true; ReplaySafe=$true; Sysexit=69; Recovery='Inspect logs or run `s doctor`.' }
    'RESOURCE_BUSY'       = @{ Message='Registry lock or resource is busy.'; Recoverable=$true; ReplaySafe=$true; Sysexit=75; Recovery='Wait briefly or inspect lock holder with `s doctor`.' }
    'OPERATION_TIMEOUT'   = @{ Message='Operation timed out.'; Recoverable=$false; ReplaySafe=$false; Sysexit=75; Recovery='Check live state with `s status` before retrying.' }
    'REFUSED'             = @{ Message='Operation refused by safety guard.'; Recoverable=$false; ReplaySafe=$true; Sysexit=65; Recovery='Resolve the condition described in the error message.' }
    'LOCAL_IO_ERROR'      = @{ Message='Local file or registry operation failed.'; Recoverable=$false; ReplaySafe=$true; Sysexit=74; Recovery='Check local disk space and permissions.' }
    'INTERNAL_ERROR'      = @{ Message='Unexpected DevServer error.'; Recoverable=$false; ReplaySafe=$false; Sysexit=70; Recovery='Inspect DevServer diagnostics.' }
}

function Protect-SgSecretValue([object]$Value, [string]$KeyName = '', [int]$Depth = 0) {
    if ($null -eq $Value -or $Value -is [bool] -or $Value -is [int] -or $Value -is [long] -or $Value -is [double] -or $Value -is [decimal]) { return $Value }
    if ($Depth -gt 32) { return '[REDACTED]' }
    if ($KeyName -and $KeyName -notin @('schema_version','max_tokens','token_expires_in','reservationToken') -and $KeyName -match '(?i)(api[-_]?key|authorization|cookie|credential|password|passwd|private_key|secret|stoken|token)') {
        return '[REDACTED]'
    }
    if ($Value -is [string]) { return (Protect-SgDiagnosticText $Value) }
    if ($Value -is [Collections.IDictionary]) {
        $copy = [ordered]@{}
        foreach ($entryKey in @($Value.Keys)) {
            $kStr = [string]$entryKey
            $copy[$kStr] = Protect-SgSecretValue $Value[$entryKey] $kStr ($Depth + 1)
        }
        return $copy
    }
    if ($Value -is [Collections.IEnumerable] -and $Value -isnot [string]) {
        $items = @()
        foreach ($item in $Value) { $items += ,(Protect-SgSecretValue $item '' ($Depth + 1)) }
        return $items
    }
    if ($Value.PSObject -and $Value.PSObject.Properties) {
        $props = @($Value.PSObject.Properties | Where-Object { $_.MemberType -in @('NoteProperty','Property') })
        if ($props.Count -gt 0) {
            $copy = [ordered]@{}
            foreach ($prop in $props) {
                $copy[[string]$prop.Name] = Protect-SgSecretValue $prop.Value ([string]$prop.Name) ($Depth + 1)
            }
            return $copy
        }
    }
    return (Protect-SgDiagnosticText ([string]$Value))
}

function Get-SgDevServerErrorCode([string]$Message, [string]$Action = '') {
    $lower = if ($Message) { $Message.ToLowerInvariant() } else { '' }
    if ($lower -match 'unknown windows shortcut') { return 'UNSUPPORTED_COMMAND' }
    if ($lower -match 'usage:|must be|required|cannot be combined|unexpected argument') {
        if ($lower -match 'interactive console|explicit confirmation') { return 'APPROVAL_REQUIRED' }
        return 'INVALID_PARAM'
    }
    if ($lower -match 'not registered|does not exist|not found|has no .* session') { return 'NOT_FOUND' }
    if ($lower -match 'registry lock|busy|still running') { return 'RESOURCE_BUSY' }
    if ($lower -match 'timed out|timeout') { return 'OPERATION_TIMEOUT' }
    if ($lower -match 'unavailable|failed|could not') { return 'UNAVAILABLE' }
    return 'REFUSED'
}

function Resolve-SgSysexitCode([bool]$Ok, [string]$ErrorCode = '', [string]$Mode = 'default') {
    if ($Ok) { return 0 }
    if ($Mode -ne 'sysexits') { return 1 }
    if ($ErrorCode -and $script:SgErrorSpecTable.ContainsKey($ErrorCode)) {
        return [int]$script:SgErrorSpecTable[$ErrorCode].Sysexit
    }
    return 70
}

function ConvertTo-SgSuccessEnvelope([string]$Command, [object]$Data, [string[]]$NextActions = @(), [string[]]$OperatorActions = @()) {
    return [ordered]@{
        ok             = $true
        schema_version = '1.0'
        command        = $Command
        data           = (Protect-SgSecretValue $Data)
        pagination     = $null
        error          = $null
        hints          = [ordered]@{
            next_actions     = @($NextActions | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { Protect-SgDiagnosticText $_ })
            operator_actions = @($OperatorActions | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { Protect-SgDiagnosticText $_ })
        }
    }
}

function ConvertTo-SgErrorEnvelope([string]$Command, [string]$Code, [string]$Message, [string[]]$NextActions = @(), [string[]]$OperatorActions = @(), [bool]$OutcomeUnknown = $false, [bool]$ReplaySafe = $true) {
    $spec = if ($script:SgErrorSpecTable.ContainsKey($Code)) { $script:SgErrorSpecTable[$Code] } else { $script:SgErrorSpecTable['REFUSED'] }
    $resolvedCode = if ($script:SgErrorSpecTable.ContainsKey($Code)) { $Code } else { 'REFUSED' }
    $deterministic = $resolvedCode -in @('INVALID_PARAM','UNSUPPORTED_COMMAND','NOT_FOUND','NOT_SUPPORTED','REFUSED')
    $effOutcomeUnknown = if ($deterministic) { $false } else { $OutcomeUnknown }
    $effReplaySafe = if ($resolvedCode -eq 'OPERATION_TIMEOUT') { $ReplaySafe } else { [bool]$spec.ReplaySafe }
    return [ordered]@{
        ok             = $false
        schema_version = '1.0'
        command        = $Command
        data           = $null
        pagination     = $null
        error          = [ordered]@{
            code            = $resolvedCode
            message         = (Protect-SgDiagnosticText $(if ([string]::IsNullOrWhiteSpace($Message)) { [string]$spec.Message } else { $Message }))
            recoverable     = [bool]$spec.Recoverable
            recovery_action = [string]$spec.Recovery
            details         = [ordered]@{
                replay_safe     = $effReplaySafe
                outcome_unknown = $effOutcomeUnknown
            }
        }
        hints          = [ordered]@{
            next_actions     = @($NextActions | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { Protect-SgDiagnosticText $_ })
            operator_actions = @($OperatorActions | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { Protect-SgDiagnosticText $_ })
        }
    }
}

function Write-SgEnvelope([object]$Envelope) {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    [Console]::Out.WriteLine(($Envelope | ConvertTo-Json -Depth 12 -Compress))
}

Export-ModuleMember -Function Get-SgRegistryLockState,Get-SgRuntimeProcessReport,Get-SgPortExclusionReport,ConvertFrom-SgDynamicPortOutput,Get-SgDynamicPortRange,Get-SgDynamicPortOverlap,Stop-SgProcessTree,Get-SgEntryDevice,Get-SgEntrySessions,Get-SgEntrySession,Get-SgLiveSessions,Get-SgSessionView,Select-SgPrimarySession,Format-SgSessionStatusLines,Get-SgSessionLogFiles,Get-SgSessionPortLabel,Get-SgSessionMutexName,Invoke-SgNamedMutex,Get-SgDefaultSessionTarget,Write-SgInfo,Write-SgWarn,Write-SgError,Ensure-SgDirectory,ConvertTo-SgCanonicalPath,Get-SgDevConfig,Complete-SgManagedProcessExit,Get-SgCliCapabilityRecords,Write-SgCliCapabilitySnapshot,Read-SgCliCapabilitySnapshot,Get-SgProjectKind,Get-SgProjectExperience,Format-SgProjectStatus,Get-SgProjectDescriptor,Get-SgProjectDescriptors,Get-SgRuntimeSettings,Get-SgObsidianPluginDescriptor,Get-SgObsidianBratArtifactReport,Wait-SgObsidianPluginReady,Sync-SgObsidianPluginArtifacts,Invoke-SgObsidianPluginLab,Resolve-SgObsidianVault,Get-SgBrowserExtensionDescriptor,Get-SgManagedPlaywrightModulePath,Invoke-SgBrowserExtensionLab,Get-SgFlutterAndroidDevices,Resolve-SgFlutterAndroidDevice,Assert-SgFlutterAndroidJdk,Assert-SgFlutterAndroidSdk,Assert-SgFlutterAndroidProject,Get-SgFlutterEndedStatus,Get-SgFlutterAndroidApplicationId,Wait-SgFlutterAndroidAppStopped,Read-SgRegistry,Reconcile-SgRegistry,Register-SgProject,Sync-SgRegisteredProjectEnvironments,Start-SgProject,Stop-SgProject,Open-SgProject,Invoke-SgFlutterSupervisorCommand,Invoke-SgFlutterProjectReload,Install-SgDevShortcut,Get-SgGitCheckoutInfo,Unregister-SgProject,Unregister-SgMissingProjects,Get-SgMissingProjects,Test-SgProjectSurfaceMissing,Show-SgDashboard,Test-SgGitUrl,Test-SgProjectPath,ConvertTo-SgGitHubRepositoryIdentity,Get-SgInstalledGitHubRepositoryIdentities,Select-SgGitHubCloneCandidates,Get-SgFreePort,Test-SgPortAvailable,Reserve-SgProjectPort,Set-SgReservationState,Release-SgProjectPort,Get-SgRunnableIdentity,Get-SgCanonicalSurfaceName,Get-SgDisplayName,Add-SgDiscoveredMetadata,Sync-SgDiscoveredProjectMetadata,Get-SgOwnedFlutterListenerPids,Stop-SgOwnedFlutterListener,Get-SgOwnedFlutterBrowserPids,Stop-SgOwnedFlutterBrowser,Rotate-SgLogFile,Get-SgProjectEnvironmentPath,Write-SgProjectEnvironment,Get-SgProjectEnvironment,Remove-SgLegacyProjectServerState,Get-SgWorkspaceProjectCandidates,Get-SgProjectCatalog,Get-SgProjectCatalogForDisplay,Clear-SgProjectCatalogCache,Resolve-SgProjectCatalogEntry,New-SgProjectChoiceMap
Export-ModuleMember -Function Get-SgCliProjectCatalogPath,Write-SgCliProjectCatalog,Clear-SgProjectCatalogMemoryCache,Test-SgProjectCatalogRefreshRequired,Test-SgInteractiveConsole,Resolve-SgWorkingDirectoryProject,Set-SgStructuredOutput,Protect-SgDiagnosticText,Protect-SgSecretValue,Get-SgDevServerErrorCode,Resolve-SgSysexitCode,ConvertTo-SgSuccessEnvelope,ConvertTo-SgErrorEnvelope,Write-SgEnvelope
