[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Action = 'menu',
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ShortcutPath = @(),
    [string]$ProjectPath = '',
    [string]$PlanDigest = '',
    [switch]$Offline,
    [string]$RepositoryUrl = '',
    [int]$Port = 0,
    [switch]$Json,
    [switch]$Headless,
    [string]$TargetUrl = '',
    [string]$Browser = 'Chromium',
    [string]$InteractionCommand = '',
    [string]$ClickSelector = '',
    [string]$VisualSelector = '',
    [switch]$Screenshot,
    [ValidateSet('','windows','android','chrome','web-server')][string]$FlutterDevice = '',
    [string]$FlutterDeviceId = '',
    [ValidateSet('','debug','profile')][string]$FlutterMode = '',
    [ValidateSet('','dev','prd')][string]$FlutterEnvironment = '',
    [ValidateSet('','dev','prd')][string]$TauriEnvironment = '',
    [ValidateSet('','windows','android')][string]$TauriDevice = '',
    [string]$TauriDeviceId = '',
    [ValidateSet('','own','shared')][string]$Frontend = '',
    [switch]$Replace,
    [switch]$Open,
    [switch]$Full,
    [switch]$Missing,
    [switch]$Unattended,
    [switch]$Envelope,
    [ValidateSet('default','sysexits')][string]$ExitCodes = 'default',
    [ValidateSet('','1','2','3','4','5','6','7','8','9','n','a','r','t','u','0')]
    [string]$InitialMenuSelection = '',
    [string]$MenuSessionRequestPath = '',
    [int]$MenuSessionParentId = 0,
    [long]$MenuSessionParentStartTicks = 0
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if ($PSVersionTable.PSEdition -ne 'Core') {
    [Console]::Error.WriteLine('Run ShipGlows through s.cmd or shipglows-dev.cmd; direct Windows PowerShell execution is only a bootstrap surface.')
    exit 70
}
$managedMarker = $env:SHIPGLOWS_MANAGED_PWSH
$currentHost = [IO.Path]::GetFullPath((Get-Process -Id $PID).Path)
if ([string]::IsNullOrWhiteSpace($managedMarker) -or [IO.Path]::GetFullPath($managedMarker) -ine $currentHost) {
    [Console]::Error.WriteLine('ShipGlows refused an unmanaged PowerShell Core host. Use s.cmd or shipglows-dev.cmd.')
    exit 70
}
$expectedManagedRoot = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows\toolchains\powershell\7.6.5\win-x64')).TrimEnd('\')
if (-not $currentHost.StartsWith($expectedManagedRoot + '\',[StringComparison]::OrdinalIgnoreCase)) {
    [Console]::Error.WriteLine('ShipGlows refused a PowerShell host outside its managed toolchain coordinate.')
    exit 70
}

if ($MenuSessionRequestPath) {
    $MenuSessionRequestPath = [IO.Path]::GetFullPath($MenuSessionRequestPath)
    $menuTemporaryRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
    if ($Action -ne 'menu' -or $InitialMenuSelection -or $MenuSessionParentId -le 0 -or $MenuSessionParentStartTicks -le 0 -or
        [IO.Path]::GetDirectoryName($MenuSessionRequestPath) -ine $menuTemporaryRoot -or
        [IO.Path]::GetFileName($MenuSessionRequestPath) -cnotmatch '^shipglows-menu-[0-9]{1,5}-[0-9]{1,5}\.request$') {
        throw 'Invalid menu session channel.'
    }
}

# Keep the environment control plane outside the DevServer bootstrap: its
# read-only commands must not create the workspace, registry, or menu cache.
if ($Action.Trim().ToLowerInvariant() -eq 'env') {
    if (@($ShortcutPath).Count -ne 1 -or $ShortcutPath[0].Trim().ToLowerInvariant() -notin @('inspect','plan','verify','status','apply','prepare','prepare-apply')) {
        [Console]::Error.WriteLine('Usage: s env <inspect|plan|verify|status|apply|prepare|prepare-apply> [-ProjectPath <path>] [-PlanDigest <digest>]')
        exit 2
    }
    $environmentCandidates = @(
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\environment\shipglows_environment.py')),
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\cli\environment\shipglows_environment.py'))
    )
    $environmentScript = $environmentCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $environmentScript) {
        [Console]::Error.WriteLine("ShipGlows environment control-plane script not found in the source or installed runtime.")
        exit 2
    }
    $python = @(
        Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
        Get-Command python3.exe -CommandType Application -ErrorAction SilentlyContinue
    ) | Where-Object { $_ } | Select-Object -First 1
    if (-not $python) {
        [Console]::Error.WriteLine('ShipGlows environment commands require Python 3.')
        exit 2
    }
    $resolvedProject = if ($ProjectPath) { $ProjectPath } else { (Get-Location).Path }
    $environmentArguments = @($environmentScript, $ShortcutPath[0].Trim().ToLowerInvariant(), '--project', $resolvedProject)
    if ($PlanDigest) { $environmentArguments += @('--plan-digest', $PlanDigest) }
    if ($Offline) { $environmentArguments += '--offline' }
    & $python.Source @environmentArguments
    exit $LASTEXITCODE
}

# Private data remains a redacted control plane: no project scan, no startup,
# and no ambient agent access.
if ($Action.Trim().ToLowerInvariant() -eq 'private-data') {
    $privateDataCommandIndex = if (@($ShortcutPath).Count -ge 3 -and $ShortcutPath[0].Trim().ToLowerInvariant() -eq '--format') { 2 } else { 0 }
    if (@($ShortcutPath).Count -le $privateDataCommandIndex -or $ShortcutPath[$privateDataCommandIndex].Trim().ToLowerInvariant() -notin @('status','doctor','capability','sync','connect','migrate','open')) {
        [Console]::Error.WriteLine('Usage: s private-data <status|doctor|capability <namespace> <read|write>|connect --repo <URL> [--existing --dir <absolute-path>] [--apply]|migrate --manifest <absolute-path> [--apply]|open [--apply]|sync <pull|push> [--apply]>')
        exit 2
    }
    $privateDataCandidates = @(
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\private_data.py')),
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\cli\private_data.py'))
    )
    $privateDataScript = $privateDataCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $privateDataScript) {
        [Console]::Error.WriteLine('ShipGlows private-data control-plane script not found in the source or installed runtime.')
        exit 2
    }
    $python = @(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue; Get-Command python3.exe -CommandType Application -ErrorAction SilentlyContinue) | Where-Object { $_ } | Select-Object -First 1
    if (-not $python) {
        [Console]::Error.WriteLine('ShipGlows private-data commands require Python 3.')
        exit 2
    }
    $privateDataArguments = @($ShortcutPath)
    # PowerShell binds `--repo <URL>` to -RepositoryUrl by prefix; hand it back to the control plane.
    if ($PSBoundParameters.ContainsKey('RepositoryUrl')) { $privateDataArguments += @('--repo', $RepositoryUrl) }
    & $python.Source $privateDataScript @privateDataArguments
    exit $LASTEXITCODE
}

# Resource and document tools are lightweight control planes: no DevServer
# bootstrap, menu, registry, or module import. Their scripts live in the source
# checkout (running from a clone's cli\windows) or, for an installed runtime
# that ships no tools\, in the workspace checkout. The workspace is resolved
# exactly like Get-SgDevConfig (SHIPGLOWS_WINDOWS_WORKSPACE, else
# %USERPROFILE%\ShipGlows), inlined because importing ShipGlows.DevServer.psm1
# would load DevServer state before the tool runs.
function Invoke-SgToolScript([string]$Label, [string]$ScriptName, [string[]]$ToolArguments) {
    $workspace = if ($env:SHIPGLOWS_WINDOWS_WORKSPACE) { $env:SHIPGLOWS_WINDOWS_WORKSPACE } else { Join-Path $env:USERPROFILE 'ShipGlows' }
    $toolCandidates = @(
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\tools\$ScriptName")),
        [IO.Path]::GetFullPath((Join-Path ([IO.Path]::GetFullPath($workspace)) "shipglows\tools\$ScriptName"))
    )
    $toolScript = $toolCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $toolScript) {
        [Console]::Error.WriteLine("ShipGlows $Label control-plane script ($ScriptName) not found in the source checkout or the workspace checkout.")
        exit 2
    }
    $python = @(
        Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
        Get-Command python3.exe -CommandType Application -ErrorAction SilentlyContinue
    ) | Where-Object { $_ } | Select-Object -First 1
    if (-not $python) {
        [Console]::Error.WriteLine("ShipGlows $Label commands require Python 3.")
        exit 2
    }
    & $python.Source $toolScript @ToolArguments
    exit $LASTEXITCODE
}

if ($Action.Trim().ToLowerInvariant() -eq 'resource') {
    Invoke-SgToolScript 'resource' 'resource_resolver.py' @($ShortcutPath)
}

if ($Action.Trim().ToLowerInvariant() -eq 'doc') {
    Invoke-SgToolScript 'doc' 'doc_patch.py' @($ShortcutPath)
}

function Invoke-SgContractScript([string]$Label, [string]$ScriptName, [string[]]$ContractArguments) {
    $contractCandidates = @(
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\contract\$ScriptName")),
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\cli\contract\$ScriptName"))
    )
    $contractScript = $contractCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $contractScript) {
        [Console]::Error.WriteLine("ShipGlows $Label control-plane script ($ScriptName) not found in the source or installed runtime.")
        exit 2
    }
    $python = @(
        Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
        Get-Command python3.exe -CommandType Application -ErrorAction SilentlyContinue
    ) | Where-Object { $_ } | Select-Object -First 1
    if (-not $python) {
        [Console]::Error.WriteLine("ShipGlows $Label commands require Python 3.")
        exit 2
    }
    $forwarded = New-Object 'System.Collections.Generic.List[string]'
    if ($PSBoundParameters.ContainsKey('Envelope') -and $Envelope.IsPresent -and $Label -notin @('schema','run','workflow','mcp')) {
        [void]$forwarded.Add('--envelope')
    }
    if ($PSBoundParameters.ContainsKey('ExitCodes') -and $Label -ne 'mcp') {
        [void]$forwarded.Add('--exit-codes')
        [void]$forwarded.Add($ExitCodes)
    }
    foreach ($item in @($ContractArguments)) { [void]$forwarded.Add([string]$item) }
    & $python.Source $contractScript @($forwarded.ToArray())
    exit $LASTEXITCODE
}

$contractAction = $Action.Trim().ToLowerInvariant()
if ($contractAction -eq 'schema') { Invoke-SgContractScript 'schema' 'shipglows_schema.py' @($ShortcutPath) }
if ($contractAction -eq 'workflow') { Invoke-SgContractScript 'workflow' 'shipglows_workflow.py' @($ShortcutPath) }
if ($contractAction -eq 'run') { Invoke-SgContractScript 'run' 'shipglows_run.py' @($ShortcutPath) }
if ($contractAction -eq 'mcp') { Invoke-SgContractScript 'mcp' 'mcp_server.py' @($ShortcutPath) }

function Test-SgImmediateAction([string]$RequestedAction, [string[]]$RemainingPath) {
    return @($RemainingPath).Count -eq 0 -and $RequestedAction.Trim().ToLowerInvariant() -in @('h','help','x','exit')
}

