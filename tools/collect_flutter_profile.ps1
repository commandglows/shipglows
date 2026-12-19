# Collect three validated samples from one already-running managed Windows profile session.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$Samples,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9_-]{0,63}$')][string]$Device,
    [Parameter(Mandatory)][ValidateRange(1,1000)][int]$Hz,
    [Parameter(Mandatory)][ValidatePattern('^[0-9]{10,20}$')][string]$ExpectedLaunchId,
    [Parameter(DontShow)][string]$StatusCommand,
    [Parameter(DontShow)][string]$MeasureScript
)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { [Console]::Error.WriteLine('PowerShell 7 or later is required.'); exit 2 }
try {
    if (-not [IO.Path]::IsPathFullyQualified($ProjectPath) -or -not [IO.Path]::IsPathFullyQualified($Samples)) { throw 'Paths must be absolute.' }
    $project = (Get-Item -LiteralPath $ProjectPath -ErrorAction Stop).FullName
    $sampleDir = (Get-Item -LiteralPath $Samples -ErrorAction Stop).FullName
    if (@(Get-ChildItem -LiteralPath $sampleDir -Force).Count -ne 0) { throw 'Samples directory must be empty.' }
    if (-not $StatusCommand) {
        $cmd = Get-Command s -ErrorAction Stop
        $StatusCommand = $cmd.Source
    }
    if (-not $MeasureScript) { $MeasureScript = Join-Path $PSScriptRoot 'measure_flutter_windows.ps1' }
    if (-not (Test-Path -LiteralPath $MeasureScript -PathType Leaf)) { throw 'Measurement script is unavailable.' }

    function Read-ManagedProfile {
        $raw = (& $StatusCommand status -ProjectPath $project -Json 2>$null | Out-String)
        $statusOk = if ([IO.Path]::GetExtension($StatusCommand) -ieq '.ps1') { $? } else { $LASTEXITCODE -eq 0 }
        if (-not $statusOk) { throw 'Managed status could not be read.' }
        $s = $raw | ConvertFrom-Json -ErrorAction Stop
        if ($s.path -ne $project) { throw 'Managed project path mismatch.' }
        $targets = @($s.targets | Where-Object { $_.target -eq 'windows' -and $_.status -eq 'running' -and $_.flutterMode -eq 'profile' -and $_.flutterEnvironment -eq 'dev' })
        if ($targets.Count -ne 1) { throw 'Expected one active managed Windows development profile session.' }
        $launch = $targets[0].startedAtUtc ?? $targets[0].startTimeUtc
        if (-not $launch) { throw 'Managed session launch time is unavailable.' }
        # Match Dart DateTime.microsecondsSinceEpoch exactly.
        $launchTime = if ($launch -is [DateTime]) { [DateTimeOffset]$launch.ToUniversalTime() } else { [DateTimeOffset]::Parse([string]$launch) }
        $launchId = $launchTime.ToUniversalTime().ToUnixTimeMilliseconds() * 1000
        $fraction = $launchTime.UtcDateTime.Ticks % [TimeSpan]::TicksPerMillisecond
        $launchId = [string]([long]$launchId + [long][math]::Floor($fraction / 10))
        if ($launchId -ne $ExpectedLaunchId) { throw 'Managed session does not match ExpectedLaunchId.' }
    }
    $captures = @()
    for ($i = 1; $i -le 3; $i++) {
        Read-ManagedProfile
        $before = @(Get-ChildItem -LiteralPath $sampleDir -File -Force).Count
        $result = @(& $MeasureScript -ProjectPath $project -Samples $sampleDir -Device $Device -Hz $Hz -Scenario window-resize -Seconds 5 2>$null)
        $measureOk = if ([IO.Path]::GetExtension($MeasureScript) -ieq '.ps1') { $? } else { $LASTEXITCODE -eq 0 }
        if (-not $measureOk -or $result.Count -ne 1) { throw 'A measurement failed.' }
        $sample = if ($result[0] -is [string]) { $result[0] | ConvertFrom-Json -ErrorAction Stop } else { $result[0] }
        if ($sample.schema -ne 'shipglows.flutter.sample.v1' -or $sample.platform -ne 'windows' -or $sample.mode -ne 'profile' -or $sample.scenario -ne 'window-resize' -or [string]$sample.launch_id -ne $ExpectedLaunchId) { throw 'Measurement result did not match the requested session.' }
        $after = @(Get-ChildItem -LiteralPath $sampleDir -File -Force).Count
        if ($after -ne ($before + 1)) { throw 'Measurement did not create exactly one sample.' }
        $captures += $sample
    }
    [pscustomobject]@{ schema='shipglows.flutter.profile-set.v1'; samples=$captures } | ConvertTo-Json -Depth 8
    exit 0
} catch {
    [Console]::Error.WriteLine('Flutter profile collection failed safely.')
    exit 2
}
