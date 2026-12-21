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
# .NET calls rather than Get-Process/Join-Path: those cmdlets autoload the
# Management module, which dominates the cost of `s h` and `s x`.
$currentHost = [IO.Path]::GetFullPath([Environment]::ProcessPath)
if ([string]::IsNullOrWhiteSpace($managedMarker) -or [IO.Path]::GetFullPath($managedMarker) -ine $currentHost) {
    [Console]::Error.WriteLine('ShipGlows refused an unmanaged PowerShell Core host. Use s.cmd or shipglows-dev.cmd.')
    exit 70
}
$expectedManagedRoot = [IO.Path]::GetFullPath([IO.Path]::Combine($env:USERPROFILE, '.shipglows\toolchains\powershell\7.6.5\win-x64')).TrimEnd('\')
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
        [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\tools\$ScriptName")),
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

if ($Action.Trim().ToLowerInvariant() -eq 'recall') {
    Invoke-SgToolScript 'recall' 'memory_search.py' (@('--project-root', (Get-Location).ProviderPath) + @($ShortcutPath))
}

if ($Action.Trim().ToLowerInvariant() -eq 'resource') {
    Invoke-SgToolScript 'resource' 'resource_resolver.py' @($ShortcutPath)
}

if ($Action.Trim().ToLowerInvariant() -eq 'doc') {
    Invoke-SgToolScript 'doc' 'doc_patch.py' @($ShortcutPath)
}

if ($Action.Trim().ToLowerInvariant() -eq 'check-pins') {
    Invoke-SgToolScript 'check-pins' 'check_pins.py' @($ShortcutPath)
}

if ($Action.Trim().ToLowerInvariant() -eq 'house-rules') {
    Invoke-SgToolScript 'house-rules' 'house_rules.py' @($ShortcutPath)
}

if ($Action.Trim().ToLowerInvariant() -eq 'shared-capabilities') {
    Invoke-SgToolScript 'capabilities' 'shared_capabilities.py' @($ShortcutPath)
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
    if ($PSBoundParameters.ContainsKey('Envelope') -and $Envelope.IsPresent -and $Label -notin @('schema','run','workflow','mcp','glows-mcp')) {
        [void]$forwarded.Add('--envelope')
    }
    if ($PSBoundParameters.ContainsKey('ExitCodes') -and $Label -notin @('mcp','glows-mcp')) {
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
if ($contractAction -eq 'glows-mcp') { Invoke-SgContractScript 'glows-mcp' 'mcp_gateway.py' @($ShortcutPath) }

function Test-SgImmediateAction([string]$RequestedAction, [string[]]$RemainingPath) {
    return @($RemainingPath).Count -eq 0 -and $RequestedAction.Trim().ToLowerInvariant() -in @('h','help','x','exit')
}

# `s h` must stay cheap: Write-Host would autoload the Utility module and one
# host write per line costs as much again. Lines carry an optional [Cyan] or
# [DarkGray] tag; each run of same-coloured lines is one host write. The
# output (stdout bytes and console colours) is unchanged.
function Show-SgShortcutHelp {
    $lines = @(
        ''
        '[Cyan]ShipGlows Windows shortcuts'
        '  s d      Dashboard'
        '  s e      Start a project'
        '  s status                           Show every project surface and state'
        '  s status -ProjectPath <path> [-Json]  Show one project, each active target with its port and start time, and next action'
        '[DarkGray]    Running Flutter targets also show their VM service and DevTools URIs (debug and profile); -Json adds vmServiceUri, devToolsUri, dtdUri and the live log paths.'
        '  s start -ProjectPath <path>       Start a web project, app, or Chrome extension'
        '    [-FlutterDevice windows|android|chrome|web-server] [-FlutterDeviceId <Android id>] [-FlutterMode debug|profile] [-Open]'
        '[DarkGray]    -FlutterMode profile runs flutter run --profile for performance measurement (never --release); profile sessions cannot hot reload or hot restart, use s restart to rebuild.'
        '[DarkGray]    -FlutterEnvironment prd runs the debug/profile session against the production backend declared by the project recipe (--environment prd, public values only, Doppler never used, no Desktop shortcut).'
        '[DarkGray]    [-TauriEnvironment dev|prd] -TauriEnvironment prd runs the Tauri desktop dev session against the production backend declared in the project .shipglows.tauri.json (public values only, Doppler never used, no Desktop shortcut).'
        '[DarkGray]    -FlutterDevice web-server with an api/ directory (or vercel.json functions): /api/* is served on the surface port by a local Node proxy; Flutter moves behind it.'
        '[DarkGray]    Handlers get the Doppler scope of .shipglows.flutter.json plus the public defines of the web origin; the registry shows apiProxy=active. chrome is not API-routed.'
        '    [-TauriDevice windows|android] [-TauriDeviceId <adb serial>]'
        '[DarkGray]    -TauriDevice android runs tauri android dev on a connected phone (adb reverse keeps the local dev port; never a release build).'
        '[DarkGray]    Each target (Tauri windows/android, Flutter windows/android/chrome/web-server) is its own session: starting one never replaces another.'
        '[DarkGray]    [-Frontend shared|own] [-Replace]  A second Tauri target shares the running frontend, gets its own port, or explicitly replaces the other target.'
        '  s extension-inspect [-ProjectPath <path>] [-Browser <Chromium|Edge|Vivaldi|Firefox>] [-Json]'
        '  s extension-lab [-ProjectPath <path>] [-Browser <Chromium|Edge|Vivaldi|Firefox>] [-Headless] [-Json] [-TargetUrl <url>] [-ClickSelector <css>] [-VisualSelector <css>] [-Screenshot]'
        '  s obsidian-lab [-ProjectPath <path>] [-Headless] [-Json] [-InteractionCommand <id>] [-ClickSelector <css>] [-VisualSelector <css>] [-Screenshot]'
        '  s reload -ProjectPath <path>      Hot reload the managed Flutter targets (or one with -FlutterDevice)'
        '[DarkGray]    -Full hot restarts instead (a few seconds, state rebuilt from main()): use it when routes or initializers change, instead of s restart.'
        '  s open -ProjectPath <path>        Open the URL, app session, or extension loading tools'
        '  s stop -ProjectPath <path>        Stop every target of the project, or one with -TauriDevice/-FlutterDevice'
        '  s restart|logs|open -ProjectPath <path> [-TauriDevice|-FlutterDevice <target>]  Act on every target or on one'
        '  s m r    Restart a project'
        '  s m t    Stop a project'
        '  s m w    Unregister a stopped project (files are preserved)'
        '  s refresh                         Rediscover projects; registered surfaces whose folder vanished show as missing'
        '  s unregister -ProjectPath <path>  Unregister a stopped project, even when its folder is missing (frees its port)'
        '  s unregister -Missing             Unregister every stopped surface whose folder is missing'
        '  s m o    Stop all projects'
        '  s m l    View project logs'
        '  s m n    Navigate to a project in a child PowerShell shell'
        '  s a      Manage CLI authentication with official interactive flows'
        '  s doctor [-Json]  List managed PowerShell processes and the registry lock; offer to stop orphans after confirmation'
        '  s unlock          Name the registry lock holder and stop it after confirmation'
        '  s capabilities    Print the closed CLI capability snapshot as JSON'
        '  s project-catalog [-Json]  Publish the workspace Git checkouts as cli-project-catalog.v1.json and print its path'
        '  s disk [-Json]    Show free space, cache sizes and the cleanup plan (read-only)'
        '  s disk clean      Apply the plan after confirmation: stop dev sessions running 24h+, remove ignored build outputs of projects idle 14+ days,'
        '[DarkGray]                    remove Gradle versions no registered project pins, prune npm/uv/pnpm caches over budget (or under disk pressure)'
        '[DarkGray]  s disk schedule   Register the daily 04:00 task that runs s disk clean -Unattended'
        '  s private-data ...              Manage the explicit private-data connection and capability'
        '  s resource ...                  Resolve ShipGlows skill references and resources (read-only)'
        '  s doc ...                       Inspect and apply documentation patches (tools\doc_patch.py)'
        '  s env inspect|plan|verify|status|apply    Manage the current project environment'
        '  s schema [--format native|openai-tools|anthropic-tools|mcp-tools]  Read CLI schema & error catalog'
        '  s workflow catalog|start|status|resume|stop|list   Run bounded resumable local workflows'
        '  s run <operation> [--input-json JSON]              Invoke one operation with 7-key JSON envelope'
        '  s mcp                           Start thin stdio MCP adapter over ShipGlows core CLIs'
        '  s u      Update ShipGlows from the active stable or linked channel'
        '  s update status  Show the active ShipGlows update channel'
        '  s tools status   Preview global developer-tool updates without changing them'
        '  s tools update   Update ShipGlows-owned global developer tools after confirmation'
        '  s x      Quit ShipGlows'
        '  s         Interactive menu'
        ''
        '[Cyan]Project journeys'
        '  Web project      Start -> Open the managed local URL -> Stop'
        '  Flutter app      Start live (Windows by default when supported) -> Develop/reload -> Stop'
        '[DarkGray]                   .shipglows.env can explicitly select windows, android, chrome, or web-server.'
        '  Chrome extension Start -> Open / load project -> Developer mode -> Load unpacked -> Stop'
        '[DarkGray]  Managed WXT/CRXJS projects use their declared development contract; build scripts are never run implicitly.'
        '[DarkGray]  Obsidian plugins require one declared vault and keep live host loading as a separate proof.'
        ''
        '[DarkGray]Windows uses native project manifests and tools; Linux environment, PM2 and Caddy commands remain unavailable.'
    )
    $newline = [Environment]::NewLine
    $run = [Text.StringBuilder]::new()
    $runColor = ''
    $flush = {
        if ($run.Length -eq 0) { return }
        if ($runColor) { $Host.UI.Write([ConsoleColor]$runColor, $Host.UI.RawUI.BackgroundColor, $run.ToString()) }
        else { $Host.UI.Write($run.ToString()) }
        [void]$run.Clear()
    }
    foreach ($line in $lines) {
        $color = ''
        $text = $line
        foreach ($tag in @('Cyan','DarkGray')) {
            if ($line.StartsWith("[$tag]", [StringComparison]::Ordinal)) { $color = $tag; $text = $line.Substring($tag.Length + 2) }
        }
        if ($color -ne $runColor) { & $flush; $runColor = $color }
        [void]$run.Append($text).Append($newline)
    }
    & $flush
}

if (Test-SgImmediateAction $Action $ShortcutPath) {
    $immediateAction = $Action.Trim().ToLowerInvariant()
    if ($immediateAction -in @('x','exit')) { exit 0 }
    Show-SgShortcutHelp
    exit 0
}

# Everything else needs the full CLI. Keeping it in its own file spares the
# immediate actions above from parsing it. It is dot-sourced as a file-backed
# script block so it shares this scope and its `exit` ends the process exactly
# as before; $PSCommandPath and $PSBoundParameters of the entry are handed over
# explicitly because the script block has its own.
$SgEntrypointPath = $PSCommandPath
$SgEntrypointBoundParameters = $PSBoundParameters
$sgCliPath = Join-Path $PSScriptRoot 'ShipGlows.DevServerCli.ps1'
$sgCliTokens = $null
$sgCliParseErrors = $null
$sgCliAst = [Management.Automation.Language.Parser]::ParseFile($sgCliPath, [ref]$sgCliTokens, [ref]$sgCliParseErrors)
if (@($sgCliParseErrors).Count -gt 0) { throw [Management.Automation.ParseException]::new($sgCliParseErrors) }
. $sgCliAst.GetScriptBlock()
