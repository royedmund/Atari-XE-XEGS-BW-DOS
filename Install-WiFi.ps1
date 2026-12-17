# Copy only WIFI.CFG to a single, identifiable Atari SD card in a USB reader.
[CmdletBinding()]
param(
    [string]$ValidateOnly
)
$ErrorActionPreference = 'Stop'
$source = 'D:\downloads\WIFI.CFG'
if ($PSBoundParameters.ContainsKey('ValidateOnly')) { $source = (Resolve-Path -LiteralPath $ValidateOnly).ProviderPath }
$bytes = [IO.File]::ReadAllBytes($source)
if ($bytes.Length -eq 0 -or $bytes.Length -gt 1024) { throw 'WIFI.CFG must be between 1 and 1024 bytes.' }
if ($bytes -contains 0) { throw 'WIFI.CFG contains NUL bytes. Save as UTF-8, not UTF-16.' }
# A culture-aware StartsWith can treat U+FEFF as an empty string.
$offset = 0
if ($bytes.Length -ge 3 -and $bytes[0] -eq 239 -and $bytes[1] -eq 187 -and $bytes[2] -eq 191) { $offset = 3 }
$utf8 = [Text.UTF8Encoding]::new($false,$true)
try { $text = $utf8.GetString($bytes,$offset,$bytes.Length-$offset) }
catch { throw 'WIFI.CFG contains invalid UTF-8.' }
$lines = $text -split '\r\n|\n|\r'
foreach ($field in 'SSID','PASSWORD') {
    $entries = @($lines | Where-Object { $_.StartsWith($field+'=',[StringComparison]::Ordinal) })
    if ($entries.Count -ne 1) { throw "WIFI.CFG needs exactly one $field= line." }
    $value = $entries[0].Substring($field.Length+1)
    if ($value -ceq 'FILL') { throw "Replace the $field placeholder in the private WIFI.CFG." }
    $size = $utf8.GetByteCount($value)
    if ($field -eq 'SSID' -and ($size -lt 1 -or $size -gt 32)) { throw 'SSID must be 1 to 32 UTF-8 bytes.' }
    if ($field -eq 'PASSWORD' -and ($size -lt 8 -or $size -gt 63)) { throw 'PASSWORD must be 8 to 63 UTF-8 bytes.' }
}
$payload = $utf8.GetBytes($text)
$sha = [Security.Cryptography.SHA256]::Create()
try { $hash = [BitConverter]::ToString($sha.ComputeHash($payload)).Replace('-','') }
finally { $sha.Dispose() }
if ($PSBoundParameters.ContainsKey('ValidateOnly')) { Write-Host 'WIFI.CFG validation passed.'; return }
$cards = @(foreach ($disk in (Get-Disk | Where-Object { $_.BusType -eq 'USB' -and !$_.IsBoot -and !$_.IsSystem -and !$_.IsReadOnly })) {
    foreach ($part in (Get-Partition -DiskNumber $disk.Number)) {
        if (!$part.DriveLetter -or $part.DriveLetter -in 'C','D') { continue }
        $volume = Get-Volume -DriveLetter $part.DriveLetter
        if ($volume.FileSystem -ne 'FAT32') { continue }
        $root = "$($part.DriveLetter):\"
        $image = Join-Path $root 'PICOHD.IMG'
        if (!(Test-Path -LiteralPath $image -PathType Leaf)) { continue }
        $stream = [IO.File]::OpenRead($image)
        try {
            $header = New-Object byte[] 8
            if ($stream.Read($header,0,8) -eq 8 -and [Text.Encoding]::ASCII.GetString($header) -eq ("PICOHD1" + [char]0)) { $root }
        } finally { $stream.Dispose() }
    }
})
if ($cards.Count -ne 1) { throw 'Connect exactly one FAT32 Atari SD card with PICOHD.IMG in a USB reader. Nothing copied.' }
$dest = Join-Path $cards[0] 'WIFI.CFG'
if ([IO.File]::Exists($dest)) {
    if ((Get-FileHash -LiteralPath $dest).Hash -eq $hash) { Write-Host "Already verified $dest"; return }
    $backup = 'D:\downloads\WIFI-backup-' + (Get-Date -Format yyyyMMdd-HHmmss-fff) + '.CFG'
    [IO.File]::Copy($dest,$backup,$false)
    if ((Get-FileHash -LiteralPath $backup).Hash -ne (Get-FileHash -LiteralPath $dest).Hash) { throw 'Backup verification failed' }
    Write-Host "Previous settings saved to $backup"
}
[IO.File]::WriteAllBytes($dest,$payload)
if ((Get-FileHash -LiteralPath $dest).Hash -ne $hash) { throw 'SD card verification failed' }
Write-Host "Verified $dest. Safely eject the card."
