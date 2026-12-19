$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for product lifecycle checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-product-lifecycle-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Missing roadmap.json endpoint, unlinked shipped item, broken link, unwired app, version drift.
    $broken = Join-Path $tmpRoot 'broken'
    $bSite = Join-Path $broken 'site'
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\content\updates\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\content\roadmap\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $broken 'app\lib')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $broken '.shipglows.product-updates.json'), '{"schema":"shipglows.product-updates/v1","sites":[{"root":"site","products":["demo"]}]}')
    [IO.File]::WriteAllText((Join-Path $bSite 'package.json'), '{"name":"broken-pl","dependencies":{"astro":"^7.5.2","@shipglows/astro-updates":"link:../../e/u","@shipglows/astro-roadmap":"link:../../e/r"}}')
    [IO.File]::WriteAllText((Join-Path $bSite 'astro.config.mjs'), 'export default { site: "https://demo.example" };')
    [IO.File]::WriteAllText((Join-Path $bSite 'src\content\updates\fr\v1-0-0.md'), "---`ntitle: v1`npublishedAt: 2026-12-01`nversion: 1.0.0`nstatus: published`nrelatedRoadmap: [ghost-item]`n---`nBody`n")
    [IO.File]::WriteAllText((Join-Path $bSite 'src\content\roadmap\fr\unlinked.md'), "---`ntitle: Unlinked`nstatus: shipped`nvisibility: public`n---`n")
    [IO.File]::WriteAllText((Join-Path $bSite 'src\content\roadmap\fr\bad.md'), "---`ntitle: Bad`nstatus: shipped`nvisibility: public`nshippedIn: missing-update`n---`n")
    [IO.File]::WriteAllText((Join-Path $broken 'app\pubspec.yaml'), "name: demo_app`nversion: 1.2.0+3`n")
    [IO.File]::WriteAllText((Join-Path $broken 'app\lib\main.dart'), 'void main() {}')

    $res1 = Invoke-StackScanChecks $broken
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes1 -contains 'product-roadmap-registry-missing') "Fixture 1 missing product-roadmap-registry-missing. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'product-shipped-unlinked') "Fixture 1 missing product-shipped-unlinked. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'product-link-broken') "Fixture 1 missing product-link-broken. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'product-app-updates-unwired') "Fixture 1 missing product-app-updates-unwired. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'product-version-drift') "Fixture 1 missing product-version-drift. Found: $($codes1 -join ', ')"

    # Fixture 2: roadmap.json present without CORS in vercel.json.
    $nocors = Join-Path $tmpRoot 'nocors'
    $nSite = Join-Path $nocors 'site'
    [IO.Directory]::CreateDirectory((Join-Path $nSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $nSite 'package.json'), '{"name":"nocors-pl","dependencies":{"astro":"^7.5.2","@shipglows/astro-roadmap":"link:../../e/r"}}')
    [IO.File]::WriteAllText((Join-Path $nSite 'astro.config.mjs'), 'export default { site: "https://demo.example" };')
    [IO.File]::WriteAllText((Join-Path $nSite 'src\pages\roadmap.json.ts'), 'export function GET() { return new Response("{}"); }')
    [IO.File]::WriteAllText((Join-Path $nSite 'vercel.json'), '{"headers":[]}')

    $res2 = Invoke-StackScanChecks $nocors
    $codes2 = @($res2.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes2 -contains 'product-roadmap-cors-missing') "Fixture 2 missing product-roadmap-cors-missing. Found: $($codes2 -join ', ')"

    # Fixture 3: Clean aligned product repo.
    $clean = Join-Path $tmpRoot 'clean'
    $cSite = Join-Path $clean 'site'
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\content\updates\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\content\roadmap\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $clean 'app\lib')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $clean '.shipglows.product-updates.json'), '{"schema":"shipglows.product-updates/v1","sites":[{"root":"site","products":["demo"]}]}')
    [IO.File]::WriteAllText((Join-Path $cSite 'package.json'), '{"name":"clean-pl","dependencies":{"astro":"^7.5.2","@shipglows/astro-updates":"link:../../e/u","@shipglows/astro-roadmap":"link:../../e/r"}}')
    [IO.File]::WriteAllText((Join-Path $cSite 'astro.config.mjs'), 'export default { site: "https://demo.example" };')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\pages\updates.json.ts'), 'export function GET() { return new Response("[]"); }')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\pages\roadmap.json.ts'), 'export function GET() { return new Response("{}"); }')
    [IO.File]::WriteAllText((Join-Path $cSite 'vercel.json'), '{"headers":[{"source":"/updates.json","headers":[{"key":"Access-Control-Allow-Origin","value":"*"}]},{"source":"/roadmap.json","headers":[{"key":"Access-Control-Allow-Origin","value":"*"}]}]}')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\content\updates\fr\v1-2-0.md'), "---`ntitle: v1.2`npublishedAt: 2026-12-01`nversion: 1.2.0`nstatus: published`nrelatedRoadmap:`n  - sync-ok`n  - sync-two`n---`nBody`n")
    [IO.File]::WriteAllText((Join-Path $cSite 'src\content\roadmap\fr\sync-ok.md'), "---`ntitle: Sync`nstatus: shipped`nvisibility: public`nshippedIn:`n  - v1-2-0`n---`n")
    [IO.File]::WriteAllText((Join-Path $cSite 'src\content\roadmap\fr\sync-two.md'), "---`ntitle: Sync two`nstatus: shipped`nvisibility: public`nshippedIn: v1-2-0`n---`n")
    [IO.File]::WriteAllText((Join-Path $clean 'app\pubspec.yaml'), "name: demo_app`nversion: 1.2.0+3`ndependencies:`n  shipglows_product_lifecycle: ^0.1.0`n")
    [IO.File]::WriteAllText((Join-Path $clean 'app\lib\main.dart'), "import 'package:shipglows_product_lifecycle/shipglows_product_lifecycle.dart';`n")

    $res3 = Invoke-StackScanChecks $clean
    $codes3 = @($res3.checks | ForEach-Object { [string]$_.code })
    foreach ($unexpected in @('product-roadmap-registry-missing','product-roadmap-cors-missing','product-updates-cors-missing','product-shipped-unlinked','product-link-broken','product-app-updates-unwired','product-version-drift')) {
        Assert-Sg ($codes3 -notcontains $unexpected) "Fixture 3 unexpectedly emitted '$unexpected'"
    }

    # Fixture 4: Broken link when opposite collection is empty + mergedInto: null still flagged + non-wildcard CORS rejected.
    $edge = Join-Path $tmpRoot 'edge'
    $eSite = Join-Path $edge 'site'
    [IO.Directory]::CreateDirectory((Join-Path $eSite 'src\content\roadmap\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $eSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $eSite 'package.json'), '{"name":"edge-pl","dependencies":{"astro":"^7.5.2","@shipglows/astro-roadmap":"link:../../e/r"}}')
    [IO.File]::WriteAllText((Join-Path $eSite 'astro.config.mjs'), 'export default { site: "https://demo.example" };')
    [IO.File]::WriteAllText((Join-Path $eSite 'src\pages\roadmap.json.ts'), 'export function GET() { return new Response("{}"); }')
    [IO.File]::WriteAllText((Join-Path $eSite 'vercel.json'), '{"headers":[{"source":"/roadmap.json","headers":[{"key":"Access-Control-Allow-Origin","value":"https://example.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $eSite 'src\content\roadmap\fr\orphan.md'), "---`ntitle: Orphan`nstatus: shipped`nvisibility: public`nmergedInto: null`nshippedIn:`n  - missing-upd`n---`n")
    [IO.File]::WriteAllText((Join-Path $eSite 'src\content\roadmap\fr\unlinked-null.md'), "---`ntitle: Unlinked null`nstatus: shipped`nvisibility: public`nmergedInto: null`n---`n")

    $res4 = Invoke-StackScanChecks $edge
    $codes4 = @($res4.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes4 -contains 'product-roadmap-cors-missing') "Fixture 4 should reject non-wildcard CORS"
    Assert-Sg ($codes4 -contains 'product-link-broken') "Fixture 4 should flag broken shippedIn even when updates dir is empty"
    Assert-Sg ($codes4 -contains 'product-shipped-unlinked') "Fixture 4 should flag mergedInto: null shipped item"

    # Fixture 5: Multi-line YAML shippedIn list with valid first entry and broken second entry must be caught.
    $multi = Join-Path $tmpRoot 'multi'
    $mSite = Join-Path $multi 'site'
    [IO.Directory]::CreateDirectory((Join-Path $mSite 'src\content\updates\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $mSite 'src\content\roadmap\fr')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $mSite 'package.json'), '{"name":"multi-pl","dependencies":{"astro":"^7.5.2","@shipglows/astro-updates":"link:../../e/u","@shipglows/astro-roadmap":"link:../../e/r"}}')
    [IO.File]::WriteAllText((Join-Path $mSite 'astro.config.mjs'), 'export default { site: "https://demo.example" };')
    [IO.File]::WriteAllText((Join-Path $mSite 'src\content\updates\fr\upd-1.md'), "---`ntitle: u1`npublishedAt: 2026-12-01`nversion: 1.0.0`nstatus: published`nrelatedRoadmap:`n  - item-1`n---`nBody`n")
    [IO.File]::WriteAllText((Join-Path $mSite 'src\content\roadmap\fr\item-1.md'), "---`ntitle: i1`nstatus: shipped`nvisibility: public`nshippedIn:`n  - upd-1`n  - upd-missing`n---`n")
    $res5 = Invoke-StackScanChecks $multi
    $broken5 = @($res5.checks | Where-Object { $_.code -eq 'product-link-broken' })
    Assert-Sg ($broken5.Count -eq 1 -and ([string]$broken5[0].message) -match 'upd-missing') "Fixture 5 should flag only second missing YAML entry 'upd-missing'. Got: $($broken5 | ConvertTo-Json -Compress)"

    Write-Host 'Product lifecycle stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
