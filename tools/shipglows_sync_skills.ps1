[CmdletBinding(DefaultParameterSetName = 'All')]
param(
    [ValidateSet('check', 'repair')]
    [string]$Mode = 'check',

    [Parameter(ParameterSetName = 'All')]
    [switch]$All,

    [Parameter(Mandatory, ParameterSetName = 'Skill')]
    [ValidatePattern('^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$')]
    [string]$Skill,

    [ValidateSet('claude', 'codex', 'gemini', 'all')]
    [string]$Runtime = 'all',

    [ValidateSet('public', 'expert')]
    [string]$Catalog = 'public',

    [ValidateSet('linked', 'plugin')]
    [string]$CodexEntrypoint = 'linked',

    [string]$TargetHome = $env:USERPROFILE,

    [string]$ShipGlowsRoot = (Split-Path -Parent $PSScriptRoot),

    [switch]$BackupExisting
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:Checked = 0
$script:Ok = 0
$script:Repaired = 0
$script:Blocked = 0
$script:Skipped = 0

function Resolve-SgPath([string]$Path) {
    return (Resolve-Path -LiteralPath $Path).Path.TrimEnd('\')
}

function Get-SgRuntimeDirectory([string]$Name) {
    switch ($Name) {
        'claude' { return Join-Path $TargetHome '.claude\skills' }
        'codex' { return Join-Path $TargetHome '.agents\skills' }
        'gemini' { return Join-Path $TargetHome '.gemini\config\skills' }
        default { throw "Unsupported runtime: $Name" }
    }
}

function Get-SgSourceDirectory([string]$Name) {
    $source = Join-Path (Join-Path $ShipGlowsRoot 'skills') $Name
    if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) {
        throw "Missing source SKILL.md: $source\SKILL.md"
    }
    $resolvedSource = Resolve-SgPath $source
    $resolvedSkills = Resolve-SgPath (Join-Path $ShipGlowsRoot 'skills')
    if (-not $resolvedSource.StartsWith("$resolvedSkills\", [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Source resolves outside skills root: $source"
    }
    return $source
}

function Get-SgPublicPairs {
    $registryPath = Join-Path $ShipGlowsRoot 'skills\references\skill-invocation-registry.json'
    if (-not (Test-Path -LiteralPath $registryPath -PathType Leaf)) {
        throw "Missing public skill registry: $registryPath"
    }
    $registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
    $pairs = foreach ($domain in $registry.public_catalog.domains) {
        foreach ($entry in $domain.skills) {
            $publicSkill = $entry.PSObject.Properties['public_skill']
            $source = if ($publicSkill -and $publicSkill.Value) { [string]$publicSkill.Value } else { [string]$entry.id }
            [pscustomobject]@{ Name = [string]$entry.id; Source = $source }
        }
    }
    $router = $registry.public_catalog.router
    $publicRouter = $router.PSObject.Properties['public_skill']
    $routerSource = if ($publicRouter -and $publicRouter.Value) { [string]$publicRouter.Value } else { [string]$router.id }
    @($pairs) + [pscustomobject]@{ Name = [string]$router.id; Source = $routerSource }
}

function Get-SgExpertPairs {
    $publicSources = @{}
    foreach ($pair in Get-SgPublicPairs) { $publicSources[$pair.Source] = $true }
    Get-ChildItem -LiteralPath (Join-Path $ShipGlowsRoot 'skills') -Directory | ForEach-Object {
        if ((Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf) -and
            -not $publicSources.ContainsKey($_.Name) -and
            $_.Name -match '^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$' -and
            $_.Name -notmatch '--') {
            [pscustomobject]@{ Name = $_.Name; Source = $_.Name }
        }
    }
}

function Get-SgRawLinkTarget([System.IO.FileSystemInfo]$Item) {
    if (-not $Item.LinkType) { return $null }
    $rawTarget = @($Item.Target)[0]
    if (-not $rawTarget) { return $null }
    if (-not [System.IO.Path]::IsPathRooted($rawTarget)) {
        $baseDir = if ($Item.PSIsContainer) { $Item.Parent.FullName } else { $Item.Directory.FullName }
        $rawTarget = Join-Path $baseDir $rawTarget
    }
    return [IO.Path]::GetFullPath($rawTarget).TrimEnd('\')
}

function Get-SgLinkTarget([System.IO.FileSystemInfo]$Item) {
    $rawTarget = Get-SgRawLinkTarget $Item
    if (-not $rawTarget) { return $null }
    if (-not (Test-Path -LiteralPath $rawTarget)) { return $null }
    return Resolve-SgPath $rawTarget
}

function Test-SgBrokenLocalShipGlowsWorktreeLink([System.IO.FileSystemInfo]$Item) {
    $rawTarget = Get-SgRawLinkTarget $Item
    if (-not $rawTarget -or (Test-Path -LiteralPath $rawTarget)) { return $false }

    # A broken junction is otherwise indistinguishable from a user's deleted
    # personal target.  Only reclaim the shape ShipGlows itself creates for an
    # old developer worktree beside the selected checkout.
    $workspaceRoot = Split-Path -Parent ([IO.Path]::GetFullPath($ShipGlowsRoot).TrimEnd('\'))
    $worktreesRoot = ([IO.Path]::GetFullPath((Join-Path $workspaceRoot 'worktrees')).TrimEnd('\')) + '\'
    if (-not $rawTarget.StartsWith($worktreesRoot, [StringComparison]::OrdinalIgnoreCase)) { return $false }
    $relativeTarget = $rawTarget.Substring($worktreesRoot.Length)
    return $relativeTarget -match '^[^\\]+\\skills(?:\\|$)'
}

function New-SgDirectoryLink([string]$TargetPath, [string]$SourcePath) {
    $parent = Split-Path -Parent $TargetPath
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    New-Item -ItemType Junction -Path $TargetPath -Target $SourcePath | Out-Null
}

function Test-SgCodexPluginEnabled {
    $configPath = Join-Path $TargetHome '.codex\config.toml'
    if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) { return $false }

    $inShipGlowsPlugin = $false
    foreach ($line in Get-Content -LiteralPath $configPath) {
        if ($line -match '^\s*\[(?<section>.+)\]\s*$') {
            $section = $Matches.section.Trim()
            $inShipGlowsPlugin = $section -match '^plugins\.(["'']?)shipglows@[^"'']+\1$'
            continue
        }
        if ($inShipGlowsPlugin -and $line -match '^\s*enabled\s*=\s*true\s*(?:#.*)?$') {
            return $true
        }
    }
    return $false
}

function Reconcile-SgCodexRouterChannel {
    $targetPath = Join-Path (Get-SgRuntimeDirectory 'codex') 'shipglows'
    if ($CodexEntrypoint -eq 'linked') {
        if (Test-SgCodexPluginEnabled) {
            throw 'Codex ShipGlows entrypoint conflict: the plugin is enabled while -CodexEntrypoint linked was selected. Remove the plugin or select the plugin entrypoint.'
        }
        return
    }

    if (-not (Test-SgCodexPluginEnabled)) {
        throw "Codex ShipGlows plugin entrypoint was selected, but no enabled ShipGlows plugin is recorded in $TargetHome\.codex\config.toml."
    }

    $item = Get-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue
    if (-not $item) {
        $script:Skipped++
        Write-Output 'skipped runtime=codex skill=shipglows reason=plugin-entrypoint-selected'
        return
    }
    $resolvedTarget = Get-SgLinkTarget $item
    $resolvedSkills = Resolve-SgPath (Join-Path $ShipGlowsRoot 'skills')
    if (-not $resolvedTarget -or -not $resolvedTarget.StartsWith("$resolvedSkills\", [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Codex router path is not a ShipGlows-managed junction: $targetPath"
    }
    if ($Mode -eq 'check') {
        $script:Blocked++
        Write-Output "conflict runtime=codex skill=shipglows target=$targetPath reason=plugin-entrypoint-selected"
        return
    }
    [System.IO.Directory]::Delete($item.FullName, $false)
    $script:Repaired++
    $script:Skipped++
    Write-Output "repaired runtime=codex skill=shipglows target=$targetPath reason=plugin-entrypoint-selected"
}

function Sync-SgSkill([string]$RuntimeName, [string]$Name, [string]$SourceName) {
    $sourcePath = Get-SgSourceDirectory $SourceName
    $resolvedSource = Resolve-SgPath $sourcePath
    $targetPath = Join-Path (Get-SgRuntimeDirectory $RuntimeName) $Name
    $script:Checked++

    $item = Get-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue
    if ($item) {
        $resolvedTarget = Get-SgLinkTarget $item
        if ($resolvedTarget -and $resolvedTarget.Equals($resolvedSource, [System.StringComparison]::OrdinalIgnoreCase) -and
            (Test-Path -LiteralPath (Join-Path $targetPath 'SKILL.md') -PathType Leaf)) {
            $script:Ok++
            Write-Output "ok runtime=$RuntimeName skill=$Name target=$targetPath"
            return
        }

        if ($Mode -eq 'check') {
            $script:Blocked++
            $reason = if ($item.LinkType) { 'stale-or-broken-link' } else { 'non-link-existing' }
            Write-Output "drift runtime=$RuntimeName skill=$Name target=$targetPath reason=$reason"
            return
        }

        if (-not $item.LinkType) {
            if (-not $BackupExisting) {
                $script:Blocked++
                Write-Output "blocked runtime=$RuntimeName skill=$Name target=$targetPath reason=non-link-existing next=remove-or-rerun-with--BackupExisting"
                return
            }
            $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
            $backupPath = Join-Path $item.Parent.FullName ".$($item.Name).backup-$stamp-$PID"
            Move-Item -LiteralPath $targetPath -Destination $backupPath
            New-SgDirectoryLink $targetPath $sourcePath
            $script:Repaired++
            Write-Output "repaired runtime=$RuntimeName skill=$Name target=$targetPath reason=backed-up-existing backup=$backupPath"
            return
        }

        if (-not $item.PSIsContainer) {
            throw "Refusing to replace a non-directory runtime link: $targetPath"
        }
        # Windows PowerShell 5.1 can throw a NullReferenceException when
        # Remove-Item targets a directory junction. Directory.Delete removes
        # the junction itself without traversing or deleting its source.
        [System.IO.Directory]::Delete($item.FullName, $false)
        New-SgDirectoryLink $targetPath $sourcePath
        $script:Repaired++
        Write-Output "repaired runtime=$RuntimeName skill=$Name target=$targetPath reason=stale-or-broken-link"
        return
    }

    if ($Mode -eq 'check') {
        $script:Blocked++
        Write-Output "missing runtime=$RuntimeName skill=$Name target=$targetPath"
        return
    }

    New-SgDirectoryLink $targetPath $sourcePath
    $script:Repaired++
    Write-Output "repaired runtime=$RuntimeName skill=$Name target=$targetPath reason=missing"
}

function Get-SgGeminiManifestPathValue([string]$SkillsSourcePath) {
    # Antigravity on Windows requires a real absolute path in skills.json (rejects ~/... as non-absolute).
    return (Resolve-SgPath $SkillsSourcePath)
}

function Test-SgManagedGeminiManifestEntry($Entry, [string]$DesiredPathValue) {
    if (-not $Entry -or -not $Entry.PSObject.Properties['path']) { return $false }
    $entryPath = [string]$Entry.path
    if (-not $entryPath) { return $false }
    if ($entryPath.Equals($DesiredPathValue, [System.StringComparison]::OrdinalIgnoreCase)) { return $true }
    $expanded = if ($entryPath -eq '~') {
        $TargetHome
    } elseif ($entryPath.StartsWith('~/') -or $entryPath.StartsWith('~\')) {
        Join-Path $TargetHome ($entryPath.Substring(2).Replace('/', '\'))
    } else {
        $entryPath.Replace('/', '\')
    }
    if ($expanded -match '(?:^|\\)(?:\.shipglows\\runtime|shipglows)\\skills$') { return $true }
    return (Test-Path -LiteralPath (Join-Path $expanded '000-shipglows\SKILL.md') -PathType Leaf)
}

function Sync-SgGeminiSkillsManifest([object[]]$Pairs) {
    if ($PSCmdlet.ParameterSetName -ne 'All') { return }
    $configDir = Split-Path -Parent (Get-SgRuntimeDirectory 'gemini')
    $manifestPath = Join-Path $configDir 'skills.json'
    $desiredPathValue = Get-SgGeminiManifestPathValue (Join-Path $ShipGlowsRoot 'skills')
    $desiredSources = @($Pairs | ForEach-Object { [string]$_.Source } | Select-Object -Unique)

    $existingConfig = $null
    $otherEntries = [System.Collections.Generic.List[object]]::new()
    $currentMatches = $false

    if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
        try {
            $existingConfig = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        } catch {
            $existingConfig = $null
        }
    }

    if ($existingConfig -and $existingConfig.PSObject.Properties['entries'] -and $existingConfig.entries) {
        $matchedEntries = 0
        foreach ($entry in @($existingConfig.entries)) {
            if (Test-SgManagedGeminiManifestEntry $entry $desiredPathValue) {
                $matchedEntries++
                $entryInclude = if ($entry.PSObject.Properties['include_only'] -and $entry.include_only) {
                    @($entry.include_only | ForEach-Object { [string]$_ })
                } else {
                    @()
                }
                if ($matchedEntries -eq 1 -and
                    ([string]$entry.path).Equals($desiredPathValue, [System.StringComparison]::OrdinalIgnoreCase) -and
                    ($entryInclude.Count -eq $desiredSources.Count) -and
                    (@(Compare-Object -ReferenceObject $desiredSources -DifferenceObject $entryInclude -CaseSensitive:$false).Count -eq 0)) {
                    $currentMatches = $true
                }
            } else {
                $otherEntries.Add($entry)
            }
        }
        if ($matchedEntries -gt 1) { $currentMatches = $false }
    }

    $script:Checked++
    if ($currentMatches) {
        $script:Ok++
        Write-Output "ok runtime=gemini skill=skills.json target=$manifestPath"
        return
    }

    if ($Mode -eq 'check') {
        $script:Blocked++
        $reason = if (Test-Path -LiteralPath $manifestPath -PathType Leaf) { 'stale-manifest' } else { 'missing-manifest' }
        Write-Output "drift runtime=gemini skill=skills.json target=$manifestPath reason=$reason"
        return
    }

    foreach ($candidate in @($configDir, $manifestPath)) {
        if (Test-Path -LiteralPath $candidate) {
            $item = Get-Item -LiteralPath $candidate -Force -ErrorAction SilentlyContinue
            if ($item -and (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
                throw "Refusing to update Gemini skills manifest through a symlink or junction: $candidate"
            }
        }
    }
    New-Item -ItemType Directory -Path $configDir -Force | Out-Null
    $newEntry = [ordered]@{
        path         = $desiredPathValue
        include_only = @($desiredSources)
    }
    $allEntries = [System.Collections.Generic.List[object]]::new()
    foreach ($other in $otherEntries) { $allEntries.Add($other) }
    $allEntries.Add($newEntry)

    $outputObj = [ordered]@{}
    if ($existingConfig -and $existingConfig.PSObject.Properties['inherits'] -and $existingConfig.inherits) {
        $outputObj['inherits'] = @($existingConfig.inherits)
    }
    $outputObj['entries'] = @($allEntries)

    $json = ($outputObj | ConvertTo-Json -Depth 10) + "`n"
    $tempManifest = "$manifestPath.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($tempManifest, $json, [Text.UTF8Encoding]::new($false))
        if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
            [IO.File]::Replace($tempManifest, $manifestPath, [NullString]::Value)
        } else {
            Move-Item -LiteralPath $tempManifest -Destination $manifestPath
        }
    } finally {
        if (Test-Path -LiteralPath $tempManifest) { Remove-Item -LiteralPath $tempManifest -Force }
    }
    $script:Repaired++
    Write-Output "repaired runtime=gemini skill=skills.json target=$manifestPath reason=updated-manifest"
}

function Reconcile-SgCatalogLinks([string]$RuntimeName, [System.Collections.Generic.HashSet[string]]$DesiredNames) {
    if ($PSCmdlet.ParameterSetName -ne 'All') { return }
    $runtimeDirectory = Get-SgRuntimeDirectory $RuntimeName
    if (-not (Test-Path -LiteralPath $runtimeDirectory -PathType Container)) { return }
    $resolvedSkills = Resolve-SgPath (Join-Path $ShipGlowsRoot 'skills')

    foreach ($item in @(Get-ChildItem -LiteralPath $runtimeDirectory -Force)) {
        if (-not $item.LinkType -or $DesiredNames.Contains($item.Name)) { continue }
        $resolvedTarget = Get-SgLinkTarget $item
        $brokenLocalWorktreeLink = Test-SgBrokenLocalShipGlowsWorktreeLink $item
        if (-not $brokenLocalWorktreeLink -and (-not $resolvedTarget -or -not $resolvedTarget.StartsWith("$resolvedSkills\", [System.StringComparison]::OrdinalIgnoreCase))) { continue }

        if ($Mode -eq 'check') {
            $script:Blocked++
            $reason = if ($brokenLocalWorktreeLink) { 'stale-linked-worktree' } else { "excluded-by-$Catalog-catalog" }
            Write-Output "conflict runtime=$RuntimeName skill=$($item.Name) target=$($item.FullName) reason=$reason"
            continue
        }
        if (-not $item.PSIsContainer) {
            throw "Refusing to remove a non-directory runtime link: $($item.FullName)"
        }
        [System.IO.Directory]::Delete($item.FullName, $false)
        $script:Repaired++
        $reason = if ($brokenLocalWorktreeLink) { 'removed-stale-linked-worktree' } else { 'removed-by-' + $Catalog + '-catalog' }
        Write-Output "repaired runtime=$RuntimeName skill=$($item.Name) target=$($item.FullName) reason=$reason"
    }
}

if (-not $TargetHome) { throw 'USERPROFILE is unavailable; use -TargetHome.' }
if (-not (Test-Path -LiteralPath (Join-Path $ShipGlowsRoot 'skills') -PathType Container)) {
    throw "Missing skills directory: $ShipGlowsRoot\skills"
}

$pairs = if ($PSCmdlet.ParameterSetName -eq 'Skill') {
    @([pscustomobject]@{ Name = $Skill; Source = $Skill })
} elseif ($Catalog -eq 'public') {
    @(Get-SgPublicPairs)
} else {
    @(Get-SgExpertPairs)
}

$runtimes = if ($Runtime -eq 'all') { @('claude', 'codex', 'gemini') } else { @($Runtime) }
$codexSelected = $runtimes -contains 'codex'
if ($codexSelected) { Reconcile-SgCodexRouterChannel }
$desiredNames = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($pair in $pairs) { [void]$desiredNames.Add([string]$pair.Name) }
foreach ($pair in $pairs) {
    foreach ($runtimeName in $runtimes) {
        if ($runtimeName -eq 'codex' -and $pair.Name -eq 'shipglows' -and $CodexEntrypoint -eq 'plugin') { continue }
        Sync-SgSkill $runtimeName $pair.Name $pair.Source
    }
}
foreach ($runtimeName in $runtimes) {
    Reconcile-SgCatalogLinks $runtimeName $desiredNames
}
if ($runtimes -contains 'gemini') {
    Sync-SgGeminiSkillsManifest $pairs
}

Write-Output "summary mode=$Mode runtime=$Runtime catalog=$Catalog codex_entrypoint=$CodexEntrypoint checked=$script:Checked ok=$script:Ok repaired=$script:Repaired skipped=$script:Skipped blocked=$script:Blocked"
if ($Mode -eq 'repair') {
    Write-Output 'note: already-running Claude, Codex, Gemini, or Antigravity sessions may need a reload or new session before repaired skills appear.'
}
if ($script:Blocked -gt 0) { exit 1 }
