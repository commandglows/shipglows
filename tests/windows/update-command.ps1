$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$entrypoint = Join-Path $repoRoot 'cli\windows\shipglows.ps1'
$devServer = Join-Path $repoRoot 'cli\windows\shipglows-devserver.ps1'
$runtimeStatus = Join-Path $repoRoot 'cli\windows\ShipGlows.RuntimeStatus.psm1'
$entrypointText = [IO.File]::ReadAllText($entrypoint)
$devServerText = [IO.File]::ReadAllText($devServer) + "`n" + [IO.File]::ReadAllText((Join-Path $repoRoot 'cli\windows\ShipGlows.DevServerCli.ps1'))
$menuItems = @(Get-Content -LiteralPath (Join-Path $repoRoot 'cli\windows\shipglows-menu.txt'))
$bootstrap = Join-Path $repoRoot 'install-shipglows.ps1'
$installer = Join-Path $repoRoot 'cli\windows\install-devserver.ps1'
$bootstrapText = [IO.File]::ReadAllText($bootstrap)
$installerText = [IO.File]::ReadAllText($installer)

foreach ($path in @($entrypoint, $devServer, $bootstrap, $installer)) {
    $tokens = $null
    $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
    Assert-Sg (-not $errors -or $errors.Count -eq 0) "PowerShell syntax must remain valid: $path"
}

Assert-Sg (Test-Path -LiteralPath $runtimeStatus -PathType Leaf) 'The Windows runtime-status module must be packaged with the DevServer.'

Assert-Sg ($entrypointText.Contains("CommandArguments[0] -ieq 'update'")) 'The focused Windows launcher must accept the update namespace.'
Assert-Sg ($entrypointText.Contains("if (`$remaining.Count -eq 1 -and `$remaining[0] -ieq 'runtime') { `$remaining = @() }")) 'shipglows update runtime must normalize to the canonical update action.'
Assert-Sg ($entrypointText.Contains("`$CommandArguments[0] -ieq 'update' -and `$CommandArguments[1] -ieq 'skills'")) 'shipglows update skills must keep its linked-skills route.'
Assert-Sg ($entrypointText.Contains('Invoke-SgLinkedSkills -Mode repair')) 'shipglows update skills must repair linked skills without the runtime updater.'
Assert-Sg ($entrypointText.Contains('Invoke-SgLinkedSkills -Mode check')) 'shipglows skills status must check linked skills read-only.'
Assert-Sg ($entrypointText.Contains('runtime update was not started')) 'Linked skills must fail closed without falling back to a runtime update.'

$isolatedLauncherRoot = Join-Path ([IO.Path]::GetTempPath()) ("shipglows-update-launcher-test-" + [guid]::NewGuid().ToString('N'))
try {
    [void][IO.Directory]::CreateDirectory($isolatedLauncherRoot)
    Copy-Item -LiteralPath $entrypoint -Destination (Join-Path $isolatedLauncherRoot 'shipglows.ps1')
    Set-Content -LiteralPath (Join-Path $isolatedLauncherRoot 'ShipGlows.PowerShellBootstrap.ps1') -Encoding UTF8 -Value @'
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Arguments)
$env:SG_TEST_BOOTSTRAPPED = 'yes'
& (Join-Path $PSScriptRoot 'shipglows-devserver.ps1') @Arguments
exit $LASTEXITCODE
'@
    Set-Content -LiteralPath (Join-Path $isolatedLauncherRoot 'shipglows-devserver.ps1') -Encoding UTF8 -Value @'
param(
    [Parameter(Position = 0)]
    [string]$Action,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)
