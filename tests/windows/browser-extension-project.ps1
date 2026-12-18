$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$modulePath = Join-Path $root 'cli\windows\ShipGlows.DevServer.psm1'
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-browser-extension-{0}" -f [guid]::NewGuid().ToString('N'))

try {
    New-Item -ItemType Directory -Path $fixture -Force | Out-Null
    $extension = Join-Path $fixture 'toolglows'
    $vite = Join-Path $fixture 'site'
    $incomplete = Join-Path $fixture 'incomplete-extension'
    $unsafeManager = Join-Path $fixture 'unsafe-package-manager'
    foreach ($path in @($extension,$vite,$incomplete,$unsafeManager)) { New-Item -ItemType Directory -Path $path -Force | Out-Null }

    [IO.File]::WriteAllText((Join-Path $extension 'package.json'), @'
{"name":"toolglows","packageManager":"pnpm@10.33.2","scripts":{"dev":"vite","dev:chrome":"vite -c vite.chrome.config.ts"},"devDependencies":{"@crxjs/vite-plugin":"^2.7.1","vite":"^8.2.2"}}
'@, [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $extension 'pnpm-lock.yaml'), "lockfileVersion: '9.0'`n", [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $vite 'package.json'), '{"scripts":{"dev":"vite"},"devDependencies":{"vite":"^8.2.2"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $incomplete 'package.json'), '{"scripts":{"dev":"vite"},"devDependencies":{"@crxjs/vite-plugin":"^2.7.1","vite":"^8.2.2"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $unsafeManager 'package.json'), '{"packageManager":"pnpm@10.33.2 & whoami","scripts":{"dev:chrome":"vite"},"devDependencies":{"@crxjs/vite-plugin":"^2.7.1"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $unsafeManager 'pnpm-lock.yaml'), "lockfileVersion: '9.0'`n", [Text.UTF8Encoding]::new($false))

    Import-Module $modulePath -Force
    Assert-Sg ((Get-SgProjectKind $extension) -eq 'browser-extension') 'CRXJS extension was not classified before generic Vite.'
    Assert-Sg ((Get-SgProjectKind $vite) -eq 'vite') 'Generic Vite project changed kind.'
    Assert-Sg ((Get-SgProjectKind $incomplete) -eq 'vite') 'Extension dependency without explicit dev:chrome script became an executable extension contract.'

    $module = Get-Module ShipGlows.DevServer
    $readinessFunction = & $module { ${function:Wait-SgBrowserExtensionReady}.ToString() }
    Assert-Sg ($readinessFunction -notmatch 'Min\(\[Math\]::Max\(0, \$TimeoutSeconds\), 60\)') 'Extension readiness still truncates the requested 90-second startup budget to 60 seconds.'
    $plan = & $module {
        param($Project)
        function Get-SgCommandPath([string[]]$Names) {
            if ($Names -contains 'corepack.cmd') { return 'C:\tools\corepack.cmd' }
            if ($Names -contains 'pnpm.cmd') { return 'C:\tools\pnpm.cmd' }
            return $null
        }
        New-SgDependencyPlan $Project 'browser-extension'
    } $extension
    Assert-Sg ($plan.Manager -eq 'C:\tools\corepack.cmd') 'Pinned pnpm project did not select Corepack.'
    Assert-Sg (($plan.Arguments -join ' ') -eq 'pnpm@10.33.2 install --frozen-lockfile') 'Pinned pnpm install arguments drifted.'

    $unsafeRejected = $false
    try {
        & $module { param($Project) New-SgDependencyPlan $Project 'browser-extension' } $unsafeManager | Out-Null
    } catch { $unsafeRejected = $_.Exception.Message -match 'Unsupported packageManager declaration' }
    Assert-Sg $unsafeRejected 'Unsafe packageManager text reached the command plan.'

    $launch = & $module {
        param($Project)
        function Get-SgCommandPath([string[]]$Names) { return 'C:\tools\corepack.cmd' }
        Get-SgLaunchSpec $Project 'browser-extension' 32145
    } $extension
    $launchText = $launch.Arguments -join ' '
    Assert-Sg ($launchText -match 'pnpm@10[.]33[.]2 run dev:chrome --host 127[.]0[.]0[.]1 --port 32145') 'Extension launch did not use the explicit Chrome script and reserved HMR port.'
    Assert-Sg ($launchText -notmatch 'run dev:chrome -- --host') 'Pinned pnpm launch forwarded a redundant option separator to Vite.'

    $dist = Join-Path $extension 'dist\chrome'
    New-Item -ItemType Directory -Path $dist -Force | Out-Null
    $manifest = Join-Path $dist 'manifest.json'
    [IO.File]::WriteAllText($manifest, '{"name":"ToolGlows","version":"1.0.0","manifest_version":3}', [Text.UTF8Encoding]::new($false))
    (Get-Item -LiteralPath $manifest).LastWriteTimeUtc = [DateTime]::UtcNow
    $ready = & $module {
        param($Project)
        function Test-SgProcessIdentity([object]$Entry) { return $true }
        function Test-SgPortAvailable([int]$Port) { return $false }
        Wait-SgBrowserExtensionReady $Project 32145 1 ([pscustomobject]@{ startTimeUtc=[DateTimeOffset]::UtcNow.AddSeconds(-2).ToString('o') }) ''
    } $extension
    Assert-Sg ($ready.Ready -and $ready.ManifestPath -eq $manifest) 'Fresh Manifest V3 package was not accepted as extension readiness evidence.'

    [IO.File]::WriteAllText($manifest, '{"name":"ToolGlows","version":"1.0.0","manifest_version":2}', [Text.UTF8Encoding]::new($false))
    $invalidManifest = & $module {
        param($Project)
        function Test-SgProcessIdentity([object]$Entry) { return $true }
        function Test-SgPortAvailable([int]$Port) { return $false }
        Wait-SgBrowserExtensionReady $Project 32145 0 ([pscustomobject]@{ startTimeUtc=[DateTimeOffset]::UtcNow.AddSeconds(-2).ToString('o') }) ''
    } $extension
    Assert-Sg (-not $invalidManifest.Ready) 'Manifest V2 was accepted by the Manifest V3 readiness contract.'

    [IO.File]::WriteAllText($manifest, '{"name":"Ordinary package metadata","version":"1.0.0"}', [Text.UTF8Encoding]::new($false))
    $missingManifestVersion = & $module {
        param($Manifest)
        Test-SgBrowserExtensionManifest $Manifest ([DateTime]::UtcNow.AddMinutes(-1))
    } $manifest
    Assert-Sg (-not $missingManifestVersion) 'An ordinary manifest without manifest_version was not rejected safely.'

    [IO.File]::WriteAllText($manifest, '{"name":"ToolGlows","version":"1.0.0","manifest_version":3}', [Text.UTF8Encoding]::new($false))
    (Get-Item -LiteralPath $manifest).LastWriteTimeUtc = [DateTime]::UtcNow.AddMinutes(-10)
    $staleManifest = & $module {
        param($Project)
        function Test-SgProcessIdentity([object]$Entry) { return $true }
        function Test-SgPortAvailable([int]$Port) { return $false }
        Wait-SgBrowserExtensionReady $Project 32145 0 ([pscustomobject]@{ startTimeUtc=[DateTimeOffset]::UtcNow.ToString('o') }) ''
    } $extension
    Assert-Sg (-not $staleManifest.Ready) 'A stale unpacked manifest was accepted as current startup evidence.'

    [void](Write-SgProjectEnvironment $extension 32145 -Kind 'browser-extension')
    $environment = Get-SgProjectEnvironment $extension
    $environmentText = [IO.File]::ReadAllText((Join-Path $extension 'ENVIRONMENT.md'))
    Assert-Sg ($environment.Kind -eq 'browser-extension' -and -not $environment.Url) 'Extension environment still claims an ordinary local web URL.'
    Assert-Sg ($environmentText -match 'Unpacked Chrome directory: `dist/chrome`') 'Extension environment omitted the unpacked Chrome target.'

    $runtime = Join-Path $fixture 'runtime'
    $staleRoot = Join-Path $fixture 'deleted-worktree-residue'
    New-Item -ItemType Directory -Path (Join-Path $staleRoot 'app') -Force | Out-Null
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    $config = [pscustomobject]@{
        Workspace = $fixture
        RuntimeDirectory = $runtime
        RegistryPath = Join-Path $runtime 'registry.json'
        LockPath = Join-Path $runtime 'registry.lock'
    }
    $staleRegistry = [pscustomobject]@{
        schemaVersion = 1
        projects = @(
            [pscustomobject]@{
                name='toolglows'; path=$extension; rootPath=$extension; launchPath=$extension; kind='vite'; port=0; status='stopped'; pid=0
            },
            [pscustomobject]@{
                name='deleted-worktree-site'; path=(Join-Path $staleRoot 'site'); rootPath=$staleRoot; launchPath=(Join-Path $staleRoot 'site'); kind='astro'; port=0; status='stopped'; pid=0
            }
        )
    }
    [IO.File]::WriteAllText($config.RegistryPath, ($staleRegistry | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
    $migratedPaths = @(Sync-SgRegisteredProjectEnvironments $config)
    # One reconciliation enumerates the machine's processes (5 to 8 s): the batch runs it once, not per root.
    $syncDefinition = [string](Get-Command Sync-SgRegisteredProjectEnvironments).Definition
    Assert-Sg ([regex]::Matches($syncDefinition, 'Reconcile-SgRegistry \$Config').Count -eq 1 -and $syncDefinition.IndexOf('Reconcile-SgRegistry $Config') -lt $syncDefinition.IndexOf('foreach (') -and $syncDefinition.Contains('Register-SgProject $Config $root -SkipReconcile')) 'Installer synchronization must reconcile the registry once before the loop, not once per project root.'
    $migratedEntry = @((Read-SgRegistry $config).projects | Where-Object { $_.path -eq $extension }) | Select-Object -First 1
    Assert-Sg ($migratedPaths -contains $extension) 'Installer synchronization omitted the registered extension path.'
    Assert-Sg ($migratedEntry -and $migratedEntry.kind -eq 'browser-extension') 'Installer synchronization left the registry on its stale Vite kind.'
    Assert-Sg ($migratedPaths -notcontains (Join-Path $staleRoot 'site')) 'Installer synchronization retained a vanished launch surface from a residual project root.'
    Assert-Sg (@((Read-SgRegistry $config).projects | Where-Object { $_.rootPath -eq $staleRoot }).Count -eq 1) 'Synchronization must preserve stale registry history until an explicit unregister action.'

    # An empty or non-object manifest.json must not abort project discovery (installer migration).
    foreach ($content in @('', '[]', '"text"')) {
        $odd = Join-Path $fixture ('odd-manifest-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $odd -Force | Out-Null
        [IO.File]::WriteAllText((Join-Path $odd 'manifest.json'), $content, [Text.UTF8Encoding]::new($false))
        $parsed = & $module { param($Path) Read-SgBrowserExtensionManifest $Path } (Join-Path $odd 'manifest.json')
        Assert-Sg ($null -eq $parsed) "A non-object manifest.json was treated as a browser extension: '$content'"
    }

    # A WXT extension is ready once wxt is installed; it never needs the crxjs plugin.
    $wxt = Join-Path $fixture 'wxt-extension'
    New-Item -ItemType Directory -Path (Join-Path $wxt 'node_modules') -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $wxt 'package.json'), '{"name":"wxt-extension","scripts":{"dev":"wxt"},"devDependencies":{"wxt":"0.21.4"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $wxt 'pnpm-lock.yaml'), "lockfileVersion: '9.0'`n", [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $wxt 'node_modules\.modules.yaml'), "layoutVersion: 5`n", [Text.UTF8Encoding]::new($false))
    Assert-Sg ((Get-SgProjectKind $wxt) -eq 'browser-extension') 'WXT extension was not classified as a browser extension.'
    Assert-Sg (-not (& $module { param($Project) Test-SgDependencyArtifacts $Project 'browser-extension' } $wxt)) 'WXT extension without wxt installed passed the dependency check.'
    New-Item -ItemType Directory -Path (Join-Path $wxt 'node_modules\wxt') -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $wxt 'node_modules\wxt\package.json'), '{"name":"wxt","version":"0.21.4"}', [Text.UTF8Encoding]::new($false))
    Assert-Sg (& $module { param($Project) Test-SgDependencyArtifacts $Project 'browser-extension' } $wxt) 'Installed WXT extension still required @crxjs/vite-plugin.'
    # A plain extension built by its own Node scripts, with no dependency, needs no node_modules.
    $plain = Join-Path $fixture 'plain-extension'
    New-Item -ItemType Directory -Path (Join-Path $plain 'dist') -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $plain 'package.json'), '{"name":"plain-extension","scripts":{"build":"node scripts/build.mjs","dev:chrome":"node scripts/dev.mjs"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $plain 'dist\manifest.json'), '{"manifest_version":3,"name":"Plain","version":"0.1.0"}', [Text.UTF8Encoding]::new($false))
    Assert-Sg (& $module { param($Project) Test-SgDependencyArtifacts $Project 'browser-extension' } $plain) 'A dependency-free plain extension still required node_modules and @crxjs/vite-plugin.'
    [IO.File]::WriteAllText((Join-Path $plain 'package.json'), '{"name":"plain-extension","scripts":{"dev:chrome":"vite"},"devDependencies":{"vite":"7.0.0"}}', [Text.UTF8Encoding]::new($false))
    Assert-Sg (-not (& $module { param($Project) Test-SgDependencyArtifacts $Project 'browser-extension' } $plain)) 'An extension with uninstalled dependencies passed the dependency check.'
    [void](Write-SgProjectEnvironment $wxt 32146 -Kind 'browser-extension')
    $wxtEnvironmentText = [IO.File]::ReadAllText((Join-Path $wxt 'ENVIRONMENT.md'))
    Assert-Sg ($wxtEnvironmentText -match 'Unpacked Chrome directory: `\.output/chrome-mv3-dev`') 'WXT extension environment did not name the WXT dev output.'
    $wxtExperience = Get-SgProjectExperience 'browser-extension' 32146 '' '' $wxt
    Assert-Sg ($wxtExperience.Artifact -eq '.output\chrome-mv3-dev' -and $wxtExperience.StartOutcome -match 'chrome-mv3-dev' -and $wxtExperience.OpenNextAction -match 'chrome-mv3-dev') 'WXT extension status still names dist\chrome.'
    Assert-Sg ((Get-SgProjectExperience 'browser-extension' 32145 '' '' $extension).Artifact -eq 'dist\chrome') 'CRXJS extension status lost its dist\chrome directory.'
    Assert-Sg ((Get-SgProjectExperience 'browser-extension' 32145).Artifact -eq 'dist\chrome') 'Extension status without a project path changed its default directory.'

    # A build that writes its unpacked extension straight into dist\ (no dist\chrome, no root manifest.json) is still that surface.
    $flat = Join-Path $fixture 'flat-dist-extension'
    New-Item -ItemType Directory -Path (Join-Path $flat 'dist') -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $flat 'package.json'), '{"name":"flat-dist","scripts":{"build":"node scripts/build.mjs"}}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $flat 'dist\manifest.json'), '{"name":"FlatDist","version":"0.1.0","manifest_version":3}', [Text.UTF8Encoding]::new($false))
    Assert-Sg ((Get-SgProjectKind $flat) -eq 'browser-extension') 'A build output at dist\manifest.json was not classified as a browser extension.'
    Assert-Sg ((& $module { param($Project) Get-SgBrowserExtensionUnpackedDirectory $Project } $flat) -eq 'dist') 'The unpacked directory ignored the dist\manifest.json build output.'
    Assert-Sg ((Get-SgProjectExperience 'browser-extension' 0 '' '' $flat).Artifact -eq 'dist') 'Extension status named a directory that holds no manifest.json.'
    Assert-Sg (-not (Test-SgProjectSurfaceMissing ([pscustomobject]@{ path=$flat; launchPath=$flat; kind='browser-extension'; status='stopped'; port=0 }))) 'A built extension whose manifest moved into dist was reported as missing.'
    [void](Write-SgProjectEnvironment $flat 0 -Kind 'browser-extension')
    Assert-Sg ([IO.File]::ReadAllText((Join-Path $flat 'ENVIRONMENT.md')) -match 'Unpacked Chrome directory: `dist`') 'Extension environment did not name the real dist directory.'

    # Open must launch a browser executable: chrome:// has no Windows handler and blocks on Open With.
    $wxtOutput = Join-Path $wxt '.output\chrome-mv3-dev'
    New-Item -ItemType Directory -Path $wxtOutput -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $wxtOutput 'manifest.json'), '{"name":"WXT","version":"1.0.0","manifest_version":3}', [Text.UTF8Encoding]::new($false))
    $openEntry = [pscustomobject]@{ name='wxt-extension'; path=$wxt; kind='browser-extension'; status='running'; port=32146 }
    foreach ($case in @(
        @{ Browser=[pscustomobject]@{ Product='Microsoft Edge'; ExecutablePath='C:\Edge\msedge.exe'; ExtensionsUrl='edge://extensions/' }; Expected=@('C:\Edge\msedge.exe|edge://extensions/', "$wxtOutput|") },
        @{ Browser=$null; Expected=@("$wxtOutput|") }
    )) {
        $launched = & $module {
            param($Entry, $Browser)
            $script:sgLaunched = New-Object 'System.Collections.Generic.List[string]'
            function Get-SgExtensionManagerBrowser { return $Browser }
            function Start-Process([string]$FilePath, [string[]]$ArgumentList) { $script:sgLaunched.Add("$FilePath|$($ArgumentList -join ' ')") }
            function Write-SgWarn([string]$Message) { }
            function Write-SgInfo([string]$Message) { }
            [void](Open-SgProject $null $Entry)
            return @($script:sgLaunched)
        } $openEntry $case.Browser
        Assert-Sg (($launched -join ';') -eq ($case.Expected -join ';')) "Extension open launched '$($launched -join ';')' instead of '$($case.Expected -join ';')'."
        Assert-Sg (-not ($launched | Where-Object { $_ -like 'chrome://*' })) 'Extension open still hands a chrome:// URL to ShellExecute.'
    }

    # A declared .shipglows.node.json runs the dev command through Doppler with only its public keys.
    $nodeRecipe = Join-Path $extension '.shipglows.node.json'
    $launchFor = {
        param($Project, [bool]$WithDoppler = $true)
        & $module {
            param($Project, $WithDoppler)
            function Get-SgCommandPath([string[]]$Names) {
                if ($Names -contains 'doppler.exe') { if ($WithDoppler) { return 'C:\tools\doppler.exe' } else { return $null } }
                return 'C:\tools\corepack.cmd'
            }
            (Get-SgLaunchSpec $Project 'browser-extension' 32145).Arguments -join ' '
        } $Project $WithDoppler
    }
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"publicEnvironment":["CONVEX_URL"]}', [Text.UTF8Encoding]::new($false))
    $dopplerLaunch = & $launchFor $extension
    Assert-Sg ($dopplerLaunch -match [regex]::Escape('call "C:\tools\doppler.exe" run --project toolglows --config dev --only-secrets CONVEX_URL --no-fallback --no-check-version --silent -- "C:\tools\corepack.cmd" pnpm@10.33.2 run dev:chrome --host 127.0.0.1 --port 32145 & rem ')) "Declared Doppler recipe did not wrap the extension launch: $dopplerLaunch"
    $missingDoppler = $false
    try { [void](& $launchFor $extension $false) } catch { $missingDoppler = $_.Exception.Message -match 'requires Doppler' }
    Assert-Sg $missingDoppler 'A declared Doppler recipe fell back to an unconfigured launch when Doppler is missing.'
    # A production config needs the explicit public-only opt-in and still injects only the declared keys.
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd","productionPublicOnly":true},"publicEnvironment":["CONVEX_URL"]}', [Text.UTF8Encoding]::new($false))
    $productionLaunch = & $launchFor $extension
    Assert-Sg ($productionLaunch -match [regex]::Escape('run --project toolglows --config prd --only-secrets CONVEX_URL --no-fallback')) "Opted-in production recipe did not launch with only its public keys: $productionLaunch"
    # inject: all hands the whole development config to the process, still without a fallback cache.
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"inject":"all","publicEnvironment":[]}', [Text.UTF8Encoding]::new($false))
    $allLaunch = & $launchFor $extension
    Assert-Sg ($allLaunch -match [regex]::Escape('run --project toolglows --config dev --no-fallback --no-check-version --silent -- ')) "Whole-config development recipe did not launch through Doppler: $allLaunch"
    Assert-Sg ($allLaunch -notmatch 'only-secrets') "Whole-config development recipe still filtered its keys: $allLaunch"
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"inject":"public","publicEnvironment":["CONVEX_URL"]}', [Text.UTF8Encoding]::new($false))
    Assert-Sg ((& $launchFor $extension) -match [regex]::Escape('--only-secrets CONVEX_URL --no-fallback')) 'An explicit inject "public" recipe stopped filtering its keys.'
    foreach ($invalid in @(
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd","productionPublicOnly":true},"inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"inject":"all","publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"inject":"everything","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd"},"publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd","productionPublicOnly":false},"publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd","productionPublicOnly":"true"},"publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev","productionPublicOnly":true},"publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"prd","productionPublicOnly":true},"publicEnvironment":["CLERK_SECRET_KEY"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"publicEnvironment":["CLERK_SECRET_KEY"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"toolglows","config":"dev"},"publicEnvironment":["CONVEX_URL"],"command":"x"}'
    )) {
        [IO.File]::WriteAllText($nodeRecipe, $invalid, [Text.UTF8Encoding]::new($false))
        $rejected = $false
        try { [void](& $launchFor $extension) } catch { $rejected = $_.Exception.Message -match 'Node (launch )?recipe' }
        Assert-Sg $rejected "Invalid Node recipe was accepted: $invalid"
    }
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[]}', [Text.UTF8Encoding]::new($false))
    Assert-Sg ((& $launchFor $extension) -notmatch 'doppler') 'A Doppler NONE recipe still launched through Doppler.'
    Remove-Item -LiteralPath $nodeRecipe -Force
    Assert-Sg ((& $launchFor $extension) -eq $launchText) 'An undeclared Node recipe changed the existing extension launch.'

    # A sops recipe runs the same command through ShipGlows.SecretRun.ps1 with an encrypted file of the checkout.
    New-Item -ItemType Directory -Path (Join-Path $fixture '.git') -Force | Out-Null
    $secretsDirectory = Join-Path $extension 'secrets'
    New-Item -ItemType Directory -Path $secretsDirectory -Force | Out-Null
    $secretsFile = Join-Path $secretsDirectory 'dev.sops.env'
    $encryptedLines = "CONVEX_URL=ENC[AES256_GCM,data:AA==,iv:AA==,tag:AA==,type:str]`nsops_age__list_0__map_recipient=age1test`nsops_mac=ENC[AES256_GCM,data:AA==,iv:AA==,tag:AA==,type:str]`nsops_version=3.13.3`n"
    [IO.File]::WriteAllText($secretsFile, $encryptedLines, [Text.UTF8Encoding]::new($false))
    $sopsLaunchFor = {
        param($Project, [bool]$WithSops = $true)
        & $module {
            param($Project, $WithSops)
            function Get-SgCommandPath([string[]]$Names) {
                if ($Names -contains 'sops.exe') { if ($WithSops) { return 'C:\tools\sops.exe' } else { return $null } }
                if ($Names -contains 'doppler.exe') { throw 'A sops recipe looked up Doppler.' }
                return 'C:\tools\corepack.cmd'
            }
            function Resolve-SgPowerShellExecutable { return 'C:\pwsh\pwsh.exe' }
            (Get-SgLaunchSpec $Project 'browser-extension' 32145).Arguments -join ' '
        } $Project $WithSops
    }
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"publicEnvironment":["CONVEX_URL"]}', [Text.UTF8Encoding]::new($false))
    $sopsLaunch = & $sopsLaunchFor $extension
    $helperPath = Join-Path (Split-Path $modulePath -Parent) 'ShipGlows.SecretRun.ps1'
    $expectedPrefix = "call `"C:\pwsh\pwsh.exe`" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$helperPath`" -SopsPath `"C:\tools\sops.exe`" -SecretsFile `"$secretsFile`" -Keys CONVEX_URL -CommandBase64 "
    Assert-Sg ($sopsLaunch.Contains($expectedPrefix)) "Declared sops recipe did not wrap the extension launch: $sopsLaunch"
    Assert-Sg ($sopsLaunch -match ' & rem ShipGlows:browser-extension:32145:') "The sops wrapper moved the managed signature off the outer command line: $sopsLaunch"
    $encodedCommand = [regex]::Match($sopsLaunch, '-CommandBase64 ([A-Za-z0-9+/=]+) & rem ').Groups[1].Value
    $decodedCommand = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encodedCommand))
    Assert-Sg ($decodedCommand -ceq '"C:\tools\corepack.cmd" pnpm@10.33.2 run dev:chrome --host 127.0.0.1 --port 32145') "The sops wrapper changed the wrapped command: $decodedCommand"
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"inject":"all","publicEnvironment":[]}', [Text.UTF8Encoding]::new($false))
    Assert-Sg ((& $sopsLaunchFor $extension) -notmatch ' -Keys ') 'A whole-config sops recipe still filtered its keys.'
    $missingSops = $false
    try { [void](& $sopsLaunchFor $extension $false) } catch { $missingSops = $_.Exception.Message -match 'requires sops' }
    Assert-Sg $missingSops 'A declared sops recipe fell back to an unconfigured launch when sops is missing.'
    foreach ($invalid in @(
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/prd.sops.env"},"inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/missing_dev.sops.env"},"inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"../../../secrets/dev.sops.env"},"inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":"secrets/dev.sops.env","inject":"all","publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"publicEnvironment":[]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"inject":"all","publicEnvironment":["CONVEX_URL"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"publicEnvironment":["CLERK_SECRET_KEY"]}',
        '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"doppler":{"project":"toolglows","config":"dev"},"inject":"all","publicEnvironment":[]}'
    )) {
        [IO.File]::WriteAllText($nodeRecipe, $invalid, [Text.UTF8Encoding]::new($false))
        $rejected = $false
        try { [void](& $sopsLaunchFor $extension) } catch { $rejected = $_.Exception.Message -match 'Node (launch )?recipe' }
        Assert-Sg $rejected "Invalid sops Node recipe was accepted: $invalid"
    }
    # A plaintext value in the secrets file is refused before anything starts.
    [IO.File]::WriteAllText($nodeRecipe, '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"inject":"all","publicEnvironment":[]}', [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText($secretsFile, "CLERK_SECRET_KEY=sk_test_plaintext`n" + $encryptedLines, [Text.UTF8Encoding]::new($false))
    $plaintextRefused = $false
    try { [void](& $sopsLaunchFor $extension) } catch { $plaintextRefused = $_.Exception.Message -match 'unencrypted value' }
    Assert-Sg $plaintextRefused 'A sops recipe accepted a secrets file holding a plaintext value.'
    Remove-Item -LiteralPath $nodeRecipe -Force

    Write-Host 'Windows browser-extension project support: OK'
} finally {
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
