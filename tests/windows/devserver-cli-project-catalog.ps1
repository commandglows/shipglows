$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# The Windows CLI publishes the same versioned project catalogue as the Linux
# CLI (`refresh_cli_project_catalog`): shipglows.cli-project-catalog.v1. Local
# consumers (the ShipGlows app runner) read it instead of scanning the workspace.

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function New-Repository([string]$Path, [switch]$GitFile) {
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
    if ($GitFile) { Set-Content -LiteralPath (Join-Path $Path '.git') -Value 'gitdir: elsewhere' -Encoding ASCII }
    else { New-Item -ItemType Directory -Path (Join-Path $Path '.git') -Force | Out-Null }
}

function Get-ExpectedId([string]$FolderName) {
    $bytes = [Text.Encoding]::UTF8.GetBytes("shipglows-local-dev:$($FolderName.ToLowerInvariant())")
    $hash = [Security.Cryptography.SHA256]::HashData($bytes)
    return 'prj_' + ([Convert]::ToHexString($hash).ToLowerInvariant().Substring(0, 32))
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$modulePath = Join-Path $root 'cli\windows\ShipGlows.DevServer.psm1'
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-cli-project-catalog-{0}" -f [guid]::NewGuid().ToString('N'))
$workspace = Join-Path $fixture 'workspace'
$runtime = Join-Path $fixture 'runtime'
$previousOverride = $env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE

try {
    $env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE = $null
    New-Item -ItemType Directory -Path $workspace,$runtime -Force | Out-Null
    New-Repository (Join-Path $workspace 'Alpha_App')
    New-Repository (Join-Path $workspace 'beta') -GitFile
    New-Repository (Join-Path $workspace 'app')
    New-Repository (Join-Path $workspace 'a')
    New-Repository (Join-Path $workspace 'a_b')
    New-Repository (Join-Path $workspace 'a-b')
    New-Repository (Join-Path $workspace ('long-' + ('x' * 70)))
    New-Repository (Join-Path $workspace '.hidden')
    New-Repository (Join-Path $workspace 'node_modules')
    New-Repository (Join-Path $workspace 'beta\nested')
    New-Item -ItemType Directory -Path (Join-Path $workspace 'not-a-repository') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $workspace 'README.md') -Value 'file' -Encoding ASCII

    Import-Module $modulePath -Force -DisableNameChecking
    $config = [pscustomobject]@{
        Workspace = [IO.Path]::GetFullPath($workspace)
        RuntimeDirectory = [IO.Path]::GetFullPath($runtime)
        RegistryPath = Join-Path $runtime 'registry.json'
        LockPath = Join-Path $runtime 'registry.lock'
        ProjectIndexPath = Join-Path $runtime 'project-index.json'
        LogDirectory = Join-Path $runtime 'logs'
        PortStart = 32000
        PortEnd = 32020
    }

    $path = Write-SgCliProjectCatalog $config
    Assert-Sg ($path -eq (Join-Path $config.RuntimeDirectory 'cli-project-catalog.v1.json')) "Unexpected default catalogue path: $path"
    $raw = [IO.File]::ReadAllText($path)
    Assert-Sg (-not $raw.StartsWith([char]0xFEFF)) 'The catalogue starts with a byte-order mark.'
    $catalog = $raw | ConvertFrom-Json -DateKind String

    Assert-Sg ((@($catalog.PSObject.Properties.Name) -join ',') -ceq 'schemaVersion,generatedAt,projects') 'Top-level keys differ from the Linux catalogue.'
    Assert-Sg ($catalog.schemaVersion -ceq 'shipglows.cli-project-catalog.v1') 'Wrong catalogue schema version.'
    Assert-Sg ([string]$catalog.generatedAt -cmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$') "generatedAt is not an ISO-8601 UTC instant: $($catalog.generatedAt)"
    $age = [DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse([string]$catalog.generatedAt, [Globalization.CultureInfo]::InvariantCulture)
    Assert-Sg ($age.TotalSeconds -ge -1 -and $age.TotalSeconds -lt 60) 'generatedAt is not the current time.'

    $projects = @($catalog.projects)
    $longName = 'long-' + ('x' * 70)
    $expectedNames = @('a','a-b','a_b','Alpha_App','app','beta',$longName)
    Assert-Sg ((@($projects.displayName | Sort-Object) -join '|') -ceq (@($expectedNames | Sort-Object) -join '|')) "Catalogue does not list exactly the top-level Git checkouts: $(@($projects.displayName) -join ', ')"
    Assert-Sg ((@($projects.id) -join '|') -ceq (@($projects.id | Sort-Object { $_ }) -join '|')) 'Projects are not sorted by id.'

    $slugPattern = '^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$'
    foreach ($project in $projects) {
        Assert-Sg ((@($project.PSObject.Properties.Name) -join ',') -ceq 'id,displayName,previewSlug,status,source,cwd,port,tmuxSession') "Entry keys differ from the Linux catalogue: $($project.displayName)"
        Assert-Sg ($project.id -ceq (Get-ExpectedId $project.displayName)) "Identifier is not the stable local identifier for $($project.displayName)."
        Assert-Sg ($project.id -cmatch '^prj_[a-f0-9]{32}$') 'Identifier shape is invalid.'
        Assert-Sg ($project.previewSlug -cmatch $slugPattern -and $project.previewSlug -notin @('app','api','runner','www')) "Invalid or reserved preview slug: $($project.previewSlug)"
        Assert-Sg ($project.status -ceq 'stopped' -and $project.source -ceq 'github') 'Status or source is outside the closed catalogue vocabulary.'
        Assert-Sg ($null -eq $project.port -and $null -eq $project.tmuxSession) 'A local checkout must not publish a port or a tmux session.'
        Assert-Sg ($project.cwd -ceq (Join-Path $config.Workspace $project.displayName)) "cwd is not the absolute checkout path: $($project.cwd)"
    }
    Assert-Sg (@($projects.previewSlug | Sort-Object -Unique).Count -eq $projects.Count) 'Preview slugs are not unique.'
    $slugByName = @{}; foreach ($project in $projects) { $slugByName[[string]$project.displayName] = [string]$project.previewSlug }
    Assert-Sg ($slugByName['Alpha_App'] -ceq 'alpha-app') 'Slug is not the lowercased dash-separated folder name.'
    Assert-Sg ($slugByName['beta'] -ceq 'beta') 'A .git file (linked worktree) checkout was not listed with its slug.'
    Assert-Sg ($slugByName['app'] -ceq 'app-local') 'A reserved slug was not suffixed with -local.'
    Assert-Sg ($slugByName['a'] -ceq 'prj-a') 'A one-character slug was not prefixed.'
    Assert-Sg ((@($slugByName['a-b'],$slugByName['a_b'] | Sort-Object) -join ',') -ceq 'a-b,a-b-2') 'Colliding slugs were not disambiguated with a numeric suffix.'
    Assert-Sg ($slugByName[$longName] -ceq ('long-' + ('x' * 50))) 'A long slug was not truncated to 55 characters.'

    # A failed refresh keeps the previous valid catalogue and leaves no temporary file.
    $before = [IO.File]::ReadAllText($path)
    $failed = $false
    try { Write-SgCliProjectCatalog $config -MaxProjects 3 | Out-Null } catch { $failed = $true }
    Assert-Sg $failed 'The project boundary was not enforced.'
    Assert-Sg ([IO.File]::ReadAllText($path) -ceq $before) 'A failed refresh replaced the previous catalogue.'
    Assert-Sg (@(Get-ChildItem -LiteralPath $runtime -Filter '*.tmp').Count -eq 0) 'A temporary catalogue file was left behind.'

    # The shared override names the same file as on Linux.
    $overridePath = Join-Path $fixture 'elsewhere\catalog.json'
    $env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE = $overridePath
    Assert-Sg ((Write-SgCliProjectCatalog $config) -eq $overridePath) 'SHIPGLOWS_CLI_PROJECT_CATALOG_FILE was not honoured.'
    Assert-Sg (@(([IO.File]::ReadAllText($overridePath) | ConvertFrom-Json).projects).Count -eq $projects.Count) 'The overridden catalogue is incomplete.'
    $env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE = $null

    # An empty workspace still publishes a valid catalogue with an empty array.
    $emptyConfig = $config | Select-Object *
    $emptyConfig.Workspace = Join-Path $fixture 'empty-workspace'
    $emptyConfig.RuntimeDirectory = Join-Path $fixture 'empty-runtime'
    New-Item -ItemType Directory -Path $emptyConfig.Workspace -Force | Out-Null
    $emptyRaw = [IO.File]::ReadAllText((Write-SgCliProjectCatalog $emptyConfig))
    Assert-Sg ($emptyRaw -match '"projects":\s*\[\s*\]') 'An empty catalogue did not serialize projects as an empty array.'

    # Like Linux, a checkout keeps the identifier and slug it was already published
    # with: a folder added later never takes the slug of an existing project.
    $loser = @('a-b','a_b' | Where-Object { $slugByName[$_] -ceq 'a-b-2' })[0]
    $winner = @('a-b','a_b' | Where-Object { $_ -cne $loser })[0]
    $stableConfig = $config | Select-Object *
    $stableConfig.Workspace = Join-Path $fixture 'stable-workspace'
    $stableConfig.RuntimeDirectory = Join-Path $fixture 'stable-runtime'
    New-Repository (Join-Path $stableConfig.Workspace $loser)
    New-Repository (Join-Path $stableConfig.Workspace 'kept')
    $stablePath = Write-SgCliProjectCatalog $stableConfig
    $first = [IO.File]::ReadAllText($stablePath) | ConvertFrom-Json
    Assert-Sg ((@($first.projects | Where-Object displayName -ceq $loser)[0]).previewSlug -ceq 'a-b') 'The only checkout did not get the plain slug.'
    $pinned = $first
    (@($pinned.projects | Where-Object displayName -ceq 'kept')[0]).id = 'prj_' + ('0123456789abcdef' * 2)
    [IO.File]::WriteAllText($stablePath, ($pinned | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
    New-Repository (Join-Path $stableConfig.Workspace $winner)
    $second = [IO.File]::ReadAllText((Write-SgCliProjectCatalog $stableConfig)) | ConvertFrom-Json
    $secondSlug = @{}; $secondId = @{}
    foreach ($project in @($second.projects)) { $secondSlug[[string]$project.displayName] = [string]$project.previewSlug; $secondId[[string]$project.displayName] = [string]$project.id }
    Assert-Sg ($secondSlug[$loser] -ceq 'a-b') 'An existing checkout lost its preview slug to a folder added later.'
    Assert-Sg ($secondSlug[$winner] -ceq 'a-b-2') 'The folder added later did not get the next free slug.'
    Assert-Sg ($secondId['kept'] -ceq ('prj_' + ('0123456789abcdef' * 2))) 'An existing checkout did not keep its published identifier.'
    Assert-Sg ($secondId[$winner] -ceq (Get-ExpectedId $winner)) 'A new checkout did not get the stable local identifier.'
    Assert-Sg ((@($second.projects.id) -join '|') -ceq (@($second.projects.id | Sort-Object { $_ }) -join '|')) 'Projects are not sorted by id after reuse.'

    # An unreadable previous catalogue is ignored rather than blocking the refresh.
    [IO.File]::WriteAllText($stablePath, '{ not json', [Text.UTF8Encoding]::new($false))
    $third = [IO.File]::ReadAllText((Write-SgCliProjectCatalog $stableConfig)) | ConvertFrom-Json
    Assert-Sg (@($third.projects).Count -eq 3) 'A corrupt previous catalogue blocked the refresh.'

    # The official command is wired in the CLI and documented in its help.
    $entrySource = [IO.File]::ReadAllText((Join-Path $root 'cli\windows\shipglows-devserver.ps1'))
    $cliBodyPath = Join-Path $root 'cli\windows\ShipGlows.DevServerCli.ps1'
    $cliSource = $entrySource + $(if (Test-Path -LiteralPath $cliBodyPath -PathType Leaf) { [IO.File]::ReadAllText($cliBodyPath) } else { '' })
    Assert-Sg ($cliSource -match "'project-catalog'\s*\{[^}]*Write-SgCliProjectCatalog \`$config") 'The s project-catalog command does not publish the catalogue.'
    Assert-Sg ($cliSource -match "namedActions = @\([^)]*'project-catalog'") 's project-catalog is not a named action.'
    Assert-Sg ($entrySource -match 's project-catalog') 's project-catalog is missing from s h.'

    Write-Host 'devserver-cli-project-catalog: ok'
} finally {
    $env:SHIPGLOWS_CLI_PROJECT_CATALOG_FILE = $previousOverride
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
