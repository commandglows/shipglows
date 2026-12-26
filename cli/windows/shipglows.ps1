[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CommandArguments
)

$ErrorActionPreference = 'Stop'
$maximumTitleCharacters = 120

function Stop-SgCommand([string]$Message) {
    [Console]::Error.WriteLine("shipglows: $Message")
    exit 2
}

function Invoke-SgManagedDevServer([string[]]$Arguments) {
    # PowerShell resolves shipglows.ps1 before shipglows.cmd on PATH.
    # Use the same secure bootstrap when that script runs in a foreign host.
    $expectedHost = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows\toolchains\powershell\7.6.5\win-x64\pwsh.exe'))
    $currentHost = [IO.Path]::GetFullPath((Get-Process -Id $PID).Path)
    if ($currentHost -ine $expectedHost -or $env:SHIPGLOWS_MANAGED_PWSH -ine $expectedHost) {
        $bootstrap = Join-Path $PSScriptRoot 'ShipGlows.PowerShellBootstrap.ps1'
        if (-not (Test-Path -LiteralPath $bootstrap -PathType Leaf)) {
            Stop-SgCommand 'The managed PowerShell bootstrap is missing; rerun the official ShipGlows installer.'
        }
        & $bootstrap @Arguments
    } else {
        & (Join-Path $PSScriptRoot 'shipglows-devserver.ps1') @Arguments
    }
    exit $LASTEXITCODE
}

function Invoke-SgLinkedSkills([ValidateSet('check','repair')][string]$Mode) {
    # Skills follow the selected developer source; never invoke the runtime updater.
    $statePath = Join-Path $env:USERPROFILE '.shipglows\development-channel.json'
    if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) {
        Stop-SgCommand 'No linked developer channel. Manage the public plugin through its plugin manager; runtime update was not started.'
    }
    try { $state = [IO.File]::ReadAllText($statePath) | ConvertFrom-Json }
    catch { Stop-SgCommand 'Invalid developer-channel state; no skills were changed.' }
    if ($state.schemaVersion -ne 1 -or $state.channel -cne 'linked' -or
        [string]::IsNullOrWhiteSpace([string]$state.root) -or
        [string]$state.root -notmatch '^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\[^\\]+)') {
        Stop-SgCommand 'An explicit linked developer root is required; no channel was changed.'
    }
    $root = [IO.Path]::GetFullPath([string]$state.root)
    $helper = Join-Path $root 'tools\shipglows_sync_skills.ps1'
    $catalog = 'public'
    if ($state.PSObject.Properties['catalog']) { $catalog = [string]$state.catalog }
    if ($catalog -cnotin @('public','expert')) { Stop-SgCommand 'Invalid linked skills catalog; no skills were changed.' }
    if (-not (Test-Path -LiteralPath (Join-Path $root 'skills\000-shipglows\SKILL.md') -PathType Leaf) -or
        -not (Test-Path -LiteralPath $helper -PathType Leaf)) {
        Stop-SgCommand 'The linked checkout is incomplete; no runtime fallback or update was attempted.'
    }
    Write-Output "ShipGlows skills: channel=linked source=$root catalog=$catalog"
    $shellPath = (Get-Process -Id $PID).Path
    & $shellPath -NoLogo -NoProfile -File $helper -Mode $Mode -All -Runtime all -Catalog $catalog -CodexEntrypoint linked -TargetHome $env:USERPROFILE -ShipGlowsRoot $root
    $result = $LASTEXITCODE
    if ($result -eq 0) {
        Write-Output 'Skills use the live checkout, including uncommitted edits. Existing agent context is not reloaded; start a new session or explicitly reread the changed skill.'
    }
    exit $result
}

function Invoke-SgCheck {
    # Runs the lint and test commands declared by every manifest in the current directory.
    # Placeholder scripts (echo, exit 0, true, :) count as not configured, never as passing.
    # Bun is refused, as in the required gate: its setup is not inferred.
    $projectRoot = (Get-Location).ProviderPath
    $steps = [System.Collections.Generic.List[object]]::new()
    $placeholder = '^\s*(echo\b|exit\s+0\s*$|true\s*$|:\s*$)'
    $manifest = Join-Path $projectRoot 'package.json'
    $pubspec = Join-Path $projectRoot 'pubspec.yaml'
    $hasManifest = $false
    if (Test-Path -LiteralPath $manifest -PathType Leaf) {
        $hasManifest = $true
        try { $scripts = (Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).scripts }
        catch { Stop-SgCommand 'package.json is not valid JSON; nothing was run.' }
        if ((Test-Path -LiteralPath (Join-Path $projectRoot 'bun.lock') -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $projectRoot 'bun.lockb') -PathType Leaf)) {
            Stop-SgCommand 'Bun setup is not inferred; run its lint and test by hand, as the required gate does.'
        }
        $runner = 'npm'
        if (Test-Path -LiteralPath (Join-Path $projectRoot 'pnpm-lock.yaml') -PathType Leaf) { $runner = 'pnpm' }
        elseif (Test-Path -LiteralPath (Join-Path $projectRoot 'yarn.lock') -PathType Leaf) { $runner = 'yarn' }
        foreach ($name in 'lint', 'test') {
            $body = if ($scripts -and $scripts.PSObject.Properties[$name]) { [string]$scripts.$name } else { '' }
            if (-not $body.Trim() -or $body -match $placeholder) {
                $steps.Add([pscustomobject]@{ Name = "node:$name"; Executable = $null; Arguments = @() })
            } else {
                $steps.Add([pscustomobject]@{ Name = "node:$name"; Executable = $runner; Arguments = @('run', $name) })
            }
        }
    }
    if (Test-Path -LiteralPath $pubspec -PathType Leaf) {
        $hasManifest = $true
        $steps.Add([pscustomobject]@{ Name = 'flutter:lint'; Executable = 'flutter'; Arguments = @('analyze') })
        if (Test-Path -LiteralPath (Join-Path $projectRoot 'test') -PathType Container) {
            $steps.Add([pscustomobject]@{ Name = 'flutter:test'; Executable = 'flutter'; Arguments = @('test') })
        } else {
            $steps.Add([pscustomobject]@{ Name = 'flutter:test'; Executable = $null; Arguments = @() })
        }
    }
    if (-not $hasManifest) {
        Stop-SgCommand 'no package.json or pubspec.yaml in this directory; nothing to check.'
    }

    Write-Output "ShipGlows check: $projectRoot"
    $problem = $false
    $stopped = $false
    foreach ($step in $steps) {
        if ($null -eq $step.Executable) {
            Write-Output "$($step.Name): NOT CONFIGURED (no real script declared)"
            $problem = $true
            continue
        }
        if ($stopped) {
            Write-Output "$($step.Name): SKIPPED (earlier failure)"
            continue
        }
        Write-Output "== $($step.Name): $($step.Executable) $($step.Arguments -join ' ')"
        if (-not (Get-Command -Name $step.Executable -CommandType Application, ExternalScript -ErrorAction SilentlyContinue)) {
            Write-Output "$($step.Name): FAIL (command not found: $($step.Executable))"
            $problem = $true
            $stopped = $true
            continue
        }
        & $step.Executable @($step.Arguments)
        if ($LASTEXITCODE -ne 0) {
            Write-Output "$($step.Name): FAIL (exit $LASTEXITCODE)"
            $problem = $true
            $stopped = $true
            continue
        }
        Write-Output "$($step.Name): OK"
    }
    if ($problem) {
        Write-Output 'shipglows check: NOT PASSED. Paste this summary in the PR.'
        exit 1
    }
    Write-Output 'shipglows check: PASSED. Paste this summary in the PR.'
    exit 0
}

function Read-SgStackFileText([string]$Path) {
    # Bounded read for manifests: a missing, unreadable, directory or over-1-MiB file yields '' and is ignored.
    try {
        $file = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
        if (-not $file.PSIsContainer -and $file.Length -le 1048576) { return [IO.File]::ReadAllText($file.FullName) }
    } catch { }
    return ''
}

function Test-SgStackPath([string]$Root, [string]$Relative, [string]$PathType) {
    return (Test-Path -LiteralPath (Join-Path $Root $Relative) -PathType $PathType)
}

function Get-SgStackSurfaceRoots([string]$Root) {
    # The project tree model (skills/references/project-tree-model.md): the repository root, every
    # first-level folder and every packages\* folder. Hidden, generated and vendored folders are skipped.
    $skipped = @('node_modules', 'build', 'dist', '.output', 'target', 'vendor', 'third_party', 'public', 'shipglows_data')
    $isSurfaceFolder = { param($Directory) $Directory.Name -notmatch '^\.' -and $skipped -notcontains $Directory.Name -and -not ($Directory.Attributes -band [IO.FileAttributes]::ReparsePoint) }
    $roots = New-Object Collections.Generic.List[string]
    $roots.Add($Root)
    foreach ($child in @(Get-ChildItem -LiteralPath $Root -Directory -Force -ErrorAction SilentlyContinue | Where-Object { & $isSurfaceFolder $_ } | Sort-Object Name)) {
        $roots.Add($child.FullName)
        if ($child.Name -ine 'packages') { continue }
        foreach ($package in @(Get-ChildItem -LiteralPath $child.FullName -Directory -Force -ErrorAction SilentlyContinue | Where-Object { & $isSurfaceFolder $_ } | Sort-Object Name)) {
            $roots.Add($package.FullName)
        }
    }
    return $roots
}

function Get-SgStackDetectedNames([string]$Root) {
    # Surface roots only, never deeper. Returns the sorted, unique technology names.
    $found = @{}
    foreach ($surface in @(Get-SgStackSurfaceRoots -Root $Root)) { Add-SgStackSurfaceNames -Root $surface -Found $found }
    return @($found.Keys | Sort-Object { [string]$_ })
}

function Add-SgStackSurfaceNames([string]$Root, [hashtable]$Found) {
    # Adds the technologies found at one surface root to $Found.
    if (Test-SgStackPath $Root 'pubspec.yaml' 'Leaf') { $Found['flutter'] = $true }

    $packageText = Read-SgStackFileText (Join-Path $Root 'package.json')
    if ($packageText) {
        try { $package = $packageText | ConvertFrom-Json } catch { $package = $null }
        if ($null -ne $package) {
            $dependencyNames = @()
            foreach ($section in 'dependencies', 'devDependencies') {
                if ($package.PSObject.Properties[$section] -and $package.$section) {
                    $dependencyNames += @($package.$section.PSObject.Properties | ForEach-Object { $_.Name })
                }
            }
            foreach ($name in 'astro', 'next', 'react', 'vue', 'svelte', 'convex', 'wxt', 'obsidian') {
                if ($dependencyNames -contains $name) { $Found[$name] = $true }
            }
            if (($dependencyNames -contains 'wxt') -or ($dependencyNames -contains '@crxjs/vite-plugin')) { $Found['browser-extension'] = $true }
            if (($dependencyNames -contains '@tauri-apps/cli') -or ($dependencyNames -contains '@tauri-apps/api')) { $Found['tauri'] = $true }
        }
    }
    # A static extension keeps manifest.json at its surface root; an Obsidian manifest has no manifest_version.
    $manifestText = Read-SgStackFileText (Join-Path $Root 'manifest.json')
    if ($manifestText) {
        try { $manifest = $manifestText | ConvertFrom-Json } catch { $manifest = $null }
        if ($manifest -is [pscustomobject] -and $manifest.PSObject.Properties['manifest_version']) { $Found['browser-extension'] = $true }
    }
    if (Test-SgStackPath $Root 'vercel.json' 'Leaf') { $Found['vercel'] = $true }

    $pythonFiles = @('pyproject.toml', 'requirements.txt') | Where-Object { Test-SgStackPath $Root $_ 'Leaf' }
    if (@($pythonFiles).Count -gt 0) {
        $Found['python'] = $true
        $pythonText = (@($pythonFiles) | ForEach-Object { Read-SgStackFileText (Join-Path $Root $_) }) -join "`n"
        foreach ($name in 'fastapi', 'django', 'flask') {
            if ($pythonText -match "(?i)\b$name\b") { $Found[$name] = $true }
        }
    }

    # Tauri keeps its Cargo.toml in src-tauri\, next to the frontend package.json.
    foreach ($cargo in 'Cargo.toml', 'src-tauri\Cargo.toml') {
        if (-not (Test-SgStackPath $Root $cargo 'Leaf')) { continue }
        $Found['rust'] = $true
        if ((Read-SgStackFileText (Join-Path $Root $cargo)) -match '(?i)\btauri\b') { $Found['tauri'] = $true }
    }
    if (Test-SgStackPath $Root 'go.mod' 'Leaf') { $Found['go'] = $true }

    if ((Test-SgStackPath $Root 'firebase.json' 'Leaf') -or (Test-SgStackPath $Root '.firebaserc' 'Leaf')) { $Found['firebase'] = $true }
    if (Test-SgStackPath $Root 'supabase\config.toml' 'Leaf') { $Found['supabase'] = $true }
    if ((Test-SgStackPath $Root 'convex.json' 'Leaf') -or (Test-SgStackPath $Root 'convex' 'Container')) { $Found['convex'] = $true }
}

