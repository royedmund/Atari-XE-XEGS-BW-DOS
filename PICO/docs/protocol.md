# Atari ↔ Pico programming guide

**PICO Bus 1.1 · application ABI 1 · RT1 telemetry**
[Operation catalogue](protocol-calls.md) · [Machine-readable registry](../sdk/bus-v1.json) · [BASIC listing](../sdk/picobus.bas.txt) · [RT1 fields](realtime-bus.md) · [Native calls](pico-bus.md)

Start here when building an Atari application. Use the public operation name in a
6502 generator or the stable numeric ID in Atari BASIC. Both produce the same
Atari OS Device Control Block (DCB). An operation ID belongs to the application
interface. The wire command is a separate field, so many IDs can use one command.

```mermaid
flowchart TB
    A["Atari BASIC · GOSUB 8500 / USR"] --> C["PICO Bus v1 operation registry"]
    B["Native 6502 · JSR api_name"] --> C
    C --> D["Atari OS SIOV $E459 · device $6D · unit 1"]
    D -->|"Command, AUX and optional write block"| P["Pico 2 W dispatcher"]
    P -->|"ACK, completion and optional read block"| D
    P <--> S["SD · FatFs /TRANSFER"]
    P <--> N["TCP/IP · Telnet, FTP, time, ping"]
    P <--> V["VGA · music and terminal displays"]
    P <--> U["UART · serial terminal"]
    P <--> M["USB MIDI · player, live input, sequencer, GAIA"]
    P --> R["RT1 · capabilities, ownership, clock, peaks"]
    R --> D
```

## How a call travels

The Atari initiates each transaction. The Pico processes MIDI timing and buffers
input independently between calls. An Atari application sends commands, reads
results and polls for new events. One foreground caller owns SIO at a time.
Keep SIO out of interrupt handlers. A blocking OS call can delay the next screen
refresh. There is no guaranteed interrupt latency or unsolicited Pico transfer.

| DCB address | Meaning | Value |
|---|---|---|
| $0300–01 | Device, unit | $6D, 1 |
| $0302 | Command | See catalogue |
| $0303 | Direction before call, OS status afterwards | $40 read from Pico, $80 write to Pico. Success is 1 |
| $0304–05 | Buffer address | Low byte first |
| $0306–07 | OS timeout and unused byte | Catalogue timeout value, 0 |
| $0308–09 | Data length | Exact byte count, low byte first |
| $030A–0B | AUX1, AUX2 | Fixed arguments or caller bytes |

The five-byte wire command contains device, command, AUX1, AUX2 and checksum.
The OS manages framing, end-around-carry checksums and retries. A read returns
ACK ($41), COMPLETE ($43), data and checksum. For a write, command ACK precedes
the data and checksum, then data ACK and completion. NAK ($4E) or error ($45)
can signal rejection. Never parse stale buffer contents following an error.
An acknowledged command may queue work. Check the service result before assuming
that playback, connection, patch capture or file creation has finished.

## Find the right service

| ID | Purpose | Availability and ownership |
|---|---|---|
| 1–4 | Identify, RT1 discovery, USB state, combined player snapshot | RT1 on standard 0.7.20 and VGA 0.7.35. Only ID 2 is a passive cross-session probe on RT1 firmware |
| 10–17 | Native SD file access | FAT /TRANSFER, one open handle, staged create only |
| 30–41 | MIDI receive, thru, catalogue and playback | USB MIDI session |
| 42–46 | Recorder and sequencer | Transport requires active AXIOM mode |
| 47–53 | GAIA jobs, profiles and instrument details | GAIA-capable firmware and suitable hardware |
| 60–70, 77 | Network session, commands, keys and output | Wi-Fi build. Configure WIFI.CFG first |
| 71–76 | VGA Telnet, serial terminals and tests | VGA build only |
| 80–85 | VGA player screens, selection, VU and routing | VGA music build only |

