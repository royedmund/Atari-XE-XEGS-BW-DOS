# VGA 0.7.42 — original eight-colour connection

Keep the original GP10–12 RGB wiring. Disconnect power before changing connections. The 0.7.37–0.7.39 RGB332 board uses different wiring. Do not mix those installations. These numbers identify the Waveshare VGA/PS2 board 20-way header.

| Signal | GPIO | Pico physical pin | Series resistor | Header pin |
|---|---|---:|---:|---:|
| Red | GP10 | 14 | 330 Ω | 12 |
| Green | GP11 | 15 | 330 Ω | 9 |
| Blue | GP12 | 16 | 330 Ω | 10 |
| VSYNC | GP14 | 19 | 100 Ω | 8 |
| HSYNC | GP15 | 20 | 100 Ω | 7 |
| Ground | GND | 18 | Direct | 3 |

Check your board revision. Keep the three series resistors on the analogue inputs. Leave VCC, PS/2 and the numbered resistor-ladder inputs disconnected. VGA leaves GP6–9 and GP13 alone. The Atari composite monitor stays connected independently.

After upgrading with PICOUPD and confirming version 0.7.42 on composite, run VGA8. The bars from left to right are white, yellow, cyan, green, magenta, red, blue and black. SELECT exits. The original 256-colour wiring and driver are preserved in repository revision 826057ff187442e0b0458fd8cb7835b250e2a35e for future boards.