function Get-SgStackRelative([string]$Root, [string]$Path) {
    return (($Path.Substring($Root.Length).TrimStart('\', '/')) -replace '\\', '/')
}

function Get-SgSemverTuple([string]$Spec) {
    # Parses the leading numeric version from a semver range or scalar spec; returns $null for non-semver specs.
    if ([string]::IsNullOrWhiteSpace($Spec)) { return $null }
    $trimmed = $Spec.Trim()
    if ($trimmed -match '^(?:workspace:|link:|file:|portal:|git\+|https?:|latest$|\*$)') { return $null }
    if ($trimmed -match '(\d+)(?:\.(\d+))?(?:\.(\d+))?') {
        $minor = if ($Matches.ContainsKey(2) -and $Matches[2]) { [int]$Matches[2] } else { 0 }
        $patch = if ($Matches.ContainsKey(3) -and $Matches[3]) { [int]$Matches[3] } else { 0 }
        return @{ Major = [int]$Matches[1]; Minor = $minor; Patch = $patch }
    }
    return $null
}

function ConvertTo-SgScannedCode([string]$Text) {
    # Single-pass lexer returning CommentsStripped (string literals kept) and CodeOnly (string contents masked).
    if ([string]::IsNullOrEmpty($Text)) {
        return [pscustomobject]@{ CommentsStripped = ''; CodeOnly = '' }
    }
    $len = $Text.Length
    $noComments = [System.Text.StringBuilder]::new($len)
    $codeOnly = [System.Text.StringBuilder]::new($len)
    $i = 0
    while ($i -lt $len) {
        $ch = $Text[$i]
        $nxt = if ($i + 1 -lt $len) { $Text[$i + 1] } else { [char]0 }
        if ($ch -eq '/' -and $nxt -eq '/') {
            while ($i -lt $len -and $Text[$i] -ne "`n") { $i++ }
            continue
        }
        if ($ch -eq '/' -and $nxt -eq '*') {
            $end = $Text.IndexOf('*/', $i + 2, [StringComparison]::Ordinal)
            $stop = if ($end -lt 0) { $len } else { $end + 2 }
            for ($k = $i; $k -lt $stop; $k++) {
                if ($Text[$k] -eq "`n") {
                    [void]$noComments.Append("`n")
                    [void]$codeOnly.Append("`n")
                }
            }
            $i = $stop
            continue
        }
        if ($ch -eq "'" -or $ch -eq '"') {
            $isRaw = ($i -gt 0 -and $Text[$i - 1] -ceq 'r' -and ($i -lt 2 -or $Text[$i - 2] -cnotmatch '[A-Za-z0-9_]'))
            $triple = ($i + 2 -lt $len -and $Text[$i + 1] -eq $ch -and $Text[$i + 2] -eq $ch)
            $delimLen = if ($triple) { 3 } else { 1 }
            $delim = if ($triple) { ([string]$ch) * 3 } else { [string]$ch }
            $j = $i + $delimLen
            $closed = $false
            while ($j -lt $len) {
                if (-not $isRaw -and $Text[$j] -eq '\' -and $j + 1 -lt $len) {
                    $j += 2
                    continue
                }
                if ($triple) {
                    if ($j + 2 -lt $len -and $Text[$j] -eq $ch -and $Text[$j + 1] -eq $ch -and $Text[$j + 2] -eq $ch) {
                        $j += 3
                        $closed = $true
                        break
                    }
                } else {
                    if ($Text[$j] -eq $ch) {
                        $j += 1
                        $closed = $true
                        break
                    }
                    if ($Text[$j] -eq "`n") { break }
                }
                $j++
            }
            $lit = $Text.Substring($i, $j - $i)
            [void]$noComments.Append($lit)
            $innerStart = $delimLen
            $innerLen = if ($closed) { $lit.Length - (2 * $delimLen) } else { $lit.Length - $delimLen }
            [void]$codeOnly.Append($delim)
            for ($m = 0; $m -lt $innerLen; $m++) {
                $mc = $lit[$innerStart + $m]
                [void]$codeOnly.Append($(if ($mc -eq "`n") { "`n" } else { ' ' }))
            }
            if ($closed) { [void]$codeOnly.Append($delim) }
            $i = $j
            continue
        }
        [void]$noComments.Append($ch)
        [void]$codeOnly.Append($ch)
        $i++
    }
    return [pscustomobject]@{ CommentsStripped = $noComments.ToString(); CodeOnly = $codeOnly.ToString() }
}

function Remove-SgCodeComments([string]$Text) {
    # Strips JS/TS/Dart block and line comments safely while preserving string literals and URL schemes.
    return (ConvertTo-SgScannedCode -Text $Text).CommentsStripped
}

function Get-SgStackDependencies($Package) {
    # Flat list of { Section, Name, Spec } over every dependency section of a parsed package.json.
    $items = New-Object Collections.Generic.List[object]
    foreach ($section in 'dependencies', 'devDependencies', 'optionalDependencies') {
        if (-not $Package.PSObject.Properties[$section] -or -not $Package.$section) { continue }
        foreach ($property in $Package.$section.PSObject.Properties) {
            $items.Add([pscustomobject]@{ Section = $section; Name = [string]$property.Name; Spec = [string]$property.Value })
        }
    }
    return ,$items
}

function Get-SgStackAstroSurfaces([string]$Root) {
    # Surface roots whose package.json depends on astro. The shared @shipglows/astro-* packages themselves are not sites.
    $sites = New-Object Collections.Generic.List[object]
    foreach ($surface in @(Get-SgStackSurfaceRoots -Root $Root)) {
        $text = Read-SgStackFileText (Join-Path $surface 'package.json')
        if (-not $text) { continue }
        try { $package = $text | ConvertFrom-Json } catch { continue }
        if ($null -eq $package) { continue }
        if ($package.PSObject.Properties['name'] -and ([string]$package.name).StartsWith('@shipglows/astro-')) { continue }
        $dependencies = Get-SgStackDependencies -Package $package
        if (@($dependencies | Where-Object { $_.Name -ceq 'astro' }).Count -eq 0) { continue }
        $sites.Add([pscustomobject]@{ Root = $surface; Package = $package; Dependencies = $dependencies })
    }
    return ,$sites
}

function Get-SgStackGitRoot([string]$Start, [string]$Fallback) {
    $current = $Start
    while ($current) {
        if (Test-Path -LiteralPath (Join-Path $current '.git')) { return $current }
        $parent = Split-Path -Parent $current
        if (-not $parent -or $parent -eq $current) { break }
        $current = $parent
    }
    return $Fallback
}

function Get-SgStackSourceFiles([string]$SurfaceRoot) {
    # Source files of one site (extensions that can import a package), plus its root config files. Never node_modules.
    $files = New-Object Collections.Generic.List[string]
    $src = Join-Path $SurfaceRoot 'src'
    $extensions = '\.(astro|ts|tsx|js|jsx|mjs|cjs|mts|vue|svelte|css|mdx)$'
    if (Test-Path -LiteralPath $src -PathType Container) {
        foreach ($file in @(Get-ChildItem -LiteralPath $src -Recurse -File -Force -ErrorAction SilentlyContinue)) {
            if ($file.Name -match $extensions -and $file.FullName -notmatch '[\\/]node_modules[\\/]') { $files.Add($file.FullName) }
        }
    }
    foreach ($file in @(Get-ChildItem -LiteralPath $SurfaceRoot -File -Force -ErrorAction SilentlyContinue)) {
        if ($file.Name -match '^(astro|tailwind|vite|vitest)\.config\.' -or $file.Name -match '^(middleware|env)\.') { $files.Add($file.FullName) }
    }
    return ,$files
}

function Get-SgStackFrontmatterKeys([string]$Path) {
    # Top-level keys of the leading --- block, read line by line and stopped at the closing ---.
    $keys = New-Object Collections.Generic.List[string]
    $state = 0
    try {
        foreach ($line in [IO.File]::ReadLines($Path)) {
            if ($state -eq 0) {
                if ($line.TrimEnd() -ne '---') { break }
                $state = 1
                continue
            }
            if ($line.TrimEnd() -eq '---') { break }
            if ($line -match '^([A-Za-z_][\w-]*)\s*:') { $keys.Add($Matches[1]) }
        }
    } catch { }
    return ,$keys
}

function Get-SgStackSiteChecks($Site, [string]$ProjectRoot) {
    # Read-only checks of one Astro site against the shared packages and the content-tree doctrine.
    # Severity: error = must fix, warn = should migrate, info = decision pending.
    $root = $Site.Root
    $surfaceName = Get-SgStackRelative -Root $ProjectRoot -Path $root
    if (-not $surfaceName) { $surfaceName = '.' }
    $findings = New-Object Collections.Generic.List[object]
    $engineLinkSeen = $false
    $add = {
        param($Severity, $Code, $Path, $Package, $Message)
        $findings.Add([ordered]@{ surface = $surfaceName; severity = $Severity; code = $Code; path = $Path; package = $Package; message = $Message })
    }

    # 1. Duplicate: a site-owned copy of a module that a package already provides.
    $duplicateRules = @(
        @{ Pattern = '(^|/)content-model/model\.mjs$'; Package = '@shipglows/astro-content'; Use = "export * from '@shipglows/astro-content/model'" },
        @{ Pattern = '(^|/)remark-wikilinks\.(mjs|js|ts)$'; Package = '@shipglows/astro-content'; Use = 'createRemarkWikilinks from @shipglows/astro-content/model' },
        @{ Pattern = '(^|/)ThemeToggle[A-Za-z]*\.(astro|vue|tsx|jsx|svelte)$'; Package = '@shipglows/astro-ui'; Use = '@shipglows/astro-ui/theme/ThemeToggle.astro' },
        @{ Pattern = '(^|/)ThemeScript\.astro$'; Package = '@shipglows/astro-ui'; Use = '@shipglows/astro-ui/theme/ThemeScript.astro' },
        @{ Pattern = '(^|/)Breadcrumbs?\.astro$'; Package = '@shipglows/astro-seo'; Use = '@shipglows/astro-seo/breadcrumbs/Breadcrumbs.astro' },
        @{ Pattern = '(^|/)breadcrumbs\.(ts|js|mjs)$'; Package = '@shipglows/astro-seo'; Use = '@shipglows/astro-seo/breadcrumbs' },
        @{ Pattern = '(^|/)(LanguageSelector|LanguageSwitch(er)?|languageSwitch)\.(astro|vue|tsx|jsx|svelte|ts|js|mjs)$'; Package = '@shipglows/astro-i18n'; Use = '@shipglows/astro-i18n/LanguageSelector.astro' },
        @{ Pattern = '(^|/)LegalNotice\.astro$'; Package = '@shipglows/astro-seo'; Use = '@shipglows/astro-seo/legal/LegalNotice.astro' },
        @{ Pattern = '(^|/)Icon\.astro$'; Package = '@shipglows/astro-ui'; Use = '@shipglows/astro-ui/icons/Icon.astro' },
        @{ Pattern = '(^|/)(satteri-)?youtube-facade\.(mjs|js|ts)$'; Package = '@shipglows/astro-perf'; Use = '@shipglows/astro-perf/youtube' }
    )
    $sourceFiles = Get-SgStackSourceFiles -SurfaceRoot $root
    foreach ($file in $sourceFiles) {
        $relative = Get-SgStackRelative -Root $root -Path $file
        foreach ($rule in $duplicateRules) {
            if ($relative -notmatch $rule.Pattern) { continue }
            $text = Read-SgStackFileText $file
            if ($relative -match 'content-model/model\.mjs$') {
                # The accepted form is the one-line re-export of the package.
                if ($text.Trim() -match "^export \* from '@shipglows/astro-content/model';?$") { break }
            } elseif ($text -match '@shipglows/astro-') {
                # A site wrapper that already builds on a package is not a copy.
                break
            }
            & $add 'warn' 'duplicate-module' $relative $rule.Package "site-owned copy; replace with $($rule.Use)"
            break
        }
        # 2. Obsolete dependency: imports of the retired single package.
        if ((Read-SgStackFileText $file) -match '@shipglows/astro-engine') {
            & $add 'error' 'obsolete-import' $relative '@shipglows/astro-engine' 'imports the retired single package; use the matching @shipglows/astro-<name> package'
        }
    }
    # 2 and 3. Obsolete dependency, and link:/file: dependencies that leave the repository.
    $repositoryRoot = Get-SgStackGitRoot -Start $root -Fallback $ProjectRoot
    foreach ($dependency in $Site.Dependencies) {
        if ($dependency.Name -ceq '@shipglows/astro-engine') {
            & $add 'error' 'obsolete-dependency' "package.json ($($dependency.Section))" '@shipglows/astro-engine' 'retired single package; depend on the @shipglows/astro-<name> packages instead'
        }
        if ($dependency.Spec -notmatch '^(link|file|portal):(.+)$') { continue }
        $target = $Matches[2]
        try { $resolved = [IO.Path]::GetFullPath((Join-Path $root $target)) } catch { continue }
        $inside = $resolved.TrimEnd('\').StartsWith($repositoryRoot.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -or $resolved.TrimEnd('\') -ieq $repositoryRoot.TrimEnd('\')
        if ($inside) { continue }
        if ($dependency.Spec -match 'shipglows-astro-engine[\\/]packages[\\/]') {
            # The supported mode: a path to the sibling engine, cloned on Vercel and CI by tool/provide-engines.sh.
            if (-not $engineLinkSeen) {
                $engineLinkSeen = $true
                $vercelConfig = Read-SgStackFileText (Join-Path $root 'vercel.json')
                if ($vercelConfig -notmatch 'provide-engines\.sh' -and $vercelConfig -notmatch '"installCommand":\s*"echo ') {
                    & $add 'warn' 'engine-not-provided' 'vercel.json' $dependency.Name 'the Astro engine is read by path but installCommand does not run tool/provide-engines.sh; a Vercel build fails'
                }
            }
            continue
        }
        & $add 'info' 'fragile-link' "package.json ($($dependency.Section))" $dependency.Name "$($dependency.Spec) leaves the repository; breaks a Vercel or CI checkout"
    }

    # 4. Content-tree conformity (skills/references/content-tree-model.md).
    $astroConfig = ''
    $astroConfigName = 'astro.config.mjs'
    foreach ($configName in 'astro.config.mjs', 'astro.config.ts', 'astro.config.js') {
        $configPath = Join-Path $root $configName
        if (Test-Path -LiteralPath $configPath -PathType Leaf) {
            $astroConfig = Read-SgStackFileText $configPath
            $astroConfigName = $configName
            break
        }
    }
    $contentRoot = Join-Path $root 'src\content'
    $articlesRoot = Join-Path $contentRoot 'articles'
    $manifestPath = Join-Path $root '.shipglows.content.json'
    $hasManifest = Test-Path -LiteralPath $manifestPath -PathType Leaf
    $markdownCount = 0
    $src = Join-Path $root 'src'
    if (Test-Path -LiteralPath $src -PathType Container) {
        $markdownCount = @(Get-ChildItem -LiteralPath $src -Recurse -File -Force -Include '*.md', '*.mdx' -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch '[\\/]node_modules[\\/]' }).Count
    }
    if (-not $hasManifest) {
        if ($markdownCount -gt 0 -or (Test-Path -LiteralPath $articlesRoot -PathType Container)) {
            & $add 'warn' 'content-not-migrated' '.shipglows.content.json' '@shipglows/astro-content' "no content manifest while src holds $markdownCount Markdown file(s); the site does not follow the content-tree model"
        }
    } else {
        if ($astroConfig -notmatch 'createWikilinkPlugin|createRemarkWikilinks') {
            & $add 'warn' 'wikilinks-not-wired' $astroConfigName '@shipglows/astro-content' 'no shared wikilink plugin in the Markdown processor; [[slug]] renders as plain text'
        }
        if ($astroConfig -notmatch 'shipglowsContent\(') {
            & $add 'warn' 'content-integration-missing' $astroConfigName '@shipglows/astro-content' 'add shipglowsContent() from @shipglows/astro-content/integration; without it a broken wikilink ships an empty page'
        }
        $manifestLocales = @()
        $manifestValid = $false
        $manifestTrailingSlash = ''
        try {
            $manifest = (Read-SgStackFileText $manifestPath) | ConvertFrom-Json
            if ($null -eq $manifest) { throw 'empty' }
            $manifestValid = $true
            if ($manifest.PSObject.Properties['schema'] -and [string]$manifest.schema -cne 'shipglows-content/v1') {
                & $add 'warn' 'content-manifest-schema' '.shipglows.content.json' '@shipglows/astro-content' "unexpected schema '$($manifest.schema)'; expected shipglows-content/v1"
            }
            if ($manifest.PSObject.Properties['locales']) { $manifestLocales = @($manifest.locales | ForEach-Object { [string]$_ }) }
            if ($manifest.PSObject.Properties['trailingSlash'] -and $null -ne $manifest.trailingSlash) {
                $manifestTrailingSlash = ([string]$manifest.trailingSlash).Trim()
            }
        } catch {
            & $add 'error' 'content-manifest-invalid' '.shipglows.content.json' '@shipglows/astro-content' 'not valid JSON'
        }
        if ($manifestValid -and -not $manifestTrailingSlash) {
            & $add 'warn' 'content-trailing-slash-unset' '.shipglows.content.json' '@shipglows/astro-content' 'trailingSlash is unset in .shipglows.content.json; declare "never" or "always" matching astro.config'
        }
        if (-not (Test-Path -LiteralPath (Join-Path $contentRoot 'taxonomy.yaml') -PathType Leaf)) {
            & $add 'error' 'taxonomy-missing' 'src/content/taxonomy.yaml' '@shipglows/astro-content' 'the subject tree is missing'
        }
        if (-not (Test-Path -LiteralPath $articlesRoot -PathType Container)) {
            & $add 'error' 'articles-missing' 'src/content/articles' '@shipglows/astro-content' 'articles collection folder is missing'
        } else {
            $forbidden = @('slug', 'locale', 'category', 'categories', 'section', 'permalink', 'url', 'parent', 'date', 'pubDate')
            $forbiddenHits = @{}
            foreach ($entry in @(Get-ChildItem -LiteralPath $articlesRoot -Force -ErrorAction SilentlyContinue)) {
                $entryPath = 'src/content/articles/' + $entry.Name
                if (-not $entry.PSIsContainer) {
                    & $add 'error' 'article-outside-locale' $entryPath '@shipglows/astro-content' 'file directly under articles/; articles live in articles/<locale>/'
                    continue
                }
                if ($manifestLocales.Count -gt 0 -and $manifestLocales -cnotcontains $entry.Name) {
                    & $add 'error' 'unknown-locale-folder' $entryPath '@shipglows/astro-content' "folder is not a manifest locale ($($manifestLocales -join ', '))"
                }
                foreach ($child in @(Get-ChildItem -LiteralPath $entry.FullName -Force -ErrorAction SilentlyContinue)) {
                    $childPath = $entryPath + '/' + $child.Name
                    if ($child.PSIsContainer) {
                        & $add 'error' 'article-subfolder' $childPath '@shipglows/astro-content' 'subfolder below a locale folder; articles are flat'
                        continue
                    }
                    if ($child.Name.StartsWith('_')) { continue }
                    if ($child.Extension -ine '.md') {
                        & $add 'warn' 'article-not-markdown' $childPath '@shipglows/astro-content' 'articles are .md files'
                        continue
                    }
                    if ($child.BaseName -cnotmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$') {
                        & $add 'warn' 'article-slug-invalid' $childPath '@shipglows/astro-content' 'file name must be a lowercase ASCII hyphenated slug'
                    }
                    $frontmatterKeys = Get-SgStackFrontmatterKeys -Path $child.FullName
                    foreach ($key in ($frontmatterKeys | Select-Object -Unique)) {
                        if ($forbidden -ccontains $key) {
                            if (-not $forbiddenHits.ContainsKey($key)) { $forbiddenHits[$key] = New-Object Collections.Generic.List[string] }
                            $forbiddenHits[$key].Add($childPath)
                        }
                    }
                }
            }
            foreach ($key in @($forbiddenHits.Keys | Sort-Object)) {
                $hits = $forbiddenHits[$key]
                $examples = (@($hits | Select-Object -First 3) -join ', ')
                & $add 'error' 'forbidden-frontmatter-field' $hits[0] '@shipglows/astro-content' "'$key' in $($hits.Count) article(s), e.g. $examples; the path or the taxonomy already carries it"
            }
        }
        $pagesDir = Join-Path $root 'src\pages'
        $hasContentGraphEndpoint = $false
        if (Test-Path -LiteralPath $pagesDir -PathType Container) {
            $hasContentGraphEndpoint = @(Get-ChildItem -LiteralPath $pagesDir -File -Filter 'content-graph.json.*' -ErrorAction SilentlyContinue).Count -gt 0
        }
        if (-not $hasContentGraphEndpoint) {
            & $add 'warn' 'content-graph-endpoint-missing' 'src/pages/content-graph.json.*' '@shipglows/astro-content' 'no content-graph.json endpoint under src/pages/; export one with createContentGraphEndpoint()'
        }
    }

    # 5. Astro 7 performance & technical SEO baseline checks.
    $depNames = @($Site.Dependencies | ForEach-Object { [string]$_.Name })
    $vercelPath = Join-Path $root 'vercel.json'
    if (-not (Test-Path -LiteralPath $vercelPath -PathType Leaf)) {
        $vercelPath = Join-Path $ProjectRoot 'vercel.json'
    }
    $vercelConfig = if (Test-Path -LiteralPath $vercelPath -PathType Leaf) { Read-SgStackFileText $vercelPath } else { '' }

    $sentryClientRel = ''
    $sentryClientText = ''
    foreach ($candidate in 'sentry.client.config.ts', 'sentry.client.config.mjs', 'sentry.client.config.js') {
        $candidatePath = Join-Path $root $candidate
        if (Test-Path -LiteralPath $candidatePath -PathType Leaf) {
            $sentryClientRel = $candidate
            $sentryClientText = Read-SgStackFileText $candidatePath
            break
        }
    }

    $usesDefineSite = $astroConfig -match '\bdefineShipGlowsSite\s*\('

    if (-not $usesDefineSite -and ($astroConfig -match '@sentry/astro' -or $depNames -contains '@sentry/astro') -and $astroConfig -match '\bsentry\s*\(' -and $astroConfig -notmatch 'bundleSizeOptimizations|leanSentryOptions') {
        & $add 'warn' 'sentry-unoptimized' $astroConfigName '@shipglows/astro-perf' 'Sentry Astro integration lacks bundleSizeOptimizations; pass leanSentryOptions() from @shipglows/astro-perf/sentry'
    }
    if ($sentryClientText -and $sentryClientText -match 'import\s*\*\s*as\s+Sentry\s+from\s+[''"]@sentry/astro[''"]') {
        & $add 'warn' 'sentry-namespace-import' $sentryClientRel '@shipglows/astro-perf' 'wildcard Sentry import blocks tree-shaking; use named init() with leanSentryClientConfig() from @shipglows/astro-perf/sentry'
    }
    if (-not $usesDefineSite -and ($depNames -contains '@clerk/astro') -and $astroConfig -notmatch 'deferredClerk\s*\(' -and $astroConfig -match '(?<![A-Za-z0-9_])clerk\s*\(') {
        & $add 'warn' 'clerk-eager-on-public-pages' $astroConfigName '@shipglows/astro-perf' 'eager clerk() loads ~140 KB client JS on public pages; wrap with deferredClerk() from @shipglows/astro-perf/clerk'
    }

    $htmlFiles = @()
    $mdFiles = @()
    if (Test-Path -LiteralPath $src -PathType Container) {
        foreach ($extraFile in @(Get-ChildItem -LiteralPath $src -Recurse -File -Force -Include '*.html', '*.md' -ErrorAction SilentlyContinue)) {
            if ($extraFile.FullName -match '[\\/](node_modules|\.astro|dist)[\\/]') { continue }
            if ($extraFile.Extension -ieq '.html') { $htmlFiles += $extraFile.FullName }
            elseif ($extraFile.Extension -ieq '.md') { $mdFiles += $extraFile.FullName }
        }
    }

    $googleFontHits = 0
    $firstGoogleFontFile = ''
    foreach ($file in @($sourceFiles + $htmlFiles | Select-Object -Unique)) {
        $text = Read-SgStackFileText $file
        if ($text -match 'fonts\.googleapis\.com') {
            $googleFontHits += 1
            if (-not $firstGoogleFontFile) { $firstGoogleFontFile = Get-SgStackRelative -Root $root -Path $file }
        }
    }
    if ($googleFontHits -gt 0) {
        & $add 'warn' 'google-fonts-external' $firstGoogleFontFile '@shipglows/astro-ui' "external Google Fonts stylesheet in $googleFontHits file(s); self-host via @shipglows/astro-ui/fonts"
    }

    if ($astroConfig -notmatch 'createYoutubeFacadePlugin|createRemarkYoutubeFacade') {
        $youtubeHits = 0
        $firstYoutubeFile = ''
        foreach ($file in @($sourceFiles + $mdFiles | Select-Object -Unique)) {
            $text = Read-SgStackFileText $file
            if ($text -match '<iframe\b[^>]*youtube(?:-nocookie)?\.com/embed/') {
                $youtubeHits += 1
                if (-not $firstYoutubeFile) { $firstYoutubeFile = Get-SgStackRelative -Root $root -Path $file }
            }
        }
        if ($youtubeHits -gt 0) {
            & $add 'warn' 'youtube-raw-iframe' $firstYoutubeFile '@shipglows/astro-perf' "raw YouTube embed iframe in $youtubeHits file(s); replace with @shipglows/astro-perf/youtube facade"
        }
    }

    if ($vercelConfig -notmatch 'Cache-Control') {
        & $add 'warn' 'vercel-cache-headers-missing' 'vercel.json' '@shipglows/astro-perf' 'missing Cache-Control headers for static assets/fonts; sync via shipglowsVercelHeaders() / @shipglows/astro-perf/vercel/sync'
    }

    if (-not $usesDefineSite -and $astroConfig -and $astroConfig -notmatch '\btrailingSlash\b') {
        & $add 'warn' 'trailing-slash-unset' $astroConfigName '@shipglows/astro-perf' 'trailingSlash is unset in astro.config; set trailingSlash explicitly (e.g. "never") or use defineShipGlowsSite()'
    }

    $pagesDir = Join-Path $src 'pages'
    $hasSitemapEndpoint = $false
    $hasLlmsEndpoint = $false
    if (Test-Path -LiteralPath $pagesDir -PathType Container) {
        $hasSitemapEndpoint = @(Get-ChildItem -LiteralPath $pagesDir -Recurse -File -Force -Filter 'sitemap*.*' -ErrorAction SilentlyContinue).Count -gt 0
        $hasLlmsEndpoint = @(Get-ChildItem -LiteralPath $pagesDir -Recurse -File -Force -Filter 'llms.txt*' -ErrorAction SilentlyContinue).Count -gt 0
    }
    if (-not ($usesDefineSite -and $astroConfig -match '\bsitemap\s*:') -and $astroConfig -notmatch '@astrojs/sitemap|\bsitemap\s*\(' -and -not $hasSitemapEndpoint) {
        & $add 'warn' 'sitemap-missing' $astroConfigName '@shipglows/astro-seo' 'no @astrojs/sitemap integration or sitemap endpoint found'
    }

    $publicDir = Join-Path $root 'public'
    $hasLlmsStatic = Test-Path -LiteralPath (Join-Path $publicDir 'llms.txt') -PathType Leaf
    if (-not $hasLlmsStatic -and -not $hasLlmsEndpoint) {
        & $add 'info' 'llms-txt-missing' 'public/llms.txt' '@shipglows/astro-seo' 'no /llms.txt found (static or src/pages/llms.txt.*); generate via buildLlmsTxt() from @shipglows/astro-seo/site-files'
    }

    $usesSeoHeadPkg = $false
    $customHeadRel = ''
    foreach ($file in $sourceFiles) {
        $text = Read-SgStackFileText $file
        if ($text -match '@shipglows/astro-seo/head') {
            $usesSeoHeadPkg = $true
        }
        $relFile = Get-SgStackRelative -Root $root -Path $file
        if (-not $customHeadRel -and $relFile -match '(?:^|/)((?:BaseHead|SeoHead|SEO)\.astro)$' -and $text -notmatch '@shipglows/astro-seo/head') {
            $customHeadRel = $relFile
        }
    }
    if (-not $usesSeoHeadPkg -and $customHeadRel) {
        & $add 'info' 'seo-head-custom' $customHeadRel '@shipglows/astro-seo' 'site maintains a custom SEO <head> component; consider @shipglows/astro-seo/head (<SeoHead />)'
    }

    $publicRasterCount = 0
    if (Test-Path -LiteralPath $publicDir -PathType Container) {
        foreach ($imgFile in @(Get-ChildItem -LiteralPath $publicDir -Recurse -File -Force -Include '*.png', '*.jpg', '*.jpeg', '*.gif', '*.webp' -ErrorAction SilentlyContinue)) {
            if ($imgFile.Name -notmatch '^(favicon|apple-touch-icon|icon-\d|android-chrome|mstile|og-|logo|safari-pinned)') {
                $publicRasterCount += 1
            }
        }
    }
    if ($publicRasterCount -ge 5) {
        & $add 'info' 'public-raster-images' 'public/' 'astro:assets' "$publicRasterCount raster image(s) in public/ bypass astro:assets optimization; move content images to src/ with image.layout: 'constrained'"
    }

    $usesCssFonts = $false
    foreach ($file in $sourceFiles) {
        if ((Read-SgStackFileText $file) -match '@shipglows/astro-ui/(fonts|base)\.css') {
            $usesCssFonts = $true
            break
        }
    }
    $publicFontsDir = Join-Path $publicDir 'fonts'
    $hasPublicFonts = $false
    if (Test-Path -LiteralPath $publicFontsDir -PathType Container) {
        $hasPublicFonts = @(Get-ChildItem -LiteralPath $publicFontsDir -Recurse -File -Force -Include '*.woff2', '*.ttf', '*.otf' -ErrorAction SilentlyContinue).Count -gt 0
    }
    if ($astroConfig -notmatch '(?m)\bfonts\s*:' -and ($usesCssFonts -or $hasPublicFonts)) {
        & $add 'info' 'astro-fonts-api-unused' $astroConfigName '@shipglows/astro-ui' 'fonts are loaded manually via CSS or public/fonts; consider Astro 7 native fonts API with @shipglows/astro-ui/fonts'
    }

    if (-not $usesDefineSite -and $astroConfig -notmatch '\bprefetch\b|shipglowsPerfDefaults') {
        & $add 'info' 'prefetch-unconfigured' $astroConfigName '@shipglows/astro-perf' 'prefetch is unconfigured; enable opt-in hover prefetch via shipglowsPerfDefaults() or defineShipGlowsSite()'
    }

    if ($astroConfig -and $astroConfig -match '\btrailingSlash\s*:\s*[''"]ignore[''"]') {
        & $add 'warn' 'trailing-slash-ignore' $astroConfigName '@shipglows/astro-perf' 'trailingSlash is set to "ignore"; choose "never" or "always" explicitly to avoid duplicate URLs'
    }
    if ($sentryClientText -and $sentryClientText -notmatch '\bdeferSentryClient\s*\(' -and $sentryClientText -notmatch '\bimport\s*\(' -and $sentryClientText -match '(?s)import\s*\{[^}]*\binit\b[^}]*\}\s*from\s*[''"]@sentry/astro[''"]') {
        & $add 'warn' 'sentry-eager-client' $sentryClientRel '@shipglows/astro-perf' 'Sentry client SDK initializes eagerly; defer it off the mobile critical path with deferSentryClient() from @shipglows/astro-perf/sentry'
    }
    if (($depNames -notcontains '@shipglows/astro-perf') -and ($astroConfig -notmatch '@shipglows/astro-perf')) {
        & $add 'warn' 'astro-perf-not-adopted' 'package.json' '@shipglows/astro-perf' 'site does not depend on @shipglows/astro-perf; adopt defineShipGlowsSite() and shared perf/header helpers'
    }
    if ($astroConfig -match '\boutput\s*:\s*[''"]server[''"]') {
        & $add 'info' 'output-server-wide' $astroConfigName '@shipglows/astro-perf' 'site uses output: "server" globally; prefer output: "static" with per-route export const prerender = false'
    }

    $clientLoadHits = 0
    $firstClientLoadFile = ''
    $heroAnimHits = 0
    $firstHeroAnimFile = ''
    foreach ($file in $sourceFiles) {
        if (-not $file.EndsWith('.astro', [StringComparison]::OrdinalIgnoreCase)) { continue }
        $relFile = Get-SgStackRelative -Root $root -Path $file
        $text = Read-SgStackFileText $file
        $clientLoadMatches = [regex]::Matches($text, '\bclient:load\b')
        if ($clientLoadMatches.Count -gt 0) {
            $clientLoadHits += $clientLoadMatches.Count
            if (-not $firstClientLoadFile) { $firstClientLoadFile = $relFile }
        }
        if ($relFile -match '(?:^|/)(?:Hero|Home|HomePage|Landing|Banner)[^/]*\.astro$|^src/pages/index\.astro$') {
            if ($text -match '\b(?:animate-fade-up|animate-text-reveal|animate-slide-down|data-reveal)\b') {
                $heroAnimHits += 1
                if (-not $firstHeroAnimFile) { $firstHeroAnimFile = $relFile }
            }
        }
    }
    if ($clientLoadHits -gt 0) {
        & $add 'info' 'client-load-eager' $firstClientLoadFile '@shipglows/astro-perf' "$clientLoadHits client:load directive(s) found; prefer client:interact (@shipglows/astro-perf/interact), client:visible, or client:idle"
    }
    if ($heroAnimHits -gt 0) {
        & $add 'info' 'hero-animation-blocks-lcp' $firstHeroAnimFile '@shipglows/astro-perf' "opacity-0 entrance animation or data-reveal in $heroAnimHits hero/landing file(s) may delay mobile LCP"
    }

    $hasSkipLink = $false
    $hasReducedMotion = $false
    $hasFocusVisible = $false
    foreach ($file in $sourceFiles) {
        $text = Read-SgStackFileText $file
        if (-not $hasSkipLink -and $text -match '(?i)skip-to-content|skip-link|SkipLink|aller au contenu|skip to content|skip to main|#main-content') { $hasSkipLink = $true }
        if (-not $hasReducedMotion -and $text -match 'prefers-reduced-motion') { $hasReducedMotion = $true }
        if (-not $hasFocusVisible -and $text -match 'focus-visible') { $hasFocusVisible = $true }
    }
    if (-not $hasSkipLink) {
        & $add 'warn' 'a11y-skip-link-missing' 'src/' '@shipglows/astro-ui' 'no skip-to-content link detected; add <SkipLink /> from @shipglows/astro-ui/components/SkipLink.astro'
    }
    if (-not $hasReducedMotion) {
        & $add 'warn' 'a11y-reduced-motion-missing' 'src/' '@shipglows/astro-ui' 'no prefers-reduced-motion rule detected; import @shipglows/astro-ui/a11y.css'
    }
    if (-not $hasFocusVisible) {
        & $add 'info' 'a11y-focus-visible-missing' 'src/' '@shipglows/astro-ui' 'no :focus-visible style detected; import @shipglows/astro-ui/a11y.css'
    }
    if ($depNames -notcontains '@shipglows/astro-ui') {
        & $add 'warn' 'astro-ui-not-adopted' 'package.json' '@shipglows/astro-ui' 'site does not depend on @shipglows/astro-ui; adopt shared tokens, theme, icons, fonts, and a11y components'
    }
    $authorityRoot = if ((Split-Path -Leaf $root) -ieq 'site') { Split-Path -Parent $root } else { $root }
    $hasDsAuthority = (Test-SgStackPath $authorityRoot 'shipglows_data\technical\design-system-authority.md' 'Leaf') -or (Test-SgStackPath $authorityRoot 'shipglows_data\technical\site\design-system-authority.md' 'Leaf')
    if (-not $hasDsAuthority) {
        & $add 'warn' 'design-system-authority-missing' 'shipglows_data/technical/design-system-authority.md' 'sg-design' 'missing canonical design-system-authority.md declaration'
    }

    # Audience measurement & CNIL compliance checks (@shipglows/astro-analytics).
    $usesSgAnalytics = $false
    $hasSgOptOut = $false
    $astroConfigNoComments = [regex]::Replace([regex]::Replace($astroConfig, '(?s)/\*.*?\*/', ''), '(?m)(?<!:)//[^\r\n]*', '')
    $isPublicHtmlSource = {
        param([string]$Src)
        $s = if ($null -eq $Src) { '' } else { $Src.Trim() }
        if (-not $s -or $s -eq '*' -or $s -eq '/*' -or $s -eq '/(.*)' -or $s.Contains('(?!')) { return $true }
        if ($s -match '(?i)^/(?:api/|api\(|_astro/|_vercel/|fonts/|images/|app/|dashboard|admin|sign-in|sign-up)') { return $false }
        if ($s -eq '/updates.json' -or $s -eq '/roadmap.json') { return $false }
        if ($s -match '(?i)\.(?:svg|png|ico|webp|jpg|jpeg|avif|woff2?|css|js|json)(?:\)|$)') { return $false }
        return $true
    }
    $hasVercelAnalyticsDep = ($depNames -contains '@vercel/analytics')
    $hasVercelAnalyticsUse = ($astroConfigNoComments -match '(?s)\bwebAnalytics\s*:\s*\{[^}]*\benabled\s*:\s*true\b')
    $ontheIoFile = ''
    $legacySjsFile = ''
    foreach ($file in $sourceFiles) {
        $relFile = Get-SgStackRelative -Root $root -Path $file
        if ($relFile -match '(?i)(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$') { continue }
        $text = Read-SgStackFileText $file
        if ($text -match '@shipglows/astro-analytics|initAnalytics\(|data-sg-analytics') { $usesSgAnalytics = $true }
        if ($text -match 'AnalyticsOptOut|AnalyticsPrivacyNotice|data-sg-analytics-optout') { $hasSgOptOut = $true }
        if ($text -match '@vercel/analytics|/_vercel/insights|va\.vercel-scripts\.com') { $hasVercelAnalyticsUse = $true }
        if (-not $ontheIoFile -and $text -match '(?i)cdn\.onthe\.io|onthe\.io/io\.js|tt\.onthe\.io') { $ontheIoFile = $relFile }
        if (-not $legacySjsFile -and $text -match '(?i)/a/s\.js\b') { $legacySjsFile = $relFile }
    }
    if ($ontheIoFile) {
        & $add 'error' 'analytics-third-party-tracker' $ontheIoFile '@shipglows/astro-analytics' 'non-exempt third-party tracker onthe.io active; replace with @shipglows/astro-analytics'
    }
    if ($legacySjsFile) {
        & $add 'warn' 'analytics-legacy-script' $legacySjsFile '@shipglows/astro-analytics' 'legacy /a/s.js script active; migrate to @shipglows/astro-analytics (<Analytics />)'
    }
    if ($usesSgAnalytics -and -not $hasSgOptOut) {
        & $add 'error' 'analytics-optout-missing' 'src/' '@shipglows/astro-analytics' 'CNIL analytics active without <AnalyticsOptOut /> or <AnalyticsPrivacyNotice />'
    }
    if (($hasVercelAnalyticsDep -or $hasVercelAnalyticsUse) -and ($usesSgAnalytics -or $ontheIoFile -or -not $hasSgOptOut)) {
        & $add 'warn' 'analytics-vercel-duplicate' 'package.json' '@shipglows/astro-analytics' '@vercel/analytics duplicates or bypasses CNIL consent-exempt measurement'
    }
    if ($vercelConfig) {
        if ($vercelConfig -match '(?i)onthe\.io') {
            & $add 'warn' 'analytics-csp-legacy-tracker' 'vercel.json' '@shipglows/astro-analytics' 'vercel.json still references onthe.io in headers/CSP'
        }
        if ($usesSgAnalytics) {
            try {
                $parsedVercel = $vercelConfig | ConvertFrom-Json -ErrorAction Stop
                $cspBlocked = $false
                foreach ($rule in @($parsedVercel.headers)) {
                    if (-not (& $isPublicHtmlSource ([string]$rule.source))) { continue }
                    foreach ($hdr in @($rule.headers)) {
                        if ($hdr.key -and $hdr.key.ToLowerInvariant() -eq 'content-security-policy' -and $hdr.value) {
                            $dirMap = @{}
                            foreach ($part in ($hdr.value -split ';')) {
                                $tokens = @($part.Trim() -split '\s+' | Where-Object { $_ })
                                if ($tokens.Count -gt 0) {
                                    $dirMap[$tokens[0].ToLowerInvariant()] = @($tokens | Select-Object -Skip 1)
                                }
                            }
                            $eff = if ($dirMap.ContainsKey('connect-src')) { $dirMap['connect-src'] } elseif ($dirMap.ContainsKey('default-src')) { $dirMap['default-src'] } else { $null }
                            if ($null -ne $eff) {
                                $allowsCg = $false
                                foreach ($tok in $eff) {
                                    $tl = $tok.ToLowerInvariant()
                                    if ($tl -eq '*' -or $tl -eq 'https:' -or $tl -match '^(?:https://)?(?:api|\*)\.contentglows\.com(?:/|$)') {
                                        $allowsCg = $true
                                        break
                                    }
                                }
                                if (-not $allowsCg) { $cspBlocked = $true }
                            }
                        }
                    }
                }
                if ($cspBlocked) {
                    & $add 'warn' 'analytics-csp-blocked' 'vercel.json' '@shipglows/astro-analytics' 'restrictive CSP in vercel.json does not allow https://api.contentglows.com in connect-src'
                }
            } catch { }
        }
    }
    if (($depNames -notcontains '@shipglows/astro-analytics') -and -not $usesSgAnalytics) {
        & $add 'info' 'astro-analytics-not-adopted' 'package.json' '@shipglows/astro-analytics' 'site does not adopt @shipglows/astro-analytics CNIL consent-exempt measurement'
    }

    # Newsletter & central email checks (@shipglows/astro-email).
    $usesSgEmail = ($depNames -contains '@shipglows/astro-email')
    $usesNewsletterSignup = $false
    $usesNewsletterSection = $false
    $usesNewsletterConfig = $false
    $usesNewsletterArchive = $false
    $archiveHasExplicitOrigin = $false
    $turnstileInSignup = $false
    $customCentralFormFile = ''
    $thirdPartyEmailFile = ''
    $signupFile = ''
    $archiveFile = ''
    foreach ($file in $sourceFiles) {
        $relFile = Get-SgStackRelative -Root $root -Path $file
        if ($relFile -match '(?i)(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$|(?:^|/)src/(?:content|a-ranger)/') { continue }
        $text = Read-SgStackFileText $file
        if ($text -match '@shipglows/astro-email') { $usesSgEmail = $true }
        $hasSignup = ($text -match '<NewsletterSignup\b|\bdata-shipglows-subscribe\b')
        $hasSection = ($text -match '<NewsletterSection\b')
        $hasArchive = ($text -match '<NewsletterArchive\b|\bdata-shipglows-archive\b')
        if ($hasSignup) {
            $usesNewsletterSignup = $true
            if (-not $signupFile) { $signupFile = $relFile }
        }
        if ($hasSection) { $usesNewsletterSection = $true }
        if ($text -match '\bresolveNewsletterConfig\b') { $usesNewsletterConfig = $true }
        if ($hasArchive) {
            $usesNewsletterArchive = $true
            if (-not $archiveFile) { $archiveFile = $relFile }
            if ($text -match '\bsiteOrigin\s*=') { $archiveHasExplicitOrigin = $true }
        }
        if ($text -match '\bturnstileSiteKey\b|\bPUBLIC_TURNSTILE_SITE_KEY\b') { $turnstileInSignup = $true }
        if (-not $customCentralFormFile -and ($text -match '/api/v1/email/public/subscriptions\b') -and -not $hasSignup -and -not $hasSection -and ($relFile -notmatch '(?i)middleware/')) {
            if ($text -match '<form\b') { $customCentralFormFile = $relFile }
        }
        if (-not $thirdPartyEmailFile -and $text -match '(?i)list-manage\.com|sibforms\.com|convertkit\.com/forms|buttondown\.email|substack\.com/embed') {
            $thirdPartyEmailFile = $relFile
        }
    }
    if ($customCentralFormFile) {
        & $add 'warn' 'email-custom-central-form' $customCentralFormFile '@shipglows/astro-email' 'custom form posts to central email endpoint; migrate to <NewsletterSignup /> or <NewsletterSection />'
    }
    if ($thirdPartyEmailFile) {
        & $add 'warn' 'email-third-party-form' $thirdPartyEmailFile '@shipglows/astro-email' 'third-party newsletter embed detected; route newsletters through central CommandGlows email service'
    }
    if ($usesNewsletterSignup -and -not $turnstileInSignup -and -not $usesNewsletterSection -and -not $usesNewsletterConfig) {
        & $add 'warn' 'email-turnstile-missing' $signupFile '@shipglows/astro-email' '<NewsletterSignup /> found without turnstileSiteKey / resolveNewsletterConfig() fail-closed gate'
    }
    $hasNewsletterSurface = ($usesSgEmail -or $usesNewsletterSignup -or $usesNewsletterSection -or $usesNewsletterArchive -or [bool]$customCentralFormFile)
    if ($hasNewsletterSurface -and $vercelConfig) {
        try {
            $parsedVercelEmail = $vercelConfig | ConvertFrom-Json -ErrorAction Stop
            $emailCspIssues = New-Object Collections.Generic.List[string]
            foreach ($rule in @($parsedVercelEmail.headers)) {
                if (-not (& $isPublicHtmlSource ([string]$rule.source))) { continue }
                foreach ($hdr in @($rule.headers)) {
                    if ($hdr.key -and $hdr.key.ToLowerInvariant() -eq 'content-security-policy' -and $hdr.value) {
                        $dirMap = @{}
                        foreach ($part in ($hdr.value -split ';')) {
                            $tokens = @($part.Trim() -split '\s+' | Where-Object { $_ })
                            if ($tokens.Count -gt 0) {
                                $dirMap[$tokens[0].ToLowerInvariant()] = @($tokens | Select-Object -Skip 1)
                            }
                        }
                        $isCentralHost = ($astroConfigNoComments -match '(?i)\bsite\s*:\s*["'']https://www\.commandglows\.com(?:["''/])') -or ($astroConfigNoComments -match '(?i)(?:const|let|var)\s+(?:site|siteUrl|SITE_URL|SITE)\b[^\r\n]*["'']https://www\.commandglows\.com(?:["''/])')
                        $checks = @(
                            @{ Name = 'connect-src'; Chain = @('connect-src', 'default-src'); HostPattern = '^(?:https://)?(?:www|\*)\.commandglows\.com(?::\d+)?(?:/|$)'; Origin = 'https://www.commandglows.com'; AllowSelf = $isCentralHost },
                            @{ Name = 'form-action'; Chain = @('form-action'); HostPattern = '^(?:https://)?(?:www|\*)\.commandglows\.com(?::\d+)?(?:/|$)'; Origin = 'https://www.commandglows.com'; AllowSelf = $isCentralHost },
                            @{ Name = 'script-src'; Chain = @('script-src-elem', 'script-src', 'default-src'); HostPattern = '^(?:https://)?(?:challenges\.|\*\.)cloudflare\.com(?::\d+)?(?:/|$)'; Origin = 'https://challenges.cloudflare.com'; AllowSelf = $false },
                            @{ Name = 'frame-src'; Chain = @('frame-src', 'child-src', 'default-src'); HostPattern = '^(?:https://)?(?:challenges\.|\*\.)cloudflare\.com(?::\d+)?(?:/|$)'; Origin = 'https://challenges.cloudflare.com'; AllowSelf = $false }
                        )
                        foreach ($chk in $checks) {
                            $eff = $null
                            foreach ($cname in $chk.Chain) {
                                if ($dirMap.ContainsKey($cname)) { $eff = $dirMap[$cname]; break }
                            }
                            if ($null -ne $eff) {
                                $ok = $false
                                foreach ($tok in $eff) {
                                    $tl = $tok.ToLowerInvariant()
                                    if ($tl -eq '*' -or $tl -eq 'https:' -or ($chk.AllowSelf -and $tl -eq "'self'") -or $tl -match $chk.HostPattern) {
                                        $ok = $true
                                        break
                                    }
                                }
                                if (-not $ok) {
                                    $label = "$($chk.Name) blocks $($chk.Origin)"
                                    if (-not $emailCspIssues.Contains($label)) { $emailCspIssues.Add($label) }
                                }
                            }
                        }
                    }
                }
            }
            if ($emailCspIssues.Count -gt 0) {
                & $add 'error' 'email-csp-blocked' 'vercel.json' '@shipglows/astro-email' ("CSP in vercel.json blocks newsletter/Turnstile: " + ($emailCspIssues -join '; '))
            }
        } catch { }
    }
    if ($usesNewsletterArchive -and -not $archiveHasExplicitOrigin -and ($astroConfig -notmatch '(?m)\bsite\s*:')) {
        & $add 'info' 'email-archive-missing-origin' $archiveFile '@shipglows/astro-email' '<NewsletterArchive /> used while astro.config lacks site: and no siteOrigin prop is passed (SSR calls receive 403)'
    }

    # 6. Product lifecycle checks (updates, roadmap registry/CORS, cross-links, Flutter app parity).
    $hasRoadmapPkg = $depNames -contains '@shipglows/astro-roadmap'
    $plPagesDir = Join-Path $root 'src\pages'
    $hasUpdatesJsonEp = $false
    $hasRoadmapJsonEp = $false
    if (Test-Path -LiteralPath $plPagesDir -PathType Container) {
        $hasUpdatesJsonEp = @(Get-ChildItem -LiteralPath $plPagesDir -Recurse -File -Filter 'updates.json.*' -ErrorAction SilentlyContinue).Count -gt 0
        $hasRoadmapJsonEp = @(Get-ChildItem -LiteralPath $plPagesDir -Recurse -File -Filter 'roadmap.json.*' -ErrorAction SilentlyContinue).Count -gt 0
    }
    $testVercelWildcardCors = {
        param([string]$RoutePath)
        if (-not $vercelConfig) { return $false }
        try {
            $parsedVercelPl = $vercelConfig | ConvertFrom-Json -ErrorAction Stop
            foreach ($rule in @($parsedVercelPl.headers)) {
                $src = [string]$rule.source
                if ($src -ne $RoutePath -and $src -ne '/(.*)') { continue }
                foreach ($hdr in @($rule.headers)) {
                    if (([string]$hdr.key).ToLowerInvariant() -eq 'access-control-allow-origin' -and ([string]$hdr.value).Trim() -eq '*') {
                        return $true
                    }
                }
            }
        } catch { }
        return $false
    }
    if ($hasUpdatesJsonEp -and -not (& $testVercelWildcardCors '/updates.json')) {
        & $add 'warn' 'product-updates-cors-missing' 'vercel.json' '@shipglows/astro-perf' 'updates.json endpoint present without Access-Control-Allow-Origin: * header in vercel.json (enable includeUpdatesCors: true)'
    }
    if ($hasRoadmapPkg -and -not $hasRoadmapJsonEp) {
        & $add 'warn' 'product-roadmap-registry-missing' 'src/pages/roadmap.json.*' '@shipglows/astro-roadmap' 'no roadmap.json endpoint under src/pages/; export one with createRoadmapJsonEndpoint()'
    }
    if ($hasRoadmapJsonEp -and -not (& $testVercelWildcardCors '/roadmap.json')) {
        & $add 'warn' 'product-roadmap-cors-missing' 'vercel.json' '@shipglows/astro-perf' 'roadmap.json endpoint present without Access-Control-Allow-Origin: * header in vercel.json (enable includeRoadmapCors: true)'
    }

    $parsePlList = {
        param([string]$Frontmatter, [string]$Field)
        $vals = New-Object Collections.Generic.List[string]
        $mInline = [regex]::Match($Frontmatter, ('(?m)^' + [regex]::Escape($Field) + '[ \t]*:[ \t]*\[([^\]]*)\]'))
        if ($mInline.Success) {
            foreach ($part in ($mInline.Groups[1].Value -split ',')) {
                $clean = $part.Trim().Trim("'`"")
                if ($clean -and $clean -ne 'null' -and $clean -ne '~') { $vals.Add($clean) }
            }
            return ,$vals
        }
        $mScalar = [regex]::Match($Frontmatter, ('(?m)^' + [regex]::Escape($Field) + '[ \t]*:[ \t]*(.*)$'))
        if ($mScalar.Success) {
            $rawVal = ($mScalar.Groups[1].Value -replace '[ \t]+#.*$', '').Trim()
            if ($rawVal -and $rawVal -ne '[]' -and $rawVal -ne 'null' -and $rawVal -ne '~') {
                $clean = $rawVal.Trim("'`"")
                if ($clean) { $vals.Add($clean) }
            } else {
                $after = $Frontmatter.Substring($mScalar.Index + $mScalar.Length)
                foreach ($line in ($after -split "`r?`n")) {
                    if ([string]::IsNullOrWhiteSpace($line)) { continue }
                    if ($line -match '^[ \t]*-[ \t]*(.+)$') {
                        $clean = ($Matches[1] -replace '[ \t]+#.*$', '').Trim().Trim("'`"")
                        if ($clean -and $clean -ne 'null' -and $clean -ne '~') { $vals.Add($clean) }
                    } else {
                        break
                    }
                }
            }
        }
        return ,$vals
    }

    $localeRank = {
        param([string]$FullName)
        $parent = Split-Path (Split-Path $FullName -Parent) -Leaf
        if ($parent -eq 'en') { return 0 }
        if ($parent -eq 'fr') { return 1 }
        return 2
    }
    $formatSemverRank = {
        param([string]$Version)
        $clean = ($Version.Trim().TrimStart('v', 'V') -split '[+-]', 2)[0]
        if ($clean -match '^(\d+)\.(\d+)\.(\d+)$') {
            return ('{0:D6}.{1:D6}.{2:D6}' -f [int]$Matches[1], [int]$Matches[2], [int]$Matches[3])
        }
        return '000000.000000.000000'
    }

    $updDir = Join-Path $root 'src\content\updates'
    $rmDir = Join-Path $root 'src\content\roadmap'
    $updIds = New-Object 'Collections.Generic.HashSet[string]'
    $rmIds = New-Object 'Collections.Generic.HashSet[string]'
    $updMeta = @{}
    $rmMeta = @{}
    if (Test-Path -LiteralPath $updDir -PathType Container) {
        $updFiles = @(Get-ChildItem -LiteralPath $updDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in @('.md','.mdx') -and -not $_.Name.StartsWith('_') } | Sort-Object { & $localeRank $_.FullName }, FullName)
        foreach ($f in $updFiles) {
            $id = $f.BaseName
            [void]$updIds.Add($id)
            $raw = [IO.File]::ReadAllText($f.FullName)
            $fmMatch = [regex]::Match($raw, '(?s)^---\r?\n(.*?)\r?\n---')
            $fm = if ($fmMatch.Success) { $fmMatch.Groups[1].Value } else { '' }
            $statusVal = 'published'
            $sm = [regex]::Match($fm, '(?m)^status[ \t]*:[ \t]*["'']?([^"''\s#]+)')
            if ($sm.Success) { $statusVal = $sm.Groups[1].Value.Trim().ToLowerInvariant() }
            $dateVal = ''
            $dm = [regex]::Match($fm, '(?m)^publishedAt[ \t]*:[ \t]*["'']?(\d{4}-\d{2}-\d{2})')
            if ($dm.Success) { $dateVal = $dm.Groups[1].Value }
            $verVal = ''
            $vm = [regex]::Match($fm, '(?m)^version[ \t]*:[ \t]*["'']?([^"''\s#]+)')
            if ($vm.Success) { $verVal = $vm.Groups[1].Value.Trim() }
            $tkVal = ''
            $tm = [regex]::Match($fm, '(?m)^translationKey[ \t]*:[ \t]*["'']?([^"''\s#]+)')
            if ($tm.Success) { $tkVal = $tm.Groups[1].Value.Trim(); [void]$updIds.Add($tkVal) }
            $relList = & $parsePlList $fm 'relatedRoadmap'
            if (-not $updMeta.ContainsKey($id)) {
                $updMeta[$id] = @{ status = $statusVal; date = $dateVal; version = $verVal; related = (New-Object 'Collections.Generic.HashSet[string]') }
            }
            foreach ($r in $relList) { [void]$updMeta[$id].related.Add($r) }
        }
    }
    if (Test-Path -LiteralPath $rmDir -PathType Container) {
        $rmFiles = @(Get-ChildItem -LiteralPath $rmDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in @('.md','.mdx') -and -not $_.Name.StartsWith('_') } | Sort-Object { & $localeRank $_.FullName }, FullName)
        foreach ($f in $rmFiles) {
            $id = $f.BaseName
            [void]$rmIds.Add($id)
            $raw = [IO.File]::ReadAllText($f.FullName)
            $fmMatch = [regex]::Match($raw, '(?s)^---\r?\n(.*?)\r?\n---')
            $fm = if ($fmMatch.Success) { $fmMatch.Groups[1].Value } else { '' }
            $statusVal = 'considering'
            $sm = [regex]::Match($fm, '(?m)^status[ \t]*:[ \t]*["'']?([^"''\s#]+)')
            if ($sm.Success) { $statusVal = $sm.Groups[1].Value.Trim().ToLowerInvariant() }
            $merged = [regex]::IsMatch($fm, '(?m)^mergedInto[ \t]*:[ \t]*(?!null\b|~(?:[ \t]|$)|["''](?:null|~)["''])\S+')
            $shippedList = & $parsePlList $fm 'shippedIn'
            if (-not $rmMeta.ContainsKey($id)) {
                $rmMeta[$id] = @{ status = $statusVal; merged = $merged; shippedIn = (New-Object 'Collections.Generic.HashSet[string]') }
            }
            foreach ($s in $shippedList) { [void]$rmMeta[$id].shippedIn.Add($s) }
        }
    }

    foreach ($rmId in @($rmMeta.Keys | Sort-Object)) {
        $entry = $rmMeta[$rmId]
        if ($entry.shippedIn.Count -eq 0 -and $entry.status -eq 'shipped' -and -not $entry.merged) {
            & $add 'warn' 'product-shipped-unlinked' "src/content/roadmap/*/$rmId.md" '@shipglows/astro-roadmap' "shipped roadmap item '$rmId' has no shippedIn update link"
        }
        foreach ($targetUpd in @($entry.shippedIn | Sort-Object)) {
            if (-not $updIds.Contains($targetUpd)) {
                & $add 'error' 'product-link-broken' "src/content/roadmap/*/$rmId.md" '@shipglows/astro-roadmap' "roadmap item '$rmId' references missing update '$targetUpd' in shippedIn"
            }
        }
    }
    foreach ($updId in @($updMeta.Keys | Sort-Object)) {
        if ($updMeta[$updId].status -eq 'draft') { continue }
        foreach ($targetRm in @($updMeta[$updId].related | Sort-Object)) {
            if (-not $rmIds.Contains($targetRm)) {
                & $add 'error' 'product-link-broken' "src/content/updates/*/$updId.md" '@shipglows/astro-updates' "update '$updId' references missing roadmap item '$targetRm' in relatedRoadmap"
            }
        }
    }

    $plManifestPath = Join-Path $ProjectRoot '.shipglows.product-updates.json'
    $pubspecPath = Join-Path $ProjectRoot 'app\pubspec.yaml'
    if ((Test-Path -LiteralPath $plManifestPath -PathType Leaf) -and (Test-Path -LiteralPath $pubspecPath -PathType Leaf)) {
        $pubspecText = [IO.File]::ReadAllText($pubspecPath)
        $hasAppUpdates = ($pubspecText -match '(?m)^[ \t]*(shipglows_updates|shipglows_product_lifecycle)[ \t]*:')
        if (-not $hasAppUpdates) {
            $appLibDir = Join-Path $ProjectRoot 'app\lib'
            if (Test-Path -LiteralPath $appLibDir -PathType Container) {
                foreach ($df in @(Get-ChildItem -LiteralPath $appLibDir -Recurse -File -Filter '*.dart' -ErrorAction SilentlyContinue)) {
                    $dt = [IO.File]::ReadAllText($df.FullName)
                    if ($dt -match 'package:(shipglows_updates|shipglows_product_lifecycle)/') {
                        $hasAppUpdates = $true
                        break
                    }
                }
            }
        }
        if (-not $hasAppUpdates) {
            & $add 'warn' 'product-app-updates-unwired' 'app/pubspec.yaml' 'shipglows_updates' 'product Flutter app does not reference shipglows_updates or shipglows_product_lifecycle'
        }
        $appVerMatch = [regex]::Match($pubspecText, '(?m)^\s*version\s*:\s*["'']?([^"''\s#]+)')
        if ($appVerMatch.Success) {
            $appVer = $appVerMatch.Groups[1].Value.Trim().TrimStart('v','V')
            $latestKey = ''
            $latestSiteVer = ''
            foreach ($updId in @($updMeta.Keys | Sort-Object)) {
                $ue = $updMeta[$updId]
                if ($ue.status -ne 'draft' -and $ue.version) {
                    $sortKey = "$($ue.date)|$(& $formatSemverRank $ue.version)|$($ue.version)|$updId"
                    if ($sortKey -ge $latestKey) {
                        $latestKey = $sortKey
                        $latestSiteVer = $ue.version.Trim().TrimStart('v','V')
                    }
                }
            }
            if ($latestSiteVer) {
                $verAligned = if (($appVer.Contains('+')) -and ($latestSiteVer.Contains('+'))) {
                    $appVer -eq $latestSiteVer
                } else {
                    ($appVer -split '\+', 2)[0] -eq ($latestSiteVer -split '\+', 2)[0]
                }
                if (-not $verAligned) {
                    & $add 'warn' 'product-version-drift' 'app/pubspec.yaml' 'shipglows_updates' "app version ($appVer) differs from latest published site update version ($latestSiteVer)"
                }
            }
        }
    }

    # 7. Late-2026 @astrojs/vercel runtime pinning & edge cache-isolation checks.
    $vercelDep = $Site.Dependencies | Where-Object { $_.Name -ceq '@astrojs/vercel' } | Select-Object -First 1
    if ($null -ne $vercelDep) {
        $vercelVer = Get-SgSemverTuple -Spec $vercelDep.Spec
        if ($null -ne $vercelVer -and $vercelVer.Major -ge 12) {
            $nodeEngine = ''
            if ($Site.Package.PSObject.Properties['engines'] -and $null -ne $Site.Package.engines -and $Site.Package.engines.PSObject.Properties['node'] -and $null -ne $Site.Package.engines.node) {
                $nodeEngine = ([string]$Site.Package.engines.node).Trim()
            }
            $isUnsupportedNode = $false
            if (-not [string]::IsNullOrWhiteSpace($nodeEngine)) {
                if ($nodeEngine -match '^(?:v)?(1\d|20)(?:\.|$|x)' -or $nodeEngine -match '^(?:>=|>|\^|~)\s*v?(1\d|20)(?:\.|$|x)' -or $nodeEngine -match '^v?22\.([0-9]|1[0-9]|2[01])(?:\.|$|x)') {
                    $isUnsupportedNode = $true
                }
            }
            if ($isUnsupportedNode) {
                & $add 'error' 'vercel-node-version-unsupported' 'package.json' '@astrojs/vercel' "engines.node ('$nodeEngine') targets deprecated/unsupported Node; Astro 7.4+ requires >=22.22.0 and @astrojs/vercel 12+ drops Node 20 (pin e.g. '24.x')"
            } elseif ([string]::IsNullOrWhiteSpace($nodeEngine) -or $nodeEngine -match '^\s*(\*|latest|x)\s*$' -or ($nodeEngine -match '^\s*(>=|>|\^)' -and $nodeEngine -notmatch '<')) {
                & $add 'warn' 'vercel-node-engine-unpinned' 'package.json' '@astrojs/vercel' "@astrojs/vercel 12.x defaults to nodejs26.x when engines.node is omitted or open-ended; pin an explicit major line (e.g. '24.x')"
            }
        }
        if ($null -ne $vercelVer -and ($vercelVer.Major -lt 12 -or ($vercelVer.Major -eq 12 -and $vercelVer.Minor -eq 0 -and $vercelVer.Patch -lt 2))) {
            if ($astroConfigNoComments -match '(\bedgeMiddleware\s*:\s*true\b|\bmiddlewareMode\s*:\s*[''"]edge[''"])' -and $astroConfigNoComments -match '\bcacheVercel\s*\(') {
                & $add 'error' 'vercel-edge-cache-isolation' $astroConfigName '@astrojs/vercel' 'combining edgeMiddleware with cacheVercel() on @astrojs/vercel < 12.0.2 shares one cache entry across routes; upgrade to @astrojs/vercel >= 12.0.3'
            }
        }
    }

    return ,$findings
}

function Get-SgSha256Hex([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $hash = $sha.ComputeHash($Bytes)
        return ([BitConverter]::ToString($hash).Replace('-', '').ToLowerInvariant())
    } finally {
        $sha.Dispose()
    }
}

function Test-SgIconConfined([string]$RootFull, [string]$CandidatePath) {
    # Returns @{ Exists = bool; Valid = bool; FullPath = string; Reason = string }
    $rootPrefix = $RootFull.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    if (-not (Test-Path -LiteralPath $CandidatePath)) {
        try {
            $item = Get-Item -LiteralPath $CandidatePath -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'broken symlink' }
            }
        } catch { }
        return @{ Exists = $false; Valid = $false; FullPath = ''; Reason = '' }
    }
    try {
        $item = Get-Item -LiteralPath $CandidatePath -Force -ErrorAction Stop
    } catch {
        return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'unreadable path' }
    }
    $resolved = [IO.Path]::GetFullPath($item.FullName)
    $current = $item
    $depth = 0
    while ($current.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        $depth += 1
        if ($depth -gt 8) {
            return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'symlink loop' }
        }
        $target = $null
        if ($current.PSObject.Properties['LinkTarget'] -and $current.LinkTarget) {
            $target = [string]$current.LinkTarget
        } elseif ($current.PSObject.Properties['Target'] -and $current.Target) {
            $rawT = $current.Target
            $target = if ($rawT -is [Array]) { [string]$rawT[0] } else { [string]$rawT }
        }
        if ([string]::IsNullOrWhiteSpace($target)) {
            return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'unresolved symlink' }
        }
        if (-not [IO.Path]::IsPathRooted($target)) {
            $target = Join-Path (Split-Path -Parent $current.FullName) $target
        }
        $resolved = [IO.Path]::GetFullPath($target)
        if (-not ($resolved.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase) -or $resolved -ieq $RootFull.TrimEnd('\', '/'))) {
            return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'symlink escapes repository root' }
        }
        if (-not (Test-Path -LiteralPath $resolved)) {
            return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'broken symlink' }
        }
        $current = Get-Item -LiteralPath $resolved -Force -ErrorAction Stop
    }
    if (-not ($resolved.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase) -or $resolved -ieq $RootFull.TrimEnd('\', '/'))) {
        return @{ Exists = $true; Valid = $false; FullPath = ''; Reason = 'path escapes repository root' }
    }
    if ($current.PSIsContainer) {
        return @{ Exists = $false; Valid = $false; FullPath = ''; Reason = '' }
    }
    return @{ Exists = $true; Valid = $true; FullPath = $resolved; Reason = '' }
}

