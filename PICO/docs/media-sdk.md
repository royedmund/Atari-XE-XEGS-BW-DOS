# PICO Media SDK · graphics, music and terminal

VGA development firmware **0.7.39**, Pico 2 W. This is an additive layer
of [PICO Bus 1.1](protocol.md), not a separate bus or a binary-compatible
FabGL port. The existing Atari SIO, USB-MIDI, Wi-Fi/lwIP, VGA PIO/DMA,
font and FAT services remain the hardware abstraction. No external
serial port, new pin assignments, DAC, ESP-IDF or PS/2 input is required.

## Architecture

| Layer | Graphics | Music | Terminal |
|---|---|---|---|
| Atari apps | MANDEL, shared panels | MIDISYN, MIDIDRUM, MIDISONG, MIDISFX | ANSI80, NETTERM |
| SDK helpers | Canvas | Event, clip_pages, score, drum_pattern | Terminal |
| Public SIO ABI | GFX1 | MUS1 | WF1 |
| Pico service | Primitives, tile rows, fonts | Timestamped clip scheduler | ANSI parser, local shell, TCP and ICMP |
| Existing drivers | VGA RGB111/PIO/DMA | USB MIDI, core 1 | CYW43/lwIP |

[Native builders](../tools/pico_media.py) are original, portable Python
helpers for generating packets and 6502 code. The shared operation
catalogue generates the machine-readable registry, native bindings
and Atari BASIC bridge. Python runs on the development host, not on
the Atari or Pico. Application-specific state belongs to clients.
The firmware validates all requests and owns time-critical work.

