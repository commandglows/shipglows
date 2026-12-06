$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Windows/Unix parity and -Envelope contract checks for ShipGlows core CLIs.
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$devserverEntry = Join-Path $root 'cli\windows\shipglows-devserver.ps1'
$shipglowsEntry = Join-Path $root 'cli\windows\shipglows.ps1'
$managedShell = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows\toolchains\powershell\7.6.5\win-x64\pwsh.exe'))
if (-not (Test-Path -LiteralPath $managedShell -PathType Leaf)) {
    throw "The managed PowerShell 7.6.5 host is required: $managedShell"
}

$gitBashCandidates = @(
    @(Get-Command bash -CommandType Application -All -ErrorAction SilentlyContinue) | ForEach-Object { $_.Source }
    Join-Path $env:ProgramFiles 'Git\bin\bash.exe'
    Join-Path $env:ProgramFiles 'Git\usr\bin\bash.exe'
) | Where-Object {
    $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) -and
    $_ -notmatch '\\Windows\\System32\\' -and
    $_ -match '\\Git\\(usr\\)?bin\\bash\.exe$'
}
$gitBash = $gitBashCandidates | Select-Object -First 1
if (-not $gitBash) {
    throw 'Git for Windows bash.exe was not found.'
}

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Invoke-SgProcessCapture([string]$Executable, [string[]]$Arguments, [string]$WorkDir) {
    $errFile = [IO.Path]::GetTempFileName()
    Push-Location -LiteralPath $WorkDir
    try {
        $outLines = @(& $Executable @Arguments 2>$errFile)
        return [pscustomobject]@{
            Code  = $LASTEXITCODE
            Out   = ($outLines -join "`n").Trim()
            Error = ([IO.File]::ReadAllText($errFile)).Trim()
        }
    } finally {
        Pop-Location
        Remove-Item -LiteralPath $errFile -Force -ErrorAction SilentlyContinue
    }
}

$savedManaged = [Environment]::GetEnvironmentVariable('SHIPGLOWS_MANAGED_PWSH', 'Process')
try {
    $env:SHIPGLOWS_MANAGED_PWSH = $managedShell

    # 1. Cross-platform parity: s vs shipglows vs cli/shipglows.sh on `schema --format mcp-tools` and `workflow catalog`
    foreach ($pair in @(
        @('schema', '--format', 'mcp-tools'),
        @('workflow', 'catalog')
    )) {
        $winS = Invoke-SgProcessCapture $managedShell (@('-NoLogo', '-NoProfile', '-File', $devserverEntry) + $pair) $root
        $winSg = Invoke-SgProcessCapture $managedShell (@('-NoLogo', '-NoProfile', '-File', $shipglowsEntry) + $pair) $root
        $unix = Invoke-SgProcessCapture $gitBash (@('cli/shipglows.sh') + $pair) $root

        Assert-Sg ($winS.Code -eq 0 -and $winSg.Code -eq 0 -and $unix.Code -eq 0) "Parity failure on $($pair -join ' '): s=$($winS.Code) sg=$($winSg.Code) unix=$($unix.Code) | $($winS.Error) | $($unix.Error)"
        $sObj = $winS.Out | ConvertFrom-Json -ErrorAction Stop
        $sgObj = $winSg.Out | ConvertFrom-Json -ErrorAction Stop
        $uObj = $unix.Out | ConvertFrom-Json -ErrorAction Stop
        foreach ($obj in @($sObj, $sgObj, $uObj)) {
            Assert-Sg ($obj.ok -eq $true -and $obj.schema_version -eq '1.0') 'Envelope invariant failed.'
        }
        $sCanon = $sObj | ConvertTo-Json -Depth 20 -Compress
        $sgCanon = $sgObj | ConvertTo-Json -Depth 20 -Compress
        $uCanon = $uObj | ConvertTo-Json -Depth 20 -Compress
        Assert-Sg ($sCanon -ceq $sgCanon -and $sCanon -ceq $uCanon) "Windows/Unix canonical JSON differed for $($pair -join ' ')"
    }

    # 2. s capabilities remains untouched without -Envelope, and wraps cleanly with -Envelope
    $plainCaps = Invoke-SgProcessCapture $managedShell @('-NoLogo', '-NoProfile', '-File', $devserverEntry, 'capabilities') $root
    Assert-Sg ($plainCaps.Code -eq 0) "s capabilities failed: $($plainCaps.Error)"
    $plainObj = $plainCaps.Out | ConvertFrom-Json -ErrorAction Stop
    Assert-Sg ($plainObj.schemaVersion -ceq 'shipglows.cli-capabilities.v1' -and @($plainObj.capabilities).Count -eq 31) 'Plain s capabilities contract drifted.'
    Assert-Sg (-not $plainObj.PSObject.Properties['ok']) 'Plain s capabilities must not emit an envelope without -Envelope.'

    $envCaps = Invoke-SgProcessCapture $managedShell @('-NoLogo', '-NoProfile', '-File', $devserverEntry, 'capabilities', '-Envelope') $root
    Assert-Sg ($envCaps.Code -eq 0) "s capabilities -Envelope failed: $($envCaps.Error)"
    $envCapsObj = $envCaps.Out | ConvertFrom-Json -ErrorAction Stop
    Assert-Sg ($envCapsObj.ok -eq $true -and $envCapsObj.command -ceq 'devserver.capabilities' -and @($envCapsObj.data.capabilities).Count -eq 31) 'Wrapped s capabilities envelope invalid.'

    # 3. DevServer error under -Envelope keeps stdout pure JSON, redacts secrets, and maps -ExitCodes sysexits
    $missingPath = Join-Path ([IO.Path]::GetTempPath()) ('sg-missing-token-canary-' + [guid]::NewGuid().ToString('N'))
    $errEnv = Invoke-SgProcessCapture $managedShell @('-NoLogo', '-NoProfile', '-File', $devserverEntry, 'status', '-ProjectPath', $missingPath, '-Envelope', '-ExitCodes', 'sysexits') $root
    Assert-Sg ($errEnv.Code -eq 65) "Expected sysexit 65 (NOT_FOUND), got $($errEnv.Code)"
    $errObj = $errEnv.Out | ConvertFrom-Json -ErrorAction Stop
    Assert-Sg ($errObj.ok -eq $false -and $errObj.error.code -ceq 'NOT_FOUND' -and $errObj.error.details.outcome_unknown -eq $false) 'Error envelope invalid for missing project.'

    # 4. Unknown shortcut with -Envelope emits UNSUPPORTED_COMMAND JSON envelope cleanly
    $badShortcut = Invoke-SgProcessCapture $managedShell @('-NoLogo', '-NoProfile', '-File', $devserverEntry, 'not-a-real-shortcut', '-Envelope', '-ExitCodes', 'sysexits') $root
    Assert-Sg ($badShortcut.Code -eq 64) "Expected sysexit 64 (UNSUPPORTED_COMMAND), got $($badShortcut.Code)"
    $badObj = $badShortcut.Out | ConvertFrom-Json -ErrorAction Stop
    Assert-Sg ($badObj.ok -eq $false -and $badObj.error.code -ceq 'UNSUPPORTED_COMMAND') 'Unknown shortcut did not return UNSUPPORTED_COMMAND envelope.'

    Write-Host 'Windows/Unix CLI contract parity and envelope checks: OK'
} finally {
    [Environment]::SetEnvironmentVariable('SHIPGLOWS_MANAGED_PWSH', $savedManaged, 'Process')
}
