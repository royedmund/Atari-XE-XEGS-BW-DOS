PICO  /  TERM80                                    TEST BUILD 0.7.23
Atari XE / XEGS   |   Pico 2 W   |   Sony composite + VGA monitor

The Sony continues to show BW-DOS, host entry, connection status and
keyboard controls. The Pico draws the terminal on the VGA monitor.
TERM80.COM uses Wi-Fi Telnet. SER80.COM uses a separate 9600 8N1 UART.
Keyboard test on installed firmware 0.7.22
Back up TERM80.COM and replace only D2:>COMMS>TERM80.COM using the
Windows IMG File Manager on a backed-up copy of the existing disk image.
The CRT reports client 0.7.23. The VGA footer reports installed firmware.
Compare typing, repeated letters, backspace and arrows on the same host.
The client checks keys between status reads, with idle status every 16
frames online and every two frames at host entry. Each key still uses SIO.
Remote echo is unchanged. SELECT still disconnects.

Optional firmware 0.7.23 adds a TCP output request per VGA Telnet key
and reduces the Telnet redraw interval from 33 to 16.7 ms. Follow the
build steps below. If PCSYNC staging is unavailable, use the same manual
SD method and image editor as before. PCSYNC itself has not been changed.
Leave the original TELNET80.COM in place for single-monitor use.

01   WIRE WITH POWER OFF

Pico 2 W          Series resistor       VGA/PS2 board, 20-way header
GP10  pin 14          330 ohm            12  R
GP11  pin 15          330 ohm             9  G
GP12  pin 16          330 ohm            10  B
GP15  pin 20          100 ohm             7  VGAHS
GP14  pin 19          100 ohm             8  VGAVS
GND   pin 18          direct              3  GND

Check the board labels against the photo. Leave VCC, PS/2 and all
numbered colour inputs open. Use one resistor per signal. The R G B
header positions on the supplied Waveshare drawing connect to the VGA
analogue nets. Never drive these directly from 3.3 V GPIO. With both
75 ohm shunts (board and display), expect about 0.34 V peak and reduced
brightness. With just the monitor termination expect about 0.61 V.
Confirm the fitted parts on your board before making any changes.
Use short leads and check that GP10–12 and GP14–15 are free. Connect
Atari composite directly to the Sony. No connection to Atari video
is required on the Pico. Set the monitor to VGA.

02   BUILD ON WINDOWS

Save VGA723.zip in D:\downloads and run this line in PowerShell

$ErrorActionPreference='Stop'; Expand-Archive D:\downloads\VGA723.zip D:\downloads\VGA723 -Force; powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\downloads\VGA723\Build.ps1

Requires GitHub access, Git, Python 3, CMake, Ninja, Arm GCC and the
Pico tools used for Multi719. Uses the existing local toolchain and
downloads project a62754d, SDK 2.3.0 and pinned pico_fatfs into a fresh
D:\downloads\PicoBuild\VGA723 timestamp folder. No checkout is edited.
The script checks the firmware version, size, header and SHA-256 and
compares all six rebuilt Atari executables byte for byte. Use only the
release folder printed after PASS. No hardware is flashed automatically.

03   INSTALL ON A BACKED-UP TEST CARD

Finish any pending disk transaction. Keep your known working recovery
files and SD backup. Normal installation may block a version downgrade.
With the power off copy release\ATARISIO.UPD to \UPDATE\ATARISIO.UPD
on the physical SD. Run D2:>TOOLS>PICOUPD. Confirm 000.007.023 and
keep both devices powered through restart. Check installed version,
SDCHECK and DIR. Via PCSYNC copy all six COM files to D2:>COMMS.
Keep PICOHD.IMG. No drive image replacement is needed.

04   FIRST RUN    /    SIX WIRES

Keep the working VGAALT wiring. All six programs use GP15 for HSYNC
and GP14 for VSYNC. The VGA driver leaves GP13 alone.
Run VGATEST or VGAALT from D2:>COMMS. Both display the same pattern.
Check for double-width white lettering on black at the top and bottom,
eight colour bars and alternating blocks. SELECT returns to BW-DOS.
The 25-row terminals use the same banners. Full-screen 30-row sessions
give every row to the remote host.

05   TERMINALS

TERM80   Telnet 80 x 25 with VGA status bands
TERM30   Telnet 80 x 30 using the full panel
SER80    Serial 80 x 25 with VGA status bands
SER30    Serial 80 x 30 using the full panel

For Telnet wait for Wi-Fi on the Sony, then press RETURN for the
WIFI.CFG default or type host:port and RETURN. ESC clears host entry.
Use a trusted network. Telnet is plaintext. SELECT closes any session.
The Sony remains the control display. The Pico handles terminal data
and video locally. SIO carries keys, commands and status replies.

Printable ASCII, wrapping, scrolling, CR/LF, TAB, BS, cursor positioning,
save/restore, erase, inverse and eight foreground/background colours.
ANSI subset only. No Unicode, full VT emulation or scrollback.
SGR 30-37 and 40-47 select colours. Bright aliases map to the same
eight colours. For a serial colour test send ESC[31;44mTEST ESC[0m
using byte 27 for ESC. Set the remote terminal size manually for UART.

06   OPTIONAL WIRED SERIAL

SER80 uses separate GP4 TX (pin 6), GP5 RX (pin 7) and GND (pin 8).
Cross TX/RX to a 3.3 V TTL serial adapter or use a 3.3 V MAX3232
interface for RS-232. Never connect RS-232 voltage to the Pico pins.
Leave adapter power disconnected. UART0 remains dedicated to Atari SIO.
9600 baud, 8N1, no handshake, remote echo, RETURN sends CR.
With SER80 running and a dedicated PC serial adapter connected, close
Tera Term and run this optional test only on that adapter's COM port

powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\downloads\VGA723\SerialTest.ps1 -Port COM12

The PC sends a ruler, text and reverse video, then echoes Atari keys
for 60 seconds. RX DROPS counts software queue overflow only.

07   IMPLEMENTATION AND TEST LIMITS

The VGA engine uses PIO2, separate sync and RGB state machines, four
DMA channels, 134400 bytes for RGB and 2100 bytes for sync. Internal
PIO flag 4 synchronises each scanline. WF1 commands 21-26 start the
sessions. Command 2 or lease expiry stops them. The SD diagnostic
opcodes, disk policies and update logic are unchanged. This is a test
overlay. ARM linking, real monitor lock, serial and network sessions
and regression testing on the XEGS remain to be confirmed.

From this folder on a development host with Python, py65 and GCC
python tests/atari.py
python tests/timing.py
python tests/keys.py
gcc -std=c11 -O2 tests/video.c firmware/wifi/console.c -o video_test
./video_test

Radon by Thomas A. Fine. Copyright and notice in firmware/wifi/radon.h.
