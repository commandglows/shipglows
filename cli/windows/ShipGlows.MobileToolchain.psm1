Set-StrictMode -Version Latest

if (-not ('ShipGlowsNativeFile' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ShipGlowsNativeFile {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern bool MoveFileEx(string existingFileName, string newFileName, int flags);
}
'@
}

if (-not ('ShipGlowsPipeCapture' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;
// Reads a redirected stream incrementally so text already written is available
// even when a grandchild keeps the pipe open and EOF never arrives.
public sealed class ShipGlowsPipeCapture {
    private readonly StringBuilder buffer = new StringBuilder();
    private readonly object gate = new object();
    private readonly Task completion;
    public ShipGlowsPipeCapture(TextReader reader) {
        completion = Task.Factory.StartNew(() => {
            var chunk = new char[4096];
            try {
                int count;
                while ((count = reader.Read(chunk, 0, chunk.Length)) > 0) {
                    lock (gate) { buffer.Append(chunk, 0, count); }
                }
            } catch (Exception) { }
        }, TaskCreationOptions.LongRunning);
    }
    public bool WaitForEof(int milliseconds) {
        try { return completion.Wait(Math.Max(0, milliseconds)); } catch (Exception) { return true; }
    }
    public string Text { get { lock (gate) { return buffer.ToString(); } } }
}
'@
}

function Move-SgAtomicReplace([string]$SourcePath, [string]$DestinationPath) {
    if (-not [ShipGlowsNativeFile]::MoveFileEx($SourcePath,$DestinationPath,9)) {
        throw "Atomic file replacement failed with Win32 error $([Runtime.InteropServices.Marshal]::GetLastWin32Error())."
    }
}

function Get-SgTauriAndroidBaseline {
    [pscustomobject]@{
        Schema = 'shipglows.tauri-android-baseline/v1'
        ValidatedAt = '2026-08-17'
        RustToolchainVersion = [string](Get-SgToolCatalogEntry 'rust' -RequiredField version).version
        RustTargets = @('aarch64-linux-android','armv7-linux-androideabi','i686-linux-android','x86_64-linux-android')
        TauriCliVersion = [string](Get-SgToolCatalogEntry 'tauri-cli' -RequiredField version).version
        TauriApiVersion = '2.11.1'
        TauriRustVersion = '2.11.5'
        TauriBuildVersion = '2.6.3'
        AndroidApiLevel = 36
        BuildToolsVersion = '36.0.0'
        NdkVersion = '29.0.14206865'
    }
}

function Test-SgExactVersionCoordinate([string]$Value) {
    return -not [string]::IsNullOrWhiteSpace($Value) -and $Value -match '^\d+(?:[.]\d+){1,3}(?:-[0-9A-Za-z.-]+)?$'
}

function Get-SgTauriAndroidProjectState {
    param(
        [Parameter(Mandatory=$true)][string]$Workspace,
        $Baseline = (Get-SgTauriAndroidBaseline),
        [int]$MaxDirectories = 5000,
        [int]$MaxDepth = 4,
        [long]$MaxManifestBytes = 2097152
    )
    if ($MaxDirectories -lt 1 -or $MaxDepth -lt 0 -or $MaxManifestBytes -lt 1 -or $MaxManifestBytes -gt 8MB) { throw 'Invalid bounded Tauri inspection limits.' }
    $root = [IO.Path]::GetFullPath($Workspace)
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { throw "Tauri inspection root is unavailable: $root" }
    $queue = New-Object Collections.Generic.Queue[object]
    $queue.Enqueue([pscustomobject]@{ Path=$root; Depth=0 })
    $candidates = New-Object Collections.Generic.List[object]
    $visited = 0
    $limitReached = $false
    while ($queue.Count -gt 0) {
        if ($visited -ge $MaxDirectories) { $limitReached=$true; break }
        $current = $queue.Dequeue(); $visited++
        $packagePath = Join-Path $current.Path 'package.json'
        $cargoPath = Join-Path $current.Path 'src-tauri\Cargo.toml'
        $packageText = if (Test-Path -LiteralPath $packagePath -PathType Leaf) { Read-SgBoundedManifestText $packagePath $MaxManifestBytes } else { '' }
        $cargoText = if (Test-Path -LiteralPath $cargoPath -PathType Leaf) { Read-SgBoundedManifestText $cargoPath $MaxManifestBytes } else { '' }
        $packageMarker = $packageText -match '"@tauri-apps/(?:api|cli)"\s*:'
        $cargoMarker = $cargoText -match '(?m)^\s*tauri\s*='
        if ($packageMarker -or $cargoMarker -or (Test-Path -LiteralPath (Join-Path $current.Path 'src-tauri\tauri.conf.json') -PathType Leaf)) {
            $candidates.Add([pscustomobject]@{ Root=$current.Path; PackagePath=$packagePath; PackageText=$packageText; CargoPath=$cargoPath; CargoText=$cargoText })
        }
        if ($current.Depth -ge $MaxDepth) { continue }
        foreach ($directory in @(Get-ChildItem -LiteralPath $current.Path -Directory -Force -ErrorAction SilentlyContinue | Sort-Object Name)) {
            if ($directory.Name -in @('.git','node_modules','target','build','.dart_tool','.venv','.idea')) { continue }
            if (($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
            $queue.Enqueue([pscustomobject]@{ Path=$directory.FullName; Depth=$current.Depth + 1 })
        }
    }
    if ($candidates.Count -eq 0) {
        return [pscustomobject]@{ IsTauri=$false; Status='unknown'; ProjectRoot=''; Differences=@(); Unknown=@('tauri-project'); DirectoriesVisited=$visited; ScanLimitReached=$limitReached }
    }
    $candidate = $candidates | Sort-Object Root | Select-Object -First 1
    $observed = [ordered]@{ TauriCli=''; TauriApi=''; CargoTauri=''; CargoTauriBuild=''; RustMsrv=''; AndroidApiLevel=''; BuildToolsVersion=''; NdkVersion='' }
    $invalid = New-Object Collections.Generic.List[string]
    if ($candidate.PackageText) {
        try {
            $package = $candidate.PackageText | ConvertFrom-Json -ErrorAction Stop
            foreach ($sectionName in @('dependencies','devDependencies')) {
                $section = $package.$sectionName
                if (-not $section) { continue }
                $cli = $section.PSObject.Properties['@tauri-apps/cli']; if ($cli) { $observed.TauriCli=[string]$cli.Value }
                $api = $section.PSObject.Properties['@tauri-apps/api']; if ($api) { $observed.TauriApi=[string]$api.Value }
            }
        } catch { $invalid.Add('package.json') }
    }
    if ($candidate.CargoText) {
        $rustMatch = [regex]::Match($candidate.CargoText, '(?m)^\s*rust-version\s*=\s*"(?<value>[^"]+)"')
        if ($rustMatch.Success) { $observed.RustMsrv=$rustMatch.Groups['value'].Value }
        $tauriMatch = [regex]::Match($candidate.CargoText, '(?m)^\s*tauri\s*=\s*(?:"(?<simple>[^"]+)"|\{[^}\r\n]*version\s*=\s*"(?<table>[^"]+)")')
        if ($tauriMatch.Success) { $observed.CargoTauri=if($tauriMatch.Groups['simple'].Success){$tauriMatch.Groups['simple'].Value}else{$tauriMatch.Groups['table'].Value} }
        $tauriBuildMatch = [regex]::Match($candidate.CargoText, '(?m)^\s*tauri-build\s*=\s*(?:"(?<simple>[^"]+)"|\{[^}\r\n]*version\s*=\s*"(?<table>[^"]+)")')
        if ($tauriBuildMatch.Success) { $observed.CargoTauriBuild=if($tauriBuildMatch.Groups['simple'].Success){$tauriBuildMatch.Groups['simple'].Value}else{$tauriBuildMatch.Groups['table'].Value} }
    }
    $androidRoot = Join-Path $candidate.Root 'src-tauri\gen\android'
    if (Test-Path -LiteralPath $androidRoot -PathType Container) {
        foreach ($gradle in @(Get-ChildItem -LiteralPath $androidRoot -File -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '[.]gradle(?:[.]kts)?$' } | Sort-Object FullName)) {
            if (($gradle.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or $gradle.Length -gt $MaxManifestBytes) { continue }
            $text = Read-SgBoundedManifestText $gradle.FullName $MaxManifestBytes
            if (-not $observed.AndroidApiLevel) { $m=[regex]::Match($text,'\bcompileSdk(?:Version)?\s*(?:=\s*)?(?<value>\d+)'); if($m.Success){$observed.AndroidApiLevel=$m.Groups['value'].Value} }
            if (-not $observed.BuildToolsVersion) { $m=[regex]::Match($text,'\bbuildToolsVersion\s*(?:=\s*)?"(?<value>[^"]+)"'); if($m.Success){$observed.BuildToolsVersion=$m.Groups['value'].Value} }
            if (-not $observed.NdkVersion) { $m=[regex]::Match($text,'\bndkVersion\s*(?:=\s*)?"(?<value>[^"]+)"'); if($m.Success){$observed.NdkVersion=$m.Groups['value'].Value} }
        }
    }
    $expected = [ordered]@{ TauriCli=[string]$Baseline.TauriCliVersion; TauriApi=[string]$Baseline.TauriApiVersion; CargoTauri=[string]$Baseline.TauriRustVersion; CargoTauriBuild=[string]$Baseline.TauriBuildVersion; AndroidApiLevel=[string]$Baseline.AndroidApiLevel; BuildToolsVersion=[string]$Baseline.BuildToolsVersion; NdkVersion=[string]$Baseline.NdkVersion }
    $differences = New-Object Collections.Generic.List[string]
    $unknown = New-Object Collections.Generic.List[string]
    $hostOwnedOptional = @('BuildToolsVersion','NdkVersion')
    foreach ($name in $expected.Keys) {
        $raw = [string]$observed[$name]
        if ([string]::IsNullOrWhiteSpace($raw)) {
            if ($name -notin $hostOwnedOptional) { $differences.Add("$name`: missing -> $($expected[$name])") }
            continue
        }
        $normalized = if ($name -in @('CargoTauri','CargoTauriBuild')) { $raw.TrimStart('=') } else { $raw }
        $valid = if ($name -eq 'AndroidApiLevel') { $normalized -match '^\d+$' } else { Test-SgExactVersionCoordinate $normalized }
        if (-not $valid) { $unknown.Add($name); continue }
        if ($normalized -ne [string]$expected[$name]) { $differences.Add("$name`: $normalized -> $($expected[$name])") }
    }
    $rustMsrv = [string]$observed.RustMsrv
    if ([string]::IsNullOrWhiteSpace($rustMsrv) -or -not (Test-SgExactVersionCoordinate $rustMsrv)) { $unknown.Add('RustMsrv') }
    elseif ([version]$rustMsrv -gt [version]$Baseline.RustToolchainVersion) { $differences.Add("RustMsrv: $rustMsrv exceeds validated toolchain $($Baseline.RustToolchainVersion)") }
    foreach ($name in $invalid) { $unknown.Add($name) }
    $status = if ($invalid.Count -gt 0 -or $limitReached) { 'unknown' } elseif ($differences.Count -gt 0) { 'migration_required' } elseif ($unknown.Count -gt 0) { 'unknown' } else { 'ready' }
    [pscustomobject]@{ IsTauri=$true; Status=$status; ProjectRoot=[IO.Path]::GetFullPath($candidate.Root); Differences=@($differences | Sort-Object); Unknown=@($unknown | Sort-Object -Unique); DirectoriesVisited=$visited; ScanLimitReached=$limitReached }
}

function New-SgTauriAndroidMigrationHandoff {
    param([Parameter(Mandatory=$true)]$ProjectState, $Baseline = (Get-SgTauriAndroidBaseline))
    if (-not $ProjectState.IsTauri -or $ProjectState.Status -ne 'migration_required') { throw 'A migration handoff requires a Tauri project in migration_required state.' }
    [pscustomobject]@{
        Schema = 'shipglows.tauri-android-migration-handoff/v1'
        Action = 'offer_codex'
        ProjectRoot = [IO.Path]::GetFullPath([string]$ProjectState.ProjectRoot)
        TargetBaseline = [pscustomobject]@{ RustToolchainVersion=[string]$Baseline.RustToolchainVersion; TauriCliVersion=[string]$Baseline.TauriCliVersion; TauriApiVersion=[string]$Baseline.TauriApiVersion; TauriRustVersion=[string]$Baseline.TauriRustVersion; TauriBuildVersion=[string]$Baseline.TauriBuildVersion; AndroidApiLevel=[int]$Baseline.AndroidApiLevel; BuildToolsVersion=[string]$Baseline.BuildToolsVersion; NdkVersion=[string]$Baseline.NdkVersion }
        Differences = @($ProjectState.Differences | ForEach-Object { [string]$_ } | Sort-Object -Unique)
        ProjectMutationAuthorized = $false
        Prompt = 'Open Codex in this project to perform and verify the migration?'
    }
}

function Get-SgTauriMiseConfig {
    param($Baseline = (Get-SgTauriAndroidBaseline))
    if (-not (Test-SgExactVersionCoordinate ([string]$Baseline.RustToolchainVersion))) { throw 'Tauri Rust toolchain baseline must be exact.' }
    $targets = @($Baseline.RustTargets)
    if ($targets.Count -ne 4 -or @($targets | Where-Object { $_ -notmatch '^[a-z0-9_]+-[a-z0-9_]+-android(?:eabi)?$' }).Count -gt 0) { throw 'Tauri Rust Android targets are invalid.' }
    $quotedTargets = @($targets | ForEach-Object { '"' + $_ + '"' }) -join ', '
    return "[tools]`nrust = { version = `"$($Baseline.RustToolchainVersion)`", profile = `"default`", targets = [$quotedTargets] }`n"
}

function Get-SgTauriAndroidHostPlan {
    param(
        [bool]$TauriDetected,
        [bool]$MiseReady,
        [bool]$RustReady,
        [bool]$NdkReady,
        [bool]$MigrationRequired = $false,
        [bool]$Interactive = $false,
        [bool]$CodexReady = $false,
        [string]$CodexChoice = '',
        $Baseline = (Get-SgTauriAndroidBaseline)
    )
    if (-not $TauriDetected) {
        return [pscustomobject]@{ Status='not_applicable'; NeedMise=$false; NeedRust=$false; NeedNdk=$false; AndroidPackages=@(); OfferCodex=$false; OpenCodex=$false; ProjectMutationAuthorized=$false }
    }
    $offerCodex = $MigrationRequired -and $Interactive -and $CodexReady
    [pscustomobject]@{
        Status = if ($MigrationRequired) { 'migration_required' } elseif ($MiseReady -and $RustReady -and $NdkReady) { 'ready' } else { 'pending' }
        NeedMise = -not $MiseReady
        NeedRust = -not $RustReady
        NeedNdk = -not $NdkReady
        AndroidPackages = @('platform-tools',"platforms;android-$($Baseline.AndroidApiLevel)","build-tools;$($Baseline.BuildToolsVersion)","ndk;$($Baseline.NdkVersion)")
        OfferCodex = $offerCodex
        OpenCodex = $offerCodex -and $CodexChoice.Trim().ToLowerInvariant() -in @('y','yes')
        ProjectMutationAuthorized = $false
    }
}

function Get-SgAndroidCoordinates {
    [pscustomobject]@{
        ApiLevel = 36
        PlatformPackage = 'platforms;android-36'
        BuildToolsVersion = '36.0.0'
        BuildToolsPackage = 'build-tools;36.0.0'
        SystemImagePackage = 'system-images;android-36;google_apis;x86_64'
        AvdName = 'ShipGlows_API_36'
    }
}

function Test-SgSupportedAndroidArchitecture {
    param([bool]$Is64BitOperatingSystem = [Environment]::Is64BitOperatingSystem, [string]$Architecture = $env:PROCESSOR_ARCHITECTURE)
    return $Is64BitOperatingSystem -and $Architecture -match '^(?i:AMD64|x86_64)$'
}

function Get-SgAndroidInstallPlan {
    param([bool]$Interactive, [bool]$EmulatorSupported, [string]$EmulatorChoice = '', [bool]$EmulatorReady = $false)
    $ask = $Interactive -and -not $EmulatorReady
    $installEmulator = $ask -and $EmulatorChoice.Trim().ToLowerInvariant() -in @('y','yes')
    [pscustomobject]@{
        AskEmulator = $ask
        InstallEmulator = $installEmulator
        EmulatorReady = $EmulatorReady
        AccelerationProven = $EmulatorSupported
        AccelerationWarning = $ask -and -not $EmulatorSupported
        PhysicalDeviceAlternative = -not $installEmulator
        LicensesPending = -not $Interactive
        LicenseCommand = 'sdkmanager --licenses'
    }
}

function Get-SgWindowsIdeInstallPlan {
    param(
        [bool]$Interactive,
        [bool]$AndroidStudioReady,
        [bool]$VisualStudioCppReady,
        [string]$Choice = ''
    )
    $missing = New-Object Collections.Generic.List[string]
    if (-not $AndroidStudioReady) { $missing.Add('Android Studio') }
    if (-not $VisualStudioCppReady) { $missing.Add('Visual Studio Community with Desktop development with C++') }
    $ask = $Interactive -and $missing.Count -gt 0
    $accepted = $ask -and $Choice.Trim().ToLowerInvariant() -in @('y','yes')
    [pscustomobject]@{
        Ask = $ask
        Missing = $missing.ToArray()
        InstallAndroidStudio = $accepted -and -not $AndroidStudioReady
        InstallVisualStudioCpp = $accepted -and -not $VisualStudioCppReady
        Status = if ($missing.Count -eq 0) { 'ready' } elseif ($accepted) { 'install' } else { 'pending' }
    }
}

function Get-SgAndroidStudioState {
    param([string[]]$CandidatePaths)
    foreach ($candidate in @($CandidatePaths | Where-Object { $_ })) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return [pscustomobject]@{ Ready=$true; Path=[IO.Path]::GetFullPath($candidate) }
        }
    }
    return [pscustomobject]@{ Ready=$false; Path='' }
}

function Get-SgVisualStudioCppState {
    param([string]$VsWherePath, [scriptblock]$Runner = $null)
    if ([string]::IsNullOrWhiteSpace($VsWherePath) -or -not (Test-Path -LiteralPath $VsWherePath -PathType Leaf)) {
        return [pscustomobject]@{ Installed=$false; WorkloadReady=$false; Ready=$false; InstallationPath='' }
    }
    $baseArguments = @('-latest','-products','Microsoft.VisualStudio.Product.Community','-property','installationPath')
    $installedResult = Invoke-SgDiagnosticCommand -File $VsWherePath -Arguments $baseArguments -Runner $Runner -TimeoutSeconds 30
    $installationPath = if (-not $installedResult.TimedOut -and $installedResult.ExitCode -eq 0) { ([string]$installedResult.Output).Trim() } else { '' }
    $installed = $installationPath -and (Test-Path -LiteralPath (Join-Path $installationPath 'Common7\IDE\devenv.exe') -PathType Leaf)
    $workloadArguments = @('-latest','-products','Microsoft.VisualStudio.Product.Community','-requires','Microsoft.VisualStudio.Workload.NativeDesktop','-property','installationPath')
    $workloadResult = Invoke-SgDiagnosticCommand -File $VsWherePath -Arguments $workloadArguments -Runner $Runner -TimeoutSeconds 30
    $workloadPath = if (-not $workloadResult.TimedOut -and $workloadResult.ExitCode -eq 0) { ([string]$workloadResult.Output).Trim() } else { '' }
    $workloadReady = $workloadPath -and (Test-Path -LiteralPath (Join-Path $workloadPath 'Common7\IDE\devenv.exe') -PathType Leaf)
    [pscustomobject]@{
        Installed = [bool]$installed
        WorkloadReady = [bool]$workloadReady
        Ready = [bool]($installed -and $workloadReady)
        InstallationPath = if ($workloadReady) { [IO.Path]::GetFullPath($workloadPath) } elseif ($installed) { [IO.Path]::GetFullPath($installationPath) } else { '' }
    }
}

function Get-SgAndroidProvisionPlan {
    param(
        [bool]$Interactive,
        [bool]$JdkReady,
        [bool]$CommandLineToolsReady,
        [bool]$LicensesAccepted,
        [string]$LicenseChoice = ''
    )
    $components = New-Object Collections.Generic.List[string]
    if (-not $JdkReady) { $components.Add('jdk17') }
    if (-not $CommandLineToolsReady) { $components.Add('android-command-line-tools') }
    foreach ($component in @('platform-tools','platform','build-tools')) { $components.Add($component) }
    $acceptedNow = $LicensesAccepted -or ($Interactive -and $LicenseChoice.Trim().ToLowerInvariant() -in @('y','yes'))
    [pscustomobject]@{
        Components = $components.ToArray()
        PromptLicenses = $Interactive -and -not $LicensesAccepted
        LicensesAccepted = $acceptedNow
        Status = if ($acceptedNow) { 'ready-to-install' } else { 'pending' }
        Reason = if ($acceptedNow) { '' } else { 'Android SDK license acceptance is pending.' }
    }
}

function Test-SgAndroidLicenseResult($Result) {
    return $null -ne $Result -and -not [bool]$Result.TimedOut -and [int]$Result.ExitCode -eq 0 -and [string]$Result.Output -match '(?im)^\s*All SDK package licenses accepted[.]?\s*$'
}

function Test-SgWindowsDeveloperMode {
    try {
        $value = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock' -Name AllowDevelopmentWithoutDevLicense -ErrorAction Stop
        return [int]$value -eq 1
    } catch { return $false }
}

function Get-SgDeveloperModeGuidancePlan {
    param([bool]$Interactive, [bool]$DeveloperModeReady, [string]$Choice = '')
    $ask = $Interactive -and -not $DeveloperModeReady
    [pscustomobject]@{
        Ask = $ask
        OpenSettings = $ask -and $Choice.Trim().ToLowerInvariant() -in @('y','yes')
        SettingsUri = 'ms-settings:developers'
        ChangeRegistry = $false
        Status = if ($DeveloperModeReady) { 'ready' } else { 'pending' }
    }
}

function Test-SgWindowsHypervisorEvidence {
    param([bool]$HypervisorPresent, [bool]$VirtualizationFirmwareEnabled, [bool]$VmMonitorModeExtensions, [bool]$SecondLevelAddressTranslationExtensions)
    return $HypervisorPresent -and $VirtualizationFirmwareEnabled -and $VmMonitorModeExtensions -and $SecondLevelAddressTranslationExtensions
}

function Test-SgAndroidAcceleration {
    param([string]$EmulatorPath, [scriptblock]$Runner = $null)
    if ([string]::IsNullOrWhiteSpace($EmulatorPath)) { return $false }
    $result = Invoke-SgDiagnosticCommand -File $EmulatorPath -Arguments @('-accel-check') -Runner $Runner -TimeoutSeconds 20
    return -not $result.TimedOut -and $result.ExitCode -eq 0 -and $result.Output -notmatch '(?i)not\s+(installed|usable|ready|supported)|unsupported|unavailable' -and $result.Output -match '(?i)(WHPX|Windows Hypervisor Platform).*(installed|usable|ready)|acceleration.*(usable|supported)'
}

function Get-SgEmulatorProvisionPlan {
    param([int]$ApiLevel = 36, [string]$Abi = 'x86_64', [string]$AvdName = 'ShipGlows_API_36')
    if ($ApiLevel -lt 21 -or $Abi -notin @('x86_64','arm64-v8a') -or $AvdName -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Invalid bounded Android emulator plan.' }
    [pscustomobject]@{ Packages=@('emulator',"system-images;android-$ApiLevel;google_apis;$Abi"); AvdName=$AvdName; Device='pixel_6' }
}

function Get-SgAndroidEmulatorProvisionState {
    param(
        [Parameter(Mandatory=$true)][string]$SdkRoot,
        [Parameter(Mandatory=$true)][string]$EmulatorPath,
        [Parameter(Mandatory=$true)][string]$ImagePackage,
        [Parameter(Mandatory=$true)][string]$AvdName,
        [scriptblock]$Runner = $null
    )
    $segments = @($ImagePackage -split ';')
    $invalidSegments = @($segments | Where-Object { $_ -notmatch '^[A-Za-z0-9_.-]+$' -or $_ -in @('.','..') })
    if ($segments.Count -ne 4 -or $segments[0] -ne 'system-images' -or $invalidSegments.Count -gt 0) {
        throw 'Invalid bounded Android system-image package.'
    }
    $imagePackageXml = Join-Path $SdkRoot (Join-Path ($segments -join '\') 'package.xml')
    $emulatorInstalled = Test-Path -LiteralPath $EmulatorPath -PathType Leaf
    $imageInstalled = $false
    if (Test-Path -LiteralPath $imagePackageXml -PathType Leaf) {
        try { [void][xml][IO.File]::ReadAllText($imagePackageXml); $imageInstalled = $true } catch { $imageInstalled = $false }
    }
    $avdReady = $false
    if ($emulatorInstalled) {
        $list = Invoke-SgDiagnosticCommand -File $EmulatorPath -Arguments @('-list-avds') -Runner $Runner -TimeoutSeconds 30
        $avdReady = -not $list.TimedOut -and $list.ExitCode -eq 0 -and $list.Output -match "(?m)^$([regex]::Escape($AvdName))\r?$"
    }
    [pscustomobject]@{
        EmulatorInstalled = $emulatorInstalled
        ImageInstalled = $imageInstalled
        AvdReady = $avdReady
        Complete = $emulatorInstalled -and $imageInstalled -and $avdReady
        ImagePackagePath = $imagePackageXml
    }
}

function Get-SgFlutterInstallState {
    param([string]$FlutterRoot, [scriptblock]$Runner = $null)
    if (-not (Test-Path -LiteralPath $FlutterRoot -PathType Container)) { return [pscustomobject]@{ Status='absent'; Recovery='install'; FlutterPath=''; DartPath='' } }
    $flutter = Join-Path $FlutterRoot 'bin\flutter.bat'
    $dart = Join-Path $FlutterRoot 'bin\dart.bat'
    if (-not (Test-Path -LiteralPath $flutter -PathType Leaf) -or -not (Test-Path -LiteralPath $dart -PathType Leaf)) { return [pscustomobject]@{ Status='partial'; Recovery='quarantine'; FlutterPath=$flutter; DartPath=$dart } }
    $flutterVersion = Invoke-SgDiagnosticCommand $flutter @('--version') $Runner 600
    $dartVersion = Invoke-SgDiagnosticCommand $dart @('--version') $Runner 60
    $flutterReleaseEvidence = $flutterVersion.Output -match '(?im)^\s*Flutter\s+\d+'
    # Flutter abbreviates the framework revision in its human-readable version output.
    # Accept Git's normal minimum abbreviation while retaining the surrounding
    # detached-checkout and Dart evidence so an arbitrary user-branch label fails closed.
    $flutterDetachedEvidence = $flutterVersion.Output -match '(?im)^\s*Flutter\s+\u2022\s+channel\s+\[user-branch\]' -and $flutterVersion.Output -match '(?im)^\s*Framework\s+\u2022\s+revision\s+[0-9a-f]{7,40}\b' -and $flutterVersion.Output -match '(?im)^\s*Tools\s+\u2022\s+Dart\s+\d+'
    $ready = -not $flutterVersion.TimedOut -and -not $dartVersion.TimedOut -and $flutterVersion.ExitCode -eq 0 -and ($flutterReleaseEvidence -or $flutterDetachedEvidence) -and $dartVersion.ExitCode -eq 0 -and $dartVersion.Output -match '(?i)Dart SDK version'
    [pscustomobject]@{ Status=if($ready){'ready'}else{'partial'}; Recovery=if($ready){'none'}else{'quarantine'}; FlutterPath=$flutter; DartPath=$dart }
}

function Read-SgBoundedManifestText([string]$Path, [long]$MaxBytes = 2097152) {
    try {
        $file = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
        if (-not $file.PSIsContainer -and $file.Length -ge 0 -and $file.Length -le $MaxBytes) { return [IO.File]::ReadAllText($file.FullName) }
    } catch { }
    return ''
}

# Services the operator switched off on this machine, in ~/.shipglows/services.json:
# {"schemaVersion":1,"disabledServices":["supabase"]}. A disabled service gets no machine
# CLI, no agent MCP entry and no sign-in entry, whatever the projects contain.
$script:SgDisableableServices = @('Firebase','Supabase','Convex','Vercel','Clerk','Auth0')

function Get-SgDisabledServices {
    param([string]$Path = (Join-Path $env:USERPROFILE '.shipglows\services.json'))
    if ([string]::IsNullOrWhiteSpace($Path) -or -not [IO.File]::Exists($Path)) { return @() }
    try {
        $document = [IO.File]::ReadAllText($Path) | ConvertFrom-Json -ErrorAction Stop
        if (-not $document -or -not $document.PSObject.Properties['disabledServices']) { return @() }
        $requested = @($document.disabledServices | ForEach-Object { [string]$_ })
    } catch {
        Write-Warning "Service settings are unreadable and were ignored: $Path"
        return @()
    }
    $disabled = New-Object Collections.Generic.List[string]
    foreach ($name in $requested) {
        $canonical = @($script:SgDisableableServices | Where-Object { $_ -ieq $name.Trim() })
        if ($canonical.Count -eq 0) { Write-Warning "Unknown service in ${Path} ignored: $name"; continue }
        if (-not $disabled.Contains($canonical[0])) { $disabled.Add($canonical[0]) }
    }
    return $disabled.ToArray()
}

# The detected needs with every disabled service turned off; detection itself stays unchanged.
function Remove-SgDisabledServiceNeeds {
    param([Parameter(Mandatory=$true)]$Needs, [string[]]$Disabled = @())
    $copy = $Needs.PSObject.Copy()
    foreach ($name in @($Disabled)) { if ($copy.PSObject.Properties[$name]) { $copy.$name = $false } }
    return $copy
}

function Get-SgProjectServiceNeeds {
    param([Parameter(Mandatory=$true)][string]$Workspace, [int]$MaxDirectories = 5000)
    $root = [IO.Path]::GetFullPath($Workspace)
    $dart = $false
    $playwright = $false
    $github = $false
    $flutterFire = $false
    $firebase = $false
    $supabase = $false
    $convex = $false
    $vercel = $false
    $clerk = $false
    $auth0 = $false
    $doppler = $false
    $androidNative = $false
    $queue = New-Object Collections.Generic.Queue[object]
    $queue.Enqueue([pscustomobject]@{ Path=$root; Depth=0 })
    $visited = 0
    $limitReached = $false
    $gitProbe = $root
    while ($gitProbe) {
        if (Test-Path -LiteralPath (Join-Path $gitProbe '.git')) { $github = $true; break }
        $parent = Split-Path $gitProbe -Parent
        if (-not $parent -or $parent -eq $gitProbe) { break }
        $gitProbe = $parent
    }
    # Each directory is listed once and every marker is checked against that listing:
    # one Test-Path per marker cost 36 s on a 5000-directory workspace (2026-12-18).
    $skippedDirectories = [Collections.Generic.HashSet[string]]::new([string[]]@('.git','node_modules','.dart_tool','build','.venv','.idea'),[StringComparer]::OrdinalIgnoreCase)
    while ($queue.Count -gt 0) {
        if ($visited -ge $MaxDirectories) { $limitReached = $true; break }
        $current = $queue.Dequeue()
        $visited++
        $files = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        $directories = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        $children = New-Object Collections.Generic.List[string]
        try {
            foreach ($entry in ([IO.DirectoryInfo]::new($current.Path)).EnumerateFileSystemInfos()) {
                if (($entry.Attributes -band [IO.FileAttributes]::Directory) -eq 0) { [void]$files.Add($entry.Name); continue }
                [void]$directories.Add($entry.Name)
                if ($skippedDirectories.Contains($entry.Name) -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
                $children.Add($entry.FullName)
            }
        } catch { }
        if ($files.Contains('firebase.json') -or $files.Contains('.firebaserc')) { $firebase = $true }
        if ($directories.Contains('supabase') -and [IO.File]::Exists((Join-Path $current.Path 'supabase\config.toml'))) { $supabase = $true }
        if ($directories.Contains('convex') -or $files.Contains('convex.json')) { $convex = $true }
        if ($files.Contains('vercel.json') -or ($directories.Contains('.vercel') -and [IO.File]::Exists((Join-Path $current.Path '.vercel\project.json')))) { $vercel = $true }
        if ($files.Contains('doppler.yaml') -or $files.Contains('.doppler.yaml')) { $doppler = $true }
        if ($files.Contains('CMakeLists.txt') -and $current.Path -match '(?i)[\\/]android(?:[\\/]|$)') { $androidNative = $true }
        if ($files.Contains('package.json')) {
            try {
                $packageText = Read-SgBoundedManifestText (Join-Path $current.Path 'package.json')
                $playwright = $playwright -or $packageText -match '(?i)"(?:@playwright/test|playwright|astro|next|nuxt|react|react-dom|svelte|vue|vite|@angular/core|@remix-run/[^"/]+)"\s*:'
                $convex = $convex -or $packageText -match '(?i)"convex"\s*:'
                $vercel = $vercel -or $packageText -match '(?i)"(?:vercel|@astrojs/vercel)"\s*:|"[^"\r\n]*"\s*:\s*"[^"]*\bvercel\b'
                $clerk = $clerk -or $packageText -match '(?i)"(?:clerk|@clerk/[^"/]+)"\s*:'
                $auth0 = $auth0 -or $packageText -match '(?i)"(?:auth0|@auth0/[^"/]+)"\s*:'
                $doppler = $doppler -or $packageText -match '(?i)"[^"\r\n]*"\s*:\s*"[^"\r\n]*\bdoppler\s+run\b'
            } catch { }
        }
        foreach ($gradleName in @('build.gradle','build.gradle.kts')) {
            if ($files.Contains($gradleName)) {
                try { $androidNative = $androidNative -or (Read-SgBoundedManifestText (Join-Path $current.Path $gradleName)) -match '(?i)externalNativeBuild|ndkVersion|cmake\s*\{' } catch { }
            }
        }
        if ($files.Contains('pubspec.yaml')) {
            $pubspecText = Read-SgBoundedManifestText (Join-Path $current.Path 'pubspec.yaml')
            $dart = $true
            $playwright = $playwright -or $pubspecText -match '(?m)^\s*flutter\s*:\s*$|^\s*sdk\s*:\s*flutter\s*$'
            $flutterFire = $flutterFire -or [regex]::IsMatch($pubspecText, '(?m)^\s*(firebase_core|cloud_firestore|firebase_auth|firebase_[a-z0-9_]+)\s*:')
            $auth0 = $auth0 -or [regex]::IsMatch($pubspecText, '(?m)^\s*auth0_flutter\s*:')
        }
        if ($current.Depth -ge 4) { continue }
        foreach ($child in $children) { $queue.Enqueue([pscustomobject]@{ Path=$child; Depth=$current.Depth + 1 }) }
    }
    [pscustomobject]@{ Dart=[bool]$dart; Playwright=[bool]$playwright; GitHub=[bool]$github; Firebase=[bool]$firebase; FlutterFire=[bool]$flutterFire; Supabase=[bool]$supabase; Convex=[bool]$convex; Vercel=[bool]$vercel; Clerk=[bool]$clerk; Auth0=[bool]$auth0; Doppler=[bool]$doppler; AndroidNative=[bool]$androidNative; DirectoriesVisited=$visited; ScanLimitReached=$limitReached }
}

function Resolve-SgAndroidCommandLineToolsPackage {
    param([xml]$RepositoryXml, [string]$OfficialDownloadHtml, [string]$RepositoryBaseUrl = 'https://dl.google.com/android/repository/')
    if (-not $RepositoryBaseUrl.StartsWith('https://dl.google.com/android/repository/', [StringComparison]::OrdinalIgnoreCase)) { throw 'Android repository base URL is not official.' }
    if ([string]::IsNullOrWhiteSpace($OfficialDownloadHtml) -or $OfficialDownloadHtml.Length -gt 5MB) { throw 'Official Android SHA-256 download table is missing or unbounded.' }
    $officialSha256 = @{}
    foreach ($match in [regex]::Matches($OfficialDownloadHtml, '(?is)(?<file>commandlinetools-win-[0-9]+_latest[.]zip).{0,700}?(?<sha>[0-9a-f]{64})')) {
        $file = $match.Groups['file'].Value
        $sha = $match.Groups['sha'].Value.ToUpperInvariant()
        if ($officialSha256.ContainsKey($file) -and $officialSha256[$file] -ne $sha) { throw "Official Android SHA-256 table contains conflicting checksums for $file." }
        $officialSha256[$file] = $sha
    }
    if ($officialSha256.Count -eq 0) { throw 'Official Android SHA-256 download table contained no Windows command-line tools package.' }
    $packages = New-Object Collections.Generic.List[object]
    foreach ($package in @($RepositoryXml.SelectNodes("//*[local-name()='remotePackage']"))) {
        if ([string]$package.path -notmatch '^cmdline-tools;[0-9]+(?:[.][0-9]+)*$') { continue }
        $archive = @($package.SelectNodes(".//*[local-name()='archive']") | Where-Object { $hostNode = $_.SelectSingleNode("./*[local-name()='host-os']"); $hostNode -and [string]$hostNode.InnerText -eq 'windows' }) | Select-Object -First 1
        if (-not $archive) { continue }
        $complete = $archive.SelectSingleNode(".//*[local-name()='complete']")
        $url = [string]$complete.SelectSingleNode("./*[local-name()='url']").InnerText
        if ($url -notmatch '^commandlinetools-win-[0-9]+_latest[.]zip$' -or -not $officialSha256.ContainsKey($url)) { continue }
        $checksum = [string]$officialSha256[$url]
        $sizeBytes = 0L
        $sizeNode = $complete.SelectSingleNode("./*[local-name()='size']")
        if (-not $sizeNode -or -not [long]::TryParse([string]$sizeNode.InnerText,[ref]$sizeBytes) -or $sizeBytes -le 0) { continue }
        $revision = $package.SelectSingleNode("./*[local-name()='revision']")
        $major = [int]$revision.SelectSingleNode("./*[local-name()='major']").InnerText
        $minorNode = $revision.SelectSingleNode("./*[local-name()='minor']")
        $microNode = $revision.SelectSingleNode("./*[local-name()='micro']")
        $version = if ($minorNode -or $microNode) { "$major.$(if($minorNode){$minorNode.InnerText}else{'0'}).$(if($microNode){$microNode.InnerText}else{'0'})" } else { [string]$major }
        $packages.Add([pscustomobject]@{ SortVersion=[version]("$major.$(if($minorNode){$minorNode.InnerText}else{'0'}).$(if($microNode){$microNode.InnerText}else{'0'})"); Version=$version; Url=$RepositoryBaseUrl.TrimEnd('/') + '/' + $url; Sha256=$checksum.ToUpperInvariant(); SizeBytes=$sizeBytes })
    }
    $selected = $packages | Sort-Object SortVersion -Descending | Select-Object -First 1
    if (-not $selected) { throw 'Official Android repository metadata and SHA-256 download table contained no matching Windows command-line tools package.' }
    return [pscustomobject]@{ Version=$selected.Version; Url=$selected.Url; Sha256=$selected.Sha256; SizeBytes=$selected.SizeBytes }
}

function Resolve-SgAdoptiumJdkPackage {
    param($ApiObject)
    $url = [string]$ApiObject.binary.package.link
    $checksum = [string]$ApiObject.binary.package.checksum
    $version = [string]$ApiObject.version.semver
    if ($url -notmatch '^https://github[.]com/adoptium/temurin17-binaries/' -or $url -notmatch '[.]zip(?:\?|$)' -or $checksum -notmatch '^[0-9A-Fa-f]{64}$' -or $version -notmatch '^17[.]') { throw 'Adoptium JDK 17 metadata is incomplete or not from the official release authority.' }
    [pscustomobject]@{ Version=$version; Url=$url; Sha256=$checksum.ToUpperInvariant() }
}

function Get-SgMcpCatalogServer {
    param(
        [Parameter(Mandatory=$true)][string]$Id,
        [Parameter(Mandatory=$true)][ValidateSet('package','cliPackage','url','extensionId')][string]$RequiredField
    )
    # The catalog ships beside this module in the source checkout and the installed
    # runtime. It supplies package and endpoint identities only; argv, activation,
    # authentication and read-only policy stay in the code paths that use them.
    $path = Join-Path $PSScriptRoot 'ShipGlows.McpCatalog.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "ShipGlows MCP catalog is missing: $path" }
    try { $catalog = [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop }
    catch { throw "ShipGlows MCP catalog is malformed: $path" }
    if ($catalog.schema -cne 'shipglows.mcp-catalog/v1' -or -not $catalog.servers -or -not $catalog.policy -or $catalog.policy.registryIsExecutionAuthority -ne $false -or $catalog.policy.automaticAuthentication -ne $false -or $catalog.policy.automaticGoogleCloudActivation -ne $false) { throw 'ShipGlows MCP catalog schema or policy is unsupported.' }
    foreach ($flag in @('registryIsExecutionAuthority','automaticAuthentication','automaticGoogleCloudActivation')) {
        if ($catalog.policy.$flag -isnot [bool]) { throw 'ShipGlows MCP catalog policy flags must be booleans.' }
    }
    $candidates = @($catalog.servers | Where-Object { [string]$_.id -ceq $Id })
    if ($candidates.Count -ne 1) { throw "ShipGlows MCP catalog entry is missing or duplicated: $Id" }
    $server = $candidates[0]
    $required = $server.PSObject.Properties[$RequiredField]
    if (-not $required -or $required.Value -isnot [string] -or [string]::IsNullOrWhiteSpace($required.Value)) { throw "ShipGlows MCP catalog entry $Id requires $RequiredField." }
    foreach ($field in @('package','cliPackage')) {
        $property = $server.PSObject.Properties[$field]
        if ($property -and [string]$property.Value -notmatch '^(@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*$') { throw "ShipGlows MCP catalog entry $Id has an invalid $field identity." }
    }
    $extension = $server.PSObject.Properties['extensionId']
    if ($extension -and ($extension.Value -isnot [string] -or [string]$extension.Value -cnotmatch '^[a-p]{32}$')) { throw "ShipGlows MCP catalog entry $Id has an invalid Chromium extension identity." }
    $endpoint = $server.PSObject.Properties['url']
    if ($endpoint) {
        $uri = $null
        if ($endpoint.Value -isnot [string] -or [string]$endpoint.Value -match '[\s\\]' -or -not [Uri]::TryCreate([string]$endpoint.Value,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -cne 'https' -or -not $uri.Host -or $uri.UserInfo) { throw "ShipGlows MCP catalog entry $Id has an invalid endpoint." }
    }
    return $server
}

function Get-SgToolCatalogEntry {
    param(
        [Parameter(Mandatory=$true)][string]$Id,
        [Parameter(Mandatory=$true)][ValidateSet('owner','version','wingetPackageId','provenance')][string]$RequiredField
    )
    # ShipGlows.ToolCatalog.json ships beside this module in the source checkout and the
    # installed runtime. It is data only: versions and identities for the Rust, Tauri CLI
    # and mise baselines. Argv, mise coordinates and backend activation stay in code.
    $path = Join-Path $PSScriptRoot 'ShipGlows.ToolCatalog.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "ShipGlows tool catalog is missing: $path" }
    try { $catalog = [IO.File]::ReadAllText($path) | ConvertFrom-Json -ErrorAction Stop }
    catch { throw "ShipGlows tool catalog is malformed: $path" }
    $policyNames = @($catalog.policy.PSObject.Properties.Name | Sort-Object)
    if ($catalog.schema -cne 'shipglows.tool-catalog/v1' -or -not $catalog.tools -or -not $catalog.policy -or ($policyNames -join ',') -cne 'activatesBackend,argvAuthority,executionAuthority') { throw 'ShipGlows tool catalog schema or policy is unsupported.' }
    foreach ($flag in @('executionAuthority','activatesBackend','argvAuthority')) {
        if ($catalog.policy.$flag -isnot [bool] -or $catalog.policy.$flag) { throw 'ShipGlows tool catalog must disable execution, activation and argv authority.' }
    }
    $candidates = @($catalog.tools | Where-Object { [string]$_.id -ceq $Id })
    if ($candidates.Count -ne 1) { throw "ShipGlows tool catalog entry is missing or duplicated: $Id" }
    $tool = $candidates[0]
    $allowedFields = @('id','kind','owner','version','wingetPackageId','provenance')
    if (@($tool.PSObject.Properties.Name | Where-Object { $_ -cnotin $allowedFields }).Count -gt 0 -or $tool.kind -cnotin @('manager','toolchain','cli') -or $tool.owner -isnot [string] -or [string]::IsNullOrWhiteSpace($tool.owner)) { throw "ShipGlows tool catalog entry $Id has an unsupported shape." }
    $required = $tool.PSObject.Properties[$RequiredField]
    if (-not $required -or $required.Value -isnot [string] -or [string]::IsNullOrWhiteSpace($required.Value)) { throw "ShipGlows tool catalog entry $Id requires $RequiredField." }
    if ($RequiredField -eq 'version' -and [string]$required.Value -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$') { throw "ShipGlows tool catalog entry $Id has an inexact version." }
    if ($RequiredField -eq 'wingetPackageId' -and [string]$required.Value -notmatch '^[A-Za-z0-9][A-Za-z0-9-]{0,63}(\.[A-Za-z0-9][A-Za-z0-9-]{0,63}){1,7}$') { throw "ShipGlows tool catalog entry $Id has an invalid WinGet package id." }
    if ($RequiredField -eq 'provenance') {
        $uri = $null
        if ([string]$required.Value -match '[\s\\]' -or -not [Uri]::TryCreate([string]$required.Value,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -cne 'https' -or -not $uri.Host -or $uri.UserInfo) { throw "ShipGlows tool catalog entry $Id has an invalid provenance URL." }
    }
    return $tool
}

function Get-SgServiceCliPlan {
    param($Needs, [hashtable]$Versions)
    $plan = New-Object Collections.Generic.List[object]
    foreach ($definition in @(
        @{ Need='Firebase'; Name='firebase'; CatalogId='firebase'; Manager='npm' },
        @{ Need='FlutterFire'; Name='flutterfire'; Package='flutterfire_cli'; Manager='dart' },
        @{ Need='Supabase'; Name='supabase'; Package='supabase'; Manager='npx' },
        @{ Need='Convex'; Name='convex'; CatalogId='convex'; Manager='npx' },
        @{ Need='Vercel'; Name='vercel'; CatalogId='vercel'; Manager='npm' },
        @{ Need='Clerk'; Name='clerk'; CatalogId='clerk'; Manager='npm' }
    )) {
        $needProperty = $Needs.PSObject.Properties[$definition.Need]
        if (-not $needProperty -or -not [bool]$needProperty.Value) { continue }
        $version = [string]$Versions[$definition.Need]
        if ($version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { throw "$($definition.Name) requires an exact resolved version." }
        $package = if ($definition.ContainsKey('CatalogId')) { [string](Get-SgMcpCatalogServer $definition.CatalogId -RequiredField cliPackage).cliPackage } else { [string]$definition.Package }
        $plan.Add([pscustomobject]@{ Name=$definition.Name; Package=$package; Manager=$definition.Manager; Version=$version })
    }
    return $plan.ToArray()
}

function Get-SgMachineToolboxPlan {
    param([Parameter(Mandatory=$true)][hashtable]$Versions, [string[]]$Disabled = @())
    $plan = New-Object Collections.Generic.List[object]
    foreach ($definition in @(
        @{ Name='firebase';  Tool=('npm:' + [string](Get-SgMcpCatalogServer 'firebase' -RequiredField cliPackage).cliPackage); Command='firebase';   VersionKey='Firebase'; Optional=$false },
        @{ Name='supabase';  Tool='aqua:supabase/cli'; Command='supabase';    VersionKey='Supabase'; Optional=$false },
        @{ Name='convex';    Tool=('npm:' + [string](Get-SgMcpCatalogServer 'convex' -RequiredField cliPackage).cliPackage);         Command='convex';      VersionKey='Convex'; Optional=$false },
        @{ Name='vercel';    Tool=('npm:' + [string](Get-SgMcpCatalogServer 'vercel' -RequiredField cliPackage).cliPackage);         Command='vercel';      VersionKey='Vercel'; Optional=$false },
        @{ Name='clerk';     Tool=('npm:' + [string](Get-SgMcpCatalogServer 'clerk' -RequiredField cliPackage).cliPackage);          Command='clerk';       VersionKey='Clerk'; Optional=$false },
        @{ Name='auth0';     Tool='aqua:auth0/auth0-cli'; Command='auth0';      VersionKey='Auth0'; Optional=$true }
    )) {
        if (@($Disabled) -contains $definition.VersionKey) { continue }
        if ($definition.Optional -and -not $Versions.ContainsKey($definition.VersionKey)) { continue }
        $version = [string]$Versions[$definition.VersionKey]
        $versionPattern = if ($definition.Name -eq 'auth0') { '^\d+\.\d+\.\d+$' } else { '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$' }
        if ($version -notmatch $versionPattern) { throw "$($definition.Name) requires an exact resolved machine-toolbox version." }
        $plan.Add([pscustomobject]@{ Name=$definition.Name; Tool=$definition.Tool; Command=$definition.Command; Version=$version })
    }
    return $plan.ToArray()
}

function Select-SgMachineToolboxFallbackVersion {
    # A published version can be uninstallable (2026-12-18: aqua:supabase/cli 3.6.0,
    # "no checksum entry found"). The newest other version mise already holds keeps
    # the CLI in service. Input is the output of `mise ls --installed --json <tool>`.
    param([string]$Json, [string]$FailedVersion)
    if ([string]::IsNullOrWhiteSpace($Json) -or $Json.Length -gt 65536) { return '' }
    $start = $Json.IndexOf('['); $end = $Json.LastIndexOf(']')
    if ($start -lt 0 -or $end -le $start) { return '' }
    # Windows PowerShell 5.1 emits a JSON array as one object: unroll it explicitly.
    try { $parsed = ConvertFrom-Json -InputObject $Json.Substring($start, $end - $start + 1); $entries = @($parsed | ForEach-Object { $_ }) } catch { return '' }
    $candidates = foreach ($entry in $entries) {
        if (-not $entry -or -not $entry.PSObject.Properties['version'] -or -not $entry.PSObject.Properties['installed'] -or $entry.installed -ne $true) { continue }
        $version = [string]$entry.version
        if ($version -ceq $FailedVersion -or $version -notmatch '^(\d+)\.(\d+)\.(\d+)$') { continue }
        [pscustomobject]@{ Version=$version; Key=[version]$version }
    }
    $newest = @($candidates | Sort-Object Key -Descending | Select-Object -First 1)
    if ($newest.Count) { return $newest[0].Version }
    return ''
}

function Get-SgMachineToolboxMiseConfig {
    param([Parameter(Mandatory=$true)][object[]]$Plan, [string[]]$Disabled = @())
    $legacyNames = @('firebase','supabase','convex','vercel','clerk' | Where-Object { @($Disabled) -notcontains $_ })
    $currentNames = @('firebase','supabase','convex','vercel','clerk','auth0' | Where-Object { @($Disabled) -notcontains $_ })
    $actualNames = $Plan.Name -join '|'
    if ($actualNames -cne ($legacyNames -join '|') -and $actualNames -cne ($currentNames -join '|')) { throw 'Machine toolbox plan is incomplete or out of canonical order.' }
    $lines = New-Object Collections.Generic.List[string]
    $lines.Add('[settings]')
    $lines.Add('lockfile = true')
    $lines.Add('lockfile_platforms = ["windows-x64"]')
    $lines.Add('')
    $lines.Add('[tools]')
    foreach ($item in $Plan) {
        $tool = [string]$item.Tool
        $version = [string]$item.Version
        $validTool = $tool -match '^npm:[a-z0-9@/._-]+$' -or $tool -in @('aqua:supabase/cli','aqua:auth0/auth0-cli')
        $validVersion = if ($tool -eq 'aqua:auth0/auth0-cli') { $version -match '^\d+\.\d+\.\d+$' } else { $version -match '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$' }
        if (-not $validTool -or -not $validVersion) { throw 'Machine toolbox contains an invalid or mutable coordinate.' }
        if ($tool -eq 'npm:vercel') {
            $lines.Add(('"{0}" = {{ version = "{1}", trust_policy_excludes = ["fastq@1.20.2"] }}' -f $tool,$version))
        } else {
            $lines.Add(('"{0}" = "{1}"' -f $tool,$version))
        }
    }
    return ($lines -join "`n") + "`n"
}

function Get-SgMachineToolboxWrapperContent {
    param(
        [Parameter(Mandatory=$true)][string]$MisePath,
        [Parameter(Mandatory=$true)][string]$ToolboxRoot,
        [Parameter(Mandatory=$true)][string]$Command
    )
    if ($Command -notmatch '^[a-z][a-z0-9-]{0,31}$') { throw 'Invalid machine-toolbox command.' }
    $mise = ConvertTo-SgBatchQuotedPath $MisePath 'mise executable'
    $root = ConvertTo-SgBatchQuotedPath $ToolboxRoot 'machine toolbox'
    $config = ConvertTo-SgBatchQuotedPath (Join-Path $ToolboxRoot '.shipglows-no-user-mise-config') 'mise config directory'
    $ceiling = ConvertTo-SgBatchQuotedPath (Split-Path $ToolboxRoot -Parent) 'mise ceiling'
    return (@(
        '@echo off',
        'setlocal DisableDelayedExpansion',
        'set "MISE_SAFE=1"',
        'set "MISE_NO_HOOKS=1"',
        'set "MISE_NO_ENV=1"',
        'set "MISE_AUTO_INSTALL=false"',
        'set "MISE_EXEC_AUTO_INSTALL=false"',
        'set "MISE_NOT_FOUND_AUTO_INSTALL=false"',
        'set "MISE_RUN_AUTO_INSTALL=false"',
        'set "MISE_OVERRIDE_CONFIG_FILENAMES=mise.toml"',
        'set "MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES=none"',
        "set `"MISE_CONFIG_DIR=$config`"",
        "set `"MISE_CEILING_PATHS=$ceiling`"",
        'set "MISE_SYSTEM_DEPS=ignore"',
        $(if ($Command -eq 'auth0') { 'set "AUTH0_CLI_ANALYTICS=false"' }),
        'set "SHIPGLOWS_TOOLBOX_EXECUTABLE="',
        "for /f `"usebackq delims=`" %%I in (``@`"$mise`" -C `"$root`" which $Command 2^>nul``) do if not defined SHIPGLOWS_TOOLBOX_EXECUTABLE set `"SHIPGLOWS_TOOLBOX_EXECUTABLE=%%I`"",
        'if not defined SHIPGLOWS_TOOLBOX_EXECUTABLE exit /b 127',
        'if exist "%SHIPGLOWS_TOOLBOX_EXECUTABLE%.cmd" set "SHIPGLOWS_TOOLBOX_EXECUTABLE=%SHIPGLOWS_TOOLBOX_EXECUTABLE%.cmd"',
        'call "%SHIPGLOWS_TOOLBOX_EXECUTABLE%" %*',
        'set "SHIPGLOWS_EXIT_CODE=%ERRORLEVEL%"',
        'endlocal & exit /b %SHIPGLOWS_EXIT_CODE%'
    ) -join "`r`n") + "`r`n"
}

function Get-SgAgentInstallPlan {
    param([bool]$Interactive, [hashtable]$AgentReady, [hashtable]$AgentOutdated = @{}, [string]$Choice = '')
    $missing = New-Object Collections.Generic.List[string]
    $outdated = New-Object Collections.Generic.List[string]
    foreach ($name in @('Codex','Claude','OpenCode','Kilo','Gemini')) {
        if (-not [bool]$AgentReady[$name]) { $missing.Add($name) }
        elseif ([bool]$AgentOutdated[$name]) { $outdated.Add($name) }
    }
    $candidates = @($missing.ToArray()) + @($outdated.ToArray())
    $ask = $Interactive -and $candidates.Count -gt 0
    $accepted = $ask -and $Choice.Trim().ToLowerInvariant() -in @('y','yes')
    [pscustomobject]@{
        Ask = $ask
        Missing = $missing.ToArray()
        Outdated = $outdated.ToArray()
        Install = if ($accepted) { $candidates } else { @() }
        Status = if ($candidates.Count -eq 0) { 'ready' } elseif ($accepted) { 'install' } else { 'pending' }
    }
}

function Get-SgGeminiMcpAddArguments {
    param([Parameter(Mandatory=$true)]$Server)
    if ([string]$Server.Name -notmatch '^[a-z][a-z0-9-]*$') { throw 'Invalid Gemini MCP server name.' }
    if ([string]$Server.Type -eq 'remote') {
        if ([string]$Server.Url -notmatch '^https://[^\s]+$') { throw 'Invalid Gemini remote MCP URL.' }
        return @('mcp','add','--scope','user','--transport','http',[string]$Server.Name,[string]$Server.Url)
    }
    if ([string]::IsNullOrWhiteSpace([string]$Server.Command)) { throw 'Invalid Gemini local MCP command.' }
    return @('mcp','add','--scope','user',[string]$Server.Name,[string]$Server.Command) + @($Server.Arguments | ForEach-Object { [string]$_ })
}

function Get-SgGeminiMcpConfigState {
    param([Parameter(Mandatory=$true)][string]$SettingsPath, [Parameter(Mandatory=$true)]$Server)
    if (-not (Test-Path -LiteralPath $SettingsPath -PathType Leaf)) { return [pscustomobject]@{ Status='missing'; Reason='settings file or MCP entry is absent' } }
    try {
        $text = Read-SgBoundedManifestText -Path $SettingsPath
        if (-not $text) { throw 'settings file is empty or exceeds the size bound' }
        $settings = $text | ConvertFrom-Json -ErrorAction Stop
    } catch { return [pscustomobject]@{ Status='pending'; Reason='existing Gemini settings JSON is invalid or unbounded and was preserved' } }
    if (-not $settings.PSObject.Properties['mcpServers'] -or -not $settings.mcpServers) { return [pscustomobject]@{ Status='missing'; Reason='MCP entry is absent' } }
    $entryProperty = $settings.mcpServers.PSObject.Properties[[string]$Server.Name]
    if (-not $entryProperty) { return [pscustomobject]@{ Status='missing'; Reason='MCP entry is absent' } }
    $entry = $entryProperty.Value
    if ([string]$Server.Type -eq 'remote') {
        $documentedHttp = $entry.PSObject.Properties['httpUrl'] -and [string]$entry.httpUrl -ceq [string]$Server.Url
        $nativeHttp = $entry.PSObject.Properties['url'] -and [string]$entry.url -ceq [string]$Server.Url -and $entry.PSObject.Properties['type'] -and [string]$entry.type -ceq 'http'
        $ready = $documentedHttp -or $nativeHttp
    } else {
        $actualArguments = if ($entry.PSObject.Properties['args']) { @($entry.args | ForEach-Object { [string]$_ }) } else { @() }
        $expectedArguments = @($Server.Arguments | ForEach-Object { [string]$_ })
        $ready = $entry.PSObject.Properties['command'] -and [string]$entry.command -ceq [string]$Server.Command -and ($actualArguments -join "`0") -ceq ($expectedArguments -join "`0")
    }
    if ($ready) { return [pscustomobject]@{ Status='ready'; Reason='' } }
    return [pscustomobject]@{ Status='pending'; Reason='existing Gemini MCP entry differs and was preserved' }
}

function Get-SgStackMcpDefinitions {
    param($Needs, [hashtable]$Versions, [string]$NpxPath)
    $definitions = New-Object Collections.Generic.List[object]
    if (($Needs.PSObject.Properties['Firebase'] -and [bool]$Needs.Firebase) -or ($Needs.PSObject.Properties['FlutterFire'] -and [bool]$Needs.FlutterFire)) {
        # An unresolved version leaves this MCP pending instead of failing the whole install.
        $version = if ($Versions -and $Versions.ContainsKey('Firebase')) { [string]$Versions['Firebase'] } else { '' }
        if ($version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { Write-Warning 'Firebase MCP remains pending: no exact firebase-tools version was resolved.' }
        else { $definitions.Add([pscustomobject]@{ Name='firebase'; Type='local'; Url=''; Command=$NpxPath; Arguments=@('-y','--registry=https://registry.npmjs.org/',"$((Get-SgMcpCatalogServer 'firebase' -RequiredField package).package)@$version",'mcp'); RequiresAuthentication=$true }) }
    }
    if ($Needs.PSObject.Properties['Convex'] -and [bool]$Needs.Convex) {
        $version = if ($Versions -and $Versions.ContainsKey('Convex')) { [string]$Versions['Convex'] } else { '' }
        if ($version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { Write-Warning 'Convex MCP remains pending: no exact Convex version was resolved.' }
        else { $definitions.Add([pscustomobject]@{ Name='convex'; Type='local'; Url=''; Command=$NpxPath; Arguments=@('-y','--registry=https://registry.npmjs.org/',"$((Get-SgMcpCatalogServer 'convex' -RequiredField package).package)@$version",'mcp','start'); RequiresAuthentication=$true }) }
    }
    if ($Needs.PSObject.Properties['Clerk'] -and [bool]$Needs.Clerk) {
        $definitions.Add([pscustomobject]@{ Name='clerk'; Type='remote'; Url=[string](Get-SgMcpCatalogServer 'clerk' -RequiredField url).url; Command=''; Arguments=@(); RequiresAuthentication=$false })
    }
    if ($Needs.PSObject.Properties['Supabase'] -and [bool]$Needs.Supabase) {
        $definitions.Add([pscustomobject]@{ Name='supabase'; Type='remote'; Url=[string](Get-SgMcpCatalogServer 'supabase' -RequiredField url).url; Command=''; Arguments=@(); RequiresAuthentication=$true; ReadOnly=$true })
    }
    if ($Needs.PSObject.Properties['Vercel'] -and [bool]$Needs.Vercel) {
        $definitions.Add([pscustomobject]@{ Name='vercel'; Type='remote'; Url=[string](Get-SgMcpCatalogServer 'vercel' -RequiredField url).url; Command=''; Arguments=@(); RequiresAuthentication=$true })
    }
    # GitHub stays catalog-only: its remote MCP has no OAuth flow agents can start,
    # so an activated entry only raises a failing sign-in prompt. The authenticated
    # gh CLI covers GitHub work.
    return $definitions.ToArray()
}

function Get-SgHoverifyExtensionState {
    param([string]$LocalAppData = $env:LOCALAPPDATA)
    # hoverify-mcp only relays calls to the Hoverify extension in the operator's own
    # browser over 127.0.0.1, so activation follows local evidence of that extension.
    # License, sign-in and the extension's agent switch cannot be observed here:
    # agents prove them with the server's get_status tool before using a result.
    $extensionId = [string](Get-SgMcpCatalogServer 'hoverify' -RequiredField extensionId).extensionId
    $userDataRoots = [ordered]@{ Chrome='Google\Chrome\User Data'; Edge='Microsoft\Edge\User Data'; Brave='BraveSoftware\Brave-Browser\User Data'; Vivaldi='Vivaldi\User Data'; Chromium='Chromium\User Data' }
    $browsers = New-Object Collections.Generic.List[string]
    if (-not [string]::IsNullOrWhiteSpace($LocalAppData)) {
        foreach ($browser in $userDataRoots.Keys) {
            $userData = Join-Path $LocalAppData $userDataRoots[$browser]
            if (-not (Test-Path -LiteralPath $userData -PathType Container)) { continue }
            foreach ($profile in @(Get-ChildItem -LiteralPath $userData -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -ceq 'Default' -or $_.Name -cmatch '^Profile \d+$' })) {
                $extensionRoot = Join-Path $profile.FullName "Extensions\$extensionId"
                if (-not (Test-Path -LiteralPath $extensionRoot -PathType Container)) { continue }
                $installed = @(Get-ChildItem -LiteralPath $extensionRoot -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'manifest.json') -PathType Leaf })
                if ($installed.Count) { $browsers.Add($browser); break }
            }
        }
    }
    return [pscustomobject]@{ Detected=($browsers.Count -gt 0); Browsers=$browsers.ToArray(); ExtensionId=$extensionId }
}

function Get-SgProjectMcpDefinitions {
    param($Needs, [hashtable]$Versions, [string]$DartPath, [string]$NpxPath, $Playwright, $Hoverify = $null)
    $definitions = New-Object Collections.Generic.List[object]
    if ($Needs.PSObject.Properties['Dart'] -and [bool]$Needs.Dart) {
        $definitions.Add([pscustomobject]@{ Name='dart'; Type='local'; Url=''; Command=$DartPath; Arguments=@('mcp-server','--force-roots-fallback') })
    }
    $webOrUi = $Needs.PSObject.Properties['Playwright'] -and [bool]$Needs.Playwright
    if ($webOrUi -and $Playwright.Ready) {
        $definitions.Add([pscustomobject]@{ Name='playwright'; Type='local'; Url=''; Command=$NpxPath; Arguments=@('-y','--registry=https://registry.npmjs.org/',"$((Get-SgMcpCatalogServer 'playwright' -RequiredField package).package)@$($Playwright.Version)",'--headless','--browser','chromium') })
    }
    # Hoverify complements Playwright on the same web or UI projects. Neither depends
    # on the other, and Hoverify needs its extension detected on this machine.
    if ($webOrUi -and $Hoverify -and $Hoverify.PSObject.Properties['Ready'] -and [bool]$Hoverify.Ready) {
        $version = [string]$Hoverify.Version
        if ($version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { Write-Warning 'Hoverify MCP remains pending: no exact hoverify-mcp version was resolved.' }
        else { $definitions.Add([pscustomobject]@{ Name='hoverify'; Type='local'; Url=''; Command=$NpxPath; Arguments=@('-y','--registry=https://registry.npmjs.org/',"$((Get-SgMcpCatalogServer 'hoverify' -RequiredField package).package)@$version") }) }
    }
    foreach ($definition in @(Get-SgStackMcpDefinitions -Needs $Needs -Versions $Versions -NpxPath $NpxPath)) { $definitions.Add($definition) }
    return $definitions.ToArray()
}

function ConvertTo-SgTomlQuotedString([string]$Value) {
    if ($null -eq $Value -or $Value -match '[\r\n\0]') { throw 'Invalid value for generated project TOML.' }
    return '"' + $Value.Replace('\','\\').Replace('"','\"') + '"'
}

function Get-SgProjectAgentMcpConfigPlan {
    param(
        [ValidateSet('Codex','Claude','OpenCode','Kilo','Gemini')][string]$Agent,
        [Parameter(Mandatory=$true)][string]$ProjectPath,
        # A project without a detected stack gets an empty managed config, which
        # also retires servers ShipGlows activated there earlier.
        [Parameter(Mandatory=$true)][AllowEmptyCollection()][object[]]$Servers
    )
    $root = [IO.Path]::GetFullPath($ProjectPath)
    if ($Agent -eq 'Codex') {
        $lines = New-Object Collections.Generic.List[string]
        $lines.Add('# >>> shipglows project mcp >>>')
        foreach ($server in @($Servers)) {
            $lines.Add("[mcp_servers.$($server.Name)]")
            if ([string]$server.Type -eq 'remote') { $lines.Add("url = $(ConvertTo-SgTomlQuotedString ([string]$server.Url))") }
            else {
                $lines.Add("command = $(ConvertTo-SgTomlQuotedString ([string]$server.Command))")
                $arguments = @($server.Arguments | ForEach-Object { ConvertTo-SgTomlQuotedString ([string]$_) })
                $lines.Add("args = [$($arguments -join ', ')]")
            }
            $lines.Add('enabled = true')
            $lines.Add('')
        }
        $lines.Add('# <<< shipglows project mcp <<<')
        return [pscustomobject]@{ Agent=$Agent; ProjectPath=$root; RelativePath='.codex\config.toml'; ConfigPath=Join-Path $root '.codex\config.toml'; Content=($lines -join "`n") + "`n"; ServerNames=@($Servers | ForEach-Object { [string]$_.Name }) }
    }
    $entries = [ordered]@{}
    foreach ($server in @($Servers)) {
        if ($Agent -eq 'Claude') {
            $entries[[string]$server.Name] = if ([string]$server.Type -eq 'remote') { [ordered]@{ type='http'; url=[string]$server.Url } } else { [ordered]@{ type='stdio'; command=[string]$server.Command; args=@($server.Arguments) } }
        } elseif ($Agent -eq 'Gemini') {
            $entries[[string]$server.Name] = if ([string]$server.Type -eq 'remote') { [ordered]@{ httpUrl=[string]$server.Url } } else { [ordered]@{ command=[string]$server.Command; args=@($server.Arguments) } }
        } elseif ($Agent -eq 'OpenCode') {
            $entries[[string]$server.Name] = if ([string]$server.Type -eq 'remote') { [ordered]@{ type='remote'; url=[string]$server.Url; disabled=$false } } else { [ordered]@{ type='local'; command=@([string]$server.Command) + @($server.Arguments); disabled=$false } }
        } else {
            $entries[[string]$server.Name] = if ([string]$server.Type -eq 'remote') { [ordered]@{ type='remote'; url=[string]$server.Url; enabled=$true } } else { [ordered]@{ type='local'; command=@([string]$server.Command) + @($server.Arguments); enabled=$true } }
        }
    }
    if ($Agent -eq 'Claude') { $relative='.mcp.json'; $config=[ordered]@{ mcpServers=$entries } }
    elseif ($Agent -eq 'Gemini') { $relative='.gemini\settings.json'; $config=[ordered]@{ mcpServers=$entries } }
    elseif ($Agent -eq 'OpenCode') { $relative='.opencode\opencode.json'; $config=[ordered]@{ '$schema'='https://opencode.ai/config.json'; mcp=[ordered]@{ servers=$entries } } }
    else { $relative='.kilo\kilo.json'; $config=[ordered]@{ '$schema'='https://app.kilo.ai/config.json'; mcp=$entries } }
    return [pscustomobject]@{ Agent=$Agent; ProjectPath=$root; RelativePath=$relative; ConfigPath=Join-Path $root $relative; Content=($config | ConvertTo-Json -Depth 32) + [Environment]::NewLine; ServerNames=@($Servers | ForEach-Object { [string]$_.Name }) }
}

function Get-SgStringSha256([string]$Content) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.UTF8Encoding]::new($false).GetBytes($Content)))).Replace('-','') }
    finally { $sha.Dispose() }
}

