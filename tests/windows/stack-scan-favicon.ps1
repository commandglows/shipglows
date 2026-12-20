$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for canonical favicon & Flutter/Vite stock placeholder checks in `shipglows stack scan -Checks`.
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$shipglowsEntry = Join-Path $root 'cli\windows\shipglows.ps1'
$managedShell = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows\toolchains\powershell\7.6.5\win-x64\pwsh.exe'))
if (-not (Test-Path -LiteralPath $managedShell -PathType Leaf)) {
    throw "The managed PowerShell 7.6.5 host is required: $managedShell"
}

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Invoke-StackScanChecks([string]$ProjectPath) {
    $errFile = [IO.Path]::GetTempFileName()
    try {
        $outLines = @(& $managedShell -NoLogo -NoProfile -File $shipglowsEntry 'stack' 'scan' '-ProjectPath' $ProjectPath '-Checks' 2>$errFile)
        $code = $LASTEXITCODE
        $errText = ([IO.File]::ReadAllText($errFile)).Trim()
        Assert-Sg ($code -eq 0) "stack scan -Checks exited $code : $errText"
        return (($outLines -join "`n") | ConvertFrom-Json -ErrorAction Stop)
    } finally {
        Remove-Item -LiteralPath $errFile -Force -ErrorAction SilentlyContinue
    }
}

# Verify all 9 canonical stock SHA-256 digests appear verbatim in cli/windows/shipglows.ps1.
$expectedDigests = @(
    '7ab2525f4b86b65d3e4c70358a17e5a1aaf6f437f99cbcc046dad73d59bb9015',
    '3dce99077602f70421c1c6b2a240bc9b83d64d86681d45f2154143310c980be3',
    'baccb205ae45f0b421be1657259b4943ac40c95094ab877f3bcbe12cd544dcbe',
    'd2c842e22a9f4ec9d996b23373a905c88d9a203b220c5c151885ad621f974b5c',
    '6aee06cdcab6b2aef74b1734c4778f4421d2da100b0ff9e52b21b55240202929',
    '3c34e1f298d0c9ea3455d46db6b7759c8211a49e9ec6e44b635fc5c87dfb4180',
    '4d470bf22d5c17d84edc5f82516d1ba8a1c09559cd761cefb792f86d9f52b540',
    'e14aa40904929bf313fded22cf7e7ffcbf1d1aac4263b5ef1be8bfce650397aa',
    '319d34f9202e5755eca5b5682e99f72ab79f7e119684a59e3c5f6513a1ca86b2'
)
$cliSource = [IO.File]::ReadAllText($shipglowsEntry)
foreach ($digest in $expectedDigests) {
    Assert-Sg ($cliSource.Contains($digest)) "shipglows.ps1 missing stock SHA-256 digest: $digest"
}

$validSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#10b981"/></svg>'
[byte[]]$validPng = [Convert]::FromBase64String('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
[byte[]]$validIco = @(0x00,0x00,0x01,0x00,0x01,0x00,0x10,0x10,0x00,0x00,0x01,0x00,0x20,0x00,0x00,0x00,0x00,0x00,0x16,0x00,0x00,0x00)

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-favicon-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # 1. Compliant Astro + Flutter monorepo.
    $ok = Join-Path $tmpRoot 'ok'
    [IO.Directory]::CreateDirectory((Join-Path $ok 'shipglows_data\branding\assets\logo')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $ok 'site\public')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $ok 'app\web')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $ok 'site\package.json'), '{"name":"ok-site","dependencies":{"astro":"^7.5.2"}}')
    [IO.File]::WriteAllText((Join-Path $ok 'app\pubspec.yaml'), "name: ok_app`ndependencies:`n  flutter:`n    sdk: flutter`n")
    [IO.File]::WriteAllText((Join-Path $ok 'shipglows_data\branding\assets\logo\favicon.svg'), $validSvg)
    [IO.File]::WriteAllText((Join-Path $ok 'site\public\favicon.svg'), $validSvg)
    [IO.File]::WriteAllBytes((Join-Path $ok 'site\public\apple-touch-icon.png'), $validPng)
    [IO.File]::WriteAllBytes((Join-Path $ok 'site\public\favicon.ico'), $validIco)
    [IO.File]::WriteAllBytes((Join-Path $ok 'app\web\favicon.png'), $validPng)

    $resOk = Invoke-StackScanChecks $ok
    $favOk = @($resOk.checks | Where-Object { ([string]$_.code).StartsWith('favicon-') })
    Assert-Sg ($favOk.Count -eq 0) "Compliant repo emitted unexpected favicon findings: $($favOk | ConvertTo-Json -Compress)"

    # 2. Missing favicon across Astro, Flutter, Tauri, and Extension.
    foreach ($kind in 'astro', 'flutter', 'tauri', 'extension') {
        $miss = Join-Path $tmpRoot ("missing-$kind")
        if ($kind -eq 'astro') {
            [IO.Directory]::CreateDirectory((Join-Path $miss 'site')) | Out-Null
            [IO.File]::WriteAllText((Join-Path $miss 'site\package.json'), '{"name":"m","dependencies":{"astro":"^7.5.2"}}')
        } elseif ($kind -eq 'flutter') {
            [IO.Directory]::CreateDirectory((Join-Path $miss 'app')) | Out-Null
            [IO.File]::WriteAllText((Join-Path $miss 'app\pubspec.yaml'), "name: m`ndependencies:`n  flutter:`n    sdk: flutter`n")
        } elseif ($kind -eq 'tauri') {
            [IO.Directory]::CreateDirectory((Join-Path $miss 'desktop\src-tauri')) | Out-Null
            [IO.File]::WriteAllText((Join-Path $miss 'desktop\src-tauri\Cargo.toml'), "[package]`nname = 'm'`n")
        } else {
            [IO.Directory]::CreateDirectory((Join-Path $miss 'ext')) | Out-Null
            [IO.File]::WriteAllText((Join-Path $miss 'ext\manifest.json'), '{"manifest_version":3,"name":"m"}')
        }
        $resMiss = Invoke-StackScanChecks $miss
        $codesMiss = @($resMiss.checks | ForEach-Object { [string]$_.code })
        Assert-Sg ($codesMiss -contains 'favicon-missing') "Missing-$kind expected favicon-missing, got: $($codesMiss -join ', ')"
        Assert-Sg ($codesMiss -contains 'favicon-surface-missing') "Missing-$kind expected favicon-surface-missing, got: $($codesMiss -join ', ')"
    }

    # 3. Surface-only favicon without canonical master emits warn.
    $surfOnly = Join-Path $tmpRoot 'surface-only'
    [IO.Directory]::CreateDirectory((Join-Path $surfOnly 'site\public')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $surfOnly 'site\package.json'), '{"name":"s","dependencies":{"astro":"^7.5.2"}}')
    [IO.File]::WriteAllText((Join-Path $surfOnly 'site\public\favicon.svg'), $validSvg)
    [IO.File]::WriteAllBytes((Join-Path $surfOnly 'site\public\apple-touch-icon.png'), $validPng)
    [IO.File]::WriteAllBytes((Join-Path $surfOnly 'site\public\favicon.ico'), $validIco)
    $resSurf = Invoke-StackScanChecks $surfOnly
    $masterWarn = @($resSurf.checks | Where-Object { [string]$_.code -eq 'favicon-master-missing' -and [string]$_.severity -eq 'warn' })
    Assert-Sg ($masterWarn.Count -eq 1) "Expected 1 favicon-master-missing warning, got: $($resSurf.checks | ConvertTo-Json -Compress)"

    # 4. Unsafe SVG emits error.
    $unsafe = Join-Path $tmpRoot 'unsafe-svg'
    [IO.Directory]::CreateDirectory((Join-Path $unsafe 'site\public')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $unsafe 'site\package.json'), '{"name":"u","dependencies":{"astro":"^7.5.2"}}')
    [IO.File]::WriteAllText((Join-Path $unsafe 'site\public\favicon.svg'), '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
    $resUnsafe = Invoke-StackScanChecks $unsafe
    $invalidHits = @($resUnsafe.checks | Where-Object { [string]$_.code -eq 'favicon-invalid' -and [string]$_.severity -eq 'error' })
    Assert-Sg ($invalidHits.Count -eq 1) "Expected favicon-invalid error for unsafe SVG, got: $($resUnsafe.checks | ConvertTo-Json -Compress)"

    # 5. Non-public repo: info when absent, clean when master exists.
    $nonPub = Join-Path $tmpRoot 'non-public'
    [IO.Directory]::CreateDirectory($nonPub) | Out-Null
    [IO.File]::WriteAllText((Join-Path $nonPub 'pyproject.toml'), "[project]`nname = 'cli'`n")
    $resNonPub1 = Invoke-StackScanChecks $nonPub
    $infoNonPub = @($resNonPub1.checks | Where-Object { [string]$_.code -eq 'favicon-master-missing-non-public' -and [string]$_.severity -eq 'info' })
    Assert-Sg ($infoNonPub.Count -eq 1) "Expected favicon-master-missing-non-public info, got: $($resNonPub1.checks | ConvertTo-Json -Compress)"
    Assert-Sg ($resNonPub1.errors -eq 0 -and $resNonPub1.warns -eq 0) "Non-public repo must not emit errors or warnings"

    [IO.Directory]::CreateDirectory((Join-Path $nonPub 'shipglows_data\branding\assets\logo')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $nonPub 'shipglows_data\branding\assets\logo\favicon.svg'), $validSvg)
    $resNonPub2 = Invoke-StackScanChecks $nonPub
    Assert-Sg ($resNonPub2.errors -eq 0 -and $resNonPub2.warns -eq 0 -and $resNonPub2.infos -eq 0) "Non-public repo with master expected zero findings"

    # 6. Stock Flutter placeholder detection using a local stock fixture when present.
    $stockCandidate = Resolve-Path -LiteralPath (Join-Path (Split-Path $root -Parent) 'nococaine\app\web\favicon.png') -ErrorAction SilentlyContinue
    if ($stockCandidate) {
        $stockRepo = Join-Path $tmpRoot 'stock-flutter'
        [IO.Directory]::CreateDirectory((Join-Path $stockRepo 'app\web')) | Out-Null
        [IO.File]::WriteAllText((Join-Path $stockRepo 'app\pubspec.yaml'), "name: sf`ndependencies:`n  flutter:`n    sdk: flutter`n")
        Copy-Item -LiteralPath $stockCandidate.ProviderPath -Destination (Join-Path $stockRepo 'app\web\favicon.png')
        $resStock = Invoke-StackScanChecks $stockRepo
        $stockHits = @($resStock.checks | Where-Object { [string]$_.code -eq 'favicon-stock-placeholder' -and [string]$_.severity -eq 'error' })
        Assert-Sg ($stockHits.Count -eq 1) "Expected favicon-stock-placeholder error on stock Flutter icon, got: $($resStock.checks | ConvertTo-Json -Compress)"
    }

    Write-Host 'Canonical favicon stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
