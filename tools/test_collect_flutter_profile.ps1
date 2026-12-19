[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$temp = Join-Path ([IO.Path]::GetTempPath()) ('flutter-profile-test-' + [guid]::NewGuid().ToString('N'))
$project = Join-Path $temp 'project'
$samples = Join-Path $temp 'samples'
$null = New-Item -ItemType Directory -Path $project,$samples -Force
try {
    $expected = '1797683696123456'
    $millis = [long][Math]::Floor([long]$expected / 1000)
    $remainder = [long]$expected % 1000
    $stamp = [DateTimeOffset]::FromUnixTimeMilliseconds($millis).UtcDateTime.AddTicks($remainder * 10 + 9).ToString('yyyy-MM-ddTHH:mm:ss.fffffffZ')
    $status = Join-Path $temp 'mock-status.ps1'
    $projectLiteral = $project.Replace("'", "''")
    @"
`$session = if (`$env:MOCK_MISMATCH -eq '1') { '2026-01-01T00:00:00.0000000Z' } else { '$stamp' }
@{ path='$projectLiteral'; targets=@(@{ target='windows'; status='running'; flutterMode='profile'; flutterEnvironment='dev'; startedAtUtc=`$session }) } | ConvertTo-Json -Depth 5 -Compress
"@ | Set-Content -LiteralPath $status -Encoding utf8
    $measure = Join-Path $temp 'mock-measure.ps1'
    $measureText = @'
param($ProjectPath,$Samples,$Device,$Hz,$Scenario,$Seconds)
$env:MOCK_COUNT = [string]([int]$env:MOCK_COUNT + 1)
$s = [pscustomobject]@{ schema='shipglows.flutter.sample.v1'; platform='windows'; mode='profile'; scenario=$Scenario; launch_id=$env:MOCK_LAUNCH; frames=20 }
$s | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Samples ("sample-$env:MOCK_COUNT.json"))
$s
'@
    Set-Content -LiteralPath $measure -Value $measureText -Encoding utf8
    $env:MOCK_LAUNCH = $expected; $env:MOCK_COUNT = '0'; $env:MOCK_MISMATCH = '0'
    & pwsh -NoLogo -NoProfile -File (Join-Path $root 'collect_flutter_profile.ps1') -ProjectPath $project -Samples $samples -Device 'windows-test' -Hz 60 -ExpectedLaunchId $expected -StatusCommand $status -MeasureScript $measure | Out-Null
    if ($LASTEXITCODE -ne 0 -or @(Get-ChildItem $samples -File).Count -ne 3) { throw 'Three-capture success case failed.' }
    Get-ChildItem $samples -File | Remove-Item -Force
    $env:MOCK_COUNT = '0'; $env:MOCK_MISMATCH = '1'
    & pwsh -NoLogo -NoProfile -File (Join-Path $root 'collect_flutter_profile.ps1') -ProjectPath $project -Samples $samples -Device 'windows-test' -Hz 60 -ExpectedLaunchId $expected -StatusCommand $status -MeasureScript $measure 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0 -or @(Get-ChildItem $samples -File).Count -ne 0) { throw 'Launch mismatch was not rejected before capture.' }
    'PASS: three isolated captures; launch mismatch rejected before measurement.'
} finally {
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item Env:MOCK_LAUNCH,Env:MOCK_COUNT,Env:MOCK_MISMATCH -ErrorAction SilentlyContinue
}
