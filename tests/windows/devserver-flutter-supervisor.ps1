$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$supervisorPath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\cli\windows\ShipGlows.FlutterSupervisor.ps1'))
. $supervisorPath -TestMode
$testPowerShell = ''
foreach ($executableName in @('pwsh.exe','powershell.exe')) {
    $candidate = Join-Path $PSHOME $executableName
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { $testPowerShell = $candidate; break }
}
if (-not $testPowerShell) { throw 'The active PowerShell executable could not be resolved for stream-pump fixtures.' }

$flutterRoot='C:\validated flutter';$packageConfig=Join-Path $flutterRoot 'packages\flutter_tools\.dart_tool\package_config.json';$snapshot=Join-Path $flutterRoot 'bin\cache\flutter_tools.snapshot'
$hostArgs=@(New-SgFlutterHostArguments $flutterRoot $snapshot @('run','--machine'))
if($hostArgs[0] -cne "--packages=$packageConfig" -or $hostArgs[1] -cne $snapshot){throw 'Direct Flutter host argv does not match flutter.bat bootstrap requirements.'}
$headlessRunArgs=@(New-SgFlutterRunArguments 'chrome' 3010 'C:\managed chrome profile' $false)
foreach($expected in @('run','--machine','-d','chrome','--web-hostname','127.0.0.1','--web-port','3010','--web-run-headless','--web-browser-flag=--user-data-dir=C:\managed chrome profile')){if($expected-notin$headlessRunArgs){throw "Background Flutter launch is missing: $expected"}}
$visibleRunArgs=@(New-SgFlutterRunArguments 'chrome' 3010 'C:\managed chrome profile' $true)
if('--web-run-headless'-in$visibleRunArgs){throw 'Visible Flutter launch still requests a headless browser.'}
foreach($expected in @('run','--machine','-d','chrome','--web-hostname','127.0.0.1','--web-port','3010','--web-browser-flag=--user-data-dir=C:\managed chrome profile')){if($expected-notin$visibleRunArgs){throw "Visible Flutter launch is missing: $expected"}}
if(@($visibleRunArgs|Where-Object{$_-match'localhost'}).Count-ne0){throw 'Visible Flutter launch advertised localhost instead of 127.0.0.1.'}
$webServerRunArgs=@(New-SgFlutterRunArguments 'web-server' 3010 '' $false)
$profileRunArgs=@(New-SgFlutterRunArguments 'windows' 0 '' $false 'profile')
if('--profile'-notin$profileRunArgs-or'--release'-in$profileRunArgs-or$profileRunArgs[1]-cne'--machine'){throw 'Profile Flutter launch must add --profile after --machine and never --release.'}
if('--profile'-in$webServerRunArgs-or'--profile'-in(@(New-SgFlutterRunArguments 'windows' 0 '' $false))){throw 'Debug Flutter launch unexpectedly requested profile mode.'}
try{[void](New-SgFlutterRunArguments 'windows' 0 '' $false 'release');throw 'Release mode was accepted by the managed supervisor.'}catch{if($_.Exception.Message-eq'Release mode was accepted by the managed supervisor.'){throw}}
if('--web-run-headless'-in$webServerRunArgs-or@($webServerRunArgs|Where-Object{$_-like'--web-browser-flag=*'}).Count-ne0){throw 'Explicit web-server mode inherited Chrome-only arguments.'}
$savedLocalAppData=$env:LOCALAPPDATA;$savedChromeExecutable=$env:CHROME_EXECUTABLE;$browserFixture=Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-browser-{0}" -f [guid]::NewGuid().ToString('N'))
try {
    $env:LOCALAPPDATA=$browserFixture;$managedBrowser=Join-Path $browserFixture 'ms-playwright\chromium-1234\chrome-win64\chrome.exe';New-Item -ItemType Directory -Path (Split-Path $managedBrowser -Parent) -Force|Out-Null;New-Item -ItemType File -Path $managedBrowser -Force|Out-Null;$env:CHROME_EXECUTABLE=$managedBrowser
    if((Resolve-SgFlutterChromeExecutable 'chrome')-cne[IO.Path]::GetFullPath($managedBrowser)){throw 'Flutter supervisor did not resolve the managed Playwright Chromium executable.'}
    $env:CHROME_EXECUTABLE='';if((Resolve-SgFlutterChromeExecutable 'chrome' $managedBrowser)-cne[IO.Path]::GetFullPath($managedBrowser)){throw 'Flutter supervisor did not recover persisted Chromium for a stale parent process.'};$env:CHROME_EXECUTABLE=$managedBrowser
    $externalBrowser=Join-Path $browserFixture 'external\chrome.exe';New-Item -ItemType Directory -Path (Split-Path $externalBrowser -Parent) -Force|Out-Null;New-Item -ItemType File -Path $externalBrowser -Force|Out-Null;$env:CHROME_EXECUTABLE=$externalBrowser
    try{[void](Resolve-SgFlutterChromeExecutable 'chrome');throw 'Flutter supervisor accepted a browser outside the managed Playwright runtime.'}catch{if($_.Exception.Message-eq'Flutter supervisor accepted a browser outside the managed Playwright runtime.'){throw}}
    if((Resolve-SgFlutterChromeExecutable 'web-server')-ne''){throw 'Flutter web-server mode unexpectedly required Chromium.'}
} finally {$env:LOCALAPPDATA=$savedLocalAppData;$env:CHROME_EXECUTABLE=$savedChromeExecutable;Remove-Item -LiteralPath $browserFixture -Recurse -Force -ErrorAction SilentlyContinue}
$fixture=New-Object Diagnostics.Process;$fixture.StartInfo.FileName=$testPowerShell;$fixture.StartInfo.Arguments='-NoProfile -Command "[Console]::Out.WriteLine(''machine-line''); [Console]::Error.WriteLine(''error-line'')"';$fixture.StartInfo.UseShellExecute=$false;$fixture.StartInfo.RedirectStandardOutput=$true;$fixture.StartInfo.RedirectStandardError=$true
try{[void]$fixture.Start();$pump=New-SgFlutterStreamPump $fixture;$outQueue=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$errQueue=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$deadline=(Get-Date).AddSeconds(5);do{Pump-SgFlutterStreams $pump $outQueue $errQueue;if(-not$outQueue.IsEmpty-and-not$errQueue.IsEmpty){break};Start-Sleep -Milliseconds 20}while((Get-Date)-lt$deadline);$line=$null;if(-not$outQueue.TryDequeue([ref]$line)-or$line-ne'machine-line'){throw 'PS5.1 stream pump did not receive stdout.'};if(-not$errQueue.TryDequeue([ref]$line)-or$line-ne'error-line'){throw 'PS5.1 stream pump did not receive stderr.'}}finally{try{if(-not$fixture.HasExited){$fixture.Kill()}}catch [InvalidOperationException]{};$fixture.Dispose()}
$eofPayload=Join-Path ([IO.Path]::GetTempPath()) ("sg-eof-{0}.txt" -f [guid]::NewGuid().ToString('N'));[IO.File]::WriteAllText($eofPayload,'{"id":77,"result":{}}')
$eof=New-Object Diagnostics.Process;$eof.StartInfo.FileName=(Join-Path $env:SystemRoot 'System32\cmd.exe');$eof.StartInfo.Arguments="/d /c type `"$eofPayload`"";$eof.StartInfo.UseShellExecute=$false;$eof.StartInfo.RedirectStandardOutput=$true;$eof.StartInfo.RedirectStandardError=$true
try{[void]$eof.Start();$pump=New-SgFlutterStreamPump $eof;$oq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$eq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$eof.WaitForExit();if(-not(Drain-SgFlutterStreams $pump $oq $eq 2)){throw 'EOF stream drain did not complete.'};$line=$null;$state=New-SgFlutterProtocolState;if(-not$oq.TryDequeue([ref]$line)){throw 'Final stdout line was lost at EOF.'};Update-SgFlutterProtocolState $state $line;if($state.LastResponseId-ne77-or-not$state.LastResponseOk){throw 'Correlated Flutter response immediately before EOF was lost.'}}finally{if(-not$eof.HasExited){$eof.Kill()};$eof.Dispose();Remove-Item -LiteralPath $eofPayload -Force -ErrorAction SilentlyContinue}

$bulkScript=Join-Path ([IO.Path]::GetTempPath()) ("sg-bulk-{0}.ps1" -f [guid]::NewGuid().ToString('N'));[IO.File]::WriteAllText($bulkScript,'for($i=0;$i -lt 1200;$i++){[Console]::Out.WriteLine("o$i");[Console]::Error.WriteLine("e$i")}')
$bulk=New-Object Diagnostics.Process;$bulk.StartInfo.FileName=$testPowerShell;$bulk.StartInfo.Arguments="-NoProfile -File `"$bulkScript`"";$bulk.StartInfo.UseShellExecute=$false;$bulk.StartInfo.RedirectStandardOutput=$true;$bulk.StartInfo.RedirectStandardError=$true
try{[void]$bulk.Start();$pump=New-SgFlutterStreamPump $bulk;$oq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$eq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$deadline=(Get-Date).AddSeconds(10);while(-not$bulk.HasExited-and(Get-Date)-lt$deadline){Pump-SgFlutterStreams $pump $oq $eq;Start-Sleep -Milliseconds 5};if(-not$bulk.HasExited){throw 'Bulk fixture did not exit.'};if(-not(Drain-SgFlutterStreams $pump $oq $eq 5)-or$oq.Count-ne1200-or$eq.Count-ne1200){throw 'EOF drain lost a backlog larger than 1000 lines.'}}finally{if(-not$bulk.HasExited){$bulk.Kill();$bulk.WaitForExit()};$bulk.Dispose();Remove-Item -LiteralPath $bulkScript -Force -ErrorAction SilentlyContinue}
$killScript=Join-Path ([IO.Path]::GetTempPath()) ("sg-kill-{0}.ps1" -f [guid]::NewGuid().ToString('N'));[IO.File]::WriteAllText($killScript,'param([string]$EventName);for($i=0;$i -lt 100;$i++){[Console]::Out.WriteLine("k$i")};$signal=[Threading.EventWaitHandle]::OpenExisting($EventName);try{[void]$signal.Set()}finally{$signal.Dispose()};Start-Sleep 30')
$killEventName="Local\ShipGlowsDrain-$([guid]::NewGuid().ToString('N'))";$createdNew=$false;$killReady=New-Object Threading.EventWaitHandle($false,[Threading.EventResetMode]::ManualReset,$killEventName,[ref]$createdNew)
$killed=New-Object Diagnostics.Process;$killed.StartInfo.FileName=$testPowerShell;$killed.StartInfo.Arguments="-NoProfile -File `"$killScript`"";$killed.StartInfo.UseShellExecute=$false;$killed.StartInfo.RedirectStandardOutput=$true;$killed.StartInfo.RedirectStandardError=$true
$killed.StartInfo.Arguments="-NoProfile -File `"$killScript`" $killEventName"
try{[void]$killed.Start();$pump=New-SgFlutterStreamPump $killed;$oq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$eq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';if(-not$killReady.WaitOne([TimeSpan]::FromSeconds(10))){throw 'Post-kill fixture did not finish writing before termination.'};$killed.Kill();$killed.WaitForExit();if(-not(Drain-SgFlutterStreams $pump $oq $eq 5)-or-not$pump.OutputEnded-or-not$pump.ErrorEnded-or$oq.Count-ne100){throw 'Post-kill drain lost buffered stdout or stream completion.'}}finally{if(-not$killed.HasExited){$killed.Kill();$killed.WaitForExit()};$killed.Dispose();$killReady.Dispose();Remove-Item -LiteralPath $killScript -Force -ErrorAction SilentlyContinue}

$continuousScript=Join-Path ([IO.Path]::GetTempPath()) ("sg-continuous-{0}.ps1" -f [guid]::NewGuid().ToString('N'));[IO.File]::WriteAllText($continuousScript,'while($true){[Console]::Out.WriteLine("o");[Console]::Error.WriteLine("e")}')
$continuous=New-Object Diagnostics.Process;$continuous.StartInfo.FileName=$testPowerShell;$continuous.StartInfo.Arguments="-NoProfile -File `"$continuousScript`"";$continuous.StartInfo.UseShellExecute=$false;$continuous.StartInfo.RedirectStandardOutput=$true;$continuous.StartInfo.RedirectStandardError=$true
try{[void]$continuous.Start();$pump=New-SgFlutterStreamPump $continuous;$oq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$eq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';Start-Sleep -Milliseconds 300;$clock=[Diagnostics.Stopwatch]::StartNew();Pump-SgFlutterStreams $pump $oq $eq 64;$clock.Stop();if($clock.ElapsedMilliseconds-gt1000-or($oq.Count+$eq.Count)-gt64){throw 'Continuous producer made the stream pump unbounded.'}}finally{if(-not$continuous.HasExited){$continuous.Kill();$continuous.WaitForExit()};$continuous.Dispose();Remove-Item -LiteralPath $continuousScript -Force -ErrorAction SilentlyContinue}

Assert-SgFlutterSafeValue 'C:\workspace with space\app' 'project path'
foreach ($unsafe in @("bad`npath",'bad"path',[string]([char]0))) {
    try { Assert-SgFlutterSafeValue $unsafe 'test'; throw 'Unsafe supervisor value was accepted.' } catch { if ($_.Exception.Message -eq 'Unsafe supervisor value was accepted.') { throw } }
}

