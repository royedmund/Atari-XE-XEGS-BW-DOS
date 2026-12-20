# VGA 0.7.37 · 256-colour RGB332

**Power off and disconnect USB power before rewiring.** Use the Waveshare
VGA/PS2 Board schematic dated 26 Nov 2013, page 1, 16BitI/O header.
Check pin 1 and verify the board revision before connecting. Header numbers
below refer to the 20-way header, never to the monitor connector.
[Pico 2 W pinout](https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008305-DS-1-pico-2-w-pinout.pdf)

Remove the old three colour leads and external 330 Ω resistors from
header pins 9, 10 and 12. Those are analogue nets. **Never connect a
GPIO directly to any of those three pins.** The numbered inputs below
already have series resistance on the board. Use short wires.

| Signal | Pico GPIO | Pico physical pin | Header | Connection |
|---|---|---:|---:|---|
| R0 | GP6 | 9 | 19 | Direct |
| R1 | GP7 | 10 | 17 | Direct |
| R2 | GP8 | 11 | 15 | Direct |
| G0 | GP9 | 12 | 13 | Direct |
| G1 | GP10 | 14 | 14 | Direct |
| G2 | GP11 | 15 | 11 | Direct |
| B1 | GP12 | 16 | 18 | Direct |
| B2 | GP13 | 17 | 16 | Direct |
| VS | GP14 | 19 | 8 | 100 Ω series |
| HS | GP15 | 20 | 7 | 100 Ω series |
| GND | GND | 18 | 3 | Direct |

Leave B0 (20), VCC (1, 2), PS/2 (5, 6) and analogue G, B, R (9, 10, 12)
open. Header 4 is an optional second ground. No power is needed for the
passive ladders. Leave GP0–2 for Atari SIO and GP16–19 for SD. Use the
Atari composite monitor for boot, updates and session control.

## What to expect

The two 1 kΩ resistors in parallel on each high input give 500 Ω.
Middle and low inputs use 1 kΩ and 2 kΩ. Red and green have weights
4:2:1. Blue uses the top two inputs for weights 2:1. With the board's
75 Ω shunt and a 75 Ω monitor the effective load is 37.5 Ω. Ideal
full scale at 3.3 V is about 0.38 V red/green and 0.33 V blue.
White may look dim and slightly warm. If the board shunts are absent
the same estimates are 0.69 V and 0.61 V. Verify the fitted circuit.
Do not bypass the ladder, add 5 V or remove parts to increase brightness.

GFX1 graphics firmware 0.7.38 uses exactly the same wiring.

## Commissioning

1. Back up the card and existing image. With both devices off, wire the
   new header. Do not launch VGA with a mismatched build. Use Atari
   composite and PICOUPD to install the matching RGB332 ATARISIO.UPD (0.7.37 or newer)
   on a compatible earlier A/B installation. Check the firmware ID.
2. Copy VGA256.COM and ANSI80.COM to D2:>COMMS or use the clean image on
   a spare card. Never overwrite an image containing your work.
3. Run VGA256. The 16 × 16 chart runs from code 0 to 255, left to right,
   top to bottom. Red increases over eight columns, green over eight
   groups of eight, and blue every four rows. The first square is black.
   Check wiring if a level repeats, colours swap or sync drops.
4. SELECT exits. Start ANSI80 for Telnet. Check text, scroll, alternate
   page, colour gradients and MIDI playback after exit. Physical timing,
   analogue levels and monitor compatibility still need bench testing.

![Modelled chart using ideal full-range RGB](https://raw.githubusercontent.com/royedmund/Atari-XE-XEGS-BW-DOS/main/PICO/docs/images/rgb332.png)

This preview decodes the firmware's output words with idealised levels.
Monitor brightness and colour balance depend on the board and display.
