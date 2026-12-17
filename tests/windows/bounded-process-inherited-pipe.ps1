$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Regression: a grandchild that inherits the redirected stdout/stderr of the
# bounded child keeps the pipes open after the child exits. Invoke-SgBoundedProcess
# must return what was captured instead of blocking on the reader tasks.

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$modulePath = Join-Path $root 'cli\windows\ShipGlows.MobileToolchain.psm1'
Import-Module $modulePath -Force -DisableNameChecking

function Assert-Sg([bool]$Condition, [string]$Message) { if (-not $Condition) { throw $Message } }

$pwsh = (Get-Process -Id $PID).Path
$marker = 'sg-inherited-pipe-marker-' + [guid]::NewGuid().ToString('N')
$sentinel = 'sg-grandchild-' + [guid]::NewGuid().ToString('N')
$childCommand = "Write-Output '$marker'; Start-Process -FilePath '$pwsh' -ArgumentList '-NoProfile','-Command','`$s=''$sentinel''; Start-Sleep 60' -NoNewWindow; exit 0"

function Stop-Grandchild {
    Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine.Contains($sentinel) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

$watch = [Diagnostics.Stopwatch]::StartNew()
try {
    # Run in a job so a regression (unbounded read) fails the test instead of hanging it.
    $job = Start-Job -ArgumentList $modulePath, $pwsh, $childCommand -ScriptBlock {
        param($modulePath, $pwsh, $childCommand)
        Import-Module $modulePath -Force -DisableNameChecking
        $call = [Diagnostics.Stopwatch]::StartNew()
        $run = Invoke-SgBoundedProcess -File $pwsh -Arguments @('-NoProfile', '-Command', $childCommand) -TimeoutSeconds 60
        [pscustomobject]@{ Run = $run; Seconds = $call.Elapsed.TotalSeconds }
    }
    $finished = Wait-Job $job -Timeout 40
    Assert-Sg ($null -ne $finished) 'Invoke-SgBoundedProcess must not hang when a grandchild inherits the output pipes.'
    $reply = Receive-Job $job
    $result = $reply.Run
    $elapsed = $reply.Seconds
    # The grandchild sleeps 60 s; the helper must return after its short reader bound, not after it.
    Assert-Sg ($elapsed -lt 15) "Bounded process took too long: ${elapsed}s."
    Assert-Sg ($result.ExitCode -eq 0) "Exit code must be 0, got $($result.ExitCode): $($result.Output)"
    Assert-Sg (-not $result.TimedOut) 'The command must not be reported as timed out.'
    Assert-Sg ($result.Output.Contains($marker)) "Captured output must contain the marker: $($result.Output)"
} finally {
    if ($job) { Remove-Job $job -Force -ErrorAction SilentlyContinue }
    Stop-Grandchild
}

# Normal fast commands keep their complete output (no truncation).
$full = Invoke-SgBoundedProcess -File $pwsh -Arguments @('-NoProfile','-Command',"1..2000 | ForEach-Object { 'line' + `$_ }; [Console]::Error.WriteLine('err-end')") -TimeoutSeconds 30
Assert-Sg ($full.ExitCode -eq 0 -and $full.Output.Contains('line2000') -and $full.Output.Contains('err-end')) 'Fast commands must still return complete stdout and stderr.'

Write-Host ('bounded-process-inherited-pipe: ok (inherited-pipe case returned in {0:N1}s)' -f $elapsed)
