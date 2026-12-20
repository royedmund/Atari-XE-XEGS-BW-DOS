# VGA and serial wiring

Power off before wiring. Check board revision and physical pins.

```text
Pico 2 W          Series resistor       VGA/PS2 board, 20-way header
GP10  pin 14          330 ohm            12  R
GP11  pin 15          330 ohm             9  G
GP12  pin 16          330 ohm            10  B
GP15  pin 20          100 ohm             7  VGAHS
GP14  pin 19          100 ohm             8  VGAVS
GND   pin 18          direct              3  GND
```

Check the board labels against the photo. Leave VCC, PS/2 and all
numbered colour inputs open. Use one resistor per signal. The R G B
header positions on the supplied Waveshare drawing connect to the VGA
analogue nets. Never drive these directly from 3.3 V GPIO. With both
75 ohm shunts (board and display), expect about 0.34 V peak and reduced
brightness. With just the monitor termination expect about 0.61 V.
Confirm the fitted parts on your board before making any changes.
Use short leads and check that GP10–12 and GP14–15 are free. Connect
Atari composite directly to the Sony. No connection to Atari video
is required on the Pico. Set the monitor to VGA.


## Serial

SER80 uses separate GP4 TX (pin 6), GP5 RX (pin 7) and GND (pin 8).
Cross TX/RX to a 3.3 V TTL serial adapter or use a 3.3 V MAX3232
interface for RS-232. Never connect RS-232 voltage to the Pico pins.
Leave adapter power disconnected. UART0 remains dedicated to Atari SIO.
9600 baud, 8N1, no handshake, remote echo, RETURN sends CR.

Use `SerialTest.ps1 -Port COM12` only for the separately connected adapter.
