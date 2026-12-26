$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for late-2026 Astro/Vercel v12, Flutter 3.47->3.50, and Convex 1.52 guardrails in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-2026-guardrails-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # --- 1. Astro + @astrojs/vercel v12 runtime pinning & edge cache isolation ---
    $astroOmitted = Join-Path $tmpRoot 'astro-omitted'
    [IO.Directory]::CreateDirectory((Join-Path $astroOmitted 'site\src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $astroOmitted 'site\package.json'), '{"name":"ao","dependencies":{"astro":"^7.5.3","@astrojs/vercel":"^12.0.3"}}')
    [IO.File]::WriteAllText((Join-Path $astroOmitted 'site\astro.config.mjs'), 'export default {};')
    $res = Invoke-StackScanChecks $astroOmitted
    $hit = @($res.checks | Where-Object { $_.code -eq 'vercel-node-engine-unpinned' -and $_.severity -eq 'warn' })
    Assert-Sg ($hit.Count -eq 1) "Omitted engines.node under @astrojs/vercel 12+ must warn vercel-node-engine-unpinned"

    $astroOpen = Join-Path $tmpRoot 'astro-open'
    [IO.Directory]::CreateDirectory((Join-Path $astroOpen 'site\src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $astroOpen 'site\package.json'), '{"name":"aopen","engines":{"node":">=24.0.0"},"dependencies":{"astro":"^7.5.3","@astrojs/vercel":"^12.0.3"}}')
    [IO.File]::WriteAllText((Join-Path $astroOpen 'site\astro.config.mjs'), 'export default {};')
    $res = Invoke-StackScanChecks $astroOpen
    $hit = @($res.checks | Where-Object { $_.code -eq 'vercel-node-engine-unpinned' -and $_.severity -eq 'warn' })
    Assert-Sg ($hit.Count -eq 1) "Open-ended engines.node '>=24.0.0' under @astrojs/vercel 12+ must warn vercel-node-engine-unpinned"

    $astroOldNode = Join-Path $tmpRoot 'astro-old-node'
    [IO.Directory]::CreateDirectory((Join-Path $astroOldNode 'site\src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $astroOldNode 'site\package.json'), '{"name":"aold","engines":{"node":"20.x"},"dependencies":{"astro":"^7.5.3","@astrojs/vercel":"^12.0.3"}}')
    [IO.File]::WriteAllText((Join-Path $astroOldNode 'site\astro.config.mjs'), 'export default {};')
    $res = Invoke-StackScanChecks $astroOldNode
    $hit = @($res.checks | Where-Object { $_.code -eq 'vercel-node-version-unsupported' -and $_.severity -eq 'error' })
    Assert-Sg ($hit.Count -eq 1) "engines.node '20.x' under @astrojs/vercel 12+ must error vercel-node-version-unsupported"

    $astroClean = Join-Path $tmpRoot 'astro-clean'
    [IO.Directory]::CreateDirectory((Join-Path $astroClean 'site\src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $astroClean 'site\package.json'), '{"name":"aclean","engines":{"node":"24.x"},"dependencies":{"astro":"^7.5.3","@astrojs/vercel":"^12.0.3"}}')
    [IO.File]::WriteAllText((Join-Path $astroClean 'site\astro.config.mjs'), 'import vercel from "@astrojs/vercel"; export default { adapter: vercel({ edgeMiddleware: true }), experimental: { cache: cacheVercel() } };')
    $res = Invoke-StackScanChecks $astroClean
    $vercelHits = @($res.checks | Where-Object { ([string]$_.code).StartsWith('vercel-node-') -or $_.code -eq 'vercel-edge-cache-isolation' })
    Assert-Sg ($vercelHits.Count -eq 0) "Pinned 24.x + @astrojs/vercel 12.0.3 must emit zero vercel-node/edge findings; got: $($vercelHits | ConvertTo-Json -Compress)"

    $astroEdgeBug = Join-Path $tmpRoot 'astro-edge-bug'
    [IO.Directory]::CreateDirectory((Join-Path $astroEdgeBug 'site\src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $astroEdgeBug 'site\package.json'), '{"name":"aedge","engines":{"node":"24.x"},"dependencies":{"astro":"^7.5.3","@astrojs/vercel":"12.0.1"}}')
    [IO.File]::WriteAllText((Join-Path $astroEdgeBug 'site\astro.config.mjs'), 'import vercel from "@astrojs/vercel"; export default { adapter: vercel({ edgeMiddleware: true }), cache: cacheVercel() };')
    $res = Invoke-StackScanChecks $astroEdgeBug
    $hit = @($res.checks | Where-Object { $_.code -eq 'vercel-edge-cache-isolation' -and $_.severity -eq 'error' })
    Assert-Sg ($hit.Count -eq 1) "edgeMiddleware + cacheVercel() on @astrojs/vercel 12.0.1 must error vercel-edge-cache-isolation"

    # --- 2. Flutter 3.47 -> 3.50 guardrails ---
    $flBad = Join-Path $tmpRoot 'flutter-bad'
    [IO.Directory]::CreateDirectory((Join-Path $flBad 'app\lib')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $flBad 'app\pubspec.yaml'), @"
name: bad_app
dependencies:
  flutter:
    sdk: flutter
  go_router: ^18.2.0
  flutter_riverpod: ^3.5.0
"@)
    [IO.File]::WriteAllText((Join-Path $flBad 'app\lib\main.dart'), @"
import 'dart:html';
import 'package:flutter/material.dart';
Widget buildHeading(dynamic s, dynamic v) {
  final t = s.textScaleFactor;
  final w = s.withClampedTextScaling(maxScaleFactor: 1.2);
  final p = WillPopScope(onWillPop: () async => true);
  final x = v.valueOrNull;
  return Semantics(header: true, ignoringSemantics: true, child: const Text('Title'));
}
"@)
    $res = Invoke-StackScanChecks $flBad
    $codes = @($res.checks | ForEach-Object { [string]$_.code })
    foreach ($expected in @(
        'flutter-material-ui-dependency-mismatch',
        'flutter-semantics-header-deprecated',
        'flutter-ignoring-semantics-removed',
        'flutter-text-scale-factor-deprecated',
        'flutter-clamped-text-scaling',
        'flutter-will-pop-scope-removed',
        'flutter-async-value-or-null-removed',
        'flutter-legacy-js-interop'
    )) {
        Assert-Sg ($codes -contains $expected) "Flutter bad fixture missing '$expected'. Found: $($codes -join ', ')"
    }

    $flAmbig = Join-Path $tmpRoot 'flutter-ambig'
    [IO.Directory]::CreateDirectory((Join-Path $flAmbig 'app\lib')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $flAmbig 'app\pubspec.yaml'), @"
name: ambig_app
dependencies:
  flutter:
    sdk: flutter
  material_ui: ^1.0.0
  go_router: ^18.2.0
"@)
    [IO.File]::WriteAllText((Join-Path $flAmbig 'app\lib\main.dart'), @"
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:material_ui/material_ui.dart';
"@)
    $res = Invoke-StackScanChecks $flAmbig
    $codes = @($res.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes -contains 'flutter-localizations-ambiguous-import') "Migrated app without 'show GlobalWidgetsLocalizations' must warn flutter-localizations-ambiguous-import"
    Assert-Sg ($codes -notcontains 'flutter-material-ui-dependency-mismatch') "Migrated app with material_ui must not warn mismatch"

    $flClean = Join-Path $tmpRoot 'flutter-clean'
    [IO.Directory]::CreateDirectory((Join-Path $flClean 'app\lib')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $flClean 'app\pubspec.yaml'), @"
name: clean_app
dependencies:
  flutter:
    sdk: flutter
  material_ui: ^1.0.0
  go_router: ^18.2.0
  flutter_riverpod: ^3.5.0
"@)
    [IO.File]::WriteAllText((Join-Path $flClean 'app\lib\main.dart'), @"
// import 'dart:html'; /*
// Semantics(header: true)
// ignoringSemantics: true, textScaleFactor, withClampedTextScaling, WillPopScope, .valueOrNull
import 'package:flutter_localizations/flutter_localizations.dart' show GlobalWidgetsLocalizations;
import 'package:material_ui/material_ui.dart';
import 'package:web/web.dart';
const docNote = 'WillPopScope textScaleFactor .valueOrNull';
final willPopScope = false;
Widget buildHeading() => Semantics(headingLevel: 2, child: const Text('Title'));
"@)
    $res = Invoke-StackScanChecks $flClean
    $flHits = @($res.checks | Where-Object { ([string]$_.code).StartsWith('flutter-') })
    Assert-Sg ($flHits.Count -eq 0) "Clean migrated Flutter fixture must emit zero flutter-* findings; got: $($flHits | ConvertTo-Json -Compress)"

    # --- 3. Convex 1.52+ guardrails ---
    $cvBad = Join-Path $tmpRoot 'convex-bad'
    [IO.Directory]::CreateDirectory((Join-Path $cvBad 'backend\convex\_generated')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $cvBad 'backend\package.json'), '{"name":"cv-bad","dependencies":{"convex":"^1.50.0"},"devDependencies":{"eslint":"^9.0.0"}}')
    [IO.File]::WriteAllText((Join-Path $cvBad 'backend\eslint.config.mjs'), 'export default [];')
    [IO.File]::WriteAllText((Join-Path $cvBad 'backend\convex\auth.ts'), 'export async function mint(ctx) { return ctx.auth.signJwt({}); }')
    $res = Invoke-StackScanChecks $cvBad
    $verErr = @($res.checks | Where-Object { $_.code -eq 'convex-version-below-1-52' -and $_.severity -eq 'error' })
    $jwtWarn = @($res.checks | Where-Object { $_.code -eq 'convex-deprecated-ctx-auth-signjwt' -and $_.severity -eq 'warn' })
    $eslintInfo = @($res.checks | Where-Object { $_.code -eq 'convex-eslint-determinism-missing' -and $_.severity -eq 'info' })
    Assert-Sg ($verErr.Count -eq 1) "Convex ^1.50.0 must error convex-version-below-1-52"
    Assert-Sg ($jwtWarn.Count -eq 1) "ctx.auth.signJwt must warn convex-deprecated-ctx-auth-signjwt"
    Assert-Sg ($eslintInfo.Count -eq 1) "ESLint without @convex-dev/eslint-plugin must emit info convex-eslint-determinism-missing"

    $cvMid = Join-Path $tmpRoot 'convex-mid'
    [IO.Directory]::CreateDirectory((Join-Path $cvMid 'backend\convex')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $cvMid 'backend\package.json'), '{"name":"cv-mid","dependencies":{"convex":"^1.51.2"}}')
    $res = Invoke-StackScanChecks $cvMid
    $verWarn = @($res.checks | Where-Object { $_.code -eq 'convex-version-below-1-52' -and $_.severity -eq 'warn' })
    $eslintNone = @($res.checks | Where-Object { $_.code -eq 'convex-eslint-determinism-missing' })
    Assert-Sg ($verWarn.Count -eq 1) "Convex ^1.51.2 must warn convex-version-below-1-52"
    Assert-Sg ($eslintNone.Count -eq 0) "Convex surface without ESLint must not emit convex-eslint-determinism-missing"

    $cvClean = Join-Path $tmpRoot 'convex-clean'
    [IO.Directory]::CreateDirectory((Join-Path $cvClean 'backend\convex\_generated')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $cvClean 'backend\package.json'), '{"name":"cv-clean","dependencies":{"convex":"^1.52.0"},"devDependencies":{"eslint":"^9.0.0","@convex-dev/eslint-plugin":"^6.0.1"}}')
    [IO.File]::WriteAllText((Join-Path $cvClean 'backend\eslint.config.mjs'), 'import convexPlugin from "@convex-dev/eslint-plugin"; export default [{ rules: { "@convex-dev/no-time-or-random-in-queries": "error" } }];')
    [IO.File]::WriteAllText((Join-Path $cvClean 'backend\convex\auth.ts'), 'import { signJwt } from "convex/server"; // ctx.auth.signJwt deprecated')
    [IO.File]::WriteAllText((Join-Path $cvClean 'backend\convex\_generated\api.js'), 'export const ignored = ctx.auth.signJwt();')
    $res = Invoke-StackScanChecks $cvClean
    $cvHits = @($res.checks | Where-Object { ([string]$_.code).StartsWith('convex-') })
    Assert-Sg ($cvHits.Count -eq 0) "Clean Convex 1.52 fixture must emit zero convex-* findings; got: $($cvHits | ConvertTo-Json -Compress)"

    Write-Host 'Late-2026 Astro, Flutter, and Convex stack scan guardrails: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