function Show-SgShortcutHelp {
    Write-Host ''
    Write-Host 'ShipGlows Windows shortcuts' -ForegroundColor Cyan
    Write-Host '  s d      Dashboard'
    Write-Host '  s e      Start a project'
    Write-Host '  s status                           Show every project surface and state'
    Write-Host '  s status -ProjectPath <path> [-Json]  Show one project, each active target with its port and start time, and next action'
    Write-Host '    Running Flutter targets also show their VM service and DevTools URIs (debug and profile); -Json adds vmServiceUri, devToolsUri, dtdUri and the live log paths.' -ForegroundColor DarkGray
    Write-Host '  s start -ProjectPath <path>       Start a web project, app, or Chrome extension'
    Write-Host '    [-FlutterDevice windows|android|chrome|web-server] [-FlutterDeviceId <Android id>] [-FlutterMode debug|profile] [-Open]'
    Write-Host '    -FlutterMode profile runs flutter run --profile for performance measurement (never --release); profile sessions cannot hot reload or hot restart, use s restart to rebuild.' -ForegroundColor DarkGray
    Write-Host '    -FlutterEnvironment prd runs the debug/profile session against the production backend declared by the project recipe (--environment prd, public values only, Doppler never used, no Desktop shortcut).' -ForegroundColor DarkGray
    Write-Host '    [-TauriEnvironment dev|prd] -TauriEnvironment prd runs the Tauri desktop dev session against the production backend declared in the project .shipglows.tauri.json (public values only, Doppler never used, no Desktop shortcut).' -ForegroundColor DarkGray
    Write-Host '    -FlutterDevice web-server with an api/ directory (or vercel.json functions): /api/* is served on the surface port by a local Node proxy; Flutter moves behind it.' -ForegroundColor DarkGray
    Write-Host '    Handlers get the Doppler scope of .shipglows.flutter.json plus the public defines of the web origin; the registry shows apiProxy=active. chrome is not API-routed.' -ForegroundColor DarkGray
    Write-Host '    [-TauriDevice windows|android] [-TauriDeviceId <adb serial>]'
    Write-Host '    -TauriDevice android runs tauri android dev on a connected phone (adb reverse keeps the local dev port; never a release build).' -ForegroundColor DarkGray
    Write-Host '    Each target (Tauri windows/android, Flutter windows/android/chrome/web-server) is its own session: starting one never replaces another.' -ForegroundColor DarkGray
    Write-Host '    [-Frontend shared|own] [-Replace]  A second Tauri target shares the running frontend, gets its own port, or explicitly replaces the other target.' -ForegroundColor DarkGray
    Write-Host '  s extension-inspect [-ProjectPath <path>] [-Browser <Chromium|Edge|Vivaldi|Firefox>] [-Json]'
    Write-Host '  s extension-lab [-ProjectPath <path>] [-Browser <Chromium|Edge|Vivaldi|Firefox>] [-Headless] [-Json] [-TargetUrl <url>] [-ClickSelector <css>] [-VisualSelector <css>] [-Screenshot]'
    Write-Host '  s obsidian-lab [-ProjectPath <path>] [-Headless] [-Json] [-InteractionCommand <id>] [-ClickSelector <css>] [-VisualSelector <css>] [-Screenshot]'
    Write-Host '  s reload -ProjectPath <path>      Hot reload the managed Flutter targets (or one with -FlutterDevice)'
    Write-Host '    -Full hot restarts instead (a few seconds, state rebuilt from main()): use it when routes or initializers change, instead of s restart.' -ForegroundColor DarkGray
    Write-Host '  s open -ProjectPath <path>        Open the URL, app session, or extension loading tools'
    Write-Host '  s stop -ProjectPath <path>        Stop every target of the project, or one with -TauriDevice/-FlutterDevice'
    Write-Host '  s restart|logs|open -ProjectPath <path> [-TauriDevice|-FlutterDevice <target>]  Act on every target or on one'
    Write-Host '  s m r    Restart a project'
    Write-Host '  s m t    Stop a project'
    Write-Host '  s m w    Unregister a stopped project (files are preserved)'
    Write-Host '  s refresh                         Rediscover projects; registered surfaces whose folder vanished show as missing'
    Write-Host '  s unregister -ProjectPath <path>  Unregister a stopped project, even when its folder is missing (frees its port)'
    Write-Host '  s unregister -Missing             Unregister every stopped surface whose folder is missing'
    Write-Host '  s m o    Stop all projects'
    Write-Host '  s m l    View project logs'
    Write-Host '  s m n    Navigate to a project in a child PowerShell shell'
    Write-Host '  s a      Manage CLI authentication with official interactive flows'
    Write-Host '  s doctor [-Json]  List managed PowerShell processes and the registry lock; offer to stop orphans after confirmation'
    Write-Host '  s unlock          Name the registry lock holder and stop it after confirmation'
    Write-Host '  s capabilities    Print the closed CLI capability snapshot as JSON'
    Write-Host '  s project-catalog [-Json]  Publish the workspace Git checkouts as cli-project-catalog.v1.json and print its path'
    Write-Host '  s disk [-Json]    Show free space, cache sizes and the cleanup plan (read-only)'
    Write-Host '  s disk clean      Apply the plan after confirmation: stop dev sessions running 24h+, remove ignored build outputs of projects idle 14+ days,'
    Write-Host '                    remove Gradle versions no registered project pins, prune npm/uv/pnpm caches over budget (or under disk pressure)' -ForegroundColor DarkGray
    Write-Host '  s disk schedule   Register the daily 04:00 task that runs s disk clean -Unattended' -ForegroundColor DarkGray
    Write-Host '  s private-data ...              Manage the explicit private-data connection and capability'
    Write-Host '  s resource ...                  Resolve ShipGlows skill references and resources (read-only)'
    Write-Host '  s doc ...                       Inspect and apply documentation patches (tools\doc_patch.py)'
    Write-Host '  s env inspect|plan|verify|status|apply    Manage the current project environment'
    Write-Host '  s schema [--format native|openai-tools|anthropic-tools|mcp-tools]  Read CLI schema & error catalog'
    Write-Host '  s workflow catalog|start|status|resume|stop|list   Run bounded resumable local workflows'
    Write-Host '  s run <operation> [--input-json JSON]              Invoke one operation with 7-key JSON envelope'
    Write-Host '  s mcp                           Start thin stdio MCP adapter over ShipGlows core CLIs'
    Write-Host '  s u      Update ShipGlows from the active stable or linked channel'
    Write-Host '  s update status  Show the active ShipGlows update channel'
    Write-Host '  s tools status   Preview global developer-tool updates without changing them'
    Write-Host '  s tools update   Update ShipGlows-owned global developer tools after confirmation'
    Write-Host '  s x      Quit ShipGlows'
    Write-Host '  s         Interactive menu'
    Write-Host ''
    Write-Host 'Project journeys' -ForegroundColor Cyan
    Write-Host '  Web project      Start -> Open the managed local URL -> Stop'
    Write-Host '  Flutter app      Start live (Windows by default when supported) -> Develop/reload -> Stop'
    Write-Host '                   .shipglows.env can explicitly select windows, android, chrome, or web-server.' -ForegroundColor DarkGray
    Write-Host '  Chrome extension Start -> Open / load project -> Developer mode -> Load unpacked -> Stop'
    Write-Host '  Managed WXT/CRXJS projects use their declared development contract; build scripts are never run implicitly.' -ForegroundColor DarkGray
    Write-Host '  Obsidian plugins require one declared vault and keep live host loading as a separate proof.' -ForegroundColor DarkGray
    Write-Host ''
    Write-Host 'Windows uses native project manifests and tools; Linux environment, PM2 and Caddy commands remain unavailable.' -ForegroundColor DarkGray
}

if (Test-SgImmediateAction $Action $ShortcutPath) {
    $immediateAction = $Action.Trim().ToLowerInvariant()
    if ($immediateAction -in @('x','exit')) { exit 0 }
    Show-SgShortcutHelp
    exit 0
}

$module = Join-Path $PSScriptRoot 'ShipGlows.DevServer.psm1'
Import-Module $module -Force -DisableNameChecking
$runtimeStatusModule = Join-Path $PSScriptRoot 'ShipGlows.RuntimeStatus.psm1'
Import-Module $runtimeStatusModule -Force -DisableNameChecking
$authModule = Join-Path $PSScriptRoot 'ShipGlows.Auth.psm1'
$script:authenticationModuleLoaded = $false
Set-SgStructuredOutput ($Json.IsPresent -or $Envelope.IsPresent)
$config = Get-SgDevConfig
Ensure-SgDirectory $config.Workspace
Ensure-SgDirectory $config.LogDirectory

function Get-SgRequestedTarget {
    if ($TauriDevice) { return $TauriDevice }
    if ($FlutterDevice) { return $FlutterDevice }
    return ''
}

function Invoke-SgRequiredStart([string]$Path, [int]$RequestedPort = 0, [switch]$Visible, [switch]$Restart, [hashtable]$Overrides = @{}) {
    $results = New-Object 'System.Collections.Generic.List[object]'
    # Restarting every target of a project passes each target's own selection; a one-shot start uses the command line.
    foreach ($name in @($Overrides.Keys)) { Set-Variable -Name $name -Value $Overrides[$name] -Scope Local }
    Start-SgProject $config $Path $RequestedPort -FlutterVisible:$Visible -FlutterDevice $FlutterDevice -FlutterDeviceId $FlutterDeviceId -FlutterMode $FlutterMode -FlutterEnvironment $FlutterEnvironment -Restart:$Restart -TauriDevice $TauriDevice -TauriDeviceId $TauriDeviceId -TauriEnvironment $TauriEnvironment -Frontend $Frontend -Replace:$Replace | ForEach-Object {
        $item = $_
        if ($null -ne $item -and $item.PSObject.Properties['status'] -and $item.PSObject.Properties['path'] -and $item.PSObject.Properties['lastError']) {
            [void]$results.Add($item)
        } else {
            Write-Host ([string]$item)
        }
    }
    if ($results.Count -ne 1) { throw 'Application startup did not return one structured result.' }
    $result = $results[0]
    if ($result.status -eq 'error') {
        $reason = if ($result.lastError) { [string]$result.lastError } else { 'Application startup failed.' }
        throw $reason
    }
    if ($result.status -ne 'running') { throw "Application startup returned unexpected status: $($result.status)" }
    return $result
}

# Restart one requested target, or every live target of the project: targets on a shared frontend
# re-attach after the target that serves it.
function Invoke-SgRestart([string]$Path) {
    $canonical = ConvertTo-SgCanonicalPath $Path
    $entry = @((Reconcile-SgRegistry $config).projects | Where-Object { $_.path -eq $canonical }) | Select-Object -First 1
    $live = @(if ($entry -and -not (Get-SgRequestedTarget)) { Get-SgLiveSessions $entry })
    if ($live.Count -le 1) { Invoke-SgRequiredStart $Path $Port -Restart | Out-Null; return }
    $kind = [string]$entry.kind
    foreach ($session in @($live | Sort-Object -Property @{Expression={ if ($_.PSObject.Properties['frontendOwner'] -and $_.frontendOwner) { 1 } else { 0 } }})) {
        $target = [string]$session.target
        $shared = $session.PSObject.Properties['frontendMode'] -and [string]$session.frontendMode -eq 'shared'
        $secondary = $session.PSObject.Properties['portRole'] -and [string]$session.portRole -eq 'secondary'
        $overrides = @{ Restart = -not $shared; Replace = $false; Frontend = $(if ($shared) { 'shared' } elseif ($secondary -and $kind -eq 'tauri') { 'own' } else { '' }) }
        if ($kind -eq 'tauri') {
            $overrides.TauriDevice = $target
            $overrides.TauriDeviceId = $(if ($target -eq 'android' -and $session.PSObject.Properties['tauriDeviceId'] -and $session.tauriDeviceId) { [string]$session.tauriDeviceId } else { '' })
            if (-not $TauriEnvironment -and $session.PSObject.Properties['tauriEnvironment'] -and $session.tauriEnvironment) { $overrides.TauriEnvironment = [string]$session.tauriEnvironment }
        } elseif ($kind -eq 'flutter-web') {
            $overrides.FlutterDevice = $target
            $overrides.FlutterDeviceId = $(if ($target -eq 'android' -and $session.PSObject.Properties['flutterDeviceId'] -and $session.flutterDeviceId) { [string]$session.flutterDeviceId } else { '' })
            if (-not $FlutterMode -and $session.PSObject.Properties['flutterMode'] -and $session.flutterMode) { $overrides.FlutterMode = [string]$session.flutterMode }
            if (-not $FlutterEnvironment -and $session.PSObject.Properties['flutterEnvironment'] -and $session.flutterEnvironment) { $overrides.FlutterEnvironment = [string]$session.flutterEnvironment }
        }
        Write-SgInfo "Restarting the $target target of $($entry.name)."
        Invoke-SgRequiredStart $Path 0 -Overrides $overrides | Out-Null
    }
}

