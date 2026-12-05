$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# A plain Node server (Express, Fastify...) is a managed surface only through an explicit
# .shipglows.node.json server block: it never changes how Astro, Vite or extensions are classified.

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$modulePath = Join-Path $root 'cli\windows\ShipGlows.DevServer.psm1'
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-node-server-{0}" -f [guid]::NewGuid().ToString('N'))
$utf8 = [Text.UTF8Encoding]::new($false)

try {
    New-Item -ItemType Directory -Path $fixture -Force | Out-Null
    $worker = Join-Path $fixture 'worker'
    $plain = Join-Path $fixture 'plain-node'
    $vite = Join-Path $fixture 'site'
    foreach ($path in @($worker,$plain,$vite)) { New-Item -ItemType Directory -Path $path -Force | Out-Null }
    [IO.File]::WriteAllText((Join-Path $worker 'package.json'), '{"name":"worker","packageManager":"pnpm@8.11.0","scripts":{"start":"tsx server/index.ts","dev":"tsx watch server/index.ts"},"dependencies":{"express":"^5.3.0"}}', $utf8)
    [IO.File]::WriteAllText((Join-Path $worker 'pnpm-lock.yaml'), "lockfileVersion: '6.0'`n", $utf8)
    [IO.File]::WriteAllText((Join-Path $plain 'package.json'), '{"name":"plain","scripts":{"start":"node index.js"}}', $utf8)
    [IO.File]::WriteAllText((Join-Path $vite 'package.json'), '{"scripts":{"dev":"vite"},"devDependencies":{"vite":"^8.2.2"}}', $utf8)
    $recipePath = Join-Path $worker '.shipglows.node.json'
    $serverRecipe = '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"contentglows_app","config":"dev"},"inject":"all","publicEnvironment":[],"server":{"script":"start","readiness":"/health"}}'
    [IO.File]::WriteAllText($recipePath, $serverRecipe, $utf8)

    Import-Module $modulePath -Force -DisableNameChecking
    $module = Get-Module ShipGlows.DevServer

    # Detection: only the explicit server block opts in.
    Assert-Sg ((Get-SgProjectKind $worker) -ceq 'node-server') 'A .shipglows.node.json server block did not declare a Node server surface.'
    $plainRejected = $false
    try { [void](Get-SgProjectKind $plain) } catch { $plainRejected = $_.Exception.Message -like 'Unsupported or ambiguous project.*Node servers declared by a .shipglows.node.json server block*' }
    Assert-Sg $plainRejected 'A package.json without a server recipe became a runnable surface, or the error stopped naming the opt-in.'
    Assert-Sg ((Get-SgProjectKind $vite) -ceq 'vite') 'Generic Vite project changed kind.'
    [IO.File]::WriteAllText((Join-Path $vite '.shipglows.node.json'), '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"site","config":"dev"},"publicEnvironment":["CONVEX_URL"]}', $utf8)
    Assert-Sg ((Get-SgProjectKind $vite) -ceq 'vite') 'A Node recipe without a server block reclassified a Vite project.'
    [IO.File]::WriteAllText((Join-Path $vite '.shipglows.node.json'), '{not json', $utf8)
    Assert-Sg ((Get-SgProjectKind $vite) -ceq 'vite') 'An unreadable Node recipe hid the Vite surface.'
    Remove-Item -LiteralPath (Join-Path $vite '.shipglows.node.json') -Force
    $descriptors = @(Get-SgProjectDescriptors $fixture)
    Assert-Sg (@($descriptors | Where-Object { $_.Kind -ceq 'node-server' -and $_.LaunchPath -eq $worker }).Count -eq 1) 'The monorepo scan did not list the declared Node server surface.'

    # Launch: package-manager script through Doppler, whole dev config, PORT kept from the managed environment.
    $launchFor = {
        param($Project, [bool]$WithDoppler = $true)
        & $module {
            param($Project, $WithDoppler)
            function Get-SgCommandPath([string[]]$Names) {
                if ($Names -contains 'doppler.exe') { if ($WithDoppler) { return 'C:\tools\doppler.exe' } else { return $null } }
                return 'C:\tools\corepack.cmd'
            }
            (Get-SgLaunchSpec $Project 'node-server' 3042).Arguments -join ' '
        } $Project $WithDoppler
    }
    $launch = & $launchFor $worker
    $expected = 'call "C:\tools\doppler.exe" run --project contentglows_app --config dev --preserve-env=PORT --no-fallback --no-check-version --silent -- "C:\tools\corepack.cmd" pnpm@8.11.0 run start & rem ShipGlows:node-server:3042:'
    Assert-Sg ($launch.Contains($expected)) "Node server launch drifted: $launch"
    Assert-Sg ($launch -notmatch 'only-secrets') "A whole-config server recipe still filtered its keys: $launch"
    $missingDoppler = $false
    try { [void](& $launchFor $worker $false) } catch { $missingDoppler = $_.Exception.Message -match 'requires Doppler' }
    Assert-Sg $missingDoppler 'A declared Doppler server recipe fell back to an unconfigured launch.'

    [IO.File]::WriteAllText($recipePath, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"dev"}}', $utf8)
    $noneLaunch = & $launchFor $worker
    Assert-Sg ($noneLaunch -match [regex]::Escape('call "C:\tools\corepack.cmd" pnpm@8.11.0 run dev & rem ShipGlows:node-server:3042:')) "A Doppler NONE server recipe did not run its script directly: $noneLaunch"
    Assert-Sg ($noneLaunch -notmatch 'doppler') 'A Doppler NONE server recipe still launched through Doppler.'
    Assert-Sg ((& $module { param($Project) Get-SgNodeServerReadinessPath $Project } $worker) -ceq '') 'A recipe without readiness invented a readiness path.'

    [IO.File]::WriteAllText($recipePath, '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"serve"}}', $utf8)
    $missingScript = $false
    try { [void](& $launchFor $worker) } catch { $missingScript = $_.Exception.Message -match "script 'serve' is not declared" }
    Assert-Sg $missingScript 'A server script absent from package.json reached the launch command.'

    foreach ($invalid in @(
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":"start"}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"start & whoami"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"start","command":"node x.js"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"start","readiness":"health"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"start","readiness":"http://evil.example/health"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":"NONE","publicEnvironment":[],"server":{"script":"start","readiness":"/../health"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"contentglows_app","config":"prd","productionPublicOnly":true},"inject":"all","publicEnvironment":[],"server":{"script":"start"}}',
        '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"contentglows_app","config":"dev"},"inject":"all","publicEnvironment":[],"server":{"script":"start"},"command":"x"}'
    )) {
        [IO.File]::WriteAllText($recipePath, $invalid, $utf8)
        Assert-Sg ((Get-SgProjectKind $worker) -ceq 'node-server') "Detection of a server block depended on its validity: $invalid"
        $rejected = $false
        try { [void](& $launchFor $worker) } catch { $rejected = $_.Exception.Message -match 'Node (launch )?recipe' }
        Assert-Sg $rejected "Invalid Node server recipe was accepted: $invalid"
    }

    # A sops server recipe keeps the managed PORT over the decrypted file.
    New-Item -ItemType Directory -Path (Join-Path $fixture '.git') -Force | Out-Null
    $secretsDirectory = Join-Path $worker 'secrets'
    New-Item -ItemType Directory -Path $secretsDirectory -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $secretsDirectory 'dev.sops.env'), "API_KEY=ENC[AES256_GCM,data:AA==,iv:AA==,tag:AA==,type:str]`nsops_mac=ENC[AES256_GCM,data:AA==,iv:AA==,tag:AA==,type:str]`nsops_version=3.13.3`n", $utf8)
    [IO.File]::WriteAllText($recipePath, '{"schemaVersion":"shipglows.node-recipe.v1","sops":{"file":"secrets/dev.sops.env"},"inject":"all","publicEnvironment":[],"server":{"script":"start","readiness":"/health"}}', $utf8)
    $sopsLaunch = & $module {
        param($Project)
        function Get-SgCommandPath([string[]]$Names) {
            if ($Names -contains 'sops.exe') { return 'C:\tools\sops.exe' }
            if ($Names -contains 'doppler.exe') { throw 'A sops recipe looked up Doppler.' }
            return 'C:\tools\corepack.cmd'
        }
        function Resolve-SgPowerShellExecutable { return 'C:\pwsh\pwsh.exe' }
        (Get-SgLaunchSpec $Project 'node-server' 3042).Arguments -join ' '
    } $worker
    Assert-Sg ($sopsLaunch -match ' -PreserveKeys PORT -CommandBase64 ') "A sops server recipe let the secrets file override PORT: $sopsLaunch"
    Assert-Sg ($sopsLaunch -match ' & rem ShipGlows:node-server:3042:') "The sops wrapper moved the managed signature: $sopsLaunch"
    $secretRun = Get-Content -LiteralPath (Join-Path $root 'cli\windows\ShipGlows.SecretRun.ps1') -Raw
    Assert-Sg ($secretRun -match '\[string\]\$PreserveKeys' -and $secretRun -match '\$preserved -contains \$name') 'ShipGlows.SecretRun.ps1 no longer honours -PreserveKeys.'
    Remove-Item -LiteralPath $secretsDirectory -Recurse -Force
    Remove-Item -LiteralPath (Join-Path $fixture '.git') -Recurse -Force

    # Other Node launches keep their exact command line (no --preserve-env added).
    [IO.File]::WriteAllText((Join-Path $vite '.shipglows.node.json'), '{"schemaVersion":"shipglows.node-recipe.v1","doppler":{"project":"site","config":"dev"},"inject":"all","publicEnvironment":[]}', $utf8)
    $viteLaunch = & $module {
        param($Project)
        function Get-SgCommandPath([string[]]$Names) { if ($Names -contains 'doppler.exe') { return 'C:\tools\doppler.exe' }; return 'C:\tools\npm.cmd' }
        (Get-SgLaunchSpec $Project 'vite' 3043).Arguments -join ' '
    } $vite
    Assert-Sg ($viteLaunch -match [regex]::Escape('run --project site --config dev --no-fallback --no-check-version --silent -- ')) "A Vite recipe launch changed: $viteLaunch"
    Remove-Item -LiteralPath (Join-Path $vite '.shipglows.node.json') -Force

    # Dependencies: the project's lockfile manager, frozen, like every Node surface.
    [IO.File]::WriteAllText($recipePath, $serverRecipe, $utf8)
    $plan = & $module {
        param($Project)
        function Get-SgCommandPath([string[]]$Names) { return 'C:\tools\corepack.cmd' }
        New-SgDependencyPlan $Project 'node-server'
    } $worker
    Assert-Sg ((@($plan.Arguments) -join ' ') -ceq 'pnpm@8.11.0 install --frozen-lockfile') "Node server dependency plan drifted: $(@($plan.Arguments) -join ' ')"
    $inputs = @(& $module { param($Project) Get-SgDependencyInputs $Project 'node-server' } $worker | ForEach-Object { $_.Label })
    Assert-Sg (($inputs -contains 'package.json') -and ($inputs -contains 'pnpm-lock.yaml')) "Node server dependency inputs missed its manifests: $($inputs -join ',')"
    Assert-Sg (-not (& $module { param($Project) Test-SgDependencyArtifacts $Project 'node-server' } $worker)) 'A Node server without node_modules looked installed.'
    New-Item -ItemType Directory -Path (Join-Path $worker 'node_modules') -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $worker 'node_modules\.modules.yaml'), "layoutVersion: 5`n", $utf8)
    Assert-Sg (& $module { param($Project) Test-SgDependencyArtifacts $Project 'node-server' } $worker) 'An installed pnpm Node server was not recognised.'

    # Readiness: a declared path must answer 2xx; an open socket alone is not enough.
    $listener = [Net.HttpListener]::new()
    $port = 0
    foreach ($candidate in 3190..3199) {
        try { $listener = [Net.HttpListener]::new(); $listener.Prefixes.Add("http://127.0.0.1:$candidate/"); $listener.Start(); $port = $candidate; break } catch { $port = 0 }
    }
    Assert-Sg ($port -gt 0) 'No loopback port was free for the readiness probe.'
    $server = [PowerShell]::Create()
    [void]$server.AddScript({
        param($Listener)
        while ($Listener.IsListening) {
            try { $context = $Listener.GetContext() } catch { break }
            $context.Response.StatusCode = if ($context.Request.Url.AbsolutePath -eq '/health') { 200 } else { 503 }
            $context.Response.Close()
        }
    }).AddArgument($listener)
    $handle = $server.BeginInvoke()
    try {
        Assert-Sg (& $module { param($Port) Test-SgHttpPathReady $Port '/health' } $port) 'A 2xx readiness path was not recognised.'
        Assert-Sg (-not (& $module { param($Port) Test-SgHttpPathReady $Port '/starting' } $port)) 'A non-2xx readiness path counted as ready.'
        $timedOut = & $module { param($Port) Wait-SgProjectReady 'node-server' $Port '' 1 $null '' $null '' '/starting' } $port
        Assert-Sg (-not $timedOut.Ready -and $timedOut.Error -match 'GET http://127\.0\.0\.1:\d+/starting never answered 2xx') "Readiness accepted an open socket without the declared path: $($timedOut.Error)"
        $ready = & $module { param($Port) Wait-SgProjectReady 'node-server' $Port '' 5 $null '' $null '' '/health' } $port
        Assert-Sg $ready.Ready 'Readiness did not accept the declared 2xx path.'
    } finally {
        $listener.Stop(); $listener.Close()
        try { [void]$server.EndInvoke($handle) } catch { }
        $server.Dispose()
    }

    # Experience and ENVIRONMENT.md describe the server, its script and its readiness check.
    $experience = Get-SgProjectExperience 'node-server' 3042
    Assert-Sg ($experience.Label -ceq 'Node server' -and $experience.PortLabel -ceq 'URL :3042') "Node server experience drifted: $($experience.Label) / $($experience.PortLabel)"
    [void](& $module { param($Project) Write-SgProjectEnvironment $Project 3042 'node-server' } $worker)
    $environment = [IO.File]::ReadAllText((Join-Path $worker 'ENVIRONMENT.md'))
    foreach ($line in @('- Project kind: `node-server`','- Assigned port: `3042`','- Canonical local URL: `http://127.0.0.1:3042`','- Server script: `start` (package.json), with `PORT` set to the assigned port','- Readiness check: `GET /health` must answer 2xx')) {
        Assert-Sg ($environment.Contains($line)) "ENVIRONMENT.md misses '$line'."
    }
    $parsed = & $module { param($Project) Get-SgProjectEnvironment $Project } $worker
    Assert-Sg ($parsed.Port -eq 3042 -and $parsed.Kind -ceq 'node-server' -and $parsed.Url -ceq 'http://127.0.0.1:3042') 'The Node server ENVIRONMENT.md block no longer parses.'

    Write-Host 'Windows Node server surface: OK'
} finally {
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
