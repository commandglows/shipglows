# ShipGlows native Windows bootstrap. Local installs the SSH tunnel; full
# installs the native Windows DevServer without WSL or an automatic tunnel.

[CmdletBinding()]
param(
    [string]$RepoUrl = $(if ($env:SHIPGLOWS_REPO_URL) { $env:SHIPGLOWS_REPO_URL } else { '' }),
    [Alias('Version', 'Tag', 'Ref')]
    [string]$Branch = $(if ($env:SHIPGLOWS_BRANCH) { $env:SHIPGLOWS_BRANCH } else { '' }),
    [string]$ShipglowsDir = $(if ($env:SHIPGLOWS_DIR) { $env:SHIPGLOWS_DIR } else { Join-Path (Join-Path $env:USERPROFILE '.shipglows') 'runtime' }),
    [string]$InstallMode = $(if ($env:SHIPGLOWS_INSTALL_MODE) { $env:SHIPGLOWS_INSTALL_MODE } else { '' }),
    [string]$InstallSurface = $(if ($env:SHIPGLOWS_INSTALL_SURFACE) { $env:SHIPGLOWS_INSTALL_SURFACE } else { '' }),
    [string]$DevelopmentRoot = $(if ($env:SHIPGLOWS_DEVELOPMENT_ROOT) { $env:SHIPGLOWS_DEVELOPMENT_ROOT } else { Join-Path (Join-Path $env:USERPROFILE 'ShipGlows') 'shipglows' }),
    [string]$SourceCheckout = $(if ($env:SHIPGLOWS_SOURCE_CHECKOUT) { $env:SHIPGLOWS_SOURCE_CHECKOUT } else { '' }),
    [switch]$DownloadOnly,
    [switch]$UpdateDeveloperTools
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Resolve-CompatibleValue([string]$Canonical, [string]$LegacyShipflow, [string]$Name) {
    if ($Canonical) { return $Canonical }
    if ($LegacyShipflow) { Write-Warn "Deprecated SHIPFLOW_$Name detected; migrate to SHIPGLOWS_*."; return $LegacyShipflow }
    return ''
}

function Write-Info([string]$Message) { Write-Host "[ShipGlows] $Message" -ForegroundColor Cyan }
function Write-Warn([string]$Message) { Write-Host "[ShipGlows] $Message" -ForegroundColor Yellow }
function Fail([string]$Message) { Write-Error "[ShipGlows] $Message"; exit 1 }
function Resolve-SgInstallSurface {
    param(
        [string]$RequestedSurface,
        [string]$InteractiveSurface,
        [Parameter(Mandatory=$true)][string]$InstallMode
    )

    $surface = if ($RequestedSurface) { $RequestedSurface.Trim().ToLowerInvariant() } elseif ($InteractiveSurface) { $InteractiveSurface } else { 'runtime' }
    switch ($surface) {
        { $_ -in @('runtime', 'cli') } { return 'runtime' }
        { $_ -in @('maintainer', 'developer', 'contributor') } {
            if ($InstallMode -ne 'full') { throw 'The maintainer surface requires InstallMode full.' }
            return 'maintainer'
        }
        { $_ -in @('skills', 'corpus') } {
            throw 'Native Windows uses the public Codex plugin for the public skill corpus. Use InstallSurface runtime for ordinary work or InstallSurface maintainer for an editable ShipGlows owner checkout.'
        }
        default { throw 'InstallSurface must be runtime or maintainer.' }
    }
}
function Select-WindowsInstallMode {
    Write-Host ''
    Write-Host 'What would you like to install?' -ForegroundColor Cyan
    Write-Host '  1) SSH tunnel only (local)'
    Write-Host '     Connect this Windows PC to projects already running on another server.'
    Write-Host '  2) Local DevServer (full, recommended)'
    Write-Host '     Clone and run your Astro, Python/FastAPI, and Flutter project repositories on this PC.'
    Write-Host '     This runtime install does not clone the ShipGlows contributor source repository.'
    Write-Host '  3) ShipGlows maintainer workstation (editable source)'
    Write-Host '     Install the DevServer, clone ShipGlows, disable the public plugin, and link live source skills.'
    Write-Host '  0) Cancel'
    while ($true) {
        $choice = Read-Host 'Choose 1, 2, or 3'
        switch ($choice.Trim()) {
            '' { Write-Warn 'A choice is required. Enter 1, 2, 3, or 0.' }
            '1' { return 'local' }
            '2' { return 'full' }
            '3' { $script:InteractiveInstallSurface = 'maintainer'; return 'full' }
            '0' { Fail 'Installation cancelled.' }
            default { Write-Warn 'Enter 1 for SSH tunnel, 2 for Local DevServer, 3 for ShipGlows maintainer setup, or 0 to cancel.' }
        }
    }
}

$RepoUrl = Resolve-CompatibleValue $RepoUrl $env:SHIPFLOW_REPO_URL 'REPO_URL'
if (-not $RepoUrl) { $RepoUrl = 'https://github.com/commandglows/shipglows.git' }
$Branch = Resolve-CompatibleValue $Branch $env:SHIPFLOW_BRANCH 'BRANCH'
if (-not $Branch) { $Branch = 'main' }
$InstallMode = Resolve-CompatibleValue $InstallMode $env:SHIPFLOW_INSTALL_MODE 'INSTALL_MODE'
$script:InteractiveInstallSurface = ''
if ($InstallMode -and $InstallMode -notin @('local', 'full')) {
    Fail 'InstallMode must be local or full.'
}
if (-not $InstallMode) {
    if ($DownloadOnly -or [Console]::IsInputRedirected) {
        $InstallMode = 'local'
        Write-Info 'No interactive Windows console was detected; using local mode. Pass -InstallMode full to automate the DevServer installation.'
    } else {
        $InstallMode = Select-WindowsInstallMode
    }
}
if ($UpdateDeveloperTools -and $InstallMode -ne 'full') {
    Fail 'UpdateDeveloperTools requires InstallMode full.'
}
if ($UpdateDeveloperTools -and $DownloadOnly) {
    Fail 'UpdateDeveloperTools cannot be combined with DownloadOnly because no developer-tool convergence would run.'
}
try {
    $InstallSurface = Resolve-SgInstallSurface -RequestedSurface $InstallSurface -InteractiveSurface $script:InteractiveInstallSurface -InstallMode $InstallMode
} catch {
    Fail $_.Exception.Message
}
$requestedComponents = [string]$env:SHIPGLOWS_INSTALL_COMPONENTS
if ($InstallSurface -eq 'runtime' -and $requestedComponents -in @('all', 'skills', 'corpus')) {
    Write-Warn 'Public component selection does not activate the private maintainer channel. Codex users keep the public plugin unless InstallSurface maintainer is selected explicitly.'
}
function Remove-PathIfPresent([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Force -Recurse -ErrorAction SilentlyContinue
    }
}
function Extract-ShipglowsWindowsFiles([string]$ArchivePath, [string]$DestinationPath, [bool]$FullMode) {
    $windowsTarPath = Join-Path $env:WINDIR 'System32\tar.exe'
    if (Test-Path -LiteralPath $windowsTarPath) {
        $tarPath = $windowsTarPath
    } else {
        $fallbackTar = Get-Command tar.exe -CommandType Application -All -ErrorAction SilentlyContinue | Select-Object -First 1
        $tarPath = if ($fallbackTar) { $fallbackTar.Source } else { $null }
    }
    if (-not $tarPath) {
        Fail 'Windows tar.exe is required to extract ShipGlows without Microsoft.PowerShell.Archive.'
    }

    $archiveEntries = @(& $tarPath -tf $ArchivePath)
    if ($LASTEXITCODE -ne 0) {
        Fail 'Could not inspect the ShipGlows archive with tar.exe.'
    }
    $entries = @()
    if (-not $FullMode) {
        $installerEntries = @(
            $archiveEntries | Where-Object { $_ -match '^[^/]+/local/install_local\.ps1$' }
        )
        if ($installerEntries.Count -ne 1) {
            Fail 'The ShipGlows archive must contain exactly one local/install_local.ps1.'
        }
        $entries += $installerEntries[0]
        $versionEntries = @(
            $archiveEntries | Where-Object { $_ -match '^[^/]+/shipglows-version\.json$' }
        )
        if ($versionEntries.Count -ne 1) {
            Fail 'The ShipGlows archive must contain exactly one shipglows-version.json.'
        }
        $entries += $versionEntries[0]
    }
    if ($FullMode) {
        $entries += @($archiveEntries | Where-Object { $_ -match '^[^/]+/cli/windows/(ShipGlows\.CliLauncher\.cs|ShipGlows\.MenuSession\.ps1|shipglows-menu\.cmd|shipglows-menu\.txt|shipglows-readwise\.cmd|ShipGlows\.DevServer\.psm1|ShipGlows\.RuntimeStatus\.psm1|ShipGlows\.FlutterSupervisor\.ps1|ShipGlows\.FlutterConfiguration\.ps1|ShipGlows\.SecretRun\.ps1|ShipGlows\.ApiProxy\.cjs|ShipGlows\.Backend\.ps1|ShipGlows\.BackendSupervisor\.ps1|ShipGlows\.ProjectCatalogRefresh\.ps1|ShipGlows\.CodexMcp\.psm1|ShipGlows\.MobileToolchain\.psm1|ShipGlows\.BuildArtifacts\.psm1|ShipGlows\.DiskHygiene\.psm1|shipglows-build-artifacts\.ps1|ShipGlows\.McpCatalog\.json|ShipGlows\.ToolCatalog\.json|ShipGlows\.InstallerEngine\.psm1|ShipGlows\.InstallerConsole\.psm1|ShipGlows\.AgentInstructions\.psm1|ShipGlows\.Auth\.psm1|ShipGlows\.DeveloperCorpus\.psm1|ShipGlows\.ExtensionLab\.js|ShipGlows\.ObsidianLab\.js|ShipGlows\.PowerShellRuntime\.psm1|ShipGlows\.PowerShellRuntime\.json|ShipGlows\.PowerShellBootstrap\.ps1|ShipGlows\.WslTurso\.psm1|shipglows-environment-provider\.ps1|shipglows-devserver\.ps1|shipglows\.ps1|install-devserver\.ps1)$' })
        $entries += @($archiveEntries | Where-Object { $_ -match '^[^/]+/cli/(?:private_data\.py|shipglows_readwise\.py|readwise_oauth\.py|environment/(?:__init__\.py|adapters\.py|core\.py|mise_backend\.py|preparation\.py|shipglows_environment\.py|tool_catalog\.py|versions\.py|windows_tauri_backend\.py|schemas/shipglows-environment-v1\.schema\.json))$' })
        $entries += @($archiveEntries | Where-Object { $_ -match '^[^/]+/cli/install-turso-cloud\.sh$' })
        $entries += @($archiveEntries | Where-Object { $_ -match '^[^/]+/shipglows-version\.json$' })
        if ($entries.Count -ne 51) { Fail 'The ShipGlows archive is missing the native CLI launcher, Flutter configuration, Windows DevServer, runtime status, version metadata, ShipGlows command, build-artifact helper, Extension/Obsidian Lab, managed PowerShell runtime, MCP catalog, WSL/Turso bootstrap, developer corpus channel, project catalogue refresher, Flutter supervisor, installer engine/UI, authentication, agent instructions, provider, environment control-plane, or private-data control-plane files.' }
    }

    & $tarPath -xf $ArchivePath -C $DestinationPath $entries
    if ($LASTEXITCODE -ne 0) {
        Fail 'Could not extract the Windows installation files with tar.exe.'
    }

    return $entries
}
function Resolve-GitHubSource([string]$RepositoryUrl, [string]$Ref, [string]$CurlPath = 'curl.exe') {
    $archiveBase = $RepositoryUrl.TrimEnd('/') -replace '\.git$', ''
    if ($archiveBase -notmatch '^https://github\.com/([^/]+/[^/]+)$') {
        Fail 'RepoUrl must point to a public GitHub repository for the Windows installation without Git.'
    }

    $repositoryPath = $Matches[1]
    if ($Ref -match '^[0-9a-fA-F]{40}$') {
        $commitSha = $Ref.ToLowerInvariant()
    } else {
        $encodedRef = [Uri]::EscapeDataString($Ref)
        $commitApiUrl = "https://api.github.com/repos/$repositoryPath/commits/$encodedRef"
        $commitResponse = (& $CurlPath -fsSL --retry 3 --retry-all-errors --retry-delay 2 -H 'Accept: application/vnd.github+json' -H 'X-GitHub-Api-Version: 2022-11-28' $commitApiUrl | Out-String)
        if ($LASTEXITCODE -ne 0) {
            Fail "Could not resolve ShipGlows ref: $Ref"
        }

        try {
            $commit = $commitResponse | ConvertFrom-Json
        } catch {
            Fail "GitHub did not return a valid commit for ref: $Ref"
        }
        $commitSha = [string]$commit.sha
        if ($commitSha -notmatch '^[0-9a-f]{40}$') {
            Fail "GitHub did not return a valid commit for ref: $Ref"
        }
    }

    [PSCustomObject]@{
        Commit = $commitSha
        ArchiveUrl = "https://github.com/$repositoryPath/archive/$commitSha.zip"
    }
}
function Resolve-LocalCheckoutSource([string]$CheckoutPath, [string]$Ref, [string]$GitPath = 'git.exe') {
    # The linked maintainer channel installs from its own checkout, which also
    # works when the GitHub repository is private.
    if ([string]::IsNullOrWhiteSpace($CheckoutPath) -or -not [IO.Path]::IsPathRooted($CheckoutPath)) { Fail 'SourceCheckout must be an absolute path.' }
    $checkout = [IO.Path]::GetFullPath($CheckoutPath)
    if (-not (Test-Path -LiteralPath (Join-Path $checkout 'install-shipglows.ps1') -PathType Leaf)) { Fail "SourceCheckout is not a ShipGlows checkout: $checkout" }
    $commitSha = (& $GitPath -C $checkout rev-parse --verify --quiet "$Ref^{commit}" 2>$null | Out-String).Trim().ToLowerInvariant()
    if ($LASTEXITCODE -ne 0 -or $commitSha -notmatch '^[0-9a-f]{40}$') { Fail "Could not resolve ShipGlows ref in the linked checkout: $Ref" }
    [PSCustomObject]@{
        Commit = $commitSha
        ArchiveUrl = $null
        Checkout = $checkout
    }
}
function Save-ShipglowsSourceArchive([object]$Source, [string]$ArchivePath, [string]$CurlPath = 'curl.exe', [string]$GitPath = 'git.exe') {
    if ($Source.PSObject.Properties['Checkout'] -and $Source.Checkout) {
        # Same layout as a GitHub archive: one top-level directory, committed content only.
        & $GitPath -C $Source.Checkout archive --format=zip "--prefix=shipglows-$($Source.Commit)/" -o $ArchivePath $Source.Commit
        if ($LASTEXITCODE -ne 0) { Fail 'Could not archive the linked ShipGlows checkout.' }
        return
    }
    & $CurlPath -fsSL --retry 3 --retry-all-errors --retry-delay 2 $Source.ArchiveUrl -o $ArchivePath
    if ($LASTEXITCODE -ne 0) { Fail 'ShipGlows download failed.' }
}
function Assert-PowerShellSyntax([string]$Path) {
    $parseTokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
        $Path,
        [ref]$parseTokens,
        [ref]$parseErrors
    )

    if ($parseErrors -and $parseErrors.Count -gt 0) {
        foreach ($parseError in $parseErrors) {
            Write-Host ("[ShipGlows] PowerShell syntax error at line {0}: {1}" -f $parseError.Extent.StartLineNumber, $parseError.Message) -ForegroundColor Red
        }
        Fail "PowerShell syntax validation failed for $Path"
    }
}