function Get-SgManagedProjectConfigWritePlan {
    param([string]$ConfigPath, [string]$Content, [string]$RecordedHash = '', [switch]$ReplaceExisting)
    $expectedHash = Get-SgStringSha256 $Content
    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) { return [pscustomobject]@{ Status='create'; ExpectedHash=$expectedHash; ConfigPath=$ConfigPath } }
    $existing = [IO.File]::ReadAllText($ConfigPath)
    $existingHash = Get-SgStringSha256 $existing
    if ($existingHash -ceq $expectedHash) { return [pscustomobject]@{ Status='unchanged'; ExpectedHash=$expectedHash; ConfigPath=$ConfigPath } }
    if ($ReplaceExisting -or ($RecordedHash -match '^[0-9A-F]{64}$' -and $existingHash -ceq $RecordedHash)) { return [pscustomobject]@{ Status='replace-managed'; ExpectedHash=$expectedHash; ConfigPath=$ConfigPath } }
    return [pscustomobject]@{ Status='pending'; ExpectedHash=$expectedHash; ConfigPath=$ConfigPath }
}

function Write-SgManagedProjectConfig {
    param([string]$ConfigPath, [string]$Content, [string]$RecordedHash = '', [switch]$ReplaceExisting)
    $plan = Get-SgManagedProjectConfigWritePlan -ConfigPath $ConfigPath -Content $Content -RecordedHash $RecordedHash -ReplaceExisting:$ReplaceExisting
    if ($plan.Status -eq 'unchanged') { return $plan }
    if ($plan.Status -eq 'pending') { return $plan }
    $directory = Split-Path $ConfigPath -Parent
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    $temp = "$ConfigPath.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temp,$Content,[Text.UTF8Encoding]::new($false))
        if (Test-Path -LiteralPath $ConfigPath -PathType Leaf) { Move-SgAtomicReplace $temp $ConfigPath }
        else { Move-Item -LiteralPath $temp -Destination $ConfigPath }
    } finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
    return [pscustomobject]@{ Status=$plan.Status; ExpectedHash=$plan.ExpectedHash; ConfigPath=$ConfigPath }
}

