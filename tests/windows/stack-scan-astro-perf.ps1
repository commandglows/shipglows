$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for Astro 7 performance & technical SEO baseline checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-astro-perf-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Unhardened non-content Astro site (proves Section 5 runs even without .shipglows.content.json).
    $unhardened = Join-Path $tmpRoot 'unhardened'
    $unSite = Join-Path $unhardened 'site'
    [IO.Directory]::CreateDirectory((Join-Path $unSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $unSite 'src\components')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $unSite 'src\utils')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $unSite 'public\images')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $unSite 'public\fonts')) | Out-Null

    [IO.File]::WriteAllText((Join-Path $unSite 'src\components\BaseHead.astro'), '<title>Home</title>')

    [IO.File]::WriteAllText((Join-Path $unSite 'package.json'), @'
{
  "name": "unhardened-site",
  "dependencies": {
    "astro": "^7.4.5",
    "@sentry/astro": "^10.0.0",
    "@clerk/astro": "^3.0.0"
  }
}
'@)
    [IO.File]::WriteAllText((Join-Path $unSite 'astro.config.mjs'), @'
import { defineConfig } from "astro/config";
import sentry from "@sentry/astro";
import clerk from "@clerk/astro";

export default defineConfig({
  output: "server",
  integrations: [sentry(), clerk()]
});
'@)
    [IO.File]::WriteAllText((Join-Path $unSite 'sentry.client.config.ts'), @'
import * as Sentry from "@sentry/astro";
Sentry.init({ dsn: "https://example@sentry.io/1" });
'@)
    [IO.File]::WriteAllText((Join-Path $unSite 'src\utils\satteri-youtube-facade.mjs'), 'export function createYoutubeFacadePlugin() {}')
    [IO.File]::WriteAllText((Join-Path $unSite 'src\pages\index.astro'), @'
---
import "@shipglows/astro-ui/base.css";
---
<html>
  <head>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter" />
  </head>
  <body>
    <iframe src="https://www.youtube.com/embed/OMvIsQk7u_w"></iframe>
  </body>
</html>
'@)
    [IO.File]::WriteAllText((Join-Path $unSite 'src\components\Hero.astro'), '<section data-reveal><h1 class="animate-fade-up">Hero</h1><Widget client:load /></section>')
    [IO.File]::WriteAllText((Join-Path $unSite 'public\fonts\inter.woff2'), 'woff2')
    for ($i = 1; $i -le 5; $i++) {
        [IO.File]::WriteAllText((Join-Path $unSite "public\images\hero-$i.png"), 'png')
    }

    $res1 = Invoke-StackScanChecks $unhardened
    Assert-Sg ($res1.astro_sites -eq 1) "Expected 1 Astro site in fixture 1, got $($res1.astro_sites)"
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    foreach ($expected in @(
        'duplicate-module',
        'sentry-unoptimized',
        'sentry-namespace-import',
        'clerk-eager-on-public-pages',
        'google-fonts-external',
        'youtube-raw-iframe',
        'vercel-cache-headers-missing',
        'sitemap-missing',
        'public-raster-images',
        'astro-fonts-api-unused',
        'prefetch-unconfigured',
        'trailing-slash-unset',
        'llms-txt-missing',
        'seo-head-custom',
        'astro-perf-not-adopted',
        'output-server-wide',
        'client-load-eager',
        'hero-animation-blocks-lcp'
    )) {
        Assert-Sg ($codes1 -contains $expected) "Fixture 1 missing expected check '$expected'. Found: $($codes1 -join ', ')"
    }

    # Fixture 2: Hardened Astro 7 site using shared @shipglows/astro-* primitives.
    $hardened = Join-Path $tmpRoot 'hardened'
    $hSite = Join-Path $hardened 'site'
    [IO.Directory]::CreateDirectory((Join-Path $hSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $hSite 'src\styles')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $hSite 'public')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $hardened 'shipglows_data\technical')) | Out-Null

    [IO.File]::WriteAllText((Join-Path $hSite 'package.json'), @'
{
  "name": "hardened-site",
  "dependencies": {
    "astro": "^7.4.5",
    "@sentry/astro": "^10.0.0",
    "@clerk/astro": "^3.0.0",
    "@shipglows/astro-perf": "link:../../shipglows-astro-engine/packages/perf",
    "@shipglows/astro-ui": "link:../../shipglows-astro-engine/packages/ui",
    "@shipglows/astro-seo": "link:../../shipglows-astro-engine/packages/seo",
    "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics"
  }
}
'@)
    [IO.File]::WriteAllText((Join-Path $hSite 'vercel.json'), @'
{
  "installCommand": "bash tool/run-provide-engines.sh astro-engine . && pnpm install",
  "headers": [
    {
      "source": "/_astro/(.*)",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }]
    }
  ]
}
'@)
    [IO.File]::WriteAllText((Join-Path $hSite 'astro.config.mjs'), @'
import { defineConfig, fontProviders } from "astro/config";
import sentry from "@sentry/astro";
import sitemap from "@astrojs/sitemap";
import clerk from "@clerk/astro";
import { shipglowsPerfDefaults, leanSentryOptions, deferredClerk, createYoutubeFacadePlugin } from "@shipglows/astro-perf";
import { shipglowsFonts } from "@shipglows/astro-ui/fonts";

export default defineConfig({
  site: "https://hardened.example",
  trailingSlash: "never",
  ...shipglowsPerfDefaults(),
  fonts: shipglowsFonts({ provider: fontProviders.local() }),
  integrations: [
    sentry(leanSentryOptions()),
    deferredClerk(clerk, { signInUrl: "/connexion" }),
    sitemap(),
  ],
  markdown: {
    processor: { plugins: [createYoutubeFacadePlugin()] },
  },
});
'@)
    [IO.File]::WriteAllText((Join-Path $hSite 'sentry.client.config.ts'), @'
import { deferSentryClient, leanSentryClientConfig } from "@shipglows/astro-perf/sentry";
deferSentryClient({
  load: () => import("@sentry/astro"),
  config: leanSentryClientConfig({ dsn: "https://example@sentry.io/1", isProd: import.meta.env.PROD }),
});
'@)
    [IO.File]::WriteAllText((Join-Path $hSite 'src\styles\global.css'), ':focus-visible { outline: 2px solid currentColor; } @media (prefers-reduced-motion: reduce) { * { transition: none; } }')
    [IO.File]::WriteAllText((Join-Path $hSite 'src\pages\index.astro'), "---`nimport SkipLink from '@shipglows/astro-ui/components/SkipLink.astro';`nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';`nimport AnalyticsOptOut from '@shipglows/astro-analytics/AnalyticsOptOut.astro';`n---`n<html><body><SkipLink /><main id=`"main-content`"><h1>Hardened</h1><AnalyticsOptOut /></main><Analytics /></body></html>")
    [IO.File]::WriteAllText((Join-Path $hardened 'shipglows_data\technical\design-system-authority.md'), "# Design System Authority`n")
    $validSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#10b981"/></svg>'
    [byte[]]$validPng = [Convert]::FromBase64String('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
    [byte[]]$validIco = @(0x00,0x00,0x01,0x00,0x01,0x00,0x10,0x10,0x00,0x00,0x01,0x00,0x20,0x00,0x00,0x00,0x00,0x00,0x16,0x00,0x00,0x00)
    [IO.Directory]::CreateDirectory((Join-Path $hardened 'shipglows_data\branding\assets\logo')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $hardened 'shipglows_data\branding\assets\logo\favicon.svg'), $validSvg)
    [IO.File]::WriteAllText((Join-Path $hSite 'public\favicon.svg'), $validSvg)
    [IO.File]::WriteAllBytes((Join-Path $hSite 'public\favicon.png'), $validPng)
    [IO.File]::WriteAllBytes((Join-Path $hSite 'public\apple-touch-icon.png'), $validPng)
    [IO.File]::WriteAllBytes((Join-Path $hSite 'public\favicon.ico'), $validIco)
    [IO.File]::WriteAllText((Join-Path $hSite 'public\llms.txt'), '# Hardened')

    $res2 = Invoke-StackScanChecks $hardened
    Assert-Sg ($res2.astro_sites -eq 1) "Expected 1 Astro site in fixture 2, got $($res2.astro_sites)"
    Assert-Sg ($res2.errors -eq 0 -and $res2.warns -eq 0 -and $res2.infos -eq 0) "Fixture 2 expected zero findings, got: $($res2.checks | ConvertTo-Json -Compress)"

    # Fixture 3: One-call defineShipGlowsSite + @shipglows/astro-seo/head yields zero false positives.
    $oneCall = Join-Path $tmpRoot 'onecall'
    $oSite = Join-Path $oneCall 'site'
    [IO.Directory]::CreateDirectory((Join-Path $oSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $oSite 'src\components')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $oSite 'src\styles')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $oSite 'public')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $oneCall 'shipglows_data\technical')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $oSite 'package.json'), @'
{
  "name": "onecall-site",
  "dependencies": {
    "astro": "^7.4.5",
    "@sentry/astro": "^10.0.0",
    "@clerk/astro": "^3.0.0",
    "@shipglows/astro-perf": "link:../../shipglows-astro-engine/packages/perf",
    "@shipglows/astro-seo": "link:../../shipglows-astro-engine/packages/seo",
    "@shipglows/astro-ui": "link:../../shipglows-astro-engine/packages/ui",
    "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics"
  }
}
'@)
    [IO.File]::WriteAllText((Join-Path $oSite 'vercel.json'), '{"installCommand":"bash tool/run-provide-engines.sh astro-engine . && pnpm install","headers":[{"source":"/_astro/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=31536000, immutable"}]}]}')
    [IO.File]::WriteAllText((Join-Path $oSite 'astro.config.mjs'), @'
import { defineConfig, fontProviders } from "astro/config";
import sentry from "@sentry/astro";
import clerk from "@clerk/astro";
import sitemap from "@astrojs/sitemap";
import { defineShipGlowsSite, createYoutubeFacadePlugin } from "@shipglows/astro-perf";
import { shipglowsFonts } from "@shipglows/astro-ui/fonts";

export default defineConfig(defineShipGlowsSite({
  site: "https://onecall.example",
  fonts: shipglowsFonts({ provider: fontProviders.local() }),
  sentry: { integration: sentry },
  clerk: { integration: clerk },
  sitemap: { integration: sitemap },
  markdown: { processor: { plugins: [createYoutubeFacadePlugin()] } },
}));
'@)
    [IO.File]::WriteAllText((Join-Path $oSite 'src\styles\global.css'), ':focus-visible { outline: 2px solid currentColor; } @media (prefers-reduced-motion: reduce) { * { transition: none; } }')
    [IO.File]::WriteAllText((Join-Path $oSite 'src\components\BaseHead.astro'), '---\nimport SeoHead from "@shipglows/astro-seo/head/SeoHead.astro";\n---\n<SeoHead title="One" description="Desc" />')
    [IO.File]::WriteAllText((Join-Path $oSite 'src\pages\index.astro'), "---`nimport SkipLink from '@shipglows/astro-ui/components/SkipLink.astro';`nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';`nimport AnalyticsOptOut from '@shipglows/astro-analytics/AnalyticsOptOut.astro';`n---`n<html><body><SkipLink /><main id=`"main-content`"><h1>One</h1><AnalyticsOptOut /></main><Analytics /></body></html>")
    [IO.File]::WriteAllText((Join-Path $oSite 'src\pages\llms.txt.ts'), 'export function GET() { return new Response("ok"); }')
    [IO.File]::WriteAllText((Join-Path $oneCall 'shipglows_data\technical\design-system-authority.md'), "# Design System Authority`n")
    [IO.Directory]::CreateDirectory((Join-Path $oneCall 'shipglows_data\branding\assets\logo')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $oneCall 'shipglows_data\branding\assets\logo\favicon.svg'), $validSvg)
    [IO.File]::WriteAllText((Join-Path $oSite 'public\favicon.svg'), $validSvg)
    [IO.File]::WriteAllBytes((Join-Path $oSite 'public\apple-touch-icon.png'), $validPng)
    [IO.File]::WriteAllBytes((Join-Path $oSite 'public\favicon.ico'), $validIco)
    $res3 = Invoke-StackScanChecks $oneCall
    Assert-Sg ($res3.astro_sites -eq 1) "Expected 1 Astro site in fixture 3, got $($res3.astro_sites)"
    Assert-Sg ($res3.errors -eq 0 -and $res3.warns -eq 0 -and $res3.infos -eq 0) "Fixture 3 expected zero findings, got: $($res3.checks | ConvertTo-Json -Compress)"

    # Fixture 4: trailingSlash: "ignore" + eager named Sentry client init.
    $drift = Join-Path $tmpRoot 'drift'
    $dSite = Join-Path $drift 'site'
    [IO.Directory]::CreateDirectory((Join-Path $dSite 'src\pages')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $dSite 'public')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $dSite 'package.json'), @'
{
  "name": "drift-site",
  "dependencies": {
    "astro": "^7.5.2",
    "@sentry/astro": "^10.0.0",
    "@shipglows/astro-perf": "link:../../shipglows-astro-engine/packages/perf"
  }
}
'@)
    [IO.File]::WriteAllText((Join-Path $dSite 'astro.config.mjs'), @'
import { defineConfig } from "astro/config";
import { defineShipGlowsSite } from "@shipglows/astro-perf";
export default defineConfig(defineShipGlowsSite({
  site: "https://drift.example",
  trailingSlash: "ignore",
}));
'@)
    [IO.File]::WriteAllText((Join-Path $dSite 'sentry.client.config.ts'), @'
import { init } from "@sentry/astro";
init({ dsn: "https://example@sentry.io/1" });
'@)
    [IO.File]::WriteAllText((Join-Path $dSite 'src\pages\index.astro'), '<html><body><h1>Drift</h1></body></html>')
    $res4 = Invoke-StackScanChecks $drift
    Assert-Sg ($res4.astro_sites -eq 1) "Expected 1 Astro site in fixture 4, got $($res4.astro_sites)"
    $codes4 = @($res4.checks | ForEach-Object { [string]$_.code })
    foreach ($expected in @('trailing-slash-ignore', 'sentry-eager-client')) {
        Assert-Sg ($codes4 -contains $expected) "Fixture 4 missing expected check '$expected'. Found: $($codes4 -join ', ')"
    }

    Write-Host 'Astro perf & SEO stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