$received = @($Action)
if ($env:SG_TEST_BOOTSTRAPPED -ne 'yes') { throw 'Unmanaged caller bypassed bootstrap' }
if ($null -ne $Arguments) { $received += @($Arguments) }
[Console]::Out.Write(($received -join '|'))
'@
    $launcher = Join-Path $isolatedLauncherRoot 'shipglows.ps1'
    foreach ($case in @(
        @{ Arguments=@('update'); Expected='update'; Label='bare shipglows update' },
        @{ Arguments=@('update','runtime'); Expected='update'; Label='shipglows update runtime' },
        @{ Arguments=@('update','status'); Expected='update|status'; Label='shipglows update status' }
    )) {
        foreach ($hostPath in @('powershell.exe', (Get-Process -Id $PID).Path)) {
            $output = & $hostPath -NoLogo -NoProfile -ExecutionPolicy Bypass -File $launcher @($case.Arguments)
            Assert-Sg ($LASTEXITCODE -eq 0 -and ($output -join '') -eq $case.Expected) "$($case.Label) must bootstrap and reach the DevServer as '$($case.Expected)'; received '$($output -join '')' from $hostPath."
        }
    }
} finally {
    if (Test-Path -LiteralPath $isolatedLauncherRoot) { Remove-Item -LiteralPath $isolatedLauncherRoot -Recurse -Force }
}
Assert-Sg ((Get-Content -LiteralPath (Join-Path $repoRoot 'cli\windows\ShipGlows.CliLauncher.cs') -Raw).Contains("Run 'shipglows update runtime' in PowerShell instead")) 'Native launchers must refuse self-update and point to the non-locking runtime target.'
Assert-Sg ($entrypointText.Contains("'shipglows-devserver.ps1'")) 'shipglows update runtime must delegate to the active DevServer implementation.'
Assert-Sg ($devServerText.Contains('function Get-SgUpdateSource')) 'DevServer update must resolve the active channel before mutation.'
Assert-Sg ($devServerText.Contains("Channel='linked'")) 'Linked developer channels must be represented explicitly.'
Assert-Sg ($devServerText.Contains('rev-parse --is-inside-work-tree')) 'Linked updates must accept valid Git worktrees as developer checkouts.'
Assert-Sg ($devServerText.Contains("@('-InstallMode','full','-InstallSurface','maintainer','-Branch',`$source.Branch,'-SourceCheckout',`$source.Root)")) 'Linked updates must preserve the maintainer surface so live Codex skills are reconciled.'
Assert-Sg (-not $devServerText.Contains('uncommitted changes, so the update stopped to preserve them')) 'A dirty linked checkout must not block the update: the installer archives committed content only.'
Assert-Sg ($devServerText.Contains('are not included; only committed')) 'Dirty linked updates must warn that uncommitted changes are not installed.'
Assert-Sg ($devServerText.Contains("if (`$choice -eq 'u') { return }")) 'The interactive update action must leave the menu after success or failure instead of redrawing the project catalog.'
Assert-Sg ($devServerText.Contains("'update status' = 'update-status'")) 'DevServer must expose a read-only update-status route.'
Assert-Sg ($devServerText.Contains("if (`$Action -notin @('update','update-status'))")) 'Update recovery routes must bypass capability-snapshot refresh in an older installed runtime.'
Assert-Sg (($devServerText.IndexOf("try { `$Action = Resolve-SgAction") -lt $devServerText.IndexOf('Write-SgCliCapabilitySnapshot $config')) -and ($devServerText.IndexOf("if (`$Action -notin @('update','update-status'))") -lt $devServerText.IndexOf('Write-SgCliCapabilitySnapshot $config'))) 'DevServer must resolve the action before capability refresh so update recovery can run.'
Assert-Sg ($menuItems -contains 'u  Update ShipGlows') 'DevServer menu must retain its visible ShipGlows update entry.'
Assert-Sg ($devServerText.Contains('Start-SgBackgroundUpdateStatusRefresh')) 'DevServer must refresh ShipGlows status outside the first paint.'
Assert-Sg ($devServerText.Contains('Show-SgShipGlowsStatus')) 'DevServer dashboard must render ShipGlows version status.'

