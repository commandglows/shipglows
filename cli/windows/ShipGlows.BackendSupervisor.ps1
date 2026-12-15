param([Parameter(Mandatory)][string]$PayloadPath)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Import-Module (Join-Path $PSScriptRoot 'ShipGlows.DevServer.psm1') -Force -DisableNameChecking
$payload = Get-Content -LiteralPath $PayloadPath -Raw | ConvertFrom-Json
# This script and its child belong to the same kill-on-close Windows Job.
$info = New-Object Diagnostics.ProcessStartInfo
$info.FileName=$payload.Executable
$info.WorkingDirectory=$payload.ProjectPath
$info.UseShellExecute=$false
$info.CreateNoWindow=$true
foreach ($argument in $payload.Arguments) { $info.ArgumentList.Add([string]$argument) }
$child = [Diagnostics.Process]::Start($info)
$attached=$false
$module=Get-Module ShipGlows.DevServer
$mutexName=& $module { param($Payload) 'Local\ShipGlowsBackend-' + (Get-SgBackendDigest ($Payload.Config.RegistryPath + $Payload.ProjectPath.ToLowerInvariant())) } $payload
$mutex=New-Object Threading.Mutex($false,$mutexName)
# One negative sample (a process query failing under load, a registry copy in transit) never ends supervision:
# the backend is released only after this many consecutive observations, and a supervisor that keeps failing
# gives up only after recording it.
$confirmations=3
$failureLimit=30
$absent=0; $failures=0; $reason=''

function Write-SupervisorEvent([string]$Message) {
    try { [Console]::Error.WriteLine("[ShipGlows backend supervisor $([DateTime]::UtcNow.ToString('o'))] $Message"); [Console]::Error.Flush() } catch { }
}

function Set-SupervisedBackendStatus([string]$Status, [string]$Message) {
    & $module {
        param($Payload,$Status,$Message)
        Invoke-SgRegistryMutation $Payload.Config { param($data)
            $entry=@($data.projects | Where-Object { $_.path -eq $Payload.ProjectPath }) | Select-Object -First 1
            if ($entry -and $entry.PSObject.Properties['backend'] -and $entry.backend.instanceId -eq $Payload.InstanceId) {
                $entry.backend.status=$Status
                if ($Status -eq 'error') {
                    foreach ($session in @(Get-SgLiveSessions $entry)) { $session.status='error'; $session | Add-Member -NotePropertyName lastError -NotePropertyValue $Message -Force }
                    $entry.status='error'; $entry | Add-Member -NotePropertyName lastError -NotePropertyValue $Message -Force
                }
            }
        } | Out-Null
    } $payload $Status $Message
}

# The supervisor ends with its whole Windows Job: a descendant whose intermediate launcher exited (doppler run, a
# re-executing runner) no longer descends from the child, so a process-tree kill would leave it serving unsupervised.
# Only the Job this process itself belongs to is terminated, which ends this supervisor too.
function Stop-SupervisedBackendJob {
    $jobFile=Join-Path (Split-Path -Parent $PayloadPath) 'job-name'
    $jobName=$null
    $deadline=[DateTime]::UtcNow.AddSeconds(10)
    while (-not $jobName -and [DateTime]::UtcNow -lt $deadline) {
        try { if (Test-Path -LiteralPath $jobFile -PathType Leaf) { $jobName=([IO.File]::ReadAllText($jobFile)).Trim() } } catch { }
        if (-not $jobName) { Start-Sleep -Milliseconds 200 }
    }
    $member=$false
    if ($jobName -and $jobName -match '^Local\\ShipGlows-[a-f0-9]{32}$') {
        try { $member=& $module { param($Name) Test-SgProcessInManagedJob $Name $PID } $jobName } catch { $member=$false }
    }
    if ($member) {
        Write-SupervisorEvent "Stopping the backend Job $jobName."
        & $module { param($Name) Initialize-SgJobNativeApi; [void][ShipGlowsJobNative]::Terminate($Name) } $jobName
        return
    }
    Write-SupervisorEvent 'The backend Job is not proved for this supervisor; stopping its child process tree only.'
    if (-not $child.HasExited) { $child.Kill($true) }
}

