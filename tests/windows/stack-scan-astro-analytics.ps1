$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for Astro audience measurement & CNIL compliance checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-astro-analytics-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Non-compliant site (onthe.io, /a/s.js, @shipglows/astro-analytics without opt-out, @vercel/analytics duplicate, blocking CSP).
    $bad = Join-Path $tmpRoot 'bad'
    $bSite = Join-Path $bad 'site'
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\layouts')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $bSite 'package.json'), '{"name":"bad-analytics","dependencies":{"astro":"^7.5.2","@shipglows/astro-analytics":"link:../../shipglows-astro-engine/packages/analytics","@vercel/analytics":"^1.5.0"}}')
    [IO.File]::WriteAllText((Join-Path $bSite 'astro.config.mjs'), 'import { defineShipGlowsSite } from "@shipglows/astro-perf"; export default defineShipGlowsSite({ site: "https://example.com" });')
    [IO.File]::WriteAllText((Join-Path $bSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=3600"},{"key":"Content-Security-Policy","value":"default-src ''self''; connect-src ''self'' https://cdn.onthe.io"}]}]}')
    [IO.File]::WriteAllText((Join-Path $bSite 'src\layouts\BaseLayout.astro'), "---`nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';`n---`n<html><body><script src='https://cdn.onthe.io/io.js/abc'></script><script src='https://api.contentglows.com/a/s.js'></script><Analytics /></body></html>")

    $res1 = Invoke-StackScanChecks $bad
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes1 -contains 'analytics-third-party-tracker') "Fixture 1 missing analytics-third-party-tracker. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'analytics-legacy-script') "Fixture 1 missing analytics-legacy-script. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'analytics-optout-missing') "Fixture 1 missing analytics-optout-missing. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'analytics-vercel-duplicate') "Fixture 1 missing analytics-vercel-duplicate. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'analytics-csp-blocked') "Fixture 1 missing analytics-csp-blocked. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'analytics-csp-legacy-tracker') "Fixture 1 missing analytics-csp-legacy-tracker. Found: $($codes1 -join ', ')"

    # Fixture 2: Compliant site with Analytics + AnalyticsPrivacyNotice + compatible CSP + onthe.io mentioned only in tests/.
    $good = Join-Path $tmpRoot 'good'
    $gSite = Join-Path $good 'site'
    [IO.Directory]::CreateDirectory((Join-Path $gSite 'src\layouts')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $gSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $gSite 'tests\security')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $gSite 'package.json'), '{"name":"good-analytics","dependencies":{"astro":"^7.5.2","@shipglows/astro-analytics":"link:../../shipglows-astro-engine/packages/analytics"}}')
    [IO.File]::WriteAllText((Join-Path $gSite 'astro.config.mjs'), 'import { defineShipGlowsSite } from "@shipglows/astro-perf"; export default defineShipGlowsSite({ site: "https://example.com" });')
    [IO.File]::WriteAllText((Join-Path $gSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=3600"},{"key":"Content-Security-Policy","value":"default-src ''self''; connect-src ''self'' https://api.contentglows.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $gSite 'src\layouts\BaseLayout.astro'), "---`nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';`n---`n<html><body><Analytics /></body></html>")
    [IO.File]::WriteAllText((Join-Path $gSite 'src\pages\confidentialite.astro'), "---`nimport AnalyticsPrivacyNotice from '@shipglows/astro-analytics/AnalyticsPrivacyNotice.astro';`n---`n<AnalyticsPrivacyNotice siteName='Good' locale='fr' />")
    [IO.File]::WriteAllText((Join-Path $gSite 'tests\security\headers.test.mjs'), "if (html.includes('cdn.onthe.io')) throw new Error('boom');")

    $res2 = Invoke-StackScanChecks $good
    $codes2 = @($res2.checks | ForEach-Object { [string]$_.code })
    foreach ($forbidden in @('analytics-third-party-tracker', 'analytics-legacy-script', 'analytics-optout-missing', 'analytics-vercel-duplicate', 'analytics-csp-blocked', 'analytics-csp-legacy-tracker', 'astro-analytics-not-adopted')) {
        Assert-Sg ($codes2 -notcontains $forbidden) "Fixture 2 unexpectedly emitted '$forbidden'"
    }

    # Fixture 3: Vercel adapter webAnalytics: { enabled: true } flagged as duplicate; /api/(.*) default-src 'none' ignored.
    $adapter = Join-Path $tmpRoot 'adapter'
    $aSite = Join-Path $adapter 'site'
    [IO.Directory]::CreateDirectory((Join-Path $aSite 'src\layouts')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $aSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $aSite 'package.json'), '{"name":"adapter-analytics","dependencies":{"astro":"^7.5.2","@shipglows/astro-analytics":"link:../../shipglows-astro-engine/packages/analytics"}}')
    [IO.File]::WriteAllText((Join-Path $aSite 'astro.config.mjs'), "import vercel from '@astrojs/vercel';`nexport default { site: 'https://example.com', adapter: vercel({ webAnalytics: { enabled: true } }) };")
    [IO.File]::WriteAllText((Join-Path $aSite 'vercel.json'), '{"headers":[{"source":"/api/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''none''"}]},{"source":"/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''self''; connect-src ''self'' https://api.contentglows.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $aSite 'src\layouts\BaseLayout.astro'), "---`nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';`n---`n<html><body><Analytics /></body></html>")
    [IO.File]::WriteAllText((Join-Path $aSite 'src\pages\confidentialite.astro'), "---`nimport AnalyticsPrivacyNotice from '@shipglows/astro-analytics/AnalyticsPrivacyNotice.astro';`n---`n<AnalyticsPrivacyNotice siteName='A' locale='fr' />")
    $res3 = Invoke-StackScanChecks $adapter
    $codes3 = @($res3.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes3 -contains 'analytics-vercel-duplicate') "Fixture 3 should detect adapter webAnalytics: { enabled: true }"
    Assert-Sg ($codes3 -notcontains 'analytics-csp-blocked') "Fixture 3 should ignore /api/(.*) CSP rule"

    Write-Host 'Astro analytics stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