$token = '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef'
$machineRequest=New-SgFlutterMachineRequestJson 88 'app.restart' 'app-watch'
if(-not$machineRequest.StartsWith('[')-or-not$machineRequest.EndsWith(']')){throw 'Flutter machine request was not serialized as a top-level JSON array.'}
$parsedMachineRequest=$machineRequest.Substring(1,$machineRequest.Length-2)|ConvertFrom-Json
if($parsedMachineRequest.method-ne'app.restart'){throw 'Flutter machine request array schema is invalid.'}
$valid = ConvertFrom-SgFlutterCommandJson '{"token":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","id":"cmd-1","method":"reload"}' $token
if ($valid.Method -ne 'reload' -or $valid.Id -ne 'cmd-1') { throw 'Valid authenticated reload command was rejected.' }
foreach ($json in @(
    '{"token":"wrong","id":"cmd-1","method":"reload"}',
    '{"token":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","id":"../escape","method":"reload"}',
    '{"token":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","id":"cmd-1","method":"status"}',
    '{"token":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","id":"cmd-1","method":"reload","extra":true}',
    '{"token":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","id":1,"method":"reload"}',
    '{broken'
)) {
    try { [void](ConvertFrom-SgFlutterCommandJson $json $token); throw 'Malformed supervisor command was accepted.' } catch { if ($_.Exception.Message -eq 'Malformed supervisor command was accepted.') { throw } }
}

