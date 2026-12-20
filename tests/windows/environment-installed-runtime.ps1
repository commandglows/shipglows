$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$bootstrap = Join-Path $root 'install-shipglows.ps1'
$installer = Join-Path $root 'cli\windows\install-devserver.ps1'
$entrypoint = Join-Path $root 'cli\windows\shipglows-devserver.ps1'
$environmentSource = Join-Path $root 'cli\environment'
$tempRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-environment-installed-runtime-' + [guid]::NewGuid().ToString('N'))

function Assert-Contains([string]$Text, [string]$Pattern, [string]$Message) {
    if ($Text -notmatch $Pattern) { throw $Message }
}

function Import-BootstrapExtractionFunction([string]$Path) {
    $tokens = $null
    $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$tokens, [ref]$errors)
    if ($errors.Count -gt 0) { throw 'Could not parse the Windows bootstrap for extraction proof.' }
    $functionAst = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Extract-ShipglowsWindowsFiles' }, $true)
    if (-not $functionAst) { throw 'Windows bootstrap extraction function was not found.' }
    return $functionAst.Extent.Text
}

function Import-NamedFunction([string]$Path, [string]$Name) {
    $tokens = $null; $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$tokens, [ref]$errors)
    if ($errors.Count -gt 0) { throw "Could not parse function source: $Path" }
    $functionAst = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $Name }, $true)
    if (-not $functionAst) { throw "Function was not found: $Name" }
    return $functionAst.Extent.Text
}

function Fail([string]$Message) { throw $Message }