Start from idle. Use ID 2 for discovery. Byte 36 bits 0–3 advertise combined
player, RX, Wi-Fi and GAIA respectively. Byte 37 bits 0–2 indicate MIDI active,
Wi-Fi/session active and maintenance busy. The session bit also covers a VGA
serial session. An unset bit means the operation cannot be assumed available.
The current mask does **not** identify every optional device or the VGA build.
Use the installed build profile, check each response and handle rejection.
On older firmware probe only at idle. A legacy dispatcher may close a session
on an unknown command. ID 1 returns version bytes 4, 5 and 7. Use this for
identification because some VGA screens retain an earlier hard-coded version.

### Native SD example

1. Call 10. Check byte 6 for idle (0), importing (1) or exporting (2).
2. With no open file, call 17 with the zero-based entry number in AL/AH.
   Byte 0 is entry (0), end (1) or error/limit (2). Bytes 1–13 contain
   the zero-padded name. Bytes 14–17 hold the little-endian file size.
3. Copy a canonical uppercase 8.3 filename to bytes 0–12, padding with zeroes.
   Use 11 to open for reading or 13 to create a new file. The first character
   must be a letter. Use letters and digits only, with an optional extension.
4. Call 12 to read or 14 to write. AL/AH form the little-endian block number
   starting at zero. Byte 0 is the valid count, byte 1 is zero and bytes
   2–129 hold the data. Reads return zero at EOF. Writes use 1–128 bytes
   sequentially and a short block ends the data. Clear unused bytes.
5. Close a read with 15. Commit a successful export with 16. Use 15 to
   abandon an incomplete export. On uncertain completion inspect SD state
   before retrying. The staging file is XFERPART.TMP.

These are native FatFs calls. Existing BW-DOS volumes retain their own
disk SIO device IDs and write protections. Arbitrary FAT paths, raw sectors
and overwriting existing files are outside this application API.

### Network, serial and VGA

Start with 65 for network status, 64 for Telnet, 70 for wide Telnet,
66 for network time, 67 for FTP or 69 for ping. Use 61 for a join request,
63 to request clock synchronisation in time mode, and 68 to start the configured
FTP download in FTP mode. Poll with 60. Send one key with 77 in a supported
session. Close with 62 on all exit paths. Poll comfortably inside the current
three-second lease. WF1 bytes 3 and 4 indicate online and connected. Byte 5
usually identifies a screen row, byte 7 the display mode and bytes 8–47
carry display data. Check the mode and row bounds before drawing. Packed wide
updates use the dedicated [terminal decoder](../tools/telnet80.py).

For WF1 commands, alternate AUX2 between $58 and $59. Keys use $5A and $5B
with the same alternating low bit. Reuse a tag for an OS retry. The firmware
caches the last tag/argument pair. BASIC toggles TG automatically. Native
callers supply the low bit in X for each new request.

71/73 start 80×25/30 VGA Telnet. 72/74 start the corresponding UART terminal
at 9600 8N1. 75/76 start diagnostic screens. Verify byte 7 equals 86 on a VGA
session. These are managed terminal sessions. The available TCP/IP operations
do not expose arbitrary socket handles, and there is no transparent binary
UART stream or arbitrary VGA framebuffer in this ABI. See the [terminal
guide](../experimental/VGA/terminal.md) and [Wi-Fi guide](wifi.md).

80 opens the VGA music screen. 81 opens VGAMULTI and can send SC-55 setup
messages. Use 83 for the selected row and 85 while stopped for a source
selection (0–15), policy cycle (16–31) or reset (32). Check META bytes 4
and 5 against AUX2 and AUX1. 84 reads the 24-byte VU16 frame with channel
levels at 8–23. Stop playback before closing the screen with 82. The full
player additionally uses specialised catalogue and routing calls in
[the VGA client](../experimental/VGA/build.py).

### MIDI and asynchronous work

- Browse with 35 and AL=0 to refresh. Read a slot with AL=1–64, select it
  with 36, then poll 39 until the state is loaded (2). Check USB readiness.
  Use 37 to play or 41 to suppress channel 10. State 3 means playing, 4 done,
  6 error. Use 38 to stop. Check error byte 5.
- During active MIDI playback use 4 for RT1 clock and interval peaks. If
  unsupported use 40 plus 53 with AL=1–16. Only one consumer may drain peaks.
  RT1 byte 35 wraps modulo 256 and counts replies, not individual notes.
