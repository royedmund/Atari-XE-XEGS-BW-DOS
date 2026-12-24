# Atari ↔ Pico programming guide

[VGASAA on VGA8 0.7.43](vgasaa.md) uses 93 for open, 94 for preset and source, and 95 for playback.

[VGAGAIA launch and routing on VGA8 0.7.42](vgagaia.md) uses operation 92.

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
    P <--> F["FWUP · check, status and confirmed update"]
    P <--> S["SD · FatFs /TRANSFER"]
    P <--> N["TCP/IP · Telnet, FTP, time, ping"]
    P <--> V["VGA · music and terminal displays"]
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
| 71, 73, 75–76 | VGA Telnet and tests | VGA build only |
| 78 | Set and verify the BW-DOS clock | [TIMESYNC.COM](#timesynccom) owns WF1 until close |
| 80–85 | VGA player screens, selection, VU and routing | VGA music build only |
| 86, 88 | ANSI Telnet and eight-colour palette | [VGA terminal](#ansi80-and-vga8) |
| 92 | VGAGAIA launch and external MIDI setup | [VGA8 0.7.42](vgagaia.md), confirm the physical routing first |
| 100–111 | VGA graphics GFX1 | [640 × 480 plotting](vga-gfx.md), VGA 0.7.38+; ID 111 needs 0.7.39 |
| 120–125 | MUS1 clip scheduler | [Media SDK](media-sdk.md), VGA 0.7.39+ |
| 130 | NETTERM local network console | [Media SDK](media-sdk.md), VGA 0.7.39+ |
| 90–91 | Firmware preflight and status | [PICOUPD.COM](#picoupdcom) requires exclusive maintenance access |

Start from idle. Use ID 2 for discovery. Byte 36 bits 0–5 advertise combined
player, RX, Wi-Fi, GAIA, GFX1 (VGA 0.7.38+) and MUS1 (VGA 0.7.39+) respectively. Byte 37 bits 0–2 indicate MIDI active,
Wi-Fi/session active and maintenance busy. The session bit also covers a VGA
display session. An unset bit means the operation cannot be assumed available.
The mask does **not** identify every optional device or earlier VGA builds.
Use the installed build profile, check each response and handle rejection.
On older firmware probe only at idle. A legacy dispatcher may close a session
on an unknown command. ID 1 returns version bytes 4, 5 and 7. Use this for
identification because some VGA screens retain an earlier hard-coded version.

### ANSI80 and VGA8

Use [RGB111 wiring](../experimental/VGA/wiring.md) for VGA 0.7.41 and 0.7.42.
ID 86 retains the 0.7.36 WF1 interface. ID 88 is a local diagnostic
requiring 0.7.37. IDs 72, 74 and 87 are retired and permanently reserved.
Their old WF1 launches (22, 24, 29) return an error. Key bytes are unaffected.

| ID | Binding | AUX1 | Transport |
|---|---|---|---|
| 86 | ansi_telnet | 28 | ANSI80.COM, Telnet with TTYPE ANSI and NAWS 80 × 25 |
| 88 | vga_palette | 30 | VGA8.COM, eight physical colour bars on 0.7.41 |

1. Start idle. Check the VGA build and version with ID 1. RT1 has no ANSI
   capability bit. Send one launch to $6D, command $71, AUX2 $58. The
   response is a 48-byte WF1 read. On rejection or missing mode 86 at byte
   7, close with 62 and report unavailable. Older releases can use 71/73.
2. The Pico owns parsing, font lookup, colour conversion, alternate screen,
   device replies and VGA scanout. The Atari sends host input and keys (77)
   and polls (60) inside the three-second lease. Alternate tag parity on
   every new request, including keys. Reuse the same tag for an OS retry.
   Check success and WF1 on each call. Byte 4 signals connection, byte 5
   selects the Atari status row (0–23) and bytes 8–47 carry its 40 cells.
   The VGA text never travels over SIO.
3. On SELECT or failure, close with 62 and restore the Atari screen. After
   a timeout, return to idle before reconnecting. Never replay typed keys.
   There is no persistent terminal state.

ID 88 requires no network connection. The Pico checks D1 and claims the
display, then draws eight bars on 0.7.41 (256 codes on the earlier RGB332 build). Byte 4 means the local session is ready.
Poll 60 to maintain the lease. Close with 62 on exit, including error paths.
Neither the screen nor the palette persists after close. The chart is
read-only. No raw pixel data travels over SIO.

The SDK helper `rgb111(index)` accepts 0–7 with R=1, G=2 and B=4 and returns a compatible GFX1 byte. Firmware 0.7.41 takes bits 2, 5 and 7 of the packet colour for GP10, GP11 and GP12 respectively.

The SDK helper `rgb332(r,g,b)` in pico_protocol.py takes unsigned byte
components. The GFX1 wire code is `R | G<<3 | B<<6` after nearest rounding
to 7, 7, 3 maxima respectively. Use SGR 38;2 or 48;2 on the Telnet host
for RGB. Indexed SGR 38;5 and 48;5 use xterm indices, a different ordering.

BASIC chart test with the SDK listing loaded. Hold SELECT to finish.

```basic
10 GOSUB 8000
20 OP=88:GOSUB 8500
30 IF ST<>1 THEN GOTO 80
40 IF PEEK(B+7)<>86 THEN GOTO 80
50 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 80
60 OP=60:GOSUB 8500
70 GOTO 30
80 OP=62:GOSUB 8500
90 END
```

Native clients can bind `api.bind(a, 0x6000, 48, 'ansi_telnet', 'vga_palette',
'net_poll', 'terminal_key', 'net_close')`. The
[6502 clients](../tools/build_term80.py) show the live keyboard loop.
This BASIC probe opens and closes ANSI80 without logging in. Run it only
from idle with the SDK listing loaded.

```basic
10 GOSUB 8000
20 OP=86:GOSUB 8500
30 IF ST<>1 THEN GOTO 60
40 IF PEEK(B+7)<>86 THEN GOTO 60
50 PRINT "ANSI VGA READY"
60 OP=62:GOSUB 8500
70 END
```

See the [terminal reference](../experimental/VGA/terminal.md) for supported
sequences, colour limits and commissioning.

### TIMESYNC.COM

Use **78** (`timesync`) to set and verify the Atari clock. Use **63**
(`time_sync`) only to request NTP inside an existing WF1 time session.
ID 78 is a blocking Atari routine, represented by `kind: composite` in the
JSON registry. Dispatch its steps through the SDK. Never send 78 as a wire
command. Existing wire descriptors retain their layout.

Start at idle with BW-DOS 1.5, CLOCK.SYS ON, WIFI.CFG and WF1 network time
support. Keep the OS frame clock running. The routine opens time mode (66),
requests sync (63), polls (60) up to 180 times at nine-frame intervals and
closes (62). It manages the WF1 tags itself. It validates the online row 8
timestamp at offset 16 in screen codes, including leap days and years
2024–2099. After a successful close it sets the six bytes at $0733 via
SETTD ($0708) and checks them via GETTD ($0706).

Native callers use `api.bind(a, 0x6000, 48, 'timesync')` and
`JSR api_timesync`. Reserve writable code and a separate 48-byte buffer.
The BASIC loader reserves TS$ (1,327 bytes) and TC for the relocated routine.
After GOSUB 8000, use this example in place of the demo body.

```basic
10 GOSUB 8000
20 OP=78:GOSUB 8500
30 IF ST<>1 THEN PRINT "CLOCK ERROR ";PEEK(B+6):END
40 PRINT PEEK(B);"/";PEEK(B+1);"/";2000+PEEK(B+2)
50 PRINT PEEK(B+3);":";PEEK(B+4);":";PEEK(B+5)
60 END
```

A or ST returns 1 on verified success. Bytes 0–5 hold binary day, month,
year minus 2000, hour, minute and second. On failure A or ST returns 0.
Read only byte 6 for the result code.

| Code | Meaning |
|---|---|
| 0 | Verified |
| 1 | BW-DOS signature or version mismatch |
| 2 | Clock vectors missing or readback mismatch. Check CLOCK.SYS. The time may already have changed |
| 3 | SIO, WF1 header or close failure |
| 4 | No usable time within the poll budget |
| 5 | Invalid calendar date or time |

### PICOUPD.COM

Run `D2:>TOOLS>PICOUPD` locally for an interactive update. Back up the
SD card, stage a compatible newer `/UPDATE/ATARISIO.UPD` on the physical
card and finish sharing before starting. Keep both devices powered.
The updater requires FWUP version 1 and flash-enabled A/B firmware.
See the [installation and recovery guide](pcsync-update.md).

| SDK ID | Native name | Wire command | Behaviour |
|---|---|---|---|
| 90 | fw_check | F ($46) | Request package preflight once from idle. Expect CHECKING, then poll 91 |
| 91 | fw_status | H ($48) | Return current state. During WRITING this also schedules the next programming step |

Both use AUX=0. Only the updater should poll during installation. Avoid
background status polling. RT1 discovery (2) is the passive probe.
Bind with `api.bind(a, 0x6000, 16, 'fw_check', 'fw_status')` and call
`JSR api_fw_check` or `JSR api_fw_status`. A=1 or ST=1 confirms a valid
reply. Check the state and error separately. On unsupported firmware or
a bad header, stop and ignore the buffer.

```basic
10 GOSUB 8000
20 OP=91:GOSUB 8500
30 IF ST<>1 THEN PRINT "FWUP UNAVAILABLE":END
40 PRINT "STATE ";PEEK(B+5);" ERROR ";PEEK(B+6)
50 PRINT "INSTALLED ";PEEK(B+8);".";PEEK(B+9);".";PEEK(B+10)
60 END
```

All four FWUP commands return a 16-byte SIO read frame with timeout 5.

| Bytes | Meaning |
|---|---|
| 0–4 | ASCII FWUP followed by binary 1 |
| 5 | 0 idle, 1 checking, 2 valid, 3 rejected, 4 writing, 5 staged, 6 failed |
| 6 | 0 OK, 1 file, 2 format, 3 version, 4 hash, 5 partition, 6 core, 7 flash, 8 verify, 9 disabled, 10 boot |
| 7 | Verified progress, 0–100 percent |
| 8–10 / 11–13 | Installed / candidate version, each a binary major, minor, patch triple |
| 14 / 15 | Flash enabled (1) or disabled (0) / reserved |

The RAM-resident updater uses `bind_updater` for two protected commands
with AUX1=$5A and AUX2=$A5. Neither has a BASIC operation ID.

1. Require VALID, zero error and progress, flash enabled and a strictly
   newer version. Only a fresh Y permits G ($47) to write the inactive slot.
   Any other key cancels before writing.
2. Poll H. Stop on errors, changed versions or decreasing progress.
   Require STAGED and 100% before J ($4A) requests a Pico restart.
   Never repeat G or J after uncertain acknowledgement.
3. Verify the new identity (1), idle FWUP status and installed version (91),
   then read D1 sector 1 before the Atari cold start. R retries verification
   only. A failed write stops automatic restart.

### VGA graphics GFX1

Use the [graphics programming reference](vga-gfx.md) for 640 × 480 plotting,
primitive and tile-row packets, ownership, errors and examples in Atari
BASIC and native 6502. This is a VGA 0.7.38 extension, with text added in 0.7.39.

### Media SDK

See [dual-screen MIDI clients](dual-midi.md) for GAIA and RD-6 ownership, display recovery and D4 snapshots.

The [media service reference](media-sdk.md) documents the new MUS1 real-time clip engine,
GFX1 canvas helpers and WF1 NETTERM network console, including BASIC and native bindings,
ownership, timing, safe retries and cleanup. No existing operation has been renumbered.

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

### Network and VGA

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

71/73 start 80×25/30 VGA Telnet. 75/76 start diagnostic screens. Verify byte 7 equals 86 on a VGA
session. These are managed terminal sessions. The available TCP/IP operations
do not expose arbitrary socket handles, and there is no arbitrary
VGA framebuffer access. GFX1 adds separate plotting operations. See the [terminal
guide](../experimental/VGA/terminal.md) and [Wi-Fi guide](wifi.md).

92 opens [VGAGAIA](vgagaia.md#atari-and-pico-exchange) and queues external device setup. Do not retry with 81 when 92 fails.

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
lines 7950 onwards, replace lines 10–90 with your application and call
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

### Follow a single call through the code

Try `LIST 10,90` first. At line 30, BASIC asks for operation 1. Follow
`GOSUB 8500` to 8512. The lookup address is `DP+14` because each entry
occupies 14 bytes. The first seven bytes specify the request and the
length of the expected reply signature. Up to seven more bytes hold
that signature. Compare the entry with the DATA at 10010.

Line 8550 passes six arguments to the code in `C$`. Read
[part 1 of the annotated disassembly](../atari/demos/mandelbrot/MANDEL.6502.txt)
beside [the USR generator](../tools/pico_protocol.py). The same 88 bytes
serve both examples. Look for `JSR $E459` where the OS takes over.
Back in BASIC, 8554 checks the OS result and 8560 compares the signature.
Line 50 can now print the version. Save any values you need before line
60 reuses the buffer.

To write a native equivalent, follow `bind` in the generator to
[`emit` in pico_bus.py](../tools/pico_bus.py). The
[assembler helper](../tools/asm6502.py) includes a short loop you can
work through by hand. For a larger example follow the
[Mandelbrot tutorial](../atari/demos/mandelbrot/README.md).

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

On return A=1 indicates an accepted response, otherwise ignore the buffer except for the error byte of ID 78.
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

The CI contract locks the 58 surviving original descriptors and checks generated files,
6502 calls and BASIC bridge bytes. It cannot certify every firmware handler
or replace testing on an XEGS. Future revisions should retain historical
fixtures and add new compatibility cases with each feature.

[VGA8DIAG hardware test](vga8diag.md) covers WF1 startup and GFX1 fallback on VGA 0.7.42.

### 0.7.41 Atari applications

The [MIDI display refresh rules](vga-gfx.md#music-applications-on-0741) apply to the music clients. VGA terminals and test patterns keep the WF1 command and status formats. On error the client saves DSTATS before sending the existing close command and shows the original hexadecimal status on composite. A status of 01 with a session failure indicates an unexpected reply. Use VGA8DIAG to test the video path. VGAMUSIC and VGAMULTI print any startup failure through the DOS editor before installing their meter display. No application changes the firmware.
