# VGA 0.7.28 – shared VT100-style font trial

Get the [VGA728-VT100-FONT test kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-font.yml).
This release builds on 0.7.27, including the 0.7.26 VT102 emulation changes,
the 16-channel VGAMUSIC meter application, VGAPLAY and the current SD
firmware update staging fix. The previous firmware builds remain separate.

The new font is original 7 × 9 dot-matrix artwork using the DEC cell and
dot-stretch principle. It is adapted to 8 × 16 VGA pixels in the existing
640 × 480 output and has ascenders, descenders, distinct 0/O and 1/I/l,
DEC line drawing, shaded block, control mnemonics and mathematical
symbols. It is a VT100-style adaptation, not an exact DEC ROM font or a
native 10-dot-wide VGA mode. See [shared font source and format](../../fonts/README.md).

| TERM80 simulated session | VGA music browser |
| --- | --- |
| ![Terminal rendered from firmware font and parser](term728.png) | ![Music console rendered by firmware](player728.png) |

These are direct host-side renders of the actual firmware framebuffer with
example terminal output, track names and playback state, not hardware photos.

## Install and test

1. Back up SD and PICOHD.IMG and retain a recovery UF2. With power off,
   copy the matching ATARISIO.UPD to the physical SD UPDATE folder.
2. Boot and run D2:>TOOLS>PICOUPD using the compatible A/B updater.
3. Existing TERM80, TERM30, SER80, SER30, VGAPLAY and VGAMUSIC clients
   work unchanged. Copies are included. No Atari application font
   files or new wiring are required.
4. Test a known Telnet server with TERM=vt102, then run vttest if installed.
   Check small text, lowercase descenders, 0/O, 1/I/l, reverse-video
   selection, underlining and DEC box drawing. Try the 30-row mode and
   wired serial as well. Check VGA music playback and the composite
   channel meters, plus returning to BW-DOS.

The overlay changes font lookup and the displayed version only.
It does not change scan timing, framebuffer size, MIDI scheduling or
SIO commands. The generated bitmap uses 2 KiB of constant storage
and eliminates the previous per-pixel special-graphics switch.
Host tests exercise every glyph at packed-word boundaries, joined
box strokes, underline, inverse, double-width banners, both terminal
geometries, serial and music console rendering. Real-hardware testing
remains pending.
