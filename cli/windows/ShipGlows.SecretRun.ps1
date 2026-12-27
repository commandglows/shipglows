# Runs one managed development command with values decrypted from a SOPS file.
# Plaintext stays in this process and in the child environment: never written to disk, never printed.
param(
    [Parameter(Mandatory=$true)][string]$SopsPath,
    [Parameter(Mandatory=$true)][string]$SecretsFile,
    [Parameter(Mandatory=$true)][string]$CommandBase64,
    [string]$Keys = '',
    [string]$PreserveKeys = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Stop-SgSecretRun([string]$Message, [int]$Code = 1) {
    [Console]::Error.WriteLine("ShipGlows secrets: $Message")
    exit $Code
}

function Format-SgWin32Arg([string]$Value) {
    if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') { return $Value }
    $escaped = [regex]::Replace($Value, '(\\*)"', '$1$1\"')
    $escaped = [regex]::Replace($escaped, '(\\+)$', '$1$1')
    return '"' + $escaped + '"'
}

try { $command = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($CommandBase64)) } catch { Stop-SgSecretRun 'the launch command is not valid.' }
if ([string]::IsNullOrWhiteSpace($command)) { Stop-SgSecretRun 'the launch command is empty.' }
if ($command -match '[\r\n\0]') { Stop-SgSecretRun 'the launch command cannot contain newlines or NUL bytes.' }
if (-not (Test-Path -LiteralPath $SopsPath -PathType Leaf)) { Stop-SgSecretRun 'sops is unavailable; no unauthenticated fallback is allowed.' 127 }
if (-not (Test-Path -LiteralPath $SecretsFile -PathType Leaf)) { Stop-SgSecretRun 'the declared secrets file is missing.' }
$secretsItem = Get-Item -LiteralPath $SecretsFile -Force
if (($secretsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { Stop-SgSecretRun 'the declared secrets file must not be a symlink or junction.' }
$resolvedSecretsFile = [IO.Path]::GetFullPath($SecretsFile)

# sops reports only errors on stderr (missing key, MAC mismatch), never values.
$decrypt = [Diagnostics.ProcessStartInfo]::new($SopsPath)
$decryptArgs = @('decrypt','--output-type','json',$resolvedSecretsFile)
if ($decrypt.PSObject.Properties['ArgumentList']) {
    foreach ($argument in $decryptArgs) { $decrypt.ArgumentList.Add($argument) }
} else {
    $decrypt.Arguments = ($decryptArgs | ForEach-Object { Format-SgWin32Arg $_ }) -join ' '
}
$decrypt.UseShellExecute = $false
$decrypt.RedirectStandardOutput = $true
$decrypt.RedirectStandardError = $true
$decrypt.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)
$process = [Diagnostics.Process]::Start($decrypt)
try {
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEnd()
    $process.WaitForExit()
    $decryptExit = $process.ExitCode
    $rawValues = $stdout.Result
} finally {
    $process.Dispose()
}
if ($decryptExit -ne 0) { Stop-SgSecretRun "sops could not decrypt the secrets file (exit $decryptExit): $($stderr.Trim())" }

try {
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        $values = $rawValues | ConvertFrom-Json -AsHashtable
    } else {
        $parsed = $rawValues | ConvertFrom-Json
        if ($null -eq $parsed -or $parsed -isnot [pscustomobject]) { throw 'Not an object.' }
        $values = [ordered]@{}
        foreach ($prop in $parsed.PSObject.Properties) { $values[$prop.Name] = $prop.Value }
    }
} catch { Stop-SgSecretRun 'the decrypted secrets are not a flat key/value document.' }
if ($values -isnot [Collections.IDictionary]) { Stop-SgSecretRun 'the decrypted secrets are not a flat key/value document.' }
foreach ($name in @($values.Keys)) {
    if ($name -cnotmatch '^[A-Za-z_][A-Za-z0-9_]{0,127}$' -or $values[$name] -isnot [string]) { Stop-SgSecretRun "the secrets file holds an invalid entry: $name" }
}

$blockedEnvNames = @('COMSPEC','PATH','PATHEXT','SYSTEMROOT','WINDIR','PSMODULEPATH','NODE_OPTIONS','DOTNET_STARTUP_HOOKS')

# -Keys restricts the injection to the declared public keys; without it the whole development file is injected.
$selected = [ordered]@{}
$requested = @($Keys.Split(',', [StringSplitOptions]::RemoveEmptyEntries) | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($requested.Count -gt 0) {
    foreach ($name in $requested) {
        if ($blockedEnvNames -contains $name.ToUpperInvariant()) { Stop-SgSecretRun "refusing to override protected environment variable: $name" }
        if (-not $values.Contains($name)) { Stop-SgSecretRun "the declared key $name is missing from the secrets file." }
        $selected[$name] = $values[$name]
    }
} else {
    foreach ($name in @($values.Keys)) {
        if ($blockedEnvNames -contains $name.ToUpperInvariant()) { continue }
        $selected[$name] = $values[$name]
    }
}

# -PreserveKeys names managed values (the assigned PORT) that the secrets file never overrides.
$preserved = @($PreserveKeys.Split(',', [StringSplitOptions]::RemoveEmptyEntries) | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$child = [Diagnostics.ProcessStartInfo]::new($env:ComSpec)
$child.Arguments = "/d /s /c `"$command`""
$child.UseShellExecute = $false
foreach ($name in @($selected.Keys)) {
    if ($preserved -contains $name -and $null -ne [Environment]::GetEnvironmentVariable($name)) { continue }
    $child.Environment[$name] = [string]$selected[$name]
}
$selected.Clear()
$values.Clear()
$run = [Diagnostics.Process]::Start($child)
try {
    $run.WaitForExit()
    $childExit = $run.ExitCode
} finally {
    $run.Dispose()
}
exit $childExit