function Test-SgIconBytesValid([byte[]]$Bytes, [string]$RelPath) {
    $maxBytes = 512 * 1024
    $maxSvgBytes = 256 * 1024
    if ($Bytes.Length -le 0) { return @{ Ok = $false; Reason = 'empty file' } }
    if ($Bytes.Length -gt $maxBytes) { return @{ Ok = $false; Reason = "file exceeds $maxBytes bytes" } }
    # PNG
    if ($Bytes.Length -ge 8 -and $Bytes[0] -eq 0x89 -and $Bytes[1] -eq 0x50 -and $Bytes[2] -eq 0x4E -and $Bytes[3] -eq 0x47 -and $Bytes[4] -eq 0x0D -and $Bytes[5] -eq 0x0A -and $Bytes[6] -eq 0x1A -and $Bytes[7] -eq 0x0A) {
        return @{ Ok = $true; Reason = '' }
    }
    # WebP
    if ($Bytes.Length -ge 12 -and $Bytes[0] -eq 0x52 -and $Bytes[1] -eq 0x49 -and $Bytes[2] -eq 0x46 -and $Bytes[3] -eq 0x46 -and $Bytes[8] -eq 0x57 -and $Bytes[9] -eq 0x45 -and $Bytes[10] -eq 0x42 -and $Bytes[11] -eq 0x50) {
        return @{ Ok = $true; Reason = '' }
    }
    # JPEG
    if ($Bytes.Length -ge 3 -and $Bytes[0] -eq 0xFF -and $Bytes[1] -eq 0xD8 -and $Bytes[2] -eq 0xFF) {
        return @{ Ok = $true; Reason = '' }
    }
    # GIF
    if ($Bytes.Length -ge 6) {
        $gifHdr = [Text.Encoding]::ASCII.GetString($Bytes, 0, 6)
        if ($gifHdr -ceq 'GIF87a' -or $gifHdr -ceq 'GIF89a') { return @{ Ok = $true; Reason = '' } }
    }
    # ICO
    if ($Bytes.Length -ge 6 -and $Bytes[0] -eq 0x00 -and $Bytes[1] -eq 0x00 -and $Bytes[2] -eq 0x01 -and $Bytes[3] -eq 0x00) {
        return @{ Ok = $true; Reason = '' }
    }
    # Safe SVG
    if ($Bytes.Length -le $maxSvgBytes -and [Array]::IndexOf($Bytes, [byte]0) -lt 0) {
        try {
            $svgText = [Text.UTF8Encoding]::new($false, $true).GetString($Bytes)
            if ($svgText -match '(?i)<svg[\s>]' -and $svgText -notmatch '(?i)<script\b|<foreignObject\b|javascript\s*:') {
                return @{ Ok = $true; Reason = '' }
            }
        } catch { }
    }
    if ($RelPath -match '(?i)\.svg$') {
        if ($Bytes.Length -gt $maxSvgBytes) { return @{ Ok = $false; Reason = "SVG exceeds $maxSvgBytes bytes" } }
        return @{ Ok = $false; Reason = 'unsafe or invalid SVG' }
    }
    return @{ Ok = $false; Reason = 'unrecognized or invalid icon format' }
}

