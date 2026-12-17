param(
    [switch]$TestMode,
    [string]$LaunchDirectory,
    [string]$ProjectPath,
    [string]$FlutterPath,
    [int]$Port,
    [string]$ProfilePath,
    [string]$LaunchIdentity,
    [switch]$Visible,
    [string]$Device = 'chrome',
    [string]$DartDefineFile = '',
    [ValidateSet('debug','profile')][string]$Mode = 'debug',
    # Public port of a web-server surface with API routes; the Flutter web server then listens on $Port.
    [int]$ApiProxyPort = 0,
    # Android: comma-separated PC loopback ports kept reversed onto device $Device with $AdbPath.
    [string]$AdbPath = '',
    [string]$ReversePorts = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-SgFlutterSafeValue([string]$Value, [string]$Label) {
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value.Length -gt 32768 -or $Value.IndexOf([char]0) -ge 0 -or $Value -match '[\r\n"]') { throw "Unsafe $Label." }
}

function Assert-SgFlutterNoReparsePath([string]$Path) {
    $currentPath=[IO.Path]::GetFullPath($Path)
    while($currentPath){$current=Get-Item -LiteralPath $currentPath -Force -ErrorAction Stop;if($current.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Reparse points are forbidden in Flutter supervisor paths: $Path"};$parent=Split-Path $currentPath -Parent;if(-not$parent-or$parent-eq$currentPath){break};$currentPath=$parent}
}

function Protect-SgFlutterOwnerOnlyPath([string]$Path) {
    Assert-SgFlutterNoReparsePath $Path
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl=Get-Acl -LiteralPath $Path
    $acl.SetAccessRuleProtection($true,$false)
    foreach($rule in @($acl.Access)){$acl.RemoveAccessRuleAll($rule)}
    $inheritance=if((Get-Item -LiteralPath $Path -Force).PSIsContainer){[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'}else{[Security.AccessControl.InheritanceFlags]::None}
    $rule=New-Object Security.AccessControl.FileSystemAccessRule($sid,[Security.AccessControl.FileSystemRights]::FullControl,$inheritance,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow)
    $acl.AddAccessRule($rule);Set-Acl -LiteralPath $Path -AclObject $acl
}

function Test-SgFlutterOwnerOnlyPath([string]$Path) {
    try{Assert-SgFlutterNoReparsePath $Path;$acl=Get-Acl -LiteralPath $Path;$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$allowed=@($acl.Access|Where-Object{$_.AccessControlType -eq 'Allow'});return [bool]($acl.AreAccessRulesProtected -and $allowed.Count -eq 1 -and $allowed[0].IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq $sid -and (($allowed[0].FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -eq [Security.AccessControl.FileSystemRights]::FullControl))}catch{return $false}
}

function ConvertTo-SgWindowsArgument([string]$Value) {
    Assert-SgFlutterSafeValue $Value 'process argument'
    if ($Value -notmatch '[\s\\]') { return $Value }
    $escaped = [regex]::Replace($Value, '(\\*)"', '$1$1\"')
    $escaped = [regex]::Replace($escaped, '(\\+)$', '$1$1')
    return '"' + $escaped + '"'
}

function New-SgFlutterHostArguments([string]$FlutterRoot,[string]$Snapshot,[object[]]$ToolArguments) {
    $packageConfig=Join-Path $FlutterRoot 'packages\flutter_tools\.dart_tool\package_config.json'
    return @("--packages=$packageConfig",$Snapshot)+@($ToolArguments)
}

function New-SgFlutterRunArguments([string]$Device,[int]$Port,[string]$ProfilePath,[bool]$Visible,[string]$Mode='debug') {
    if ($Device -notmatch '^[A-Za-z0-9._:-]{1,128}$') { throw 'Invalid Flutter device identifier.' }
    if ($Mode -notin @('debug','profile')) { throw 'Unsupported Flutter run mode; only debug or profile sessions are managed.' }
    $arguments=@('run','--machine')
    if ($Mode -eq 'profile') { $arguments+='--profile' }
    $arguments+=@('-d',$Device)
    if ($Device -notin @('chrome','web-server')) { return $arguments }
    if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Invalid Flutter web port.' }
    $arguments+=@('--web-hostname','127.0.0.1','--web-port',[string]$Port)
    if ($Device -eq 'chrome') {
        Assert-SgFlutterSafeValue $ProfilePath 'browser profile path'
        if (-not $Visible) { $arguments+='--web-run-headless' }
        $arguments+="--web-browser-flag=--user-data-dir=$ProfilePath"
    }
    return $arguments
}

# Doppler scope declared by the surface recipe; $null when the recipe declares NONE or no recipe exists.
function Get-SgApiDopplerScope([string]$ProjectRoot) {
    $recipePath=Join-Path $ProjectRoot '.shipglows.flutter.json'
    if(-not(Test-Path -LiteralPath $recipePath -PathType Leaf)){return $null}
    $recipe=Get-Content -LiteralPath $recipePath -Raw | ConvertFrom-Json
    if($recipe.doppler -is [string]){return $null}
    return [pscustomobject]@{Project=[string]$recipe.doppler.project;Config=[string]$recipe.doppler.config}
}

# Starts the Node API proxy on the public port. Doppler secrets come from the declared scope; the public
# Flutter defines travel in SHIPGLOWS_API_PUBLIC_ENV and are applied by the proxy after injection.
function Start-SgApiProxy([int]$ProxyPort,[int]$FlutterPort,[string]$ProjectRoot,[string]$PublicEnvironmentJson,[string]$LaunchRoot) {
    if($ProxyPort -lt 1024 -or $ProxyPort -gt 65535 -or $FlutterPort -lt 1024 -or $FlutterPort -gt 65535 -or $ProxyPort -eq $FlutterPort){throw 'Invalid API proxy port.'}
    $script=Join-Path $PSScriptRoot 'ShipGlows.ApiProxy.cjs'
    if(-not(Test-Path -LiteralPath $script -PathType Leaf)){throw 'ShipGlows API proxy is missing.'}
    $node=Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if(-not $node){throw 'Node.js is required for the local API proxy; it is not on PATH.'}
    $proxyArguments=@($script,'--listen',"127.0.0.1:$ProxyPort",'--flutter',"127.0.0.1:$FlutterPort",'--root',(Join-Path $ProjectRoot 'api'),'--log',(Join-Path $LaunchRoot 'api.log'))
    $file=$node.Source
    $scope=Get-SgApiDopplerScope $ProjectRoot
    if($scope){
        $doppler=Get-Command doppler -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if(-not $doppler){throw 'Doppler is required by the declared API scope; it is not on PATH.'}
        $file=$doppler.Source
        $proxyArguments=@('run','--project',$scope.Project,'--config',$scope.Config,'--no-fallback','--no-check-version','--',$node.Source)+$proxyArguments
    }
    $psi=New-Object Diagnostics.ProcessStartInfo
    $psi.FileName=$file; $psi.Arguments=(@($proxyArguments | ForEach-Object { ConvertTo-SgWindowsArgument ([string]$_) }) -join ' ')
    $psi.WorkingDirectory=$ProjectRoot; $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true
    $psi.EnvironmentVariables['SHIPGLOWS_API_PUBLIC_ENV']=$PublicEnvironmentJson
    $process=New-Object Diagnostics.Process; $process.StartInfo=$psi
    if(-not $process.Start()){throw 'API proxy process could not start.'}
    Start-Sleep -Milliseconds 800
    if($process.HasExited){throw "API proxy exited during startup (code $($process.ExitCode)); see $LaunchRoot."}
    return $process
}

function Resolve-SgFlutterChromeExecutable([string]$Device,[string]$UserChromeExecutable=([Environment]::GetEnvironmentVariable('CHROME_EXECUTABLE','User'))) {
    if ($Device -ne 'chrome') { return '' }
    $candidate = [string]$env:CHROME_EXECUTABLE
    if ([string]::IsNullOrWhiteSpace($candidate) -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { $candidate=$UserChromeExecutable }
    if ([string]::IsNullOrWhiteSpace($candidate) -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { throw 'ShipGlows managed Chromium is unavailable for the Flutter chrome device.' }
    $resolved = [IO.Path]::GetFullPath($candidate)
    $managedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'ms-playwright')).TrimEnd('\') + '\'
    if (-not $resolved.StartsWith($managedRoot,[StringComparison]::OrdinalIgnoreCase)) { throw 'Flutter chrome device requires the ShipGlows-managed Chromium executable.' }
    Assert-SgFlutterNoReparsePath $resolved
    return $resolved
}

function New-SgFlutterStreamPump([Diagnostics.Process]$Process) { [pscustomobject]@{Process=$Process;OutputTask=$Process.StandardOutput.ReadLineAsync();ErrorTask=$Process.StandardError.ReadLineAsync();OutputEnded=$false;ErrorEnded=$false} }
function Pump-SgFlutterStreams([object]$Pump,[Collections.Concurrent.ConcurrentQueue[string]]$OutputQueue,[Collections.Concurrent.ConcurrentQueue[string]]$ErrorQueue,[int]$MaxLines=256) {
    $remaining=[Math]::Max(1,$MaxLines)
    do{$progress=$false
        if($remaining-gt0-and-not$Pump.OutputEnded-and$Pump.OutputTask.IsCompleted){$line=$Pump.OutputTask.GetAwaiter().GetResult();if($null-eq$line){$Pump.OutputEnded=$true}else{$OutputQueue.Enqueue([string]$line);$Pump.OutputTask=$Pump.Process.StandardOutput.ReadLineAsync();$remaining--};$progress=$true}
        if($remaining-gt0-and-not$Pump.ErrorEnded-and$Pump.ErrorTask.IsCompleted){$line=$Pump.ErrorTask.GetAwaiter().GetResult();if($null-eq$line){$Pump.ErrorEnded=$true}else{$ErrorQueue.Enqueue([string]$line);$Pump.ErrorTask=$Pump.Process.StandardError.ReadLineAsync();$remaining--};$progress=$true}
    }while($progress-and$remaining-gt0)
}
function Drain-SgFlutterStreams([object]$Pump,[Collections.Concurrent.ConcurrentQueue[string]]$OutputQueue,[Collections.Concurrent.ConcurrentQueue[string]]$ErrorQueue,[int]$TimeoutSeconds=2) {
    $deadline=(Get-Date).AddSeconds([Math]::Max(0,$TimeoutSeconds));do{Pump-SgFlutterStreams $Pump $OutputQueue $ErrorQueue;if($Pump.OutputEnded-and$Pump.ErrorEnded){return $true};Start-Sleep -Milliseconds 10}while((Get-Date)-lt$deadline);return $false
}

function ConvertFrom-SgFlutterCommandJson([string]$Json, [string]$ExpectedToken) {
    if ($Json.Length -gt 65536) { throw 'Supervisor command exceeds 64 KiB.' }
    try { $command = $Json | ConvertFrom-Json -ErrorAction Stop } catch { throw 'Malformed supervisor command JSON.' }
    if (-not $command -or $command -is [array]) { throw 'Malformed supervisor command schema.' }
    $names=@($command.PSObject.Properties.Name);$unknown=@($names|Where-Object{$_ -notin @('token','id','method')});$missing=@(@('token','id','method')|Where-Object{$_ -notin $names});if($unknown.Count -gt 0 -or $missing.Count -gt 0){throw 'Malformed supervisor command schema.'}
    if ($command.token -isnot [string] -or [string]$command.token -cne $ExpectedToken) { throw 'Supervisor command authentication failed.' }
    if($command.id -isnot[string] -or $command.method -isnot[string]){throw 'Malformed supervisor command schema.'};$id = [string]$command.id
    if ($id -notmatch '^[A-Za-z0-9-]{1,64}$') { throw 'Invalid supervisor command id.' }
    $method = [string]$command.method
    if ($method -notin @('reload','restart','stop','open')) { throw 'Unsupported supervisor command method.' }
    return [pscustomobject]@{ Id=$id; Method=$method }
}

function Claim-SgFlutterCommandFile([IO.FileInfo]$CommandFile) {
    if (-not $CommandFile -or -not $CommandFile.Exists -or $CommandFile.Extension -ne '.json') { return $null }
    $claimed = "$($CommandFile.FullName).processing"
    try { Move-Item -LiteralPath $CommandFile.FullName -Destination $claimed -ErrorAction Stop; return $claimed } catch { return $null }
}

function New-SgFlutterDebounceState { [pscustomobject]@{ Pending=$false; LastChangeUtc=$null; QuietMilliseconds=500 } }
function Register-SgFlutterChange([object]$State, [datetime]$AtUtc) { $State.Pending=$true; $State.LastChangeUtc=$AtUtc.ToUniversalTime() }
function Test-SgFlutterDebounceReady([object]$State, [datetime]$AtUtc) { return [bool]($State.Pending -and $State.LastChangeUtc -and ($AtUtc.ToUniversalTime() - $State.LastChangeUtc).TotalMilliseconds -ge [int]$State.QuietMilliseconds) }
function Complete-SgFlutterDebounce([object]$State) { $State.Pending=$false; $State.LastChangeUtc=$null }

# Windows reports source changes as events: an idle session costs nothing, where
# polling lib/ every 100 ms kept a core busy. The events are queued by
# Register-ObjectEvent and read synchronously by the supervisor loop, because a
# scriptblock handler would run on a thread without a runspace.
function New-SgFlutterChangeWatcher([string]$Path) {
    $root=[IO.Path]::GetFullPath($Path);$prefix='ShipGlowsFlutterWatch-{0}-' -f [guid]::NewGuid().ToString('N')
    $fsw=[IO.FileSystemWatcher]::new($root);$fsw.IncludeSubdirectories=$true;$fsw.InternalBufferSize=65536
    $fsw.NotifyFilter=[IO.NotifyFilters]::FileName -bor [IO.NotifyFilters]::DirectoryName -bor [IO.NotifyFilters]::LastWrite -bor [IO.NotifyFilters]::Size
    $sources=@(foreach($eventName in @('Changed','Created','Deleted','Renamed','Error')){$id=$prefix+$eventName;Register-ObjectEvent -InputObject $fsw -EventName $eventName -SourceIdentifier $id|Out-Null;$id})
    $fsw.EnableRaisingEvents=$true
    $watcher=[pscustomobject]@{Root=$root;Prefix=$prefix;Sources=$sources;FileSystemWatcher=$fsw;Pending=(New-Object 'Collections.Generic.Queue[string]')}
    $watcher|Add-Member ScriptMethod Dispose {$this.FileSystemWatcher.EnableRaisingEvents=$false;foreach($id in $this.Sources){Unregister-Event -SourceIdentifier $id -ErrorAction SilentlyContinue;Get-Event -SourceIdentifier $id -ErrorAction SilentlyContinue|Remove-Event -ErrorAction SilentlyContinue};$this.FileSystemWatcher.Dispose()}
    return $watcher
}

# A Dart file counts in every change; an extensionless path is a folder that may
# have taken Dart files with it; a lost-events error counts as one change.
function Test-SgFlutterWatchedChange([object]$QueuedEvent) {
    $change=$QueuedEvent.SourceEventArgs
    if($change -is [IO.ErrorEventArgs]){return $true}
    $paths=@([string]$change.FullPath);if($change -is [IO.RenamedEventArgs]){$paths+=[string]$change.OldFullPath}
    foreach($candidate in $paths){
        $extension=[IO.Path]::GetExtension($candidate)
        if($extension -eq '.dart'){return $true}
        if($change.ChangeType -ne [IO.WatcherChangeTypes]::Changed -and -not $extension){return $true}
    }
    return $false
}

function Pump-SgFlutterChanges([object]$Watcher,[object]$DebounceState,[int]$MaxChanges=64) {
    $count=0;$limit=[Math]::Max(1,$MaxChanges)
    if($ExecutionContext.Events.ReceivedEvents.Count -eq 0 -and $Watcher.Pending.Count -eq 0){return 0}
    foreach($queued in @(Get-Event|Where-Object{$_.SourceIdentifier.StartsWith([string]$Watcher.Prefix)})){
        if(Test-SgFlutterWatchedChange $queued){$Watcher.Pending.Enqueue([string]$queued.SourceEventArgs.FullPath)}
        Remove-Event -EventIdentifier $queued.EventIdentifier -ErrorAction SilentlyContinue
    }
    while($count-lt$limit-and$Watcher.Pending.Count-gt0){[void]$Watcher.Pending.Dequeue();Register-SgFlutterChange $DebounceState ([datetime]::UtcNow);$count++}
    return $count
}

function New-SgFlutterProtocolState {
    $now=[datetime]::UtcNow.ToString('o')
    [pscustomobject]@{ Status='starting'; AppId=$null; DaemonPid=0; Ready=$false; LastError=$null; LastEvent=$null; LastProtocolError=$null; FlutterExitCode=$null; ExitReason=$null; LastResponseId=$null; LastResponseOk=$null; StartupStartedAtUtc=$now; LastProgressAtUtc=$null; ProgressActive=$false; VmServiceUri=$null; DevToolsUri=$null; DtdUri=$null; AdbReverseRestoredAtUtc=$null; AdbReverseError=$null; AdbSerial=$null; AdbLinkDown=$false; AdbLossCount=0; AdbLastLossAtUtc=$null; UpdatedAtUtc=$now }
}

# Debug endpoints are only ever loopback URIs announced by flutter run --machine; anything else is ignored.
function ConvertTo-SgFlutterLoopbackUri([object]$Params,[string]$Name,[string[]]$Schemes) {
    if(-not$Params-or-not$Params.PSObject.Properties[$Name]-or$Params.$Name-isnot[string]){return $null}
    $value=[string]$Params.$Name;if($value.Length-gt2048-or$value-match'[\s"<>]'){return $null}
    $uri=$null;if(-not[Uri]::TryCreate($value,[UriKind]::Absolute,[ref]$uri)){return $null}
    if($uri.Scheme-notin$Schemes-or$uri.Host-notin@('127.0.0.1','localhost','[::1]','::1')){return $null}
    return $value
}

function ConvertTo-SgFlutterReversePorts([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return @() }
    return @($Value -split ',' | ForEach-Object { $port=0; if (-not [int]::TryParse($_.Trim(),[ref]$port) -or $port -lt 1 -or $port -gt 65535) { throw 'Invalid adb reverse port.' }; $port })
}

function Invoke-SgFlutterAdb([string]$AdbPath, [string[]]$Arguments, [int]$TimeoutMilliseconds = 5000) {
    $psi=New-Object Diagnostics.ProcessStartInfo
    $psi.FileName=$AdbPath; $psi.Arguments=(@($Arguments | ForEach-Object { ConvertTo-SgWindowsArgument $_ }) -join ' ')
    $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true
    $process=[Diagnostics.Process]::Start($psi)
    try {
        $output=$process.StandardOutput.ReadToEndAsync(); [void]$process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutMilliseconds)) { try { $process.Kill() } catch { }; return $null }
        return [pscustomobject]@{ ExitCode=$process.ExitCode; Output=$output.GetAwaiter().GetResult() }
    } finally { $process.Dispose() }
}

# A cable replug or an adb server restart drops adb reverse, and the app then loses the local backend.
# While the session lives, missing ports are re-linked; an absent device is retried on the next pass.
# A failed or timed-out `reverse --list` means the device does not answer (an empty list exits 0), so
# no extra adb call is needed: each up-to-down edge counts as one loss, a long outage counts once.
function Sync-SgFlutterAdbReverse([string]$AdbPath, [string]$Serial, [int[]]$Ports, [object]$State) {
    $list=Invoke-SgFlutterAdb $AdbPath @('-s',$Serial,'reverse','--list')
    if (-not $list -or $list.ExitCode -ne 0) {
        if (-not $State.AdbLinkDown) { $State.AdbLinkDown=$true; $State.AdbLossCount=[int]$State.AdbLossCount+1; $State.AdbLastLossAtUtc=[datetime]::UtcNow.ToString('o'); $State.AdbSerial=$Serial }
        return
    }
    $State.AdbLinkDown=$false
    foreach ($port in $Ports) {
        if ([string]$list.Output -match "(?m)\btcp:$port\s+tcp:$port\s*$") { continue }
        $result=Invoke-SgFlutterAdb $AdbPath @('-s',$Serial,'reverse',"tcp:$port","tcp:$port")
        if ($result -and $result.ExitCode -eq 0) { $State.AdbReverseRestoredAtUtc=[datetime]::UtcNow.ToString('o'); $State.AdbReverseError=$null }
        else { $State.AdbReverseError="adb reverse tcp:$port could not be restored on $Serial." }
    }
}

function Test-SgFlutterEventApp([object]$State,[object]$Params) {
    if(-not$Params.PSObject.Properties['appId']){return $true}
    return [bool]($State.AppId-and[string]$Params.appId-ceq[string]$State.AppId)
}

function Clear-SgFlutterDebugEndpoints([object]$State) { $State.VmServiceUri=$null; $State.DevToolsUri=$null; $State.DtdUri=$null }

function ConvertFrom-SgFlutterMachineEnvelope([string]$Line) {
    if([string]::IsNullOrWhiteSpace($Line)-or$Line.Length-gt1048576){throw 'Invalid Flutter machine envelope size.'}
    $converter=Get-Command ConvertFrom-Json -CommandType Cmdlet -ErrorAction Stop
    $parsed=if($converter.Parameters.ContainsKey('NoEnumerate')){ConvertFrom-Json -InputObject $Line -NoEnumerate -ErrorAction Stop}else{$Line|ConvertFrom-Json -ErrorAction Stop}
    $items=New-Object 'Collections.Generic.List[object]';if($parsed-is[array]){foreach($value in $parsed){$items.Add($value)}}else{$items.Add($parsed)}
    if($items.Count-lt1-or$items.Count-gt64){throw 'Invalid Flutter machine envelope cardinality.'}
    foreach($item in $items){if($null-eq$item-or$item-is[array]-or$item-is[string]-or$item-is[ValueType]){throw 'Ambiguous Flutter machine envelope.'}}
    return $items.ToArray()
}

# Flutter's own reason stays in the error: a recompile failure and a stuck browser call for different fixes.
# First line only, bounded and redacted, because it reaches state.json and the CLI.
function Get-SgFlutterReloadFailureText([object]$Result) {
    $code=$Result.code -as [int];$detail=''
    if($Result.PSObject.Properties['message']-and$Result.message-is[string]){$detail=(@($Result.message -split '\r?\n'|Where-Object{-not[string]::IsNullOrWhiteSpace($_)}|Select-Object -First 1) -join '').Trim()}
    $atom='(?:"[^"]*"|''[^'']*''|[^\s,;]+)'
    $detail=[regex]::Replace($detail,'(?i)\b(token|secret|password|api[-_]?key|dart-define|authorization)\b(\s*[:=]\s*)'+$atom,'$1$2[REDACTED]')
    $detail=[regex]::Replace($detail,'(?i)\b(bearer)(\s+)'+$atom,'$1$2[REDACTED]')
    if($detail.Length-gt240){$detail=$detail.Substring(0,240)+'...'}
    if(-not$detail){return "Flutter rejected the reload (code $code)."}
    return "Flutter rejected the reload (code $code): $detail"
}

function Update-SgFlutterProtocolState([object]$State, [string]$Line) {
    if ([string]::IsNullOrWhiteSpace($Line) -or $Line.Length -gt 1048576) { return }
    try { $messages = @(ConvertFrom-SgFlutterMachineEnvelope $Line) } catch { $trimmed=$Line.TrimStart();if($trimmed.StartsWith('[{')-or$trimmed.StartsWith('{')){$State.LastProtocolError='Invalid Flutter machine protocol envelope.'};return }
    foreach ($message in $messages) {
        # app.restart reports a rejected reload (compile errors, DevFS sync, debug service timeout) as result.code != 0,
        # not as error. A later accepted reload clears the failure, so LastError always describes the latest outcome.
        if ($message.PSObject.Properties['id'] -and $null -ne $message.id) {
            $hasError=$message.PSObject.Properties['error'] -and $null -ne $message.error
            $resultProp=$message.PSObject.Properties['result']
            if(-not$hasError-and-not$resultProp-and$message.PSObject.Properties['method']){continue}
            $parsedId=[long]0
            $State.LastResponseId=if(-not($message.id -is [bool])-and[long]::TryParse([string]$message.id,[ref]$parsedId)){[long]$parsedId}else{[string]$message.id}
            $resultValue=if($resultProp){$resultProp.Value}else{$null}
            $State.LastResponseOk=-not $hasError;if(-not$State.LastResponseOk){$State.LastError='Flutter machine request failed.'}elseif($null-ne$resultValue-and$resultValue-isnot[array]-and$resultValue.PSObject.Properties['code']){if(($resultValue.code -as [int])-ne0){$State.LastResponseOk=$false;$State.LastError=Get-SgFlutterReloadFailureText $resultValue}elseif($State.Ready){$State.LastError=$null}};continue
        }
        if (-not $message.PSObject.Properties['event'] -or -not $message.PSObject.Properties['params']) { continue }
        $params = $message.params
        $State.LastEvent=[string]$message.event
        switch ($State.LastEvent) {
            'daemon.connected' { if ($params.pid -as [int]) { $State.DaemonPid=[int]$params.pid } }
            'app.start' { if ([string]$params.appId -match '^[A-Za-z0-9._-]{1,256}$') { $State.AppId=[string]$params.appId; $State.Status='starting'; $State.ProgressActive=$false } }
            'app.progress' { if(-not$State.Ready-and$State.AppId-and$params.PSObject.Properties['appId']-and[string]$params.appId-ceq[string]$State.AppId-and$params.PSObject.Properties['finished']-and$params.finished-is[bool]){$State.LastProgressAtUtc=[datetime]::UtcNow.ToString('o');$State.ProgressActive=-not[bool]$params.finished;$State.Status=if($State.ProgressActive){'building'}else{'starting'}} }
            'app.started' { if ($State.AppId -and [string]$params.appId -ceq [string]$State.AppId) { $State.Ready=$true; $State.ProgressActive=$false; $State.Status='running'; $State.LastError=$null } }
            'app.debugPort' { if ($State.AppId -and (Test-SgFlutterEventApp $State $params)) { $uri=ConvertTo-SgFlutterLoopbackUri $params 'wsUri' @('ws','wss'); if ($uri) { $State.VmServiceUri=$uri } } }
            'app.devTools' { if (Test-SgFlutterEventApp $State $params) { $uri=ConvertTo-SgFlutterLoopbackUri $params 'uri' @('http','https'); if ($uri) { $State.DevToolsUri=$uri } } }
            'app.dtd' { if (Test-SgFlutterEventApp $State $params) { $uri=ConvertTo-SgFlutterLoopbackUri $params 'uri' @('ws','wss'); if ($uri) { $State.DtdUri=$uri } } }
            'app.stop' { if ($State.AppId -and [string]$params.appId -ceq [string]$State.AppId) { Clear-SgFlutterDebugEndpoints $State;$wasReady=[bool]$State.Ready;$State.Ready=$false;$State.ProgressActive=$false;$State.Status='stopped';if($params.PSObject.Properties['error']-and$params.error){$State.Status='error';$State.LastError='Flutter reported an application error.'}elseif(-not$wasReady){$State.Status='error';$State.LastError='Flutter application stopped before app.started.'} } }
        }
    }
    $State.UpdatedAtUtc=[datetime]::UtcNow.ToString('o')
}

function Test-SgFlutterSharingViolation([Exception]$Exception) {
    for($current=$Exception;$current;$current=$current.InnerException){
        if($current-is[IO.IOException]){$win32Code=$current.HResult-band 0xffff;return $win32Code-in@(32,33)}
    }
    return $false
}

function Write-SgFlutterJsonAtomic([string]$Path, [object]$Value, [int]$RetryTimeoutMilliseconds = 2000, [int]$RetryDelayMilliseconds = 25) {
    $json = $Value | ConvertTo-Json -Depth 8 -Compress
    $temp = "$Path.$([guid]::NewGuid().ToString('N')).tmp"
    $backup="$Path.$([guid]::NewGuid().ToString('N')).bak"
    try{
        [IO.File]::WriteAllText($temp,$json,(New-Object Text.UTF8Encoding($false)))
        $deadline=[datetime]::UtcNow.AddMilliseconds([Math]::Max(0,$RetryTimeoutMilliseconds))
        while($true){
            try{
                if([IO.File]::Exists($Path)){[IO.File]::Replace($temp,$Path,$backup)}else{try{[IO.File]::Move($temp,$Path)}catch [IO.IOException]{if(-not[IO.File]::Exists($Path)){throw};[IO.File]::Replace($temp,$Path,$backup)}}
                $temp=$null
                break
            }catch{
                if(-not(Test-SgFlutterSharingViolation $_.Exception)-or[datetime]::UtcNow-ge$deadline){throw}
                Start-Sleep -Milliseconds ([Math]::Max(1,$RetryDelayMilliseconds))
            }
        }
    }finally{if($temp-and[IO.File]::Exists($temp)){[IO.File]::Delete($temp)};if([IO.File]::Exists($backup)){[IO.File]::Delete($backup)}}
}

# FullRestart turns app.restart into a hot restart: app state is rebuilt from main(), which
# picks up route tables and other initializers a hot reload keeps, without a new build.
function New-SgFlutterMachineRequestJson([long]$Id, [string]$Method, [string]$AppId, [switch]$FullRestart) {
    $params = [ordered]@{appId=$AppId}
    if ($Method -eq 'app.restart') { $params.fullRestart=[bool]$FullRestart; $params.pause=$false; $params.reason=$(if($FullRestart){'ShipGlows hot restart'}else{'ShipGlows source change'}); $params.debounce=$true }
    $message=[ordered]@{id=$Id;method=$Method;params=$params}
    return ConvertTo-Json -InputObject @($message) -Depth 5 -Compress
}

function Send-SgFlutterMachineRequest([Diagnostics.Process]$Process, [long]$Id, [string]$Method, [string]$AppId, [switch]$FullRestart) {
    $request = New-SgFlutterMachineRequestJson $Id $Method $AppId -FullRestart:$FullRestart
    $Process.StandardInput.WriteLine($request)
    $Process.StandardInput.Flush()
}

function Wait-SgFlutterMachineResponse([Diagnostics.Process]$Process,[object]$Pump,[Collections.Concurrent.ConcurrentQueue[string]]$Queue,[Collections.Concurrent.ConcurrentQueue[string]]$ErrorQueue,[object]$State,[string]$LogPath,[long]$RequestId,[int]$TimeoutSeconds=10) {
    $deadline=(Get-Date).AddSeconds($TimeoutSeconds);$line=$null
    while((Get-Date)-lt $deadline){Pump-SgFlutterStreams $Pump $Queue $ErrorQueue;if($Process.HasExited){[void](Drain-SgFlutterStreams $Pump $Queue $ErrorQueue 1)};while($Queue.TryDequeue([ref]$line)){[IO.File]::AppendAllText($LogPath,$line+[Environment]::NewLine);Update-SgFlutterProtocolState $State $line;if($State.LastResponseId -eq $RequestId){if(-not$State.LastResponseOk){throw $(if($State.LastError){[string]$State.LastError}else{'Flutter machine request failed.'})};return $true}};if($Process.HasExited){throw 'Flutter exited while waiting for a machine response.'};Start-Sleep -Milliseconds 50}
    throw 'Flutter machine response timed out.'
}

# flutter.stdout.log carries no time and no request origin: this log ties each reload id to its source.
# Diagnostics must never fail the reload they describe.
function Write-SgFlutterReloadLog([string]$Path,[string]$SentAtUtc,[long]$RequestId,[string]$Source,[string]$Kind,[string]$Outcome,[long]$ElapsedMilliseconds,[string]$Detail) {
    try{$record=[ordered]@{sentAtUtc=$SentAtUtc;id=$RequestId;source=$Source;kind=$Kind;outcome=$Outcome;elapsedMs=$ElapsedMilliseconds;detail=$Detail};[IO.File]::AppendAllText($Path,(ConvertTo-Json -InputObject $record -Compress)+[Environment]::NewLine)}catch{}
}

# Flutter's debug service alone waits 10 s before reporting a stuck browser, on top of the recompile,
# so the response wait must outlast it or a slow reload that succeeds is reported as failed.
function Invoke-SgFlutterReloadRequest([Diagnostics.Process]$Process,[object]$Pump,[Collections.Concurrent.ConcurrentQueue[string]]$Queue,[Collections.Concurrent.ConcurrentQueue[string]]$ErrorQueue,[object]$State,[string]$LogPath,[string]$ReloadLogPath,[long]$RequestId,[string]$Source,[switch]$FullRestart,[int]$TimeoutSeconds=30) {
    $sentAtUtc=[datetime]::UtcNow.ToString('o');$clock=[Diagnostics.Stopwatch]::StartNew();$outcome='failed';$detail=''
    try{
        Send-SgFlutterMachineRequest $Process $RequestId 'app.restart' $State.AppId -FullRestart:$FullRestart
        [void](Wait-SgFlutterMachineResponse $Process $Pump $Queue $ErrorQueue $State $LogPath $RequestId $TimeoutSeconds)
        $outcome='ok'
    }catch{$detail=$_.Exception.Message;throw}
    finally{Write-SgFlutterReloadLog $ReloadLogPath $sentAtUtc $RequestId $Source $(if($FullRestart){'restart'}else{'reload'}) $outcome $clock.ElapsedMilliseconds $detail}
}

function Invoke-SgFlutterSupervisor {
    foreach ($item in @(@($LaunchDirectory,'launch directory'),@($ProjectPath,'project path'),@($FlutterPath,'Flutter path'),@($LaunchIdentity,'launch identity'))) { Assert-SgFlutterSafeValue ([string]$item[0]) ([string]$item[1]) }
    if ($Device -in @('chrome','web-server') -and ($Port -lt 1024 -or $Port -gt 65535)) { throw 'Invalid Flutter web port.' }
    $reversePortList=@(ConvertTo-SgFlutterReversePorts $ReversePorts)
    if ($reversePortList.Count -gt 0) {
        Assert-SgFlutterSafeValue $AdbPath 'adb path'
        if ($Device -in @('windows','chrome','web-server') -or $Device -notmatch '^[A-Za-z0-9._:-]{1,128}$') { throw 'adb reverse requires an Android device serial.' }
        if (-not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) { throw 'adb is unavailable for the Android reverse watch.' }
    }
    $token = [string]$env:SHIPGLOWS_SUPERVISOR_TOKEN
    if ($token -notmatch '^[a-f0-9]{64}$') { throw 'Missing or invalid supervisor token.' }
    Remove-Item Env:SHIPGLOWS_SUPERVISOR_TOKEN -ErrorAction SilentlyContinue
    $publicEnvironment=[string]$env:SHIPGLOWS_API_PUBLIC_ENV; Remove-Item Env:SHIPGLOWS_API_PUBLIC_ENV -ErrorAction SilentlyContinue
    $launchRoot=[IO.Path]::GetFullPath($LaunchDirectory); $projectRoot=[IO.Path]::GetFullPath($ProjectPath)
    New-Item -ItemType Directory -Path $launchRoot -Force | Out-Null;Assert-SgFlutterNoReparsePath $launchRoot
    if(-not(Test-SgFlutterOwnerOnlyPath $launchRoot)){throw 'Flutter supervisor launch directory ACL is not owner-only.'}
    $statePath=Join-Path $launchRoot 'state.json'; $commandDir=Join-Path $launchRoot 'commands'; $responseDir=Join-Path $launchRoot 'responses'
    New-Item -ItemType Directory -Path $commandDir,$responseDir -Force | Out-Null;Protect-SgFlutterOwnerOnlyPath $commandDir;Protect-SgFlutterOwnerOnlyPath $responseDir
    $stdoutPath=Join-Path $launchRoot 'flutter.stdout.log'; $stderrPath=Join-Path $launchRoot 'flutter.stderr.log'; $reloadLogPath=Join-Path $launchRoot 'flutter.reload.log'

    $flutterRoot=Split-Path (Split-Path $FlutterPath -Parent) -Parent
    $dart=Join-Path $flutterRoot 'bin\cache\dart-sdk\bin\dart.exe'; $snapshot=Join-Path $flutterRoot 'bin\cache\flutter_tools.snapshot'
    if (-not (Test-Path -LiteralPath $dart -PathType Leaf) -or -not (Test-Path -LiteralPath $snapshot -PathType Leaf)) { throw 'Validated Flutter Dart host files are missing.' }
    $packageConfig=Join-Path $flutterRoot 'packages\flutter_tools\.dart_tool\package_config.json'
    if (-not (Test-Path -LiteralPath $packageConfig -PathType Leaf)) { throw 'Validated Flutter tool package configuration is missing.' }
    $args=@(New-SgFlutterHostArguments $flutterRoot $snapshot @(New-SgFlutterRunArguments $Device $Port $ProfilePath ([bool]$Visible) $Mode))
    if ($DartDefineFile) { Assert-SgFlutterSafeValue $DartDefineFile 'Dart define file path'; $args+="--dart-define-from-file=$DartDefineFile" }
    $psi=New-Object Diagnostics.ProcessStartInfo
    $psi.FileName=$dart; $psi.Arguments=(@($args | ForEach-Object { ConvertTo-SgWindowsArgument ([string]$_) }) -join ' '); $psi.WorkingDirectory=$projectRoot
    $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true; $psi.RedirectStandardInput=$true; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true
    $psi.EnvironmentVariables['FLUTTER_ROOT']=$flutterRoot
    $chromeExecutable=Resolve-SgFlutterChromeExecutable $Device
    if($chromeExecutable){$psi.EnvironmentVariables['CHROME_EXECUTABLE']=$chromeExecutable}
    $process=New-Object Diagnostics.Process; $process.StartInfo=$psi
    $outQueue=New-Object 'Collections.Concurrent.ConcurrentQueue[string]'; $errQueue=New-Object 'Collections.Concurrent.ConcurrentQueue[string]'
    if (-not $process.Start()) { throw 'Flutter host process could not start.' }
    $pump=New-SgFlutterStreamPump $process
    $state=New-SgFlutterProtocolState; $state | Add-Member SupervisorPid $PID; $state | Add-Member FlutterPid $process.Id; $state | Add-Member BrowserProfilePath $ProfilePath; $state | Add-Member Visible ([bool]$Visible); $state | Add-Member Mode $Mode
    Write-SgFlutterJsonAtomic $statePath $state
    $watcher=$null; $changes=New-SgFlutterDebounceState
    $lib=Join-Path $projectRoot 'lib'
    # Profile builds support neither hot reload nor hot restart, so source watching stays off.
    if ($Mode -ne 'profile' -and (Test-Path -LiteralPath $lib -PathType Container)) { $watcher=New-SgFlutterChangeWatcher $lib }
    $apiProcess=$null
    if($ApiProxyPort -gt 0){try{$apiProcess=Start-SgApiProxy $ApiProxyPort $Port $projectRoot $publicEnvironment $launchRoot}catch{if(-not$process.HasExited){$process.Kill()};throw}}
    $requestId=1000; $stopRequested=$false; $nextReverseCheckUtc=[datetime]::UtcNow.AddSeconds(5)
    try {
        while (-not $process.HasExited) {
            $line=$null
            Pump-SgFlutterStreams $pump $outQueue $errQueue
            while($outQueue.TryDequeue([ref]$line)){[IO.File]::AppendAllText($stdoutPath,$line+[Environment]::NewLine);Update-SgFlutterProtocolState $state $line;Write-SgFlutterJsonAtomic $statePath $state}
            while($errQueue.TryDequeue([ref]$line)){[IO.File]::AppendAllText($stderrPath,$line+[Environment]::NewLine)}
            if($watcher){[void](Pump-SgFlutterChanges $watcher $changes 64)}
            $nowUtc = [datetime]::UtcNow
            if($reversePortList.Count -gt 0 -and $nowUtc -ge $nextReverseCheckUtc){
                $before="$($state.AdbReverseRestoredAtUtc)|$($state.AdbReverseError)|$($state.AdbLossCount)"
                try{Sync-SgFlutterAdbReverse $AdbPath $Device $reversePortList $state}catch{$state.AdbReverseError=$_.Exception.Message}
                if("$($state.AdbReverseRestoredAtUtc)|$($state.AdbReverseError)|$($state.AdbLossCount)" -ne $before){Write-SgFlutterJsonAtomic $statePath $state}
                $nextReverseCheckUtc=[datetime]::UtcNow.AddSeconds(5)
            }
            if($state.Ready -and (Test-SgFlutterDebounceReady $changes $nowUtc)){ $requestId++;try{Invoke-SgFlutterReloadRequest $process $pump $outQueue $errQueue $state $stdoutPath $reloadLogPath $requestId 'watcher'}catch{$state.LastError=$_.Exception.Message};Complete-SgFlutterDebounce $changes;Write-SgFlutterJsonAtomic $statePath $state }
            foreach($commandFile in @(Get-ChildItem -LiteralPath $commandDir -Filter '*.json' -File -ErrorAction SilentlyContinue | Sort-Object Name)){
                $claimedPath=Claim-SgFlutterCommandFile $commandFile
                if(-not $claimedPath){continue}
                $response=[ordered]@{ok=$false;error='Invalid command.'}
                try { $claimed=Get-Item -LiteralPath $claimedPath -ErrorAction Stop;if($claimed.Length -gt 65536){throw 'Supervisor command exceeds 64 KiB.'};$command=ConvertFrom-SgFlutterCommandJson ([IO.File]::ReadAllText($claimedPath)) $token;$response=[ordered]@{ok=$true;method=$command.Method}
                    if($command.Method -in @('reload','restart')){if($Mode -eq 'profile'){throw 'Restart is not supported in profile mode.'};if(-not $state.Ready){throw 'Flutter application is not ready.'};$full=$command.Method -eq 'restart';$requestId++;Invoke-SgFlutterReloadRequest $process $pump $outQueue $errQueue $state $stdoutPath $reloadLogPath $requestId 'cli' -FullRestart:$full;Write-SgFlutterJsonAtomic $statePath $state}
                    elseif($command.Method -in @('stop','open')){if($state.AppId){$requestId++;Send-SgFlutterMachineRequest $process $requestId 'app.stop' $state.AppId;[void](Wait-SgFlutterMachineResponse $process $pump $outQueue $errQueue $state $stdoutPath $requestId 10)};$stopRequested=$true}
                } catch {$response=[ordered]@{ok=$false;error=$_.Exception.Message}}
                try{Write-SgFlutterJsonAtomic (Join-Path $responseDir ($commandFile.BaseName+'.json')) $response}finally{Remove-Item -LiteralPath $claimedPath -Force -ErrorAction SilentlyContinue}
            }
            if($stopRequested){if(-not $process.WaitForExit(5000)){$process.Kill()};break}
            Start-Sleep -Milliseconds 100
        }
    } finally { if($apiProcess -and -not$apiProcess.HasExited){& taskkill.exe /PID $apiProcess.Id /T /F *> $null};if(-not$process.HasExited){$process.Kill();[void]$process.WaitForExit(5000)};[void](Drain-SgFlutterStreams $pump $outQueue $errQueue 2);$line=$null;while($outQueue.TryDequeue([ref]$line)){[IO.File]::AppendAllText($stdoutPath,$line+[Environment]::NewLine);Update-SgFlutterProtocolState $state $line};while($errQueue.TryDequeue([ref]$line)){[IO.File]::AppendAllText($stderrPath,$line+[Environment]::NewLine)};if($watcher){$watcher.Dispose()};$state.FlutterExitCode=try{[int]$process.ExitCode}catch{$null};$state.Ready=$false;Clear-SgFlutterDebugEndpoints $state;if($state.Status -notin @('stopped','error')){$state.Status=if($stopRequested){'stopped'}else{'error'};$state.LastError=if($stopRequested){$null}else{'Flutter host process exited unexpectedly.'}};$state.ExitReason=if($stopRequested){'stop-requested'}elseif($state.LastEvent-eq'app.stop'){'app-stopped-during-startup'}else{'flutter-host-exited'};Write-SgFlutterJsonAtomic $statePath $state;$process.Dispose() }
}

if (-not $TestMode) { Invoke-SgFlutterSupervisor }
