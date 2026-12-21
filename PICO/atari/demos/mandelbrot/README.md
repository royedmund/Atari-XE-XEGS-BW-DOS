# PICO / VGA Mandelbrot

Two working-example clients for the GFX1 VGA protocol in development
firmware **0.7.41**. Use the original RGB111 wiring and a matching VGA
firmware build. They do not require Wi-Fi or MIDI.

![Expected 6502 demo output, calculated from the same fixed-point formula](mandel.png)

The preview is a software rendering, not a photo of real hardware.

## BW-DOS and Atari BASIC

Copy MANDEL.LST (ATASCII EOL $9B, keep binary) to D2:>TOOLS.
With Atari BASIC enabled and at the READY prompt:

```basic
NEW
ENTER "D2:>TOOLS>MANDEL.LST"
RUN
```

The listing includes the generated PICOBUS BASIC library. Do not load
another copy. Line 50 uses DX=2 for a faster 40 × 30 sample preview
enlarged to 640 × 480. Use `50 DX=1:REM FULL DETAIL` for 80 × 60 samples,
then RUN again. The original Atari BASIC interpreter is slow for
mathematics; rows appear as they complete. There is no measured
hardware rendering time yet. SELECT aborts or releases the finished
picture. If interrupted by BREAK, execute `OP=102:GOSUB 8500` at READY
or allow the graphics lease to expire.

## Machine-code version

With BASIC disabled, copy MANDEL.COM to D2:>TOOLS and run:

```text
D2:>TOOLS>MANDEL
```

It computes 80 × 60 samples at 24 iterations using signed Q6 arithmetic
and square tables in original 6502 code, plotting each sample as a
solid 8 × 8 block (640 × 480 VGA). Code starts at $4000 with a packet
buffer at $6000; do not run with a conflicting resident application.
The Atari composite screen shows status and SELECT exits.
The Pico drives the monitor while the CPU calculates. The full image
requires just 60 tile-row writes; no individual pixels travel over SIO.
The 6502 and BASIC versions are the same integer approximation to
the mathematical Mandelbrot set, not precision fractal zoom tools.

## Development

- [Readable Atari BASIC source](mandel.bas.txt)
- [Native 6502 generator and BASIC source generator](../../../tools/build_mandel.py)
- [Common graphics protocol specification](../../../docs/vga-gfx.md)

```sh
python PICO/tools/build_mandel.py
python PICO/atari/demos/mandelbrot/test_mandel.py
```

The host test executes the .COM in py65 and compares all 4,800 sample
colours against the same Q6 reference. It also checks unsupported
firmware, error and SELECT paths. Separate C tests exercise the VGA
renderer and SIO handler. Physical testing of the new firmware and
the BASIC interpreter is outstanding.
