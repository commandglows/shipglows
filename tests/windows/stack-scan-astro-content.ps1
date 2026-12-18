$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for Astro content-tree manifest & graph endpoint checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-astro-content-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Content-tree site missing trailingSlash in manifest and missing src/pages/content-graph.json.*.
    $missing = Join-Path $tmpRoot 'missing'
    $mSite = Join-Path $missing 'site'
    [IO.Directory]::CreateDirectory((Join-Path $mSite 'src\content\articles\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $mSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $mSite 'package.json'), '{"name":"missing-content","dependencies":{"astro":"^7.5.2","@shipglows/astro-content":"link:../../shipglows-astro-engine/packages/content"}}')
    [IO.File]::WriteAllText((Join-Path $mSite 'astro.config.mjs'), 'import { defineConfig } from "astro/config"; import { shipglowsContent } from "@shipglows/astro-content/integration"; import { createWikilinkPlugin } from "@shipglows/astro-content/model"; export default defineConfig({ integrations: [shipglowsContent({}), createWikilinkPlugin] });')
    [IO.File]::WriteAllText((Join-Path $mSite '.shipglows.content.json'), '{"schema":"shipglows-content/v1","locales":["fr"],"defaultLocale":"fr","prefixDefaultLocale":false}')
    [IO.File]::WriteAllText((Join-Path $mSite 'src\content\taxonomy.yaml'), "- id: core`n  labels:`n    fr: { slug: core, title: Core, description: Core hub }`n")
    [IO.File]::WriteAllText((Join-Path $mSite 'src\content\articles\fr\hello.md'), "---`ntitle: Hello`ndescription: Desc`ntopic: core`ntranslationKey: hello`npublishDate: 2026-12-01`n---`nBody`n")

    $res1 = Invoke-StackScanChecks $missing
    Assert-Sg ($res1.astro_sites -eq 1) "Expected 1 Astro site in fixture 1, got $($res1.astro_sites)"
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes1 -contains 'content-trailing-slash-unset') "Fixture 1 missing 'content-trailing-slash-unset'. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'content-graph-endpoint-missing') "Fixture 1 missing 'content-graph-endpoint-missing'. Found: $($codes1 -join ', ')"

    # Fixture 2: Content-tree site declaring trailingSlash and src/pages/content-graph.json.ts.
    $complete = Join-Path $tmpRoot 'complete'
    $cSite = Join-Path $complete 'site'
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\content\articles\fr')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $cSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $cSite 'package.json'), '{"name":"complete-content","dependencies":{"astro":"^7.5.2","@shipglows/astro-content":"link:../../shipglows-astro-engine/packages/content"}}')
    [IO.File]::WriteAllText((Join-Path $cSite 'astro.config.mjs'), 'import { defineConfig } from "astro/config"; import { shipglowsContent } from "@shipglows/astro-content/integration"; import { createWikilinkPlugin } from "@shipglows/astro-content/model"; export default defineConfig({ trailingSlash: "never", integrations: [shipglowsContent({}), createWikilinkPlugin] });')
    [IO.File]::WriteAllText((Join-Path $cSite '.shipglows.content.json'), '{"schema":"shipglows-content/v1","locales":["fr"],"defaultLocale":"fr","prefixDefaultLocale":false,"trailingSlash":"never"}')
    [IO.File]::WriteAllText((Join-Path $cSite 'src\content\taxonomy.yaml'), "- id: core`n  labels:`n    fr: { slug: core, title: Core, description: Core hub }`n")
    [IO.File]::WriteAllText((Join-Path $cSite 'src\content\articles\fr\hello.md'), "---`ntitle: Hello`ndescription: Desc`ntopic: core`ntranslationKey: hello`npublishDate: 2026-12-01`n---`nBody`n")
    [IO.File]::WriteAllText((Join-Path $cSite 'src\pages\content-graph.json.ts'), 'export function GET() { return new Response("{}"); }')

    $res2 = Invoke-StackScanChecks $complete
    Assert-Sg ($res2.astro_sites -eq 1) "Expected 1 Astro site in fixture 2, got $($res2.astro_sites)"
    $codes2 = @($res2.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes2 -notcontains 'content-trailing-slash-unset') "Fixture 2 unexpectedly emitted 'content-trailing-slash-unset'"
    Assert-Sg ($codes2 -notcontains 'content-graph-endpoint-missing') "Fixture 2 unexpectedly emitted 'content-graph-endpoint-missing'"

    Write-Host 'Astro content-tree stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
