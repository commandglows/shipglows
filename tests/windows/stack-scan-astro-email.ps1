$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression test for Astro newsletter & central email checks in `shipglows stack scan -Checks`.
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

$tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-astro-email-scan-' + [guid]::NewGuid().ToString('N'))
try {
    # Fixture 1: Bad site (custom central form, third-party embed, NewsletterSignup without Turnstile, blocking CSP, archive missing site origin).
    $bad = Join-Path $tmpRoot 'bad'
    $bSite = Join-Path $bad 'site'
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\components')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $bSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $bSite 'package.json'), '{"name":"bad-email","dependencies":{"astro":"^7.5.2","@shipglows/astro-email":"link:../../shipglows-astro-engine/packages/email"}}')
    [IO.File]::WriteAllText((Join-Path $bSite 'astro.config.mjs'), 'export default { output: "static" };')
    [IO.File]::WriteAllText((Join-Path $bSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=3600"},{"key":"Content-Security-Policy","value":"default-src ''none''; script-src ''self''; connect-src https://www.commandglows.com; form-action ''self''"}]}]}')
    [IO.File]::WriteAllText((Join-Path $bSite 'src\components\BadForm.astro'), '<form method="post" action="https://www.commandglows.com/api/v1/email/public/subscriptions"></form>')
    [IO.File]::WriteAllText((Join-Path $bSite 'src\components\Mc.astro'), '<form action="https://example.us1.list-manage.com/subscribe/post"></form>')
    [IO.File]::WriteAllText((Join-Path $bSite 'src\components\SharedNoTs.astro'), "---`nimport NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';`n---`n<NewsletterSignup businessId='demo' audienceId='newsletter' source='s' />")
    [IO.File]::WriteAllText((Join-Path $bSite 'src\pages\newsletter.astro'), "---`nimport NewsletterArchive from '@shipglows/astro-email/NewsletterArchive.astro';`n---`n<NewsletterArchive businessId='demo' locale='fr' />")

    $res1 = Invoke-StackScanChecks $bad
    $codes1 = @($res1.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes1 -contains 'email-custom-central-form') "Fixture 1 missing email-custom-central-form. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'email-third-party-form') "Fixture 1 missing email-third-party-form. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'email-turnstile-missing') "Fixture 1 missing email-turnstile-missing. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'email-csp-blocked') "Fixture 1 missing email-csp-blocked. Found: $($codes1 -join ', ')"
    Assert-Sg ($codes1 -contains 'email-archive-missing-origin') "Fixture 1 missing email-archive-missing-origin. Found: $($codes1 -join ', ')"

    # Fixture 2: Good site (shared signup + Turnstile + archive + site + compatible CSP).
    $good = Join-Path $tmpRoot 'good'
    $gSite = Join-Path $good 'site'
    [IO.Directory]::CreateDirectory((Join-Path $gSite 'src\components')) | Out-Null
    [IO.Directory]::CreateDirectory((Join-Path $gSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $gSite 'package.json'), '{"name":"good-email","dependencies":{"astro":"^7.5.2","@shipglows/astro-email":"link:../../shipglows-astro-engine/packages/email"}}')
    [IO.File]::WriteAllText((Join-Path $gSite 'astro.config.mjs'), 'import { defineShipGlowsSite } from "@shipglows/astro-perf"; export default defineShipGlowsSite({ site: "https://example.com" });')
    [IO.File]::WriteAllText((Join-Path $gSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=3600"},{"key":"Content-Security-Policy","value":"default-src ''self''; script-src ''self'' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src ''self'' https://www.commandglows.com; form-action ''self'' https://www.commandglows.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $gSite 'src\components\Newsletter.astro'), "---`nimport NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';`n---`n<NewsletterSignup businessId='demo' audienceId='newsletter' source='s' turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />")
    [IO.File]::WriteAllText((Join-Path $gSite 'src\pages\newsletter.astro'), "---`nimport NewsletterArchive from '@shipglows/astro-email/NewsletterArchive.astro';`n---`n<NewsletterArchive businessId='demo' locale='fr' />")

    $res2 = Invoke-StackScanChecks $good
    $codes2 = @($res2.checks | ForEach-Object { [string]$_.code })
    foreach ($forbidden in @('email-custom-central-form', 'email-third-party-form', 'email-turnstile-missing', 'email-csp-blocked', 'email-archive-missing-origin')) {
        Assert-Sg ($codes2 -notcontains $forbidden) "Fixture 2 unexpectedly emitted '$forbidden'"
    }

    # Fixture 3: No-newsletter site -> zero email checks emitted.
    $none = Join-Path $tmpRoot 'none'
    $nSite = Join-Path $none 'site'
    [IO.Directory]::CreateDirectory((Join-Path $nSite 'src\pages')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $nSite 'package.json'), '{"name":"no-email","dependencies":{"astro":"^7.5.2"}}')
    [IO.File]::WriteAllText((Join-Path $nSite 'astro.config.mjs'), 'export default { site: "https://example.com" };')
    [IO.File]::WriteAllText((Join-Path $nSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''none''"}]}]}')
    [IO.File]::WriteAllText((Join-Path $nSite 'src\pages\index.astro'), '<main><h1>Hello</h1></main>')

    $res3 = Invoke-StackScanChecks $none
    $emailCodes3 = @($res3.checks | ForEach-Object { [string]$_.code } | Where-Object { $_ -like 'email-*' })
    Assert-Sg ($emailCodes3.Count -eq 0) "Fixture 3 unexpectedly emitted email checks: $($emailCodes3 -join ', ')"

    # Fixture 4: Apex commandglows.com without www. must be rejected; mention in comment must NOT allow 'self'.
    $apex = Join-Path $tmpRoot 'apex'
    $aSite = Join-Path $apex 'site'
    [IO.Directory]::CreateDirectory((Join-Path $aSite 'src\components')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $aSite 'package.json'), '{"name":"apex-email","dependencies":{"astro":"^7.5.2","@shipglows/astro-email":"link:../../shipglows-astro-engine/packages/email"}}')
    [IO.File]::WriteAllText((Join-Path $aSite 'astro.config.mjs'), "// talks to https://www.commandglows.com`nexport default { site: `"https://other.example`" };")
    [IO.File]::WriteAllText((Join-Path $aSite 'vercel.json'), '{"headers":[{"source":"/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''self''; script-src ''self'' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src ''self'' https://commandglows.com; form-action ''self'' https://commandglows.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $aSite 'src\components\Newsletter.astro'), "---`nimport NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';`n---`n<NewsletterSignup businessId='demo' audienceId='newsletter' source='s' turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />")
    $res4 = Invoke-StackScanChecks $apex
    $codes4 = @($res4.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes4 -contains 'email-csp-blocked') "Fixture 4 should reject apex commandglows.com and comment-based self"

    # Fixture 5: Restrictive CSP scoped only to /api/(.*) must be ignored on public HTML checks.
    $apiCsp = Join-Path $tmpRoot 'api-csp'
    $pSite = Join-Path $apiCsp 'site'
    [IO.Directory]::CreateDirectory((Join-Path $pSite 'src\components')) | Out-Null
    [IO.File]::WriteAllText((Join-Path $pSite 'package.json'), '{"name":"api-csp-email","dependencies":{"astro":"^7.5.2","@shipglows/astro-email":"link:../../shipglows-astro-engine/packages/email"}}')
    [IO.File]::WriteAllText((Join-Path $pSite 'astro.config.mjs'), 'export default { site: "https://example.com" };')
    [IO.File]::WriteAllText((Join-Path $pSite 'vercel.json'), '{"headers":[{"source":"/api/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''none''"}]},{"source":"/(.*)","headers":[{"key":"Content-Security-Policy","value":"default-src ''self''; script-src ''self'' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src ''self'' https://www.commandglows.com; form-action ''self'' https://www.commandglows.com"}]}]}')
    [IO.File]::WriteAllText((Join-Path $pSite 'src\components\Newsletter.astro'), "---`nimport NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';`n---`n<NewsletterSignup businessId='demo' audienceId='newsletter' source='s' turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />")
    $res5 = Invoke-StackScanChecks $apiCsp
    $codes5 = @($res5.checks | ForEach-Object { [string]$_.code })
    Assert-Sg ($codes5 -notcontains 'email-csp-blocked') "Fixture 5 should ignore /api/(.*) CSP rule"

    Write-Host 'Astro email stack scan checks: OK'
} finally {
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
