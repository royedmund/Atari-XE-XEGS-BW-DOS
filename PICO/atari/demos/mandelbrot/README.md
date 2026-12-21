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

## Read the picture one point at a time

Open [the BASIC listing](mandel.bas.txt) on a PC or type `LIST 120,310`
on the Atari. Start with the two loops. Line 120 chooses a row and
line 140 chooses a column. Everything between 150 and 240 answers one
question for that position. **What colour goes here?** Line 250 saves
the answer. Only line 300 sends the finished band to the Pico.

### Follow one green square

Take column `MX=72` and row `MY=30` in the default preview. Lines 130
and 150 give `CX=-160+3*72=56` and `CY=-90+3*30=0`. Together these
two numbers describe a fixed point called **C**. The program counts in
sixty-fourths, so 56 means 56/64 or 0.875. This convention, called Q6
here, lets the 6502 do the calculation with whole numbers.

Now start a second point **Z** at (0,0). Repeatedly square Z and add C.
For this example the vertical component stays zero, so you can follow
the whole calculation with just the horizontal component.

| Updates so far (`IT`) | Old `ZX` | `XX=INT(ZX*ZX/64)` | New `ZX=56+XX` |
|---|---:|---:|---:|
| 0 | 0 | 0 | 56 |
| 1 | 56 | 49 | 105 |
| 2 | 105 | 172 | 228 |

Line 210 sees that 228 will not fit in a signed byte (−128 to 127).
It jumps to 240 with `IT=3`. Count from zero in line 7900 and you get
`PA(3)=56`, the code for green. The two 56s are a coincidence. The
first measures a position and the second selects a colour.

Away from the centre line, both parts of Z change. Line 190 saves the
new horizontal value in `ZZ` because line 200 still needs the old one.
Try expanding `(X+Y)*(X+Y)-X*X-Y*Y` on paper. The two squares cancel,
leaving `2*X*Y`. That lets the 6502 reuse its square tables. Rounding
each square separately can change the answer slightly.

Line 170 also tests the distance from zero. Squaring the radius of 2
and scaling by 64 gives 256. The demo treats reaching this threshold
as escape. A point that passes both tests for 24 updates gets black.
That means only that we stopped looking.

### Follow the same square to VGA

`B` is the address of a reusable block of memory. `POKE` writes one
byte and `PEEK` reads one. Offsets below count from zero.

| Offset from B | Contents for this band | BASIC line |
|---|---|---|
| 0, 1 | 240, 0 for the top pixel row, 8 × 30, low byte first | 280 |
| 2, 3 | 16 pixels high, then a reserved zero | 290 |
| 4 through 83 | 80 colour bytes, each covering 8 pixels across | 250 |

In preview mode each sample fills two columns. Our green goes into
`B+76` and `B+77`, covering pixels 576–591 across and 240–255 down.
When all 80 bytes are ready, operation 110 sends the 84-byte packet
over the Atari serial I/O connection (SIO). The next band reuses the
same memory. That is how the Atari draws a whole screen with one small
buffer.

### Make your own picture in two lines

After loading the listing, enter these two extra lines at READY and run it.

```basic
151 CC=7:IF MX>=40 THEN CC=192
153 GOTO 250
RUN
```

Each sample starts red. From halfway across it turns blue. The jump
skips the fractal calculation and uses the original drawing, keyboard
and cleanup code. Try changing 40 to 20 to move the dividing line.
Press SELECT to finish. Enter `151` and `153` separately without any
text after them to delete your additions, then type `RUN` again.

### Where do the numbers at the end go?

Read [the annotated 6502 instructions](MANDEL.6502.txt) beside the BASIC
listing. The left columns show addresses and machine bytes. The right
side tells you what each group of instructions does.

- **Part 1** follows the 88 bytes in lines 9000–9084. BASIC puts them
  in `C$`. At line 8550, `USR` runs them. The routine takes six numbers
  from the stack, fills the operating system's device control block
  and calls SIO. Its answer comes back in `ST`. A value of 1 means success.
- **Part 2** follows the separate COM program. Look for `row_loop` and
  `col_loop` alongside lines 120 and 140, then `escape` and `iterate`
  alongside lines 150–240. Follow `api_vga_tile_row` for line 300.
- **Part 3** covers the shared clock routine. You can skip it here.
  The records starting at 10000 describe bus operations. These are
  lookup data, so they have no 6502 instructions to decode.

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

Edit the BASIC text in `basic()` in the generator to keep changes across
builds. The generator adds the shared library and writes both line-ending
formats. The extra REM lines take memory and may slow interpreted BASIC.
The native program uses `native()` in the same file. If machine code
changes, update the annotated reading copy too. The test checks its
addresses, bytes and mnemonics against the generated code.

Run these commands from the project root with Python and py65 1.2.0.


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
