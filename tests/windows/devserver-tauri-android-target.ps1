# Tauri Android target: explicit device choice, quick-boot emulator refusal, readiness on the new build,
# and lab-only parameters refused elsewhere (-Target must not silently bind -TargetUrl).
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$modulePath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServer.psm1'))
$entrypoint = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\shipglows-devserver.ps1'))
Import-Module $modulePath -Force -DisableNameChecking
$module = Get-Module ShipGlows.DevServer

function Assert-Throws([scriptblock]$Action, [string]$Pattern, [string]$Label) {
    try { & $Action } catch {
        if ($_.Exception.Message -notmatch $Pattern) { throw "${Label}: unexpected error '$($_.Exception.Message)'" }
        return
    }
    throw "${Label}: expected an error matching '$Pattern'"
}

& $module {
    param($AssertThrows)
    function Get-SgAdbPath { 'adb.exe' }
    # A fake adb: an emulator resumed from a snapshot, a cold-booted one, and a wireless phone.
    $script:props = @{ 'emulator-5554' = @{ 'sys.boot_completed' = '1'; 'init.svc.bootanim' = '' }; 'emulator-5556' = @{ 'sys.boot_completed' = '1'; 'init.svc.bootanim' = 'stopped' } }
    $script:devices = @('emulator-5554','adb-R3C._adb-tls-connect._tcp')
    $runner = {
        param($File, $Arguments)
        $a = @($Arguments)
        if ($a[0] -eq 'devices') {
            $lines = @('List of devices attached') + @($script:devices | ForEach-Object { "$_`tdevice" })
            return [pscustomobject]@{ ExitCode = 0; Output = ($lines -join "`n") }
        }
        $serial = $a[1]
        if ($a[2] -eq 'shell' -and $a[3] -eq 'getprop') { return [pscustomobject]@{ ExitCode = 0; Output = [string]$script:props[$serial][$a[4]] } }
        if ($a[2] -eq 'emu') { return [pscustomobject]@{ ExitCode = 0; Output = "AVD_$serial`nOK" } }
        if ($a[3] -eq 'dumpsys') { return [pscustomobject]@{ ExitCode = 0; Output = "  name: Phone" } }
        return [pscustomobject]@{ ExitCode = 1; Output = '' }
    }

    # Several devices and no serial: refuse and list them, never pick the wireless phone.
    & $AssertThrows { Resolve-SgTauriAndroidDevice '' $runner } 'Several Android devices are connected \(adb-R3C\._adb-tls-connect\._tcp, emulator-5554\); choose one with -TauriDeviceId' 'several devices'

    # The requested emulator resumed from a snapshot: Tauri would never install, so refuse up front.
    & $AssertThrows { Resolve-SgTauriAndroidDevice 'emulator-5554' $runner } 'quick-boot snapshot.*Cold-boot the emulator' 'snapshot emulator'

    # A cold-booted emulator, requested by serial, is chosen exactly.
    $script:devices = @('emulator-5556','adb-R3C._adb-tls-connect._tcp')
    $device = Resolve-SgTauriAndroidDevice 'emulator-5556' $runner
    if ($device.Serial -ne 'emulator-5556' -or $device.Name -ne 'AVD_emulator-5556') { throw "requested emulator not chosen: $($device | ConvertTo-Json -Compress)" }

    # A single device needs no serial, and a phone skips the emulator boot check.
    $script:devices = @('adb-R3C._adb-tls-connect._tcp')
    $device = Resolve-SgTauriAndroidDevice '' $runner
    if ($device.Serial -ne 'adb-R3C._adb-tls-connect._tcp' -or $device.Name) { throw "single device not chosen: $($device | ConvertTo-Json -Compress)" }

    # Readiness: a running app is the new build only once its install stamp changed.
    function Start-Sleep { }
    function Test-SgHttpReady { $true }
    function Test-SgTauriAndroidAppRunning { $true }
    $script:stamp = '2026-12-13 20:36:04'
    function Get-SgAndroidPackageInstallStamp { $script:stamp }
    $android = [pscustomobject]@{ Adb = 'adb.exe'; Serial = 'emulator-5556'; AppId = 'com.fixture.app'; InstallStamp = '2026-12-13 20:36:04' }
    $stale = Wait-SgProjectReady 'tauri' 32300 '' 0 $null '' $android
    if ($stale.Ready) { throw 'the previous copy of the app satisfied readiness' }
    $script:stamp = '2026-12-13 21:50:12'
    $fresh = Wait-SgProjectReady 'tauri' 32300 '' 0 $null '' $android
    if (-not $fresh.Ready) { throw "the new build was not reported ready: $($fresh.Error)" }
    # An unreadable stamp never blocks readiness.
    $script:stamp = ''
    $unknown = Wait-SgProjectReady 'tauri' 32300 '' 0 $null '' $android
    if (-not $unknown.Ready) { throw 'an unreadable install stamp blocked readiness' }
} ${function:Assert-Throws}

# The action guard lives in the entrypoint: load just its table and function from the script AST.
$cliBody = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServerCli.ps1'))
$ast = [System.Management.Automation.Language.Parser]::ParseFile($cliBody, [ref]$null, [ref]$null)
$table = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.AssignmentStatementAst] -and $n.Left.Extent.Text -eq '$script:SgLabOnlyParameters' }, $false) | Select-Object -First 1
$guard = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Assert-SgActionParameters' }, $false) | Select-Object -First 1
if (-not $table -or -not $guard) { throw 'the entrypoint lost its lab-only parameter guard' }
. ([scriptblock]::Create($table.Extent.Text + "`n" + $guard.Extent.Text))
Assert-Throws { Assert-SgActionParameters 'stop' @('ProjectPath','TargetUrl') } '-TargetUrl only applies to s extension-lab, not s stop.*-TauriDevice windows\|android' 'stop -Target'
Assert-Throws { Assert-SgActionParameters 'start' @('Screenshot') } '-Screenshot only applies to s extension-lab / s obsidian-lab' 'start -Screenshot'
Assert-SgActionParameters 'extension-lab' @('ProjectPath','TargetUrl','Screenshot','Headless')
Assert-SgActionParameters 'obsidian-lab' @('InteractionCommand','ClickSelector')
Assert-SgActionParameters 'stop' @('ProjectPath','TauriDevice')
# The call sits before the action switch, so nothing runs with a misbound parameter.
# The full CLI body sees the entry's bound parameters through the variable the entry hands over.
$entrySource = Get-Content -LiteralPath $entrypoint -Raw
if ($entrySource -notmatch '(?m)^\$SgEntrypointBoundParameters = \$PSBoundParameters\r?$') { throw 'the entry no longer hands its bound parameters to the CLI body' }
$cliSource = Get-Content -LiteralPath $cliBody -Raw
if ($cliSource -notmatch "try \{\r?\n\s+Assert-SgActionParameters \`$Action @\(\`$SgEntrypointBoundParameters\.Keys\)\r?\n\s+switch \(\`$Action\)") { throw 'the guard no longer runs before the action switch' }

Write-Host 'Tauri Android target regression passed.'
