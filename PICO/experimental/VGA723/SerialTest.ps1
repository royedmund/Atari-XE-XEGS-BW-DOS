param([string]$Port='COM12')
$ErrorActionPreference='Stop'
$uart = [System.IO.Ports.SerialPort]::new($Port,9600,[System.IO.Ports.Parity]::None,8,[System.IO.Ports.StopBits]::One)
$uart.Handshake = [System.IO.Ports.Handshake]::None
$uart.WriteTimeout = 3000
$esc=[char]27
try {
    $uart.Open()
    $uart.Write("${esc}[2J${esc}[HPICO  /  TERM80     SERIAL TEST     $Port     9600 8N1`r`n")
    $uart.Write(('1234567890'*8)+"`r`n")
    $uart.Write("ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0O 1Il  5S 8B`r`n")
    $uart.Write("${esc}[31;44m RED ON BLUE ${esc}[32;40m GREEN ${esc}[33m YELLOW ${esc}[35m MAGENTA ${esc}[36m CYAN ${esc}[0m`r`n")
    $uart.Write("${esc}[7m  REVERSE VIDEO  ${esc}[0m`r`n")
    1..16 | ForEach-Object { $uart.Write(("  {0:00}   The quick brown fox jumps over the lazy dog.`r`n" -f $_)) }
    $uart.Write("`r`nType on the Atari. Windows will echo each key for 60 seconds.`r`n")
    $stop=(Get-Date).AddSeconds(60)
    while((Get-Date) -lt $stop) {
        if($uart.BytesToRead -gt 0){
            $s=$uart.ReadExisting()
            Write-Host -NoNewline $s
            $uart.Write($s.Replace("`r","`r`n"))
        }
        Start-Sleep -Milliseconds 10
    }
} finally { $uart.Dispose() }