# The session a command addresses: the requested target, else the primary (most relevant) one.
function Resolve-SgTargetView([object]$Entry) {
    $target = Get-SgRequestedTarget
    if ($target) {
        $session = Get-SgEntrySession $Entry $target
        if (-not $session) { throw "$($Entry.name) has no $target session. Start it with s start -ProjectPath `"$($Entry.path)`" and that target." }
        return Get-SgSessionView $Entry $session
    }
    $session = Select-SgPrimarySession @(Get-SgEntrySessions $Entry)
    if ($session) { return Get-SgSessionView $Entry $session }
    return $Entry
}

# A multi-surface repository keeps its browser extension in ext\ (skills/references/project-tree-model.md).
function Resolve-SgExtensionSurfacePath([string]$Path, [string]$Browser) {
    if (Get-SgBrowserExtensionDescriptor $Path $Browser) { return $Path }
    $extension = Join-Path $Path 'ext'
    if (Test-Path -LiteralPath $extension -PathType Container) { return $extension }
    return $Path
}

function Resolve-SgAction([string]$RequestedAction, [string[]]$RemainingPath) {
    $namedActions = @('menu','dashboard','status','start','reload','stop','restart','register','unregister','clone','logs','open','extension-inspect','extension-lab','obsidian-lab','stop-all','refresh','navigate','auth','capabilities','project-catalog','update','update-status','tools-status','tools-update','refresh-update-status','doctor','unlock','disk','disk-clean','disk-schedule','help','exit')
    if (@($RemainingPath).Count -eq 0 -and $RequestedAction -in $namedActions) { return $RequestedAction }

    $tokens = @($RequestedAction) + @($RemainingPath)
    $shortcut = (($tokens | ForEach-Object { $_.Trim().ToLowerInvariant() }) -join ' ')
    $shortcuts = @{
        'd'   = 'dashboard'
        'e'   = 'select-start'
        'm r' = 'select-restart'
        'm t' = 'select-stop'
        'm w' = 'select-unregister'
        'm o' = 'stop-all'
        'm l' = 'select-logs'
        'm n' = 'navigate'
        'a'   = 'auth'
        'u'   = 'update'
        'update status' = 'update-status'
        'tools status' = 'tools-status'
        'tools update' = 'tools-update'
        'update tools' = 'tools-update'
        'disk clean' = 'disk-clean'
        'disk schedule' = 'disk-schedule'
        'h'   = 'help'
        'x'   = 'exit'
    }
    if ($shortcuts.ContainsKey($shortcut)) { return $shortcuts[$shortcut] }
    throw "Unknown Windows shortcut path: $shortcut. Run 's h' to list supported shortcuts."
}

try { $Action = Resolve-SgAction $Action $ShortcutPath }
catch {
    if ($Envelope) {
        Write-SgEnvelope (ConvertTo-SgErrorEnvelope 'devserver' 'UNSUPPORTED_COMMAND' $_.Exception.Message -NextActions @('s schema --group devserver'))
        exit (Resolve-SgSysexitCode $false 'UNSUPPORTED_COMMAND' $ExitCodes)
    }
    if ($Json) {
        [Console]::Error.WriteLine((Protect-SgSecretValue $_.Exception.Message))
        exit 2
    }
    Write-SgError $_.Exception.Message
    exit 2
}

# Update routes are recovery paths: an older installed runtime may be unable to
# refresh a capability snapshot that a newer runtime has already corrected.
# Let those routes reach the official updater/status implementation first.
if ($Action -notin @('update','update-status')) {
    [void](Write-SgCliCapabilitySnapshot $config)
}

function Get-SgGumCommand {
    $bundled = Join-Path $PSScriptRoot 'gum.exe'
    if (Test-Path -LiteralPath $bundled -PathType Leaf) { return $bundled }
    $command = Get-Command gum.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    return $null
}

function Get-SgFzfCommand {
    $command = Get-Command fzf.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    return $null
}

function Get-SgApplication([string]$Name, [string[]]$KnownPaths = @()) {
    $command = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    foreach ($path in $KnownPaths) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) { return $path }
    }
    return $null
}

$gum = Get-SgGumCommand
$fzf = Get-SgFzfCommand
$choiceUiAvailable = [bool]($fzf -or $gum)
$programFiles = [Environment]::GetFolderPath('ProgramFiles')
$programFilesX86 = [Environment]::GetFolderPath('ProgramFilesX86')
$git = $null
$gh = $null
$curl = $null

function Invoke-SgGum([string[]]$Arguments) {
    if (-not $gum) { return $null }
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $gum
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    foreach ($argument in $Arguments) { [void]$startInfo.ArgumentList.Add([string]$argument) }
    $process = [Diagnostics.Process]::Start($startInfo)
    if (-not $process) { throw 'Gum did not start.' }
    try {
        $value = $process.StandardOutput.ReadToEnd().Trim()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) { return $null }
        return $value
    } finally {
        $process.Dispose()
    }
}

function Initialize-SgGitTools([switch]$IncludeGitHub) {
    if (-not $git) { $script:git = Get-SgApplication 'git.exe' @((Join-Path $programFiles 'Git\cmd\git.exe'), (Join-Path $programFilesX86 'Git\cmd\git.exe')) }
    if ($IncludeGitHub -and -not $gh) { $script:gh = Get-SgApplication 'gh.exe' @((Join-Path $programFiles 'GitHub CLI\gh.exe'), (Join-Path $programFilesX86 'GitHub CLI\gh.exe')) }
}

function Import-SgAuthenticationModule {
    if ($script:authenticationModuleLoaded) { return }
    Import-Module $authModule -Force -DisableNameChecking
    $script:authenticationModuleLoaded = $true
}

function Get-SgSelectedIndex([string[]]$Labels, [string]$Selected) {
    for ($index = 0; $index -lt $Labels.Count; $index++) {
        if ($Labels[$index] -eq $Selected) { return $index }
    }
    return -1
}

function Read-SgInput([string]$Prompt, [string]$Placeholder = '') {
    if (-not (Test-SgInteractiveConsole)) { throw "No interactive console: '$Prompt' cannot be asked. Pass it on the command line (-ProjectPath <path> or -RepositoryUrl <url>)." }
    if (-not $gum) { return Read-Host $Prompt }
    $arguments = @('input','--prompt',"$Prompt ")
    if ($Placeholder) { $arguments += @('--placeholder',$Placeholder) }
    return Invoke-SgGum $arguments
}

function Read-SgChoice([string]$Header, [string[]]$Options, [hashtable]$IdentityByLabel = $null) {
    if (-not $choiceUiAvailable) { return $null }
    $lines = @($Options | ForEach-Object { "$_" -replace '[\r\n]+', ' ' } | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($lines.Count -eq 0) { return $null }

    # Gum is the canonical Windows picker. fzf remains a recovery backend when
    # the bundled, checksum-verified Gum executable is unavailable.
    if (-not $gum -and $fzf) {
        $value = (($lines -join [Environment]::NewLine) | & $fzf --height=~60% --layout=reverse --border --prompt "$Header > " --no-multi | Out-String).Trim()
        if ($LASTEXITCODE -ne 0) { return $null }
        if ($IdentityByLabel) {
            if (-not $IdentityByLabel.ContainsKey($value)) { throw 'The selected item could not be resolved to an exact identity.' }
            return [string]$IdentityByLabel[$value]
        }
        return $value
    }

    # Exact ProcessStartInfo arguments avoid PowerShell pipeline/array transport
    # bugs while preserving Gum's direct access to the interactive console.
    $arguments = @(
        'choose',
        '--header', $Header,
        '--height', [string]$lines.Count,
        '--cursor-prefix', '> ',
        '--selected-prefix', '* ',
        '--item.foreground', '255',
        '--item.background', '0',
        '--cursor.foreground', '0',
        '--cursor.background', '212',
        '--selected.foreground', '0',
        '--selected.background', '212',
        '--header.foreground', '255',
        '--header.background', '0'
    ) + $lines
    $value = Invoke-SgGum $arguments
    if (-not $value) { return $null }
    if ($IdentityByLabel) {
        if (-not $IdentityByLabel.ContainsKey($value)) { throw 'The selected item could not be resolved to an exact identity.' }
        return [string]$IdentityByLabel[$value]
    }
    return $value
}

function Get-SelectedProject([string]$Action = 'navigate', [string]$Header = 'Choose a project') {
    # Show project identities from the prepared snapshot. Resolve the selected
    # entry below before any action rather than probing every project to render.
    # Gum, fzf and Read-Host all wait silently forever without a console (agent tools, CI).
    if (-not (Test-SgInteractiveConsole)) { throw "No interactive console: s $Action cannot open the project picker. Pass -ProjectPath <path>." }
    $items = @(Get-SgProjectCatalog $config -SkipProcessReconciliation)
    switch ($Action) {
        'start' { $items = @($items) }
        'navigate' { $items = @($items) }
        'logs' { $items = @($items | Where-Object { $_.IsRegistered -and $_.logPath }) }
        'open' { $items = @($items | Where-Object { $_.IsRegistered }) }
        default { $items = @($items | Where-Object { $_.IsRegistered }) }
    }
    if ($items.Count -eq 0) {
        if ($Action -eq 'open') { Write-SgWarn 'No registered project is available to open. Clone or register a project first.' }
        else { Write-SgWarn 'No projects discovered in the ShipGlows workspace.' }
        return $null
    }
    if ($choiceUiAvailable) {
        $labels = New-Object 'System.Collections.Generic.List[string]'
        $identityByLabel = @{}
        foreach ($item in $items) {
            $label = [string]$item.Name
            if ($identityByLabel.ContainsKey($label)) { throw "Duplicate project choice label: $label" }
            $identityByLabel[$label] = [string]$item.Id
            [void]$labels.Add($label)
        }
        $backOption = '0  Back to menu'
        [void]$labels.Add($backOption)
        $identityByLabel[$backOption] = ''
        $identity = Read-SgChoice $Header $labels.ToArray() $identityByLabel
        if (-not $identity) { return $null }
        return Resolve-SgProjectCatalogEntry $config $identity -RequireRegistered:($Action -notin @('start','navigate'))
    } else {
        $index = 1
        foreach ($item in $items) {
            Write-Host ("[{0}] {1}" -f $index,$item.Name)
            $index++
        }
        Write-Host '[0] Back to menu'
        $choice = Read-Host 'Project number'
        if ($choice -eq '0') { return $null }
        if ($choice -notmatch '^\d+$' -or [int]$choice -lt 1 -or [int]$choice -gt $items.Count) { Write-SgWarn 'Invalid project number.'; return $null }
        $selected = $items[[int]$choice - 1]
        return Resolve-SgProjectCatalogEntry $config $selected.Id -RequireRegistered:($Action -notin @('start','navigate'))
    }
}

function Invoke-SgGitHubLogin {
    Initialize-SgGitTools -IncludeGitHub
    if (-not $gh) { throw 'GitHub CLI is unavailable. Rerun the ShipGlows full installer.' }
    & $gh auth status --hostname github.com *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-SgInfo 'GitHub authentication will open in your browser. ShipGlows never reads or stores your token.'
        & $gh auth login --hostname github.com --git-protocol https --web
        if ($LASTEXITCODE -ne 0) { throw 'GitHub authentication was cancelled or failed.' }
    }
    # Ensure authenticated private HTTPS clones retrieve credentials from gh even
    # when the account was connected before ShipGlows was installed.
    & $gh auth setup-git
    if ($LASTEXITCODE -ne 0) { throw 'GitHub credential setup failed.' }
    return $true
}

function Get-SelectedRegisteredProject([string]$Header = 'Choose a registered project') {
    return Get-SelectedProject 'unregister' $Header
}

# `s stop` without -ProjectPath: the picker in a console; otherwise the project resolved from the
# working directory (containing it, or the single running one below it), or a fast failure.
function Get-SgStopSelection([string]$WorkingDirectory = (Get-Location).Path) {
    if (Test-SgInteractiveConsole) { return Get-SelectedProject 'stop' }
    $entry = Resolve-SgWorkingDirectoryProject @(@(Read-SgRegistry $config).projects) $WorkingDirectory { param($Entry) @(Get-SgLiveSessions $Entry).Count -gt 0 } 'stop'
    Write-SgInfo "No interactive console: stopping $([string]$entry.name) ($([string]$entry.path)), resolved from $WorkingDirectory."
    return $entry
}

function Show-SgShipGlowsStatus {
    $status = Read-SgShipGlowsStatusCache $config
    $version = if ($status -and $status.installedVersion) { [string]$status.installedVersion } else { Get-SgInstalledShipGlowsVersion $config }
    if (-not $version) { $version = '…' }
    $level = if ($status) { [string]$status.level } else { 'unknown' }
    $color = switch ($level) {
        'current' { 'Green' }
        'update' { 'DarkYellow' }
        'major-update' { 'Red' }
        default { 'DarkGray' }
    }
    Write-Host ("ShipGlows v{0}" -f $version) -ForegroundColor $color
    if ($status -and $status.level -ne 'current') { Write-Host ([string]$status.message) -ForegroundColor $color }
    elseif (-not $status) { Write-Host 'Verification de mise a jour en arriere-plan...' -ForegroundColor DarkGray }
}

function Show-SgWindowsDashboard {
    $items = @(Get-SgProjectCatalogForDisplay $config)
    Write-Host ''
    Write-Host 'ShipGlows DevServer Windows' -ForegroundColor Yellow
    Write-Host '============================' -ForegroundColor Yellow
    Show-SgShipGlowsStatus
    try {
        $drive = [IO.DriveInfo]::new($env:SystemDrive)
        $freeGb = $drive.AvailableFreeSpace / 1GB
        $usedPercent = (1 - ($drive.AvailableFreeSpace / [double]$drive.TotalSize)) * 100
        if (($usedPercent -ge 75 -and $freeGb -lt 50) -or $freeGb -lt 20) { Write-SgWarn ("Disk {0}: {1:N1} GB free ({2:N0}% used). Run s disk to see what can be cleaned." -f $drive.Name, $freeGb, $usedPercent) }
    } catch { }
    if ($items.Count -eq 0) { Write-Host 'No projects discovered in the ShipGlows workspace.'; return }
    $index = 1
    foreach ($entry in $items) {
        Write-Host ("[{0}] {1}  {2}" -f $index,$entry.Name,(Format-SgProjectStatus $entry))
        $index++
    }
}

function Show-SgProjectStatus([object]$Entry) {
    if (-not $Entry) { throw 'No registered project was selected.' }
    $flutterDevice = Get-SgEntryDevice $Entry
    $experience = Get-SgProjectExperience ([string]$Entry.kind) ([int]$Entry.port) $flutterDevice '' ([string]$Entry.path)
    Write-Host ''
    Write-Host ([string]$Entry.Name) -ForegroundColor Cyan
    Write-Host (Format-SgProjectStatus $Entry)
    $targetLines = @(Format-SgSessionStatusLines $Entry)
    if ($targetLines.Count -gt 0) {
        Write-Host 'Targets:'
        foreach ($line in $targetLines) { Write-Host "  $line" }
    }
    Write-Host "Open: $($experience.OpenAction)"
    if ($Entry.status -in @('starting','running')) {
        Write-Host "Next: $($experience.OpenNextAction)"
    } elseif (Test-SgProjectSurfaceMissing $Entry) {
        $surfacePath = if ($Entry.PSObject.Properties['launchPath'] -and $Entry.launchPath) { [string]$Entry.launchPath } else { [string]$Entry.path }
        if (Test-Path -LiteralPath $surfacePath -PathType Container) {
            Write-Host "Next: the folder exists but no longer matches its registered $([string]$Entry.kind) surface; check its manifest or build output, then run s status again, or s unregister -ProjectPath `"$($Entry.path)`"."
        } else {
            Write-Host "Next: the folder is gone; run s unregister -ProjectPath `"$($Entry.path)`"."
        }
    } else {
        Write-Host "Next: run s start -ProjectPath `"$($Entry.path)`"."
    }
}

function Write-SgRegisteredProjectGuidance([object]$Entry) {
    $flutterDevice = if ($Entry.PSObject.Properties['flutterDevice']) { [string]$Entry.flutterDevice } else { '' }
    $experience = Get-SgProjectExperience ([string]$Entry.kind) ([int]$Entry.port) $flutterDevice
    Write-SgInfo "$($experience.Label) detected: $($Entry.Name)"
    Write-SgInfo "Next: run s start -ProjectPath `"$($Entry.path)`"."
}

function Invoke-SgRegisterProject([string]$Path, [string]$SuccessLabel = 'Registered project') {
    $registered = @(Register-SgProject $config $Path)
    if ($registered.Count -eq 0) { throw "No runnable surface was registered for: $Path" }
    Write-SgInfo "$SuccessLabel`: $Path"
    foreach ($entry in $registered) { Write-SgRegisteredProjectGuidance $entry }
}

function Register-SgClonedProject([string]$Destination) {
    try {
        Invoke-SgRegisterProject $Destination 'Registered clone'
    } catch {
        throw "Clone completed but project preparation failed for '$Destination': $($_.Exception.Message)"
    }
    $shellPath = (Get-Process -Id $PID).Path
    $preparationOutput = & $shellPath -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath env prepare -ProjectPath $Destination | Out-String
    if ($LASTEXITCODE -ne 0) {
        throw "Clone completed but configuration diagnosis failed for '$Destination'."
    }
    try {
        $preparation = $preparationOutput | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw "Clone completed but configuration diagnosis returned invalid output for '$Destination': $($_.Exception.Message)"
    }
    Write-SgInfo "Configuration diagnosis: $($preparation.classification)"
    foreach ($item in @($preparation.notices) + @($preparation.blocked)) {
        Write-SgWarn "$($item.path): $($item.message)"
    }
    if ($preparation.classification -eq 'repairable') {
        Write-SgWarn ('Review then apply the proposed ShipGlows configuration with: s env prepare-apply -ProjectPath "{0}" -PlanDigest {1}' -f $Destination, $preparation.digest)
    }
    if ($preparation.classification -eq 'blocked') {
        throw "Clone completed but configuration diagnosis found blocking errors for '$Destination'. Existing project files were preserved."
    }
    Write-SgInfo "Registered clone: $Destination"
}

function Invoke-SgGitHubClone {
    if (-not $choiceUiAvailable) { throw 'The GitHub repository browser requires fzf or Gum; use Enter Git URL instead.' }
    [void](Invoke-SgGitHubLogin)
    $jsonLines = @(& $gh api --paginate '/user/repos?affiliation=owner,organization_member&per_page=100&sort=updated' --jq '.[] | {nameWithOwner: .full_name, description, isPrivate: .private, url: .html_url}')
    if ($LASTEXITCODE -ne 0) { throw 'GitHub repository listing failed.' }
    # Parse one compact JSON object per line so pagination remains compatible
    # with Windows PowerShell 5.1 and does not collapse the picker into one row.
    $repositories = @($jsonLines | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json })
    if ($repositories.Count -eq 0) { throw 'No GitHub repositories are available for this account.' }
    $installedRepositories = @(Get-SgInstalledGitHubRepositoryIdentities $config $git)
    $repositories = @(Select-SgGitHubCloneCandidates $repositories $installedRepositories)
    if ($repositories.Count -eq 0) {
        Write-SgInfo 'All available GitHub repositories are already installed in the ShipGlows workspace.'
        return
    }
    $labels = @($repositories | ForEach-Object {
        $visibility = if ($_.isPrivate) { 'private' } else { 'public' }
        $description = if ($_.description) { " - $($_.description)" } else { '' }
        "$($_.nameWithOwner)  [$visibility]$description"
    })
    $selected = Read-SgChoice 'Search your GitHub repositories' $labels
    if (-not $selected) { return }
    $index = Get-SgSelectedIndex $labels $selected
    if ($index -lt 0) { throw 'The selected GitHub repository could not be resolved.' }
    $repository = $repositories[$index]
    $name = @($repository.nameWithOwner -split '/')[-1]
    $destination = Join-Path $config.Workspace $name
    if (Test-Path -LiteralPath $destination) { throw "Clone destination already exists: $destination" }
    $temporaryDestination = Join-Path $config.Workspace (".$name.shipglows-clone-" + [guid]::NewGuid().ToString('N'))
    # Explicit HTTPS prevents a user's GitHub CLI SSH preference from making
    # the picker depend on their local SSH configuration or keys. Authentication
    # remains owned by GitHub CLI.
    try {
        & $gh repo clone $repository.url $temporaryDestination
        if ($LASTEXITCODE -ne 0) { throw 'GitHub repository clone failed.' }
        Move-Item -LiteralPath $temporaryDestination -Destination $destination -ErrorAction Stop
        Clear-SgProjectCatalogCache $config
    } catch {
        if (Test-Path -LiteralPath $temporaryDestination) {
            Remove-Item -LiteralPath $temporaryDestination -Recurse -Force -ErrorAction SilentlyContinue
        }
        throw
    }
    Register-SgClonedProject $destination
}