Assert-Sg ($entrypointText.Contains("CommandArguments[0] -ieq 'tools'")) 'The focused Windows launcher must accept the developer-tools namespace.'
Assert-Sg ($entrypointText.Contains('shipglows tools <status|update>')) 'The focused Windows launcher must document the bounded developer-tools actions.'
Assert-Sg ($devServerText.Contains("'tools status' = 'tools-status'")) 'DevServer must expose a read-only developer-tools status route.'
Assert-Sg ($devServerText.Contains("'tools update' = 'tools-update'")) 'DevServer must expose a confirmed developer-tools update route.'
Assert-Sg ($devServerText.Contains('function Show-SgDeveloperToolsStatus')) 'Developer-tool status must have a dedicated read-only implementation.'
Assert-Sg ($devServerText.Contains("@('list','--id',`$definition.PackageId,'--exact','--source','winget','--upgrade-available'")) 'Developer-tool status must inspect only exact allowlisted WinGet package IDs.'
Assert-Sg ($devServerText.Contains('function Invoke-SgDeveloperToolsUpdate')) 'Developer-tool mutation must have a dedicated implementation.'
Assert-Sg ($menuItems -contains 'u  Update ShipGlows') 'ShipGlows self-update must remain visibly distinct.'
Assert-Sg ($menuItems -contains 't  Update developer tools') 'The interactive menu must expose the separate global developer-tool action.'
Assert-Sg ($devServerText.Contains('Update global developer tools now? [y/N]')) 'Developer-tool mutation must require explicit confirmation.'
Assert-Sg ($devServerText.Contains("'cli\windows\install-devserver.ps1'")) 'Developer-tool update must reuse the installed full convergence engine.'
Assert-Sg (-not $devServerText.Contains("Invoke-SgUpdate -DeveloperTools")) 'Developer-tool update must not piggyback on ShipGlows self-update.'

