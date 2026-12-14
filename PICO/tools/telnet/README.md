# Atari Serial-to-Telnet bridge V1.0

Windows 11 gateway for the stock XEGS, Ice-T PICO V0.4 and terminal-enabled PicoSIO V0.5.6. Python 3 and pyserial required. Telnet is unencrypted; avoid passwords or sensitive traffic across untrusted networks. The bridge identifies as VT100, negotiates 80 x 24 and preserves ANSI control sequences; it is not a complete Telnet implementation.

## Demonstrated configuration

14 December 2026: the operator successfully viewed the live ASCII Star Wars animation from towel.blinkenlights.nl on physical XEGS hardware using ICET100.XEX, COM12, 9600 baud, 8N1, no flow control, with pacing configured at 800 and then 960 chars/s. This is visual evidence of interoperability, not measured lossless throughput. Pacing is a requested upper limit; the bridge's scheduling and burst overhead reduce actual throughput. The default remains a conservative 300 chars/s.

With the Atari in DOS, ensure deployment has completed and no disk journal or maintenance session is pending. Close PuTTY/bridge, boot with OPTION, launch D2:ICET100.XEX and confirm Online before running the following from repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\PICO\tools\telnet\SerialTelnet.ps1 -Server towel.blinkenlights.nl -Com COM12 -Baud 9600 -Cps 960 -TerminalOnline
```

Local protocol checks (no serial hardware needed):

```powershell
python PICO/tools/telnet/serial_telnet.py --self-test
```

Stop with Ctrl+C, quit terminal, and safely restart Pico/Atari before using deployment at 115200. Avoid sending any Telnet data while deployment mode is active. External server availability is not guaranteed.

## Experimental 19200 profile

ICE19200.XEX initially displayed the same animation, then stopped with a red border. The red border is the existing transport abort indication (RX error, SIO failure or other invalid transport response); exact cause not yet identified. SELECT is the abort exit. No claim of sustained 19200 operation. Resume at reduced pacing (960 chars/s), then inspect actual status/error flags, poll latency and UART/ring overflow. Firmware V0.5.6 and stable ICET100.XEX remain unchanged.

```powershell
powershell -ExecutionPolicy Bypass -File .\PICO\tools\telnet\SerialTelnet.ps1 -Server towel.blinkenlights.nl -Com COM12 -Baud 19200 -Cps 960 -TerminalOnline
```

Earlier COM12 disappearance, ERR FRAME and PICO OPEN ERROR 4 were observed; after reboot, SYNC OFF and subsequent terminal operation were confirmed. Root cause remains unproven. If COM12 is missing, check Windows USB adapter and port enumeration. Never bypass firmware disk/session guards.