function Invoke-CloneUrl {
    Initialize-SgGitTools
    $url = if ($RepositoryUrl) { $RepositoryUrl } else { Read-SgInput 'Git URL' 'https://github.com/owner/repository.git' }
    if (-not $url) { return }
    if (-not (Test-SgGitUrl $url)) { throw 'Only HTTPS and SSH Git URLs without embedded credentials are accepted.' }
    if (-not $git) { throw 'Git is unavailable. Rerun the ShipGlows full installer.' }
    $name = (Split-Path ($url -replace '\.git$','') -Leaf)
    $destination = Join-Path $config.Workspace $name
    if (Test-Path -LiteralPath $destination) { throw "Clone destination already exists: $destination" }
    Ensure-SgDirectory $config.Workspace
    $temporaryDestination = Join-Path $config.Workspace (".$name.shipglows-clone-" + [guid]::NewGuid().ToString('N'))
    try {
        & $git clone -- $url $temporaryDestination
        if ($LASTEXITCODE -ne 0) { throw 'Git clone failed.' }
        Move-Item -LiteralPath $temporaryDestination -Destination $destination -ErrorAction Stop
        Clear-SgProjectCatalogCache $config
    } catch {
        if (Test-Path -LiteralPath $temporaryDestination) {
            Remove-Item -LiteralPath $temporaryDestination -Recurse -Force -ErrorAction SilentlyContinue
        }
        throw
    }
    Register-SgClonedProject $destination
}

function Invoke-Clone {
    if ($RepositoryUrl -or -not $choiceUiAvailable) { Invoke-CloneUrl; return }
    $choice = Read-SgChoice 'Clone a repository' @('Browse my GitHub repositories','Enter a Git URL','Back')
    switch ($choice) {
        'Browse my GitHub repositories' { Invoke-SgGitHubClone }
        'Enter a Git URL' { Invoke-CloneUrl }
        default { return }
    }
}

# Each target keeps its own launch logs; without a requested target every target's latest launch is shown.
function Invoke-Logs($entry) {
    $target = Get-SgRequestedTarget
    $sessions = @(Get-SgEntrySessions $entry | Where-Object { (-not $target -or [string]$_.target -eq $target) -and $_.PSObject.Properties['logPath'] -and $_.logPath })
    if ($sessions.Count -eq 0) {
        if ($target -or -not $entry.logPath) { Write-SgWarn "No log file is registered for this project$(if ($target) { " and the $target target" })."; return }
        $sessions = @($entry)
    }
    $tail = if ($sessions.Count -gt 1) { 40 } else { 80 }
    foreach ($session in @($sessions | Sort-Object -Property @{Expression={ if ($_.PSObject.Properties['target']) { [string]$_.target } else { '' } }})) {
        $logs = Get-SgSessionLogFiles $session
        if ($session.PSObject.Properties['target'] -and $session.target) { Write-Host "=== $($session.target) | $($session.status) | $($logs.Directory) ===" -ForegroundColor Cyan }
        if ($logs.Out -and (Test-Path -LiteralPath $logs.Out)) { Get-Content -LiteralPath $logs.Out -Tail $tail }
        if ($logs.Err -and (Test-Path -LiteralPath $logs.Err)) { Write-Host '--- stderr ---' -ForegroundColor Yellow; Get-Content -LiteralPath $logs.Err -Tail $tail }
    }
}

function Open-SgManagedProject([object]$Entry) {
    Open-SgProject $config $Entry | Out-Null
}

# Without an explicit target, s open picks one session (often the desktop app); a running
# Tauri Android session beside it still needs its USB link restored after a cable replug.
function Open-SgAndroidCompanionSessions([object]$Entry, [object]$Opened) {
    if (Get-SgRequestedTarget) { return }
    if ($Opened -and $Opened.PSObject.Properties['target'] -and [string]$Opened.target -eq 'android') { return }
    foreach ($session in @(Get-SgEntrySessions $Entry)) {
        if ([string]$session.target -ne 'android' -or [string]$session.status -ne 'running') { continue }
        Open-SgManagedProject (Get-SgSessionView $Entry $session)
    }
}

function Invoke-Navigate {
    $entry = Get-SelectedProject 'navigate'
    if (-not $entry) { return }
    $shell = $env:SHIPGLOWS_MANAGED_PWSH
    if (-not (Test-Path -LiteralPath $shell -PathType Leaf)) { throw 'The managed PowerShell runtime is unavailable for project navigation.' }

    Write-SgInfo "Opening a child PowerShell shell in $($entry.path). Type exit to return."
    Push-Location -LiteralPath $entry.path
    try { & $shell -NoLogo -NoProfile -ExecutionPolicy Bypass -NoExit }
    finally { Pop-Location }
}

