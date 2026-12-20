# VGA terminal — VT100/VT102 expansion (0.7.26, experimental)

This Pico 2 W trial combines the existing VGA terminal, VGAPLAY dual-display
jukebox and the current SD update staging fix. Use the **VGA726-VT102** archive
from the [GitHub Actions build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-terminal.yml).
The normal firmware sources, original JUKEBOX and earlier VGA build paths are unchanged.

The Pico performs parsing, scrolling, rendering and network/serial I/O.
The Atari is still the keyboard and session-control front end. SIO commands,
640 × 480 VGA timing, pins, screen buffer geometry and the 6502 clients remain
compatible. TERM80 and SER80 use 80 × 25 with local banners; TERM30 and SER30
use the full 80 × 30 display. The Atari client may still show 0.7.23; the Pico
firmware version is 0.7.26. Telnet now advertises VT102 and negotiates the real
window size; the older composite client continues to identify as VT100.

## Terminal coverage

- DECSTBM scrolling margins, DECOM origin mode, IND, NEL, RI, insert/delete
  characters and lines, erase character/display/line, insert mode.
- G0/G1 designation, SI/SO, ASCII and DEC special graphics: connected box
  lines, tees, corners and checkerboard. Some special symbols use
  approximations; UK pound has a small custom glyph.
- DECSC/DECRC cursor and rendition save/restore; cursor movement; deferred
  wrap, DECAWM, programmable tabs, cursor visibility and blink.
- SGR colours, reverse, underline, blink, conceal; reverse-screen mode.
  Only eight RGB colours exist; bright colours alias to the same palette.
- DA, DECID and DSR status/position replies, DECCKM application cursor keys,
  LNM newline mode, DECALN alignment pattern, RIS reset.
- Unsupported control strings are consumed rather than displayed; bounded
  parameters, cancellation and fragmented TCP/UART input are handled.

This is an expanded **VT102-compatible subset**, not a complete terminal
emulator or conformance certification. No 132-column mode, VT52 mode,
double-size lines, downloadable fonts, numeric application keypad,
true colour, distinct bold intensity, UTF-8, alternate screen or scrollback.
Terminal BEL is silent. The current Atari keyboard has no dedicated
numeric keypad or VT102 PF keys. For Telnet use a trusted local network;
Telnet is unencrypted.

Thanks to [Terminominal](https://github.com/kobolt/terminominal) for the
useful reference checklist of DEC terminal controls. These changes use our
own parser and renderer, with the existing Radon font and pico VGA scanout;
no Terminominal source was copied.

## Install and test on real hardware

1. Back up the SD card and PICOHD.IMG; preserve your recovery UF2. With
   power off, put the matching ATARISIO.UPD into the physical SD UPDATE
   folder. Use the existing A/B updater and run D2:>TOOLS>PICOUPD once.
   Do not reinstall the same version or downgrade. Check D1 to D4 afterwards.
2. The existing TERM80.COM, TERM30.COM, SER80.COM and SER30.COM work without
   rebuilding. Copies are included in the archive. Run D2:>COMMS>TERM80 or
   TERM30 and connect to the Raspberry Pi Telnet server. For serial use
   SER80/SER30, 9600 8N1. See [VGA wiring](../VGA723/README.txt).
3. On Linux, set **TERM=vt102** if the remote login did not set it. For a
   serial session explicitly set rows 25 (or 30), columns 80. Try:

       export TERM=vt102
       printf '\033(0lqqqk\r\nx   x\r\nmqqqj\033(B\n'
       printf '\033[4mUNDERLINE\033[0m  \033[5mBLINK\033[0m\n'
       vttest

   Use the VT100/VT102 tests in vttest if installed; try less and vi as well.
   Look for connected line graphics, protected margins and response to
   arrow keys. Also test VGAPLAY playback, returning to DOS and ordinary
   drive/file operations with the same experimental firmware.

## Build and verification

The workflow overlays VGA723, applies the existing VGAPLAY patch, then
overlays VGA726 in a disposable checkout. It compiles the actual Pico 2 W
trial firmware and validates the package header and SHA256 checksums.
Host tests cover parser semantics, malformed streams, both geometries,
line graphics, keyboard and terminal replies, UART/Telnet mode, original
packed-screen traffic, Atari program emulation, timing and VGAPLAY
integration. Real hardware and full vttest certification remain pending.