$aclFixture = Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-acl-{0}" -f [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $aclFixture -Force | Out-Null
    Protect-SgFlutterOwnerOnlyPath $aclFixture
    if (-not (Test-SgFlutterOwnerOnlyPath $aclFixture)) { throw 'Supervisor launch directory ACL is not explicit owner-only.' }
    $tokenFile = Join-Path $aclFixture 'token'; [IO.File]::WriteAllText($tokenFile,$token)
    Protect-SgFlutterOwnerOnlyPath $tokenFile
    if (-not (Test-SgFlutterOwnerOnlyPath $tokenFile)) { throw 'Supervisor token ACL is not explicit owner-only.' }
} finally { Remove-Item -LiteralPath $aclFixture -Recurse -Force -ErrorAction SilentlyContinue }
$reparseRoot = Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-reparse-{0}" -f [guid]::NewGuid().ToString('N'))
try {
    $target=Join-Path $reparseRoot 'target';$link=Join-Path $reparseRoot 'link';New-Item -ItemType Directory -Path $target -Force|Out-Null
    & cmd.exe /d /c "mklink /J `"$link`" `"$target`"" | Out-Null
    if($LASTEXITCODE -eq 0){try{Assert-SgFlutterNoReparsePath $link;throw 'Reparse launch path was accepted.'}catch{if($_.Exception.Message -eq 'Reparse launch path was accepted.'){throw}}}
} finally { if(Test-Path -LiteralPath $link){& cmd.exe /d /c "rmdir `"$link`""|Out-Null};Remove-Item -LiteralPath $reparseRoot -Recurse -Force -ErrorAction SilentlyContinue }
try { [void](ConvertFrom-SgFlutterCommandJson ('x' * 65537) $token); throw 'Oversized supervisor command was accepted.' } catch { if ($_.Exception.Message -eq 'Oversized supervisor command was accepted.') { throw } }

$clock = [datetime]'2026-08-17T10:00:00Z'
$debounce = New-SgFlutterDebounceState
Register-SgFlutterChange $debounce $clock
if (Test-SgFlutterDebounceReady $debounce $clock) { throw 'Reload debounce fired immediately.' }
Register-SgFlutterChange $debounce $clock.AddMilliseconds(300)
if (Test-SgFlutterDebounceReady $debounce $clock.AddMilliseconds(700)) { throw 'Reload debounce ignored the most recent change.' }
if (-not (Test-SgFlutterDebounceReady $debounce $clock.AddMilliseconds(850))) { throw 'Reload debounce did not fire after the quiet period.' }
Complete-SgFlutterDebounce $debounce
if (Test-SgFlutterDebounceReady $debounce $clock.AddSeconds(2)) { throw 'Completed debounce fired twice.' }

$watchRoot=Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-watch-{0}" -f [guid]::NewGuid().ToString('N'));$watcher=$null
try {
    $nested=Join-Path $watchRoot 'nested';New-Item -ItemType Directory -Path $nested -Force|Out-Null
    $watcher=New-SgFlutterChangeWatcher $watchRoot
    $watchState=New-SgFlutterDebounceState
    $dartFile=Join-Path $nested 'main.dart';[IO.File]::WriteAllText($dartFile,'void main() {}')
    $deadline=(Get-Date).AddSeconds(3);do{$detected=Pump-SgFlutterChanges $watcher $watchState 32;if($detected-gt0){break};Start-Sleep -Milliseconds 20}while((Get-Date)-lt$deadline)
    if($detected-lt1-or-not$watchState.Pending){throw 'Synchronous Flutter watcher did not detect a nested Dart change.'}
    1..20|ForEach-Object{[IO.File]::WriteAllText((Join-Path $nested ("f$_.dart")),'void f() {}')};Start-Sleep -Milliseconds 300 # change events arrive asynchronously
    $floodClock=[Diagnostics.Stopwatch]::StartNew();$count=Pump-SgFlutterChanges $watcher $watchState 8;$floodClock.Stop()
    if($count-ne8-or$floodClock.ElapsedMilliseconds-gt1000){throw 'Flutter watcher pump was not bounded and fair.'}
    if(-not(Test-SgFlutterDebounceReady $watchState ([datetime]::UtcNow.AddSeconds(1)))){throw 'Detected Dart change did not become reload-ready.'}
    # The supervisor pumps every 100 ms for the whole session: an idle pump must not walk the tree.
    $bulkDir=Join-Path $watchRoot 'bulk';New-Item -ItemType Directory -Path $bulkDir -Force|Out-Null;1..1500|ForEach-Object{[IO.File]::WriteAllText((Join-Path $bulkDir ("b$_.dart")),'')}
    $settle=(Get-Date).AddSeconds(5);do{Start-Sleep -Milliseconds 200}while((Pump-SgFlutterChanges $watcher $watchState 100000)-gt0-and(Get-Date)-lt$settle)
    $idleClock=[Diagnostics.Stopwatch]::StartNew();1..20|ForEach-Object{$idle=Pump-SgFlutterChanges $watcher $watchState 64;if($idle-ne0){throw 'An idle Flutter watcher reported a change.'}};$idleClock.Stop()
    if($idleClock.Elapsed.TotalMilliseconds/20-gt10){throw ("An idle Flutter watcher pump costs {0:N1} ms: it must not walk the source tree." -f ($idleClock.Elapsed.TotalMilliseconds/20))}
    [IO.File]::WriteAllText((Join-Path $nested 'notes.txt'),'x');Start-Sleep -Milliseconds 300
    if((Pump-SgFlutterChanges $watcher $watchState 64)-ne0){throw 'A non-Dart change asked for a Flutter reload.'}
    Remove-Item -LiteralPath $bulkDir -Recurse -Force
    $deadline=(Get-Date).AddSeconds(3);do{$detected=Pump-SgFlutterChanges $watcher $watchState 64;if($detected-gt0){break};Start-Sleep -Milliseconds 20}while((Get-Date)-lt$deadline)
    if($detected-lt1){throw 'Deleting a folder of Dart files was not detected.'}
    $reloadScript=Join-Path $watchRoot 'reload-fixture.ps1';[IO.File]::WriteAllText($reloadScript,'$line=[Console]::In.ReadLine();if(-not$line.StartsWith(''['')-or-not$line.EndsWith('']'')){exit 9};$request=$line.Substring(1,$line.Length-2)|ConvertFrom-Json;if($request.method-ne''app.restart''){exit 9};[Console]::Out.WriteLine(''[{"id":88,"result":{"code":0}}]'');Start-Sleep -Milliseconds 200')
    $reload=New-Object Diagnostics.Process;$reload.StartInfo.FileName=$testPowerShell;$reload.StartInfo.Arguments="-NoProfile -File `"$reloadScript`"";$reload.StartInfo.UseShellExecute=$false;$reload.StartInfo.RedirectStandardInput=$true;$reload.StartInfo.RedirectStandardOutput=$true;$reload.StartInfo.RedirectStandardError=$true
    try{[void]$reload.Start();$reloadPump=New-SgFlutterStreamPump $reload;$roq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$req=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$reloadState=New-SgFlutterProtocolState;Send-SgFlutterMachineRequest $reload 88 'app.restart' 'app-watch';[void](Wait-SgFlutterMachineResponse $reload $reloadPump $roq $req $reloadState (Join-Path $watchRoot 'reload.log') 88 3);if($reloadState.LastResponseId-ne88-or-not$reloadState.LastResponseOk){throw 'Watcher-triggered app.restart response was not correlated.'}}finally{if(-not$reload.HasExited){$reload.Kill();$reload.WaitForExit()};$reload.Dispose()}
    $interleavedScript=Join-Path $watchRoot 'reload-interleaved-fixture.ps1';[IO.File]::WriteAllText($interleavedScript,'$line=[Console]::In.ReadLine();[Console]::Out.WriteLine(''{"id":2113052507216,"result":{}}'');[Console]::Out.WriteLine(''[{"id":88,"result":{"code":0}}]'');Start-Sleep -Milliseconds 200')
    $interleaved=New-Object Diagnostics.Process;$interleaved.StartInfo.FileName=$testPowerShell;$interleaved.StartInfo.Arguments="-NoProfile -File `"$interleavedScript`"";$interleaved.StartInfo.UseShellExecute=$false;$interleaved.StartInfo.RedirectStandardInput=$true;$interleaved.StartInfo.RedirectStandardOutput=$true;$interleaved.StartInfo.RedirectStandardError=$true
    try{[void]$interleaved.Start();$interleavedPump=New-SgFlutterStreamPump $interleaved;$ioq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$ieq=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$interleavedState=New-SgFlutterProtocolState;Send-SgFlutterMachineRequest $interleaved 88 'app.restart' 'app-watch';if(-not(Wait-SgFlutterMachineResponse $interleaved $interleavedPump $ioq $ieq $interleavedState (Join-Path $watchRoot 'reload-interleaved.log') 88 3)){throw 'Interleaved 64-bit response prevented matching request resolution.'};if($interleavedState.LastResponseId-ne88-or-not$interleavedState.LastResponseOk){throw 'Interleaved 64-bit response corrupted matching request state.'}}finally{if(-not$interleaved.HasExited){$interleaved.Kill();$interleaved.WaitForExit()};$interleaved.Dispose()}
    # The whole reload path, not only the state update: a rejected reload throws Flutter's reason, an accepted one
    # slower than Flutter's own 10 s debug service wait succeeds, and both are logged with their source.
    $reloadFixture=Join-Path $watchRoot 'reload-outcome-fixture.ps1'
    [IO.File]::WriteAllText($reloadFixture,@'
param($DelayMilliseconds,$ResultJson)
$line=[Console]::In.ReadLine();$request=$line.Substring(1,$line.Length-2)|ConvertFrom-Json
Start-Sleep -Milliseconds ([int]$DelayMilliseconds)
[Console]::Out.WriteLine('[{"id":'+$request.id+',"result":'+[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ResultJson))+'}]')
Start-Sleep -Milliseconds 200
'@)
    $reloadLog=Join-Path $watchRoot 'flutter.reload.log'
    function Invoke-ReloadOutcomeFixture([int]$Id,[string]$Source,[int]$DelayMilliseconds,[string]$ResultJson,[switch]$FullRestart){
        $child=New-Object Diagnostics.Process;$child.StartInfo.FileName=$testPowerShell;$encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ResultJson));$child.StartInfo.Arguments="-NoProfile -File `"$reloadFixture`" $DelayMilliseconds $encoded";$child.StartInfo.UseShellExecute=$false;$child.StartInfo.RedirectStandardInput=$true;$child.StartInfo.RedirectStandardOutput=$true;$child.StartInfo.RedirectStandardError=$true
        try{[void]$child.Start();$childPump=New-SgFlutterStreamPump $child;$childOut=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$childErr=New-Object 'Collections.Concurrent.ConcurrentQueue[string]';$childState=New-SgFlutterProtocolState;$childState.AppId='app-watch';$childState.Ready=$true;$childState.LastError='Flutter machine response timed out.'
            $thrown=$null;try{Invoke-SgFlutterReloadRequest $child $childPump $childOut $childErr $childState (Join-Path $watchRoot 'reload.log') $reloadLog $Id $Source -FullRestart:$FullRestart}catch{$thrown=$_.Exception.Message}
            return [pscustomobject]@{State=$childState;Thrown=$thrown}
        }finally{if(-not$child.HasExited){$child.Kill();$child.WaitForExit()};$child.Dispose()}
    }
    $rejectedReload=Invoke-ReloadOutcomeFixture 201 'watcher' 0 '{"code":1,"message":"Hot reload failed:TimeoutException after 0:00:10.000000: Hot reload timed out - received 1/2 responses.\nTry performing a hot restart instead."}'
    if($rejectedReload.Thrown-notmatch'code 1'-or$rejectedReload.Thrown-notmatch'received 1/2 responses'-or$rejectedReload.Thrown-match'hot restart instead|compile errors'){throw "A rejected reload did not throw Flutter's reason: $($rejectedReload.Thrown)"}
    $slowReload=Invoke-ReloadOutcomeFixture 202 'cli' 11000 '{"code":0,"message":""}' -FullRestart
    if($slowReload.Thrown-or-not$slowReload.State.LastResponseOk){throw "A reload accepted after 11 s was reported as failed: $($slowReload.Thrown)"}
    if($slowReload.State.LastError){throw 'An accepted reload left the previous failure in LastError.'}
    $reloadRecords=@(Get-Content -LiteralPath $reloadLog|ForEach-Object{$_|ConvertFrom-Json})
    if($reloadRecords.Count-ne2){throw 'The reload log does not hold one record per request.'}
    if($reloadRecords[0].id-ne201-or$reloadRecords[0].source-ne'watcher'-or$reloadRecords[0].kind-ne'reload'-or$reloadRecords[0].outcome-ne'failed'-or$reloadRecords[0].detail-notmatch'received 1/2'-or-not$reloadRecords[0].sentAtUtc){throw 'A failed watcher reload was not logged with its source.'}
    if($reloadRecords[1].id-ne202-or$reloadRecords[1].source-ne'cli'-or$reloadRecords[1].kind-ne'restart'-or$reloadRecords[1].outcome-ne'ok'-or$reloadRecords[1].elapsedMs-lt10000){throw 'An accepted CLI restart was not logged with its source and duration.'}
    Write-SgFlutterReloadLog (Join-Path $watchRoot 'missing-directory\flutter.reload.log') 'now' 1 'cli' 'reload' 'ok' 0 ''
} finally { if($watcher){$watcher.Dispose();if(@(Get-EventSubscriber|Where-Object{$_.SourceIdentifier -like 'ShipGlowsFlutterWatch-*'}).Count-gt0){throw 'A disposed Flutter watcher left an event subscription.'}};Remove-Item -LiteralPath $watchRoot -Recurse -Force -ErrorAction SilentlyContinue }

