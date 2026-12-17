# Hardware wiring — Atari XEGS / Pico 2 W

```mermaid
flowchart LR
  A[Atari XL / XE / XEGS] -->|DATA OUT and COMMAND| L[3.3 V input protection]
  L -->|GP1 and GP2| P[Pico 2 W W]
  P -->|GP0| B[74HCT244N]
  B -->|DATA IN| A
  P <-->|Wi-Fi · TCP 2350| W[Windows File Manager]
  P <-->|SPI0 · GP16 to GP19| D[microSD]
  P <-->|USB host| M[USB-MIDI interface]
```

Check supply voltages, module pin labels and connector orientation before building.

## 1. Atari SIO and UART0

SIO connector signal names are from the Atari's perspective. The SIO bus is asynchronous at 19200 baud; CLOCK, MOTOR, PROCEED and INTERRUPT are not required by this firmware.

| Atari SIO pin | Signal | Pico 2 W | Direction / interface |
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

The original commissioning notes mention two proposed 1 kΩ series resistors on Atari-to-Pico inputs. Those resistors **are not voltage level shifters**, and the final input protection topology and measured GPIO voltage margins were not established by the commissioning record. Do not reproduce unverified direct 5 V inputs. Use suitable 5 V-to-3.3 V protection/translation with power-off isolation, and confirm input voltage and timing against the Pico 2 W electrical limits. The 5 V-powered HCT244 is used for the outbound path only, not as a 5 V-to-3.3 V down-shifter.

## 2. Wi-Fi

The onboard radio connects to the local network. GP4 and GP5 are unused. See [wireless setup](wifi.md).

## 3. MicroSD — SPI0

| microSD module | Pico 2 W GPIO | Physical pin |
|---|---|---:|
| MISO | GP16 | 21 |
| CS | GP17 | 22 |
| SCK / CLK | GP18 | 24 |
| MOSI | GP19 | 25 |
| 3.3 V | 3V3 OUT | 36 |
| GND | GND | 23 |

Use a 3.3 V-compatible module. Keep SPI wires short and verify rail voltage during SD activity. The original boot-disk guide recommends 100 nF plus 10–47 µF local decoupling if needed. The SD card contains FAT32 storage for ATR images, PICOHD, MIDI and firmware updates.

## 4. USB-MIDI and power

The Pico 2 W native USB port is the USB host for a compatible USB-MIDI interface (e.g. LEKATO USB-to-DIN), using a suitable OTG connection. The interface MIDI OUT connects to the sound module MIDI IN, and its MIDI IN to an external controller's MIDI OUT as required. Provide appropriate USB host VBUS power and sufficient regulated supply capacity, avoiding backfeed into a connected PC. The precise physical USB host power injection circuit is not documented here.

The documented prototype uses independent Atari and Pico/interface supplies with common ground. Leave Atari SIO +5 V (pin 10) disconnected. Supply the HCT244 from regulated 5 V, and the microSD module from a suitable 3.3 V supply. Verify module current, power sequencing and isolation. Complete the power wiring and input protection checks before energising any new build.

## Source and reference notes

- [Original SIO commissioning log](https://github.com/royedmund/Atari-XE-Midi-Player/blob/main/docs/sio-commissioning.md) — prototype wiring and explicitly unresolved electrical checks.
- [Original boot disk hardware guide](https://github.com/royedmund/Atari-XE-Midi-Player/blob/main/docs/boot-disk.md) — microSD wiring.
- [SIO firmware](../firmware/sio_update_main.c) and [Wi-Fi file service](../firmware/pc_files.c).
