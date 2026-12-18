$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for Astro UI, branding & accessibility checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-astro-ui-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Site missing astro-ui, skip link, reduced motion, focus-visible, and design-system-authority.
    $missing = Join-Path $tmpRoot 'missing'
    $mSite = Join-Path $missing 'site'
    [IO.Directory]::CreateDirectory((Join-Path $mSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $mSite 'package.json'), '{"name":"missing-ui","dependencies":{"astro":"^7.5.2"}}')
    [IO.File]::WriteAllText((Join-Path $mSite 'astro.config.mjs'), 'import { defineConfig } from "astro/config"; export default defineConfig({});')
    [IO.File]::WriteAllText((Join-Path $mSite 'src\pages\index.astro'), '<html><body><h1>Hello</h1></body></html>')

    $res1 = Invoke-StackScanChecks $missing
    Assert-Sg ($res1.astro_sites -eq 1) "Expected 1 Astro site in fixture 1, got $($res1.astro_sites)"
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    foreach ($expected in @('a11y-skip-link-missing', 'a11y-reduced-motion-missing', 'a11y-focus-visible-missing', 'astro-ui-not-adopted', 'design-system-authority-missing')) {
        Assert-Sg ($codes1 -contains $expected) "Fixture 1 missing '$expected'. Found: $($codes1 -join ', ')"
    }

    # Fixture 2: Site with @shipglows/astro-ui, skip link, reduced motion, focus-visible, and authority.
    $complete = Join-Path $tmpRoot 'complete'
    $cSite = Join-Path $complete 'site'
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\styles')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $complete 'shipglows_data\technical')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $cSite 'package.json'), '{"name":"complete-ui","dependencies":{"astro":"^7.5.2","@shipglows/astro-ui":"link:../../shipglows-astro-engine/packages/ui"}}')
    [IO.File]::WriteAllText((Join-Path $cSite 'astro.config.mjs'), 'import { defineConfig } from "astro/config"; export default defineConfig({});')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\styles\global.css'), ':focus-visible { outline: 2px solid blue; } @media (prefers-reduced-motion: reduce) { * { transition: none; } }')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\pages\index.astro'), '<html><body><a href="#main-content">Aller au contenu</a><main id="main-content"><h1>Hello</h1></main></body></html>')
    [IO.File]::WriteAllText((Join-Path $complete 'shipglows_data\technical\design-system-authority.md'), "# Design System Authority`n")

    $res2 = Invoke-StackScanChecks $complete
    Assert-Sg ($res2.astro_sites -eq 1) "Expected 1 Astro site in fixture 2, got $($res2.astro_sites)"
    $codes2 = @($res2.checks | ForEach-Object { [string]$_.code })
    foreach ($forbidden in @('a11y-skip-link-missing', 'a11y-reduced-motion-missing', 'a11y-focus-visible-missing', 'astro-ui-not-adopted', 'design-system-authority-missing')) {
        Assert-Sg ($codes2 -notcontains $forbidden) "Fixture 2 unexpectedly emitted '$forbidden'"
    }

    Write-Host 'Astro UI & accessibility stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