$state = New-SgFlutterProtocolState
Update-SgFlutterProtocolState $state '{"event":"app.start","params":{"appId":"app-1"}}'
Update-SgFlutterProtocolState $state '{"event":"app.progress","params":{"appId":"app-1","finished":false}}'
if($state.Status-ne'building'-or-not$state.ProgressActive-or$state.LastEvent-ne'app.progress'){throw 'Flutter startup progress was not retained for diagnostics.'}
Update-SgFlutterProtocolState $state '{"event":"app.started","params":{"appId":"other"}}'
if ($state.Ready) { throw 'Mismatched app.started marked the supervisor ready.' }
Update-SgFlutterProtocolState $state '{"event":"app.started","params":{"appId":"app-1"}}'
if (-not $state.Ready -or $state.AppId -ne 'app-1') { throw 'Matching app.started did not mark the supervisor ready.' }
Update-SgFlutterProtocolState $state '{"id":7,"result":{"code":0,"message":"Reloaded"}}'
if ($state.LastResponseId -ne 7 -or -not $state.LastResponseOk) { throw 'Machine response correlation was not recorded.' }
Update-SgFlutterProtocolState $state '{"id":8,"error":{"code":-32000,"message":"sensitive detail"}}'
if ($state.LastResponseId -ne 8 -or $state.LastResponseOk -or $state.LastError -match 'sensitive detail') { throw 'Machine response errors were not redacted and correlated.' }
Update-SgFlutterProtocolState $state '[{"id":9,"result":{"code":1,"message":"DevFS synchronization failed"}}]'
if ($state.LastResponseId -ne 9 -or $state.LastResponseOk -or $state.LastError -notmatch 'code 1' -or $state.LastError -notmatch 'DevFS synchronization failed') { throw 'A rejected hot reload (result.code != 0) was reported as success or lost its reason.' }
Update-SgFlutterProtocolState $state '{"id":10,"result":true}'
if ($state.LastResponseId -ne 10 -or -not $state.LastResponseOk) { throw 'A boolean machine result was not accepted.' }
if ($state.LastError -notmatch 'DevFS') { throw 'A non-reload response cleared the reload failure.' }
Update-SgFlutterProtocolState $state '{"id":11,"result":{"code":0,"message":""}}'
if ($state.LastError) { throw 'An accepted reload did not clear the previous failure.' }
$startupState=New-SgFlutterProtocolState;$startupState.LastError='startup failure'
Update-SgFlutterProtocolState $startupState '{"id":12,"result":{"code":0}}'
if ($startupState.LastError -ne 'startup failure') { throw 'A response before readiness cleared a startup failure.' }
$longReason=(ConvertFrom-Json '{"code":3,"message":"\n\nleading blank line token=abc123 Bearer xyz789 Unexpected token here\nsecond line"}')
$failureText=Get-SgFlutterReloadFailureText $longReason
if ($failureText -notmatch 'code 3' -or $failureText -notmatch 'leading blank line' -or $failureText -match 'second line|abc123|xyz789' -or $failureText -notmatch 'Unexpected token here') { throw "The reload failure text was not first-line and redacted: $failureText" }
$boundedText=Get-SgFlutterReloadFailureText ([pscustomobject]@{code=1;message='x'*2000})
if ($boundedText.Length -gt 300) { throw 'The reload failure text was not bounded.' }
if ((Get-SgFlutterReloadFailureText ([pscustomobject]@{code=2})) -ne 'Flutter rejected the reload (code 2).') { throw 'A reload failure without a message lost its code.' }
$arrayState=New-SgFlutterProtocolState
Update-SgFlutterProtocolState $arrayState '[{"event":"daemon.connected","params":{"pid":4321}}]'
Update-SgFlutterProtocolState $arrayState '[{"event":"app.start","params":{"appId":"app-array"}}]'
Update-SgFlutterProtocolState $arrayState '[{"event":"app.started","params":{"appId":"app-array"}}]'
Update-SgFlutterProtocolState $arrayState '[{"id":91,"result":{"code":0}}]'
if(-not$arrayState.Ready-or$arrayState.Status-ne'running'-or$arrayState.AppId-ne'app-array'-or$arrayState.DaemonPid-ne4321-or$arrayState.LastResponseId-ne91-or-not$arrayState.LastResponseOk){throw 'Real Flutter JSON array envelopes were not flattened into protocol state.'}
Update-SgFlutterProtocolState $arrayState '{"id":2113052507216,"result":{}}'
if($arrayState.LastResponseId-isnot[long]-or$arrayState.LastResponseId-ne2113052507216L-or-not$arrayState.LastResponseOk){throw '64-bit machine response id was not preserved without Int32 overflow.'}
Update-SgFlutterProtocolState $arrayState '{"id":"dtd-1","result":{}}'
if($arrayState.LastResponseId-cne'dtd-1'-or-not$arrayState.LastResponseOk){throw 'String machine response id was not preserved.'}
Update-SgFlutterProtocolState $arrayState '{"id":2113052507217,"method":"app.progress","params":{}}'
if($arrayState.LastResponseId-cne'dtd-1'){throw 'Incoming JSON-RPC request with id overwrote LastResponseId or threw under StrictMode.'}
Update-SgFlutterProtocolState $arrayState '{"id":2113052507218}'
if($arrayState.LastResponseId-ne2113052507218L-or-not$arrayState.LastResponseOk){throw 'Machine envelope with id and no result property threw under StrictMode.'}
foreach($ambiguous in @('[[{"event":"app.started","params":{"appId":"x"}}]]','[1]','[]')){try{[void](ConvertFrom-SgFlutterMachineEnvelope $ambiguous);throw 'Ambiguous Flutter machine envelope was accepted.'}catch{if($_.Exception.Message-eq'Ambiguous Flutter machine envelope was accepted.'){throw}}}
$failedState=New-SgFlutterProtocolState
Update-SgFlutterProtocolState $failedState '{"event":"app.start","params":{"appId":"failed-app"}}'
Update-SgFlutterProtocolState $failedState '{"event":"app.stop","params":{"appId":"failed-app"}}'
if($failedState.Status-ne'error'-or$failedState.LastError-notmatch'app\.started'-or$failedState.LastEvent-ne'app.stop'){throw 'A pre-readiness app.stop did not preserve the actionable startup failure.'}