try {
    while ($true) {
        Start-Sleep -Seconds 1
        $locked=$false
        try {
            try { $locked=$mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked=$true }
            if (-not $locked) { continue }
            $entry=@((Read-SgRegistry $payload.Config).projects | Where-Object { $_.path -eq $payload.ProjectPath }) | Select-Object -First 1
            $recorded=$entry -and $entry.PSObject.Properties['backend'] -and $entry.backend.instanceId -eq $payload.InstanceId
            $why=''
            if ($recorded) {
                $attached=$true
                $healthy=& $module { param($Readiness) Test-SgBackendReady $Readiness } $payload.Readiness
                if (-not $healthy -or $child.HasExited) {
                    # Every target of the surface runs on this backend: all of them stop and record the cause.
                    $liveTargets=@(& $module { param($Entry) Get-SgLiveSessions $Entry | ForEach-Object { [string]$_.target } } $entry)
                    [void](Stop-SgProject $payload.Config $payload.ProjectPath -PreserveBackend)
                    & $module {
                        param($Payload,$Targets)
                        Invoke-SgRegistryMutation $Payload.Config { param($data)
                            $entry=@($data.projects | Where-Object { $_.path -eq $Payload.ProjectPath }) | Select-Object -First 1
                            if ($entry -and $entry.PSObject.Properties['backend'] -and $entry.backend.instanceId -eq $Payload.InstanceId) {
                                foreach ($session in @(Get-SgEntrySessions $entry | Where-Object { [string]$_.target -in $Targets })) {
                                    $session.status='error'; $session | Add-Member -NotePropertyName lastError -NotePropertyValue 'Required local backend lost readiness.' -Force
                                }
                                $entry.status='error'; $entry.lastError='Required local backend lost readiness.'; $entry.backend.status='error'
                            }
                        } | Out-Null
                    } $payload $liveTargets
                    $reason='Required local backend lost readiness; its application targets were stopped and the error recorded.'
                    break
                }
                # Sessions are per target: the backend stays while any target of the surface is live, whatever
                # the surface-level copy of the primary session says.
                if (@(& $module { param($Entry) Get-SgLiveSessions $Entry } $entry).Count -eq 0) { $why='no application target of the surface is live' }
            } elseif ($attached) { $why='the registry no longer records this backend instance' }
            elseif ($child.HasExited) { $why='the backend process exited before it was recorded' }
            elseif (-not (& $module { param($Owner) Test-SgProcessIdentity $Owner } $payload.Owner)) { $why='the launching command exited before recording this backend' }
            $failures=0
            if ($why) { $absent++ } else { $absent=0 }
            if ($absent -ge $confirmations) {
                $reason="Backend released: $why."
                if ($recorded) { Set-SupervisedBackendStatus 'stopped' '' }
                break
            }
        } catch {
            $failures++
            Write-SupervisorEvent "Supervision check failed ($failures/$failureLimit): $($_.Exception.Message)"
            if ($failures -ge $failureLimit) {
                $reason='Backend supervision failed repeatedly; the backend is stopped instead of running unsupervised.'
                try { Set-SupervisedBackendStatus 'error' 'Local backend supervision failed; the backend was stopped.' } catch { Write-SupervisorEvent "Could not record the supervision failure: $($_.Exception.Message)" }
                break
            }
        } finally { if ($locked) { $mutex.ReleaseMutex() } }
    }
} catch {
    $reason="Backend supervisor failed: $($_.Exception.Message)"
    try { Set-SupervisedBackendStatus 'error' 'Local backend supervision failed; the backend was stopped.' } catch { }
} finally {
    if ($reason) { Write-SupervisorEvent $reason }
    $mutex.Dispose()
    try { Stop-SupervisedBackendJob } finally { $child.Dispose() }
}