- 30 checks input. 31 drains up to six events. 33/34 drain while requesting
  piano/AXIOM mode. Keep polling the chosen mode within the two-second lease.
  RXM! byte 6 is event count and byte 7 is remaining depth. From byte 16,
  each eight-byte event has a little-endian millisecond timestamp and four
  USB-MIDI bytes. Watch drop and malformed counters at 8 and 12. Stop active
  recording before 32 releases input and discards pending events.
- For GAIA, submit a job once and use 47 to poll. Check operation and state
  before reading the payload. A successful SIO exchange alone does not mean
  a device completed its job. See [PICO Bus](pico-bus.md) for details.

## Atari BASIC

Copy [PICOBUS.LST](../sdk/PICOBUS.LST) as a binary file to a BASIC-accessible
drive. The example assumes D2. The listing contains ATASCII $9B line endings.
Use the [plain-text version](../sdk/picobus.bas.txt) for reading on a PC.

```basic
NEW
ENTER "D2:PICOBUS.LST"
RUN
```

The demo reads firmware identity and RT1 status from an idle system. Keep
lines 8000 onwards, replace lines 10–90 with your application and call
GOSUB 8000 once. The dispatcher indexes a table in D$ and calls a relocatable
6502 routine in C$. B$ reserves 130 bytes at B. Use PEEK(B+offset) and
POKE B+offset,value. Keep the reserved variables in the listing separate
from your program variables. The initialiser consumes the listing DATA and
changes the BASIC READ pointer. RESTORE your own data afterwards if needed.

```basic
10 GOSUB 8000
20 OP=2:GOSUB 8500
30 IF ST<>1 THEN PRINT "RT1 UNAVAILABLE":END
40 PRINT "CAPABILITIES ";PEEK(B+36)
50 PRINT "ACTIVE FLAGS ";PEEK(B+37)
60 END
```

Set OP to a catalogue ID. AL supplies A, AH supplies X for non-WF1 calls.
Use whole bytes from 0 to 255. ST=1 indicates accepted transport and header
checks. ST=0 denotes local rejection or validation failure. Other values are
OS status codes. Check service-specific state, counts and bounds separately.
A following call can overwrite the buffer. BASIC is best suited to controls
and status. Leave precisely timed music output to the Pico.

## Native 6502 generator

Run from the repository with PICO/tools on the Python import path. This example
emits one callable probe plus a minimal caller. Choose writable memory that
does not overlap your program, display or DOS.

```python
from asm6502 import ASM
import pico_protocol as api

a = ASM(0x4000)
a.a(0x20, 'api_rt_discover')
a.e(0x60)
api.bind(a, 0x6000, 130, 'rt_discover')
code = a.finish()
```

On return A=1 indicates an accepted response, otherwise ignore the buffer.
Registers and flags are scratch. Check $0303 for OS status. For SD writes
prepare the buffer before calling. Select only the routines you need.

## Extending the interface

1. Add firmware support and tests for success, busy, invalid fields and
   unsupported operations. Keep existing commands, lengths, directions,
   field semantics, versions and side effects stable. Allocate a new ID
   and wire operation for an incompatible change. Never recycle an old ID.
2. Define the wire in [pico_bus.py](../tools/pico_bus.py) and the public
   operation in [pico_protocol.py](../tools/pico_protocol.py). Update the
   capability map or document how the client detects absence safely.
3. Run `python PICO/tools/pico_protocol.py` to regenerate the catalogue,
   JSON, readable BASIC and ATASCII listing. Document payload offsets,
   session lifetime, recovery and minimum build here.
4. With py65 installed run `python PICO/tests/test_protocol.py` and
   `python PICO/tests/test_realtime.py`. Test both firmware variants
   and verify a previous client against the new firmware before release.

The CI contract locks the initial 60 descriptors and checks generated files,
6502 calls and BASIC bridge bytes. It cannot certify every firmware handler
or replace testing on an XEGS. Future revisions should retain historical
fixtures and add new compatibility cases with each feature.