function Test-SgServiceCliResult {
    param($InstallResult, $VerifyResult, [string]$ExecutablePath, [string]$ExpectedVersion)
    if ($ExpectedVersion -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { return $false }
    if (-not $VerifyResult -or $VerifyResult.TimedOut -or $VerifyResult.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $ExecutablePath -PathType Leaf)) { return $false }
    $output = [string]$VerifyResult.Output
    if ([string]::IsNullOrWhiteSpace($output) -or $output.Length -gt 65536 -or $output.Contains([char]0)) { return $false }
    $matches = [regex]::Matches($output,'(?<![0-9A-Za-z])v?(?<version>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)(?![0-9A-Za-z.+-])')
    return @($matches | Where-Object { $_.Groups['version'].Value -ceq $ExpectedVersion }).Count -gt 0
}

function Test-SgMiseVersionResult {
    param($Result)
    if (-not $Result -or $Result.TimedOut -or $Result.ExitCode -ne 0) { return $false }
    $output = [string]$Result.Output
    if ([string]::IsNullOrWhiteSpace($output) -or $output.Length -gt 65536 -or $output.Contains([char]0)) { return $false }
    return $output -match '(?m)^\s*(?:mise\s+)?20\d{2}\.(?:[1-9]|1[0-2])\.\d+(?![0-9.])(?:\s|$)'
}

