param(
    [string]$Server = 'towel.blinkenlights.nl',
    [int]$Port = 23,
    [string]$Com = 'COM12',
    [int]$Baud = 9600,
    [int]$Cps = 300,
    [switch]$TerminalOnline,
    [switch]$SelfTest
)
$ErrorActionPreference = 'Stop'
$Bridge = Join-Path $PSScriptRoot 'serial_telnet.py'
if ($SelfTest) { & python $Bridge --self-test; exit $LASTEXITCODE }
if (-not $TerminalOnline) { throw 'Launch ICET100.XEX first, close PuTTY, and specify -TerminalOnline.' }
& python $Bridge $Server --port $Port --com $Com --baud $Baud --cps $Cps --terminal-online
exit $LASTEXITCODE
