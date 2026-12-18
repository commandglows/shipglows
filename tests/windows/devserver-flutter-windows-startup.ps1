$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest

$modulePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServer.psm1'))
Import-Module $modulePath -Force -DisableNameChecking
try{
    $module=Get-Module ShipGlows.DevServer
    & $module {
        $project=Join-Path ([IO.Path]::GetTempPath()) ("sg-native-owner-{0}"-f[guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path (Join-Path $project 'windows') -Force|Out-Null;[IO.File]::WriteAllText((Join-Path $project 'windows\CMakeLists.txt'),'set(BINARY_NAME "app")')
        $entry=[pscustomobject]@{kind='flutter-web';flutterDeviceId='windows';path=$project;launchPath=$project;pid=10;startTimeUtc='2026-09-04T16:00:00Z'}
        function Get-CimInstance {@(
            [pscustomobject]@{ProcessId=101;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Debug\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=102;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Release\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=103;ExecutablePath='C:\workspace\contentglows-neighbor\app\build\windows\x64\runner\Debug\app.exe';CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=104;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Debug\old.exe');CreationDate=[datetime]'2026-09-04T15:00:00Z'}
        )}
        $owned=@(Get-SgOwnedFlutterNativePids $entry)
        if($owned.Count-ne1-or$owned[0]-ne101){throw 'Flutter Windows ownership was not restricted to the current project Debug runner and launch time.'}
        $profileEntry=[pscustomobject]@{kind='flutter-web';flutterDeviceId='windows';flutterMode='profile';path=$project;launchPath=$project;pid=10;startTimeUtc='2026-09-04T16:00:00Z'}
        function Get-CimInstance {@(
            [pscustomobject]@{ProcessId=201;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Profile\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=202;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Debug\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=203;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Release\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'}
        )}
        $ownedProfile=@(Get-SgOwnedFlutterNativePids $profileEntry)
        if($ownedProfile.Count-ne1-or$ownedProfile[0]-ne201){throw 'A profile session must own exactly its Profile runner, never the Debug or Release one.'}
        $debugModeEntry=[pscustomobject]@{kind='flutter-web';flutterDeviceId='windows';flutterMode='debug';path=$project;launchPath=$project;pid=10;startTimeUtc='2026-09-04T16:00:00Z'}
        $ownedDebug=@(Get-SgOwnedFlutterNativePids $debugModeEntry)
        if($ownedDebug.Count-ne1-or$ownedDebug[0]-ne202){throw 'A debug session must own exactly its Debug runner.'}
        function Get-CimInstance {@(
            [pscustomobject]@{ProcessId=101;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Debug\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'},
            [pscustomobject]@{ProcessId=102;ExecutablePath=(Join-Path $project 'build\windows\x64\runner\Release\app.exe');CreationDate=[datetime]'2026-09-04T16:00:10Z'}
        )}
        $script:killed=@();function Stop-SgProcessTree([int]$RootPid){$script:killed+=$RootPid}
        if(-not(Stop-SgOwnedFlutterNative $entry)-or$script:killed.Count-ne1-or$script:killed[0]-ne101){throw 'Owned Flutter Windows runner was not stopped exactly once.'}

        $script:entry=[pscustomobject]@{name='contentglows-app';kind='flutter-web';flutterDeviceId='windows';path=$project;launchPath=$project;status='running';pid=10;lastError=$null;flutterLaunchDirectory='C:\runtime\flutter-launch\0123456789abcdef0123456789abcdef';reservationToken=$null;reservationTimeUtc=$null}
        function Invoke-SgRegistryMutation {param($Config,$Mutation);$registry=[pscustomobject]@{projects=@($script:entry)};& $Mutation $registry;return $registry}
        function Get-SgProcessSnapshotMap {@{10=[pscustomobject]@{Pid=10}}}
        function Test-SgProcessIdentity {$true}
        function Get-SgFlutterSupervisorState {[pscustomobject]@{status='error';lastError='Flutter application stopped before app.started.';appId='';daemonPid=0}}
        $errorRegistry=Reconcile-SgRegistry ([pscustomobject]@{})
        if($errorRegistry.projects[0].status-ne'error'-or$errorRegistry.projects[0].flutterStartupState-ne'error'-or$errorRegistry.projects[0].lastError-notmatch'app\.started'){throw 'A live wrapper incorrectly promoted an errored Flutter supervisor to running.'}
        function Get-SgFlutterSupervisorState {[pscustomobject]@{status='running';lastError=$null;appId='app-1';daemonPid=99}}
        $runningRegistry=Reconcile-SgRegistry ([pscustomobject]@{})
        if($runningRegistry.projects[0].status-ne'running'-or$runningRegistry.projects[0].flutterStartupState-ne'running'-or$runningRegistry.projects[0].flutterAppId-ne'app-1'-or$runningRegistry.projects[0].flutterDaemonPid-ne99){throw 'A ready Flutter supervisor was not reconciled as running.'}
        function Get-SgOwnedFlutterNativePids {return @()}
        $missingRunnerRegistry=Reconcile-SgRegistry ([pscustomobject]@{})
        if($missingRunnerRegistry.projects[0].status-ne'error'-or$missingRunnerRegistry.projects[0].lastError-notmatch'runner'){throw 'A missing Windows runner did not invalidate stale supervisor readiness.'}
        function Get-SgOwnedFlutterListenerPids {return @()};function Get-SgOwnedFlutterBrowserPids {return @()}
        function Test-SgProcessIdentity {$false}
        $script:entry.status='error';$script:entry.lastError='build failed'
        $deadErrorRegistry=Reconcile-SgRegistry ([pscustomobject]@{})
        if($deadErrorRegistry.projects[0].status-ne'error'-or$deadErrorRegistry.projects[0].flutterStartupState-ne'error'-or$deadErrorRegistry.projects[0].lastError-ne'build failed'-or$deadErrorRegistry.projects[0].pid-ne0){throw 'Dead-process reconciliation erased a durable Flutter startup error or retained its stale PID.'}
        if(-not(Test-SgFlutterStartupRetryable 'Error waiting for a debug connection: The log reader stopped unexpectedly.')-or(Test-SgFlutterStartupRetryable 'CMake compilation failed.')){throw 'Flutter startup retry classification is not restricted to the transient debug connection signature.'}

        $stateRoot=Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-ready-{0}"-f[guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $stateRoot|Out-Null;$statePath=Join-Path $stateRoot 'state.json'
        try{
            [IO.File]::WriteAllText($statePath,'{"status":"building","appId":"app-build","daemonPid":42,"progressActive":true}')
            function Test-SgProcessIdentity {$true}
            $clock=[Diagnostics.Stopwatch]::StartNew();$buildTimeout=Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1;$clock.Stop()
            if($clock.ElapsedMilliseconds-lt700-or$buildTimeout.Error-notmatch'^Flutter build timed out after 1 seconds'){throw "Active Flutter build progress did not receive its dedicated startup window or an unlabelled message: $($buildTimeout.Error)"}
            if((Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1 -BuildLabel 'web').Error-notmatch'^Flutter web build timed out'){throw 'A Flutter web build timeout was not labelled with its own target.'}
            $transitionAt=[datetime]'2026-09-04T20:00:00Z';$timing=Update-SgFlutterReadinessWindow $true $false $transitionAt.AddMinutes(-1) 90 $transitionAt
            if($timing.ActiveProgress-or$timing.Deadline-ne$transitionAt.AddSeconds(90)){throw 'Flutter debug attachment did not receive a fresh deadline after a long build completed.'}
            $buildRoot=Join-Path $stateRoot 'build\windows';New-Item -ItemType Directory -Path $buildRoot -Force|Out-Null;[IO.File]::WriteAllText((Join-Path $buildRoot 'old.obj'),'x');[IO.File]::SetLastWriteTimeUtc((Join-Path $buildRoot 'old.obj'),[datetime]::UtcNow.AddHours(-1))
            $clock.Restart();$stalledBuild=Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 30 $buildRoot 1;$clock.Stop()
            if($clock.ElapsedMilliseconds-gt3000-or$stalledBuild.Error-notmatch'stalled'){throw 'A Flutter Windows build without output was not cut by the stall timeout.'}
            $activityAt=[datetime]'2026-09-04T20:00:00Z';$stall=Update-SgFlutterBuildStallDeadline $activityAt $activityAt.AddMinutes(-10) $activityAt.AddSeconds(-2) 300 $activityAt
            if($stall.StallDeadline-ne$activityAt.AddSeconds(300)-or$stall.LastActivityUtc-ne$activityAt.AddSeconds(-2)){throw 'Fresh Flutter build output did not extend the stall deadline.'}
            $idle=Update-SgFlutterBuildStallDeadline $activityAt $activityAt.AddSeconds(-2) $activityAt.AddSeconds(-2) 300 $activityAt.AddMinutes(1)
            if($idle.StallDeadline-ne$activityAt){throw 'Unchanged Flutter build output extended the stall deadline.'}
            if((Get-SgLatestWriteUtc (Join-Path $stateRoot 'missing'))-ne[datetime]::MinValue){throw 'A missing build directory did not report the minimum write time.'}
            $dartRoot=Join-Path $stateRoot '.dart_tool\flutter_build';New-Item -ItemType Directory -Path $dartRoot -Force|Out-Null;$freshAt=[datetime]::UtcNow.AddSeconds(-5);[IO.File]::WriteAllText((Join-Path $dartRoot 'app.dill'),'x');[IO.File]::SetLastWriteTimeUtc((Join-Path $dartRoot 'app.dill'),$freshAt)
            if((Get-SgLatestWriteUtc @($buildRoot,$dartRoot,(Join-Path $stateRoot 'missing')))-ne$freshAt){throw 'Dart kernel output under .dart_tool did not count as Flutter Windows build activity.'}
            $distRoot=Join-Path $stateRoot 'wrapper\dists';$deepDir=Join-Path $distRoot 'gradle-8.14-all\abc\gradle-8.14\lib';New-Item -ItemType Directory -Path $deepDir -Force|Out-Null;$shallowAt=[datetime]::UtcNow.AddSeconds(-3);$deepAt=[datetime]::UtcNow.AddSeconds(-1)
            [IO.File]::WriteAllText((Join-Path $distRoot 'gradle-8.14-all\abc\gradle-8.14-all.zip.part'),'x');[IO.File]::SetLastWriteTimeUtc((Join-Path $distRoot 'gradle-8.14-all\abc\gradle-8.14-all.zip.part'),$shallowAt);[IO.File]::WriteAllText((Join-Path $deepDir 'deep.jar'),'x');[IO.File]::SetLastWriteTimeUtc((Join-Path $deepDir 'deep.jar'),$deepAt)
            foreach($dir in @($distRoot,(Join-Path $distRoot 'gradle-8.14-all'),(Join-Path $distRoot 'gradle-8.14-all\abc'),(Join-Path $distRoot 'gradle-8.14-all\abc\gradle-8.14'),$deepDir)){[IO.Directory]::SetLastWriteTimeUtc($dir,$shallowAt.AddSeconds(-1))}
            if((Get-SgLatestWriteUtc @() @($distRoot) 2)-ne$shallowAt){throw 'Shallow Gradle distribution scan did not stop at the requested depth.'}
            if((Get-SgLatestWriteUtc @() @($distRoot) 4)-ne$deepAt){throw 'Shallow Gradle distribution scan ignored a file within the requested depth.'}
            $androidTimeout=Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1 -BuildLabel 'Android' -BuildHint 'Hint.'
            if($androidTimeout.Error-notmatch'^Flutter Android build timed out after 1 seconds before app\.started\. Hint\.$'){throw "Android build timeout message was not labelled and hinted: $($androidTimeout.Error)"}
            $androidProject=Join-Path $stateRoot 'android-app';New-Item -ItemType Directory -Path (Join-Path $androidProject 'android\gradle\wrapper') -Force|Out-Null
            if((Get-SgFlutterAndroidColdBuildReason $androidProject)-notmatch'build\\app'){throw 'A project without Gradle output was not reported as a cold Android build.'}
            New-Item -ItemType Directory -Path (Join-Path $androidProject 'build\app') -Force|Out-Null;[IO.File]::WriteAllText((Join-Path $androidProject 'android\gradle\wrapper\gradle-wrapper.properties'),"distributionUrl=https\://services.gradle.org/distributions/gradle-0.0-sg-missing-all.zip`n")
            if((Get-SgFlutterAndroidColdBuildReason $androidProject)-notmatch'gradle-0\.0-sg-missing-all'){throw 'A missing Gradle wrapper distribution was not reported as a cold Android build.'}
            $androidActivity=Get-SgFlutterAndroidBuildActivity $androidProject (Join-Path $stateRoot 'launch')
            if(@($androidActivity.Path|Where-Object{$_-eq(Join-Path $androidProject 'build')}).Count-ne1-or@($androidActivity.ShallowPath|Where-Object{$_-like'*wrapper\dists'}).Count-ne1){throw 'Android build activity paths do not cover Gradle output and the wrapper distributions.'}
            # adb link note: from the second drop, the failed build is attributed to the cable; one drop or none changes nothing.
            foreach($case in @(@(3,$true),@(2,$true),@(1,$false),@(0,$false))){
                [IO.File]::WriteAllText($statePath,('{{"status":"building","appId":"","daemonPid":0,"progressActive":true,"AdbSerial":"R3C","AdbLossCount":{0},"AdbLastLossAtUtc":"2026-12-17T10:20:30.0000000Z"}}' -f $case[0]))
                $linkError=(Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1 -BuildLabel 'Android' -BuildHint 'Hint.').Error
                if($case[1]){if($linkError-notmatch"^Flutter Android build timed out after 1 seconds before app\.started\. Hint\. The adb link to R3C dropped $($case[0]) times during the build \(last at \d\d:\d\d:\d\d\); check the cable or USB port\.$"){throw "Adb link drops were not reported ($($case[0])): $linkError"}}
                elseif($linkError-ne'Flutter Android build timed out after 1 seconds before app.started. Hint.'){throw "A single adb drop or none changed the build error ($($case[0])): $linkError"}
            }
            [IO.File]::WriteAllText($statePath,'{"status":"error","lastError":"Gradle task failed.","appId":"","daemonPid":0,"AdbSerial":"R3C","AdbLossCount":3,"AdbLastLossAtUtc":"2026-12-17T10:20:30Z"}')
            $linkFailed=Wait-SgFlutterSupervisorReady $statePath 5 ([pscustomobject]@{pid=10}) 5
            if($linkFailed.Error-notmatch'^Gradle task failed\. The adb link to R3C dropped 3 times'){throw "A supervisor error did not carry the adb link note: $($linkFailed.Error)"}
            # Android terminal failure in the launch logs: only Flutter's own final messages end the wait early (machine-mode JSON included).
            $logDir=Join-Path $stateRoot 'android-logs';New-Item -ItemType Directory -Path $logDir -Force|Out-Null
            $errLog=Join-Path $logDir 'flutter.stderr.log';$outLog=Join-Path $logDir 'flutter.stdout.log'
            [IO.File]::WriteAllText($statePath,'{"status":"building","appId":"","daemonPid":0,"progressActive":true,"AdbSerial":"R3C","AdbLossCount":2,"AdbLastLossAtUtc":"2026-12-17T10:20:30Z"}')
            $json1='[{"event":"app.log","params":{"appId":"a","log":"Package install error: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: token=abc123 mismatch]","error":true}}]'
            $json2='[{"event":"daemon.logMessage","params":{"level":"error","message":"Error launching application on SM-A546B."}}]'
            $jsonGradle='[{"event":"app.log","params":{"appId":"a","log":"Gradle task assembleDebug failed with exit code 1","error":true}}]'
            foreach($case in @(
                @('stdout json launch failure',($json1+"`n"+$json2),'stdout'),
                @('stderr plain gradle failure',"Running Gradle task 'assembleDebug'...`nGradle task assembleDebug failed with exit code 1",'stderr'),
                @('stdout json gradle failure',$jsonGradle,'stdout'))){
                Remove-Item -LiteralPath $errLog,$outLog -Force -ErrorAction SilentlyContinue
                [IO.File]::WriteAllText($(if($case[2]-eq'stderr'){$errLog}else{$outLog}),$case[1]+"`n")
                $clock.Restart();$androidFailed=Wait-SgFlutterSupervisorReady $statePath 30 ([pscustomobject]@{pid=10}) 600 -BuildLabel 'Android' -FailureLogPath @($errLog,$outLog);$clock.Stop()
                if($clock.ElapsedMilliseconds-gt3000-or$androidFailed.Ready-or$androidFailed.Error-notmatch'^The Flutter Android build or install failed: .+ \(log: .*flutter\.(stdout|stderr)\.log\) The adb link to R3C dropped 2 times'){throw "Android terminal log failure ($($case[0])) did not fail fast: $($androidFailed.Error)"}
                if($androidFailed.Error-match'\{"|\\n|abc123'){throw "Android failure excerpt for $($case[0]) is raw JSON or unredacted: $($androidFailed.Error)"}
                if($case[0]-like'stdout json launch*'-and$androidFailed.Error-notmatch'INSTALL_FAILED_UPDATE_INCOMPATIBLE.*Error launching application on SM-A546B\.'){throw "Excerpt lost the install cause before the terminal message: $($androidFailed.Error)"}
            }
            # Progress text and retried (non-terminal) install messages must not end the wait: Flutter uninstalls and reinstalls after these.
            foreach($quiet in @(
                "Running Gradle task 'assembleDebug'...`nExecution failed for task ':app:x'.`nBUILD FAILED in 4s`nRetrying Gradle Build: #1, wait time: 100ms",
                "Error: ADB exited with exit code 1`nadb: failed to install app.apk: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]`nPackage install error: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]`nUninstalling old version...",
                '[{"event":"app.log","params":{"appId":"a","log":"Package install error: Failure [INSTALL_FAILED_VERSION_DOWNGRADE]"}}]')){
                Remove-Item -LiteralPath $errLog,$outLog -Force -ErrorAction SilentlyContinue
                [IO.File]::WriteAllText($errLog,$quiet+"`n");[IO.File]::WriteAllText($outLog,$quiet+"`n")
                $quietResult=Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1 -BuildLabel 'Android' -FailureLogPath @($errLog,$outLog)
                if($quietResult.Error-notmatch'^Flutter Android build timed out after 1 seconds before app\.started\.'){throw "A non-terminal Flutter message ended the wait early: $($quietResult.Error)"}
            }
            # Without a failure log path (non-android targets) the same terminal text is ignored.
            [IO.File]::WriteAllText($errLog,"Error launching application on X.`n")
            $webResult=Wait-SgFlutterSupervisorReady $statePath 0 ([pscustomobject]@{pid=10}) 1 -BuildLabel 'web'
            if($webResult.Error-notmatch'^Flutter web build timed out'){throw "A target without failure logs was affected by log markers: $($webResult.Error)"}
            # The Tauri markers keep their raw behaviour through the shared helper.
            [IO.File]::WriteAllText($errLog,"noise`nExecution failed for task ':app:compileDebugKotlin'.`n")
            if((Get-SgAndroidBuildLogFailure @($errLog))-notmatch"^Execution failed for task .* \(log: "){throw 'The shared helper lost the Tauri raw markers.'}
            [IO.File]::WriteAllText($statePath,'{"status":"building","appId":"app-build","daemonPid":42,"progressActive":true}')
            function Test-SgProcessIdentity {$false}
            $clock.Restart();$deadSupervisor=Wait-SgFlutterSupervisorReady $statePath 30 ([pscustomobject]@{pid=10}) 60;$clock.Stop()
            if($clock.ElapsedMilliseconds-gt1500-or$deadSupervisor.Error-notmatch'exited during startup'){throw 'Supervisor death was not detected promptly while Flutter reported build progress.'}

            $script:nativeProbe=0;$script:lateStops=0
            function Get-SgOwnedFlutterNativePids {$script:nativeProbe++;if($script:nativeProbe-eq2){return @(101)};return @()}
            function Stop-SgOwnedFlutterNative {$script:lateStops++;return $true}
            function Get-SgOwnedFlutterListenerPids {return @()};function Get-SgOwnedFlutterBrowserPids {return @()}
            if(-not(Wait-SgFlutterOwnedExtinction ([pscustomobject]@{kind='flutter-web'}) 3 500)-or$script:lateStops-ne1){throw 'A late Flutter Windows runner escaped the stable-extinction cleanup window.'}
        }finally{Remove-Item -LiteralPath $stateRoot -Recurse -Force -ErrorAction SilentlyContinue}
        Remove-Item -LiteralPath $project -Recurse -Force
    }
    Write-Host 'Windows DevServer Flutter startup ownership and reconciliation: OK'
}finally{Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue}
