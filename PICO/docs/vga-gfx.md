# GFX1 · 640 × 480 VGA plotting

**VGA development firmware 0.7.41, Pico 2 W, RGB111 wiring.**
GFX1 is an additive PICO Bus 1.1 service. The standard non-VGA firmware
does not implement it. No new pins or Atari display mode are required.
The Atari supplies coordinates and colours, the Pico renders into its
existing PIO/DMA VGA framebuffer on core 0. Coordinates start at the
top left, x=0–639 and y=0–479. The Atari composite display remains
available for instructions, progress and keyboard input.

GFX1 retains RGB332 input bytes for compatibility. Output uses the highest bit of each component on GP10–12.
Every pixel has independent red, green and blue bits. Eight pixels occupy the low 24 bits of each DMA word. A point update preserves adjacent colours.
There is no independent 8-bpp pixel framebuffer, flood fill, readback or
arbitrary blit in GFX1. Filled rectangles and circles are available.
The proposed 16-colour independent-pixel framebuffer remains future work.

## Session lifecycle and compatibility

The [PICO Bus programming guide](protocol.md) describes SIO framing and
the complete common SDK. Use the RT1 discovery call (ID 2) from idle;
byte 36 bit 4 advertises GFX1 beginning with VGA 0.7.38. This is additive
to the existing capability bits. ID 100 is the definitive GFX probe and
can be used from idle on old firmware (handle NAK). It is passive on GFX1
firmware. Do not probe an unknown firmware while an unrelated service is
active. ID 100 only refreshes an already-open graphics lease; it never
acquires the display or starts Wi-Fi or USB.

| SDK ID | Native binding | AUX1 | SIO |
|---:|---|---:|---|
| 100 | vga_gfx_probe | 0 | $74 read 12 |
| 101 | vga_gfx_open | 1 | $74 read 12 |
| 102 | vga_gfx_close | 2 | $74 read 12 |
| 103 | vga_clear | 0 | $75 write 84 |
| 104 | vga_point | 1 | $75 write 84 |
| 105 | vga_line | 2 | $75 write 84 |
| 106 | vga_box | 3 | $75 write 84 |
| 107 | vga_fillbox | 4 | $75 write 84 |
| 108 | vga_circle | 5 | $75 write 84 |
| 109 | vga_fillcircle | 6 | $75 write 84 |
| 110 | vga_tile_row | 7 | $75 write 84 |
| 111 | vga_text | 8 | $75 write 84 (0.7.39+) |

All operations use device $6D, unit 1, AUX2=0, OS timeout 2.
Native routines return A=1 for accepted transport (otherwise 0);
BASIC returns ST=1 or an error status. Control reads also validate
the first five bytes. Check byte 5 separately after open or probe.

| Offset in control reply | Meaning |
|---|---|
| 0–3 | ASCII GFX1 |
| 4 | ABI version 1 |
| 5 | 0 idle, 1 graphics active |
| 6–7 | Width (640, little endian) |
| 8–9 | Height (480, little endian) |
| 10 | Horizontal attribute group width (8) |
| 11 | Write block length (84 bytes) |

1. Start from an idle foreground client. Probe, verify the reply, and
   check byte 5 is 0. Open acquires PIO, DMA and VGA pins, then clears the
   framebuffer to black. Failure (resources in use, active Wi-Fi/MIDI
   playback, live MIDI/GAIA, SD transfer or firmware maintenance) leaves
   the existing owner alone. Duplicate open does not clear the display.
2. Submit complete draw packets; firmware validates the entire payload
   before modifying the screen. The Pico sends COMPLETE only after drawing.
   No asynchronous data arrives on SIO. There is no SD or flash write.
3. Refresh with drawing or ID 100 within 120 seconds (the demos renew
   approximately once per second after finishing). The long lease permits
   interpreted BASIC calculations. RT1 discovery remains passive and sets
   byte 37 bit 1 to indicate the graphics display session.
4. Close (102) on normal exit, SELECT, and failures after an attempted
   open. Close is idempotent and releases VGA; it does not stop another
   service. If Atari BASIC BREAK bypasses cleanup, another non-GFX SIO
   transaction (except passive RT1 and the 0.7.39 MUS1 service), reset or lease expiry releases the session. Disk SIO
   deliberately ends GFX before proceeding. Load required files first.
   A lost reply can be retried with the same packet. Do not replay a
   draw after opening a new session without reconstructing the scene.

## Primitive packet

For IDs 103–109, fill bytes 0–8 and zero bytes 9–83. Every operation
carries an explicit RGB332 colour, avoiding hidden drawing state.

| Offset | Field | Meaning |
|---:|---|---|
| 0–1 | X1 | Unsigned little-endian |
| 2–3 | Y1 | Unsigned little-endian |
| 4–5 | X2 or radius | Unsigned little-endian |
| 6–7 | Y2 | Unsigned little-endian |
| 8 | Colour | RGB332: red bits 0–2, green 3–5, blue 6–7 |
| 9–83 | Reserved | Zero |