The architecture draws on ideas from [FabGL2](https://github.com/fdivitto/FabGL2)
(ESP32/ESP-IDF) and its examples. This implementation does not import
FabGL source, samples, screens, fonts or sound assets. It is a native
adaptation to MIDI instruments and the existing VGA/network stack.

| Reference application | Atari equivalent | Initial scope |
|---|---|---|
| [Synth](https://www.fabglib.org/app__synth.html) | MIDISYN | [GAIA three-tone temporary editor](dual-midi.md) using GSH and GFX1 |
| [DrumMachine](https://www.fabglib.org/app__drum_machine.html) | MIDIDRUM | Eight editable RD-6 16-step lanes, three velocities, swing and individual voice check |
| [Songs](https://www.fabglib.org/app__songs.html) | MIDISONG | Original text-score compiler and three playable melodies |
| [SoundChipSimulator](https://www.fabglib.org/app__sound_chip_simulator.html) | MIDISFX | Four original MIDI effects |
| [AnsiTerminal](https://www.fabglib.org/app__ansi_terminal.html) | ANSI80 | ANSI colours mapped to eight outputs |
| [NetworkTerminal](https://www.fabglib.org/app__network_terminal.html) | NETTERM | Local network console with ANSI Telnet |

See [application controls](../atari/media/README.md). No software PCM
synthesiser, SID emulation, complete FabGL GUI framework, native score
editor, patch persistence, drum recording/chaining or SSH terminal is
implemented by this initial media layer.

## GFX1 Canvas

See the [graphics service](vga-gfx.md) for operations 100–111, including
the new printable text operation. Text uses the existing 8×16 terminal
cell and font. The existing RGB111 two-colours-per-aligned-8-pixel
attribute limit still applies. GFX1 can coexist with MUS1; no other
foreground service owns the same resources concurrently.

## MUS1 · timestamped MIDI clips

A clip contains 1–144 MIDI channel messages, at nondecreasing absolute
millisecond offsets within a 50–60000 ms duration. An optional loop
restarts the clip. Atari performs composition and editing; Pico core 1
schedules the events using its local monotonic clock and the existing
USB-MIDI transport. Core 0 receives SIO requests. No FAT/flash writes
or Atari real-time interrupt handler are required.

Discovery: RT1 (ID 2) capability byte 36 bit 5, or MUS1 probe from idle.
Standard firmware and VGA firmware before 0.7.39 do not implement MUS1.
Do not probe an unknown firmware during other active sessions.

| SDK ID | Binding | SIO | AUX1 | AUX2 |
|---:|---|---|---:|---|
| 120 | music_probe | $76 read 16 | 0 | 0 |
| 121 | music_open | $76 read 16 | 1 | 0 |
| 122 | music_play | $76 read 16 | 2 | Generation (AH / X) |
| 123 | music_stop | $76 read 16 | 3 | 0 |
| 124 | music_close | $76 read 16 | 4 | 0 |
| 125 | music_load | $77 write 128 | Page 0–5 (AL / A) | 0 |

As elsewhere use device $6D, unit 1, OS timeout 2; all data blocks
carry the standard SIO checksum. Read controls validate the
five-byte signature. Native A=1 or BASIC ST=1 means the call was
accepted, not that queued work has completed.

### Status block

| Offset | Value |
|---:|---|
| 0–3 | ASCII MUS1 |
| 4 | ABI 1 |
| 5 | 0 no owner, 1 music lease held |
| 6 | 0 idle, 1 ready/loading, 2 queued, 3 playing, 4 done/stopped, 5 error |
| 7 | Existing USB state (1 ready / 3 done permit play) |
| 8 | Total clip message count |
| 9 | Received page mask, bit 0–5 |
| 10 | Number of processed messages |
| 11 | Generation |
| 12–13 | Elapsed milliseconds, little endian |
| 14–15 | Clip duration milliseconds, little endian |

### Upload page (128 bytes)

| Offset | Value |
|---:|---|
| 0 | Total message count (1–144) |
| 1 | Loop (0 or 1) |
| 2–3 | Duration ms, little endian |
| 4 | Generation (0–255) |
| 5–7 | Reserved, zero |
| 8–127 | Up to 24 five-byte events; unused tail zero |

Every page repeats the header. Start with page 0; other pages may
arrive in any order. Each event is time low, time high, MIDI status,
data 1, data 2. Status high nibble 8–14, data bytes 0–127; program change
and channel pressure require data 2=0. CC 1, 7, 10, 11, 71–74 only.
No SysEx, arbitrary controllers, bank select, sustain or MIDI mode
messages. Use the existing device-specific or SMF services for these.
Note On velocity zero is a release. A channel/key is owned at most once;
a repeated Note On releases the preceding note first.

### Client lifecycle, cancellation and safe retries

1. Probe idle; if owner=1, do not take over. Open queues USB MIDI
   enumeration if needed. Poll until USB is ready. Timeout or cancel on
   SELECT; do not upload or play when USB is disconnected/error.
2. Allocate a fresh generation (increment modulo 256) for each play.
   Upload all pages. Complete identical page retries are safe while
   loading. Invalid checksum, arguments, headers, nonzero tail or
   messages are rejected. Receive timeout is 250 ms; malformed requests
   do not arm playback.
3. Play requires every page, the matching generation and globally ordered
   timestamps. It atomically queues the clip; core 1 starts its timing
   at the next worker opportunity. Duplicate play of that generation
   cannot re-arm an already queued, playing or completed clip.
4. Poll 120 at least once per second. Each successful owning control
   or upload renews a three-second lease. Polling doesn't drive the
   notes. Use state/elapsed for display. Processing is bounded to
   eight due messages per worker batch; USB transport latency and
   simultaneous dense events affect timing. This is not a hard
   real-time deadline guarantee.
5. Stop requests cancellation; continue polling until no longer queued
   or playing. Close requests stop and waits up to 500 ms for cleanup.
   Both normal completion and stop release owned notes and reset touched
   pitch bends/modulation; program and other permitted CC changes are
   not restored. A loop releases remaining notes before the next cycle.
6. A lost lease initiates cancellation. A competing disk, terminal,
   maintenance or unrelated MIDI operation requests cleanup and receives
   NAK while active; retry after the worker stops. RT1 discovery and
   GFX1 remain compatible. RT1 player snapshots are not MUS1 telemetry.
   If close fails, poll/retry or allow lease expiry. If USB output
   fails, the service stops on error; cleanup is best effort, so stop
   or reset the external instrument if notes remain sounding. Reconnect
   USB when required. No persistent data is changed.

### RD-6 sequencer client

MIDIDRUM 2.0 uses all eight hardware voice keys from the
[RD-6 device profile](../devices/RD6.json). Its fixed receive channel
10 matches this project's cabling. The SDK helper `rd6_grid(lanes,
bpm, swing)` returns a 128-slot step-major editable grid, its MIDI
events and duration; `rd6_voices()` returns the profile label/key pairs.
Each of 16 steps carries eight Note On (0x99, velocity 55/92/120)
or Note Off (0x89, velocity 0) slots. MUS1 suppresses releases of
inactive keys and releases an active key before retriggering it,
on subsequent rests, Stop, completion or loop boundary. This enables
all eight lanes at every step in six pages without changing MUS1.
Unlike the generic score helper, it does not schedule a separate
short gate for each hit. The RD-6 is the percussion sound source;
no MIDI clock, start/stop, SysEx, SC-55 settings or internal pattern
storage is modified. See the [controls and setup](../atari/media/README.md#rd-6-setup-and-voice-grid).
Hardware velocity/accent response and audio remain unverified.

### Examples

Host-side score to pages (C4 = MIDI 60, channel index 1 = channel 2):

```python
from pico_media import score, clip_pages
events, duration = score("C4:4 E4:8 G4:8 C5:2", ch=1, program=4, bpm=120)
pages = clip_pages(events, duration, generation=1)
```

For native 6502, use `pico_protocol.bind(a, buffer, 128, 'music_probe',
'music_open', 'music_load', 'music_play', 'music_stop', 'music_close')`.
Each page is copied into the writable buffer before JSR; the page index
is passed in A and generation in X. Control replies overwrite the first
16 bytes. The complete machine-code examples and editable data are in
[build_media.py](../tools/build_media.py).

For BW-DOS Atari BASIC, ENTER [PICOBUS.LST](../sdk/PICOBUS.LST),
replace its initial demo lines 10–90, retain lines 8000 onward,
and use this one-shot channel 2 middle C. Run with a receiving MIDI
module connected. SELECT or the finite polling limit cancels waiting.

```basic
10 GOSUB 8000
20 OP=120:GOSUB 8500:IF ST<>1 THEN END
30 IF PEEK(B+5)<>0 THEN END
40 OP=121:GOSUB 8500:IF ST<>1 THEN GOTO 200
45 Q=0
50 OP=120:GOSUB 8500:IF ST<>1 THEN GOTO 200
55 Q=Q+1:IF Q>100 OR INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 200
60 IF PEEK(B+7)<>1 AND PEEK(B+7)<>3 THEN GOTO 50
70 FOR K=0 TO 127:POKE B+K,0:NEXT K
80 POKE B,2:POKE B+2,244:POKE B+3,1:POKE B+4,1
90 POKE B+10,145:POKE B+11,60:POKE B+12,90
100 POKE B+13,200:POKE B+15,129:POKE B+16,60
110 OP=125:AL=0:GOSUB 8500:IF ST<>1 THEN GOTO 200
120 OP=122:AH=1:GOSUB 8500:IF ST<>1 THEN GOTO 200
125 Q=0
130 OP=120:GOSUB 8500:IF ST<>1 THEN GOTO 200
135 Q=Q+1:IF Q>100 OR INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 200
140 IF PEEK(B+6)=2 OR PEEK(B+6)=3 THEN GOTO 130
200 OP=124:GOSUB 8500:END
```

The BASIC example is intended for the common bridge; actual Atari BASIC
interpreter testing is still required.

## WF1 network console

ID 130 starts a local network shell on VGA. It uses the existing WF1
read transaction ($71, AUX1=32, AUX2 sequence tag, 48-byte WF1 reply).
Subsequent poll/key/close are IDs 60/77/62, with normal duplicate-key
handling. Input from the remote host is rendered only, never interpreted
as a local shell command. See [terminal lifecycle and commands](../experimental/VGA/terminal.md).

## Testing

The host tests exercise the native clients on py65, the portable clip
scheduler, packet validation/ownership/checksums, GFX text/renderer,
and network command parser. The VGA workflow compiles the actual
Pico 2 W image. Bench testing of USB MIDI timing, VGA colour, actual
Wi-Fi connections, Atari BASIC and external synth response remains
required before making this the standard firmware.