$claimRoot = Join-Path ([IO.Path]::GetTempPath()) ("sg-flutter-claim-{0}" -f [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $claimRoot -Force | Out-Null
    $published = Join-Path $claimRoot 'cmd-claim.json'
    $claimJson=[ordered]@{token=$token;id='cmd-claim';method='reload'}|ConvertTo-Json -Compress
    [IO.File]::WriteAllText($published,$claimJson)
    $claimed = Claim-SgFlutterCommandFile (Get-Item -LiteralPath $published)
    if (-not $claimed -or (Test-Path -LiteralPath $published) -or -not (Test-Path -LiteralPath $claimed)) { throw 'Supervisor did not atomically claim the published command.' }
    Remove-Item -LiteralPath $published -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path -LiteralPath $claimed)) { throw 'Client timeout cleanup removed a command already claimed by the supervisor.' }
    try { [void](ConvertFrom-SgFlutterCommandJson '{broken' $token) } catch {}
    Remove-Item -LiteralPath $claimed -Force -ErrorAction SilentlyContinue
    $next = Join-Path $claimRoot 'cmd-next.json'; [IO.File]::WriteAllText($next,$claimJson)
    if (-not (Claim-SgFlutterCommandFile (Get-Item -LiteralPath $next))) { throw 'Supervisor command loop could not claim a command after a prior processing failure.' }
} finally { Remove-Item -LiteralPath $claimRoot -Recurse -Force -ErrorAction SilentlyContinue }

