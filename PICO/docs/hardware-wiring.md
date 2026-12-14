# Hardware wiring — Atari XEGS / Pico 2

![Atari XEGS Pico 2 signal and circuit wiring](images/pico-sio-rs232-wiring.svg)

*Figure 1. Signal-level wiring and documented prototype SIO output circuit; not a certified PCB schematic.*

This guide records the existing prototype, not a newly validated hardware revision. It corrects UART and SPI assignments from the earlier concept illustration. The firmware is unchanged. Check your actual board, module pin labels, supply voltages, and connector orientation before building.

## 1. Atari SIO and UART0

SIO connector signal names are from the Atari's perspective. The SIO bus is asynchronous at 19200 baud; CLOCK, MOTOR, PROCEED and INTERRUPT are not required by this firmware.

| Atari SIO pin | Signal | Pico 2 | Direction / interface |
|---|---|---|---|
| 3 | DATA IN | GP0 (physical 1), UART0 TX | Pico to Atari via 74HCT244N pseudo-open-drain |
| 5 | DATA OUT | GP1 (physical 2), UART0 RX | Atari to Pico via safe 3.3 V input protection |
| 7 | COMMAND | GP2 (physical 4) | Atari to Pico, active low, via safe 3.3 V input protection |
| 4 or 6 | GND | physical 3 GND | Common signal ground |
| 10 | +5 V | Not connected | Independent power supplies |

### 74HCT244N (DIP-20) documented output circuit

| IC pin | Connection |
|---|---|
| 1, /1OE | GP0, with 4.7 kΩ pull-up to 3.3 V |
| 2, 1A1 | GND |
| 18, 1Y1 | Atari SIO pin 3 DATA IN |
| 19, /2OE | +5 V (disable unused bank) |
| 20, VCC | Regulated +5 V |
| 10, GND | Common GND |
| 4, 6, 8, 11, 13, 15, 17 | Unused inputs tied to GND |
| 3, 5, 7, 9, 12, 14, 16 | Unused outputs, no connection |

Place a 100 nF ceramic bypass capacitor between VCC and GND close to the IC. UART TX high disables the buffer (high impedance); TX low enables a low output. Use the original bus pull-up arrangement and verify its operation; do not drive the shared Atari DATA IN line actively high.

The original commissioning notes mention two proposed 1 kΩ series resistors on Atari-to-Pico inputs. Those resistors **are not voltage level shifters**, and the final input protection topology and measured GPIO voltage margins were not established by the commissioning record. Do not reproduce unverified direct 5 V inputs. Use suitable 5 V-to-3.3 V protection/translation with power-off isolation, and confirm input voltage and timing against the Pico 2 electrical limits. The 5 V-powered HCT244 is used for the outbound path only, not as a 5 V-to-3.3 V down-shifter.

## 2. External RS-232 — UART1 and MAX3232

| Pico 2 | MAX3232 module |
|---|---|
| GP4 / UART1 TX (physical 6) | TXIN / T1IN |
| GP5 / UART1 RX (physical 7) | RXOUT / R1OUT |
| 3V3 OUT (physical 36) | VCC (3.3 V-capable module) |
| GND (physical 8) | GND |
| RTS / CTS | Not connected |

MAX3232 T1OUT connects to external receive; R1IN connects to external transmit. For a conventional PC DTE DE-9, these are pin 2 RXD and pin 3 TXD respectively, with signal ground on pin 5. Module connector wiring varies; verify DTE/DCE orientation and any null-modem crossover before connecting. Use a genuine USB-to-RS232 adapter, not a USB-to-TTL cable. Use the module's specified charge-pump capacitors or an assembled module. Never connect RS-232 voltages directly to Pico GPIO.

| Operating mode | Baud | Format |
|---|---:|---|
| Windows file transfer | 115200 | 8N1, no flow control |
| ICET100 VT100/basic ANSI | 9600 | 8N1, no flow control |
| ICE19200 experimental | 19200 | 8N1, no flow control |

UART1 is exclusive to one mode at a time. Finish storage transactions before terminal mode; disconnect the remote transmitter before rebooting into deployment. See [terminal guide](rs232-terminal.md) and [Telnet gateway](../tools/telnet/README.md).

## 3. MicroSD — SPI0

| microSD module | Pico 2 GPIO | Physical pin |
|---|---|---:|
| MISO | GP16 | 21 |
| CS | GP17 | 22 |
| SCK / CLK | GP18 | 24 |
| MOSI | GP19 | 25 |
| 3.3 V | 3V3 OUT | 36 |
| GND | GND | 23 |

Use a 3.3 V-compatible module. Keep SPI wires short and verify rail voltage during SD activity. The original boot-disk guide recommends 100 nF plus 10–47 µF local decoupling if needed. The SD card contains FAT32 storage for ATR images, PICOHD, MIDI and firmware updates.

## 4. USB-MIDI and power

The Pico 2 native USB port is the USB host for a compatible USB-MIDI interface (e.g. LEKATO USB-to-DIN), using a suitable OTG connection. The interface MIDI OUT connects to the sound module MIDI IN, and its MIDI IN to an external controller's MIDI OUT as required. Provide appropriate USB host VBUS power and sufficient regulated supply capacity, avoiding backfeed into a connected PC. The precise physical USB host power injection circuit is not documented here.

The documented prototype uses independent Atari and Pico/interface supplies with common ground. Leave Atari SIO +5 V (pin 10) disconnected. Supply the HCT244 from regulated 5 V, and the MAX3232 and microSD from appropriate 3.3 V supplies. Verify module current, power sequencing and isolation. Complete the power wiring and input protection checks before energising any new build.

## Source and reference notes

- [Original SIO commissioning log](https://github.com/royedmund/Atari-XE-Midi-Player/blob/main/docs/sio-commissioning.md) — prototype wiring and explicitly unresolved electrical checks.
- [Original boot disk hardware guide](https://github.com/royedmund/Atari-XE-Midi-Player/blob/main/docs/boot-disk.md) — microSD wiring.
- [PC serial hardware guide](pc-serial.md) — UART1/MAX3232.
- [SIO firmware](../firmware/sio_update_main.c) and [PC serial firmware](../firmware/pc_serial.c).
- [Official Pico 2 pinout](https://pip-assets.raspberrypi.com/categories/1005-raspberry-pi-pico-2/documents/RP-008301-DS-1-Pico-2-Pinout.pdf), [MAX3232](https://www.ti.com/product/MAX3232).

Only the current BW-DOS repository documentation is changed. The original Atari-XE-Midi-Player repository remains untouched.
