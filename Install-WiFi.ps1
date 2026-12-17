# Copy only WIFI.CFG to a single, identifiable Atari SD card in a USB reader.
$ErrorActionPreference = 'Stop'
$source = 'D:\downloads\WIFI.CFG'
$bytes = [IO.File]::ReadAllBytes($source)
$text = [Text.Encoding]::UTF8.GetString($bytes)
if ($bytes.Length -gt 1024 -or $bytes -contains 0 -or $text.StartsWith([string][char]0xFEFF) -or
    $text -notmatch '(?m)^SSID=(?!FILL\r?$)[^\r\n]{1,32}\r?$' -or
    $text -notmatch '(?m)^PASSWORD=[^\r\n]{8,63}\r?$') {
    throw 'Check the credentials and encoding in D:\downloads\WIFI.CFG.'
}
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
$hash = (Get-FileHash -LiteralPath $source).Hash
if ([IO.File]::Exists($dest)) {
    if ((Get-FileHash -LiteralPath $dest).Hash -eq $hash) { Write-Host "Already verified $dest"; return }
    $backup = 'D:\downloads\WIFI-backup-' + (Get-Date -Format yyyyMMdd-HHmmss-fff) + '.CFG'
    [IO.File]::Copy($dest,$backup,$false)
    if ((Get-FileHash -LiteralPath $backup).Hash -ne (Get-FileHash -LiteralPath $dest).Hash) { throw 'Backup verification failed' }
    Write-Host "Previous settings saved to $backup"
}
[IO.File]::Copy($source,$dest,$true)
if ((Get-FileHash -LiteralPath $dest).Hash -ne $hash) { throw 'SD card verification failed' }
Write-Host "Verified $dest. Safely eject the card."
