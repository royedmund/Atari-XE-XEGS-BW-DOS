# Silent Night | Atari Carol Edition

**Flashing lights** appear on the tree during playback.

[Download CAROL.COM](https://raw.githubusercontent.com/royedmund/Atari-XE-XEGS-BW-DOS/carol-2026/CAROL.COM) · [Download the source ZIP](https://raw.githubusercontent.com/royedmund/Atari-XE-XEGS-BW-DOS/carol-2026/Silent-Night/Silent-Night-Source.zip)

Copy only CAROL.COM to a DOS disk or an accessible BW-DOS directory.
At the BW-DOS prompt type CAROL and press Return. The song starts
automatically. Return restarts it at any time. Esc silences POKEY and
returns to the caller. The final greeting stays up until a key command.
For emulators that filter by extension, a copy named CAROL.XEX works
with the same bytes. Use a DOS boot if you want a DOS return prompt.

Target hardware is a stock 64 KB Atari XL, XE or XEGS with keyboard,
normal Atari OS vertical blank processing and a DOS binary loader.
All sound and graphics come from the Atari. No external files are read
after loading. No cartridge, MIDI interface, VGA, Pico or receiver is
required. The solo tune is Franz Gruber's STILLE NACHT, documented in
[Hymns of the Living Church, 1910, no. 122](https://hymnary.org/hymn/HoLC1910/122).
The melody is set in C and lasts 36 seconds.

## Atari BASIC edition

[Download CAROL.LST](https://raw.githubusercontent.com/royedmund/Atari-XE-XEGS-BW-DOS/carol-2026/Silent-Night/CAROL.LST) · [Read the commented listing](CAROL.txt)

**Flashing lights** appear during playback. Enable Atari BASIC on a 64 KB XL, XE or XEGS with keyboard. Copy CAROL.LST to drive 1 in binary mode. Keep its Atari end-of-line bytes ($9B) intact. Save any BASIC work first because NEW clears the program in memory. At READY, enter each line separately.

```basic
NEW
ENTER "D1:CAROL.LST"
RUN
```

Allow time for the tree to load. The display goes blank briefly while BASIC fills screen memory. Playback starts automatically. Press **Return** to restart or **Esc** to silence POKEY and return to BASIC. After the last note the greeting stays on screen. Use Esc to exit cleanly before saving.

For faster loading next time, use `SAVE "D1:CAROL.BAS"` on a writable disk, then `RUN "D1:CAROL.BAS"` on future visits. CAROL.txt is the same listing with ordinary text line endings for reading on a computer.

The program runs entirely in Atari BASIC. All music and graphics are embedded. It needs no COM file, machine-language helper or build tools.

* Lines 40–310 reserve space in a string for a 1 KB aligned font, detect PAL or NTSC, unpack the scene and switch 23 rows to ANTIC mode 4. The last row stays in text mode.
* Lines 330–620 play all 12 measures. The low byte of RTCLOK drives absolute note deadlines, including wraparound. BASIC polls the clock, so attacks and fades can vary by a few frames. The colours cycle by note.
* Lines 800–980 handle cleanup, bulb changes and centred captions.
* Lines 1000 onward hold glyphs, 46 note records and the screen map derived from tree.py and score.py. Each note gives two frequency divisors, duration in sixteenths, ornament character and colour. Each map character indexes the dictionary starting at ASCII 65.

## Build and test the assembly edition

Open this directory or extract the source ZIP, then open a shell in the folder containing build.py.
Use Python 3.10 or newer. In Windows PowerShell paste this single line.

    py -3 -m pip install py65==1.2.0; py -3 build.py; py -3 test.py

On Linux or macOS, in a Python virtual environment, use this line.

    python3 -m pip install py65==1.2.0 && python3 build.py && python3 test.py

The build writes CAROL.COM in this directory. test.py rebuilds it too.
Run with assertions enabled. No separate cross-assembler is required.

## Start experimenting

* In build.py change the palette array. Its bytes are PF0 (branches),
  PF1 (warm bulbs and footer brightness), PF2 (blue and footer hue),
  PF3 (ornaments and star), and background. The colours array takes
  over PF3 on each attack. Repeat a single colour there for a steady star.
* In tree.py change WIDTH from bottom to top, keeping 15 values in
  the range 1 to 20. Each glyph uses eight rows of four base-4 digits.
  letters.bin holds the first 64 glyphs from the Christmas Special font.
  Dynamic tiles use codes 1 through 15, leaving letters and digits intact.
* In player.asm the decay loop runs every fourth frame. The low nibble
  of the control byte is volume. Change the comparison from $a5 to
  $a4 for a quieter sustain. Keep the high nibble at $a for pure tones.
* In build.py edit the two caption strings. Use up to 40 characters
  from uppercase letters, digits and spaces. Leave margins for TV overscan.

## From the score to sound registers

score.py contains one verse in 6/8. Each measure totals 12 sixteenths.
BPM counts dotted quarters. The event generator supplies absolute times,
a register offset of 4 for the upper channel pair, pitch numbers and
velocity. Zero velocity ends a note. row() maps C4 through F5 onto
the tree. Adjust the range if you experiment with other pitches.
The bass pair is reserved and silent. No MIDI file is used.

Each seven-byte event stores the absolute video frame (little-endian
word), POKEY register offset (0 or 4), frequency divisor (little-endian
word), control byte (zero on release) and last byte index of the tile.
A frame word and $FF terminate the stream. Each system has its own
clock-derived tuning and frame times. The timing loop polls OS RTCLOK
and consumes every event due in the frame, including simultaneous ones.

AUDCTL $78 joins channels 1+2 and 3+4 at the CPU clock. The divisor
is round(clock / (2 * frequency)) minus 7. Only AUDC2 and AUDC4
have volume. The two low channels supply the low divisor bytes.
STIMER is strobed on setup and exit only. The player assumes normal
DOS sound defaults on return and leaves the channels muted.

## Memory map and source guide

| Address | Use |
| --- | --- |
| $02E0 | DOS RUNAD pointing to $4000 |
| $4000 | player.asm, variables, colours, two tile patterns and captions |
| $4800 | PAL events |
| $5E00 | NTSC events |
| $7300 | ANTIC display list, 23 mode 4 lines and one mode 2 footer |
| $7400 | 40 by 24 screen, footer at $7798 |
| $7800 | 1 KB character set, animated tiles at $7808 through $787F |

build.py assembles one instruction at a time with py65. Put labels
on separate lines with a trailing colon. Use hexadecimal numeric
operands, or a label with an optional decimal +offset and X or Y index.
Data labels are defined in assemble(). The first pass determines
addresses. The second resolves references and checks branch ranges.
The stream reader modifies the address operand at fetch in RAM.
Changing a stream base also requires changing the corresponding high
byte in restart. Keep both streams page aligned.

test.py loads the actual segmented executable into py65 and drives
RTCLOK, the GTIA region byte and keyboard input. It checks the active
pitches, silences, lit tiles, completion, restart, stack balance and
restoration of display shadows. It does not emulate analog sound,
ANTIC DMA, OS interrupts or real display timing. Test on hardware
before relying on a particular TV colour or audio level.
