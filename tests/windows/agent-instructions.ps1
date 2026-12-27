$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$modulePath = Join-Path $root 'cli\windows\ShipGlows.AgentInstructions.psm1'
if (-not (Test-Path -LiteralPath $modulePath -PathType Leaf)) { throw "Missing Windows agent instructions helper: $modulePath" }
$tokens = $null
$errors = $null
[void][Management.Automation.Language.Parser]::ParseFile($modulePath, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw ($errors | ForEach-Object Message | Out-String) }
Import-Module $modulePath -Force -DisableNameChecking

function Assert-Sg([bool]$Condition, [string]$Message) { if (-not $Condition) { throw $Message } }

$sandbox = Join-Path ([IO.Path]::GetTempPath()) ('sg-agent-instructions-' + [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $sandbox | Out-Null
    $targets = @(Get-SgAgentInstructionTargets -UserProfile $sandbox -AgentReady @{ Codex=$true; Claude=$true; OpenCode=$true; Kilo=$true; Gemini=$true })
    Assert-Sg ($targets.Count -eq 5) 'The instruction target plan must contain all five supported agents.'
    $sandboxPrefix = [IO.Path]::GetFullPath($sandbox).TrimEnd('\') + '\'
    Assert-Sg (($targets.Path | ForEach-Object { $_.Substring($sandboxPrefix.Length) }) -join '|' -eq '.codex\AGENTS.md|.claude\CLAUDE.md|.config\opencode\AGENTS.md|.config\kilo\AGENTS.md|.gemini\GEMINI.md') 'Native instruction paths drifted.'

    $codexPath = Join-Path $sandbox '.codex\AGENTS.md'
    New-Item -ItemType Directory -Path (Split-Path -Parent $codexPath) -Force | Out-Null
    $foreignPrefix = "# Règle étrangère`r`nConserver Ω et les fins CRLF.`r`n`r`n"
    [IO.File]::WriteAllText($codexPath, $foreignPrefix, [Text.UTF8Encoding]::new($false))

    $claudePath = Join-Path $sandbox '.claude\CLAUDE.md'
    New-Item -ItemType Directory -Path (Split-Path -Parent $claudePath) -Force | Out-Null
    $oldBlock = "# >>> ShipGlows development environment >>>`nancienne règle`n# <<< ShipGlows development environment <<<`n"
    [IO.File]::WriteAllText($claudePath, "avant`n$oldBlock`naprès`n", [Text.UTF8Encoding]::new($false))

    $kiloPath = Join-Path $sandbox '.config\kilo\AGENTS.md'
    New-Item -ItemType Directory -Path (Split-Path -Parent $kiloPath) -Force | Out-Null
    [IO.File]::WriteAllText($kiloPath, "instruction Kilo Ω`n", [Text.UTF8Encoding]::new($true))
    $geminiPath = Join-Path $sandbox '.gemini\GEMINI.md'

    $changed = @(Install-SgAgentEnvironmentInstructions -UserProfile $sandbox -AgentReady @{ Codex=$true; Claude=$true; OpenCode=$false; Kilo=$true; Gemini=$true })
    Assert-Sg ($changed.Count -eq 4) 'Only detected agents must receive the managed instruction block.'
    Assert-Sg (-not (Test-Path -LiteralPath (Join-Path $sandbox '.config\opencode'))) 'An unavailable agent must not receive files or directories.'
    foreach ($path in @($codexPath, $claudePath, $kiloPath, $geminiPath)) {
        $content = [IO.File]::ReadAllText($path)
        Assert-Sg (([regex]::Matches($content, '(?m)^# >>> ShipGlows development environment >>>\r?$')).Count -eq 1) "Managed block duplication in $path"
        Assert-Sg ($content -match 'Explicit operator rules take precedence') "Operator precedence rule missing in $path"
        Assert-Sg ($content -match '%USERPROFILE%\\\.shipglows\\environment\.md') "Dynamic environment pointer missing in $path"
        Assert-Sg ($content -match 'cli-capabilities\.v1\.json' -and $content -match 'never execute the CLI') "CLI capability read-only boundary missing in $path"
        Assert-Sg ($content -match '\$shipglows context') "ShipGlows context recovery guidance missing in $path"
        Assert-Sg ($content -match '\.shipglows\.flutter\.json' -and $content -match '\.shipglows\.backend\.json' -and $content -match 'registry status is authoritative') "Managed session and config authority missing in $path"
        Assert-Sg ($content -match 'never hand-run servers or `--release`') "Managed dev session boundary missing in $path"
        Assert-Sg ($content -match 'never bypass broken auth' -and $content -match 'infer login from build success') "Auth safety boundary missing in $path"
        Assert-Sg ($content -match 'reveal/download Doppler secrets' -and $content -match 'strictly read-only production checks on a verified target, honor standing operator authorization without asking again' -and $content -match 'Read access never authorizes writes, Git push or deployment' -and $content -notmatch 'production scope requires explicit approval') "Doppler secret/production boundary missing in $path"
        Assert-Sg ($content -match 'Content-only changes \(articles, links, docs, Markdown, copy\): ZERO build, test, lint, type/schema check or astro sync \(even before push\)' -and $content -notmatch 'schemas validate before push') "Content-only zero-check rule missing in $path"
        Assert-Sg ($content -match 'No routine builds, tests, lint, analyze or other checks' -and $content -match 'Run only what is needed for a reported or observed bug, or to prepare an already planned push or build' -and $content -match 'Git push, CI triggers and release/production publications remain operator-gated') "Check-versus-build-versus-push policy missing in $path"
        Assert-Sg ($content -match 'Load the dedicated ShipGlows skill/reference on demand') "On-demand skill loading guidance missing in $path"
    }
    $codexAfter = [IO.File]::ReadAllText($codexPath)
    Assert-Sg ($codexAfter.StartsWith($foreignPrefix, [StringComparison]::Ordinal)) 'Foreign CRLF/Unicode content was not preserved byte-for-byte.'
    $claudeAfter = [IO.File]::ReadAllText($claudePath)
    Assert-Sg ($claudeAfter.StartsWith("avant`n", [StringComparison]::Ordinal) -and $claudeAfter.EndsWith("`naprès`n", [StringComparison]::Ordinal)) 'Foreign content around a replaced block was changed.'
    Assert-Sg ($claudeAfter -notmatch 'ancienne règle') 'The obsolete managed block was not replaced.'
    $kiloBytes = [IO.File]::ReadAllBytes($kiloPath)
    Assert-Sg ($kiloBytes.Length -ge 3 -and $kiloBytes[0] -eq 0xEF -and $kiloBytes[1] -eq 0xBB -and $kiloBytes[2] -eq 0xBF) 'An existing UTF-8 BOM was not preserved.'

    $before = @{}
    foreach ($path in @($codexPath, $claudePath, $kiloPath, $geminiPath)) { $before[$path] = [IO.File]::ReadAllBytes($path) }
    $second = @(Install-SgAgentEnvironmentInstructions -UserProfile $sandbox -AgentReady @{ Codex=$true; Claude=$true; OpenCode=$false; Kilo=$true; Gemini=$true })
    Assert-Sg ($second.Count -eq 0) 'A converged rerun must report no changed files.'
    foreach ($path in $before.Keys) {
        $afterBytes = [IO.File]::ReadAllBytes($path)
        Assert-Sg ([Convert]::ToBase64String($afterBytes) -ceq [Convert]::ToBase64String($before[$path])) "Rerun was not byte-idempotent for $path"
    }

    $brokenPath = Join-Path $sandbox '.config\opencode\AGENTS.md'
    New-Item -ItemType Directory -Path (Split-Path -Parent $brokenPath) -Force | Out-Null
    $broken = "foreign`n# >>> ShipGlows development environment >>>`nunclosed`n"
    [IO.File]::WriteAllText($brokenPath, $broken, [Text.UTF8Encoding]::new($false))
    $failedClosed = $false
    try { [void](Set-SgAgentEnvironmentInstructions -Path $brokenPath) } catch { $failedClosed = $_.Exception.Message -match 'unclosed|malformed' }
    Assert-Sg $failedClosed 'An unclosed managed block must fail closed.'
    Assert-Sg ([IO.File]::ReadAllText($brokenPath) -ceq $broken) 'Fail-closed handling overwrote the foreign file.'
    Assert-Sg (@(Get-ChildItem -LiteralPath $sandbox -Recurse -File -Filter '*.tmp').Count -eq 0) 'Atomic instruction temp files were left behind.'

    $t3Config1 = Join-Path $sandbox '.t3\userdata\providers\antigravity\hash1\config'
    New-Item -ItemType Directory -Path $t3Config1 -Force | Out-Null
    $customRuleDir = Join-Path $sandbox '.gemini\config\rules'
    New-Item -ItemType Directory -Path $customRuleDir -Force | Out-Null
    $customRulePath = Join-Path $customRuleDir '00-diane-gemini-concision.md'
    $customRuleText = "---`ntrigger: always_on`n---`nConcision test`n"
    [IO.File]::WriteAllText($customRulePath, $customRuleText, [Text.UTF8Encoding]::new($false))

    $agChanges = @(Sync-SgAntigravityRules -UserProfile $sandbox -EnsureCanonicalRulesDir)
    Assert-Sg ($agChanges.Count -eq 2) 'Sync-SgAntigravityRules must create both the managed rule file and the T3 Antigravity junction.'
    Assert-Sg ([IO.File]::ReadAllText($customRulePath) -ceq $customRuleText) 'Operator rule file in .gemini/config/rules was modified.'
    $envRulePath = Join-Path $customRuleDir '20-shipglows-environment.md'
    $envRuleContent = [IO.File]::ReadAllText($envRulePath)
    Assert-Sg ($envRuleContent.StartsWith("---`ntrigger: always_on`n---", [StringComparison]::Ordinal)) 'Antigravity environment rule must keep always_on frontmatter.'
    Assert-Sg (([regex]::Matches($envRuleContent, '(?m)^# >>> ShipGlows development environment >>>\r?$')).Count -eq 1) 'Managed block missing in 20-shipglows-environment.md.'
    $rulesJunction = Get-Item -LiteralPath (Join-Path $t3Config1 'rules') -Force
    Assert-Sg ($rulesJunction.LinkType -in @('Junction','SymbolicLink')) 'T3 Antigravity config/rules must be a junction.'
    $agSecond = @(Sync-SgAntigravityRules -UserProfile $sandbox -EnsureCanonicalRulesDir)
    Assert-Sg ($agSecond.Count -eq 0) 'Sync-SgAntigravityRules rerun must be idempotent.'

    $t3Config2 = Join-Path $sandbox '.t3\userdata\providers\antigravity\hash2\config'
    New-Item -ItemType Directory -Path (Join-Path $t3Config2 'rules') -Force | Out-Null
    $agFailedClosed = $false
    try { [void](Sync-SgAntigravityRules -UserProfile $sandbox) } catch { $agFailedClosed = $_.Exception.Message -match 'non-converged' }
    Assert-Sg $agFailedClosed 'Sync-SgAntigravityRules must fail closed on a non-link directory.'
}
finally {
    if (Test-Path -LiteralPath $sandbox) { Remove-Item -LiteralPath $sandbox -Recurse -Force }
}

Write-Host 'Windows agent instructions regression: OK'
