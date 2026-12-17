$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$modulePath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.DevServer.psm1'))
Import-Module $modulePath -Force -DisableNameChecking
try {
    $module = Get-Module ShipGlows.DevServer
    & $module {
        function Resolve-SgPowerShellExecutable { 'C:\fixture\pwsh.exe' }
        $fallbackRoot = Join-Path ([IO.Path]::GetTempPath()) ("sg-managed-flutter-{0}" -f [guid]::NewGuid().ToString('N'))
        $previousLocalAppData = $env:LOCALAPPDATA
        try {
            New-Item -ItemType Directory -Path (Join-Path $fallbackRoot 'ShipGlows\flutter\bin') -Force | Out-Null
            [IO.File]::WriteAllText((Join-Path $fallbackRoot 'ShipGlows\flutter\bin\flutter.bat'),'@exit /b 0')
            [IO.File]::WriteAllText((Join-Path $fallbackRoot 'ShipGlows\flutter\bin\dart.bat'),'@exit /b 0')
            $env:LOCALAPPDATA = $fallbackRoot
            function Get-SgCommandPath { $null }
            $managedFlutter = Get-SgFlutterCommandPath
            if ($managedFlutter -ne (Join-Path $fallbackRoot 'ShipGlows\flutter\bin\flutter.bat')) { throw 'DevServer did not recover the validated managed Flutter path for a stale parent PATH.' }
        } finally {
            $env:LOCALAPPDATA = $previousLocalAppData
            Remove-Item -LiteralPath $fallbackRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
        $diagRoot=Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-diag-{0}" -f [guid]::NewGuid().ToString('N'));$durable=Join-Path $diagRoot 'durable';$launch=Join-Path $diagRoot 'launch';New-Item -ItemType Directory -Path $durable,$launch -Force|Out-Null
        try{$secret='token=0123456789abcdef0123456789abcdef';[IO.File]::WriteAllText((Join-Path $launch 'flutter.stdout.log'),(('x'*300000)+"`nmachine-line`n$secret"));[IO.File]::WriteAllText((Join-Path $launch 'flutter.stderr.log'),'host-error');[IO.File]::WriteAllText((Join-Path $launch 'state.json'),'{"Status":"error","LastError":"startup failed"}');[IO.File]::WriteAllText((Join-Path $launch 'flutter.reload.log'),'{"id":1001,"source":"watcher","outcome":"failed"}');$entry=[pscustomobject]@{flutterLaunchDirectory=$launch};$out=Join-Path $durable 'stdout.log';$err=Join-Path $durable 'stderr.log';Copy-SgFlutterDiagnostics $entry $out $err;if((Get-Content (Join-Path $durable 'reload.log') -Raw)-notmatch'"source":"watcher"'){throw 'The reload log was not copied to the durable logs.'};$durableText=Get-Content $out -Raw;if($durableText-notmatch'machine-line|startup failed'-or(Get-Content $err -Raw)-notmatch'host-error'){throw 'Flutter diagnostics were not copied to durable logs before cleanup.'};if($durableText.Length-gt270000-or$durableText-match'0123456789abcdef'){throw 'Flutter diagnostics were not tail-bounded and redacted.'};$large=Join-Path $diagRoot 'multi-mib.log';$stream=[IO.File]::OpenWrite($large);try{$stream.SetLength(8MB);$stream.Seek(-4,[IO.SeekOrigin]::End)|Out-Null;$bytes=[Text.Encoding]::UTF8.GetBytes('TAIL');$stream.Write($bytes,0,$bytes.Length)}finally{$stream.Dispose()};$tail=Get-SgBoundedFileTail $large 262144;if($tail.Length-gt262144-or-not$tail.EndsWith('TAIL')){throw 'Bounded tail helper did not seek within a multi-MiB file.'}}finally{Remove-Item $diagRoot -Recurse -Force -ErrorAction SilentlyContinue}
        function Get-SgCommandPath { 'C:\flutter\bin\flutter.bat' }
        $profile = 'C:\runtime\flutter\app\launch-123'
        $launch = 'C:\runtime\flutter\launch-123'
        $spec = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false $profile 'chrome' '' $launch 'ShipGlowsFlutter-launch-123'
        if ($spec.Interactive) { throw 'Flutter Web launch must be managed in the background.' }
        $arguments = $spec.Arguments -join ' '
        if ($arguments -match '(?:^|\s)-Visible(?:\s|$)') { throw 'Normal Flutter start must remain headless until the explicit Open action.' }
        foreach ($expected in @('ShipGlows.FlutterSupervisor.ps1','-LaunchDirectory','-ProjectPath','-FlutterPath','-Port 3010','-Device chrome','-LaunchIdentity ShipGlowsFlutter-launch-123')) {
            if (-not $arguments.Contains($expected)) { throw "Flutter Web managed launch is missing: $expected" }
        }
        $visible = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $true $profile 'chrome' '' $launch 'ShipGlowsFlutter-launch-123'
        if (($visible.Arguments -join ' ') -notmatch '(?:^|\s)-Visible(?:\s|$)') { throw 'Explicit Flutter open must promote to a visible browser session.' }
        $webServer = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false '' 'web-server' '' $launch 'ShipGlowsFlutter-launch-123'
        if (($webServer.Arguments -join ' ') -notmatch '-Device web-server' -or ($webServer.Arguments -join ' ') -match '-ProfilePath') { throw 'Flutter web-server must remain an explicit advanced mode.' }

        $windows = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false '' 'windows' '' $launch 'ShipGlowsFlutter-launch-123'
        $windowsArguments = $windows.Arguments -join ' '
        if ($windowsArguments -notmatch '-Device windows' -or $windowsArguments -match '-Port|ProfilePath|web-hostname|web-port') { throw 'Flutter Windows must launch without web port or browser profile arguments.' }
        if ($windowsArguments -notmatch '-Mode debug') { throw 'Flutter launch must default to the debug mode explicitly.' }
        $profileSpec = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false '' 'windows' '' $launch 'ShipGlowsFlutter-launch-123' 'profile'
        if (($profileSpec.Arguments -join ' ') -notmatch '-Mode profile') { throw 'Flutter profile launch did not reach the supervisor.' }
        try { [void](Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false '' 'windows' '' $launch 'ShipGlowsFlutter-launch-123' 'release'); throw 'Release mode was accepted as a managed launch.' } catch { if ($_.Exception.Message -eq 'Release mode was accepted as a managed launch.') { throw } }
        $android = Get-SgLaunchSpec 'C:\workspace\app' 'flutter-web' 3010 $false '' 'emulator-5554' '' $launch 'ShipGlowsFlutter-launch-123'
        $androidArguments = $android.Arguments -join ' '
        if ($androidArguments -notmatch '-Device emulator-5554' -or $androidArguments -match '-Port|ProfilePath|web-hostname|web-port') { throw 'Flutter Android must launch by exact device id without web arguments.' }

        $deviceJson='[{"name":"Pixel","id":"phone-1","isSupported":true,"targetPlatform":"android-arm64","emulator":false}]'
        $selected=Resolve-SgFlutterAndroidDevice 'flutter.bat' 'phone-1' 'ShipGlows_API_36' { param($f,$a) [pscustomobject]@{ExitCode=0;Output=$deviceJson} } { param($ms) } 2
        if ($selected -ne 'phone-1') { throw 'Explicit connected Android device selection drifted.' }
        # adb answers device selection, with or without a requested id, and Flutter is never asked.
        $adbOnly={param($f,$a)if(($a-join' ')-ne'devices'){throw "flutter devices ran while adb answered: $($a-join' ')"};[pscustomobject]@{ExitCode=0;Output="List of devices attached`r`nphone-1`tdevice`r`nemulator-5554`tdevice`r`nasleep-1`toffline`r`nlocked-1`tunauthorized`r`n";TimedOut=$false}}
        if((Resolve-SgFlutterAndroidDevice 'flutter.bat' 'phone-1' 'ShipGlows_API_36' $adbOnly {param($ms)} 2)-ne'phone-1'){throw 'A requested connected device needed more than adb.'}
        if((Resolve-SgFlutterAndroidDevice 'flutter.bat' '' 'ShipGlows_API_36' $adbOnly {param($ms)} 2)-ne'emulator-5554'){throw 'Automatic selection did not prefer the emulator from the adb list.'}
        foreach($absent in 'phone-2','asleep-1','locked-1'){try{[void](Resolve-SgFlutterAndroidDevice 'flutter.bat' $absent 'ShipGlows_API_36' $adbOnly {param($ms)} 2);throw "Requested device $absent was accepted."}catch{if($_.Exception.Message-cne"Requested Android device is not connected: $absent"){throw}}}
        # Without a usable adb answer Flutter decides, and its failure says what happened.
        $adbDown={param($f,$a)if(($a-join' ')-eq'devices'){[pscustomobject]@{ExitCode=1;Output='adb exploded';TimedOut=$false}}else{& $script:flutterAnswer}}
        $script:flutterAnswer={[pscustomobject]@{ExitCode=0;Output=$deviceJson;TimedOut=$false}}
        if((Resolve-SgFlutterAndroidDevice 'flutter.bat' 'phone-1' 'ShipGlows_API_36' $adbDown {param($ms)} 2)-ne'phone-1'){throw 'Flutter did not take over when adb failed.'}
        $script:flutterAnswer={[pscustomobject]@{ExitCode=-1;Output='Command timed out and its process tree was stopped.';TimedOut=$true}}
        try{[void](Resolve-SgFlutterAndroidDevice 'flutter.bat' '' 'ShipGlows_API_36' $adbDown {param($ms)} 2);throw 'A timed-out inventory was accepted.'}catch{if($_.Exception.Message-cne'Flutter could not enumerate Android devices: flutter devices --machine timed out.'){throw}}
        $script:flutterAnswer={[pscustomobject]@{ExitCode=3;Output='lock is busy';TimedOut=$false}}
        try{[void](Resolve-SgFlutterAndroidDevice 'flutter.bat' '' 'ShipGlows_API_36' $adbDown {param($ms)} 2);throw 'A failed inventory was accepted.'}catch{if($_.Exception.Message-cne'Flutter could not enumerate Android devices: flutter devices --machine exited with code 3. lock is busy'){throw}}
        # Nothing connected: the emulator starts, and a failed inventory during its boot does not end the wait.
        $script:androidProbe=0;$script:androidLaunched=$false
        $autoRunner={param($f,$a)$joined=$a-join' ';if($joined-eq'devices'){[pscustomobject]@{ExitCode=0;Output="List of devices attached`r`n`r`n";TimedOut=$false}}elseif($joined-eq'emulators --launch ShipGlows_API_36'){$script:androidLaunched=$true;[pscustomobject]@{ExitCode=0;Output='started';TimedOut=$false}}else{$script:androidProbe++;switch($script:androidProbe){1{[pscustomobject]@{ExitCode=-1;Output='';TimedOut=$true}}2{[pscustomobject]@{ExitCode=0;Output='[]';TimedOut=$false}}default{[pscustomobject]@{ExitCode=0;Output='[{"name":"ShipGlows API 36","id":"emulator-5554","isSupported":true,"targetPlatform":"android-x64","emulator":true}]';TimedOut=$false}}}}}
        $automatic=Resolve-SgFlutterAndroidDevice 'flutter.bat' '' 'ShipGlows_API_36' $autoRunner {param($ms)} 5
        if($automatic-ne'emulator-5554'-or-not$script:androidLaunched){throw 'ShipGlows Android emulator was not launched and selected when no device was connected.'}
        $stuckRunner={param($f,$a)$joined=$a-join' ';if($joined-eq'devices'){[pscustomobject]@{ExitCode=0;Output='List of devices attached';TimedOut=$false}}elseif($joined-like'emulators*'){[pscustomobject]@{ExitCode=0;Output='started';TimedOut=$false}}else{[pscustomobject]@{ExitCode=-1;Output='';TimedOut=$true}}}
        try{[void](Resolve-SgFlutterAndroidDevice 'flutter.bat' '' 'ShipGlows_API_36' $stuckRunner {param($ms)} 1);throw 'An emulator that never appeared was accepted.'}catch{if($_.Exception.Message-notmatch'did not become ready within 1 seconds: ShipGlows_API_36\. Last inventory failure: .*timed out'){throw}}
        $jdkFixture=Join-Path ([IO.Path]::GetTempPath()) ("sg-android-jdk-{0}" -f [guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path (Join-Path $jdkFixture 'app\android\gradle\wrapper'),(Join-Path $jdkFixture 'jdk17\bin'),(Join-Path $jdkFixture 'jbr\bin') -Force|Out-Null
        try {
            Set-Content -LiteralPath (Join-Path $jdkFixture 'app\android\gradle\wrapper\gradle-wrapper.properties') -Value 'distributionUrl=https\://services.gradle.org/distributions/gradle-8.14-all.zip';Set-Content -LiteralPath (Join-Path $jdkFixture 'jdk17\release') -Value 'JAVA_VERSION="17.0.20"';Set-Content -LiteralPath (Join-Path $jdkFixture 'jbr\release') -Value 'JAVA_VERSION="25.0.3"';Set-Content -LiteralPath (Join-Path $jdkFixture 'jdk17\bin\java.exe') -Value 'x';Set-Content -LiteralPath (Join-Path $jdkFixture 'jbr\bin\java.exe') -Value 'x'
            $mobile=Import-Module (Join-Path (Split-Path $modulePath -Parent) 'ShipGlows.MobileToolchain.psm1') -Force -DisableNameChecking -PassThru
            & $mobile { param($jbr,$jdk) Set-Item -Path function:script:Resolve-SgFlutterEffectiveJdk -Value ({ [pscustomobject]@{Home=$jbr;Source='Android Studio bundled JBR';Major=25} }.GetNewClosure()); Set-Item -Path function:script:Get-SgShipGlowsJdkHome -Value ({ $jdk }.GetNewClosure()) } (Join-Path $jdkFixture 'jbr') (Join-Path $jdkFixture 'jdk17')
            $script:pinned=@();& (Get-Module ShipGlows.DevServer) { $script:warned='';Set-Item -Path function:script:Write-SgWarn -Value { param($Message) $script:warned=$Message } }
            $repaired=Assert-SgFlutterAndroidJdk (Join-Path $jdkFixture 'app') 'flutter.bat' $true { param($f,$a) $script:pinned=@($a);[pscustomobject]@{ExitCode=0;Output='';TimedOut=$false} }
            if(-not$repaired.Compatible-or($script:pinned-join' ')-ne"config --jdk-dir $(Join-Path $jdkFixture 'jdk17')"-or(& (Get-Module ShipGlows.DevServer) { $script:warned })-notmatch'Gradle 8\.14.*Java 25.*auto-repair'){throw "Auto-repair did not pin the ShipGlows JDK through flutter config --jdk-dir: $($script:pinned -join ' ') / $(& (Get-Module ShipGlows.DevServer) { $script:warned })"}
            try{[void](Assert-SgFlutterAndroidJdk (Join-Path $jdkFixture 'app') 'flutter.bat' $false { param($f,$a) throw 'flutter config must not run without auto-repair' });throw 'Incompatible JDK was accepted without auto-repair.'}catch{if($_.Exception.Message-notmatch'^Gradle 8\.14 .*Java 25 from Android Studio bundled JBR.*Fix: flutter config --jdk-dir "[^"]+jdk17"'){throw "Unexpected JDK verdict without auto-repair: $($_.Exception.Message)"}}
            & $mobile { Set-Item -Path function:script:Resolve-SgFlutterEffectiveJdk -Value { [pscustomobject]@{Home='C:\pinned\jdk17';Source='flutter config --jdk-dir';Major=17} } }
            if(-not(Assert-SgFlutterAndroidJdk (Join-Path $jdkFixture 'app') 'flutter.bat' $false { param($f,$a) throw 'no repair needed' }).Compatible){throw 'A pinned compatible JDK was rejected.'}
            New-Item -ItemType Directory -Path (Join-Path $jdkFixture 'app\android\app'),(Join-Path $jdkFixture 'sdk\platforms\android-35') -Force|Out-Null;Set-Content -LiteralPath (Join-Path $jdkFixture 'app\android\app\build.gradle.kts') -Value "android {`n    compileSdk = 36`n    ndkVersion = `"27.0.12077973`"`n}";Set-Content -LiteralPath (Join-Path $jdkFixture 'app\android\local.properties') -Value ("sdk.dir=" + ((Join-Path $jdkFixture 'sdk') -replace '\\','\\' -replace ':','\:'))
            try{[void](Assert-SgFlutterAndroidSdk (Join-Path $jdkFixture 'app') 'flutter.bat');throw 'A missing Android platform and NDK did not block the Android launch.'}catch{if($_.Exception.Message-notmatch'^Android SDK at .*lacks what the Gradle build needs: platform android-36 \(compileSdk 36 in android\\app\\build\.gradle\.kts\), NDK 27\.0\.12077973 \(ndkVersion 27\.0\.12077973 in android\\app\\build\.gradle\.kts\)\. Gradle would download it during the build\. Install first: sdkmanager "platforms;android-36" "ndk;27\.0\.12077973"$'){throw "Unexpected Android SDK verdict: $($_.Exception.Message)"}}
            New-Item -ItemType Directory -Path (Join-Path $jdkFixture 'sdk\platforms\android-36'),(Join-Path $jdkFixture 'sdk\ndk\27.0.12077973') -Force|Out-Null;Set-Content -LiteralPath (Join-Path $jdkFixture 'sdk\platforms\android-36\android.jar') -Value 'x';Set-Content -LiteralPath (Join-Path $jdkFixture 'sdk\ndk\27.0.12077973\source.properties') -Value 'x'
            if(-not(Assert-SgFlutterAndroidSdk (Join-Path $jdkFixture 'app') 'flutter.bat').Ready){throw 'An installed platform and NDK were rejected.'}
            New-Item -ItemType Directory -Path (Join-Path $jdkFixture 'noandroid\lib') -Force|Out-Null
            try{Assert-SgFlutterAndroidProject (Join-Path $jdkFixture 'noandroid');throw 'A Flutter project without an android folder was not refused.'}catch{if($_.Exception.Message-notmatch'has no android folder.*flutter create --platforms=android \.'){throw "Missing android folder gave the wrong refusal: $($_.Exception.Message)"}}
            Assert-SgFlutterAndroidProject (Join-Path $jdkFixture 'app')
            if((Get-SgFlutterAndroidApplicationId (Join-Path $jdkFixture 'app'))-ne''){throw 'An applicationId was invented for a build script without one.'}
            Set-Content -LiteralPath (Join-Path $jdkFixture 'app\android\app\build.gradle.kts') -Value "android {`n    defaultConfig {`n        // applicationId = `"com.example.commented`"`n        applicationId = `"com.example.app`"`n    }`n}"
            if((Get-SgFlutterAndroidApplicationId (Join-Path $jdkFixture 'app'))-ne'com.example.app'){throw 'applicationId was not read from build.gradle.kts.'}
            $androidView=[pscustomobject]@{kind='flutter-web';flutterDeviceId='R5CR10ABC';launchPath=(Join-Path $jdkFixture 'app')}
            $script:adbCalls=@();$script:pidofCount=0
            & (Get-Module ShipGlows.DevServer) { Set-Item -Path function:script:Get-SgAdbPath -Value { 'adb.exe' } }
            $adbRunner={param($f,$a) $joined=$a-join' ';$script:adbCalls+=$joined;if($joined-match'pidof'){$script:pidofCount++;if($script:pidofCount-le2){[pscustomobject]@{ExitCode=0;Output='12345';TimedOut=$false}}else{[pscustomobject]@{ExitCode=1;Output='';TimedOut=$false}}}else{[pscustomobject]@{ExitCode=0;Output='';TimedOut=$false}}}
            if(-not(Wait-SgFlutterAndroidAppStopped $androidView (Join-Path $jdkFixture 'app') 5 $adbRunner {param($ms)})-or($script:adbCalls-notcontains'-s R5CR10ABC shell am force-stop com.example.app')-or$script:pidofCount-ne3){throw "Android app extinction did not force-stop and wait for pidof to clear: $($script:adbCalls -join ' | ')"}
            $script:adbCalls=@()
            if(Wait-SgFlutterAndroidAppStopped $androidView (Join-Path $jdkFixture 'app') 1 {param($f,$a) [pscustomobject]@{ExitCode=0;Output='777';TimedOut=$false}} {param($ms)}){throw 'An Android app that never exits was reported as stopped.'}
            if(-not(Wait-SgFlutterAndroidAppStopped ([pscustomobject]@{kind='flutter-web';flutterDeviceId='windows'}) (Join-Path $jdkFixture 'app') 1 {param($f,$a) throw 'adb must not run for a Windows target'} {param($ms)})){throw 'A non-Android target was blocked by the Android app check.'}
            if(-not(Wait-SgFlutterAndroidAppStopped $androidView (Join-Path $jdkFixture 'app') 1 {param($f,$a) [pscustomobject]@{ExitCode=1;Output='error: device not found';TimedOut=$false}} {param($ms)})){throw 'An absent phone must not block the stop.'}
            $script:navCalls=@();$navRunner={param($f,$a)$joined=$a-join' ';$script:navCalls+=$joined;if($joined-match'settings get global policy_control'){[pscustomobject]@{ExitCode=0;Output='immersive.status=*:immersive.navigation=*';TimedOut=$false}}elseif($joined-match'pidof'){[pscustomobject]@{ExitCode=1;Output='';TimedOut=$false}}else{[pscustomobject]@{ExitCode=0;Output='';TimedOut=$false}}}
            if(-not(Wait-SgFlutterAndroidAppStopped $androidView (Join-Path $jdkFixture 'app') 1 $navRunner {param($ms)})-or($script:navCalls-notcontains'-s R5CR10ABC shell settings put global policy_control immersive.status=*')){throw "A physical phone did not keep the other policy_control clauses: $($script:navCalls -join ' | ')"}
            $script:navCalls=@();$deleteRunner={param($f,$a)$joined=$a-join' ';$script:navCalls+=$joined;if($joined-match'settings get global policy_control'){[pscustomobject]@{ExitCode=0;Output='immersive.navigation=*';TimedOut=$false}}elseif($joined-match'pidof'){[pscustomobject]@{ExitCode=1;Output='';TimedOut=$false}}else{[pscustomobject]@{ExitCode=0;Output='';TimedOut=$false}}}
            if(-not(Wait-SgFlutterAndroidAppStopped $androidView (Join-Path $jdkFixture 'app') 1 $deleteRunner {param($ms)})-or($script:navCalls-notcontains'-s R5CR10ABC shell settings delete global policy_control')){throw "A navigation-only policy_control was not deleted: $($script:navCalls -join ' | ')"}
            $script:navCalls=@();$emuView=[pscustomobject]@{kind='flutter-web';flutterDeviceId='emulator-5554';launchPath=(Join-Path $jdkFixture 'app')}
            if(-not(Wait-SgFlutterAndroidAppStopped $emuView (Join-Path $jdkFixture 'app') 1 {param($f,$a)$script:navCalls+=($a-join' ');if(($a-join' ')-match'settings'){throw 'An emulator navigation policy was touched.'};[pscustomobject]@{ExitCode=1;Output='';TimedOut=$false}} {param($ms)})){throw 'An emulator stop was blocked by navigation restore.'}
        } finally { Remove-Item -LiteralPath $jdkFixture -Recurse -Force -ErrorAction SilentlyContinue }

        $fixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-settings-{0}" -f [guid]::NewGuid().ToString('N'))
        try {
            New-Item -ItemType Directory -Path (Join-Path $fixture 'config') -Force | Out-Null
            [IO.File]::WriteAllText((Join-Path $fixture 'config\defines.json'), '{"API_URL":"private-value"}')
            [IO.File]::WriteAllText((Join-Path $fixture '.shipglows.env'), "SHIPGLOWS_FLUTTER_DEVICE=web-server`nSHIPGLOWS_DART_DEFINE_FILE=config/defines.json`n")
            $settings = Get-SgRuntimeSettings $fixture
            if ($settings.FlutterDevice -ne 'web-server' -or $settings.DartDefineFile -ne (Join-Path $fixture 'config\defines.json')) { throw 'Durable Flutter settings were not resolved safely.' }
            $defined = Get-SgLaunchSpec $fixture 'flutter-web' 3010 $false '' $settings.FlutterDevice $settings.DartDefineFile $launch 'ShipGlowsFlutter-launch-123'
            $definedArguments = $defined.Arguments -join ' '
            if (-not $definedArguments.Contains('-DartDefineFile') -or $definedArguments.Contains('private-value')) { throw 'Dart defines must be passed by file path without leaking values.' }
            [IO.File]::WriteAllText((Join-Path $fixture '.shipglows.env'), "SHIPGLOWS_FLUTTER_DEVICE=android`nSHIPGLOWS_FLUTTER_DEVICE_ID=phone-1`n")
            $androidSettings=Get-SgRuntimeSettings $fixture
            if($androidSettings.FlutterDevice-ne'android'-or$androidSettings.FlutterDeviceId-ne'phone-1'){throw 'Explicit Android development target settings drifted.'}
            [IO.File]::WriteAllText((Join-Path $fixture '.shipglows.env'), 'SHIPGLOWS_DART_DEFINE_FILE=../outside.json')
            try { [void](Get-SgRuntimeSettings $fixture); throw 'Traversal in Dart define path was accepted.' } catch { if ($_.Exception.Message -eq 'Traversal in Dart define path was accepted.') { throw } }
        } finally { Remove-Item -LiteralPath $fixture -Recurse -Force -ErrorAction SilentlyContinue }

        $windowsFixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-windows-{0}" -f [guid]::NewGuid().ToString('N'))
        try {
            New-Item -ItemType Directory -Path (Join-Path $windowsFixture 'windows'),(Join-Path $windowsFixture 'desktop') -Force | Out-Null
            [IO.File]::WriteAllText((Join-Path $windowsFixture 'shipglows-dev.cmd'),'@exit /b 0')
            if ((Get-SgRuntimeSettings $windowsFixture).FlutterDevice -ne 'windows') { throw 'A Flutter Windows surface did not default to live Windows development.' }
            $desktop=Join-Path $windowsFixture 'desktop';$launcher=Join-Path $windowsFixture 'shipglows-dev.cmd';$shell=New-Object -ComObject WScript.Shell
            $repo=Join-Path $windowsFixture 'dreamglows';$surface=Join-Path $repo 'windows_app';$web=Join-Path $repo 'site';$worktree=Join-Path $windowsFixture 'wt-dreamglows\windows_app'
            New-Item -ItemType Directory -Path (Join-Path $repo '.git\worktrees\wt1'),$surface,$web,$worktree -Force | Out-Null
            [IO.File]::WriteAllText((Join-Path $windowsFixture 'wt-dreamglows\.git'),"gitdir: $(Join-Path $repo '.git\worktrees\wt1')")
            $legacy=$shell.CreateShortcut((Join-Path $desktop 'ShipGlows - windows_app - Dev.lnk'));$legacy.TargetPath=$launcher;$legacy.Description="ShipGlows managed Flutter Dev shortcut v1 | $surface";$legacy.Save()
            $stale=$shell.CreateShortcut((Join-Path $desktop 'ShipGlows - old - Dev.lnk'));$stale.TargetPath=$launcher;$stale.Description="ShipGlows managed Flutter Dev shortcut v1 | $worktree";$stale.Save()
            $devEntry=[pscustomobject]@{kind='flutter-web';flutterDevice='windows';name='windows_app';path=$surface}
            $shortcutPath=Install-SgDevShortcut $devEntry $desktop $launcher
            $shortcut=$shell.CreateShortcut($shortcutPath)
            if ([IO.Path]::GetFileName($shortcutPath) -ne 'dreamglows-windows_app - Dev.lnk') { throw "Dev shortcut must use the canonical repository-surface name, got $shortcutPath." }
            if ($shortcut.Arguments -ne "start -ProjectPath `"$surface`"" -or $shortcut.TargetPath -ne $launcher) { throw 'Flutter Dev shortcut does not route to the managed live start command.' }
            if (@(Get-ChildItem -LiteralPath $desktop -Filter '*.lnk').Count -ne 1) { throw 'Legacy-named and worktree Dev shortcuts were not retired.' }
            if ($null -ne (Install-SgDevShortcut ([pscustomobject]@{kind='flutter-web';flutterDevice='windows';name='windows_app';path=$worktree}) $desktop $launcher)) { throw 'A linked worktree received a Desktop shortcut.' }
            $webPath=Install-SgDevShortcut ([pscustomobject]@{kind='vite';name='site';path=$web}) $desktop $launcher
            if ($shell.CreateShortcut($webPath).Arguments -notmatch ' -Open$') { throw 'A web Dev shortcut must open the running server.' }
            if ($null -ne (Install-SgDevShortcut ([pscustomobject]@{kind='python';name='api';path=$web}) $desktop $launcher)) { throw 'Only Tauri, web and Flutter dev servers get a Desktop shortcut.' }
            $foreign=$shell.CreateShortcut($shortcutPath);$foreign.Description='hand-made';$foreign.Save()
            if ($null -ne (Install-SgDevShortcut $devEntry $desktop $launcher) -or $shell.CreateShortcut($shortcutPath).Description -ne 'hand-made') { throw 'A foreign shortcut was overwritten.' }
        } finally { Remove-Item -LiteralPath $windowsFixture -Recurse -Force -ErrorAction SilentlyContinue }

        $script:openCalls = @()
        $script:realSupervisorCommand=${function:Invoke-SgFlutterSupervisorCommand}
        function Invoke-SgFlutterSupervisorCommand { param($Entry,$Method,$Timeout) if($Entry.PSObject.Properties['flutterTokenPath']){return & $script:realSupervisorCommand $Entry $Method $Timeout};$script:openCalls += "ipc:$Method"; [pscustomobject]@{ok=$true} }
        function Test-SgProcessIdentity { $false }
        function Wait-SgFlutterOwnedExtinction { param($Entry,$Timeout) $script:openCalls += "wait:$Timeout"; $true }
        function Stop-SgOwnedFlutterListener { $script:openCalls += 'stop-listener'; $false }
        function Stop-SgOwnedFlutterBrowser { $script:openCalls += 'stop-browser'; $false }
        function Remove-SgFlutterLaunchArtifacts { $script:openCalls += 'remove-artifacts'; $true }
        function Stop-SgProject { param($Config,$Path) $script:openCalls += "stop:$Path"; $true }
        function Start-SgProject { param($Config,$Path,$Port,[switch]$FlutterVisible) $script:openCalls += "start:${Path}:${Port}:$([bool]$FlutterVisible)"; [pscustomobject]@{status='running'} }
        $entry = [pscustomobject]@{kind='flutter-web';status='running';port=3010;path='C:\workspace\app';flutterHeadless=$true;flutterDevice='chrome'}
        [void](Open-SgProject ([pscustomobject]@{}) $entry)
        if (($script:openCalls -join '|') -ne 'ipc:open|stop-listener|stop-browser|wait:8|remove-artifacts|start:C:\workspace\app:3010:True') { throw 'Explicit open did not promote the headless Flutter session through proven owned-process extinction.' }

        $script:openCalls=@()
        $visibleEntry=[pscustomobject]@{kind='flutter-web';status='running';port=3010;path='C:\workspace\app';flutterHeadless=$false;flutterDevice='chrome'}
        $sameVisibleEntry=Open-SgProject ([pscustomobject]@{}) $visibleEntry
        if(-not[object]::ReferenceEquals($sameVisibleEntry,$visibleEntry)-or$script:openCalls.Count-ne0){throw 'Open restarted or duplicated an already-visible managed Flutter session.'}
        $script:openCalls=@();$script:clock=[datetime]'2026-08-17T10:00:00Z'
        function Test-SgProcessIdentity { $true }
        function Get-Date { $script:clock=$script:clock.AddSeconds(9);$script:clock }
        try{[void](Open-SgProject ([pscustomobject]@{}) $entry);throw 'Slow supervisor open was accepted.'}catch{if($_.Exception.Message -eq 'Slow supervisor open was accepted.'){throw}}
        if(@($script:openCalls|Where-Object{$_ -like 'start:*'}).Count -ne 0){throw 'Open relaunched visible Flutter before proving supervisor extinction.'}
        function Get-Date { Microsoft.PowerShell.Utility\Get-Date }

        $ipcRoot=Join-Path ([IO.Path]::GetTempPath()) ("sg-ipc-timeout-{0}" -f [guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $ipcRoot,(Join-Path $ipcRoot 'commands'),(Join-Path $ipcRoot 'responses') -Force|Out-Null
        try{Protect-SgOwnerOnlyPath $ipcRoot;Protect-SgOwnerOnlyPath (Join-Path $ipcRoot 'commands');Protect-SgOwnerOnlyPath (Join-Path $ipcRoot 'responses');$tokenPath=Join-Path $ipcRoot 'token';[IO.File]::WriteAllText($tokenPath,('a'*64));Protect-SgOwnerOnlyPath $tokenPath;$ipcEntry=[pscustomobject]@{flutterLaunchDirectory=$ipcRoot;flutterTokenPath=$tokenPath};try{[void](Invoke-SgFlutterSupervisorCommand $ipcEntry reload 0);throw 'IPC timeout was accepted.'}catch{if($_.Exception.Message -eq 'IPC timeout was accepted.'){throw}};if(@(Get-ChildItem (Join-Path $ipcRoot 'commands') -File).Count-ne0){throw 'Timed-out IPC command file was left published.'}}finally{Remove-Item -LiteralPath $ipcRoot -Recurse -Force -ErrorAction SilentlyContinue}
        $reloadRoot=Join-Path ([IO.Path]::GetTempPath()) ("sg-project-reload-{0}" -f [guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $reloadRoot -Force|Out-Null
        try{
            $reloadPath=Join-Path $reloadRoot 'app';New-Item -ItemType Directory -Path $reloadPath -Force|Out-Null
            [IO.File]::WriteAllText((Join-Path $reloadRoot 'state.json'),'{"status":"running","ready":true,"appId":"app-live","daemonPid":77}')
            $script:reloadEntry=[pscustomobject]@{name='app';path=$reloadPath;kind='flutter-web';status='running';pid=7;flutterAppId='app-live';flutterDaemonPid=77;flutterMode='debug';flutterLaunchDirectory=$reloadRoot;flutterTokenPath=(Join-Path $reloadRoot 'token')}
            function Reconcile-SgRegistry{[pscustomobject]@{projects=@($script:reloadEntry)}}
            function Test-SgProcessIdentity{$true}
            $script:reloadCalls=0
            function Invoke-SgFlutterSupervisorCommand{$script:reloadCalls++;[pscustomobject]@{ok=$true;method='reload'}}
            $reloadResult=Invoke-SgFlutterProjectReload ([pscustomobject]@{}) $reloadPath 1
            if($reloadResult.Status-ne'succeeded'-or$reloadResult.Name-ne'app'-or$script:reloadCalls-ne1){throw 'Ready managed Flutter reload did not use the existing IPC exactly once.'}
            $script:reloadEntry.status='starting';$beforeCalls=$script:reloadCalls;$unavailable=Invoke-SgFlutterProjectReload ([pscustomobject]@{}) $reloadPath 1
            if($unavailable.Status-ne'unavailable'-or$script:reloadCalls-ne$beforeCalls){throw 'Reload during startup touched IPC or was not classified unavailable.'}
            $script:reloadEntry.status='running';$script:reloadEntry.flutterAppId='stale-app';$stale=Invoke-SgFlutterProjectReload ([pscustomobject]@{}) $reloadPath 1
            if($stale.Status-ne'unavailable'-or$script:reloadCalls-ne$beforeCalls){throw 'Stale Flutter appId was allowed to reload.'}
            $script:reloadEntry.flutterAppId='app-live';$script:reloadEntry.flutterMode='profile';$profile=Invoke-SgFlutterProjectReload ([pscustomobject]@{}) $reloadPath 1
            if($profile.Status-ne'unavailable'-or$profile.Reason-notmatch'profile'-or$script:reloadCalls-ne$beforeCalls){throw 'Profile reload reached IPC or was not refused.'}
            $script:reloadEntry.flutterMode='debug';function Invoke-SgFlutterSupervisorCommand{throw 'Flutter supervisor reload command timed out.'};$failedReload=Invoke-SgFlutterProjectReload ([pscustomobject]@{}) $reloadPath 1
            if($failedReload.Status-ne'failed'-or$failedReload.Reason-notmatch'timed out'){throw 'Reload IPC timeout was not classified as failed.'}
        }finally{Remove-Item -LiteralPath $reloadRoot -Recurse -Force -ErrorAction SilentlyContinue}
    }
    $source = Get-Content -LiteralPath $modulePath -Raw
    foreach($expected in @('Invoke-CimMethod -ClassName Win32_Process -MethodName Create','-RedirectStandardOutput','-RedirectStandardError','-PassThru -Wait -WindowStyle Hidden','ShowWindow=[uint16]0')){if(-not$source.Contains($expected)){throw 'Managed detached launches must redirect logs and hide the process window.'}}
    $supervisorSource = Get-Content -LiteralPath (Join-Path (Split-Path $modulePath) 'ShipGlows.FlutterSupervisor.ps1') -Raw
    foreach ($expected in @('''run'',''--machine''','''-d'',$Device','if ($Mode -eq ''profile'') { $arguments+=''--profile'' }','--web-run-headless','--web-hostname','--web-port','--dart-define-from-file=','app.restart')) { if (-not $supervisorSource.Contains($expected)) { throw "Flutter supervisor launch contract is missing: $expected" } }
    Write-Host 'Windows DevServer Flutter background launch: OK'
} finally { Remove-Module ShipGlows.DevServer -Force -ErrorAction SilentlyContinue }
