$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Assert-Sg([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$modulePath = Join-Path $root 'cli\windows\ShipGlows.DevServer.psm1'
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-github-clone-filter-{0}" -f [guid]::NewGuid().ToString('N'))
$workspace = Join-Path $fixture 'workspace'
$runtime = Join-Path $fixture 'runtime'
$git = (Get-Command git.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source

function New-SgFixtureRepository([string]$Name, [string]$Origin, [switch]$RunnableSurface) {
    $path = Join-Path $workspace $Name
    New-Item -ItemType Directory -Path $path -Force | Out-Null
    & $git -C $path init --quiet
    if ($LASTEXITCODE -ne 0) { throw "Unable to initialize Git fixture: $path" }
    & $git -C $path remote add origin $Origin
    if ($LASTEXITCODE -ne 0) { throw "Unable to set Git fixture origin: $path" }
    if ($RunnableSurface) {
        $surface = Join-Path $path 'site'
        New-Item -ItemType Directory -Path $surface -Force | Out-Null
        Set-Content -LiteralPath (Join-Path $surface 'package.json') -Value '{"scripts":{"dev":"vite"},"devDependencies":{"vite":"latest"}}' -Encoding UTF8
    }
    return $path
}

try {
    New-Item -ItemType Directory -Path $workspace,$runtime -Force | Out-Null
    [void](New-SgFixtureRepository 'https-project' 'https://github.com/Example/Already-Here.git' -RunnableSurface)
    [void](New-SgFixtureRepository 'ssh-project' 'git@github.com:example/ssh-project.git')
    [void](New-SgFixtureRepository 'ssh-uri-project' 'ssh://git@github.com/Example/ssh-uri-project.git')
    [void](New-SgFixtureRepository 'other-host' 'https://gitlab.com/example/not-github.git')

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

    Assert-Sg ((ConvertTo-SgGitHubRepositoryIdentity 'HTTPS://github.com/Example/Already-Here.git') -eq 'example/already-here') 'HTTPS GitHub identity was not normalized.'
    Assert-Sg ((ConvertTo-SgGitHubRepositoryIdentity 'git@github.com:Example/Already-Here.git') -eq 'example/already-here') 'SCP-style SSH GitHub identity was not normalized.'
    Assert-Sg ((ConvertTo-SgGitHubRepositoryIdentity 'ssh://git@github.com/Example/Already-Here.git') -eq 'example/already-here') 'SSH URI GitHub identity was not normalized.'
    Assert-Sg ((ConvertTo-SgGitHubRepositoryIdentity 'Example/Already-Here') -eq 'example/already-here') 'GitHub owner/name identity was not normalized.'
    Assert-Sg (-not (ConvertTo-SgGitHubRepositoryIdentity 'https://gitlab.com/example/already-here.git')) 'A non-GitHub remote was accepted.'

    $installed = @(Get-SgInstalledGitHubRepositoryIdentities $config $git)
    Assert-Sg ($installed.Count -eq 3) 'Installed GitHub repositories were not deduplicated across runnable and non-runnable clones.'
    foreach ($expected in @('example/already-here','example/ssh-project','example/ssh-uri-project')) {
        Assert-Sg ($installed -contains $expected) "Installed GitHub repository was missed: $expected"
    }

    $available = @(
        [pscustomobject]@{ nameWithOwner = 'EXAMPLE/ALREADY-HERE'; url = 'https://github.com/Example/Already-Here' },
        [pscustomobject]@{ nameWithOwner = 'example/ssh-project'; url = 'https://github.com/example/ssh-project' },
        [pscustomobject]@{ nameWithOwner = 'example/new-project'; url = 'https://github.com/example/new-project' },
        [pscustomobject]@{ nameWithOwner = 'example/new-project'; url = 'https://github.com/example/new-project' }
    )
    $filtered = @(Select-SgGitHubCloneCandidates $available $installed)
    Assert-Sg ($filtered.Count -eq 1 -and $filtered[0].nameWithOwner -eq 'example/new-project') 'Clone picker did not remove installed repositories and duplicate API rows.'
    Assert-Sg (@(Select-SgGitHubCloneCandidates @() $installed).Count -eq 0) 'Empty GitHub repository input was not stable.'

    $unmanagedClone = New-SgFixtureRepository 'unmanaged-clone' 'https://github.com/example/unmanaged-clone.git'
    $registrationWarning = ''
    try {
        Register-SgProject $config $unmanagedClone | Out-Null
    } catch {
        $registrationWarning = "Clone completed but was not registered: $($_.Exception.Message)"
    }
    Assert-Sg ($registrationWarning -like 'Clone completed but was not registered: No supported Windows launch target was detected at or below:*') 'An unmanaged clone did not report the expected skipped-registration warning.'
    Assert-Sg (Test-Path -LiteralPath $unmanagedClone -PathType Container) 'An unmanaged clone was removed after registration was skipped.'
    Assert-Sg (-not (Test-Path -LiteralPath (Join-Path $unmanagedClone 'ENVIRONMENT.md'))) 'An unmanaged clone received an ENVIRONMENT.md file.'
    Assert-Sg (@((Read-SgRegistry $config).projects | Where-Object { $_.rootPath -eq $unmanagedClone -or $_.path -eq $unmanagedClone }).Count -eq 0) 'An unmanaged clone was written to the DevServer registry.'
    Assert-Sg (@(Get-SgProjectCatalog $config -ForceRefresh -SkipProcessReconciliation | Where-Object { $_.rootPath -eq $unmanagedClone -or $_.path -eq $unmanagedClone }).Count -eq 0) 'An unmanaged clone appeared in the runnable project catalogue.'

    [void](New-SgFixtureRepository 'new-project' 'https://github.com/example/new-project.git')
    $installedAfterClone = @(Get-SgInstalledGitHubRepositoryIdentities $config $git)
    Assert-Sg (@(Select-SgGitHubCloneCandidates $available $installedAfterClone).Count -eq 0) 'A newly cloned repository remained available without a new process.'

    # BUG-2026-08-26-001. Exercise the real wrapper in a child process,
    # with a failing registration and no access to the installed registry.
    $cliPath = Join-Path $root 'cli\windows\ShipGlows.DevServerCli.ps1'
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($cliPath, [ref]$null, [ref]$null)
    $wrapper = $ast.Find({ param($n)
        $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Register-SgClonedProject'
    }, $true)
    Assert-Sg ($null -ne $wrapper) 'Missing clone registration wrapper.'
    $child = Join-Path $fixture 'registration-failure.ps1'
    @(
        'param($Destination)'
        '$ErrorActionPreference = "Stop"'
        'function Invoke-SgRegisterProject { throw "synthetic registration failure" }'
        $wrapper.Extent.Text
        'try { Register-SgClonedProject $Destination } catch { Write-Output $_.Exception.Message; exit 1 }'
        'exit 0'
    ) | Set-Content -LiteralPath $child -Encoding UTF8
    $failure = & (Get-Process -Id $PID).Path -NoProfile -File $child $unmanagedClone
    Assert-Sg ($LASTEXITCODE -eq 1) 'Registration failure was reported as success.'
    Assert-Sg ($failure -contains "Clone completed but project preparation failed for '$unmanagedClone': synthetic registration failure") 'Lost destination or failure reason.'
    Assert-Sg (Test-Path -LiteralPath (Join-Path $unmanagedClone '.git')) 'Registration failure removed the clone.'

    Write-Host 'Windows GitHub clone filter: OK'
} finally {
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction SilentlyContinue
}