function Get-SgStackFaviconChecks([string]$ProjectRoot) {
    # Read-only canonical favicon & Flutter/Vite stock placeholder checks across all project surfaces.
    # Mirror verbatim from shipglows_app/runner/src/projects/projectFavicon.ts and skills/references/project-favicon-contract.md.
    $stockPlaceholders = @{
        '7ab2525f4b86b65d3e4c70358a17e5a1aaf6f437f99cbcc046dad73d59bb9015' = 'Flutter web/favicon.png'
        '3dce99077602f70421c1c6b2a240bc9b83d64d86681d45f2154143310c980be3' = 'Flutter web/icons/Icon-192.png'
        'baccb205ae45f0b421be1657259b4943ac40c95094ab877f3bcbe12cd544dcbe' = 'Flutter web/icons/Icon-512.png'
        'd2c842e22a9f4ec9d996b23373a905c88d9a203b220c5c151885ad621f974b5c' = 'Flutter Icon-maskable-192.png'
        '6aee06cdcab6b2aef74b1734c4778f4421d2da100b0ff9e52b21b55240202929' = 'Flutter Icon-maskable-512.png'
        '3c34e1f298d0c9ea3455d46db6b7759c8211a49e9ec6e44b635fc5c87dfb4180' = 'Flutter Android xxxhdpi ic_launcher.png'
        '4d470bf22d5c17d84edc5f82516d1ba8a1c09559cd761cefb792f86d9f52b540' = 'Flutter Android xxhdpi ic_launcher.png'
        'e14aa40904929bf313fded22cf7e7ffcbf1d1aac4263b5ef1be8bfce650397aa' = 'Flutter Android xhdpi ic_launcher.png'
        '319d34f9202e5755eca5b5682e99f72ab79f7e119684a59e3c5f6513a1ca86b2' = 'Vite stock logo.png'
    }
    $canonicalMasters = @(
        'shipglows_data/branding/assets/logo/favicon.svg',
        'shipglows_data/branding/assets/logo/app-icon.png'
    )
    $legacyMasters = @('shipglows_data/branding/assets/logo/icone-app.png')

    $rootFull = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/')
    $findings = New-Object Collections.Generic.List[object]
    $inspected = @{}
    $reported = @{}

    $addFinding = {
        param([string]$Surface, [string]$Severity, [string]$Code, [string]$Path, [string]$Message)
        $findings.Add([ordered]@{ surface = $Surface; severity = $Severity; code = $Code; path = $Path; package = 'sg-design'; message = $Message })
    }

    $inspectOnce = {
        param([string]$RelPath)
        $norm = $RelPath.Replace('\', '/').TrimStart('/')
        if ($inspected.ContainsKey($norm)) { return $inspected[$norm] }
        $fullCandidate = Join-Path $rootFull ($norm -replace '/', '\')
        $check = Test-SgIconConfined -RootFull $rootFull -CandidatePath $fullCandidate
        if (-not $check.Exists) {
            $inspected[$norm] = $null
            return $null
        }
        if (-not $check.Valid) {
            $res = @{ Kind = 'invalid'; Reason = $check.Reason; Label = '' }
            $inspected[$norm] = $res
            return $res
        }
        try {
            $bytes = [IO.File]::ReadAllBytes($check.FullPath)
        } catch {
            $res = @{ Kind = 'invalid'; Reason = 'read error'; Label = '' }
            $inspected[$norm] = $res
            return $res
        }
        if ($bytes.Length -le 0) {
            $res = @{ Kind = 'invalid'; Reason = 'empty file'; Label = '' }
            $inspected[$norm] = $res
            return $res
        }
        if ($bytes.Length -le 512 * 1024) {
            $sha = Get-SgSha256Hex -Bytes $bytes
            if ($stockPlaceholders.ContainsKey($sha)) {
                $res = @{ Kind = 'stock_placeholder'; Reason = ''; Label = [string]$stockPlaceholders[$sha] }
                $inspected[$norm] = $res
                return $res
            }
        }
        $fmt = Test-SgIconBytesValid -Bytes $bytes -RelPath $norm
        if (-not $fmt.Ok) {
            $res = @{ Kind = 'invalid'; Reason = [string]$fmt.Reason; Label = '' }
            $inspected[$norm] = $res
            return $res
        }
        $res = @{ Kind = 'valid'; Reason = ''; Label = '' }
        $inspected[$norm] = $res
        return $res
    }

    # Discover UI surfaces (root, first-level dirs, and extensions/*).
    $skipped = @('node_modules', 'build', 'dist', '.output', 'target', 'vendor', 'third_party', 'public', 'shipglows_data')
    $surfaceDirs = New-Object Collections.Generic.List[object]
    $surfaceDirs.Add(@{ Rel = '.'; Path = $rootFull })
    foreach ($child in @(Get-ChildItem -LiteralPath $rootFull -Directory -Force -ErrorAction SilentlyContinue | Sort-Object Name)) {
        if ($child.Name -match '^\.' -or $skipped -contains $child.Name -or ($child.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
        $surfaceDirs.Add(@{ Rel = $child.Name; Path = $child.FullName })
        if ($child.Name -ieq 'extensions') {
            foreach ($sub in @(Get-ChildItem -LiteralPath $child.FullName -Directory -Force -ErrorAction SilentlyContinue | Sort-Object Name)) {
                if ($sub.Name -match '^\.' -or $skipped -contains $sub.Name -or ($sub.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
                $surfaceDirs.Add(@{ Rel = ($child.Name + '/' + $sub.Name); Path = $sub.FullName })
            }
        }
    }

    $uiSurfaces = New-Object Collections.Generic.List[object]
    foreach ($dir in $surfaceDirs) {
        $dPath = [string]$dir.Path
        $dRel = [string]$dir.Rel
        $pkgText = Read-SgStackFileText (Join-Path $dPath 'package.json')
        $deps = @()
        $pkgName = ''
        if ($pkgText) {
            try {
                $pkg = $pkgText | ConvertFrom-Json
                if ($null -ne $pkg) {
                    if ($pkg.PSObject.Properties['name']) { $pkgName = [string]$pkg.name }
                    foreach ($sec in 'dependencies', 'devDependencies', 'optionalDependencies') {
                        if ($pkg.PSObject.Properties[$sec] -and $pkg.$sec) {
                            $deps += @($pkg.$sec.PSObject.Properties | ForEach-Object { $_.Name })
                        }
                    }
                }
            } catch { }
        }
        if (($deps -contains 'astro') -and -not $pkgName.StartsWith('@shipglows/astro-')) {
            $uiSurfaces.Add(@{ Kind = 'astro'; Rel = $dRel })
        }
        $pubspecText = Read-SgStackFileText (Join-Path $dPath 'pubspec.yaml')
        if ($pubspecText -and $pubspecText -match '(?m)^\s*(?:sdk\s*:\s*flutter|flutter\s*:)') {
            $uiSurfaces.Add(@{ Kind = 'flutter'; Rel = $dRel })
        }
        if ((Test-SgStackPath $dPath 'src-tauri\Cargo.toml' 'Leaf') -or (Test-SgStackPath $dPath 'src-tauri\tauri.conf.json' 'Leaf')) {
            $uiSurfaces.Add(@{ Kind = 'tauri'; Rel = $dRel })
        }
        $isExt = ($deps -contains 'wxt') -or ($deps -contains '@crxjs/vite-plugin')
        if (-not $isExt) {
            $mfText = Read-SgStackFileText (Join-Path $dPath 'manifest.json')
            if ($mfText) {
                try {
                    $mf = $mfText | ConvertFrom-Json
                    if ($mf -is [pscustomobject] -and $mf.PSObject.Properties['manifest_version']) { $isExt = $true }
                } catch { }
            }
        }
        if ($isExt) {
            $uiSurfaces.Add(@{ Kind = 'extension'; Rel = $dRel })
        }
    }

    # 1. Inspect master icons.
    $canonicalValid = New-Object Collections.Generic.List[string]
    $legacyValid = New-Object Collections.Generic.List[string]
    foreach ($rel in $canonicalMasters) {
        $res = & $inspectOnce $rel
        if ($null -eq $res) { continue }
        if ($res.Kind -eq 'valid') { $canonicalValid.Add($rel) }
        elseif ($res.Kind -eq 'stock_placeholder') {
            $reported[$rel] = $true
            & $addFinding 'master' 'error' 'favicon-stock-placeholder' $rel "Stock template placeholder icon detected ($($res.Label)). Replace with real brand icon."
        } else {
            $reported[$rel] = $true
            & $addFinding 'master' 'error' 'favicon-invalid' $rel "Invalid master favicon ($($res.Reason))."
        }
    }
    foreach ($rel in $legacyMasters) {
        $res = & $inspectOnce $rel
        if ($null -eq $res) { continue }
        if ($res.Kind -eq 'valid') { $legacyValid.Add($rel) }
        elseif ($res.Kind -eq 'stock_placeholder') {
            $reported[$rel] = $true
            & $addFinding 'master' 'error' 'favicon-stock-placeholder' $rel "Stock template placeholder icon detected ($($res.Label)). Replace with real brand icon."
        } else {
            $reported[$rel] = $true
            & $addFinding 'master' 'error' 'favicon-invalid' $rel "Invalid legacy master favicon ($($res.Reason))."
        }
    }
    $hasMaster = ($canonicalValid.Count -gt 0 -or $legacyValid.Count -gt 0)
    if ($legacyValid.Count -gt 0 -and $canonicalValid.Count -eq 0) {
        & $addFinding 'master' 'info' 'favicon-master-legacy-name' $legacyValid[0] "Legacy master icon name 'icone-app.png' is tolerated; prefer 'shipglows_data/branding/assets/logo/favicon.svg' or 'app-icon.png'."
    }

    # 2. Candidate lists per surface kind.
    $candidatesByKind = @{
        astro = @('public/favicon.svg', 'public/favicon.png', 'public/favicon-64x64.png', 'public/favicon-32x32.png', 'public/icon-192.png', 'public/apple-touch-icon.png', 'public/favicon.ico', 'public/logo-512.png', 'public/logo.png')
        flutter = @('web/favicon.svg', 'web/favicon.png', 'web/favicon.ico', 'web/icons/Icon-192.png', 'web/icons/Icon-512.png', 'web/icons/Icon-maskable-192.png', 'web/icons/Icon-maskable-512.png', 'android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png', 'android/app/src/main/res/mipmap-xxhdpi/ic_launcher.png', 'android/app/src/main/res/mipmap-xhdpi/ic_launcher.png', 'android/app/src/main/res/mipmap-hdpi/ic_launcher.png', 'android/app/src/main/res/mipmap-mdpi/ic_launcher.png', 'windows/runner/resources/app_icon.ico', 'assets/icon.png', 'assets/favicon.png', 'assets/images/logo.png')
        tauri = @('src-tauri/icons/icon.png', 'src-tauri/icons/128x128.png', 'src-tauri/icons/icon.ico')
        extension = @('public/icons/icon-128.png', 'public/icons/icon-48.png', 'public/icons/icon-32.png', 'public/icons/icon-16.png', 'public/icons/icon128.png', 'public/icons/icon48.png', 'public/icon-128.png', 'public/favicon.svg', 'public/brand/logo-mark.svg', 'src/assets/logo.png')
    }
    $rootExtras = @('public/favicon.svg', 'public/favicon.png', 'public/favicon.ico', 'public/apple-touch-icon.png', 'public/logo.png', 'favicon.svg', 'favicon.png', 'favicon.ico', 'logo.svg', 'logo.png')

    $validSurfaceIcons = New-Object Collections.Generic.List[string]
    $validBySurface = @{}
    foreach ($surf in $uiSurfaces) {
        $key = "$($surf.Kind):$($surf.Rel)"
        $validHere = New-Object Collections.Generic.List[string]
        foreach ($cand in $candidatesByKind[[string]$surf.Kind]) {
            $rel = if ($surf.Rel -eq '.') { $cand } else { "$($surf.Rel)/$cand" }
            $res = & $inspectOnce $rel
            if ($null -eq $res) { continue }
            if ($res.Kind -eq 'valid') {
                $validHere.Add($rel)
                if (-not $validSurfaceIcons.Contains($rel)) { $validSurfaceIcons.Add($rel) }
            } elseif ($res.Kind -eq 'stock_placeholder' -and -not $reported.ContainsKey($rel)) {
                $reported[$rel] = $true
                & $addFinding ([string]$surf.Rel) 'error' 'favicon-stock-placeholder' $rel "Stock template placeholder icon detected ($($res.Label)). Replace with real brand icon."
            } elseif ($res.Kind -eq 'invalid' -and -not $reported.ContainsKey($rel)) {
                $reported[$rel] = $true
                & $addFinding ([string]$surf.Rel) 'error' 'favicon-invalid' $rel "Invalid favicon file ($($res.Reason))."
            }
        }
        $validBySurface[$key] = $validHere
    }

    foreach ($cand in $rootExtras) {
        $res = & $inspectOnce $cand
        if ($null -eq $res) { continue }
        if ($res.Kind -eq 'valid') {
            if (-not $validSurfaceIcons.Contains($cand)) { $validSurfaceIcons.Add($cand) }
        } elseif ($res.Kind -eq 'stock_placeholder' -and -not $reported.ContainsKey($cand)) {
            $reported[$cand] = $true
            & $addFinding '.' 'error' 'favicon-stock-placeholder' $cand "Stock template placeholder icon detected ($($res.Label)). Replace with real brand icon."
        } elseif ($res.Kind -eq 'invalid' -and -not $reported.ContainsKey($cand)) {
            $reported[$cand] = $true
            & $addFinding '.' 'error' 'favicon-invalid' $cand "Invalid favicon file ($($res.Reason))."
        }
    }

    $hasReal = ($hasMaster -or $validSurfaceIcons.Count -gt 0)
    if ($uiSurfaces.Count -gt 0) {
        if (-not $hasReal) {
            & $addFinding '.' 'error' 'favicon-missing' $canonicalMasters[0] 'No real brand favicon found (neither canonical master under shipglows_data/branding/assets/logo/ nor any valid UI surface icon).'
        }
        foreach ($surf in $uiSurfaces) {
            $key = "$($surf.Kind):$($surf.Rel)"
            $validHere = $validBySurface[$key]
            if ($validHere.Count -eq 0) {
                & $addFinding ([string]$surf.Rel) 'error' 'favicon-surface-missing' ([string]$surf.Rel) "$($surf.Kind) surface '$($surf.Rel)' has no valid real brand favicon."
            } elseif ($surf.Kind -eq 'astro') {
                $pSvg = if ($surf.Rel -eq '.') { 'public/favicon.svg' } else { "$($surf.Rel)/public/favicon.svg" }
                $pPng = if ($surf.Rel -eq '.') { 'public/favicon.png' } else { "$($surf.Rel)/public/favicon.png" }
                if ($validHere.Contains($pSvg) -or $validHere.Contains($pPng)) {
                    $missingComp = @()
                    foreach ($c in 'public/apple-touch-icon.png', 'public/favicon.ico') {
                        $cp = if ($surf.Rel -eq '.') { $c } else { "$($surf.Rel)/$c" }
                        if (-not $validHere.Contains($cp)) { $missingComp += $c }
                    }
                    if ($missingComp.Count -gt 0) {
                        $firstMissing = if ($surf.Rel -eq '.') { $missingComp[0] } else { "$($surf.Rel)/$($missingComp[0])" }
                        & $addFinding ([string]$surf.Rel) 'info' 'favicon-astro-incomplete' $firstMissing ("Astro surface is missing companion icon(s): " + ($missingComp -join ', ') + '.')
                    }
                }
            }
        }
        if ($validSurfaceIcons.Count -gt 0 -and -not $hasMaster) {
            & $addFinding 'master' 'warn' 'favicon-master-missing' $canonicalMasters[0] 'Real surface favicon exists, but canonical master copy is missing under shipglows_data/branding/assets/logo/favicon.svg (or app-icon.png).'
        }
    } elseif (-not $hasMaster) {
        & $addFinding 'master' 'info' 'favicon-master-missing-non-public' $canonicalMasters[0] 'Repository has no public UI surface; optional master icon is absent under shipglows_data/branding/assets/logo/ (do not create a fake public/ folder).'
    }

    return ,$findings
}

function Get-SgStackFlutterChecks([string]$ProjectRoot) {
    # Read-only Flutter 3.47 -> 3.50 guardrail checks across Flutter surface roots.
    $findings = New-Object Collections.Generic.List[object]
    foreach ($surface in @(Get-SgStackSurfaceRoots -Root $ProjectRoot)) {
        $pubspecPath = Join-Path $surface 'pubspec.yaml'
        $pubspecText = Read-SgStackFileText $pubspecPath
        if (-not $pubspecText -or $pubspecText -notmatch '(?m)^\s*sdk\s*:\s*flutter\s*$') { continue }

        $surfaceName = Get-SgStackRelative -Root $ProjectRoot -Path $surface
        if (-not $surfaceName) { $surfaceName = '.' }
        $add = {
            param($Severity, $Code, $Path, $Package, $Message)
            $findings.Add([ordered]@{ surface = $surfaceName; severity = $Severity; code = $Code; path = $Path; package = $Package; message = $Message })
        }

        $deps = @{}
        $inDeps = $false
        foreach ($line in ($pubspecText -split "\r?\n")) {
            if ($line -match '^dependencies\s*:\s*(?:#.*)?$') { $inDeps = $true; continue }
            if ($inDeps -and $line -match '^[A-Za-z0-9_-]+\s*:') { $inDeps = $false; continue }
            if ($inDeps -and $line -match '^  ([A-Za-z0-9_]+)\s*:\s*(.*)$') {
                $depName = $Matches[1]
                $rawVal = ($Matches[2] -replace '\s+#.*$', '').Trim().Trim("'", '"')
                $deps[$depName] = $rawVal
            }
        }

        $hasMaterialUi = $deps.ContainsKey('material_ui')
        $hasRiverpodDep = ($deps.ContainsKey('riverpod') -or $deps.ContainsKey('flutter_riverpod') -or $deps.ContainsKey('hooks_riverpod') -or $deps.ContainsKey('riverpod_annotation'))
        $libDir = Join-Path $surface 'lib'
        $dartFiles = @()
        if (Test-Path -LiteralPath $libDir -PathType Container) {
            $dartFiles = @(Get-ChildItem -LiteralPath $libDir -Recurse -File -Filter '*.dart' -Force -ErrorAction SilentlyContinue | Where-Object {
                $_.FullName -notmatch '[\\/](?:build|\.dart_tool)[\\/]' -and $_.Name -notmatch '\.(?:g|freezed|mocks)\.dart$'
            })
        }

        $usesLegacyMaterial = $false
        $ambiguousL10nFile = ''
        $semanticsHeaderFile = ''
        $semanticsHeaderCount = 0
        $ignoringSemanticsFile = ''
        $ignoringSemanticsCount = 0
        $textScaleFactorFile = ''
        $textScaleFactorCount = 0
        $clampedTextScalingFile = ''
        $clampedTextScalingCount = 0
        $willPopScopeFile = ''
        $willPopScopeCount = 0
        $valueOrNullFile = ''
        $valueOrNullCount = 0
        $legacyJsInteropFile = ''
        $legacyJsInteropCount = 0

        foreach ($df in $dartFiles) {
            $rawDart = Read-SgStackFileText $df.FullName
            if (-not $rawDart) { continue }
            $scannedDart = ConvertTo-SgScannedCode -Text $rawDart
            $cleanDart = $scannedDart.CommentsStripped
            $codeOnly = $scannedDart.CodeOnly
            $relDart = Get-SgStackRelative -Root $surface -Path $df.FullName
            $hasRiverpodCtx = $hasRiverpodDep -or ($cleanDart -cmatch 'import\s+[''"]package:(?:riverpod|flutter_riverpod|hooks_riverpod)/')

            if (-not $usesLegacyMaterial -and $cleanDart -cmatch 'import\s+[''"]package:flutter/material\.dart[''"]') {
                $usesLegacyMaterial = $true
            }
            if ($hasMaterialUi -and -not $ambiguousL10nFile) {
                foreach ($m in [regex]::Matches($cleanDart, '(?s)import\s+[''"]package:flutter_localizations/flutter_localizations\.dart[''"][^;]*;')) {
                    if ($m.Value -cnotmatch '\bshow\b[^;]*\bGlobalWidgetsLocalizations\b') {
                        $ambiguousL10nFile = $relDart
                        break
                    }
                }
            }
            if ($codeOnly -cmatch '(?s)\bSemantics\s*\([^;{}]{0,400}\bheader\s*:\s*true\b') {
                $semanticsHeaderCount += 1
                if (-not $semanticsHeaderFile) { $semanticsHeaderFile = $relDart }
            }
            if ($codeOnly -cmatch '\bignoringSemantics\s*:') {
                $ignoringSemanticsCount += 1
                if (-not $ignoringSemanticsFile) { $ignoringSemanticsFile = $relDart }
            }
            if ($codeOnly -cmatch '\btextScaleFactor(?:Of)?\b') {
                $textScaleFactorCount += 1
                if (-not $textScaleFactorFile) { $textScaleFactorFile = $relDart }
            }
            if ($codeOnly -cmatch '\bwithClampedTextScaling\b') {
                $clampedTextScalingCount += 1
                if (-not $clampedTextScalingFile) { $clampedTextScalingFile = $relDart }
            }
            if ($codeOnly -cmatch '\bWillPopScope\b') {
                $willPopScopeCount += 1
                if (-not $willPopScopeFile) { $willPopScopeFile = $relDart }
            }
            if ($hasRiverpodCtx -and $codeOnly -cmatch '\.valueOrNull\b') {
                $valueOrNullCount += 1
                if (-not $valueOrNullFile) { $valueOrNullFile = $relDart }
            }
            if ($cleanDart -cmatch '(?:import|export)\s+[''"](?:dart:(?:html|js|js_util)|package:js(?:/[^''"]*)?)[''"]') {
                $legacyJsInteropCount += 1
                if (-not $legacyJsInteropFile) { $legacyJsInteropFile = $relDart }
            }
        }

        if (-not $hasMaterialUi -and ($usesLegacyMaterial -or $dartFiles.Count -eq 0)) {
            $triggered = New-Object Collections.Generic.List[string]
            if ($deps.ContainsKey('go_router')) {
                $grVer = Get-SgSemverTuple -Spec ([string]$deps['go_router'])
                if ($null -ne $grVer -and $grVer.Major -ge 18) { $triggered.Add("go_router $($deps['go_router'])") }
            }
            if ($deps.ContainsKey('flutter_riverpod')) {
                $rpVer = Get-SgSemverTuple -Spec ([string]$deps['flutter_riverpod'])
                if ($null -ne $rpVer -and ($rpVer.Major -gt 3 -or ($rpVer.Major -eq 3 -and $rpVer.Minor -ge 5))) {
                    $triggered.Add("flutter_riverpod $($deps['flutter_riverpod'])")
                }
            }
            if ($triggered.Count -gt 0) {
                & $add 'warn' 'flutter-material-ui-dependency-mismatch' 'pubspec.yaml' 'flutter' ("unmigrated app (no material_ui dependency) pins " + ($triggered -join ', ') + "; verify MaterialLocalizations, theme, and ancestor compatibility for the 3.47 -> 3.50 standalone material_ui transition")
            }
        }
        if ($ambiguousL10nFile) {
            & $add 'warn' 'flutter-localizations-ambiguous-import' $ambiguousL10nFile 'flutter' "material_ui app imports package:flutter_localizations/flutter_localizations.dart without 'show GlobalWidgetsLocalizations'; restrict the import to avoid ambiguous_import"
        }
        if ($semanticsHeaderCount -gt 0) {
            & $add 'warn' 'flutter-semantics-header-deprecated' $semanticsHeaderFile 'flutter' "Semantics(header: true) in $semanticsHeaderCount file(s) is a no-op on iOS/Android since Flutter 3.47; use Semantics(headingLevel: 1..6)"
        }
        if ($ignoringSemanticsCount -gt 0) {
            & $add 'error' 'flutter-ignoring-semantics-removed' $ignoringSemanticsFile 'flutter' "ignoringSemantics in $ignoringSemanticsCount file(s) is removed in Flutter 3.50; use ExcludeSemantics or SemanticsRole instead"
        }
        if ($textScaleFactorCount -gt 0) {
            & $add 'warn' 'flutter-text-scale-factor-deprecated' $textScaleFactorFile 'flutter' "textScaleFactor/textScaleFactorOf in $textScaleFactorCount file(s) is deprecated; use MediaQuery.textScalerOf(context)"
        }
        if ($clampedTextScalingCount -gt 0) {
            & $add 'warn' 'flutter-clamped-text-scaling' $clampedTextScalingFile 'flutter' "withClampedTextScaling in $clampedTextScalingCount file(s) clamps text scaling; let labels wrap and adapt layout"
        }
        if ($willPopScopeCount -gt 0) {
            & $add 'error' 'flutter-will-pop-scope-removed' $willPopScopeFile 'flutter' "WillPopScope in $willPopScopeCount file(s) is removed; migrate to PopScope(canPop, onPopInvokedWithResult)"
        }
        if ($valueOrNullCount -gt 0) {
            & $add 'error' 'flutter-async-value-or-null-removed' $valueOrNullFile 'flutter' "AsyncValue.valueOrNull in $valueOrNullCount file(s) is removed in Riverpod 3; use .value or exhaustive switch"
        }
        if ($legacyJsInteropCount -gt 0) {
            & $add 'error' 'flutter-legacy-js-interop' $legacyJsInteropFile 'flutter' "deprecated web JS interop (dart:html / dart:js / dart:js_util / package:js) in $legacyJsInteropCount file(s); migrate to dart:js_interop and package:web (--no-deprecated-js-interop)"
        }
    }
    return ,$findings
}

function Get-SgStackConvexChecks([string]$ProjectRoot) {
    # Read-only Convex 1.52+ guardrail checks across Convex surface roots.
    $findings = New-Object Collections.Generic.List[object]
    $eslintConfigNames = @('eslint.config.js', 'eslint.config.mjs', 'eslint.config.cjs', 'eslint.config.ts', 'eslint.config.mts', '.eslintrc', '.eslintrc.js', '.eslintrc.cjs', '.eslintrc.json', '.eslintrc.yml', '.eslintrc.yaml')

    foreach ($surface in @(Get-SgStackSurfaceRoots -Root $ProjectRoot)) {
        $pkgPath = Join-Path $surface 'package.json'
        $pkgText = Read-SgStackFileText $pkgPath
        $pkg = $null
        $deps = New-Object Collections.Generic.List[object]
        $depNames = @()
        $pkgName = ''
        if ($pkgText) {
            try { $pkg = $pkgText | ConvertFrom-Json } catch { $pkg = $null }
            if ($null -ne $pkg) {
                if ($pkg.PSObject.Properties['name'] -and $null -ne $pkg.name) { $pkgName = [string]$pkg.name }
                if ($pkgName.StartsWith('@shipglows/astro-')) { continue }
                $deps = Get-SgStackDependencies -Package $pkg
                $depNames = @($deps | ForEach-Object { [string]$_.Name })
            }
        }
        $convexDep = $deps | Where-Object { $_.Name -ceq 'convex' } | Select-Object -First 1
        $hasConvexDir = Test-SgStackPath $surface 'convex' 'Container'
        $hasConvexJson = Test-SgStackPath $surface 'convex.json' 'Leaf'
        if (-not ($hasConvexDir -or $hasConvexJson -or $null -ne $convexDep)) { continue }

        $surfaceName = Get-SgStackRelative -Root $ProjectRoot -Path $surface
        if (-not $surfaceName) { $surfaceName = '.' }
        $add = {
            param($Severity, $Code, $Path, $Package, $Message)
            $findings.Add([ordered]@{ surface = $surfaceName; severity = $Severity; code = $Code; path = $Path; package = $Package; message = $Message })
        }

        if ($null -ne $convexDep) {
            $cvVer = Get-SgSemverTuple -Spec $convexDep.Spec
            if ($null -ne $cvVer) {
                if ($cvVer.Major -lt 1 -or ($cvVer.Major -eq 1 -and $cvVer.Minor -lt 51) -or ($cvVer.Major -eq 1 -and $cvVer.Minor -eq 51 -and $cvVer.Patch -lt 2)) {
                    & $add 'error' 'convex-version-below-1-52' 'package.json' 'convex' "convex ($($convexDep.Spec)) is below 1.51.2 and misses MCP production safety guards and local workspace:/link:/portal: bundling fix; upgrade to convex >= 1.52.0"
                } elseif ($cvVer.Major -eq 1 -and $cvVer.Minor -eq 51) {
                    & $add 'warn' 'convex-version-below-1-52' 'package.json' 'convex' "convex ($($convexDep.Spec)) is below 1.52.0; upgrade to >= 1.52.0 for standalone signJwt, v.function() env vars, and non-zero CLI exit on push failure"
                }
            }
        }

        $convexDir = Join-Path $surface 'convex'
        if (Test-Path -LiteralPath $convexDir -PathType Container) {
            $signJwtHits = 0
            $firstSignJwtFile = ''
            $convexFiles = @(Get-ChildItem -LiteralPath $convexDir -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object {
                $_.Extension -in @('.ts', '.js', '.mts', '.cts') -and $_.FullName -notmatch '[\\/](?:_generated|node_modules)[\\/]'
            })
            foreach ($cf in $convexFiles) {
                $rawConvex = Read-SgStackFileText $cf.FullName
                if (-not $rawConvex) { continue }
                $cleanConvex = Remove-SgCodeComments -Text $rawConvex
                if ($cleanConvex -match '\bctx\.auth\.signJwt\b') {
                    $signJwtHits += 1
                    if (-not $firstSignJwtFile) { $firstSignJwtFile = Get-SgStackRelative -Root $surface -Path $cf.FullName }
                }
            }
            if ($signJwtHits -gt 0) {
                & $add 'warn' 'convex-deprecated-ctx-auth-signjwt' $firstSignJwtFile 'convex' "deprecated ctx.auth.signJwt in $signJwtHits file(s); migrate to standalone signJwt from 'convex/server' (Convex 1.52.0+)"
            }
        }

        $eslintConfigs = New-Object Collections.Generic.List[string]
        foreach ($cfgName in $eslintConfigNames) {
            $cfgPath = Join-Path $surface $cfgName
            if (Test-Path -LiteralPath $cfgPath -PathType Leaf) { $eslintConfigs.Add($cfgName) }
        }
        if (($depNames -contains 'eslint') -or ($eslintConfigs.Count -gt 0)) {
            $pluginDep = $deps | Where-Object { $_.Name -ceq '@convex-dev/eslint-plugin' } | Select-Object -First 1
            $pluginVer = if ($null -ne $pluginDep) { Get-SgSemverTuple -Spec $pluginDep.Spec } else { $null }
            $hasPluginV6 = ($null -ne $pluginVer) -and ($pluginVer.Major -gt 6 -or ($pluginVer.Major -eq 6 -and $pluginVer.Minor -ge 1) -or ($pluginVer.Major -eq 6 -and $pluginVer.Minor -eq 0 -and $pluginVer.Patch -ge 1))
            $hasDeterminismRule = $false
            foreach ($cfgName in $eslintConfigs) {
                $cfgText = Remove-SgCodeComments -Text (Read-SgStackFileText (Join-Path $surface $cfgName))
                if ($cfgText -match 'no-time-or-random-in-queries' -or ($cfgText -match '@convex-dev/eslint-plugin' -and $cfgText -match 'configs\.recommended')) {
                    $hasDeterminismRule = $true
                    break
                }
            }
            if (-not ($hasPluginV6 -and $hasDeterminismRule)) {
                $cfgReportPath = if ($eslintConfigs.Count -gt 0) { $eslintConfigs[0] } else { 'package.json' }
                & $add 'info' 'convex-eslint-determinism-missing' $cfgReportPath '@convex-dev/eslint-plugin' 'ESLint configured on Convex surface without @convex-dev/eslint-plugin >= 6.0.1 / no-time-or-random-in-queries; enable to catch non-deterministic Date.now()/Math.random() in queries'
            }
        }
    }
    return ,$findings
}

function ConvertTo-SgStackChecksJson([Collections.Generic.List[object]]$Findings, [int]$SiteCount) {
    $lines = New-Object Collections.Generic.List[string]
    $lines.Add('{')
    $lines.Add('  "schema_version": 1,')
    $lines.Add('  "astro_sites": ' + $SiteCount + ',')
    foreach ($level in 'error', 'warn', 'info') {
        $lines.Add('  "' + $level + 's": ' + @($Findings | Where-Object { $_['severity'] -ceq $level }).Count + ',')
    }
    if ($Findings.Count -eq 0) {
        $lines.Add('  "checks": []')
    } else {
        $lines.Add('  "checks": [')
        for ($index = 0; $index -lt $Findings.Count; $index++) {
            $comma = if ($index -lt $Findings.Count - 1) { ',' } else { '' }
            $lines.Add('    ' + (ConvertTo-Json -InputObject $Findings[$index] -Compress -Depth 4) + $comma)
        }
        $lines.Add('  ]')
    }
    $lines.Add('}')
    return (($lines -join "`n") + "`n")
}

function ConvertTo-SgStackJsonValue($Value) {
    if ($null -eq $Value) { return 'null' }
    return (ConvertTo-Json -InputObject $Value -Compress -Depth 8)
}

function ConvertTo-SgStackJson([Collections.Generic.List[object]]$Entries) {
    # Hand-written 2-space indentation so the file looks the same under Windows PowerShell 5.1 and PowerShell 7.
    $lines = New-Object Collections.Generic.List[string]
    $lines.Add('{')
    $lines.Add('  "schema_version": 1,')
    if ($Entries.Count -eq 0) {
        $lines.Add('  "technologies": []')
    } else {
        $lines.Add('  "technologies": [')
        for ($index = 0; $index -lt $Entries.Count; $index++) {
            $entry = $Entries[$index]
            $lines.Add('    {')
            $keys = @($entry.Keys)
            for ($keyIndex = 0; $keyIndex -lt $keys.Count; $keyIndex++) {
                $key = [string]$keys[$keyIndex]
                $comma = if ($keyIndex -lt $keys.Count - 1) { ',' } else { '' }
                $lines.Add('      ' + (ConvertTo-Json -InputObject $key -Compress) + ': ' + (ConvertTo-SgStackJsonValue ($entry[$key])) + $comma)
            }
            $entryComma = if ($index -lt $Entries.Count - 1) { ',' } else { '' }
            $lines.Add('    }' + $entryComma)
        }
        $lines.Add('  ]')
    }
    $lines.Add('}')
    return (($lines -join "`n") + "`n")
}

function Get-SgStackDeclaredEntries([string]$StackPath) {
    # Existing declared entries are kept verbatim. An unreadable or foreign stack.json is never overwritten.
    $entries = New-Object Collections.Generic.List[object]
    if (Test-Path -LiteralPath $StackPath -PathType Container) { Stop-SgCommand 'stack.json path is a directory; nothing was written' }
    if (-not (Test-Path -LiteralPath $StackPath -PathType Leaf)) { return ,$entries }
    $file = Get-Item -LiteralPath $StackPath -Force
    if ($file.Length -gt 1048576) { Stop-SgCommand 'existing stack.json is larger than 1 MiB; nothing was written' }
    try { $data = [IO.File]::ReadAllText($file.FullName) | ConvertFrom-Json }
    catch { Stop-SgCommand 'existing stack.json is not valid JSON; nothing was written' }
    if ($null -eq $data -or -not $data.PSObject.Properties['schema_version'] -or $data.schema_version -ne 1) {
        Stop-SgCommand 'existing stack.json has an unsupported schema_version; nothing was written'
    }
    if ($data.PSObject.Properties['technologies'] -and $data.technologies) {
        foreach ($item in @($data.technologies)) {
            if ($item.PSObject.Properties['source'] -and [string]$item.source -ceq 'declared') {
                $entry = [ordered]@{}
                foreach ($property in $item.PSObject.Properties) { $entry[$property.Name] = $property.Value }
                $entries.Add($entry)
            }
        }
    }
    return ,$entries
}

function Invoke-SgStack([string[]]$Arguments) {
    # shipglows stack scan -ProjectPath <path> [-Write]
    # Detects technologies from the surface roots of one project. Without -Write nothing is written.
    if ($Arguments.Count -lt 2 -or $Arguments[1] -ine 'scan') {
        Stop-SgCommand 'expected: shipglows stack scan -ProjectPath <path> [-Write|-Checks]'
    }
    $projectPath = ''
    $write = $false
    $checks = $false
    $index = 2
    while ($index -lt $Arguments.Count) {
        $token = $Arguments[$index]
        if ($token -ieq '-ProjectPath') {
            if ($index + 1 -ge $Arguments.Count -or [string]::IsNullOrWhiteSpace($Arguments[$index + 1]) -or $Arguments[$index + 1].StartsWith('-')) {
                Stop-SgCommand '-ProjectPath requires a path'
            }
            if (-not [string]::IsNullOrWhiteSpace($projectPath)) { Stop-SgCommand '-ProjectPath may be given only once' }
            $projectPath = $Arguments[$index + 1]
            $index += 2
        } elseif ($token -ieq '-Write') {
            $write = $true
            $index++
        } elseif ($token -ieq '-Checks') {
            $checks = $true
            $index++
        } else {
            Stop-SgCommand "unexpected argument '$token'; expected: shipglows stack scan -ProjectPath <path> [-Write|-Checks]"
        }
    }
    if ([string]::IsNullOrWhiteSpace($projectPath)) { Stop-SgCommand 'stack scan requires -ProjectPath <path>' }
    if (-not (Test-Path -LiteralPath $projectPath -PathType Container)) {
        Stop-SgCommand "project path does not exist or is not a directory: $projectPath"
    }
    $root = (Resolve-Path -LiteralPath $projectPath).ProviderPath
    if ($checks -and $write) { Stop-SgCommand '-Checks is read-only and cannot be combined with -Write' }

    if ($checks) {
        # Per-site Astro checks (duplicates of shared packages, retired dependency, fragile links, content-tree conformity).
        $sites = Get-SgStackAstroSurfaces -Root $root
        $findings = New-Object Collections.Generic.List[object]
        foreach ($site in $sites) {
            $siteFindings = Get-SgStackSiteChecks -Site $site -ProjectRoot $root
            foreach ($finding in $siteFindings) { $findings.Add($finding) }
        }
        $faviconFindings = Get-SgStackFaviconChecks -ProjectRoot $root
        foreach ($finding in $faviconFindings) { $findings.Add($finding) }
        $flutterFindings = Get-SgStackFlutterChecks -ProjectRoot $root
        foreach ($finding in $flutterFindings) { $findings.Add($finding) }
        $convexFindings = Get-SgStackConvexChecks -ProjectRoot $root
        foreach ($finding in $convexFindings) { $findings.Add($finding) }
        Write-Output ((ConvertTo-SgStackChecksJson -Findings $findings -SiteCount $sites.Count).TrimEnd("`n"))
        exit 0
    }

    $detectedEntries = New-Object Collections.Generic.List[object]
    foreach ($name in @(Get-SgStackDetectedNames -Root $root)) {
        $detectedEntries.Add([ordered]@{ name = $name; version = $null; source = 'detected' })
    }

    if (-not $write) {
        Write-Output ((ConvertTo-SgStackJson -Entries $detectedEntries).TrimEnd("`n"))
        exit 0
    }

    $stackDir = Join-Path $root 'shipglows_data'
    $stackPath = Join-Path $stackDir 'stack.json'
    if (Test-Path -LiteralPath $stackDir -PathType Leaf) { Stop-SgCommand 'shipglows_data exists as a file; nothing was written' }
    $declaredEntries = Get-SgStackDeclaredEntries -StackPath $stackPath

    # A declared entry always wins over a detected one with the same name, so names stay unique.
    $declaredNames = @{}
    $merged = New-Object Collections.Generic.List[object]
    foreach ($entry in $declaredEntries) {
        $declaredNames[[string]$entry['name']] = $true
        $merged.Add($entry)
    }
    foreach ($entry in $detectedEntries) {
        if (-not $declaredNames.ContainsKey([string]$entry['name'])) { $merged.Add($entry) }
    }
    $sorted = New-Object Collections.Generic.List[object]
    foreach ($entry in @($merged | Sort-Object { [string]$_['name'] })) { $sorted.Add($entry) }

    [IO.Directory]::CreateDirectory($stackDir) | Out-Null
    [IO.File]::WriteAllText($stackPath, (ConvertTo-SgStackJson -Entries $sorted), [Text.UTF8Encoding]::new($false))
    Write-Output "Wrote $stackPath"
    exit 0
}

if ($CommandArguments.Count -eq 2 -and $CommandArguments[0] -ieq 'skills' -and $CommandArguments[1] -ieq 'status') {
    Invoke-SgLinkedSkills -Mode check
}
if ($CommandArguments.Count -eq 2 -and $CommandArguments[0] -ieq 'update' -and $CommandArguments[1] -ieq 'skills') {
    Invoke-SgLinkedSkills -Mode repair
}

if ($CommandArguments.Count -lt 1) {
    Stop-SgCommand 'expected: shipglows update [status|skills], shipglows skills status, shipglows check, shipglows stack scan, shipglows tools <status|update>, or shipglows rename rio <name>'
}

if ($CommandArguments[0] -ieq 'update') {
    $devServer = Join-Path $PSScriptRoot 'shipglows-devserver.ps1'
    if (-not (Test-Path -LiteralPath $devServer -PathType Leaf)) {
        Stop-SgCommand 'the managed DevServer update command is unavailable; rerun the official ShipGlows installer.'
    }
    [string[]]$remaining = @(if ($CommandArguments.Count -gt 1) { $CommandArguments[1..($CommandArguments.Count - 1)] })
    if ($remaining.Count -eq 1 -and $remaining[0] -ieq 'runtime') { $remaining = @() }
    Invoke-SgManagedDevServer -Arguments (@('update') + $remaining)
    exit $LASTEXITCODE
}

if ($CommandArguments[0] -ieq 'tools') {
    if ($CommandArguments.Count -ne 2 -or $CommandArguments[1] -notin @('status','update')) {
        Stop-SgCommand 'expected: shipglows tools <status|update>'
    }
    $devServer = Join-Path $PSScriptRoot 'shipglows-devserver.ps1'
    if (-not (Test-Path -LiteralPath $devServer -PathType Leaf)) {
        Stop-SgCommand 'the managed DevServer developer-tools command is unavailable; rerun the official ShipGlows installer.'
    }
    Invoke-SgManagedDevServer -Arguments @('tools', $CommandArguments[1])
    exit $LASTEXITCODE
}

if ($CommandArguments[0] -ieq 'private-data') {
    Invoke-SgManagedDevServer -Arguments $CommandArguments
}

if ($CommandArguments[0] -ieq 'capabilities') {
    [string[]]$forwarded = @('shared-capabilities')
    if ($CommandArguments.Count -gt 1) { $forwarded += $CommandArguments[1..($CommandArguments.Count - 1)] }
    Invoke-SgManagedDevServer -Arguments $forwarded
}

if ($CommandArguments[0] -in @('resource', 'doc', 'recall', 'check-pins', 'house-rules')) {
    Invoke-SgManagedDevServer -Arguments $CommandArguments
}

if ($CommandArguments[0] -in @('schema','workflow','run','mcp','glows-mcp')) {
    Invoke-SgManagedDevServer -Arguments $CommandArguments
}

if ($CommandArguments.Count -eq 1 -and $CommandArguments[0] -ieq 'check') {
    Invoke-SgCheck
}

if ($CommandArguments[0] -ieq 'stack') {
    Invoke-SgStack -Arguments $CommandArguments
}

if ($CommandArguments[0] -ine 'rename') {
    Stop-SgCommand "unknown command '$($CommandArguments[0])'; expected: shipglows update [status], shipglows check, shipglows stack scan, shipglows tools <status|update>, shipglows private-data ..., shipglows recall --query <text>, shipglows resource ..., shipglows doc ..., shipglows check-pins ..., shipglows house-rules ..., shipglows capabilities ..., shipglows schema|workflow|run|mcp|glows-mcp ..., or shipglows rename rio <name>"
}
if ($CommandArguments.Count -lt 2 -or $CommandArguments[1] -ine 'rio') {
    $target = if ($CommandArguments.Count -ge 2) { $CommandArguments[1] } else { '' }
    Stop-SgCommand "unsupported rename target '$target'; expected: shipglows rename rio <name>"
}

$title = if ($CommandArguments.Count -gt 2) {
    (($CommandArguments[2..($CommandArguments.Count - 1)] -join ' ').Trim())
} else {
    ''
}
if ([string]::IsNullOrWhiteSpace($title)) {
    Stop-SgCommand 'the Rio title must not be empty'
}
if ($title -match '[\p{Cc}]') {
    Stop-SgCommand 'the Rio title must not contain control characters'
}
$characterCount = [Globalization.StringInfo]::ParseCombiningCharacters($title).Count
if ($characterCount -gt $maximumTitleCharacters) {
    Stop-SgCommand "the Rio title must contain at most $maximumTitleCharacters characters"
}

[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::Out.Write(([char]27) + ']0;' + $title + ([char]7))
