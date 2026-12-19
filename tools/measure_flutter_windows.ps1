# Record one profile interval without writing a VM service address to disk.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9_-]{0,63}$')][string]$Device,
    [Parameter(Mandatory)][ValidateRange(1, 1000)][int]$Hz,
    [Parameter(Mandatory)][string]$Samples,
    [ValidatePattern('^[a-z0-9][a-z0-9_-]{0,63}$')][string]$Scenario = 'window-resize',
    [ValidateRange(3, 120)][int]$Seconds = 5
)
$ErrorActionPreference = 'Stop'
$app = (Get-Item -LiteralPath $ProjectPath).FullName
$scope = @('.')
$sourceFiles = @('lib', 'windows', 'pubspec.yaml', 'pubspec.lock', 'assets')
if ((Split-Path $app -Leaf) -eq 'app' -and !(Test-Path -LiteralPath (Join-Path $app '.git'))) {
    $scope += '../packages'
    $sourceFiles += '../packages'
}
$revision = git -C $app log -1 --format=%H -- $scope
if ($LASTEXITCODE -ne 0 -or -not $revision) { throw 'A versioned Flutter application is required.' }
function Assert-CleanFlutterSource {
    $changes = git -C $app status --porcelain -- $sourceFiles
    if ($LASTEXITCODE -ne 0 -or $changes) { throw 'Commit or isolate pending Flutter source changes before measuring.' }
}
Assert-CleanFlutterSource
$statusJson = s status -ProjectPath $app -Json | Out-String
if ($LASTEXITCODE -ne 0) { throw 'Cannot read managed status.' }
$status = $statusJson | ConvertFrom-Json
if ($status.path -ne $app) { throw 'The managed project path differs from the requested app.' }
$profile = @($status.targets | Where-Object {
    $_.target -eq 'windows' -and $_.status -eq 'running' -and $_.flutterMode -eq 'profile' -and $_.flutterEnvironment -eq 'dev'
})
if ($profile.Count -ne 1) { throw 'Start one managed Windows development profile first.' }

if ($Scenario -eq 'window-resize') {
    if (-not ('FlutterWindowProbe' -as [type])) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class FlutterWindowProbe {
    [StructLayout(LayoutKind.Sequential)]
    public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr window, out Rect rect);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr window);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int width, int height, uint flags);
}
"@
    }
    $runner = Join-Path $app 'build\windows\x64\runner\Profile'
    $windows = @(Get-Process | Where-Object {
        $_.MainWindowHandle -ne 0 -and $_.Path -and [IO.Path]::GetDirectoryName($_.Path) -eq $runner
    })
    if ($windows.Count -ne 1) { throw 'Expected one visible profile window for this application.' }
    $window = $windows[0].MainWindowHandle
    $initial = [FlutterWindowProbe+Rect]::new()
    if ([FlutterWindowProbe]::IsIconic($window) -or [FlutterWindowProbe]::IsZoomed($window) -or
        -not [FlutterWindowProbe]::GetWindowRect($window, [ref]$initial)) {
        throw 'Resize requires a normal, restored window.'
    }
}

function Invoke-ResizeScenario {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    try {
        while ($clock.ElapsedMilliseconds -lt ($Seconds * 1000 - 200)) {
            $phase = $clock.ElapsedMilliseconds % 1600
            $width = 1200 + [int]([Math]::Abs($phase - 800) * 0.3)
            # SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE
            if (-not [FlutterWindowProbe]::SetWindowPos($window, 0, 0, 0, $width, 800, 22)) {
                throw 'The profile window could not be resized.'
            }
            Start-Sleep -Milliseconds 16
        }
    } finally {
        if (-not [FlutterWindowProbe]::SetWindowPos($window, 0, 0, 0,
            ($initial.Right - $initial.Left), ($initial.Bottom - $initial.Top), 22)) {
            throw 'The original window size could not be restored.'
        }
    }
}

$probe = Join-Path $PSScriptRoot 'flutter_profile_probe.dart'
$ready = $false
$result = $statusJson | dart $probe --scenario $Scenario --seconds $Seconds --hz $Hz --device $Device 2>&1 |
    ForEach-Object {
        if ($_.ToString().Trim() -eq 'READY') {
            $ready = $true
            Write-Host "Capturing $Scenario for $Seconds seconds"
            if ($Scenario -eq 'window-resize') { Invoke-ResizeScenario }
        } else {
            $_.ToString()
        }
    }
if ($LASTEXITCODE -ne 0 -or -not $ready) { throw "Probe failed. $result" }
$sample = $result | ConvertFrom-Json
if ($sample.schema -ne 'shipglows.flutter.sample.v1' -or $sample.frames -lt 1) { throw 'Invalid sample.' }
Assert-CleanFlutterSource
if ((git -C $app log -1 --format=%H -- $scope) -ne $revision) { throw 'Revision changed during capture.' }
$sample | Add-Member -NotePropertyName revision -NotePropertyValue $revision
$folder = [IO.Directory]::CreateDirectory($Samples)
$outputFile = Join-Path $folder.FullName ("{0}-{1}.json" -f $sample.project, [guid]::NewGuid())
$sample | ConvertTo-Json | Set-Content -LiteralPath $outputFile -Encoding utf8
$sample
