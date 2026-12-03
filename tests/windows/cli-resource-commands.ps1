$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Unix/Windows parity for the lightweight `resource` and `doc` control planes.
# The Windows side runs the DevServer entrypoint under the managed PowerShell
# (its managed-host guard refuses any other host). The Unix side runs
# cli/shipglows.sh under Git for Windows' bash, never WSL's bash.exe.
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$entrypoint = Join-Path $root 'cli\windows\shipglows-devserver.ps1'
$managedShell = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.shipglows\toolchains\powershell\7.6.5\win-x64\pwsh.exe'))
if (-not (Test-Path -LiteralPath $managedShell -PathType Leaf)) {
    throw "The managed PowerShell 7.6.5 host is required by the DevServer guard: $managedShell"
}

$gitBashCandidates = @(
    @(Get-Command bash -CommandType Application -All -ErrorAction SilentlyContinue) | ForEach-Object { $_.Source }
    Join-Path $env:ProgramFiles 'Git\bin\bash.exe'
    Join-Path $env:ProgramFiles 'Git\usr\bin\bash.exe'
) | Where-Object {
    $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) -and
    $_ -notmatch '\\Windows\\System32\\' -and
    $_ -match '\\Git\\(usr\\)?bin\\bash\.exe$'
}
$gitBash = $gitBashCandidates | Select-Object -First 1
if (-not $gitBash) {
    throw 'Git for Windows bash.exe was not found. Install Git for Windows; WSL bash is not a valid Unix side.'
}

$python = @(
    Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
    Get-Command python3.exe -CommandType Application -ErrorAction SilentlyContinue
) | Where-Object { $_ } | Select-Object -First 1
if (-not $python) { throw 'Python 3 is required to select a resource ID.' }

function Invoke-SgWindowsCommand([string[]]$Arguments) {
    $output = @(& $managedShell -NoLogo -NoProfile -File $entrypoint @Arguments 2>$null)
    return [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($output -join "`n") }
}

function Invoke-SgUnixCommand([string[]]$Arguments) {
    Push-Location -LiteralPath $root
    try {
        $output = @(& $gitBash 'cli/shipglows.sh' @Arguments 2>$null)
        return [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($output -join "`n") }
    } finally {
        Pop-Location
    }
}