function Get-SgUpdateSource {
    $statePath = Join-Path (Join-Path $env:USERPROFILE '.shipglows') 'development-channel.json'
    if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) {
        return [pscustomobject]@{ Channel='stable'; Root=''; Branch='main'; Upstream='origin/main'; Installer=''; Skills='managed' }
    }
    try { $state = [IO.File]::ReadAllText($statePath) | ConvertFrom-Json }
    catch { throw 'The ShipGlows developer-channel state is invalid; update stopped before bootstrap.' }
    if ($state.channel -cne 'linked' -or [string]::IsNullOrWhiteSpace([string]$state.root) -or -not [IO.Path]::IsPathRooted([string]$state.root)) {
        throw 'The ShipGlows developer-channel state is incomplete; update stopped before bootstrap.'
    }
    $root = [IO.Path]::GetFullPath([string]$state.root)
    $installer = Join-Path $root 'install-shipglows.ps1'
    if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) {
        throw 'The linked ShipGlows checkout is incomplete; update stopped before bootstrap.'
    }
    $git = Get-SgApplication 'git.exe' @()
    if (-not $git) { throw 'Git is required to update a linked ShipGlows checkout.' }
    $insideWorkTree = (& $git -C $root rev-parse --is-inside-work-tree 2>$null).Trim()
    if ($LASTEXITCODE -ne 0 -or $insideWorkTree -ne 'true') {
        throw 'The linked ShipGlows checkout is incomplete; update stopped before bootstrap.'
    }
    $dirty = @(& $git -C $root status --porcelain)
    if ($LASTEXITCODE -ne 0) { throw 'The linked ShipGlows checkout could not be inspected.' }
    $branch = (& $git -C $root branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $branch) { throw 'The linked ShipGlows checkout is detached; update stopped before bootstrap.' }
    $upstream = (& $git -C $root rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' 2>$null).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $upstream) { throw "The linked ShipGlows branch '$branch' has no upstream; update stopped before bootstrap." }
    return [pscustomobject]@{ Channel='linked'; Root=$root; Branch=$branch; Upstream=$upstream; Installer=$installer; Skills='live'; Dirty=($dirty.Count -gt 0) }
}

function Show-SgUpdateStatus {
    $source = Get-SgUpdateSource
    $dirty = if ($source.PSObject.Properties['Dirty'] -and $source.Dirty) { 'dirty' } else { 'clean' }
    Write-Host "ShipGlows update status: channel=$($source.Channel) branch=$($source.Branch) upstream=$($source.Upstream) skills=$($source.Skills) source=$dirty" -ForegroundColor Cyan
    if ($source.Channel -eq 'linked') { Write-Host 'Linked skills already follow the checkout. Start a new Codex or Claude session after source changes.' -ForegroundColor DarkGray }
}

function Get-SgDeveloperToolAllowlist {
    return @(Get-SgDeveloperToolWingetDefinitions | ForEach-Object { "$($_.Name) ($($_.PackageId))" }) + @(
        'pnpm',
        'ShipGlows-managed coding agents, service CLIs, wrappers, and Playwright runtime'
    )
}

function Get-SgDeveloperToolWingetDefinitions {
    return @(
        [pscustomobject]@{Name='Git';PackageId='Git.Git'},
        [pscustomobject]@{Name='GitHub CLI';PackageId='GitHub.cli'},
        [pscustomobject]@{Name='Node.js LTS and bundled npm';PackageId='OpenJS.NodeJS.LTS'},
        [pscustomobject]@{Name='mise';PackageId='jdx.mise'},
        [pscustomobject]@{Name='uv';PackageId='astral-sh.uv'},
        [pscustomobject]@{Name='Google Cloud CLI';PackageId='Google.CloudSDK'},
        [pscustomobject]@{Name='Doppler CLI';PackageId='Doppler.Doppler'}
    )
}

function Write-SgRegistryLockState([object]$Lock) {
    if (-not $Lock.Busy) {
        Write-SgInfo "Registry lock is free ($($Lock.Path))."
        if ($Lock.OwnerPid) { Write-SgWarn "A stale holder record remains (pid $($Lock.OwnerPid), $($Lock.OwnerOperation)); the next lock owner replaces it." }
    } elseif ($Lock.OwnerPid) {
        $state = if ($Lock.OwnerAlive) { 'alive' } else { 'exited' }
        Write-SgWarn "Registry lock is held by pid $($Lock.OwnerPid) ($state), $($Lock.OwnerOperation), since $($Lock.OwnerSince)"
        Write-Host "    $($Lock.OwnerCommand)" -ForegroundColor DarkGray
    } else {
        Write-SgWarn 'Registry lock is held by a process that did not record itself (older ShipGlows CLI or external process).'
    }
}

function Confirm-SgProcessStop([object[]]$Rows, [string]$Prompt) {
    if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected) {
        Write-SgWarn 'Nothing was stopped: stopping processes requires an interactive console for explicit confirmation.'
        return $false
    }
    $choice = Read-Host "$Prompt [y/N]"
    if ($choice.Trim().ToLowerInvariant() -notin @('y','yes','o','oui')) { Write-SgInfo 'Cancelled; nothing was stopped.'; return $false }
    foreach ($row in @($Rows)) { Stop-SgProcessTree ([int]$row.Pid); Write-SgInfo "Stopped pid $($row.Pid) ($($row.Role)) and its child processes." }
    return $true
}

function Format-SgRuntimeProcessRow([object]$Row) {
    $holder = if ($Row.LockHolder) { ' [holds registry lock]' } else { '' }
    return '{0,6}  {1,-18} {2,-9} {3:yyyy-MM-dd HH:mm}  {4}{5}' -f $Row.Pid, $Row.Role, $Row.State, $Row.StartedAt, $Row.Detail, $holder
}

# s doctor lists every managed PowerShell process and offers to stop only the orphans.
function Invoke-SgDoctor {
    $report = Get-SgRuntimeProcessReport $config
    $portReport = Get-SgPortExclusionReport $config
    if ($Json) { $report | Add-Member -NotePropertyName Ports -NotePropertyValue $portReport -PassThru | ConvertTo-Json -Depth 5; return }
    Write-SgRegistryLockState $report.Lock
    Write-Host ''
    Write-Host 'Windows-excluded TCP port ranges' -ForegroundColor Cyan
    if (-not $portReport.Ranges.Count) { Write-Host '  none' }
    else { Write-Host ('  ' + (($portReport.Ranges | ForEach-Object { "$($_.Start)-$($_.End)" }) -join ', ')) -ForegroundColor Gray }
    if ($portReport.Affected.Count) {
        Write-SgWarn "$($portReport.Affected.Count) registered port(s) fall inside a Windows-excluded range and cannot be bound; the next s start reassigns a free port automatically."
        foreach ($item in $portReport.Affected) { Write-Host ('  {0,-6} {1,-40} {2} (range {3})' -f $item.Port, $item.Name, $item.Status, $item.Range) -ForegroundColor Yellow }
    } else { Write-SgInfo 'No registered port is inside a Windows-excluded range.' }
    if ($portReport.DynamicOverlap) {
        $overlap = $portReport.DynamicOverlap
        Write-SgWarn "Windows hands out ephemeral TCP ports $($overlap.DynamicStart)-$($overlap.DynamicEnd), which covers managed ports $($overlap.Start)-$($overlap.End): Dart DDS, Flutter debug services and other port-0 binds can take a project's configured port. Restore the Windows default from an elevated PowerShell: $($overlap.Command)"
    }
    Write-Host ''
    Write-Host 'Managed PowerShell processes' -ForegroundColor Cyan
    if (-not $report.Processes.Count) { Write-Host '  none' }
    foreach ($row in $report.Processes) { Write-Host (Format-SgRuntimeProcessRow $row) -ForegroundColor $(if ($row.State -in @('orphan','stale')) { 'Yellow' } else { 'Gray' }) }
    $orphans = @($report.Processes | Where-Object State -eq 'orphan')
    Write-Host ''
    $stale = @($report.Processes | Where-Object State -eq 'stale')
    if ($stale.Count) { Write-SgWarn "$($stale.Count) process(es) belong to an ended session; stop them with the s stop command shown, which proves their extinction." }
    if (-not $orphans.Count) { Write-SgInfo 'No orphan ShipGlows process. Each running session normally owns a supervisor and an exit watcher.'; return }
    [void](Confirm-SgProcessStop $orphans "Stop $($orphans.Count) orphan process(es) and their children?")
}

function Import-SgDiskHygieneModule {
    if (-not (Get-Command Get-SgDiskHygienePlan -ErrorAction SilentlyContinue)) {
        Import-Module (Join-Path $PSScriptRoot 'ShipGlows.DiskHygiene.psm1') -Force -DisableNameChecking
    }
}

# s disk measures; s disk clean applies the plan after confirmation, or unattended from the scheduled task.
function Invoke-SgDisk([switch]$Clean) {
    Import-SgDiskHygieneModule
    $entries = @((Read-SgRegistry $config).projects)
    $report = Get-SgDiskHygienePlan $entries
    $reportPath = Join-Path $config.RuntimeDirectory 'disk-hygiene.json'
    if ($Json -and -not $Clean) { $report | ConvertTo-Json -Depth 6; return }
    $volume = $report.Volume
    $color = switch ($volume.State) { 'healthy' { 'Green' } 'warning' { 'Yellow' } default { 'Red' } }
    if (-not $Unattended) {
        Write-Host ''
        Write-Host ("Disk {0}  {1} free of {2}  ({3}% used, {4})" -f $volume.Drive, (Format-SgBytes $volume.FreeBytes), (Format-SgBytes $volume.TotalBytes), $volume.UsedPercent, $volume.State) -ForegroundColor $color
        Write-Host ''
        Write-Host 'Caches' -ForegroundColor Cyan
        foreach ($cache in @($report.Caches | Sort-Object Bytes -Descending)) {
            $over = if ($cache.Budget -gt 0 -and $cache.Bytes -gt $cache.Budget) { "  over budget ($(Format-SgBytes $cache.Budget))" } else { '' }
            Write-Host ('  {0,10}  {1}{2}' -f (Format-SgBytes $cache.Bytes), $cache.Label, $over) -ForegroundColor $(if ($over) { 'Yellow' } else { 'Gray' })
        }
        if (@($report.VirtualDisks).Count) {
            Write-Host 'Virtual disks (grow but never shrink on their own; compact them manually when far above their content)' -ForegroundColor Cyan
            foreach ($disk in @($report.VirtualDisks)) { Write-Host ('  {0,10}  {1}' -f (Format-SgBytes $disk.Bytes), $disk.Label) -ForegroundColor Gray }
        }
        Write-Host ''
        Write-Host 'Cleanup plan' -ForegroundColor Cyan
        if (-not @($report.Plan).Count) { Write-SgInfo 'Nothing to clean: no forgotten session, stale build output, unused Gradle version or cache over budget.' }
        foreach ($item in @($report.Plan)) {
            $size = if ($item.Bytes -gt 0) { Format-SgBytes $item.Bytes } else { '' }
            Write-Host ('  {0,10}  {1}' -f $size, $item.Label)
        }
        if (@($report.Plan).Count) { Write-Host ("  Measured reclaimable: {0}" -f (Format-SgBytes $report.ReclaimableBytes)) -ForegroundColor DarkGray }
    }
    if (-not $Clean) {
        if (@($report.Plan).Count) { Write-SgInfo 'Run s disk clean to apply this plan.' }
        return
    }
    if (-not @($report.Plan).Count) {
        if ($Unattended) { $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding utf8 }
        return
    }
    if (-not $Unattended) {
        if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected) { Write-SgWarn 'Nothing was cleaned: run s disk clean in an interactive console, or the scheduled task (s disk schedule).'; return }
        $choice = Read-Host "Apply these $(@($report.Plan).Count) action(s)? [y/N]"
        if ($choice.Trim().ToLowerInvariant() -notin @('y','yes','o','oui')) { Write-SgInfo 'Cancelled; nothing was changed.'; return }
    }
    $stop = { param($Path, $Target) Stop-SgProject $config $Path -Target $Target -Reason 'disk-hygiene' }
    $outcome = Invoke-SgDiskHygienePlan $report $entries $stop -Unattended:$Unattended
    [pscustomobject]@{ Report=$report; Outcome=$outcome } | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding utf8
    if ($Unattended) { return }
    foreach ($result in @($outcome.Results)) {
        if ($result.Status -eq 'done') { Write-SgInfo "Done: $($result.Label)" } else { Write-SgWarn "Failed: $($result.Label) $($result.Detail)" }
    }
    Write-SgInfo ("Freed {0}; {1} now free." -f (Format-SgBytes ([Math]::Max(0, $outcome.FreedBytes))), (Format-SgBytes $outcome.Volume.FreeBytes))
}

