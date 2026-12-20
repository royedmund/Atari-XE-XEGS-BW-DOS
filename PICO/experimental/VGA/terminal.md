# VGA terminal reference

TERM80/SER80 use 80 × 25 text with status bands. TERM30/SER30 use all 30 rows. The Pico identifies as VT102 for Telnet. Use the current [combined kit](README.md).

## ANSI colour terminal · VGA 0.7.36

Copy ANSI80.COM and ANSISER.COM to D2:>COMMS. Use the matching VGA firmware
with the existing TERM80 wiring. Both clients use the same 8×16 bitmap,
80 columns and 25 text rows. The Atari CRT handles connection and status.
The Pico renders the host session on VGA. SELECT closes the session.

- **ANSI80** uses the default WIFI.CFG host on RETURN or accepts HOST:PORT.
  The Telnet terminal type is ANSI. Set TERM=ansi on a Unix host if needed.
  Use a trusted LAN. Telnet sends credentials in plaintext.
- **ANSISER** uses UART1 at 9600 8N1 without flow control. Set the remote
  screen to 80 × 25. The Atari displays the receive drop count. RETURN
  sends CR on serial and initially CR LF on Telnet.
- **TERM80** and **TERM30** still identify as VT102. Their ASCII and DEC
  graphics repertoire is unchanged. Use them for hosts expecting VT102.

### Rendering and controls

The ANSI profile includes the VT controls below, CHT/CBT (CSI I/Z), REP
(CSI b), cursor save/restore (?1048) and an alternate page (?1049).
?47 and ?1047 are treated as temporary pages, cleared on entry.
The normal page, its margins, cursor and rendition are restored on exit.

| SGR parameters | Effect |
|---|---|
| 0, 39, 49 | Reset all, default foreground, default background |
| 1, 2, 22 | Bold, faint, normal |
| 3, 23, 4, 24, 9, 29 | Italic, underline and strike on/off |
| 5, 6, 25, 7, 27, 8, 28 | Blink, reverse and conceal on/off |
| 30–37, 40–47, 90–97, 100–107 | Normal and bright foreground/background |
| 38;5;n, 48;5;n | Indexed colour 0–255 |
| 38;2;r;g;b, 48;2;r;g;b | RGB components 0–255 |

The three VGA colour pins produce eight solid colours. Ordered 2×2 pixel
patterns approximate other shades. Indexed and RGB requests are quantised,
so some colours coincide. Text styles use the original glyph bitmap.
The ANSI profile also draws PC boxes, shades and blocks (CP437 bytes
176–223). Unsupported high characters use a question mark. Use ASCII or
PC line art. UTF-8, a full CP437 font, scrollback, printer controls,
132-column mode and full ECMA-48 conformance are outside this build.

### Quick host test

Run in a POSIX shell over ANSI80 or ANSISER. The first line should survive
the temporary page. The third command returns to the original cursor.

```sh
printf '\033[2J\033[H\033[1;33;44m ANSI80 \033[0m  \033[38;5;196mRED\033[0m\r\n'
printf '\033[?1049h\033[38;2;0;255;255mTEMPORARY PAGE\033[0m'
printf '\033[?1049lRESTORED\r\n'
```

The host tests exercise the parser and packed framebuffer. Check physical
contrast, serial overruns and Telnet negotiation on the target hardware.

## TERM80 compatibility

- DECSTBM scrolling margins, DECOM origin mode, IND, NEL, RI, insert/delete
  characters and lines, erase character/display/line, insert mode.
- G0/G1 designation, SI/SO, ASCII and DEC special graphics: connected box
  lines, tees, corners and checkerboard. Some special symbols use
  approximations; UK pound has a small custom glyph.
- DECSC/DECRC cursor and rendition save/restore; cursor movement; deferred
  wrap, DECAWM, programmable tabs, cursor visibility and blink.
- SGR colours, reverse, underline, blink, conceal; reverse-screen mode.
  TERM80 retains its eight-colour base palette.
- DA, DECID and DSR status/position replies, DECCKM application cursor keys,
  LNM newline mode, DECALN alignment pattern, RIS reset.
- Unsupported control strings are consumed rather than displayed; bounded
  parameters, cancellation and fragmented TCP/UART input are handled.

This is an expanded **VT102-compatible subset**, not a complete terminal
emulator or conformance certification. No 132-column mode, VT52 mode,
double-size lines, downloadable fonts, numeric application keypad,
native true colour, UTF-8 or scrollback.
Terminal BEL is silent. The current Atari keyboard has no dedicated
numeric keypad or VT102 PF keys. For Telnet use a trusted local network;
Telnet is unencrypted.

Thanks to [Terminominal](https://github.com/kobolt/terminominal) for the
useful reference checklist of DEC terminal controls. These changes use our
own parser and renderer, with the shared VT100-style bitmap and Pico VGA scanout;
no Terminominal source was copied.

## Commissioning

Connect to a known Telnet server with `TERM=vt102`. Try DEC line drawing, scrolling, reverse video and application arrow keys using vttest. For serial set the remote size manually. The Atari composite display stays in the control menu. See the [wiring guide](wiring.md).
