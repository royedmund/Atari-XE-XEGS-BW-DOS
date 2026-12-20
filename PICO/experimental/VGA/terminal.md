# VGA terminal reference

TERM80/SER80 use 80 × 25 text with status bands. TERM30/SER30 use all 30 rows. The Pico identifies as VT102 for Telnet. Use the current [combined kit](README.md).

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
own parser and renderer, with the shared VT100-style bitmap and Pico VGA scanout;
no Terminominal source was copied.

## Commissioning

Connect to a known Telnet server with `TERM=vt102`. Try DEC line drawing, scrolling, reverse video and application arrow keys using vttest. For serial set the remote size manually. The Atari composite display stays in the control menu. See the [wiring guide](wiring.md).