# adb link losses: only up-to-down edges count, so a long outage is one loss and a recovery re-arms the count.
$script:adbReplies = [System.Collections.Generic.Queue[object]]::new()
function Invoke-SgFlutterAdb { param([string]$AdbPath,[string[]]$Arguments,[int]$TimeoutMilliseconds=5000) if ($script:adbReplies.Count -gt 0) { return $script:adbReplies.Dequeue() }; return [pscustomobject]@{ ExitCode=0; Output='tcp:3000 tcp:3000' } }
$adbOk = [pscustomobject]@{ ExitCode=0; Output='tcp:3000 tcp:3000' }
$adbDown = [pscustomobject]@{ ExitCode=1; Output='' }
$linkState = New-SgFlutterProtocolState
if ($linkState.AdbLossCount -ne 0 -or $linkState.AdbLastLossAtUtc) { throw 'A fresh protocol state already reports adb losses.' }
# ok, down (timeout), down (still down), ok, down (exit 1) = two losses.
foreach ($reply in @($adbOk, $null, $adbDown, $adbDown, $adbOk, $adbDown)) { $script:adbReplies.Enqueue($reply); Sync-SgFlutterAdbReverse 'adb.exe' 'R3C' @(3000) $linkState }
if ($linkState.AdbLossCount -ne 2) { throw "adb losses were not counted as up-to-down edges: $($linkState.AdbLossCount)" }
if ($linkState.AdbSerial -ne 'R3C' -or -not $linkState.AdbLastLossAtUtc -or -not $linkState.AdbLinkDown) { throw 'The adb loss serial, time or link state was not recorded.' }
# A device that answers with a missing reverse is not a loss: it is re-linked.
$reverseState = New-SgFlutterProtocolState
$script:adbReplies.Enqueue([pscustomobject]@{ ExitCode=0; Output='' }); $script:adbReplies.Enqueue($adbOk)
Sync-SgFlutterAdbReverse 'adb.exe' 'R3C' @(3000) $reverseState
if ($reverseState.AdbLossCount -ne 0 -or -not $reverseState.AdbReverseRestoredAtUtc) { throw 'A missing adb reverse was counted as a link loss or not restored.' }

Write-Host 'Windows Flutter supervisor protocol: OK'