function Invoke-SgWindowsCapture([string[]]$Arguments) {
    $errorPath = [IO.Path]::GetTempFileName()
    try {
        $output = @(& $managedShell -NoLogo -NoProfile -File $entrypoint @Arguments 2>$errorPath)
        return [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($output -join "`n"); Error = [IO.File]::ReadAllText($errorPath) }
    } finally {
        Remove-Item -LiteralPath $errorPath -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-SgUnixCapture([string[]]$Arguments) {
    $errorPath = [IO.Path]::GetTempFileName()
    Push-Location -LiteralPath $root
    try {
        $output = @(& $gitBash 'cli/shipglows.sh' @Arguments 2>$errorPath)
        return [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($output -join "`n"); Error = [IO.File]::ReadAllText($errorPath) }
    } finally {
        Pop-Location
        Remove-Item -LiteralPath $errorPath -Force -ErrorAction SilentlyContinue
    }
}

function ConvertFrom-SgJsonText([string]$Text, [string]$Label) {
    try { return ($Text | ConvertFrom-Json -ErrorAction Stop) }
    catch { throw "$Label is not JSON: $Text" }
}

function ConvertFrom-SgResourceJson([string]$Text, [string]$Label) {
    try { return ($Text | ConvertFrom-Json -ErrorAction Stop) }
    catch { throw "$Label resource output is not JSON: $Text" }
}

$savedManagedShell = [Environment]::GetEnvironmentVariable('SHIPGLOWS_MANAGED_PWSH', 'Process')
try {
    $env:SHIPGLOWS_MANAGED_PWSH = $managedShell

    # A real stable ID, selected through the same resolver both paths call.
    $selection = (@(& $python.Source (Join-Path $root 'tools\resource_resolver.py') --skill sg-design --intent logo) -join "`n") | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $selection.count -lt 1) { throw 'resource_resolver.py returned no sg-design/logo resource to compare.' }
    $resourceId = [string]$selection.results[0].resource_id
    if ([string]::IsNullOrWhiteSpace($resourceId)) { throw 'The selected resource has no resource_id.' }

    # Same --get request through both paths: identical JSON, exit 0.
    $windows = Invoke-SgWindowsCommand @('resource', '--get', $resourceId)
    $unix = Invoke-SgUnixCommand @('resource', '--get', $resourceId)
    if ($windows.Code -ne 0) { throw "Windows resource --get exited $($windows.Code): $($windows.Text)" }
    if ($unix.Code -ne 0) { throw "Unix resource --get exited $($unix.Code): $($unix.Text)" }
    $windowsObject = ConvertFrom-SgResourceJson $windows.Text 'Windows'
    $unixObject = ConvertFrom-SgResourceJson $unix.Text 'Unix'
    # The success payload has no status key; when one appears it must be ok.
    foreach ($object in @($windowsObject, $unixObject)) {
        if ($object.PSObject.Properties['status'] -and [string]$object.status -cne 'ok') { throw "Resource --get status is not ok: $($object.status)" }
        if ([int]$object.count -ne 1 -or [string]$object.results[0].resource_id -cne $resourceId) { throw "Resource --get did not return $resourceId." }
    }
    $windowsCanonical = $windowsObject | ConvertTo-Json -Depth 20 -Compress
    $unixCanonical = $unixObject | ConvertTo-Json -Depth 20 -Compress
    if ($windowsCanonical -cne $unixCanonical) { throw "Unix and Windows resource --get JSON differ.`nWindows: $windowsCanonical`nUnix: $unixCanonical" }

    # An unknown ID fails on both paths with the same exit code.
    $windowsMissing = Invoke-SgWindowsCommand @('resource', '--get', 'no-such:resource')
    $unixMissing = Invoke-SgUnixCommand @('resource', '--get', 'no-such:resource')
    if ($windowsMissing.Code -eq 0 -or $unixMissing.Code -eq 0) { throw 'An unknown resource ID was accepted.' }
    if ($windowsMissing.Code -ne $unixMissing.Code) { throw "Unknown resource exit codes differ: Windows $($windowsMissing.Code), Unix $($unixMissing.Code)." }

    # doc: help parity, then a real inspect/apply round trip through both paths.
    $windowsDoc = Invoke-SgWindowsCommand @('doc', '--help')
    $unixDoc = Invoke-SgUnixCommand @('doc', '--help')
    if ($windowsDoc.Code -ne 0) { throw "Windows doc --help exited $($windowsDoc.Code): $($windowsDoc.Text)" }
    if ($unixDoc.Code -ne 0) { throw "Unix doc --help exited $($unixDoc.Code): $($unixDoc.Text)" }
    if ($windowsDoc.Text -cne $unixDoc.Text) { throw "Unix and Windows doc --help stdout differ.`nWindows: $($windowsDoc.Text)`nUnix: $($unixDoc.Text)" }

    $docRoot = Join-Path ([IO.Path]::GetTempPath()) ('sg-doc-parity-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $docRoot | Out-Null
    try {
        $utf8 = [Text.UTF8Encoding]::new($false)
        $docFile = Join-Path $docRoot 'parity.md'
        [IO.File]::WriteAllText($docFile, "## Alpha Section`n`nAlpha body.`n`n## Beta Section`n`nBeta body.`n", $utf8)
        $opsFile = Join-Path $docRoot 'ops.json'
        [IO.File]::WriteAllText($opsFile, '{"schemaVersion":"shipglows.doc-patch.v1","operations":[{"op":"appendToSection","section":"Alpha Section","text":"Appended by the parity test."}]}', $utf8)
        $fileSha = (Get-FileHash -Algorithm SHA256 -LiteralPath $docFile).Hash.ToLower()

        # inspect: identical JSON on both paths; the reported sha256 is the file hash.
        $inspectWindows = Invoke-SgWindowsCapture @('doc', 'inspect', $docFile)
        $inspectUnix = Invoke-SgUnixCapture @('doc', 'inspect', $docFile)
        if ($inspectWindows.Code -ne 0) { throw "Windows doc inspect exited $($inspectWindows.Code): $($inspectWindows.Error)" }
        if ($inspectUnix.Code -ne 0) { throw "Unix doc inspect exited $($inspectUnix.Code): $($inspectUnix.Error)" }
        $inspectWindowsObject = ConvertFrom-SgJsonText $inspectWindows.Text 'Windows doc inspect output'
        $inspectUnixObject = ConvertFrom-SgJsonText $inspectUnix.Text 'Unix doc inspect output'
        if ([string]$inspectWindowsObject.sha256 -cne $fileSha) { throw "Windows doc inspect sha256 $($inspectWindowsObject.sha256) != $fileSha" }
        $inspectWindowsCanonical = $inspectWindowsObject | ConvertTo-Json -Depth 20 -Compress
        $inspectUnixCanonical = $inspectUnixObject | ConvertTo-Json -Depth 20 -Compress
        if ($inspectWindowsCanonical -cne $inspectUnixCanonical) { throw "Unix and Windows doc inspect JSON differ.`nWindows: $inspectWindowsCanonical`nUnix: $inspectUnixCanonical" }

        # inspect --section with a title containing a space: identical JSON on both paths.
        $sectionWindows = Invoke-SgWindowsCapture @('doc', 'inspect', $docFile, '--section', 'Alpha Section')
        $sectionUnix = Invoke-SgUnixCapture @('doc', 'inspect', $docFile, '--section', 'Alpha Section')
        if ($sectionWindows.Code -ne 0) { throw "Windows doc inspect --section exited $($sectionWindows.Code): $($sectionWindows.Error)" }
        if ($sectionUnix.Code -ne 0) { throw "Unix doc inspect --section exited $($sectionUnix.Code): $($sectionUnix.Error)" }
        $sectionWindowsCanonical = (ConvertFrom-SgJsonText $sectionWindows.Text 'Windows section output') | ConvertTo-Json -Depth 20 -Compress
        $sectionUnixCanonical = (ConvertFrom-SgJsonText $sectionUnix.Text 'Unix section output') | ConvertTo-Json -Depth 20 -Compress
        if ($sectionWindowsCanonical -cne $sectionUnixCanonical) { throw "Unix and Windows doc inspect --section JSON differ.`nWindows: $sectionWindowsCanonical`nUnix: $sectionUnixCanonical" }

        # apply with a stale base: exit 1 and staleBase in the stderr JSON on both paths; file untouched.
        $staleBase = '0' * 64
        $staleWindows = Invoke-SgWindowsCapture @('doc', 'apply', $docFile, '--base-sha256', $staleBase, '--ops', $opsFile)
        $staleUnix = Invoke-SgUnixCapture @('doc', 'apply', $docFile, '--base-sha256', $staleBase, '--ops', $opsFile)
        if ($staleWindows.Code -ne 1) { throw "Windows doc apply with a stale base exited $($staleWindows.Code), expected 1: $($staleWindows.Error)" }
        if ($staleUnix.Code -ne 1) { throw "Unix doc apply with a stale base exited $($staleUnix.Code), expected 1: $($staleUnix.Error)" }
        foreach ($refusal in @($staleWindows, $staleUnix)) {
            $refusalObject = ConvertFrom-SgJsonText $refusal.Error 'doc apply refusal'
            if ([string]$refusalObject.code -cne 'staleBase') { throw "doc apply refusal code is $($refusalObject.code), expected staleBase." }
        }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $docFile).Hash.ToLower() -cne $fileSha) { throw 'A stale-base apply changed the file.' }

        # apply --check with the real base: exit 0, identical JSON, nothing written.
        $checkWindows = Invoke-SgWindowsCapture @('doc', 'apply', $docFile, '--base-sha256', $fileSha, '--ops', $opsFile, '--check')
        $checkUnix = Invoke-SgUnixCapture @('doc', 'apply', $docFile, '--base-sha256', $fileSha, '--ops', $opsFile, '--check')
        if ($checkWindows.Code -ne 0) { throw "Windows doc apply --check exited $($checkWindows.Code): $($checkWindows.Error)" }
        if ($checkUnix.Code -ne 0) { throw "Unix doc apply --check exited $($checkUnix.Code): $($checkUnix.Error)" }
        $checkWindowsObject = ConvertFrom-SgJsonText $checkWindows.Text 'Windows doc apply --check output'
        $checkUnixObject = ConvertFrom-SgJsonText $checkUnix.Text 'Unix doc apply --check output'
        if ($checkWindowsObject.written -ne $false) { throw 'doc apply --check reported written=true on Windows.' }
        $checkWindowsCanonical = $checkWindowsObject | ConvertTo-Json -Depth 20 -Compress
        $checkUnixCanonical = $checkUnixObject | ConvertTo-Json -Depth 20 -Compress
        if ($checkWindowsCanonical -cne $checkUnixCanonical) { throw "Unix and Windows doc apply --check JSON differ.`nWindows: $checkWindowsCanonical`nUnix: $checkUnixCanonical" }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $docFile).Hash.ToLower() -cne $fileSha) { throw 'doc apply --check changed the file.' }

        # One real apply through the Windows path: content changed and the reported sha256 is the new file hash.
        $applyWindows = Invoke-SgWindowsCapture @('doc', 'apply', $docFile, '--base-sha256', $fileSha, '--ops', $opsFile)
        if ($applyWindows.Code -ne 0) { throw "Windows doc apply exited $($applyWindows.Code): $($applyWindows.Error)" }
        $applyObject = ConvertFrom-SgJsonText $applyWindows.Text 'Windows doc apply output'
        $newSha = (Get-FileHash -Algorithm SHA256 -LiteralPath $docFile).Hash.ToLower()
        if ([string]$applyObject.sha256 -cne $newSha) { throw "Windows doc apply sha256 $($applyObject.sha256) != file hash $newSha" }
        if ([string]$applyObject.previousSha256 -cne $fileSha) { throw 'Windows doc apply previousSha256 does not match the base.' }
        if ($newSha -ceq $fileSha) { throw 'Windows doc apply did not change the file.' }
        if (-not ([IO.File]::ReadAllText($docFile)).Contains('Appended by the parity test.')) { throw 'Windows doc apply did not write the appended text.' }
    } finally {
        Remove-Item -LiteralPath $docRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Host 'Windows and Unix resource/doc command parity: OK'
} finally {
    [Environment]::SetEnvironmentVariable('SHIPGLOWS_MANAGED_PWSH', $savedManagedShell, 'Process')
}
