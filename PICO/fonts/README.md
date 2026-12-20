# Shared VGA typography

The Pico 2 W uses `font_vt100.h` for text in all new VGA applications,
beginning with the VGA728 firmware. The bitmap is shared by both terminal
geometries, wired serial, VGA diagnostics, banners and the VGAPLAY/VGAMUSIC
music console. Atari composite graphics and fonts are unaffected.

The original project glyphs in `vt100_7x9.txt` are drawn on a 7 by 9 matrix
(seven body rows, two descender rows). The source is VT100-style lettering
inspired by DEC's documented raster and dot-stretch circuit. It is not a
DEC ROM dump or a byte-for-byte reproduction of the historical font.
The bitmap generator simulates the trailing-edge dot extension and samples
the ten-dot logical width down to eight VGA pixels. The final column is
blank for ordinary characters. Vertical scaling leaves room for descenders
and a separate underline scanline. DEC graphics have separately generated
full-cell strokes so boxes join across the pixel boundaries.

At 640 × 480, eight by sixteen cells give 80 × 30 without changing Pico
video timings, PIO programs or framebuffer allocation. TERM80/SER80 retain
their 80 × 25 terminal region and local banners; TERM30/SER30 use 80 × 30.

ASCII 0x20–0x7E occupies indices 0–94; the DEC Special Graphics set for
0x5F–0x7E occupies indices 95–126. Index 127 is a safe question mark.
The high bit of a terminal cell remains its reverse-video attribute.
Control pictures are compact two-letter mnemonics. Pixel bit 0 is leftmost.
None of these choices changes the VT102 protocol or introduces 132-column mode.

The generator needs only Python 3:

    python PICO/tools/build_vt100_font.py
    python PICO/tools/build_vt100_font.py --check

When adding a VGA screen, use the shared renderer's glyph/cell/line helpers
or include the generated font header. Do not add independent application
fonts unless there is a documented need. Keep historical firmware releases
and their prior font data available for comparison.

References for the design:

- [DEC VT100 Technical Manual, chapter 4, raster and dot stretching](https://vt100.net/dec/ek-vt100-tm-002.pdf)
- [DEC VT100 Technical Manual, introduction/specifications](https://vt100.net/docs/vt100-tm/chapter1.html)
- [VT300 graphics programming reference, character sets](https://vt100.net/docs/vt3xx-gp/chapter7.html)
- [VT100 encoding](https://en.wikipedia.org/wiki/VT100_encoding) describes a classic Macintosh font mapping. The firmware uses DEC terminal escape-sequence designation and the existing project cell indices, not that Macintosh code page.
