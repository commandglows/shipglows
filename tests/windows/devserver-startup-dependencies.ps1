$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$previousManagedPowerShell=$env:SHIPGLOWS_MANAGED_PWSH
$env:SHIPGLOWS_MANAGED_PWSH=(Get-Process -Id $PID).Path
$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../cli/windows/ShipGlows.DevServer.psm1'))
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('sg-startup-'+[guid]::NewGuid().ToString('N'))
$runtime=Join-Path $fixture 'runtime'
$root=Join-Path $fixture 'root'
$middle=Join-Path $fixture 'middle'
$leaf=Join-Path $fixture 'leaf'
$starts=[Collections.Generic.List[string]]::new()
$bodyError=$null; $cleanupError=$null

function Write-StartupManifest([string]$Path,[string[]]$Dependencies) {
    [ordered]@{schemaVersion='shipglows.startup.v1';dependencies=@($Dependencies)} |
        ConvertTo-Json -Depth 8 |
        Set-Content -LiteralPath (Join-Path $Path '.shipglows.startup.json') -Encoding utf8
}

function Assert-Throws([scriptblock]$Action,[string]$Pattern) {
    try { & $Action; throw 'Expected rejection was not raised.' } catch {
        if ($_.Exception.Message -notmatch $Pattern) { throw }
    }
}

try {
    New-Item -ItemType Directory -Path $runtime,(Join-Path $runtime 'logs'),$root,$middle,$leaf -Force | Out-Null
    Import-Module $modulePath -Force -DisableNameChecking
    $module=Get-Module ShipGlows.DevServer
    $config=[pscustomobject]@{
        Workspace=$fixture
        RuntimeDirectory=$runtime
        RegistryPath=(Join-Path $runtime 'registry.json')
        LockPath=(Join-Path $runtime 'registry.lock')
        LogDirectory=(Join-Path $runtime 'logs')
        PortStart=34000
        PortEnd=34999
    }
    foreach ($project in @($root,$middle,$leaf)) {
        Set-Content -LiteralPath (Join-Path $project 'package.json') -Value '{"devDependencies":{"vite":"latest"},"scripts":{"dev":"vite"}}' -Encoding utf8
        $backend=[ordered]@{schemaVersion='shipglows.backend.v1';provider='none';mode='none';reason='Isolated startup fixture without backend data.';command=$null;dependencies=@();readiness=$null}
        $backend | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $project '.shipglows.backend.json') -Encoding utf8
    }
    Write-StartupManifest $root @('middle')
    Write-StartupManifest $middle @('leaf')

    & $module {
        param($StartList)
        $script:SgStartupTestStartList=$StartList
        function script:Start-SgProjectSingle(
            [object]$Config,
            [string]$ProjectPath,
            [int]$RequestedPort=0,
            [switch]$FlutterVisible,
            [switch]$RetryingFlutterStartup,
            [ValidateSet('','windows','android','chrome','web-server')][string]$FlutterDevice='',
            [string]$FlutterDeviceId='',
            [ValidateSet('','debug','profile')][string]$FlutterMode='',
            [ValidateSet('','dev','prd')][string]$FlutterEnvironment='',
            [ValidateSet('','windows','android')][string]$TauriDevice='',
            [string]$TauriDeviceId='',
            [ValidateSet('','dev','prd')][string]$TauriEnvironment='',
            [switch]$Restart,
            [ValidateSet('','own','shared')][string]$Frontend='',
            [switch]$Replace
        ) {
            [void]$script:SgStartupTestStartList.Add($ProjectPath)
            return [pscustomobject]@{path=$ProjectPath;status='running'}
        }
    } $starts

    $plan=@(& $module { param($Config,$Path) Get-SgStartupDependencyPlan $Config $Path } $config $root)
    if (($plan -join '|') -cne (@($leaf,$middle) -join '|')) { throw "Unexpected dependency plan order: $($plan -join ', ')" }
    $result=Start-SgProject $config $root
    if (($starts.ToArray() -join '|') -cne (@($leaf,$middle,$root) -join '|')) { throw "Dependencies did not start before the requested surface: $($starts -join ', ')" }
    if ($result.path -ine $root -or $result.status -ne 'running') { throw 'Startup did not return the requested surface result.' }

    $starts.Clear()
    Write-StartupManifest $root @('../outside')
    Assert-Throws { Start-SgProject $config $root } 'parent-directory'
    if ($starts.Count -ne 0) { throw 'Invalid dependency path started a surface.' }

    Write-StartupManifest $root @('middle')
    Write-StartupManifest $middle @('root')
    Assert-Throws { Start-SgProject $config $root } 'cycle detected'
    if ($starts.Count -ne 0) { throw 'Dependency cycle started a surface.' }

    Write-StartupManifest $middle @('leaf')
    Write-StartupManifest $root @('middle','middle')
    Assert-Throws { Start-SgProject $config $root } 'declared more than once'
    if ($starts.Count -ne 0) { throw 'Duplicate dependency started a surface.' }
    Write-Host 'Startup dependency schema, transitive ordering and fail-closed validation: OK'
} catch { $bodyError=$_ } finally {
    $env:SHIPGLOWS_MANAGED_PWSH=$previousManagedPowerShell
    Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue
    if ([IO.Path]::GetFullPath($fixture).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $fixture -Leaf) -like 'sg-startup-*') {
        try { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction Stop } catch { $cleanupError=$_ }
    }
}
if ($bodyError) { throw $bodyError }
if ($cleanupError) { throw $cleanupError }