function Invoke-SgDiskSchedule {
    Import-SgDiskHygieneModule
    $launcher = Join-Path $env:USERPROFILE '.shipglows\runtime\bin\s.cmd'
    $name = Register-SgDiskHygieneTask $launcher
    Write-SgInfo "Scheduled task '$name' registered: daily at 04:00 (or at next logon if missed), runs s disk clean -Unattended. Last result: $(Join-Path $config.RuntimeDirectory 'disk-hygiene.json')"
}

# s unlock names the registry lock holder and stops it only after confirmation.
function Invoke-SgUnlock {
    $report = Get-SgRuntimeProcessReport $config
    Write-SgRegistryLockState $report.Lock
    if (-not $report.Lock.Busy) { return }
    $holder = @($report.Processes | Where-Object LockHolder)
    if (-not $holder.Count) {
        if ($report.Lock.OwnerPid -and $report.Lock.OwnerAlive) { Write-SgWarn "pid $($report.Lock.OwnerPid) is not a managed ShipGlows process; stop it yourself if it is safe." }
        else { Write-SgWarn "The holder is unknown. Run 's doctor' to list orphan ShipGlows processes." }
        return
    }
    $row = $holder[0]
    Write-Host (Format-SgRuntimeProcessRow $row)
    if ($row.Role -in @('supervisor','flutter-supervisor') -and $row.State -eq 'healthy') { Write-SgWarn "Stopping it also stops the running session $($row.Detail)." }
    if (Confirm-SgProcessStop @($row) "Stop pid $($row.Pid) to release the registry lock?") {
        Start-Sleep -Milliseconds 300
        Write-SgRegistryLockState (Get-SgRegistryLockState $config)
    }
}

function Show-SgDeveloperToolsStatus {
    Write-Host 'ShipGlows developer-tool update status (read-only)' -ForegroundColor Cyan
    Write-Host 'Managed scope:' -ForegroundColor DarkGray
    Get-SgDeveloperToolAllowlist | ForEach-Object { Write-Host "  - $_" }
    Write-Host 'Project manifests, lockfiles, node_modules, SDK licences, IDEs, and Windows Update are excluded.' -ForegroundColor DarkGray

    $toolModule = Join-Path $PSScriptRoot 'ShipGlows.MobileToolchain.psm1'
    if (-not (Test-Path -LiteralPath $toolModule -PathType Leaf)) { throw 'The bounded tool-status runner is unavailable.' }
    Import-Module $toolModule -Force -DisableNameChecking

    $winget = Get-SgApplication 'winget.exe'
    if ($winget) {
        Write-Host ''; Write-Host 'WinGet allowlisted update preview:' -ForegroundColor Cyan
        foreach ($definition in Get-SgDeveloperToolWingetDefinitions) {
            $result = Invoke-SgBoundedProcess -File $winget -Arguments @('list','--id',$definition.PackageId,'--exact','--source','winget','--upgrade-available','--disable-interactivity') -TimeoutSeconds 60
            Write-Host "$($definition.Name):" -ForegroundColor DarkGray
            if ($result.TimedOut) { Write-SgWarn '  preview timed out.' }
            elseif ($result.Output) { Write-Host $result.Output.Trim() }
            elseif ($result.ExitCode -ne 0) { Write-Host '  no available update was reported.' -ForegroundColor Green }
            else { Write-Host '  no available update was reported.' -ForegroundColor Green }
        }
    } else { Write-SgWarn 'WinGet is unavailable; WinGet-managed tools could not be checked.' }

    $npm = Get-SgApplication 'npm.cmd'
    if ($npm) {
        foreach ($definition in @(@{Name='npm';Command=$npm},@{Name='pnpm';Command=(Get-SgApplication 'pnpm.cmd')})) {
            $installed = if ($definition.Command) { Invoke-SgBoundedProcess -File $definition.Command -Arguments @('--version') -TimeoutSeconds 30 } else { $null }
            $latest = Invoke-SgBoundedProcess -File $npm -Arguments @('view',"$($definition.Name)@latest",'version','--registry=https://registry.npmjs.org/') -TimeoutSeconds 45
            $installedText = if ($installed -and -not $installed.TimedOut -and $installed.ExitCode -eq 0) { $installed.Output.Trim() } else { 'unavailable' }
            $latestText = if (-not $latest.TimedOut -and $latest.ExitCode -eq 0) { $latest.Output.Trim() } else { 'unavailable' }
            Write-Host "$($definition.Name): installed=$installedText latest=$latestText"
        }
    } else { Write-SgWarn 'npm is unavailable; npm and pnpm registry versions could not be checked.' }
}

function Invoke-SgDeveloperToolsUpdate {
    if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected) {
        throw 'Developer-tool updates require an interactive console for explicit confirmation.'
    }
    Write-Host 'ShipGlows will update only these global developer-tool surfaces:' -ForegroundColor Cyan
    Get-SgDeveloperToolAllowlist | ForEach-Object { Write-Host "  - $_" }
    Write-Host 'No project dependency, manifest, lockfile, credential, SDK licence, IDE, or Windows Update will be changed.' -ForegroundColor DarkGray
    $choice = Read-Host 'Update global developer tools now? [y/N]'
    if ($choice.Trim().ToLowerInvariant() -notin @('y','yes','o','oui')) { Write-SgInfo 'Developer-tool update cancelled; nothing was changed.'; return }

    $shipglowsDir = Split-Path -Parent $PSScriptRoot
    $installer = Join-Path $shipglowsDir 'cli\windows\install-devserver.ps1'
    if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) { throw 'The installed ShipGlows developer-tool convergence engine is unavailable; run s update first.' }
    Write-SgInfo 'Updating global developer tools without changing the ShipGlows update channel...'
    & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $installer -ShipglowsDir $shipglowsDir -UpdateDeveloperTools
    if ($LASTEXITCODE -ne 0) { throw 'Developer-tool update failed.' }
    Write-SgInfo 'Developer-tool update completed. Open a fresh shell before using updated global commands.'
}