try {
    $bootstrapText = [IO.File]::ReadAllText($bootstrap)
    $installerText = [IO.File]::ReadAllText($installer)
    # The closed runtime payload is declared once, in the manifest; installers derive from it.
    $runtimeManifest = [IO.File]::ReadAllText((Join-Path $root 'cli\windows\ShipGlows.RuntimeFiles.json')) | ConvertFrom-Json
    Assert-Contains $bootstrapText 'cli/windows/ShipGlows\\\.RuntimeFiles\\\.json' 'Windows bootstrap does not derive its closed package from the runtime manifest.'
    Assert-Contains $installerText "'ShipGlows\.RuntimeFiles\.json'" 'Native installer does not derive runtime/bin from the runtime manifest.'
    foreach ($cliFile in @('private_data.py','shipglows_readwise.py','readwise_oauth.py')) { if (@($runtimeManifest.cli) -notcontains $cliFile) { throw "Runtime manifest omits cli/$cliFile." } }
    if (@($runtimeManifest.environment) -notcontains 'shipglows_environment.py') { throw 'Runtime manifest omits the environment package.' }
    foreach ($lab in @('ShipGlows.ExtensionLab.js','ShipGlows.ObsidianLab.js')) {
        if (@($runtimeManifest.windows) -notcontains $lab -or @($runtimeManifest.bin) -notcontains $lab) { throw "Runtime manifest does not ship $lab in cli/windows and runtime/bin." }
    }
    foreach ($binFile in @($runtimeManifest.bin)) { if (@($runtimeManifest.windows) -notcontains $binFile) { throw "Runtime manifest copies $binFile to bin without shipping it." } }
    foreach ($declared in @(@($runtimeManifest.windows | ForEach-Object { "cli\windows\$_" }) + @($runtimeManifest.environment | ForEach-Object { "cli\environment\$_" }) + @($runtimeManifest.cli | ForEach-Object { "cli\$_" }))) {
        if (-not (Test-Path -LiteralPath (Join-Path $root $declared) -PathType Leaf)) { throw "Runtime manifest declares a file the checkout does not have: $declared" }
    }
    Assert-Contains $bootstrapText 'environmentDirectory\s*=\s*Join-Path\s+\$ShipglowsDir' 'Windows bootstrap does not target the selected runtime.'
    Assert-Contains $bootstrapText "'cli\\environment'" 'Windows bootstrap does not target runtime\cli\environment.'
    Assert-Contains $installerText "cli\\environment\\shipglows_environment\.py" 'Native installer does not validate the packaged environment command.'
    Assert-Contains $installerText "cli\\environment\\schemas\\shipglows-environment-v1\.schema\.json" 'Native installer does not validate the packaged environment schema.'
    Assert-Contains $installerText 'ShipGlows\.PowerShellBootstrap\.ps1' 'Native command wrappers do not route through the managed PowerShell bootstrap.'
    Assert-Contains $installerText '\$Name -in @\(''npm'',''npx'',''corepack'',''pnpm''\)' 'Node command wrappers do not scope native Rust activation to package-manager children.'
    Assert-Contains $installerText 'RUSTUP_TOOLCHAIN=__SHIPGLOWS_RUST_VERSION__' 'Node command wrappers do not activate the validated Rust baseline for native Tauri children.'
    Assert-Contains $installerText "Replace\('__SHIPGLOWS_RUST_VERSION__', \[string\]\(Get-SgToolCatalogEntry 'rust'" 'Node command wrappers do not take the Rust baseline from the shared tool catalog.'
    Assert-Contains $installerText 'CARGO=%USERPROFILE%\\\.cargo\\bin\\cargo\.exe' 'Node command wrappers do not expose a native Cargo proxy to Tauri.'
    Assert-Contains $installerText 'setlocal DisableDelayedExpansion' 'Application wrappers leak their child activation environment into the caller.'
    Assert-Contains ([IO.File]::ReadAllText($entrypoint)) "PSEdition -ne 'Core'" 'The installed frontend source does not refuse direct Desktop execution.'

    Invoke-Expression (Import-NamedFunction $installer 'Assert-SgEnvironmentPythonPackage')
    $pythonCommand = Get-Command python.exe -ErrorAction Stop
    Assert-SgEnvironmentPythonPackage -PythonPath $pythonCommand.Source -EnvironmentDirectory $environmentSource

    Invoke-Expression (Import-BootstrapExtractionFunction $bootstrap)
    $archiveSource = Join-Path $tempRoot 'archive-source\shipglows-test'
    $archiveWindows = Join-Path $archiveSource 'cli\windows'
    $archiveEnvironment = Join-Path $archiveSource 'cli\environment'
    $archiveLocal = Join-Path $archiveSource 'local'
    New-Item -ItemType Directory -Path $archiveWindows,(Join-Path $archiveEnvironment 'schemas'),$archiveLocal -Force | Out-Null
    # The fixture archive is the checkout's declared payload plus an undeclared decoy the installer must leave out.
    $declaredArchivePaths = @(@($runtimeManifest.windows | ForEach-Object { "cli/windows/$_" }) + @($runtimeManifest.environment | ForEach-Object { "cli/environment/$_" }) + @($runtimeManifest.cli | ForEach-Object { "cli/$_" }) + @($runtimeManifest.tools | ForEach-Object { "tools/$_" }) + @('shipglows-version.json'))
    foreach ($declared in $declaredArchivePaths) {
        $fixtureDestination = Join-Path $archiveSource $declared.Replace('/','\')
        New-Item -ItemType Directory -Path (Split-Path -Parent $fixtureDestination) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $root $declared.Replace('/','\')) -Destination $fixtureDestination
    }
    Copy-Item -LiteralPath (Join-Path $root 'local\install_local.ps1') -Destination (Join-Path $archiveLocal 'install_local.ps1')
    [IO.File]::WriteAllText((Join-Path $archiveWindows 'undeclared-decoy.txt'), 'not part of the runtime')
    $archive = Join-Path $tempRoot 'complete.zip'
    & (Join-Path $env:WINDIR 'System32\tar.exe') -a -cf $archive -C (Split-Path $archiveSource -Parent) (Split-Path $archiveSource -Leaf)
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the complete installer fixture archive.' }
    $extract = Join-Path $tempRoot 'archive-extract'
    New-Item -ItemType Directory -Path $extract | Out-Null
    $entries = @(Extract-ShipglowsWindowsFiles -ArchivePath $archive -DestinationPath $extract -FullMode $true)
    $recallScript = Get-ChildItem -LiteralPath $extract -Filter 'memory_search.py' -Recurse -File | Select-Object -First 1
    if (-not $recallScript) { throw 'Packaged memory search is missing.' }
    $recallResult = & python -B $recallScript.FullName --project-root $extract --query 'example' | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $null -eq $recallResult -or $recallResult.matches.Count -ne 0) { throw 'Packaged memory search failed.' }
    if ($entries.Count -ne $declaredArchivePaths.Count) { throw "Installer extracted $($entries.Count) files instead of the $($declaredArchivePaths.Count) the runtime manifest declares." }
    if ($entries -match 'undeclared-decoy\.txt$') { throw 'Installer extracted a file the runtime manifest does not declare.' }
    if (-not ($entries -match 'ShipGlows\.CliLauncher\.cs$')) { throw 'Installer did not extract the native CLI launcher source.' }
    if (-not ($entries -match 'ShipGlows\.ExtensionLab\.js$')) { throw 'Installer did not extract the Extension Lab runtime.' }
    if (-not ($entries -match 'ShipGlows\.ObsidianLab\.js$')) { throw 'Installer did not extract the Obsidian Lab runtime.' }
    if (-not ($entries -match 'shipglows-environment-provider[.]ps1$')) { throw 'Installer did not extract the closed Windows environment provider.' }
    if (-not ($entries -match 'ShipGlows\.DeveloperCorpus\.psm1$')) { throw 'Installer did not extract the developer corpus channel module.' }
    if (-not ($entries -match 'ShipGlows\.RuntimeStatus\.psm1$') -or -not ($entries -match 'shipglows-version\.json$')) { throw 'Installer did not extract the runtime-status module and version metadata.' }
    if (-not ($entries -match 'shipglows\.ps1$')) { throw 'Installer did not extract the ShipGlows command entrypoint.' }
    if (-not ($entries -match 'private_data\.py$')) { throw 'Installer did not extract the private-data control plane.' }
    if (-not ($entries -match 'preparation\.py$')) { throw 'Installer did not extract the environment preparation engine.' }
    if (-not ($entries -match 'ShipGlows\.WslTurso\.psm1$')) { throw 'Installer did not extract the WSL and Turso module.' }
    if (-not ($entries -match 'install-turso-cloud\.sh$')) { throw 'Installer did not extract the pinned Turso Cloud installer.' }
    if (-not (Test-Path -LiteralPath (Join-Path $extract 'shipglows-test\cli\environment\schemas\shipglows-environment-v1.schema.json') -PathType Leaf)) { throw 'Installer did not extract the environment schema.' }
    $installedDevServerModule = Join-Path $extract 'shipglows-test\cli\windows\ShipGlows.DevServer.psm1'
    $installedMobileModule = Join-Path $extract 'shipglows-test\cli\windows\ShipGlows.MobileToolchain.psm1'
    Assert-Contains ([IO.File]::ReadAllText($installedMobileModule)) 'function Get-SgTauriRustWrapperContent' 'Packaged runtime lost the disposable Rust activation wrappers.'
    if (-not (Test-Path -LiteralPath (Join-Path $extract 'shipglows-test\cli\windows\ShipGlows.ExtensionLab.js') -PathType Leaf)) { throw 'Packaged cli/windows omitted the Extension Lab runtime.' }
    if (-not (Test-Path -LiteralPath (Join-Path $extract 'shipglows-test\cli\windows\ShipGlows.ObsidianLab.js') -PathType Leaf)) { throw 'Packaged cli/windows omitted the Obsidian Lab runtime.' }

    $localExtract = Join-Path $tempRoot 'local-archive-extract'
    New-Item -ItemType Directory -Path $localExtract | Out-Null
    $localEntries = @(Extract-ShipglowsWindowsFiles -ArchivePath $archive -DestinationPath $localExtract -FullMode $false)
    if ($localEntries.Count -ne 2) { throw "Local installer extracted $($localEntries.Count) files instead of the installer and version metadata." }
    if (-not (Test-Path -LiteralPath (Join-Path $localExtract 'shipglows-test\local\install_local.ps1') -PathType Leaf)) { throw 'Local installer extraction omitted install_local.ps1.' }
    if (-not (Test-Path -LiteralPath (Join-Path $localExtract 'shipglows-test\shipglows-version.json') -PathType Leaf)) { throw 'Local installer extraction omitted shipglows-version.json.' }

    Remove-Item -LiteralPath (Join-Path $archiveWindows 'ShipGlows.FlutterSupervisor.ps1') -Force
    $incompleteArchive = Join-Path $tempRoot 'incomplete.zip'
    & (Join-Path $env:WINDIR 'System32\tar.exe') -a -cf $incompleteArchive -C (Split-Path $archiveSource -Parent) (Split-Path $archiveSource -Leaf)
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the incomplete installer fixture archive.' }
    $rejected = $false
    try { [void](Extract-ShipglowsWindowsFiles -ArchivePath $incompleteArchive -DestinationPath $extract -FullMode $true) }
    catch { $rejected = $_.Exception.Message -match 'The ShipGlows archive is missing runtime files declared in ShipGlows\.RuntimeFiles\.json: cli/windows/ShipGlows\.FlutterSupervisor\.ps1$' }
    if (-not $rejected) { throw 'Installer accepted an incomplete environment package archive.' }

    $runtime = Join-Path $tempRoot 'runtime'
    $bin = Join-Path $runtime 'bin'
    $environmentDestination = Join-Path $runtime 'cli\environment'
    $project = Join-Path $tempRoot 'unmanaged-project'
    $state = Join-Path $tempRoot 'state'
    $workspace = Join-Path $tempRoot 'workspace-must-not-exist'
    $localAppData = Join-Path $tempRoot 'localappdata-must-not-exist'
    New-Item -ItemType Directory -Path $bin,$environmentDestination,$project | Out-Null
    Copy-Item -LiteralPath $entrypoint -Destination (Join-Path $bin 'shipglows-devserver.ps1')
    Copy-Item -Path (Join-Path $environmentSource '*') -Destination $environmentDestination -Recurse

    $previousState = $env:SHIPGLOWS_ENVIRONMENT_STATE_ROOT
    $previousWorkspace = $env:SHIPGLOWS_WINDOWS_WORKSPACE
    $previousLocalAppData = $env:LOCALAPPDATA
    $env:SHIPGLOWS_ENVIRONMENT_STATE_ROOT = $state
    $env:SHIPGLOWS_WINDOWS_WORKSPACE = $workspace
    $env:LOCALAPPDATA = $localAppData
    try {
        $python = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
        $output = & $python (Join-Path $environmentDestination 'shipglows_environment.py') inspect --project $project 2>&1
        if ($LASTEXITCODE -ne 0) { throw "Installed runtime inspect failed: $($output -join [Environment]::NewLine)" }
        $result = ($output -join [Environment]::NewLine) | ConvertFrom-Json
        if ($result.command -ne 'inspect' -or $result.desired.project.root -ne [IO.Path]::GetFullPath($project) -or $result.desired.management -ne 'unmanaged') { throw 'Installed runtime returned an unexpected inspect result.' }
        if (Test-Path -LiteralPath $workspace) { throw 'Installed runtime inspect initialized the DevServer workspace.' }
        if (Test-Path -LiteralPath $state) { throw 'Installed runtime inspect wrote environment state.' }
        if (Test-Path -LiteralPath $localAppData) { throw 'Installed runtime inspect initialized DevServer registry or menu-cache state.' }
    } finally {
        $env:SHIPGLOWS_ENVIRONMENT_STATE_ROOT = $previousState
        $env:SHIPGLOWS_WINDOWS_WORKSPACE = $previousWorkspace
        $env:LOCALAPPDATA = $previousLocalAppData
    }

    Write-Host 'Windows packaged environment control plane: OK (installed s env adapter requires post-install live proof)' -ForegroundColor Green
} finally {
    if (Test-Path -LiteralPath $tempRoot) { Remove-Item -LiteralPath $tempRoot -Recurse -Force }
}
