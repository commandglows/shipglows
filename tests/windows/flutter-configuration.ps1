# Application/configuration core unit tests; devserver-backend.ps1 covers the public launch gate.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$bootstrap = Get-Content -Raw (Join-Path $root 'install-shipglows.ps1')
if ($bootstrap -notmatch 'ShipGlows\.RuntimeFiles\.json') { throw 'Windows bootstrap must derive runtime files from ShipGlows.RuntimeFiles.json.' }
$runtimeFiles = Get-Content -Raw (Join-Path $root 'cli\windows\ShipGlows.RuntimeFiles.json') | ConvertFrom-Json
if (@($runtimeFiles.windows) -notcontains 'ShipGlows.FlutterConfiguration.ps1' -or @($runtimeFiles.bin) -notcontains 'ShipGlows.FlutterConfiguration.ps1') { throw 'Configured Flutter helper must be declared in ShipGlows.RuntimeFiles.json windows and bin lists.' }
$guard = Get-Content -Raw (Join-Path $root 'skills/references/agent-runtime-awareness.md')
foreach ($required in @('APP-AUTH-LAUNCH-GUARD','authentication is not yet implemented','exposes no protected data','state that exception explicitly','Missing, broken or misconfigured existing auth blocks','A login screen proves only','end-to-end validation','exact remaining proof and user-only step')) {
    if (-not $guard.Contains($required)) { throw "Shared launch auth guard missing: $required" }
}
Import-Module (Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServer.psm1') -Force -DisableNameChecking
$fixture = Join-Path ([IO.Path]::GetTempPath()) ('sg-flutter-config-' + [guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $fixture)
try {
    & (Get-Module ShipGlows.DevServer) {
        param($Fixture)
        function Assert-Config([bool]$Value,[string]$Message) { if (-not $Value) { throw $Message } }
        function Expect-Blocked([scriptblock]$Action) { $blocked=$false; try { & $Action | Out-Null } catch { $blocked=$true }; Assert-Config $blocked 'Invalid configuration was accepted.' }
        function Get-SgCommandPath { param($Names) "C:\fixture\$($Names[0])" }
        $settings=[pscustomobject]@{FlutterDevice='windows';FlutterDeviceId='windows';DartDefineFile=$null}
        [IO.File]::WriteAllText((Join-Path $Fixture 'pubspec.yaml'),"name: public_fixture`ndependencies:`n  flutter: any")
        $publicOnly=Get-SgFlutterConfiguration $Fixture $settings 3010
        Assert-Config (-not $publicOnly.HasRecipe) 'A public fixture without auth must not require a fabricated provider recipe.'
        [IO.File]::WriteAllText((Join-Path $Fixture 'pubspec.yaml'),"name: fixture`ndependencies:`n  auth0_flutter: any")
        Expect-Blocked { Get-SgFlutterConfiguration $Fixture $settings 3010 }
        [IO.File]::WriteAllText((Join-Path $Fixture 'config.py'),'# fixture resolver, never executed')
        $recipe=[ordered]@{schemaVersion='shipglows.flutter-recipe.v1';configurationScript='config.py';doppler=@{project='fixture';config='dev'};publicDefines=@('AUTH0_DOMAIN','AUTH0_CLIENT_ID','AUTH0_AUDIENCE','AUTH_BYPASS','BUILD_TIMESTAMP','BUILD_AT_UTC','BUILD_AT_PARIS','BUILD_BRANCH','BUILD_COMMIT_SHA','BUILD_SOURCE_STATE');publicEnvironment=@('AUTH0_DOMAIN');requiredDefines=@('AUTH0_DOMAIN','AUTH0_CLIENT_ID','AUTH0_AUDIENCE');forbiddenTrueDefines=@('AUTH_BYPASS')}
        $recipePath=Join-Path $Fixture '.shipglows.flutter.json'
        function Save-Recipe { $recipe | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $recipePath }
        Save-Recipe
        $script:response=[ordered]@{schemaVersion='shipglows.flutter-configuration.v1';dartDefines=[ordered]@{AUTH0_DOMAIN='fixture.invalid';AUTH0_CLIENT_ID='fixture-client';AUTH0_AUDIENCE='fixture-api';AUTH_BYPASS='false';BUILD_TIMESTAMP='2026-09-30T12:00:00Z';BUILD_AT_UTC='2026-09-30T12:00:00Z';BUILD_AT_PARIS='2026-09-30 14:00';BUILD_BRANCH='codex/fixture';BUILD_COMMIT_SHA='fixture-sha';BUILD_SOURCE_STATE='clean'};environment=@{AUTH0_DOMAIN='fixture.invalid'}}
        $script:argsSeen=@()
        $script:fileSeen=$null
        $runner={param($File,$Arguments) $script:fileSeen=$File; $script:argsSeen=$Arguments; Assert-Config ($env:AUTH_BYPASS -ceq 'false') 'Bypass policy was not applied in child environment.'; [pscustomobject]@{ExitCode=0;Output=($script:response|ConvertTo-Json -Depth 5 -Compress)}}
        $prior=[Environment]::GetEnvironmentVariable('AUTH_BYPASS','Process')
        [Environment]::SetEnvironmentVariable('AUTH_BYPASS','original','Process')
        try {
            $first=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($first.HasRecipe -and $first.Defines['AUTH0_CLIENT_ID'] -ceq 'fixture-client') 'Public Dart configuration lost.'
            Assert-Config ($first.Environment['AUTH0_DOMAIN'] -ceq 'fixture.invalid') 'Android environment projection lost.'
            Assert-Config ($env:AUTH_BYPASS -ceq 'original') 'Parent environment was not restored.'
            Assert-Config ('--no-fallback' -in $script:argsSeen -and '--preserve-env=AUTH_BYPASS' -in $script:argsSeen) 'Doppler scope/fallback policy missing.'
            Assert-Config ($script:argsSeen[0] -ceq 'run' -and $script:argsSeen[1] -ceq '--project' -and $script:argsSeen[2] -ceq 'fixture' -and $script:argsSeen[3] -ceq '--config' -and $script:argsSeen[4] -ceq 'dev') 'Declared Doppler scope was not used.'
            $separator=[array]::IndexOf([string[]]$script:argsSeen,'--')
            Assert-Config ($script:fileSeen -ceq 'C:\fixture\doppler.exe' -and $separator -ge 0 -and $script:argsSeen[$separator+1] -ceq 'C:\fixture\python.exe' -and $script:argsSeen[$separator+2] -like '*config.py') 'Doppler must run Python on the declared resolver.'
            $script:response.dartDefines.BUILD_TIMESTAMP='2026-09-30T12:01:00Z'
            $script:response.dartDefines.BUILD_AT_UTC='2026-09-30T12:01:00Z'
            $script:response.dartDefines.BUILD_AT_PARIS='2026-09-30 14:01'
            $second=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($first.Fingerprint -ceq $second.Fingerprint) 'Identical configuration fingerprint is unstable.'
            Assert-Config ($first.Defines['BUILD_TIMESTAMP'] -cne $second.Defines['BUILD_TIMESTAMP']) 'Fresh build timestamp was discarded from Flutter launch defines.'
            Assert-Config ($first.Defines['BUILD_TIMESTAMP'] -is [string] -and $first.Defines['BUILD_AT_UTC'] -is [string]) 'ISO build timestamps were not preserved as strings.'
            $entry=[pscustomobject]@{flutterConfigurationFingerprint=$first.Fingerprint}
            Assert-Config (Test-SgFlutterSessionConfiguration $entry $second) 'Identical session should be reused.'
            $script:response.dartDefines.BUILD_BRANCH='codex/other-branch'
            $branchChanged=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($branchChanged.Fingerprint -cne $first.Fingerprint) 'Branch change reused a session with stale build identity.'
            $script:response.dartDefines.BUILD_BRANCH='codex/fixture'
            $script:response.dartDefines.BUILD_COMMIT_SHA='other-fixture-sha'
            $commitChanged=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($commitChanged.Fingerprint -cne $first.Fingerprint) 'Commit change reused a session with stale build identity.'
            $script:response.dartDefines.BUILD_COMMIT_SHA='fixture-sha'
            $script:response.dartDefines.AUTH0_CLIENT_ID='rotated-client'
            $rotated=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config (-not(Test-SgFlutterSessionConfiguration $entry $rotated)) 'Rotated configuration reused an old session.'
            $script:response.dartDefines.AUTH0_CLIENT_ID='fixture-client'
            foreach($target in @('chrome','web-server','android')) {
                $settings.FlutterDevice=$target
                $changed=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
                Assert-Config ($changed.Fingerprint -cne $first.Fingerprint) 'Target change did not invalidate session.'
                if($target -in @('chrome','web-server')) { Assert-Config ('http://127.0.0.1:3010' -in $script:argsSeen) 'Assigned web origin was lost.' }
            }
            $settings.FlutterDevice='windows'
            $settings | Add-Member -NotePropertyName FlutterMode -NotePropertyValue 'profile' -Force
            $profiled=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($profiled.Fingerprint -cne $first.Fingerprint) 'Profile mode did not invalidate the debug session.'
            $settings.FlutterMode='debug'
            Assert-Config ((Get-SgFlutterConfiguration $Fixture $settings 3010 $runner).Fingerprint -ceq $first.Fingerprint) 'Explicit debug mode must match the default fingerprint.'
            $settings.FlutterMode='release'
            Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 $runner}
            $settings.FlutterMode='debug'
            $settings.FlutterDevice='android'; $settings.FlutterDeviceId='emulator-5554'
            $deviceA=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            $settings.FlutterDeviceId='emulator-5556'
            $deviceB=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($deviceA.Fingerprint -cne $deviceB.Fingerprint) 'Resolved Android device change did not invalidate session.'
            $settings.FlutterDevice='windows'; $settings.FlutterDeviceId='windows'
            foreach($missing in $recipe.requiredDefines) {
                $old=$script:response.dartDefines[$missing]; $script:response.dartDefines[$missing]=''
                Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 $runner}
                $script:response.dartDefines[$missing]=$old
            }
            $script:response.dartDefines.AUTH_BYPASS='true'
            Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 $runner}
            $script:response.dartDefines.AUTH_BYPASS='false'
            $script:response.environment['SERVICE_SECRET']='fixture-never-persist'
            Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 $runner}
            $script:response.environment.Remove('SERVICE_SECRET')
            Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 {param($f,$a) [pscustomobject]@{ExitCode=1;Output='private failure detail'}}}
            Assert-Config ($env:AUTH_BYPASS -ceq 'original') 'Parent environment was not restored on failure.'
            Expect-Blocked {Get-SgFlutterConfiguration $Fixture $settings 3010 {param($f,$a) [pscustomobject]@{ExitCode=0;Output='{broken'}}}
            $recipe.doppler.config='production'; Save-Recipe
            Expect-Blocked {Read-SgFlutterRecipe $Fixture}
            foreach ($badKey in @('ENCRYPTION_KEY','SERVICE_ROLE_KEY','OPENAI_API_KEY','MASTER_KEY')) {
                $badRecipe=[ordered]@{schemaVersion='shipglows.flutter-recipe.v1';configurationScript='config.py';doppler='NONE';publicDefines=@($badKey);publicEnvironment=@();requiredDefines=@();forbiddenTrueDefines=@()}
                $badRecipe | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $recipePath
                Expect-Blocked {Read-SgFlutterRecipe $Fixture}
            }
            $goodPublicRecipe=[ordered]@{schemaVersion='shipglows.flutter-recipe.v1';configurationScript='config.py';doppler='NONE';publicDefines=@('CLERK_PUBLISHABLE_KEY','FREESOUND_API_KEY');publicEnvironment=@();requiredDefines=@();forbiddenTrueDefines=@()}
            $goodPublicRecipe | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $recipePath
            Assert-Config ((Read-SgFlutterRecipe $Fixture).publicDefines.Count -eq 2) 'Legitimate public Flutter defines (CLERK_PUBLISHABLE_KEY, FREESOUND_API_KEY) were rejected.'
            Remove-Item -LiteralPath $recipePath -Force
            [IO.File]::WriteAllText((Join-Path $Fixture 'pubspec.yaml'),"name: public_fixture`ndependencies:`n  flutter: any")
            $legacyDefinePath=Join-Path $Fixture 'legacy-defines.json'
            $legacySettings=[pscustomobject]@{FlutterDevice='windows';FlutterDeviceId='windows';DartDefineFile=$legacyDefinePath}
            foreach ($badKey in @('ENCRYPTION_KEY','SERVICE_ROLE_KEY','OPENAI_API_KEY','MASTER_KEY')) {
                [IO.File]::WriteAllText($legacyDefinePath, (@{$badKey='secret-val'} | ConvertTo-Json -Compress))
                Expect-Blocked {Get-SgFlutterConfiguration $Fixture $legacySettings 3010}
            }
            [IO.File]::WriteAllText($legacyDefinePath, (@{CLERK_PUBLISHABLE_KEY='pk_test_123';FREESOUND_API_KEY='fs_pub_123'} | ConvertTo-Json -Compress))
            $legacyOk=Get-SgFlutterConfiguration $Fixture $legacySettings 3010
            Assert-Config ($legacyOk.Defines['CLERK_PUBLISHABLE_KEY'] -ceq 'pk_test_123' -and $legacyOk.Defines['FREESOUND_API_KEY'] -ceq 'fs_pub_123') 'Legitimate legacy public defines were rejected.'
            Remove-Item -LiteralPath $legacyDefinePath -Force
            [IO.File]::WriteAllText((Join-Path $Fixture 'pubspec.yaml'),"name: fixture`ndependencies:`n  auth0_flutter: any")
            $recipe.doppler='NONE'; Save-Recipe
            $noneRecipe=Read-SgFlutterRecipe $Fixture
            Assert-Config ($noneRecipe.doppler -ceq 'NONE') 'Explicit Doppler NONE declaration was not accepted.'
            $script:argsSeen=@()
            $withoutDoppler=Get-SgFlutterConfiguration $Fixture $settings 3010 $runner
            Assert-Config ($withoutDoppler.HasRecipe -and $withoutDoppler.Fingerprint -cne $first.Fingerprint) 'Doppler NONE did not produce a distinct configured launch.'
            Assert-Config ('run' -notin $script:argsSeen -and '--project' -notin $script:argsSeen -and '--config' -notin $script:argsSeen -and '--no-fallback' -notin $script:argsSeen) 'Doppler NONE unexpectedly invoked Doppler or inherited its scope.'
            Assert-Config ($script:fileSeen -ceq 'C:\fixture\python.exe' -and $script:argsSeen[0] -like '*config.py' -and 'C:\fixture\python.exe' -notin $script:argsSeen) 'Doppler NONE must run the resolver directly under Python, not Python as its own script.'
            # Real transport: a NONE recipe must execute its resolver end to end.
            $realPython=(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
            if ($realPython) {
                [IO.File]::WriteAllText((Join-Path $Fixture 'config.py'),"import json`nprint(json.dumps({'schemaVersion':'shipglows.flutter-configuration.v1','dartDefines':{'AUTH0_DOMAIN':'fixture.invalid','AUTH0_CLIENT_ID':'fixture-client','AUTH0_AUDIENCE':'fixture-api','AUTH_BYPASS':'false'},'environment':{'AUTH0_DOMAIN':'fixture.invalid'}}))")
                function Get-SgCommandPath { param($Names) if ($Names[0] -eq 'python.exe') { $realPython } else { "C:\fixture\$($Names[0])" } }
                $executed=Get-SgFlutterConfiguration $Fixture $settings 3010
                Assert-Config ($executed.Defines['AUTH0_CLIENT_ID'] -ceq 'fixture-client') 'Doppler NONE resolver did not run under the real Python transport.'
                function Get-SgCommandPath { param($Names) "C:\fixture\$($Names[0])" }
                [IO.File]::WriteAllText((Join-Path $Fixture 'config.py'),'# fixture resolver, never executed')
            }
            $recipe.doppler=@{project='fixture';config='dev'}
            $recipe.doppler.config='dev'; $recipe.configurationScript='../outside.py'; Save-Recipe
            Expect-Blocked {Read-SgFlutterRecipe $Fixture}
            $recipe.configurationScript='config.py'; Save-Recipe
            [IO.File]::WriteAllText((Join-Path $Fixture '.shipglows.env'),"SHIPGLOWS_FLUTTER_DEVICE=windows`nSHIPGLOWS_DART_DEFINE_FILE=.dart_tool/missing.json")
            $fresh=Get-SgRuntimeSettings $Fixture
            Assert-Config ($null -eq $fresh.DartDefineFile) 'A declared recipe still depends on an ignored checkout file.'

            # Exercise the actual Start entrypoint: a failed desired configuration
            # cannot stop an existing session or falsely return it as configured.
            function ConvertTo-SgCanonicalPath {param($p) $p}
            function Reconcile-SgRegistry {param($c) [pscustomobject]@{projects=@([pscustomobject]@{path=$Fixture;name='fixture';kind='flutter-web';port=3010;flutterDevice='windows';status='running';flutterConfigurationFingerprint=$first.Fingerprint})}}
            function Test-SgProjectCatalogEntry {$true}
            function Test-SgProcessIdentity {$true}
            function Get-SgProjectEnvironment {[pscustomobject]@{Port=3010}}
            function Get-SgFlutterConfiguration {throw 'fixture config unavailable'}
            $script:stopCalled=$false
            function Stop-SgProject {$script:stopCalled=$true}
            Expect-Blocked {Start-SgProjectCore ([pscustomobject]@{}) $Fixture}
            Assert-Config (-not $script:stopCalled) 'Preflight failure stopped a working session.'
            function Get-SgFlutterConfiguration {$first}
            $reused=Start-SgProjectCore ([pscustomobject]@{}) $Fixture
            Assert-Config ($reused.status -eq 'running' -and -not $script:stopCalled) 'Verified same configuration should not restart.'
            function Resolve-SgPowerShellExecutable {throw 'fixture missing host'}
            function Get-SgFlutterConfiguration {$rotated}
            Expect-Blocked {Start-SgProjectCore ([pscustomobject]@{}) $Fixture}
            Assert-Config (-not $script:stopCalled) 'Missing launch host stopped a working session.'

            # Explicit targets are transient and reach configuration resolution.
            # The Android target needs the project's android folder (refused up front otherwise).
            [void](New-Item -ItemType Directory -Path (Join-Path $Fixture 'android') -Force)
            $script:observedTarget='';$script:observedId=''
            function Get-SgFlutterCommandPath {'C:\fixture\flutter.bat'}
            function Resolve-SgFlutterAndroidDevice { 'emulator-5556' }
            function Get-SgFlutterConfiguration {param($p,$s,$port) $script:observedTarget=$s.FlutterDevice;$script:observedId=$s.FlutterDeviceId;throw 'fixture stop after preflight'}
            Expect-Blocked {Start-SgProjectCore ([pscustomobject]@{}) $Fixture -FlutterDevice android}
            Assert-Config ($script:observedTarget -eq 'android' -and $script:observedId -eq 'emulator-5556') 'Resolved Android device did not reach session fingerprint input.'
            Assert-Config ((Get-SgRuntimeSettings $Fixture).FlutterDevice -eq 'windows') 'Explicit target changed the durable project settings.'

            # With no durable port, pin preflight to a free port before reserve.
            function Test-SgProcessIdentity {$false}
            function Get-SgProjectEnvironment {$null}
            function Get-SgFreePort {32201}
            $script:observedPort=0
            function Get-SgFlutterConfiguration {param($p,$s,$port) $script:observedPort=$port;return $first}
            function Reserve-SgProjectPort {param($c,$p,$port,$explicit) Assert-Config ($port -eq $script:observedPort -and $port -eq 32201 -and $explicit) 'Reserved Web port diverges from preflight.';throw 'fixture stop after port proof'}
            Expect-Blocked {Start-SgProjectCore ([pscustomobject]@{}) $Fixture -FlutterDevice chrome}
            Assert-Config ($script:observedPort -eq 32201) 'Stale stored Web port was used for configuration.'
        } finally {[Environment]::SetEnvironmentVariable('AUTH_BYPASS',$prior,'Process')}
    } $fixture
    Write-Host 'Flutter authenticated configuration and session reuse: OK'
} finally {
    $resolved=[IO.Path]::GetFullPath($fixture)
    $tempRoot=[IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')+'\'
    if($resolved.StartsWith($tempRoot,[StringComparison]::OrdinalIgnoreCase) -and (Split-Path $resolved -Leaf) -like 'sg-flutter-config-*') {Remove-Item -LiteralPath $resolved -Recurse -Force}
}