function ConvertTo-SgBatchQuotedPath([string]$Path,[string]$Subject) {
    if ([string]::IsNullOrWhiteSpace($Path) -or -not [IO.Path]::IsPathRooted($Path) -or $Path -match '[\r\n\0"]') { throw "Invalid $Subject path for a Windows command wrapper." }
    $full = [IO.Path]::GetFullPath($Path)
    # Every use is inside double quotes. A caret is literal there and must not be
    # doubled; percent still needs batch-file escaping before cmd parses the line.
    return $full.Replace('%','%%')
}

function Get-SgTauriRustWrapperContent {
    param(
        [Parameter(Mandatory=$true)][string]$MisePath,
        [Parameter(Mandatory=$true)][string]$ToolchainRoot,
        [ValidateSet('cargo','rustc','rustup')][string]$Command,
        [string]$RustVersion=[string](Get-SgToolCatalogEntry 'rust' -RequiredField version).version
    )
    if (-not (Test-SgExactVersionCoordinate $RustVersion)) { throw 'Tauri Rust wrapper version must be exact.' }
    $mise = ConvertTo-SgBatchQuotedPath $MisePath 'mise executable'
    $config = ConvertTo-SgBatchQuotedPath (Join-Path $ToolchainRoot '.shipglows-no-user-mise-config') 'mise config directory'
    $ceiling = ConvertTo-SgBatchQuotedPath (Split-Path $ToolchainRoot -Parent) 'mise ceiling'
    return (@(
        '@echo off',
        'setlocal DisableDelayedExpansion',
        'set "MISE_SAFE=1"',
        'set "MISE_NO_HOOKS=1"',
        'set "MISE_NO_ENV=1"',
        'set "MISE_AUTO_INSTALL=false"',
        'set "MISE_EXEC_AUTO_INSTALL=false"',
        'set "MISE_NOT_FOUND_AUTO_INSTALL=false"',
        'set "MISE_RUN_AUTO_INSTALL=false"',
        'set "MISE_OVERRIDE_CONFIG_FILENAMES=mise.toml"',
        'set "MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES=none"',
        "set `"MISE_CONFIG_DIR=$config`"",
        "set `"MISE_CEILING_PATHS=$ceiling`"",
        'set "MISE_SYSTEM_DEPS=ignore"',
        "@`"$mise`" exec rust@$RustVersion -- $Command %*",
        'set "SHIPGLOWS_EXIT_CODE=%ERRORLEVEL%"',
        'endlocal & exit /b %SHIPGLOWS_EXIT_CODE%'
    ) -join "`r`n") + "`r`n"
}

function Get-SgTauriRustTargetAddArguments {
    param([Parameter(Mandatory=$true)]$Baseline)
    $targets = @($Baseline.RustTargets | ForEach-Object { [string]$_ })
    if ($targets.Count -eq 0 -or $targets.Count -gt 16 -or @($targets | Where-Object { $_ -notmatch '^[a-z0-9_]+(?:-[a-z0-9_]+)+$' }).Count -gt 0 -or @($targets | Select-Object -Unique).Count -ne $targets.Count) {
        throw 'Invalid validated Tauri Rust target baseline.'
    }
    return @('exec',"rust@$($Baseline.RustToolchainVersion)",'--','rustup','target','add') + $targets
}

function Get-SgTauriDesktopBaseline {
    [pscustomobject]@{ RustToolchainVersion=[string](Get-SgToolCatalogEntry 'rust' -RequiredField version).version; TauriCliVersion=[string](Get-SgToolCatalogEntry 'tauri-cli' -RequiredField version).version }
}

function Get-SgTauriDesktopMiseConfig {
    param($Baseline = (Get-SgTauriDesktopBaseline))
    if (-not (Test-SgExactVersionCoordinate ([string]$Baseline.RustToolchainVersion))) { throw 'Tauri desktop Rust toolchain baseline must be exact.' }
    return "[tools]`nrust = { version = `"$($Baseline.RustToolchainVersion)`", profile = `"default`" }`n"
}

function Resolve-SgTrustedMisePath {
    $packageRoot = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\jdx.mise_Microsoft.Winget.Source_8wekyb3d8bbwe'
    $allowedRoot = [IO.Path]::GetFullPath($packageRoot).TrimEnd('\') + '\'
    $candidates = New-Object Collections.Generic.List[string]
    $command = Get-Command mise.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command -and $command.Source) { $candidates.Add([string]$command.Source) }
    if (Test-Path -LiteralPath $packageRoot -PathType Container) {
        foreach ($item in @(Get-ChildItem -LiteralPath $packageRoot -Recurse -Filter mise.exe -File -ErrorAction SilentlyContinue)) { $candidates.Add($item.FullName) }
    }
    foreach ($candidate in @($candidates | Select-Object -Unique)) {
        try {
            $full = [IO.Path]::GetFullPath($candidate)
            if (-not $full.StartsWith($allowedRoot,[StringComparison]::OrdinalIgnoreCase)) { continue }
            $item = Get-Item -LiteralPath $full -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
            $check = Invoke-SgBoundedProcess $full @('--version') 30
            if (Test-SgMiseVersionResult $check) { return $full }
        } catch { }
    }
    return ''
}

function Resolve-SgTrustedWingetIdentity {
    $windowsApps=Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'WindowsApps'
    if(-not (Test-Path -LiteralPath $windowsApps -PathType Container)){return $null}
    foreach($package in @(Get-ChildItem -LiteralPath $windowsApps -Directory -Filter 'Microsoft.DesktopAppInstaller_*__8wekyb3d8bbwe' -ErrorAction SilentlyContinue | Sort-Object Name -Descending)){
        $candidate=Join-Path $package.FullName 'winget.exe'
        try{
            $item=Get-Item -LiteralPath $candidate -Force -ErrorAction Stop
            if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or $item.Length -le 0){continue}
            $hash=(Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            if($hash -match '^[0-9a-f]{64}$'){return [pscustomobject]@{Path=$item.FullName;Sha256=$hash}}
        }catch{}
    }
    return $null
}

function Invoke-SgIsolatedTauriMise {
    param([string]$MisePath,[string]$ToolchainRoot,[string[]]$Arguments,[int]$TimeoutSeconds=120,[scriptblock]$Runner=$null)
    if (-not $Runner) { $Runner = { param($file,$arguments,$timeout) Invoke-SgBoundedProcess -File $file -Arguments $arguments -TimeoutSeconds $timeout } }
    if ([string]::IsNullOrWhiteSpace($ToolchainRoot) -or -not [IO.Path]::IsPathRooted($ToolchainRoot) -or $ToolchainRoot -match '[\r\n\0]') { throw 'Isolated mise requires an absolute managed toolchain root.' }
    $resolvedRoot = [IO.Path]::GetFullPath($ToolchainRoot)
    $environment = @{
        MISE_SAFE='1'; MISE_NO_HOOKS='1'; MISE_NO_ENV='1'; MISE_AUTO_INSTALL='false';
        MISE_EXEC_AUTO_INSTALL='false'; MISE_NOT_FOUND_AUTO_INSTALL='false'; MISE_RUN_AUTO_INSTALL='false';
        MISE_OVERRIDE_CONFIG_FILENAMES='mise.toml'; MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES='none';
        MISE_CONFIG_DIR=(Join-Path $resolvedRoot '.shipglows-no-user-mise-config');
        MISE_CEILING_PATHS=(Split-Path $resolvedRoot -Parent); MISE_SYSTEM_DEPS='ignore'
    }
    New-Item -ItemType Directory -Path $environment.MISE_CONFIG_DIR -Force | Out-Null
    $previous=@{}; $present=@{}; $processEnvironment=[Environment]::GetEnvironmentVariables('Process')
    foreach($name in $environment.Keys){$present[$name]=$processEnvironment.Contains($name);$previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process');[Environment]::SetEnvironmentVariable($name,$environment[$name],'Process')}
    try { & $Runner $MisePath (@('-C',$resolvedRoot) + @($Arguments)) $TimeoutSeconds }
    finally { foreach($name in $environment.Keys){if($present[$name]){[Environment]::SetEnvironmentVariable($name,$previous[$name],'Process')}else{Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue}} }
}

function Test-SgTauriDesktopRustToolchain {
    param([string]$MisePath,[string]$ToolchainRoot,$Baseline=(Get-SgTauriDesktopBaseline),[scriptblock]$Runner=$null)
    if (-not $MisePath -or -not (Test-Path -LiteralPath (Join-Path $ToolchainRoot 'mise.toml') -PathType Leaf)) { return $false }
    $coordinate="rust@$($Baseline.RustToolchainVersion)"
    $rust = Invoke-SgIsolatedTauriMise $MisePath $ToolchainRoot @('exec',$coordinate,'--','rustc','--version') 60 $Runner
    $cargo = Invoke-SgIsolatedTauriMise $MisePath $ToolchainRoot @('exec',$coordinate,'--','cargo','--version') 60 $Runner
    $rustup = Invoke-SgIsolatedTauriMise $MisePath $ToolchainRoot @('exec',$coordinate,'--','rustup','--version') 60 $Runner
    return -not $rust.TimedOut -and $rust.ExitCode -eq 0 -and $rust.Output -match "(?m)^rustc $([regex]::Escape([string]$Baseline.RustToolchainVersion))\b" -and -not $cargo.TimedOut -and $cargo.ExitCode -eq 0 -and -not $rustup.TimedOut -and $rustup.ExitCode -eq 0
}

function Test-SgTauriDesktopRustWrappers {
    param(
        [string]$MisePath,
        [string]$ToolchainRoot,
        [string]$RuntimeRoot=$(if($env:SHIPGLOWS_ROOT){$env:SHIPGLOWS_ROOT}else{Join-Path $env:USERPROFILE '.shipglows\runtime'}),
        $Baseline=(Get-SgTauriDesktopBaseline)
    )
    foreach($command in @('cargo','rustc','rustup')){
        $path=Join-Path (Join-Path $RuntimeRoot 'bin') "$command.cmd"
        if(-not(Test-Path -LiteralPath $path -PathType Leaf)){return $false}
        $expected=Get-SgTauriRustWrapperContent $MisePath $ToolchainRoot $command $Baseline.RustToolchainVersion
        if([IO.File]::ReadAllText($path) -cne $expected){return $false}
    }
    return $true
}

function Install-SgTauriDesktopRustToolchain {
    param([string]$RuntimeRoot=$(if($env:SHIPGLOWS_ROOT){$env:SHIPGLOWS_ROOT}else{Join-Path $env:USERPROFILE '.shipglows\runtime'}),[scriptblock]$Runner=$null)
    $baseline=Get-SgTauriDesktopBaseline; $root=Join-Path $env:LOCALAPPDATA 'ShipGlows\Toolchains\tauri-windows'; $mise=Resolve-SgTrustedMisePath
    if (-not $mise) { return [pscustomobject]@{status='partial';reason='mise is unavailable';completed=@()} }
    New-Item -ItemType Directory -Path $root -Force | Out-Null
    $config=Join-Path $root 'mise.toml'; $expected=Get-SgTauriDesktopMiseConfig $baseline
    if (-not (Test-Path -LiteralPath $config -PathType Leaf) -or [IO.File]::ReadAllText($config).Replace("`r`n","`n") -cne $expected.Replace("`r`n","`n")) { [IO.File]::WriteAllText($config,$expected,[Text.UTF8Encoding]::new($false)) }
    $install=Invoke-SgIsolatedTauriMise $mise $root @('install',"rust@$($baseline.RustToolchainVersion)") 1800 $Runner
    if ($install.TimedOut) { return [pscustomobject]@{status='timeout';reason='Rust installation timed out';completed=@()} }
    if ($install.ExitCode -ne 0) { return [pscustomobject]@{status='partial';reason="Rust installation exited $($install.ExitCode)";completed=@()} }
    $rustReady=$false
    foreach($attempt in 1..3){if(Test-SgTauriDesktopRustToolchain $mise $root $baseline $Runner){$rustReady=$true;break};if($attempt-lt3){Start-Sleep -Milliseconds 500}}
    if (-not $rustReady) { return [pscustomobject]@{status='partial';reason='Rust post-install observation failed';completed=@('install_rust')} }
    $bin=Join-Path $RuntimeRoot 'bin'; New-Item -ItemType Directory -Path $bin -Force | Out-Null
    foreach($command in @('cargo','rustc','rustup')){[IO.File]::WriteAllText((Join-Path $bin "$command.cmd"),(Get-SgTauriRustWrapperContent $mise $root $command $baseline.RustToolchainVersion),[Text.Encoding]::ASCII)}
    [pscustomobject]@{status='applied';completed=@('install_rust','wrappers');next_action='replan'}
}

function Get-SgWindowsWebView2State {
    $guid='{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach($path in @("HKCU:\Software\Microsoft\EdgeUpdate\Clients\$guid","HKLM:\Software\Microsoft\EdgeUpdate\Clients\$guid","HKLM:\Software\WOW6432Node\Microsoft\EdgeUpdate\Clients\$guid")){
        try{$version=[string](Get-ItemPropertyValue -LiteralPath $path -Name pv -ErrorAction Stop);if($version -match '^\d+(?:[.]\d+){3}$' -and $version -ne '0.0.0.0'){return [pscustomobject]@{Status='ready';Version=$version}}}catch{}
    }
    [pscustomobject]@{Status='pending';Version=''}
}

function Get-SgTauriWindowsEnvironmentObservation {
    param(
        [string]$ProjectRoot,
        [string]$Scope='.',
        [string]$RuntimeRoot=$(if($env:SHIPGLOWS_ROOT){$env:SHIPGLOWS_ROOT}else{Join-Path $env:USERPROFILE '.shipglows\runtime'})
    )
    $baseline=Get-SgTauriDesktopBaseline; $toolchain=Join-Path $env:LOCALAPPDATA 'ShipGlows\Toolchains\tauri-windows'; $mise=Resolve-SgTrustedMisePath
    $rustReady=(Test-SgTauriDesktopRustToolchain $mise $toolchain $baseline) -and (Test-SgTauriDesktopRustWrappers $mise $toolchain -RuntimeRoot $RuntimeRoot -Baseline $baseline)
    $project=if($Scope -eq '.'){[IO.Path]::GetFullPath($ProjectRoot)}else{[IO.Path]::GetFullPath((Join-Path $ProjectRoot $Scope))}
    $tauriPackage=Join-Path $project 'node_modules\@tauri-apps\cli\package.json'; $tauriVersion=''
    if(Test-Path -LiteralPath $tauriPackage -PathType Leaf){try{$tauriVersion=[string](([IO.File]::ReadAllText($tauriPackage)|ConvertFrom-Json).version)}catch{}}
    $vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'; $msvc=if(Test-Path -LiteralPath $vswhere -PathType Leaf){Get-SgVisualStudioCppState -VsWherePath $vswhere}else{[pscustomobject]@{Ready=$false}}
    # Keep the SDK pending until a versioned header and link-library proof is implemented.
    $sdkReady=$false
    $webview=Get-SgWindowsWebView2State; $winget=Resolve-SgTrustedWingetIdentity
    [ordered]@{
        status='ok'; mise=@{status=if($mise){'ready'}else{'pending'};path=$mise}; winget=@{status=if($winget){'ready'}else{'pending'};path=if($winget){$winget.Path}else{''};sha256=if($winget){$winget.Sha256}else{''}};
        rustc=@{status=if($rustReady){'ready'}else{'pending'};version=if($rustReady){$baseline.RustToolchainVersion}else{''}};
        cargo=@{status=if($rustReady){'ready'}else{'pending'}}; rustup=@{status=if($rustReady){'ready'}else{'pending'}};
        'tauri-cli'=@{status=if($tauriVersion -eq $baseline.TauriCliVersion){'ready'}else{'pending'};version=$tauriVersion};
        msvc=@{status=if($msvc.Ready){'ready'}else{'pending'}}; 'windows-sdk'=@{status=if($sdkReady){'ready'}else{'pending'}};
        webview2=@{status=$webview.Status;version=$webview.Version}
    }
}

function Test-SgTauriRustTargetAddResult {
    param($Result)
    return $Result -and -not $Result.TimedOut -and $Result.ExitCode -eq 0
}

function Test-SgCodexMcpResult {
    param($Result,[Parameter(Mandatory=$true)]$Server)
    if (-not $Result -or $Result.TimedOut -or $Result.ExitCode -ne 0) { return $false }
    try { $config = [string]$Result.Output | ConvertFrom-Json -ErrorAction Stop } catch { return $false }
    if (-not $config.enabled -or -not $config.transport) { return $false }
    if ([string]$Server.Type -eq 'remote') {
        return [string]$config.transport.type -in @('http','streamable_http') -and [string]$config.transport.url -ceq [string]$Server.Url
    }
    $actualArguments = @($config.transport.args | ForEach-Object { [string]$_ })
    $expectedArguments = @($Server.Arguments | ForEach-Object { [string]$_ })
    return [string]$config.transport.type -ceq 'stdio' -and [string]$config.transport.command -ceq [string]$Server.Command -and ($actualArguments -join "`0") -ceq ($expectedArguments -join "`0")
}

function Test-SgChromiumExecutableResult {
    param([string]$ExecutablePath, $Result)
    return (Test-Path -LiteralPath $ExecutablePath -PathType Leaf) -and $Result -and -not $Result.TimedOut -and $Result.ExitCode -eq 0 -and $Result.Output -match '(?i)(Chromium|Chrome).*\d+'
}

function Resolve-SgKiloCommand {
    param([string]$KiloPath, [string]$KilocodePath)
    if ($KiloPath) { return [pscustomobject]@{ Path=$KiloPath; CommandName='kilo'; Compatibility=$false } }
    if ($KilocodePath) { return [pscustomobject]@{ Path=$KilocodePath; CommandName='kilocode'; Compatibility=$true } }
    return [pscustomobject]@{ Path=''; CommandName=''; Compatibility=$false }
}

function Get-SgAgentMcpPlan {
    param(
        [ValidateSet('OpenCode','Kilo')][string]$Agent,
        [string]$CommandPath, [string]$DartPath, [string]$NpxPath,
        [string]$PlaywrightVersion, [bool]$ChromiumReady,
        [object[]]$AdditionalServers = @()
    )
    $servers = [ordered]@{
        dart = [ordered]@{ type='local'; command=@($DartPath,'mcp-server','--force-roots-fallback'); enabled=$true }
    }
    if ($ChromiumReady -and $PlaywrightVersion -match '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') {
        $servers.playwright = [ordered]@{ type='local'; command=@($NpxPath,'-y','--registry=https://registry.npmjs.org/',"@playwright/mcp@$PlaywrightVersion",'--headless','--browser','chromium'); enabled=$true }
    }
    foreach ($server in @($AdditionalServers)) {
        if (-not $server -or [string]$server.Name -notmatch '^[a-z][a-z0-9-]*$') { throw 'Invalid bounded stack MCP definition.' }
        if ([string]$server.Type -eq 'remote') {
            if ([string]$server.Url -notmatch '^https://[^\s]+$') { throw 'Invalid bounded remote MCP definition.' }
            $servers[[string]$server.Name] = [ordered]@{ type='remote'; url=[string]$server.Url; enabled=$true }
        } else {
            if ([string]::IsNullOrWhiteSpace([string]$server.Command)) { throw 'Invalid bounded local MCP definition.' }
            $servers[[string]$server.Name] = [ordered]@{ type='local'; command=@([string]$server.Command) + @($server.Arguments | ForEach-Object { [string]$_ }); enabled=$true }
        }
    }
    if ($Agent -eq 'OpenCode') {
        $config = [ordered]@{ '$schema'='https://opencode.ai/config.json'; mcp=[ordered]@{ servers=$servers } }
        return [pscustomobject]@{ Agent=$Agent; CommandPath=$CommandPath; CommandName='opencode'; McpShape='servers'; Config=$config }
    }
    $config = [ordered]@{ '$schema'='https://app.kilo.ai/config.json'; mcp=$servers }
    [pscustomobject]@{ Agent=$Agent; CommandPath=$CommandPath; CommandName=if ($CommandPath -match '(?i)kilocode') { 'kilocode' } else { 'kilo' }; McpShape='direct'; Config=$config }
}

function Get-SgAgentConfigWritePlan {
    param([string]$ConfigPath, [Collections.IDictionary]$Config, [switch]$ReplaceExisting)
    if (Test-Path -LiteralPath $ConfigPath -PathType Leaf) {
        $existing = [IO.File]::ReadAllText($ConfigPath)
        $expected = ($Config | ConvertTo-Json -Depth 32) + [Environment]::NewLine
        if ($existing.Replace("`r`n","`n") -ceq $expected.Replace("`r`n","`n")) { return [pscustomobject]@{ Status='unchanged'; Reason=''; ConfigPath=$ConfigPath } }
        try {
            $parsed = $existing | ConvertFrom-Json -ErrorAction Stop
            $properties = @($parsed.PSObject.Properties)
            $expectedSchema = [string]$Config['$schema']
            if ($parsed -is [pscustomobject] -and $properties.Count -eq 1 -and $properties[0].Name -ceq '$schema' -and -not [string]::IsNullOrWhiteSpace($expectedSchema) -and [string]$properties[0].Value -ceq $expectedSchema) {
                return [pscustomobject]@{ Status='replace-skeleton'; Reason='schema-only agent config can be completed safely'; ConfigPath=$ConfigPath }
            }
        } catch {}
        if ($ReplaceExisting) {
            return [pscustomobject]@{ Status='replace-existing'; Reason='explicit maintainer install owns the complete agent MCP inventory'; ConfigPath=$ConfigPath }
        }
        return [pscustomobject]@{ Status='pending'; Reason='existing config must be updated by a proven native CLI; bytes and secrets were preserved'; ConfigPath=$ConfigPath }
    }
    [pscustomobject]@{ Status='create'; Reason=''; ConfigPath=$ConfigPath }
}

function Resolve-SgAgentConfigPath {
    param([ValidateSet('OpenCode','Kilo')][string]$Agent, [string]$UserProfile)
    $relative = if ($Agent -eq 'OpenCode') { '.config\opencode\opencode' } else { '.config\kilo\kilo' }
    $jsonc = Join-Path $UserProfile ($relative + '.jsonc')
    $json = Join-Path $UserProfile ($relative + '.json')
    if (Test-Path -LiteralPath $jsonc -PathType Leaf) { return [pscustomobject]@{ Path=[IO.Path]::GetFullPath($jsonc); Exists=$true; IsJsonc=$true } }
    if (Test-Path -LiteralPath $json -PathType Leaf) { return [pscustomobject]@{ Path=[IO.Path]::GetFullPath($json); Exists=$true; IsJsonc=$false } }
    return [pscustomobject]@{ Path=[IO.Path]::GetFullPath($json); Exists=$false; IsJsonc=$false }
}

function Test-SgVersionCommand {
    param([string]$File, [string[]]$Arguments, [string]$Pattern, [scriptblock]$Runner = $null, [int]$TimeoutSeconds = 30)
    if ([string]::IsNullOrWhiteSpace($File) -or -not (Test-Path -LiteralPath $File -PathType Leaf)) { return $false }
    $result = Invoke-SgDiagnosticCommand $File $Arguments $Runner $TimeoutSeconds
    return -not $result.TimedOut -and $result.ExitCode -eq 0 -and $result.Output -match $Pattern
}

# Flutter picks the JDK for Gradle in this order: `flutter config --jdk-dir`, the Android Studio
# bundled JBR, JAVA_HOME, then PATH. Android Studio ships a newer Java than Gradle supports every
# few months (JBR 25 against Gradle 8.14 on 2026-10-24), so JAVA_HOME alone never protects a build:
# the ShipGlows JDK must be pinned through jdk-dir. These helpers stay subprocess-free.
function Get-SgShipGlowsJdkHome { Join-Path $env:LOCALAPPDATA 'ShipGlows\jdk17' }

function Get-SgFlutterSettingsPath {
    $candidates=@($(if($env:APPDATA){Join-Path $env:APPDATA '.flutter_settings'}),$(if($env:USERPROFILE){Join-Path $env:USERPROFILE '.flutter_settings'}))|Where-Object{$_}
    foreach($candidate in $candidates){if(Test-Path -LiteralPath $candidate -PathType Leaf){return $candidate}}
    return [string]@($candidates)[0]
}

function Get-SgFlutterConfiguredJdkDir([string]$SettingsPath=(Get-SgFlutterSettingsPath)) {
    if(-not$SettingsPath-or-not(Test-Path -LiteralPath $SettingsPath -PathType Leaf)){return ''}
    try{$settings=Get-Content -LiteralPath $SettingsPath -Raw -ErrorAction Stop|ConvertFrom-Json -ErrorAction Stop;if($settings.PSObject.Properties['jdk-dir']-and$settings.'jdk-dir'){return [string]$settings.'jdk-dir'}}catch{}
    ''
}

# Major Java version from <jdk>\release (JAVA_VERSION="17.0.20", "1.8.0_392" -> 8); 0 when unknown.
function Get-SgJdkMajorVersion([string]$JdkHome) {
    if(-not$JdkHome){return 0}
    $release=Join-Path $JdkHome 'release'
    if(-not(Test-Path -LiteralPath $release -PathType Leaf)){return 0}
    try{
        $line=@(Get-Content -LiteralPath $release -ErrorAction Stop|Where-Object{$_-match'^\s*JAVA_VERSION\s*='})|Select-Object -First 1
        if($line-and$line-match'"(\d+)(?:\.(\d+))?'){$major=[int]$Matches[1];if($major-eq1-and$Matches[2]){return [int]$Matches[2]};return $major}
    }catch{}
    0
}

function Get-SgAndroidStudioJbrHome([string[]]$CandidatePaths=@((Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'Android\Android Studio\jbr'),$(if($env:LOCALAPPDATA){Join-Path $env:LOCALAPPDATA 'Programs\Android Studio\jbr'}))) {
    foreach($candidate in @($CandidatePaths|Where-Object{$_})){if(Test-Path -LiteralPath (Join-Path $candidate 'bin\java.exe') -PathType Leaf){return $candidate}}
    ''
}

# The JDK Flutter will hand to Gradle, with where it comes from.
function Resolve-SgFlutterEffectiveJdk([string]$ConfiguredJdkDir=(Get-SgFlutterConfiguredJdkDir),[string]$AndroidStudioJbr=(Get-SgAndroidStudioJbrHome),[string]$JavaHome=$env:JAVA_HOME) {
    $choice=if($ConfiguredJdkDir-and(Test-Path -LiteralPath $ConfiguredJdkDir -PathType Container)){@{Home=$ConfiguredJdkDir;Source='flutter config --jdk-dir'}}elseif($AndroidStudioJbr){@{Home=$AndroidStudioJbr;Source='Android Studio bundled JBR'}}elseif($JavaHome-and(Test-Path -LiteralPath $JavaHome -PathType Container)){@{Home=$JavaHome;Source='JAVA_HOME'}}else{@{Home='';Source='none'}}
    [pscustomobject]@{Home=[string]$choice.Home;Source=[string]$choice.Source;Major=(Get-SgJdkMajorVersion ([string]$choice.Home))}
}

# Gradle version pinned by android\gradle\wrapper\gradle-wrapper.properties, or $null.
function Get-SgGradleWrapperVersion([string]$ProjectPath) {
    $properties=Join-Path $ProjectPath 'android\gradle\wrapper\gradle-wrapper.properties'
    if(-not(Test-Path -LiteralPath $properties -PathType Leaf)){return $null}
    try{
        $line=@(Get-Content -LiteralPath $properties -ErrorAction Stop|Where-Object{$_-match'^\s*distributionUrl\s*='})|Select-Object -First 1
        if($line-and$line-match'gradle-(\d+(?:\.\d+){1,2})(?:-(?:rc|milestone)-\d+)?-(?:all|bin)\.zip'){return [version]$Matches[1]}
    }catch{}
    $null
}

# Java versions able to run a Gradle release (Gradle compatibility matrix, "running Gradle" column).
# Max=0 means newer than the table: no upper bound is enforced.
function Get-SgGradleJavaSupport([version]$Gradle) {
    $table=@(@([version]'9.1',25),@([version]'8.14',24),@([version]'8.10',23),@([version]'8.8',22),@([version]'8.5',21),@([version]'8.3',20),@([version]'7.6',19),@([version]'7.5',18),@([version]'7.3',17),@([version]'7.0',16),@([version]'6.7',15),@([version]'6.3',14),@([version]'6.0',13))
    $max=0;foreach($row in $table){if($Gradle-ge$row[0]){$max=[int]$row[1];break}}
    if($Gradle-ge[version]'9.1'-and$Gradle-gt[version]'9.1.99'){$max=0}
    [pscustomobject]@{Min=$(if($Gradle-ge[version]'9.0'){17}else{8});Max=$max}
}

function Test-SgGradleJdkCompatible([version]$Gradle,[int]$JavaMajor) {
    if(-not$Gradle-or$JavaMajor-le0){return $true}
    $support=Get-SgGradleJavaSupport $Gradle
    return ($JavaMajor-ge$support.Min)-and(($support.Max-eq0)-or($JavaMajor-le$support.Max))
}

# Verdict for an Android project: whether Flutter's effective JDK can run its Gradle, and which
# installed JDK could be pinned instead (ShipGlows JDK first, then JAVA_HOME).
function Get-SgFlutterAndroidJdkVerdict([string]$ProjectPath,[object]$Effective=(Resolve-SgFlutterEffectiveJdk),[string[]]$CandidateHomes=@((Get-SgShipGlowsJdkHome),$env:JAVA_HOME)) {
    $gradle=Get-SgGradleWrapperVersion $ProjectPath
    $support=if($gradle){Get-SgGradleJavaSupport $gradle}else{$null}
    $compatible=Test-SgGradleJdkCompatible $gradle ([int]$Effective.Major)
    $candidate=''
    if(-not$compatible){foreach($home in @($CandidateHomes|Where-Object{$_}|Select-Object -Unique)){if((Test-Path -LiteralPath $home -PathType Container)-and(Test-SgGradleJdkCompatible $gradle (Get-SgJdkMajorVersion $home))){$candidate=$home;break}}}
    $range=if($support){if($support.Max-gt0){"Java $($support.Min)-$($support.Max)"}else{"Java $($support.Min)+"}}else{''}
    $problem=if($compatible){''}else{"Gradle $gradle (android\gradle\wrapper\gradle-wrapper.properties) runs on $range, but Flutter would build with Java $($Effective.Major) from $($Effective.Source) ($($Effective.Home))."}
    [pscustomobject]@{Gradle=$gradle;Compatible=$compatible;Effective=$Effective;Candidate=$candidate;Problem=$problem;Range=$range}
}

# Android SDK root as Gradle resolves it: android\local.properties sdk.dir (written by Flutter),
# then ANDROID_HOME, ANDROID_SDK_ROOT, then the ShipGlows-managed %LOCALAPPDATA%\Android\Sdk.
function Get-SgAndroidSdkRoot([string]$ProjectPath='') {
    $candidates=New-Object Collections.Generic.List[string]
    if($ProjectPath){
        $local=Join-Path $ProjectPath 'android\local.properties'
        if(Test-Path -LiteralPath $local -PathType Leaf){try{$line=@(Get-Content -LiteralPath $local -ErrorAction Stop|Where-Object{$_-match'^\s*sdk\.dir\s*='})|Select-Object -First 1;if($line-and$line-match'^\s*sdk\.dir\s*=\s*(.+?)\s*$'){$candidates.Add((($Matches[1]-replace'\\\\','\')-replace'\\:',':'))}}catch{}}
    }
    foreach($value in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,$(if($env:LOCALAPPDATA){Join-Path $env:LOCALAPPDATA 'Android\Sdk'}))){if($value){$candidates.Add([string]$value)}}
    foreach($candidate in $candidates){if(Test-Path -LiteralPath $candidate -PathType Container){return [IO.Path]::GetFullPath($candidate)}}
    ''
}

# Flutter SDK root from its command path (…\flutter\bin\flutter.bat) or the project's local.properties.
function Get-SgFlutterSdkRoot([string]$FlutterPath='',[string]$ProjectPath='') {
    if($FlutterPath){try{$root=Split-Path (Split-Path ([IO.Path]::GetFullPath($FlutterPath)) -Parent) -Parent;if(Test-Path -LiteralPath (Join-Path $root 'packages\flutter_tools') -PathType Container){return $root}}catch{}}
    if($ProjectPath){
        $local=Join-Path $ProjectPath 'android\local.properties'
        if(Test-Path -LiteralPath $local -PathType Leaf){try{$line=@(Get-Content -LiteralPath $local -ErrorAction Stop|Where-Object{$_-match'^\s*flutter\.sdk\s*='})|Select-Object -First 1;if($line-and$line-match'^\s*flutter\.sdk\s*=\s*(.+?)\s*$'){$root=(($Matches[1]-replace'\\\\','\')-replace'\\:',':');if(Test-Path -LiteralPath $root -PathType Container){return [IO.Path]::GetFullPath($root)}}}catch{}}
    }
    ''
}

# Defaults a Flutter project inherits through `flutter.compileSdkVersion` / `flutter.ndkVersion`,
# read from the Flutter Gradle plugin sources (Kotlin FlutterExtension, or the older Groovy plugin).
function Get-SgFlutterGradleDefaults([string]$FlutterRoot) {
    $defaults=[pscustomobject]@{CompileSdk=0;NdkVersion=''}
    if(-not$FlutterRoot){return $defaults}
    foreach($relative in @('packages\flutter_tools\gradle\src\main\kotlin\FlutterExtension.kt','packages\flutter_tools\gradle\src\main\groovy\flutter.groovy','packages\flutter_tools\gradle\flutter.gradle')){
        $file=Join-Path $FlutterRoot $relative
        if(-not(Test-Path -LiteralPath $file -PathType Leaf)){continue}
        try{
            $text=Get-Content -LiteralPath $file -Raw -ErrorAction Stop
            if($text-match'(?m)^\s*(?:val|static\s+int|static\s+final\s+int)\s+compileSdkVersion(?:\s*:\s*Int)?\s*=\s*(\d+)'){$defaults.CompileSdk=[int]$Matches[1]}
            if($text-match'(?m)^\s*(?:val|static\s+String|static\s+final\s+String)\s+ndkVersion(?:\s*:\s*String)?\s*=\s*"([0-9][0-9.]*)"'){$defaults.NdkVersion=[string]$Matches[1]}
        }catch{}
        if($defaults.CompileSdk-gt0-or$defaults.NdkVersion){break}
    }
    $defaults
}

# compileSdk and ndkVersion the project's Gradle build will ask the Android SDK for, with where
# each value comes from. 0 / '' when the build script cannot be read statically.
function Get-SgFlutterAndroidBuildRequirements([string]$ProjectPath,[string]$FlutterRoot='') {
    $result=[pscustomobject]@{CompileSdk=0;CompileSdkSource='';NdkVersion='';NdkSource='';BuildScript=''}
    $script=@((Join-Path $ProjectPath 'android\app\build.gradle.kts'),(Join-Path $ProjectPath 'android\app\build.gradle'))|Where-Object{Test-Path -LiteralPath $_ -PathType Leaf}|Select-Object -First 1
    if(-not$script){return $result}
    $result.BuildScript=[string]$script;$relative=[string]$script;if($relative.StartsWith($ProjectPath,[StringComparison]::OrdinalIgnoreCase)){$relative=$relative.Substring($ProjectPath.Length).TrimStart('\')}
    try{$text=Get-Content -LiteralPath $script -Raw -ErrorAction Stop}catch{return $result}
    $text=[regex]::Replace($text,'(?m)//.*$','')
    $defaults=$null
    if($text-match'(?m)^\s*compileSdk(?:Version)?\s*=?\s*(\d+)\b'){$result.CompileSdk=[int]$Matches[1];$result.CompileSdkSource="compileSdk $($Matches[1]) in $relative"}
    elseif($text-match'(?m)^\s*compileSdk(?:Version)?\s*=?\s*flutter\.compileSdkVersion\b'){$defaults=Get-SgFlutterGradleDefaults $FlutterRoot;if($defaults.CompileSdk-gt0){$result.CompileSdk=$defaults.CompileSdk;$result.CompileSdkSource="flutter.compileSdkVersion = $($defaults.CompileSdk) of the Flutter SDK, used by $relative"}}
    if($text-match'(?m)^\s*ndkVersion\s*=?\s*"([0-9][0-9.]*)"'){$result.NdkVersion=[string]$Matches[1];$result.NdkSource="ndkVersion $($Matches[1]) in $relative"}
    elseif($text-match'(?m)^\s*ndkVersion\s*=?\s*flutter\.ndkVersion\b'){if(-not$defaults){$defaults=Get-SgFlutterGradleDefaults $FlutterRoot};if($defaults.NdkVersion){$result.NdkVersion=$defaults.NdkVersion;$result.NdkSource="flutter.ndkVersion = $($defaults.NdkVersion) of the Flutter SDK, used by $relative"}}
    $result
}

# Whether the installed Android SDK already holds the platform and NDK the project's Gradle build
# needs; otherwise Gradle downloads them inside the build (minutes for an NDK). Missing packages are
# named in sdkmanager coordinates with the exact install command.
function Get-SgFlutterAndroidSdkVerdict([string]$ProjectPath,[string]$FlutterRoot='',[string]$SdkRoot=(Get-SgAndroidSdkRoot $ProjectPath)) {
    $requirements=Get-SgFlutterAndroidBuildRequirements $ProjectPath $FlutterRoot
    $missing=New-Object Collections.Generic.List[string];$details=New-Object Collections.Generic.List[string]
    if(-not$SdkRoot){
        $problem=if($requirements.CompileSdk-gt0-or$requirements.NdkVersion){'No Android SDK was found (android\local.properties sdk.dir, ANDROID_HOME, ANDROID_SDK_ROOT, %LOCALAPPDATA%\Android\Sdk); the ShipGlows installer provisions one.'}else{''}
        return [pscustomobject]@{Ready=(-not$problem);SdkRoot='';Requirements=$requirements;Missing=@();Problem=$problem;Command=''}
    }
    # sdkmanager names base platforms android-<N> up to API 36 and android-<N>.0 from API 37
    # (android-36.1, 37.1... are separate minor platforms that do not satisfy compileSdk = <N>).
    if($requirements.CompileSdk-gt0){
        $api=$requirements.CompileSdk
        $installed=@("android-$api","android-$api.0")|Where-Object{Test-Path -LiteralPath (Join-Path $SdkRoot "platforms\$_\android.jar") -PathType Leaf}
        if(-not$installed){$platform=if($api-ge37){"android-$api.0"}else{"android-$api"};$missing.Add("platforms;$platform");$details.Add("platform $platform ($($requirements.CompileSdkSource))")}
    }
    if($requirements.NdkVersion-and-not(Test-Path -LiteralPath (Join-Path $SdkRoot "ndk\$($requirements.NdkVersion)\source.properties") -PathType Leaf)){$missing.Add("ndk;$($requirements.NdkVersion)");$details.Add("NDK $($requirements.NdkVersion) ($($requirements.NdkSource))")}
    $sdkManager=Join-Path $SdkRoot 'cmdline-tools\latest\bin\sdkmanager.bat'
    $tool=if(Test-Path -LiteralPath $sdkManager -PathType Leaf){"`"$sdkManager`""}else{'sdkmanager'}
    $quoted=@($missing|ForEach-Object{'"'+$_+'"'}) -join ' '
    $command=if($missing.Count-gt0){"$tool $quoted"}else{''}
    $problem=if($missing.Count-gt0){"Android SDK at $SdkRoot lacks what the Gradle build needs: $($details -join ', '). Gradle would download it during the build. Install first: $command"}else{''}
    [pscustomobject]@{Ready=($missing.Count-eq0);SdkRoot=$SdkRoot;Requirements=$requirements;Missing=@($missing);Problem=$problem;Command=$command}
}

function Resolve-SgExistingJdk17 {
    param([string]$JavaHome = $env:JAVA_HOME, [string]$JavaCommand = '', [scriptblock]$Runner = $null)
    $candidates = New-Object Collections.Generic.List[string]
    if ($JavaHome) { $candidates.Add((Join-Path $JavaHome 'bin\java.exe')) }
    if ($JavaCommand) { $candidates.Add($JavaCommand) }
    foreach ($candidate in $candidates) {
        if (Test-SgVersionCommand $candidate @('-version') '(?i)(openjdk|java).*\b17\b' $Runner) {
            return [pscustomobject]@{ Ready=$true; JavaPath=[IO.Path]::GetFullPath($candidate); Home=Split-Path (Split-Path ([IO.Path]::GetFullPath($candidate)) -Parent) -Parent; Managed=$false }
        }
    }
    return [pscustomobject]@{ Ready=$false; JavaPath=''; Home=''; Managed=$false }
}

function Resolve-SgExistingAndroidSdk {
    param([string[]]$CandidateRoots, [string]$SdkManagerCommand = '', [scriptblock]$Runner = $null)
    if ($SdkManagerCommand -and (Test-SgVersionCommand $SdkManagerCommand @('--version') '\d+' $Runner)) {
        $bin = Split-Path ([IO.Path]::GetFullPath($SdkManagerCommand)) -Parent
        $root = Split-Path (Split-Path (Split-Path $bin -Parent) -Parent) -Parent
        return [pscustomobject]@{ Ready=$true; Root=$root; SdkManagerPath=[IO.Path]::GetFullPath($SdkManagerCommand); Managed=$false }
    }
    foreach ($root in @($CandidateRoots | Where-Object { $_ } | Select-Object -Unique)) {
        $full = [IO.Path]::GetFullPath($root)
        $sdkManager = Join-Path $full 'cmdline-tools\latest\bin\sdkmanager.bat'
        if (Test-SgVersionCommand $sdkManager @('--version') '\d+' $Runner) {
            return [pscustomobject]@{ Ready=$true; Root=$full; SdkManagerPath=$sdkManager; Managed=$false }
        }
    }
    return [pscustomobject]@{ Ready=$false; Root=''; SdkManagerPath=''; Managed=$false }
}

function Set-SgResolvedToolProcessEnvironment {
    param([string]$JdkHome = '', [string]$SdkRoot = '')
    if ($JdkHome) {
        if (-not (Test-Path -LiteralPath $JdkHome -PathType Container)) { throw "Resolved JDK home is unavailable: $JdkHome" }
        [Environment]::SetEnvironmentVariable('JAVA_HOME',[IO.Path]::GetFullPath($JdkHome),'Process')
    }
    if ($SdkRoot) {
        if (-not (Test-Path -LiteralPath $SdkRoot -PathType Container)) { throw "Resolved Android SDK root is unavailable: $SdkRoot" }
        $fullSdk = [IO.Path]::GetFullPath($SdkRoot)
        [Environment]::SetEnvironmentVariable('ANDROID_HOME',$fullSdk,'Process')
        [Environment]::SetEnvironmentVariable('ANDROID_SDK_ROOT',$fullSdk,'Process')
    }
}

function Expand-SgVerifiedZip {
    param(
        [Parameter(Mandatory=$true)][string]$ArchivePath,
        [Parameter(Mandatory=$true)][string]$DestinationPath,
        [Parameter(Mandatory=$true)][string]$ExpectedRelativePath,
        [int]$MaxEntries = 10000,
        [long]$MaxExpandedBytes = 4294967296
    )
    if ([IO.Path]::GetExtension($ArchivePath) -ine '.zip') { throw 'Verified archive must use the .zip format.' }
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead($ArchivePath)
    try {
        if ($archive.Entries.Count -gt $MaxEntries) { throw 'ZIP archive exceeds the bounded entry count.' }
        $destination = [IO.Path]::GetFullPath($DestinationPath).TrimEnd('\') + '\'
        $expected = $ExpectedRelativePath.Replace('\','/').TrimStart('/')
        $expanded = [long]0
        $matches = New-Object Collections.Generic.List[object]
        foreach ($entry in $archive.Entries) {
            $name = $entry.FullName.Replace('\','/')
            $segments = @($name.Split('/') | Where-Object { $_ -ne '' })
            $attributesUnsigned = [BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$entry.ExternalAttributes),0)
            $unixType = ($attributesUnsigned -shr 16) -band 0xF000
            if ([IO.Path]::IsPathRooted($name) -or $name.StartsWith('/') -or $segments -contains '..' -or $unixType -eq 0xA000 -or (($entry.ExternalAttributes -band [int][IO.FileAttributes]::ReparsePoint) -ne 0)) { throw "ZIP archive contains an unsafe entry: $name" }
            $expanded += [long]$entry.Length
            if ($expanded -gt $MaxExpandedBytes) { throw 'ZIP archive exceeds the bounded expanded size.' }
            if ($name.EndsWith('/' + $expected,[StringComparison]::OrdinalIgnoreCase) -or $name.Equals($expected,[StringComparison]::OrdinalIgnoreCase)) { $matches.Add($entry) }
            $target = [IO.Path]::GetFullPath((Join-Path $destination ($name.Replace('/','\'))))
            if (-not $target.StartsWith($destination,[StringComparison]::OrdinalIgnoreCase)) { throw "ZIP archive contains an unsafe entry: $name" }
        }
        if ($matches.Count -ne 1) { throw "ZIP archive must contain exactly one expected layout: $ExpectedRelativePath" }
        New-Item -ItemType Directory -Path $DestinationPath -Force | Out-Null
        foreach ($entry in $archive.Entries) {
            $relative = $entry.FullName.Replace('/','\')
            $target = [IO.Path]::GetFullPath((Join-Path $DestinationPath $relative))
            if ($entry.FullName.EndsWith('/')) { New-Item -ItemType Directory -Path $target -Force | Out-Null; continue }
            New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$target,$false)
        }
        $matchName = $matches[0].FullName.Replace('/','\')
        $rootRelative = $matchName.Substring(0,$matchName.Length - $ExpectedRelativePath.Length).TrimEnd('\')
        return [IO.Path]::GetFullPath((Join-Path $DestinationPath $rootRelative))
    } finally { $archive.Dispose() }
}

function Write-SgNewAgentConfig {
    param([string]$ConfigPath, [Collections.IDictionary]$Config, [switch]$ReplaceSkeleton, [switch]$ReplaceExisting)
    $next = ($Config | ConvertTo-Json -Depth 32) + [Environment]::NewLine
    $isReplacement = $false
    if (Test-Path -LiteralPath $ConfigPath -PathType Leaf) {
        $existing = [IO.File]::ReadAllText($ConfigPath)
        if ($existing.Replace("`r`n","`n") -ceq $next.Replace("`r`n","`n")) { return $false }
        $writePlan = Get-SgAgentConfigWritePlan -ConfigPath $ConfigPath -Config $Config -ReplaceExisting:$ReplaceExisting
        $allowed = ($ReplaceSkeleton -and $writePlan.Status -eq 'replace-skeleton') -or ($ReplaceExisting -and $writePlan.Status -eq 'replace-existing')
        if (-not $allowed) {
            throw "Existing agent config was preserved; use the agent native CLI or update it manually: $ConfigPath"
        }
        $isReplacement = $true
    }
    $directory = Split-Path -Parent $ConfigPath
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    $temp = "$ConfigPath.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temp, $next, [Text.UTF8Encoding]::new($false))
        if ($isReplacement) { Move-SgAtomicReplace $temp $ConfigPath }
        else { Move-Item -LiteralPath $temp -Destination $ConfigPath }
    } finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
    return $true
}

# Module-private: DevServer imports this module into its own scope, where an export would
# shadow DevServer's one-argument Stop-SgProcessTree and break every forced stop.
function Stop-SgProcessTree([int]$ProcessId, [datetime]$ExpectedStartTimeUtc) {
    $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $process) { return }
    try { $actualStart = $process.StartTime.ToUniversalTime() } catch { return }
    if ([math]::Abs(($actualStart - $ExpectedStartTimeUtc.ToUniversalTime()).TotalSeconds) -gt 1) { return }
    foreach ($child in @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$ProcessId" -ErrorAction SilentlyContinue)) {
        $childProcess = Get-Process -Id ([int]$child.ProcessId) -ErrorAction SilentlyContinue
        if ($childProcess) { try { Stop-SgProcessTree ([int]$child.ProcessId) $childProcess.StartTime.ToUniversalTime() } catch {} }
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function ConvertTo-SgWindowsArgument([string]$Value) {
    if ($null -eq $Value) { $Value = '' }
    $builder = New-Object Text.StringBuilder
    [void]$builder.Append('"')
    $slashes = 0
    foreach ($character in $Value.ToCharArray()) {
        if ($character -eq '\') { $slashes++; continue }
        if ($character -eq '"') {
            [void]$builder.Append((('\' * (($slashes * 2) + 1)) -join ''))
            [void]$builder.Append('"')
            $slashes = 0
            continue
        }
        if ($slashes) { [void]$builder.Append((('\' * $slashes) -join '')); $slashes = 0 }
        [void]$builder.Append($character)
    }
    if ($slashes) { [void]$builder.Append((('\' * ($slashes * 2)) -join '')) }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function ConvertTo-SgCmdBatchArgument([string]$Value, $EnvironmentVariables = $null, [ref]$UnicodeIndex = $null) {
    if ($null -eq $Value) { $Value = '' }
    $builder = New-Object Text.StringBuilder
    [void]$builder.Append('"')
    foreach ($character in $Value.ToCharArray()) {
        if ([int]$character -gt 127) {
            if ($null -eq $EnvironmentVariables -or $null -eq $UnicodeIndex) { throw 'Unicode batch transport requires the isolated environment channel.' }
            $name = "SG_UNICODE_$($UnicodeIndex.Value)"
            $UnicodeIndex.Value++
            $EnvironmentVariables[$name] = [string]$character
            [void]$builder.Append("%$name%")
            continue
        }
        switch ($character) {
            '%' { [void]$builder.Append('%%') }
            '^' { [void]$builder.Append('^^') }
            '"' { [void]$builder.Append('""') }
            default { [void]$builder.Append($character) }
        }
    }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Start-SgEncodedProcess {
    param([string]$File, [string[]]$Arguments, [string]$InputText = '', [switch]$Capture)
    $psi = New-Object Diagnostics.ProcessStartInfo
    $transportPath = ''
    $process = $null
    $isWsl = $false
    try {
        if ([IO.Path]::GetExtension($File) -in @('.cmd','.bat')) {
            foreach ($value in @($File) + @($Arguments)) { if ([string]$value -match "[`0`r`n]") { throw 'Batch transport rejected unsafe NUL/CR/LF input.' } }
            $transportPath = Join-Path ([IO.Path]::GetTempPath()) ("sg-transport-$([guid]::NewGuid().ToString('N')).cmd")
            $unicodeIndex = 0
            $target = ConvertTo-SgCmdBatchArgument ([IO.Path]::GetFullPath($File)) $psi.EnvironmentVariables ([ref]$unicodeIndex)
            $encodedArguments = @($Arguments | ForEach-Object { ConvertTo-SgCmdBatchArgument ([string]$_) $psi.EnvironmentVariables ([ref]$unicodeIndex) })
            $wrapper = "@echo off`r`n@setlocal DisableDelayedExpansion`r`n@$target $($encodedArguments -join ' ')`r`n"
            [IO.File]::WriteAllText($transportPath,$wrapper,[Text.Encoding]::ASCII)
            $psi.FileName = $env:ComSpec
            $psi.Arguments = '/d /s /c "' + (ConvertTo-SgWindowsArgument $transportPath) + '"'
        } else {
            $psi.FileName = $File
            # wsl.exe treats quoted option tokens as a Linux command instead of WSL switches.
            # Keep simple WSL tokens unquoted while retaining Windows quoting for values with spaces.
            $isWsl = [IO.Path]::GetFileName($File) -ieq 'wsl.exe'
            $psi.Arguments = (@($Arguments | ForEach-Object {
                $value = [string]$_
                if ($isWsl -and $value -match '^[A-Za-z0-9_./:=+-]+$') { $value }
                else { ConvertTo-SgWindowsArgument $value }
            }) -join ' ')
        }
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = [bool]$Capture
        if ($Capture) {
            $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
            $psi.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)
            $psi.StandardErrorEncoding = [Text.UTF8Encoding]::new($false)
        }
        if ($InputText) { $psi.RedirectStandardInput = $true }
        $process = New-Object Diagnostics.Process
        $process.StartInfo = $psi
        if (-not $process.Start()) { throw "Failed to start bounded process: $File" }
        if ($InputText) {
            if ($isWsl) { $process.StandardInput.NewLine = "`n" }
            $process.StandardInput.WriteLine($InputText)
            $process.StandardInput.Close()
        }
        $process | Add-Member -NotePropertyName SgTransportPath -NotePropertyValue $transportPath
        return $process
    } catch {
        if ($process) {
            try { if (-not $process.HasExited) { Stop-SgProcessTree $process.Id $process.StartTime.ToUniversalTime() } } catch {}
            $process.Dispose()
        }
        if ($transportPath -and (Test-Path -LiteralPath $transportPath)) { Remove-Item -LiteralPath $transportPath -Force }
        throw
    }
}

# Returns what the capture holds once EOF arrives or $Milliseconds elapse. When an
# inherited grandchild keeps the pipe open the text captured so far is returned.
# Normal output is complete long before the bound: readers hit EOF at child exit.
function Read-SgBoundedCapture([ShipGlowsPipeCapture]$Capture, [int]$Milliseconds = 5000) {
    [void]$Capture.WaitForEof($Milliseconds)
    return [string]$Capture.Text
}

function Invoke-SgBoundedProcess {
    param([string]$File, [string[]]$Arguments, [int]$TimeoutSeconds = 60, [string]$InputText = '', [scriptblock]$ProgressCallback)
    $process = $null
    try {
        $process = Start-SgEncodedProcess -File $File -Arguments $Arguments -InputText $InputText -Capture
        $startTime = $process.StartTime.ToUniversalTime()
        $stdoutTask = [ShipGlowsPipeCapture]::new($process.StandardOutput)
        $stderrTask = [ShipGlowsPipeCapture]::new($process.StandardError)
        $watch = [Diagnostics.Stopwatch]::StartNew()
        while (-not $process.WaitForExit(200)) {
            if ($ProgressCallback) { & $ProgressCallback ([int][Math]::Floor($watch.Elapsed.TotalSeconds)) }
            if ($watch.Elapsed.TotalSeconds -ge $TimeoutSeconds) {
                Stop-SgProcessTree $process.Id $startTime
                return [pscustomobject]@{ ExitCode=-1; Output='Command timed out and its process tree was stopped.'; TimedOut=$true }
            }
        }
        $process.WaitForExit()
        # A grandchild that inherited the redirected pipes keeps them open after
        # the child exits, so the readers may never reach EOF: bound the wait.
        $readWatch = [Diagnostics.Stopwatch]::StartNew()
        $stdoutText = Read-SgBoundedCapture $stdoutTask 5000
        $stderrText = Read-SgBoundedCapture $stderrTask (5000 - [int]$readWatch.ElapsedMilliseconds)
        $output = @($stdoutText,$stderrText) -join [Environment]::NewLine
        return [pscustomobject]@{ ExitCode=$process.ExitCode; Output=$output.Trim(); TimedOut=$false }
    } catch { return [pscustomobject]@{ ExitCode=-1; Output=$_.Exception.Message; TimedOut=$false } }
    finally {
        if ($process) {
            $transportPath = [string]$process.SgTransportPath
            $process.Dispose()
            if ($transportPath -and (Test-Path -LiteralPath $transportPath)) { Remove-Item -LiteralPath $transportPath -Force }
        }
    }
}

# npm registry lookups take 1.5 to 3 s each and an update needs a dozen of them.
# They are started together early and collected where each version is needed;
# a lookup that failed or is missing is simply run again by the caller.
function Start-SgNpmVersionPrefetch {
    param([string]$NpmPath, [string[]]$Packages, [int]$Throttle = 6, [int]$TimeoutSeconds = 45)
    $prefetch = [pscustomobject]@{ Pool=$null; Jobs=@{} }
    if ([string]::IsNullOrWhiteSpace($NpmPath) -or -not (Test-Path -LiteralPath $NpmPath -PathType Leaf)) { return $prefetch }
    try {
        $state = [Management.Automation.Runspaces.InitialSessionState]::CreateDefault()
        $state.ImportPSModule([string[]]@($PSCommandPath))
        $pool = [runspacefactory]::CreateRunspacePool(1, [Math]::Max(1,$Throttle), $state, $Host)
        $pool.Open()
        $prefetch.Pool = $pool
        foreach ($package in @($Packages | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique)) {
            $shell = [powershell]::Create()
            $shell.RunspacePool = $pool
            [void]$shell.AddCommand('Invoke-SgBoundedProcess').AddParameter('File',$NpmPath).AddParameter('Arguments',[string[]]@('view',$package,'version','--json','--registry=https://registry.npmjs.org/')).AddParameter('TimeoutSeconds',$TimeoutSeconds)
            $prefetch.Jobs[$package] = [pscustomobject]@{ Shell=$shell; Async=$shell.BeginInvoke() }
        }
    } catch { Stop-SgNpmVersionPrefetch $prefetch; return [pscustomobject]@{ Pool=$null; Jobs=@{} } }
    return $prefetch
}

function Receive-SgNpmVersionPrefetch {
    param($Prefetch, [string]$Package, [int]$TimeoutSeconds = 60)
    if (-not $Prefetch -or -not $Prefetch.Jobs -or -not $Prefetch.Jobs.ContainsKey($Package)) { return $null }
    $job = $Prefetch.Jobs[$Package]
    $Prefetch.Jobs.Remove($Package)
    try {
        if (-not $job.Async.AsyncWaitHandle.WaitOne([TimeSpan]::FromSeconds($TimeoutSeconds))) { $job.Shell.Stop(); return $null }
        $result = @($job.Shell.EndInvoke($job.Async)) | Select-Object -Last 1
        if ($result -and $result.PSObject.Properties['ExitCode'] -and $result.PSObject.Properties['Output'] -and $result.PSObject.Properties['TimedOut']) { return $result }
        return $null
    } catch { return $null }
    finally { $job.Shell.Dispose() }
}

function Stop-SgNpmVersionPrefetch {
    param($Prefetch)
    if (-not $Prefetch) { return }
    foreach ($package in @($Prefetch.Jobs.Keys)) {
        try { $Prefetch.Jobs[$package].Shell.Stop(); $Prefetch.Jobs[$package].Shell.Dispose() } catch { }
    }
    $Prefetch.Jobs.Clear()
    if ($Prefetch.Pool) { try { $Prefetch.Pool.Close(); $Prefetch.Pool.Dispose() } catch { } }
}

function Invoke-SgInteractiveBoundedProcess {
    param([string]$File, [string[]]$Arguments, [int]$TimeoutSeconds)
    $process = $null
    try {
        $process = Start-SgEncodedProcess -File $File -Arguments $Arguments
        $startTime = $process.StartTime.ToUniversalTime()
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) { Stop-SgProcessTree $process.Id $startTime; return $false }
        return $process.ExitCode -eq 0
    } catch { return $false }
    finally {
        if ($process) {
            $transportPath = [string]$process.SgTransportPath
            $process.Dispose()
            if ($transportPath -and (Test-Path -LiteralPath $transportPath)) { Remove-Item -LiteralPath $transportPath -Force }
        }
    }
}

function Invoke-SgDiagnosticCommand {
    param([string]$File, [string[]]$Arguments, [scriptblock]$Runner, [int]$TimeoutSeconds = 60)
    if ($Runner) { return & $Runner $File $Arguments $TimeoutSeconds }
    return Invoke-SgBoundedProcess -File $File -Arguments $Arguments -TimeoutSeconds $TimeoutSeconds
}

function Get-SgFlutterAndroidDiagnostic {
    param(
        [string]$FlutterPath, [string]$DartPath, [string]$JavaPath, [string]$SdkManagerPath, [string]$AdbPath, [string]$EmulatorPath,
        [scriptblock]$Runner = $null
    )
    if ([string]::IsNullOrWhiteSpace($FlutterPath)) {
        return [pscustomobject]@{ ToolchainReady=$false; LicensesReady=$false; DeviceReady=$false; TimedOut=$false; Reason='Flutter executable is missing.' }
    }
    $flutterVersion = Invoke-SgDiagnosticCommand $FlutterPath @('--version') $Runner 30
    $dartVersion = Invoke-SgDiagnosticCommand $DartPath @('--version') $Runner 30
    $javaVersion = Invoke-SgDiagnosticCommand $JavaPath @('-version') $Runner 30
    $sdkVersion = Invoke-SgDiagnosticCommand $SdkManagerPath @('--version') $Runner 30
    $adbVersion = Invoke-SgDiagnosticCommand $AdbPath @('version') $Runner 30
    $doctor = Invoke-SgDiagnosticCommand $FlutterPath @('doctor','-v') $Runner 90
    $devices = Invoke-SgDiagnosticCommand $FlutterPath @('devices') $Runner 45
    $timedOut = @($flutterVersion,$dartVersion,$javaVersion,$sdkVersion,$adbVersion,$doctor,$devices | Where-Object TimedOut).Count -gt 0
    $flutterReleaseEvidence = $flutterVersion.Output -match '(?m)^Flutter \d+'
    $flutterDetachedEvidence = $flutterVersion.Output -match '(?im)^\s*Flutter\s+\u2022\s+channel\s+\[user-branch\]' -and $flutterVersion.Output -match '(?im)^\s*Framework\s+\u2022\s+revision\s+[0-9a-f]{7,40}\b' -and $flutterVersion.Output -match '(?im)^\s*Tools\s+\u2022\s+Dart\s+\d+'
    $versionsReady = $flutterVersion.ExitCode -eq 0 -and ($flutterReleaseEvidence -or $flutterDetachedEvidence) -and $dartVersion.ExitCode -eq 0 -and $dartVersion.Output -match '(?i)Dart SDK version|Flutter \d+' -and $javaVersion.ExitCode -eq 0 -and $javaVersion.Output -match '(?i)(openjdk|java).*\b17\b' -and $sdkVersion.ExitCode -eq 0 -and $sdkVersion.Output -match '\d+' -and $adbVersion.ExitCode -eq 0 -and $adbVersion.Output -match '(?i)Android Debug Bridge'
    $androidLine = '(?im)^.*Android toolchain - develop for Android devices(?:\s+\([^\r\n]+\))?(?:\s+\[[0-9]+(?:[.,][0-9]+)?(?:ms|s)\])?\s*$'
    $explicitAndroidFailure = $doctor.Output -match '(?im)^\s*\[(?:!|X)\]\s+Android toolchain\b'
    $explicitHealthySummary = $doctor.Output -match '(?im)\bNo issues found!\s*$'
    $successMarker = '(?:' + [regex]::Escape([string][char]0x2713) + '|' + [regex]::Escape([string][char]0x221A) + ')'
    $explicitHealthyAndroid = $doctor.Output -match "(?im)^\[$successMarker\]\s+Android toolchain\b"
    $androidDoctor = $doctor.ExitCode -eq 0 -and $doctor.Output -match $androidLine -and -not $explicitAndroidFailure -and ($explicitHealthyAndroid -or $explicitHealthySummary)
    $licensesReady = $androidDoctor -and $doctor.Output -match '(?im)All Android licenses accepted[.]?\s*$'
    $deviceReady = $devices.ExitCode -eq 0 -and $devices.Output -match '(?im)\b(android|device-[0-9]+)\b' -and $devices.Output -notmatch '(?i)No devices detected|0 connected devices'
    $toolchainReady = -not $timedOut -and $versionsReady -and $androidDoctor -and $licensesReady
    $reason = if ($timedOut) { 'A bounded diagnostic timed out.' } elseif (-not $versionsReady) { 'Flutter, Dart, JDK 17, sdkmanager, or adb version evidence is missing.' } elseif (-not $androidDoctor) { 'flutter doctor did not confirm the Android toolchain.' } elseif (-not $licensesReady) { 'Android SDK licenses are pending.' } elseif (-not $deviceReady) { 'No usable Android device is connected.' } else { '' }
    [pscustomobject]@{
        ToolchainReady = $toolchainReady
        LicensesReady = $licensesReady
        DeviceReady = $deviceReady
        EmulatorInstalled = -not [string]::IsNullOrWhiteSpace($EmulatorPath)
        TimedOut = $timedOut
        Reason = $reason
        DoctorOutput = $doctor.Output
        DevicesOutput = $devices.Output
    }
}

Export-ModuleMember -Function Move-SgAtomicReplace,Get-SgTauriAndroidBaseline,Get-SgTauriAndroidProjectState,New-SgTauriAndroidMigrationHandoff,Get-SgTauriMiseConfig,Get-SgTauriAndroidHostPlan,Get-SgTauriRustWrapperContent,Get-SgTauriRustTargetAddArguments,Test-SgTauriRustTargetAddResult,Get-SgTauriDesktopBaseline,Get-SgTauriDesktopMiseConfig,Resolve-SgTrustedMisePath,Invoke-SgIsolatedTauriMise,Test-SgTauriDesktopRustToolchain,Test-SgTauriDesktopRustWrappers,Install-SgTauriDesktopRustToolchain,Get-SgWindowsWebView2State,Get-SgTauriWindowsEnvironmentObservation,Get-SgAndroidCoordinates,Test-SgSupportedAndroidArchitecture,Get-SgAndroidInstallPlan,Get-SgWindowsIdeInstallPlan,Get-SgAndroidStudioState,Get-SgVisualStudioCppState,Get-SgAndroidProvisionPlan,Test-SgAndroidLicenseResult,Test-SgWindowsDeveloperMode,Get-SgDeveloperModeGuidancePlan,Test-SgWindowsHypervisorEvidence,Test-SgAndroidAcceleration,Get-SgEmulatorProvisionPlan,Get-SgAndroidEmulatorProvisionState,Get-SgFlutterInstallState,Get-SgDisabledServices,Remove-SgDisabledServiceNeeds,Get-SgProjectServiceNeeds,Resolve-SgAndroidCommandLineToolsPackage,Resolve-SgAdoptiumJdkPackage,Get-SgServiceCliPlan,Get-SgMachineToolboxPlan,Get-SgMachineToolboxMiseConfig,Get-SgMachineToolboxWrapperContent,Get-SgAgentInstallPlan,Get-SgGeminiMcpAddArguments,Get-SgGeminiMcpConfigState,Get-SgStackMcpDefinitions,Get-SgHoverifyExtensionState,Get-SgProjectMcpDefinitions,Get-SgProjectAgentMcpConfigPlan,Get-SgManagedProjectConfigWritePlan,Write-SgManagedProjectConfig,Get-SgStringSha256,Test-SgServiceCliResult,Test-SgMiseVersionResult,Test-SgCodexMcpResult,Test-SgChromiumExecutableResult,Resolve-SgKiloCommand,Get-SgAgentMcpPlan,Get-SgAgentConfigWritePlan,Resolve-SgAgentConfigPath,Write-SgNewAgentConfig,Test-SgVersionCommand,Resolve-SgExistingJdk17,Resolve-SgExistingAndroidSdk,Set-SgResolvedToolProcessEnvironment,Expand-SgVerifiedZip,Invoke-SgBoundedProcess,Invoke-SgInteractiveBoundedProcess,Get-SgFlutterAndroidDiagnostic
Export-ModuleMember -Function Get-SgMcpCatalogServer
Export-ModuleMember -Function Select-SgMachineToolboxFallbackVersion
Export-ModuleMember -Function Start-SgNpmVersionPrefetch,Receive-SgNpmVersionPrefetch,Stop-SgNpmVersionPrefetch
Export-ModuleMember -Function Get-SgToolCatalogEntry
Export-ModuleMember -Function Resolve-SgTrustedWingetIdentity
Export-ModuleMember -Function Get-SgAndroidSdkRoot,Get-SgFlutterSdkRoot,Get-SgFlutterGradleDefaults,Get-SgFlutterAndroidBuildRequirements,Get-SgFlutterAndroidSdkVerdict
Export-ModuleMember -Function Get-SgShipGlowsJdkHome,Get-SgFlutterSettingsPath,Get-SgFlutterConfiguredJdkDir,Get-SgJdkMajorVersion,Get-SgAndroidStudioJbrHome,Resolve-SgFlutterEffectiveJdk,Get-SgGradleWrapperVersion,Get-SgGradleJavaSupport,Test-SgGradleJdkCompatible,Get-SgFlutterAndroidJdkVerdict