CLEAR takes zero coordinates. POINT uses X1/Y1 and zeros X2/Y2. LINE
uses two inclusive endpoints, in either order. BOX and FILLBOX use
inclusive ordered top-left and bottom-right endpoints. CIRCLE and
FILLCIRCLE use X1/Y1 as centre and X2 as radius (0–639), Y2=0. The
circle edge clips at the screen boundaries. Other out-of-range
coordinates, unknown opcodes, nonzero reserved bytes, reversed rectangle
bounds or malformed SIO data cause rejection without drawing.

ID 110 is the efficient tile-row primitive:

| Offset | Field |
|---:|---|
| 0–1 | Starting Y (0–479, little endian) |
| 2 | Row height (1–255, Y + height ≤480) |
| 3 | Zero |
| 4–83 | 80 RGB332 colours, one for each horizontal 8-pixel group |

Every tile is filled independently, without attribute clashes. For example
Y=16, height=8, first colour 7 draws a solid red square at (0,16)–(7,23).
No extra framebuffer is allocated. An 84-byte packet replaces eighty
individual filled-box SIO calls and is appropriate for BASIC and native
data visualisation.

## Text packet (0.7.39+)

ID 111 draws the existing terminal font at row 0–29 and column 0–79
using 8×16 pixel cells. Offset 0=row, 1=column, 2=RGB332 foreground,
3=RGB332 background, 4–83=one or more printable ASCII bytes (32–126)
followed by zeros. The string must fit the remaining columns, and all
bytes after the first zero must be zero. No wrapping or markup.
The packet is validated before drawing. This is additive: the GFX1
signature and operations 100–110 are unchanged. Check version 0.7.39
or newer and the VGA build before trying ID 111. GFX1 and MUS1 may
coexist in the same foreground app; see [Media SDK](media-sdk.md).

## BASIC plotting

Load [PICOBUS.LST](../sdk/PICOBUS.LST) using ENTER. Replace the loader's
lines 10–90 with this example (keep lines 8000 onwards). Run with BASIC
enabled under BW-DOS. White is 255, black 0, red 7, green 56, blue 192.
SELECT releases the display.

```basic
10 GOSUB 8000
20 OP=100:GOSUB 8500
30 IF ST<>1 THEN PRINT "GFX REQUIRED":END
40 IF PEEK(B+5)<>0 THEN PRINT "BUSY":END
50 OP=101:GOSUB 8500:IF ST<>1 THEN GOTO 180
60 FOR K=0 TO 83:POKE B+K,0:NEXT K
70 POKE B+8,192:OP=103:GOSUB 8500
80 IF ST<>1 THEN GOTO 180
90 POKE B,40:POKE B+2,40:POKE B+4,200
100 POKE B+6,120:POKE B+8,255:OP=106
110 GOSUB 8500:IF ST<>1 THEN GOTO 180
120 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 180
130 OP=100:GOSUB 8500
140 IF ST<>1 OR PEEK(B+5)<>1 THEN GOTO 180
150 FOR K=1 TO 100:NEXT K:GOTO 120
180 OP=102:GOSUB 8500:END
```

For x or y over 255, store the low byte `N-256*INT(N/256)` and the
high byte `INT(N/256)`. The PICO Bus BASIC loader reserves B$, B,
C$, D$, TS$ and working variables. Do not reuse them. Control replies
overwrite the first 12 bytes of the common buffer. Zero and repack a new
draw payload after each control read.

## Native 6502

The native generator emits the same bindings:

```python
from asm6502 import ASM
import pico_protocol as api
a = ASM(0x4000)
api.bind(a, 0x6000, 84, 'vga_gfx_probe', 'vga_gfx_open',
         'vga_clear', 'vga_fillbox', 'vga_tile_row', 'vga_gfx_close')
```

Use JSR api_vga_gfx_open, etc. Reserve writable code and an 84-byte
buffer at $6000, check A=1 and byte 5 for open, then fill the packet
before each write. SIO owns the DCB and registers are scratch.
A caller may use its own assembler with the same documented DCB values.

## Complete examples

[MANDEL.LST and MANDEL.COM](../atari/demos/mandelbrot/README.md) calculate
a Mandelbrot set on the Atari, with the eight-colour palette and Pico
hardware-rendered tile rows. The BASIC source is plain text and a
self-contained ATASCII listing. The machine-code generator uses the
common SDK and a signed Q6 square-table algorithm; the Atari calculates
each colour. No specialised Mandelbrot firmware opcode exists.

Tests exercise all pixels of the native demo with py65, SIO DCBs,
unsupported firmware, failure/SELECT recovery, primitive rendering and
DMA packing, malformed packets, checksum/timeouts and display admission.
Actual Pico timing, colour, Atari BASIC interpreter and DOS return
still require physical commissioning.

### Music applications on 0.7.41

MIDIDRUM, MIDISONG and MIDISFX renew their VGA display separately from the music session. Each checks the middle byte of RTCLOK while polling, including the RD-6 confirmation prompt. After eight ticks of this byte (about 34–41 seconds), GFX1 probe refreshes the 120-second lease. A valid response has byte 5 set to 1. MIDISONG and MIDISFX retain composite control if the probe fails. MIDIDRUM releases its sessions and displays an error. MIDISYN also checks its idle probe and the result of repainting the VGA panel. No new public operations or disk writes are involved.
