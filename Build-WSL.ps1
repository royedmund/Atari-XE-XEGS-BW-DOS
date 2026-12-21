# Windows PowerShell 5.1 or later. Run the Linux script beside this wrapper.
[CmdletBinding()]
param([switch]$Full,[switch]$Firmware,[switch]$Apps,[switch]$Image,[switch]$Test,[switch]$Clean)
$ErrorActionPreference = 'Stop'
$modes = @()
foreach ($key in 'Full','Firmware','Apps','Image','Test') {
    if ($PSBoundParameters[$key]) { $modes += $key }
}
if ($modes.Count -gt 1) { throw 'Choose one build mode.' }
if ($modes.Count -eq 0) { $modes = @('Full') }
$scriptFile = Join-Path $PSScriptRoot 'Build-XEGS.sh'
if (!(Test-Path -LiteralPath $scriptFile -PathType Leaf)) { throw "Missing $scriptFile" }
$linuxFile = wsl.exe --exec wslpath -a -u $scriptFile
if ($LASTEXITCODE -ne 0 -or !$linuxFile) { throw 'Cannot translate the script path in WSL.' }
$buildArgs = @('--' + $modes[0].ToLowerInvariant())
if ($Clean) { $buildArgs += '--clean' }
& wsl.exe --exec /bin/bash $linuxFile @buildArgs
if ($LASTEXITCODE -ne 0) { throw "WSL build failed with exit code $LASTEXITCODE. See the build log." }