Assert-Sg ($bootstrapText.Contains('[switch]$UpdateDeveloperTools')) 'The bootstrap must accept explicit developer-tool update intent.'
Assert-Sg ($bootstrapText.Contains("`$actionGeneratedRelativePaths = @('bin/shipglows-dev.exe','bin/sg.exe')")) 'The bootstrap must classify only the retained native launchers as action-generated managed files.'
Assert-Sg (-not $bootstrapText.Contains("'bin/s.exe'")) 'The new runtime manifest must retire the formerly managed s.exe launcher.'
Assert-Sg ($installerText.Contains("foreach (`$nativeCommand in @('shipglows-dev.exe','sg.exe'))")) 'The installer must preserve the long native and sg launchers without installing s.exe.'
Assert-Sg (-not $installerText.Contains("Join-Path `$runtimeDir 's.exe'")) 'The interactive s.cmd wrapper must not be shadowed by an installed s.exe.'
Assert-Sg ($bootstrapText.Contains('-ActionGeneratedRelativePaths $actionGeneratedRelativePaths')) 'Runtime classification and activation must receive the action-generated launcher contract.'
Assert-Sg ($bootstrapText.Contains("-GeneratedHashStateRelativePath '.shipglows-install.json'")) 'Generated native launchers must be tied to their install-state hash record.'
Assert-Sg ($bootstrapText.Contains('actionGeneratedHashes')) 'Runtime classification must repair action-generated files whose recorded hashes no longer match.'
Assert-Sg ($bootstrapText.Contains('Action-generated runtime file is missing:')) 'The runtime transaction must verify action-generated outputs before committing its manifest.'
Assert-Sg ($bootstrapText.Contains("if (`$UpdateDeveloperTools) { `$devServerArguments += '-UpdateDeveloperTools' }")) 'The bootstrap must forward developer-tool intent to the full installer.'
Assert-Sg ($bootstrapText.Contains("UpdateDeveloperTools requires InstallMode full")) 'Developer-tool update intent must be rejected outside full mode.'
Assert-Sg ($bootstrapText.Contains('UpdateDeveloperTools cannot be combined with DownloadOnly')) 'Developer-tool update intent must reject a misleading download-only no-op.'
Assert-Sg ($installerText.Contains('[switch]$UpdateDeveloperTools')) 'The full installer must receive developer-tool update intent.'
Assert-Sg ($installerText.Contains('function Invoke-SgManagedDeveloperToolUpdates')) 'The full installer must own the allowlisted update preparation.'
foreach ($packageId in @('Git.Git','GitHub.cli','OpenJS.NodeJS.LTS','Google.CloudSDK','Doppler.Doppler','astral-sh.uv')) {
    Assert-Sg ($installerText.Contains("PackageId='$packageId'")) "Developer-tool allowlist must contain exact WinGet package ID $packageId."
}
# mise takes its WinGet ID from the tool catalog, the single source for that coordinate.
Assert-Sg ($installerText.Contains("PackageId=[string](Get-SgToolCatalogEntry 'mise' -RequiredField wingetPackageId).wingetPackageId")) 'Developer-tool allowlist must take the mise WinGet package ID from the tool catalog.'
$toolCatalog = Get-Content -LiteralPath (Join-Path $repoRoot 'cli\windows\ShipGlows.ToolCatalog.json') -Raw | ConvertFrom-Json
Assert-Sg ([string](@($toolCatalog.tools | Where-Object { $_.id -eq 'mise' })[0].wingetPackageId) -ceq 'jdx.mise') 'The tool catalog must pin the exact WinGet package ID jdx.mise.'
Assert-Sg ($installerText.Contains("@('upgrade','--id',`$Definition.PackageId,'--exact','--source','winget'")) 'WinGet updates must use exact allowlisted IDs as discrete arguments.'
Assert-Sg (-not $installerText.Contains("'upgrade','--all'")) 'ShipGlows must never run a broad WinGet upgrade-all operation.'
Assert-Sg ($installerText.Contains("Resolve-SgNpmVersion `$NpmPath 'npm@latest'")) 'npm update must resolve an exact registry version before mutation.'
Assert-Sg ($installerText.Contains("Resolve-SgNpmVersion `$NpmPath 'pnpm@latest'")) 'pnpm update must resolve an exact registry version before mutation.'
Assert-Sg ($installerText.Contains('$resolved = @($payload | ConvertFrom-Json)')) 'Exact npm-registry version resolution must accept npm 12 singleton-array JSON output.'
Assert-Sg ($installerText.Contains("`$resolved.Count -eq 1")) 'Exact npm-registry version resolution must reject ambiguous multi-version output.'
Assert-Sg ($installerText.Contains("`$pnpmUpdated = (Get-SgInstalledCommandVersion 'pnpm.cmd' `$PnpmPaths) -eq `$pnpmVersion")) 'Corepack success must be confirmed through the pnpm shim ShipGlows actually exposes before skipping the exact npm fallback.'
Assert-Sg ($installerText.Contains("PostInstall='install.cjs'")) 'Claude updates must recover the package-declared native postinstall when npm leaves its executable stub active.'
Assert-Sg ($installerText.Contains("PostInstall='postinstall.mjs'")) 'OpenCode updates must recover the package-declared native postinstall when npm leaves its executable stub active.'
Assert-Sg ($installerText.Contains('failed final executable verification')) 'Confirmed agent updates must stop rather than report success when the final executable is unusable.'
Assert-Sg ($installerText.Contains("Resolve-SgNpmVersion `$NpmPath `$playwrightPackage")) 'Playwright MCP resolution must share npm 12 singleton-array handling.'
Assert-Sg ($installerText.Contains('developer-tool updates do not run SDK, licence, emulator, or IDE convergence')) 'Developer-tool updates must preserve recorded mobile state instead of mutating SDKs, licences, emulators, or IDEs.'
Assert-Sg ($installerText.Contains("`$tauriState = [pscustomobject]@{ IsTauri=`$false; Status='preserved'")) 'Developer-tool updates must initialize a non-mutating Tauri handoff state under strict mode.'
Assert-Sg ($installerText.Contains('Developer tool updates completed; normal ShipGlows convergence will now verify managed wrappers and CLIs.')) 'The installer must separate package preparation from normal final convergence.'
Assert-Sg ($installerText.Contains('-UpdateApproved:$UpdateDeveloperTools')) 'The single developer-tool confirmation must cover only already-installed outdated coding agents.'
Assert-Sg ($installerText.Contains('Install=@($initial.Outdated)')) 'Developer-tool updates must not silently install missing coding agents.'
Assert-Sg (-not $installerText.Contains("npm update -g")) 'The managed updater must not update arbitrary global npm packages.'
Assert-Sg (-not $installerText.Contains("pnpm update -g")) 'The managed updater must not update arbitrary global pnpm packages.'

Write-Output 'Windows ShipGlows update-command tests passed.'