function Invoke-SgUpdate {
    # The linked installer archives committed content only, so uncommitted files are never touched.
    $source = Get-SgUpdateSource
    if ($source.Channel -eq 'linked') {
        if ($source.Dirty) { Write-SgWarn "Uncommitted changes in $($source.Root) are not included; only committed $($source.Branch) is installed." }
        $installerPath = $source.Installer
        # A linked checkout is the maintainer channel, not an ordinary runtime
        # install.  Preserve that surface so its live Codex skills are
        # reconciled after the runtime payload is refreshed.
        $installerArguments = @('-InstallMode','full','-InstallSurface','maintainer','-Branch',$source.Branch,'-SourceCheckout',$source.Root)
    } else {
        if (-not $curl) { $script:curl = Get-SgApplication 'curl.exe' @((Join-Path $env:WINDIR 'System32\curl.exe')) }
        if (-not $curl) { throw 'curl.exe is unavailable. Download install-shipglows.ps1 from the official ShipGlows repository.' }
        $installerUrl = 'https://raw.githubusercontent.com/commandglows/shipglows/main/install-shipglows.ps1'
        $installerPath = $null
        $installerArguments = @('-InstallMode','full')
    }
    $tempRoot = Join-Path ([IO.Path]::GetTempPath()) ("shipglows-update-" + [guid]::NewGuid().ToString('N'))
    $shipglowsDir = Split-Path -Parent $PSScriptRoot

    try {
        if ($source.Channel -eq 'stable') {
            [void][IO.Directory]::CreateDirectory($tempRoot)
            $installerPath = Join-Path $tempRoot 'install-shipglows.ps1'
            Write-SgInfo 'Downloading the current ShipGlows Windows installer...'
            & $curl --proto '=https' --tlsv1.2 -fsSL $installerUrl -o $installerPath
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $installerPath -PathType Leaf)) {
                throw 'ShipGlows installer download failed.'
            }
        }
        $parseTokens = $null
        $parseErrors = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile(
            $installerPath,
            [ref]$parseTokens,
            [ref]$parseErrors
        )
        if ($parseErrors -and $parseErrors.Count -gt 0) {
            throw 'The downloaded ShipGlows installer failed PowerShell syntax validation.'
        }

        Write-SgInfo "Updating ShipGlows from $($source.Channel) channel ($($source.Branch))..."
        & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $installerPath @installerArguments -ShipglowsDir $shipglowsDir
        if ($LASTEXITCODE -ne 0) { throw 'ShipGlows update failed.' }
        Write-SgInfo 'Update completed. Run s again to use the updated CLI.'
    } finally {
        if ($source.Channel -eq 'stable' -and (Test-Path -LiteralPath $tempRoot)) {
            Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Get-SgAuthenticationMenuState {
    param($Definition)
    $runner = { param($File,$Arguments,$TimeoutSeconds) Invoke-SgBoundedProcess -File $File -Arguments $Arguments -TimeoutSeconds $TimeoutSeconds }
    return Get-SgAuthenticationState -Definition $Definition -Runner $runner
}

function Invoke-SgAuthenticationMenu {
    Import-SgAuthenticationModule
    while ($true) {
        $definitions = @(Get-SgAuthenticationDefinitions)
        $labels = New-Object 'System.Collections.Generic.List[string]'
        $byLabel = @{}
        foreach ($definition in $definitions) {
            $label = "$($definition.Category) - $($definition.Name)"
            [void]$labels.Add($label); $byLabel[$label] = $definition
        }
        [void]$labels.Add('0  Back to menu')
        if ($choiceUiAvailable) {
            $selected = Read-SgChoice 'Authentication - official CLI flows only' $labels.ToArray()
            if (-not $selected -or $selected -eq '0  Back to menu') { return }
        } else {
            Write-Host ''; for($i=0;$i -lt $definitions.Count;$i++){Write-Host ("[{0}] {1}" -f ($i+1),$labels[$i])}; Write-Host '[0] Back to menu'
            $number=Read-Host 'Tool number'; if($number -eq '0'){return}; if($number -notmatch '^\d+$' -or [int]$number -lt 1 -or [int]$number -gt $definitions.Count){Write-SgWarn 'Invalid tool number.';continue}; $selected=$labels[[int]$number-1]
        }
        $definition = $byLabel[$selected]
        $command = Get-SgApplication $definition.Command @()
        if (-not $command) { Write-SgWarn "$($definition.Name) CLI is unavailable. Rerun the full installer."; continue }
        if ($definition.LoginMode -eq 'project') { Write-SgWarn "$($definition.Name) authentication is project-scoped. Navigate to the project and run its official development command."; continue }
        $state = Get-SgAuthenticationMenuState $definition
        $header = "$($definition.Name) authentication [$($state.Status)]"
        $action = if($choiceUiAvailable){Read-SgChoice $header @('Connect or reconnect','Logout','Back')}else{Write-Host $header; Read-Host 'Choose connect, logout, or back'}
        if (-not $action -or $action -match '^(Back|back)$') { continue }
        if ($action -match '^(Logout|logout)$') {
            $confirm=(Read-Host "Logout $($definition.Name) on this Windows account? [y/N]").Trim().ToLowerInvariant()
            if($confirm -notin @('y','yes')){Write-SgInfo 'Logout cancelled.';continue}
            if(-not @($definition.LogoutArguments).Count){Write-SgWarn "$($definition.Name) has no safe native logout command; use its own account UI.";continue}
            & $command @($definition.LogoutArguments)
        } elseif ($definition.LoginMode -eq 'interactive-cli') {
            Write-SgInfo "$($definition.Name) will open its official interactive authentication flow. ShipGlows never reads or stores credentials."
            & $command
        } else {
            Write-SgInfo "$($definition.Name) will open its official authentication flow. ShipGlows never reads or stores credentials."
            & $command @($definition.LoginArguments)
            if($definition.Name -eq 'GitHub' -and $LASTEXITCODE -eq 0){& $command auth setup-git}
        }
        if($LASTEXITCODE -ne 0){Write-SgWarn "$($definition.Name) authentication was cancelled, failed, or remains provider-managed."}else{Write-SgInfo "$($definition.Name) authentication flow finished; status will be refreshed locally."}
    }
}

$script:catalogRefreshPath = "$($config.ProjectIndexPath).refreshing"
$script:catalogRefreshObserved = $false
$script:backgroundRefreshStarted = $false
$script:updateStatusRefreshStarted = $false

function Start-SgBackgroundUpdateStatusRefresh {
    if ($script:updateStatusRefreshStarted) { return }
    $script:updateStatusRefreshStarted = $true
    $cachedStatus = Read-SgShipGlowsStatusCache $config
    if (Test-SgShipGlowsStatusCacheFresh $cachedStatus) { return }
    $paths = Get-SgRuntimeStatusPaths $config
    $claim = $null
    try { $claim = [IO.File]::Open($paths.RefreshPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None) }
    catch [IO.IOException] { return }
    finally { if ($claim) { $claim.Dispose() } }

    try {
        $startInfo = [Diagnostics.ProcessStartInfo]::new()
        $startInfo.FileName = $env:SHIPGLOWS_MANAGED_PWSH
        $startInfo.Arguments = "-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" refresh-update-status"
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $true
        $startInfo.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
        $startInfo.RedirectStandardInput = $true
        $startInfo.RedirectStandardOutput = $true
        $startInfo.RedirectStandardError = $true
        $process = [Diagnostics.Process]::Start($startInfo)
        if (-not $process) { throw 'Background ShipGlows update check did not start.' }
        $process.StandardInput.Close()
        $process.Dispose()
    } catch {
        Remove-Item -LiteralPath $paths.RefreshPath -Force -ErrorAction SilentlyContinue
        $script:updateStatusRefreshStarted = $false
    }
}

function Complete-SgBackgroundCatalogRefresh {
    if ($script:catalogRefreshObserved -and -not (Test-Path -LiteralPath $script:catalogRefreshPath -PathType Leaf)) {
        if (-not (Test-SgProjectCatalogRefreshRequired $config -DiskOnly)) {
            Clear-SgProjectCatalogMemoryCache $config
        } else {
            # Allow the next menu iteration to retry a failed or invalidated
            # refresh instead of pinning stale state for the whole session.
            $script:backgroundRefreshStarted = $false
        }
        $script:catalogRefreshObserved = $false
    }
}

function Start-SgBackgroundCatalogRefresh {
    if ($script:backgroundRefreshStarted) { return }
    $script:backgroundRefreshStarted = $true
    if (Test-Path -LiteralPath $script:catalogRefreshPath -PathType Leaf) {
        if (((Get-Date) - (Get-Item -LiteralPath $script:catalogRefreshPath).LastWriteTime).TotalMinutes -lt 5) { $script:catalogRefreshObserved = $true; return }
        Remove-Item -LiteralPath $script:catalogRefreshPath -Force -ErrorAction SilentlyContinue
    }
    $claim = $null
    try { $claim = [IO.File]::Open($script:catalogRefreshPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None) }
    catch [IO.IOException] { $script:catalogRefreshObserved = $true; return }
    finally { if ($claim) { $claim.Dispose() } }

    $refresher = Join-Path $PSScriptRoot 'ShipGlows.ProjectCatalogRefresh.ps1'
    $powershell = $env:SHIPGLOWS_MANAGED_PWSH
    if (-not (Test-Path -LiteralPath $refresher -PathType Leaf) -or $refresher -match '["\r\n]') {
        Remove-Item -LiteralPath $script:catalogRefreshPath -Force -ErrorAction SilentlyContinue
        $script:backgroundRefreshStarted = $false
        return
    }
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $powershell
    $startInfo.Arguments = "-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$refresher`""
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
    $startInfo.RedirectStandardInput = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.EnvironmentVariables['SHIPGLOWS_CATALOG_WORKSPACE'] = $config.Workspace
    $startInfo.EnvironmentVariables['SHIPGLOWS_CATALOG_RUNTIME'] = $config.RuntimeDirectory
    try {
        $process = [Diagnostics.Process]::Start($startInfo)
        if (-not $process) { throw 'Background refresh process did not start.' }
        $process.StandardInput.Close()
        $process.Dispose()
        $script:catalogRefreshObserved = $true
    } catch {
        Remove-Item -LiteralPath $script:catalogRefreshPath -Force -ErrorAction SilentlyContinue
        $script:backgroundRefreshStarted = $false
    }
}

function Wait-SgBackgroundCatalogRefresh {
    $deadline = (Get-Date).AddSeconds(10)
    while ((Test-Path -LiteralPath $script:catalogRefreshPath -PathType Leaf) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 50 }
}

function Invoke-Menu {
    $menuItems = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'shipglows-menu.txt'))
    $pendingSelection = $InitialMenuSelection
    if ($MenuSessionRequestPath) {
        # The dedicated native frontend owns the warming session until it
        # supplies one validated key. Background refresh prepares the snapshot;
        # console input and action handlers start only after handoff.
        $parent = $null
        try {
            $parent = Get-Process -Id $MenuSessionParentId -ErrorAction Stop
            if ($parent.StartTime.ToUniversalTime().Ticks -ne $MenuSessionParentStartTicks) { return }
            if ([IO.File]::Exists($MenuSessionRequestPath) -and [IO.File]::ReadAllText($MenuSessionRequestPath).Trim() -ceq '0') { return }
            Start-SgBackgroundCatalogRefresh
            Start-SgBackgroundUpdateStatusRefresh
            while (-not [IO.File]::Exists($MenuSessionRequestPath)) {
                if ($parent.HasExited) { return }
                Start-Sleep -Milliseconds 20
            }
            if ($parent.HasExited) { return }
            if ([IO.File]::GetAttributes($MenuSessionRequestPath) -band [IO.FileAttributes]::ReparsePoint) { throw 'Invalid menu session channel.' }
            $pendingSelection = [IO.File]::ReadAllText($MenuSessionRequestPath).Trim()
            if ($pendingSelection -cnotmatch '^[1-9nartu0]$') { throw 'Invalid menu session selection.' }
            if ($pendingSelection -ceq '0') { return }
            $acceptedPath = $MenuSessionRequestPath.Substring(0, $MenuSessionRequestPath.Length - '.request'.Length) + '.accepted'
            [IO.File]::WriteAllText($acceptedPath, '1', [Text.Encoding]::ASCII)
        } finally { if ($parent) { $parent.Dispose() } }
    }
    while ($true) {
        Complete-SgBackgroundCatalogRefresh
        Start-SgBackgroundCatalogRefresh
        Start-SgBackgroundUpdateStatusRefresh
        if (-not [string]::IsNullOrEmpty($pendingSelection)) {
            $choice = $pendingSelection
            $pendingSelection = ''
        } elseif ($choiceUiAvailable) {
            $selected = Read-SgChoice 'What do you want to do?' $menuItems
            if (-not $selected) { continue }
            $choice = $selected.Substring(0,1)
        } else {
            Write-Host ''; Write-Host '1) Clone  2) Register  3) Start  4) Stop  5) Restart  6) Logs  7) Open  8) Stop all  9) Unregister  n) Navigate  a) Authentication  r) Refresh  t) Update tools  u) Update ShipGlows  0) Quit ShipGlows'
            $choice = Read-Host 'Choice'
        }
        # The user's think time is the refresh window. Adopt a completed
        # background snapshot before dispatch without delaying the command.
        Complete-SgBackgroundCatalogRefresh
        try {
            switch ($choice) {
                '1' { Invoke-Clone }
                '2' { $path = Read-SgInput 'Project path' $config.Workspace; if ($path) { Invoke-SgRegisterProject $path } }
                '3' { $entry = Get-SelectedProject 'start'; if ($entry) { Invoke-SgRequiredStart $entry.path $Port | Out-Null } }
                '4' { $entry = Get-SelectedProject 'stop'; if ($entry) { [void](Stop-SgProject $config $entry.path) } }
                '5' { $entry = Get-SelectedProject 'restart'; if ($entry) { Invoke-SgRequiredStart $entry.path $Port -Restart | Out-Null } }
                '6' { $entry = Get-SelectedProject 'logs'; if ($entry) { Invoke-Logs $entry } }
                '7' { $entry = Get-SelectedProject 'open'; if ($entry) { Open-SgManagedProject (Resolve-SgTargetView $entry) } }
                '8' { foreach ($entry in @(Read-SgRegistry $config).projects) { [void](Stop-SgProject $config $entry.path) } }
                '9' { $entry = Get-SelectedRegisteredProject 'Choose a stopped project to unregister'; if ($entry) { Unregister-SgProject $config $entry.path } }
                'n' { Invoke-Navigate }
                'a' { Invoke-SgAuthenticationMenu }
                'r' { Wait-SgBackgroundCatalogRefresh; Get-SgProjectCatalog $config -ForceRefresh | Out-Null }
                't' { Invoke-SgDeveloperToolsUpdate; return }
                'u' { Invoke-SgUpdate; return }
                '0' { return }
                default { Write-SgWarn 'Unknown choice.' }
            }
        } catch { Write-SgCommandFailure $_ }
        if ($choice -eq 'u') { return }
        if (-not $choiceUiAvailable) { Read-Host 'Press Enter to continue' | Out-Null }
    }
}

# A deliberate `throw '<message>'` is a diagnosis; anything else (null method call, .NET exception,
# parameter binding) is a defect, so its script stack trace is shown with the message.
function Write-SgCommandFailure([System.Management.Automation.ErrorRecord]$Record) {
    Write-SgError $Record.Exception.Message
    if ([string]$Record.FullyQualifiedErrorId -cne [string]$Record.Exception.Message -and $Record.ScriptStackTrace) {
        Write-SgError "Unexpected error ($($Record.FullyQualifiedErrorId)); stack trace:`n$($Record.ScriptStackTrace)"
    }
}

# PowerShell completes parameter names by prefix, so `-Target android` silently binds -TargetUrl.
# Lab-only parameters are refused elsewhere instead of being ignored by the action.
$script:SgLabOnlyParameters = [ordered]@{
    TargetUrl = @('extension-lab')
    ClickSelector = @('extension-lab','obsidian-lab')
    VisualSelector = @('extension-lab','obsidian-lab')
    Screenshot = @('extension-lab','obsidian-lab')
    Headless = @('extension-lab','obsidian-lab')
    InteractionCommand = @('obsidian-lab')
}
function Assert-SgActionParameters([string]$ActionName, [string[]]$BoundNames) {
    foreach ($name in @($BoundNames)) {
        if (-not $script:SgLabOnlyParameters.Contains($name)) { continue }
        $allowed = @($script:SgLabOnlyParameters[$name])
        if ($ActionName -notin $allowed) {
            $hint = if ($name -eq 'TargetUrl') { ' To stop or restart one Tauri target, use -TauriDevice windows|android.' } else { '' }
            throw "-$name only applies to s $($allowed -join ' / s '), not s $ActionName (PowerShell may have completed a shorter name such as -Target).$hint"
        }
    }
}

function Write-SgDevServerEnvelopeResult([string]$OperationAction, [object]$Data, [string[]]$NextActions = @(), [string[]]$OperatorActions = @()) {
    $cmdId = "devserver.$($OperationAction.Replace('-', '_'))"
    Write-SgEnvelope (ConvertTo-SgSuccessEnvelope $cmdId $Data $NextActions $OperatorActions)
}