function Assert-EnvironmentPackage([string]$EnvironmentDirectory) {
    $required = @(
        '__init__.py',
        'adapters.py',
        'core.py',
        'mise_backend.py',
        'preparation.py',
        'shipglows_environment.py',
        'tool_catalog.py',
        'versions.py',
        'windows_tauri_backend.py',
        'schemas\shipglows-environment-v1.schema.json'
    )
    foreach ($relativePath in $required) {
        $path = Join-Path $EnvironmentDirectory $relativePath
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { Fail "Installed environment control-plane file not found: $path" }
    }
    try {
        [void]([IO.File]::ReadAllText((Join-Path $EnvironmentDirectory 'schemas\shipglows-environment-v1.schema.json')) | ConvertFrom-Json)
    } catch {
        Fail 'Installed environment control-plane schema is not valid JSON.'
    }
}

function Test-SgManagedRelativePath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path) -or [IO.Path]::IsPathRooted($Path)) { return $false }
    $normalized = $Path.Replace('\','/')
    $segments = @($normalized.Split('/'))
    if (-not $segments.Count) { return $false }
    return @($segments | Where-Object { $_ -in @('','.', '..') }).Count -eq 0
}

function Get-SgRuntimeUpdateOperation {
    param(
        [string]$RuntimeRoot,
        [string]$PayloadRoot,
        [string[]]$ManagedRelativePaths,
        [string[]]$ActionGeneratedRelativePaths = @(),
        [string]$GeneratedHashStateRelativePath = '',
        [string]$SourceCommit
    )
    if (-not (Test-Path -LiteralPath $RuntimeRoot -PathType Container)) { return 'install' }
    $statePath = Join-Path $RuntimeRoot '.shipglows-install.json'
    if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) { return 'repair' }
    try { $state = [IO.File]::ReadAllText($statePath) | ConvertFrom-Json }
    catch { return 'repair' }
    if ([string]$state.sourceCommit -cne $SourceCommit) { return 'update' }
    $managed = @($ManagedRelativePaths | ForEach-Object { $_.Replace('\','/') } | Sort-Object -Unique)
    $generated = @($ActionGeneratedRelativePaths | ForEach-Object { $_.Replace('\','/') } | Sort-Object -Unique)
    $generatedHashState = $GeneratedHashStateRelativePath.Replace('\','/')
    if ($generatedHashState -and (-not (Test-SgManagedRelativePath $generatedHashState) -or $managed -notcontains $generatedHashState -or $generated -contains $generatedHashState)) { return 'repair' }
    foreach ($relative in $generated) {
        if (-not (Test-SgManagedRelativePath $relative) -or $managed -notcontains $relative) { return 'repair' }
    }
    foreach ($relative in $managed) {
        if (-not (Test-SgManagedRelativePath $relative)) { return 'repair' }
        $target = Join-Path $RuntimeRoot $relative.Replace('/','\')
        if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { return 'repair' }
        if ($relative -eq $generatedHashState) { continue }
        if ($generated -notcontains $relative) {
            $source = Join-Path $PayloadRoot $relative.Replace('/','\')
            if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { return 'repair' }
            if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -cne (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash) { return 'repair' }
        } else {
            $expectedHash = $null
            $generatedHashesProperty = $state.PSObject.Properties['actionGeneratedHashes']
            if ($generatedHashesProperty -and $generatedHashesProperty.Value) {
                $hashProperty = $generatedHashesProperty.Value.PSObject.Properties[$relative]
                if ($hashProperty) { $expectedHash = [string]$hashProperty.Value }
            }
            if ($expectedHash -notmatch '^[A-Fa-f0-9]{64}$' -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -cne $expectedHash) { return 'repair' }
        }
    }
    return 'no-op'
}

# A running launcher cannot be overwritten or deleted on Windows, but it can be renamed.
function Move-SgRuntimeFileAside([string]$Path) {
    $aside = "$Path.shipglows-old-$([guid]::NewGuid().ToString('N'))"
    [IO.File]::Move($Path,$aside)
    Remove-Item -LiteralPath $aside -Force -ErrorAction SilentlyContinue
}

function Invoke-SgRuntimePayloadTransaction {
    param(
        [Parameter(Mandatory=$true)][string]$PayloadRoot,
        [Parameter(Mandatory=$true)][string]$RuntimeRoot,
        [Parameter(Mandatory=$true)][string[]]$ManagedRelativePaths,
        [string[]]$ActionGeneratedRelativePaths = @(),
        [string]$GeneratedHashStateRelativePath = '',
        [string]$ManagedManifestName = '.shipglows-runtime-files.json',
        [Parameter(Mandatory=$true)][scriptblock]$Action
    )
    $payloadFull = [IO.Path]::GetFullPath($PayloadRoot).TrimEnd('\')
    $runtimeFull = [IO.Path]::GetFullPath($RuntimeRoot).TrimEnd('\')
    $managed = @($ManagedRelativePaths | ForEach-Object { $_.Replace('\','/') } | Sort-Object -Unique)
    $generated = @($ActionGeneratedRelativePaths | ForEach-Object { $_.Replace('\','/') } | Sort-Object -Unique)
    if (-not $managed.Count) { throw 'Runtime transaction requires at least one managed file.' }
    foreach ($relative in $managed) {
        if (-not (Test-SgManagedRelativePath $relative)) { throw "Unsafe managed runtime path: $relative" }
    }
    foreach ($relative in $generated) {
        if (-not (Test-SgManagedRelativePath $relative)) { throw "Unsafe action-generated runtime path: $relative" }
        if ($managed -notcontains $relative) { throw "Action-generated runtime path is not managed: $relative" }
    }
    $staged = @($managed | Where-Object { $generated -notcontains $_ })
    foreach ($relative in $staged) {
        $source = Join-Path $payloadFull $relative.Replace('/','\')
        if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Staged runtime file is missing: $relative" }
    }

    if (-not (Test-SgManagedRelativePath $ManagedManifestName) -or $ManagedManifestName.Contains('/')) { throw 'Managed runtime manifest name is unsafe.' }
    $manifestPath = Join-Path $runtimeFull $ManagedManifestName
    $previous = @()
    if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
        try {
            $decodedManifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
            foreach ($item in $decodedManifest) { $previous += [string]$item }
        }
        catch { throw 'Existing managed-runtime manifest is invalid; update stopped before mutation.' }
        foreach ($relative in $previous) {
            if (-not (Test-SgManagedRelativePath ([string]$relative))) { throw 'Existing managed-runtime manifest contains an unsafe path.' }
        }
    }
    $affected = @($managed + @($previous | ForEach-Object { ([string]$_).Replace('\','/') }) | Sort-Object -Unique)
    $backupRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-runtime-rollback-' + [guid]::NewGuid().ToString('N'))
    $existing = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $runtimeExisted = Test-Path -LiteralPath $runtimeFull -PathType Container
    $existingDirectories = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    if ($runtimeExisted) {
        foreach ($directory in @(Get-ChildItem -LiteralPath $runtimeFull -Recurse -Force -Directory)) {
            [void]$existingDirectories.Add($directory.FullName)
        }
    }
    $runtimeParent = Split-Path -Parent $runtimeFull
    New-Item -ItemType Directory -Path $runtimeParent -Force | Out-Null
    $lockPath = Join-Path $runtimeParent '.shipglows-runtime-update.lock'
    try { $lockStream = [IO.File]::Open($lockPath,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None) }
    catch { throw "A ShipGlows runtime update is already in progress for: $runtimeFull" }
    try {
        New-Item -ItemType Directory -Path $runtimeFull,$backupRoot -Force | Out-Null
        foreach ($relative in $affected) {
            $target = Join-Path $runtimeFull $relative.Replace('/','\')
            if (Test-Path -LiteralPath $target -PathType Leaf) {
                [void]$existing.Add($relative)
                $backup = Join-Path $backupRoot $relative.Replace('/','\')
                New-Item -ItemType Directory -Path (Split-Path -Parent $backup) -Force | Out-Null
                Copy-Item -LiteralPath $target -Destination $backup
            }
        }
        $manifestExisted = Test-Path -LiteralPath $manifestPath -PathType Leaf
        if ($manifestExisted) { Copy-Item -LiteralPath $manifestPath -Destination (Join-Path $backupRoot 'manifest.json') }

        foreach ($relative in $staged) {
            $source = Join-Path $payloadFull $relative.Replace('/','\')
            $target = Join-Path $runtimeFull $relative.Replace('/','\')
            New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
            $temporary = "$target.shipglows-new-$([guid]::NewGuid().ToString('N'))"
            try {
                Copy-Item -LiteralPath $source -Destination $temporary
                Move-Item -LiteralPath $temporary -Destination $target -Force
            } finally { if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force } }
        }
        foreach ($relative in @($previous | ForEach-Object { ([string]$_).Replace('\','/') })) {
            if ($managed -notcontains $relative) {
                $stale = Join-Path $runtimeFull $relative.Replace('/','\')
                if (Test-Path -LiteralPath $stale -PathType Leaf) { Remove-Item -LiteralPath $stale -Force }
            }
        }
        & $Action
        foreach ($relative in $generated) {
            $target = Join-Path $runtimeFull $relative.Replace('/','\')
            if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw "Action-generated runtime file is missing: $relative" }
        }
        if ($generated.Count -and $GeneratedHashStateRelativePath) {
            $stateRelative = $GeneratedHashStateRelativePath.Replace('\','/')
            if (-not (Test-SgManagedRelativePath $stateRelative) -or $managed -notcontains $stateRelative -or $generated -contains $stateRelative) { throw 'Generated-file hash state path must be a distinct managed runtime file.' }
            $stateFile = Join-Path $runtimeFull $stateRelative.Replace('/','\')
            if (-not (Test-Path -LiteralPath $stateFile -PathType Leaf)) { throw "Generated-file hash state is missing: $stateRelative" }
            try { $installState = [IO.File]::ReadAllText($stateFile) | ConvertFrom-Json }
            catch { throw 'Generated-file hash state is invalid after runtime activation.' }
            $generatedHashes = [ordered]@{}
            foreach ($relative in $generated) {
                $target = Join-Path $runtimeFull $relative.Replace('/','\')
                $generatedHashes[$relative] = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
            }
            if ($installState.PSObject.Properties['actionGeneratedHashes']) {
                $installState.actionGeneratedHashes = $generatedHashes
            } else {
                $installState | Add-Member -NotePropertyName actionGeneratedHashes -NotePropertyValue $generatedHashes
            }
            [IO.File]::WriteAllText($stateFile,($installState | ConvertTo-Json -Compress -Depth 8),[Text.UTF8Encoding]::new($false))
        }
        $manifestContent = $managed | ConvertTo-Json -Compress
        if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf) -or [IO.File]::ReadAllText($manifestPath) -cne $manifestContent) {
            [IO.File]::WriteAllText($manifestPath,$manifestContent,[Text.UTF8Encoding]::new($false))
        }
    } catch {
        # One file that cannot be restored never stops the others; an unchanged file, such as a launcher
        # still running when the update failed, needs no restoring at all.
        $unrestored = New-Object 'System.Collections.Generic.List[string]'
        foreach ($relative in $affected) {
            $target = Join-Path $runtimeFull $relative.Replace('/','\')
            $backup = Join-Path $backupRoot $relative.Replace('/','\')
            $hasBackup = $existing.Contains($relative)
            try {
                if (Test-Path -LiteralPath $target -PathType Leaf) {
                    if ($hasBackup -and (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash) { continue }
                    try { Remove-Item -LiteralPath $target -Force -ErrorAction Stop } catch { Move-SgRuntimeFileAside $target }
                }
                if ($hasBackup) {
                    New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
                    Copy-Item -LiteralPath $backup -Destination $target
                }
            } catch { $unrestored.Add($relative) }
        }
        if ($unrestored.Count) { Write-Warning "Runtime rollback could not restore: $($unrestored -join ', '). Run the update again." }
        if (Test-Path -LiteralPath $manifestPath -PathType Leaf) { Remove-Item -LiteralPath $manifestPath -Force }
        $manifestBackup = Join-Path $backupRoot 'manifest.json'
        if (Test-Path -LiteralPath $manifestBackup -PathType Leaf) { Copy-Item -LiteralPath $manifestBackup -Destination $manifestPath }
        foreach ($directory in @(Get-ChildItem -LiteralPath $runtimeFull -Recurse -Force -Directory | Sort-Object { $_.FullName.Length } -Descending)) {
            if (-not $existingDirectories.Contains($directory.FullName) -and -not @(Get-ChildItem -LiteralPath $directory.FullName -Force).Count) {
                Remove-Item -LiteralPath $directory.FullName -Force
            }
        }
        if (-not $runtimeExisted -and (Test-Path -LiteralPath $runtimeFull -PathType Container) -and -not @(Get-ChildItem -LiteralPath $runtimeFull -Force).Count) {
            Remove-Item -LiteralPath $runtimeFull -Force
        }
        throw
    } finally {
        if (Test-Path -LiteralPath $backupRoot) { Remove-Item -LiteralPath $backupRoot -Recurse -Force -ErrorAction SilentlyContinue }
        if ($lockStream) { $lockStream.Dispose() }
        if (Test-Path -LiteralPath $lockPath -PathType Leaf) { Remove-Item -LiteralPath $lockPath -Force -ErrorAction SilentlyContinue }
    }
}

if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    # Windows can expose the wsl.exe stub before a distribution/runtime is
    # usable. Invoking that optional probe under ErrorActionPreference=Stop can
    # terminate a fresh native install, so detection remains non-executing.
    Write-Warn "The WSL launcher is present, but its runtime and distributions were not probed; this installer will continue in native Windows $InstallMode mode."
}

$source = if ($SourceCheckout) { Resolve-LocalCheckoutSource -CheckoutPath $SourceCheckout -Ref $Branch } else { Resolve-GitHubSource -RepositoryUrl $RepoUrl -Ref $Branch }
$tempRoot = Join-Path ([IO.Path]::GetTempPath()) ("shipglows-windows-" + [guid]::NewGuid().ToString('N'))
$archivePath = Join-Path $tempRoot 'shipglows.zip'
$extractRoot = Join-Path $tempRoot 'extract'
$payloadRoot = Join-Path $tempRoot 'payload'
$localInstaller = Join-Path $ShipglowsDir 'local\install_local.ps1'
$windowsDirectory = Join-Path $ShipglowsDir 'cli\windows'
$environmentDirectory = Join-Path $ShipglowsDir 'cli\environment'
New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null
New-Item -ItemType Directory -Path $extractRoot -Force | Out-Null
$defaultHiddenParent = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows')).TrimEnd('\')
$defaultRuntimeRoot = [IO.Path]::GetFullPath((Join-Path $defaultHiddenParent 'runtime')).TrimEnd('\')

try {
    if ($source.PSObject.Properties['Checkout']) { Write-Info "Archiving ShipGlows Windows files from linked checkout commit $($source.Commit)..." }
    else { Write-Info "Downloading ShipGlows Windows files from commit $($source.Commit)..." }
    Save-ShipglowsSourceArchive -Source $source -ArchivePath $archivePath

    [void](Extract-ShipglowsWindowsFiles -ArchivePath $archivePath -DestinationPath $extractRoot -FullMode ($InstallMode -eq 'full'))
    $actionGeneratedRelativePaths = @()
    if ($InstallMode -eq 'local') {
        $installerCandidates = @(
            Get-ChildItem -LiteralPath $extractRoot -Recurse -Force -File -Filter 'install_local.ps1' |
                Where-Object { $_.Directory.Name -eq 'local' }
        )
        if ($installerCandidates.Count -ne 1) {
            Fail 'The ShipGlows archive must contain exactly one local/install_local.ps1.'
        }
        $managedRelativePaths = @('local/install_local.ps1')
        $stagedLocalInstaller = Join-Path $payloadRoot 'local\install_local.ps1'
        New-Item -ItemType Directory -Path (Split-Path -Parent $stagedLocalInstaller) -Force | Out-Null
        Copy-Item -LiteralPath $installerCandidates[0].FullName -Destination $stagedLocalInstaller
        $versionCandidates = @(Get-ChildItem -LiteralPath $extractRoot -Recurse -Force -File -Filter 'shipglows-version.json')
        if ($versionCandidates.Count -ne 1) { Fail 'ShipGlows runtime version metadata was not found in the archive.' }
        Copy-Item -LiteralPath $versionCandidates[0].FullName -Destination (Join-Path $payloadRoot 'shipglows-version.json')
        Assert-PowerShellSyntax -Path $stagedLocalInstaller
    } else {
        $windowsCandidates = @(
            Get-ChildItem -LiteralPath $extractRoot -Recurse -Force -Directory -Filter 'windows' |
                Where-Object { Test-Path (Join-Path $_.FullName 'install-devserver.ps1') }
        )
        if ($windowsCandidates.Count -ne 1) { Fail 'Native Windows DevServer directory was not found in the archive.' }
        $versionCandidates = @(Get-ChildItem -LiteralPath $extractRoot -Recurse -Force -File -Filter 'shipglows-version.json')
        if ($versionCandidates.Count -ne 1) { Fail 'ShipGlows runtime version metadata was not found in the archive.' }
        $environmentCandidates = @(
            Get-ChildItem -LiteralPath $extractRoot -Recurse -Force -Directory -Filter 'environment' |
                Where-Object {
                    (Test-Path (Join-Path $_.FullName 'shipglows_environment.py')) -and
                    (Test-Path (Join-Path $_.FullName 'schemas\shipglows-environment-v1.schema.json'))
                }
        )
        if ($environmentCandidates.Count -ne 1) { Fail 'Environment control-plane directory was not found in the archive.' }
        $windowsFiles = @('ShipGlows.CliLauncher.cs','ShipGlows.MenuSession.ps1','shipglows-menu.cmd','shipglows-menu.txt','shipglows-readwise.cmd','ShipGlows.DevServer.psm1','ShipGlows.RuntimeStatus.psm1','ShipGlows.FlutterSupervisor.ps1','ShipGlows.FlutterConfiguration.ps1','ShipGlows.SecretRun.ps1','ShipGlows.ApiProxy.cjs','ShipGlows.Backend.ps1','ShipGlows.BackendSupervisor.ps1','ShipGlows.ProjectCatalogRefresh.ps1','ShipGlows.CodexMcp.psm1','ShipGlows.MobileToolchain.psm1','ShipGlows.BuildArtifacts.psm1','ShipGlows.DiskHygiene.psm1','shipglows-build-artifacts.ps1','ShipGlows.McpCatalog.json','ShipGlows.ToolCatalog.json','ShipGlows.InstallerEngine.psm1','ShipGlows.InstallerConsole.psm1','ShipGlows.AgentInstructions.psm1','ShipGlows.Auth.psm1','ShipGlows.DeveloperCorpus.psm1','ShipGlows.ExtensionLab.js','ShipGlows.ObsidianLab.js','ShipGlows.PowerShellRuntime.psm1','ShipGlows.PowerShellRuntime.json','ShipGlows.PowerShellBootstrap.ps1','ShipGlows.WslTurso.psm1','shipglows-environment-provider.ps1','shipglows-devserver.ps1','shipglows.ps1','install-devserver.ps1')
        $pythonFiles = @('__init__.py','adapters.py','core.py','mise_backend.py','preparation.py','shipglows_environment.py','tool_catalog.py','versions.py','windows_tauri_backend.py')
        $managedRelativePaths = @($windowsFiles | ForEach-Object { "cli/windows/$_" }) + @($pythonFiles | ForEach-Object { "cli/environment/$_" }) + @('cli/private_data.py','cli/shipglows_readwise.py','cli/readwise_oauth.py','cli/environment/schemas/shipglows-environment-v1.schema.json','cli/install-turso-cloud.sh','shipglows-version.json','private_data.py') + @('bin/ShipGlows.CliLauncher.cs','bin/shipglows-dev.exe','bin/sg.exe','bin/ShipGlows.DevServer.psm1','bin/ShipGlows.RuntimeStatus.psm1','bin/ShipGlows.FlutterSupervisor.ps1','bin/ShipGlows.FlutterConfiguration.ps1','bin/ShipGlows.Backend.ps1','bin/ShipGlows.BackendSupervisor.ps1','bin/ShipGlows.ProjectCatalogRefresh.ps1','bin/ShipGlows.Auth.psm1','bin/ShipGlows.MobileToolchain.psm1','bin/ShipGlows.McpCatalog.json','bin/ShipGlows.ToolCatalog.json','bin/ShipGlows.BuildArtifacts.psm1','bin/ShipGlows.DiskHygiene.psm1','bin/shipglows-build-artifacts.ps1','bin/ShipGlows.ExtensionLab.js','bin/ShipGlows.ObsidianLab.js','bin/ShipGlows.PowerShellRuntime.psm1','bin/ShipGlows.PowerShellRuntime.json','bin/ShipGlows.PowerShellBootstrap.ps1','bin/shipglows-devserver.ps1','bin/shipglows.ps1')
        $actionGeneratedRelativePaths = @('bin/shipglows-dev.exe','bin/sg.exe')
        $stagedWindows = Join-Path $payloadRoot 'cli\windows'
        $stagedCli = Join-Path $payloadRoot 'cli'
        $stagedEnvironment = Join-Path $payloadRoot 'cli\environment'
        $stagedBin = Join-Path $payloadRoot 'bin'
        New-Item -ItemType Directory -Path $stagedWindows,(Join-Path $stagedEnvironment 'schemas'),$stagedBin -Force | Out-Null
        foreach ($windowsFile in $windowsFiles) {
            Copy-Item -LiteralPath (Join-Path $windowsCandidates[0].FullName $windowsFile) -Destination (Join-Path $stagedWindows $windowsFile)
            if ([IO.Path]::GetExtension($windowsFile) -in @('.ps1','.psm1')) { Assert-PowerShellSyntax -Path (Join-Path $stagedWindows $windowsFile) }
        }
        $privateDataSource = Join-Path (Split-Path -Parent $windowsCandidates[0].FullName) 'private_data.py'
        if (-not (Test-Path -LiteralPath $privateDataSource -PathType Leaf)) { Fail 'Private-data control-plane script was not found in the archive.' }
        Copy-Item -LiteralPath $privateDataSource -Destination (Join-Path $payloadRoot 'cli\private_data.py')
        Copy-Item -LiteralPath $privateDataSource -Destination (Join-Path $payloadRoot 'private_data.py')
        foreach ($readwiseFile in @('shipglows_readwise.py','readwise_oauth.py')) {
            $readwiseSource = Join-Path (Split-Path -Parent $windowsCandidates[0].FullName) $readwiseFile
            if (-not (Test-Path -LiteralPath $readwiseSource -PathType Leaf)) { Fail "Readwise CLI file was not found in the archive: $readwiseFile" }
            Copy-Item -LiteralPath $readwiseSource -Destination (Join-Path $stagedCli $readwiseFile)
        }
        Copy-Item -LiteralPath $versionCandidates[0].FullName -Destination (Join-Path $payloadRoot 'shipglows-version.json')
        foreach ($pythonFile in $pythonFiles) { Copy-Item -LiteralPath (Join-Path $environmentCandidates[0].FullName $pythonFile) -Destination (Join-Path $stagedEnvironment $pythonFile) }
        Copy-Item -LiteralPath (Join-Path $environmentCandidates[0].FullName 'schemas\shipglows-environment-v1.schema.json') -Destination (Join-Path $stagedEnvironment 'schemas\shipglows-environment-v1.schema.json')
        $tursoInstallerSource = Join-Path (Split-Path $windowsCandidates[0].FullName -Parent) 'install-turso-cloud.sh'
        if (-not (Test-Path -LiteralPath $tursoInstallerSource -PathType Leaf)) { Fail 'Bundled Turso Cloud installer was not found in the extracted payload.' }
        Copy-Item -LiteralPath $tursoInstallerSource -Destination (Join-Path $stagedCli 'install-turso-cloud.sh')
        Assert-EnvironmentPackage -EnvironmentDirectory $stagedEnvironment
        foreach ($launcherModule in @('ShipGlows.CliLauncher.cs','ShipGlows.DevServer.psm1','ShipGlows.RuntimeStatus.psm1','ShipGlows.FlutterSupervisor.ps1','ShipGlows.FlutterConfiguration.ps1','ShipGlows.SecretRun.ps1','ShipGlows.ApiProxy.cjs','ShipGlows.Backend.ps1','ShipGlows.BackendSupervisor.ps1','ShipGlows.ProjectCatalogRefresh.ps1','ShipGlows.Auth.psm1','ShipGlows.MobileToolchain.psm1','ShipGlows.BuildArtifacts.psm1','ShipGlows.DiskHygiene.psm1','shipglows-build-artifacts.ps1','ShipGlows.McpCatalog.json','ShipGlows.ToolCatalog.json','ShipGlows.ExtensionLab.js','ShipGlows.ObsidianLab.js','ShipGlows.PowerShellRuntime.psm1','ShipGlows.PowerShellRuntime.json','ShipGlows.PowerShellBootstrap.ps1','shipglows.ps1')) { Copy-Item -LiteralPath (Join-Path $stagedWindows $launcherModule) -Destination (Join-Path $stagedBin $launcherModule) }
        Copy-Item -LiteralPath (Join-Path $stagedWindows 'shipglows-devserver.ps1') -Destination (Join-Path $stagedBin 'shipglows-devserver.ps1')
    }
    $versionDocument = [IO.File]::ReadAllText((Join-Path $payloadRoot 'shipglows-version.json')) | ConvertFrom-Json
    if ([string]$versionDocument.version -notmatch '^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$') { Fail 'ShipGlows runtime version metadata is invalid.' }
    $installState = [ordered]@{ schemaVersion=1; sourceCommit=$source.Commit; version=[string]$versionDocument.version; installMode=$InstallMode; installSurface=$InstallSurface }
    [IO.File]::WriteAllText((Join-Path $payloadRoot '.shipglows-install.json'),($installState | ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
    $managedRelativePaths = @($managedRelativePaths) + @('.shipglows-install.json')
    $runtimeOperation = Get-SgRuntimeUpdateOperation -RuntimeRoot $ShipglowsDir -PayloadRoot $payloadRoot -ManagedRelativePaths $managedRelativePaths -ActionGeneratedRelativePaths $actionGeneratedRelativePaths -GeneratedHashStateRelativePath '.shipglows-install.json' -SourceCommit $source.Commit
    Write-Info "Source commit: $($source.Commit)"
    Write-Info "Runtime operation: $runtimeOperation"
    if ($DownloadOnly) { Write-Info 'Download-only validation completed without changing the installed runtime.'; exit 0 }
    Invoke-SgRuntimePayloadTransaction -PayloadRoot $payloadRoot -RuntimeRoot $ShipglowsDir -ManagedRelativePaths $managedRelativePaths -ActionGeneratedRelativePaths $actionGeneratedRelativePaths -GeneratedHashStateRelativePath '.shipglows-install.json' -ManagedManifestName ".shipglows-runtime-files.$InstallMode.json" -Action {
        if ([IO.Path]::GetFullPath($ShipglowsDir).TrimEnd('\') -eq $defaultRuntimeRoot) {
            $hiddenParentItem = Get-Item -LiteralPath $defaultHiddenParent -Force
            $hiddenParentItem.Attributes = $hiddenParentItem.Attributes -bor [IO.FileAttributes]::Hidden
        }
        if ($InstallMode -eq 'local') {
            Write-Info 'Starting native Windows local setup.'
            & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $localInstaller
            if ($LASTEXITCODE -ne 0) { throw 'Native Windows configuration failed.' }
        } else {
            Write-Info 'Installing the native Windows DevServer launcher.'
            $devServerArguments = @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $windowsDirectory 'install-devserver.ps1'),'-ShipglowsDir',$ShipglowsDir)
            if ($InstallSurface -eq 'maintainer') { $devServerArguments += '-ReplaceAgentConfigs' }
            if ($UpdateDeveloperTools) { $devServerArguments += '-UpdateDeveloperTools' }
            & powershell.exe @devServerArguments
            if ($LASTEXITCODE -ne 0) { throw 'Native Windows DevServer installation failed.' }
        }
    }
    if ($InstallSurface -eq 'maintainer') {
        Write-Info "Preparing the ShipGlows maintainer checkout at $DevelopmentRoot."
        Import-Module (Join-Path $windowsDirectory 'ShipGlows.PowerShellRuntime.psm1') -Force
        $env:SHIPGLOWS_MANAGED_PWSH = Resolve-SgManagedPowerShell
        Import-Module (Join-Path $windowsDirectory 'ShipGlows.DeveloperCorpus.psm1') -Force
        $developerRoot = Install-SgDeveloperCheckout -TargetPath $DevelopmentRoot -RepositoryUrl $RepoUrl -Ref $Branch
        [void](Enable-SgWindowsDeveloperChannel -ShipGlowsRoot $developerRoot -RepositoryUrl $RepoUrl -TargetHome $env:USERPROFILE -ConfirmChannelSwitch)
        Write-Info 'Codex now uses the live ShipGlows maintainer skill channel. Start a new Codex session to load it.'
    }
    Write-Info 'Validated runtime activation completed.'
} finally { Remove-PathIfPresent $tempRoot }

Write-Host ''
Write-Host 'ShipGlows native Windows installation completed.' -ForegroundColor Green
if ($InstallMode -eq 'local') {
    Write-Host 'Next: tunnel -Port 3001' -ForegroundColor Green
} else {
    Write-Host 'For local projects: s (or shipglows-dev)' -ForegroundColor Green
}