try {
    Assert-SgActionParameters $Action @($PSBoundParameters.Keys)
    switch ($Action) {
        'menu' { Invoke-Menu }
        'dashboard' {
            if ($Envelope) {
                $registry = Reconcile-SgRegistry $config
                Write-SgDevServerEnvelopeResult 'dashboard' ([ordered]@{ projects = @($registry.projects) })
            } else {
                Show-SgWindowsDashboard; Start-SgBackgroundUpdateStatusRefresh
            }
        }
        'status' {
            if ($ProjectPath) {
                $path = ConvertTo-SgCanonicalPath $ProjectPath -AllowMissing
                $entry = @((Reconcile-SgRegistry $config).projects | Where-Object { $_.path -eq $path }) | Select-Object -First 1
                if (-not $entry) { throw "Project is not registered: $path" }
                if ($Json -or $Envelope) {
                    # Each target reports the log files actually being written (live Flutter supervisor logs while they exist).
                    $targets = @(Get-SgEntrySessions $entry | ForEach-Object { $view = $_ | Select-Object *; $logs = Get-SgSessionLogFiles $_; $view | Add-Member -NotePropertyName logPath -NotePropertyValue $(if ($logs.Out) { $logs.Out } else { $null }) -Force; $view | Add-Member -NotePropertyName errorLogPath -NotePropertyValue $(if ($logs.Err) { $logs.Err } else { $null }) -Force; $view | Add-Member -NotePropertyName logDirectory -NotePropertyValue $(if ($logs.Directory) { $logs.Directory } else { $null }) -Force; $view })
                    $payload = [pscustomobject]@{ name=[string]$entry.name; path=[string]$entry.path; kind=[string]$entry.kind; status=$(if (@(Get-SgLiveSessions $entry).Count -eq 0 -and (Test-SgProjectSurfaceMissing $entry)) { 'missing' } else { [string]$entry.status }); port=[int]$entry.port; targets=$targets }
                    if ($Envelope) { Write-SgDevServerEnvelopeResult 'status' $payload }
                    else { $payload | ConvertTo-Json -Depth 6 }
                } else { Show-SgProjectStatus $entry }
            } elseif ($Envelope) {
                $registry = Reconcile-SgRegistry $config
                Write-SgDevServerEnvelopeResult 'status' ([ordered]@{ projects = @($registry.projects) })
            } else { Show-SgWindowsDashboard }
        }
        'refresh' {
            Get-SgProjectCatalog $config -ForceRefresh | Out-Null
            $missingEntries = @(Get-SgMissingProjects $config)
            if ($Envelope) {
                $registry = Reconcile-SgRegistry $config
                $next = if ($missingEntries.Count -gt 0) { @('s unregister -Missing') } else { @() }
                Write-SgDevServerEnvelopeResult 'refresh' ([ordered]@{ projects = @($registry.projects); missing = @($missingEntries | ForEach-Object { [string]$_.path }) }) $next
            } else {
                Show-SgWindowsDashboard
                # Vanished folders are flagged, never purged: a folder can be briefly absent (offline drive, checkout in progress).
                if ($missingEntries.Count -gt 0) {
                    Write-SgWarn "$($missingEntries.Count) registered surface(s) have no folder anymore:"
                    foreach ($item in $missingEntries) { Write-Host "  $($item.path)" }
                    Write-SgInfo 'Next: run s unregister -Missing (or s unregister -ProjectPath <path>) to remove them.'
                }
            }
        }
        'clone' { Invoke-Clone }
        'register' {
            $path = if ($ProjectPath) { $ProjectPath } else { Read-SgInput 'Project path' $config.Workspace }
            if ($path) {
                if ($Envelope) {
                    $registered = @(Register-SgProject $config $path)
                    if ($registered.Count -eq 0) { throw "No runnable surface was registered for: $path" }
                    Write-SgDevServerEnvelopeResult 'register' ([ordered]@{ registered = $registered }) @("s status -ProjectPath $path -Envelope")
                } else { Invoke-SgRegisterProject $path }
            }
        }
        'unregister' {
            if ($Missing) {
                $missingBefore = @(Get-SgMissingProjects $config)
                Unregister-SgMissingProjects $config
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'unregister' ([ordered]@{ missingCount = $missingBefore.Count; unregistered = $true }) }
            } elseif ($ProjectPath) {
                Unregister-SgProject $config $ProjectPath
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'unregister' ([ordered]@{ project = $ProjectPath; unregistered = $true }) }
            } else {
                $entry = Get-SelectedRegisteredProject 'Choose a stopped project to unregister'
                if ($entry) {
                    Unregister-SgProject $config $entry.path
                    if ($Envelope) { Write-SgDevServerEnvelopeResult 'unregister' ([ordered]@{ project = [string]$entry.path; unregistered = $true }) }
                }
            }
        }
        'start' {
            # -Open (web Dev shortcuts) starts a visible session and opens it once running.
            $startPath = if ($ProjectPath) { $ProjectPath } else { $entry = Get-SelectedProject 'start'; if ($entry) { $entry.path } else { $null } }
            if ($startPath) {
                $started = Invoke-SgRequiredStart $startPath $Port -Visible:$Open
                if ($Open) { Open-SgManagedProject $started }
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'start' $started @("s status -ProjectPath $startPath -Envelope") }
            }
        }
        'reload' {
            if (-not $ProjectPath) { throw 'Usage: s reload -ProjectPath <path> [-Full]' }
            $reload = Invoke-SgFlutterProjectReload $config $ProjectPath 40 (Get-SgRequestedTarget) -Full:$Full
            if ($reload.Status -eq 'succeeded') {
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'reload' $reload }
                else { Write-SgInfo "$($reload.Name) $(if ($Full) { 'hot restart' } else { 'reload' }) succeeded" }
            }
            elseif ($reload.Status -eq 'unavailable') { throw "reload unavailable: $($reload.Reason)" }
            else { throw "reload failed: $($reload.Reason)" }
        }
        'stop' {
            if ($ProjectPath) {
                $stopped = [bool](Stop-SgProject $config $ProjectPath -Target (Get-SgRequestedTarget))
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'stop' ([ordered]@{ project = $ProjectPath; stopped = $stopped }) }
            } else {
                $entry = Get-SgStopSelection
                if ($entry) {
                    $stopped = [bool](Stop-SgProject $config $entry.path -Target (Get-SgRequestedTarget))
                    if ($Envelope) { Write-SgDevServerEnvelopeResult 'stop' ([ordered]@{ project = [string]$entry.path; stopped = $stopped }) }
                }
            }
        }
        'restart' {
            $restartPath = if ($ProjectPath) { $ProjectPath } else { $entry = Get-SelectedProject 'restart'; if ($entry) { [string]$entry.path } else { $null } }
            if ($restartPath) {
                Invoke-SgRestart $restartPath
                if ($Envelope) { Write-SgDevServerEnvelopeResult 'restart' ([ordered]@{ project = $restartPath; restarted = $true }) @("s status -ProjectPath $restartPath -Envelope") }
            }
        }
        'logs' { if ($ProjectPath) { $entry = @(Read-SgRegistry $config).projects | Where-Object { $_.path -eq (ConvertTo-SgCanonicalPath $ProjectPath) } | Select-Object -First 1; if ($entry -and (Get-SgProjectKind $entry.path) -ne $entry.kind) { throw 'The registered project surface no longer matches its manifest.' } } else { $entry = Get-SelectedProject 'logs' }; if ($entry) { Invoke-Logs $entry } }
        'open' { if ($ProjectPath) { $entry = @(Read-SgRegistry $config).projects | Where-Object { $_.path -eq (ConvertTo-SgCanonicalPath $ProjectPath) } | Select-Object -First 1; if ($entry -and (Get-SgProjectKind $entry.path) -ne $entry.kind) { throw 'The registered project surface no longer matches its manifest.' } } else { $entry = Get-SelectedProject 'open' }; if ($entry) { $view = Resolve-SgTargetView $entry; Open-SgManagedProject $view; Open-SgAndroidCompanionSessions $entry $view } }
        'extension-inspect' {
            $path = Resolve-SgExtensionSurfacePath $(if ($ProjectPath) { $ProjectPath } else { (Get-Location).Path }) $Browser
            $descriptor = Get-SgBrowserExtensionDescriptor $path $Browser
            if (-not $descriptor) { throw "No browser extension manifest or supported build contract was detected in: $path" }
            if ($Envelope) { Write-SgDevServerEnvelopeResult 'extension-inspect' $descriptor }
            elseif ($Json) { $descriptor | ConvertTo-Json -Depth 4 -Compress }
            else { Write-SgInfo "$($descriptor.Name) | $($descriptor.Mode) | Manifest V$($descriptor.ManifestVersion) | $($descriptor.RelativeManifestPath)" }
        }
        'extension-lab' {
            $path = Resolve-SgExtensionSurfacePath $(if ($ProjectPath) { $ProjectPath } else { (Get-Location).Path }) $Browser
            Invoke-SgBrowserExtensionLab $path -Headless:$Headless -Json:$Json -TargetUrl $TargetUrl -Screenshot:$Screenshot -Browser $Browser -ClickSelector $ClickSelector -VisualSelector $VisualSelector -Config $config
        }
        'obsidian-lab' {
            $path = if ($ProjectPath) { $ProjectPath } else { (Get-Location).Path }
            [void](Invoke-SgObsidianPluginLab $config $path -Headless:$Headless -Json:$Json -InteractionCommand $InteractionCommand -Screenshot:$Screenshot -ClickSelector $ClickSelector -VisualSelector $VisualSelector)
        }
        'stop-all' {
            $stoppedPaths = @()
            foreach ($entry in @(Read-SgRegistry $config).projects) {
                if (Stop-SgProject $config $entry.path) { $stoppedPaths += [string]$entry.path }
            }
            if ($Envelope) { Write-SgDevServerEnvelopeResult 'stop-all' ([ordered]@{ stopped = $stoppedPaths }) }
        }
        'select-start' { $entry = Get-SelectedProject 'start'; if ($entry) { Invoke-SgRequiredStart $entry.path $Port | Out-Null } }
        'select-stop' { $entry = Get-SelectedProject 'stop'; if ($entry) { [void](Stop-SgProject $config $entry.path) } }
        'select-unregister' { $entry = Get-SelectedRegisteredProject 'Choose a stopped project to unregister'; if ($entry) { Unregister-SgProject $config $entry.path } }
        'select-restart' { $entry = Get-SelectedProject 'restart'; if ($entry) { Invoke-SgRestart $entry.path } }
        'select-logs' { $entry = Get-SelectedProject 'logs'; if ($entry) { Invoke-Logs $entry } }
        'navigate' { Invoke-Navigate }
        'auth' { Invoke-SgAuthenticationMenu }
        'doctor' {
            if ($Envelope) {
                $report = Get-SgRuntimeProcessReport $config
                $portReport = Get-SgPortExclusionReport $config
                $report | Add-Member -NotePropertyName Ports -NotePropertyValue $portReport -Force
                Write-SgDevServerEnvelopeResult 'doctor' $report
            } else { Invoke-SgDoctor }
        }
        'unlock' { Invoke-SgUnlock }
        'disk' {
            if ($Envelope) {
                Import-SgDiskHygieneModule
                $entries = @((Read-SgRegistry $config).projects)
                $report = Get-SgDiskHygienePlan $entries
                $next = if (@($report.Plan).Count -gt 0) { @('s disk clean') } else { @() }
                $op = if (@($report.Plan).Count -gt 0) { @('Review the disk cleanup plan and run `s disk clean` in an interactive console if approved.') } else { @() }
                Write-SgDevServerEnvelopeResult 'disk' $report $next $op
            } else { Invoke-SgDisk }
        }
        'disk-clean' { Invoke-SgDisk -Clean }
        'disk-schedule' { Invoke-SgDiskSchedule }
        'capabilities' {
            $capSnapshot = Read-SgCliCapabilitySnapshot $config
            if ($Envelope) { Write-SgDevServerEnvelopeResult 'capabilities' $capSnapshot }
            else { $capSnapshot | ConvertTo-Json -Depth 5 -Compress }
        }
        'project-catalog' {
            $catalogPath = Write-SgCliProjectCatalog $config
            if ($Envelope) { Write-SgDevServerEnvelopeResult 'project-catalog' ([ordered]@{ path = $catalogPath }) }
            elseif ($Json) { [Console]::Out.Write([IO.File]::ReadAllText($catalogPath)) }
            else { [Console]::Out.WriteLine($catalogPath) }
        }
        'update' { Invoke-SgUpdate }
        'update-status' {
            if ($Envelope) {
                $source = Get-SgUpdateSource
                Write-SgDevServerEnvelopeResult 'update-status' $source
            } else { Show-SgUpdateStatus }
        }
        'tools-status' {
            if ($Envelope) {
                Write-SgDevServerEnvelopeResult 'tools-status' ([ordered]@{ allowlist = @(Get-SgDeveloperToolAllowlist) })
            } else { Show-SgDeveloperToolsStatus }
        }
        'tools-update' { Invoke-SgDeveloperToolsUpdate }
        'refresh-update-status' {
            $paths = Get-SgRuntimeStatusPaths $config
            try { Update-SgShipGlowsStatusCache $config { Get-SgOfficialShipGlowsVersion } | Out-Null }
            finally { Remove-Item -LiteralPath $paths.RefreshPath -Force -ErrorAction SilentlyContinue }
        }
        'help' { Show-SgShortcutHelp }
        'exit' { return }
    }
} catch {
    $msg = [string]$_.Exception.Message
    if ($Envelope) {
        $errCode = Get-SgDevServerErrorCode $msg $Action
        $cmdId = "devserver.$($Action.Replace('-', '_'))"
        $opHints = if ($errCode -eq 'APPROVAL_REQUIRED') { @('Re-run in an interactive console or pass the required explicit flag.') } else { @() }
        Write-SgEnvelope (ConvertTo-SgErrorEnvelope $cmdId $errCode $msg @() $opHints)
        exit (Resolve-SgSysexitCode $false $errCode $ExitCodes)
    }
    if ($Json) {
        [Console]::Error.WriteLine((Protect-SgSecretValue $msg))
        exit 1
    }
    Write-SgCommandFailure $_; exit 1
}
