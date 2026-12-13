# RMT MIDI — native Atari tracker development

Reference: [RASTER Music Tracker 1.36] (GPL-3.0), original by Radek Štěrba
(Raster/C.P.U.), continued by Vin Samuel, Peter Dell and contributors.
Pinned upstream: https://github.com/raster-atari-org/RASTER-Music-Tracker/tree/166605b7ecd588a3aa1ead3aff6271b45c2beb2a
Format: https://github.com/raster-atari-org/RASTER-Music-Tracker/blob/166605b7ecd588a3aa1ead3aff6271b45c2beb2a/doc/rmt_format.md
Drivers: https://github.com/raster-atari-org/RASTER-Music-Tracker/blob/166605b7ecd588a3aa1ead3aff6271b45c2beb2a/doc/rmt_tracker_drivers.md
Legacy MIDI chart: https://github.com/raster-atari-org/RASTER-Music-Tracker/blob/166605b7ecd588a3aa1ead3aff6271b45c2beb2a/doc/midi.txt

The complete editor is a host C++/Java program; its 6502 driver runs on
an Atari or emulator and generates POKEY registers. It is not an Atari
editor that can simply be rebuilt with an alternative output port.
Keep its proven tracker workflow (song order, patterns, instrument,
volume, tempo), but design the native MIDI editor separately for 64 KiB
XL/XE/XEGS and BW-DOS. Preserve original credits; any reuse of GPL-3.0
upstream code must include its applicable license, notices, and corresponding
source. This initial independent tool imports the documented format; no
upstream code, binaries, songs, or assets are distributed in this directory.

## Phase 0 — RMT compatibility preview (implemented)

`rmt-preview.mjs` uses Node.js with no external packages. It parses the
first binary-load segment of RMT4/RMT8 format 1, track pointers, song order,
pauses, track jumps, speed changes, instrument and volume. It converts
the logical note events to SMF format 0, one channel per source voice,
default MIDI note offset 36 (upstream MIDI chart), 1ms tick resolution,
PAL 50Hz default or NTSC 60Hz approximation, and stops at the first
revisited song line. Original file untouched; output must not exist.
It is a deliberately approximate arrangement, not authentic RMT playback.

```powershell
node .\PICO\rmt-midi\rmt-preview.mjs --self-test
node .\PICO\rmt-midi\rmt-preview.mjs .\MYSONG.RMT .\MYSONG.MID 50
```

Copy the result to the Pico SD /MIDI directory and play using the existing
MIDIPICO player. No firmware update. Check player file-size and event limits
before playback. Use music you have permission to convert.
Optional fourth argument is a JSON object mapping source instrument
numbers 0–63 to GM program numbers 0–127 (zero-based), e.g. {"0":80,"1":33}.
Without it source instrument index is used directly, NOT a POKEY timbre
translation. Volume 0 releases notes, volume-only events approximate CC11,
notes otherwise sustain until retrigger or end. POKEY envelopes,
filters, distortion, vibrato, portamento, stereo panning, instrument
speed and custom tuning are not translated. The initial tool discards
partial row events on an early end marker; exact driver semantics and
subsong selection remain future work. Finite row/time/event limits and
invalid pointers prevent unbounded parsing. No RMT format 2 support.

Source-level self-test and upstream read-only smoke checks executed during
implementation (not a native Atari/emulator/SC-55 playback test):

- legacy/rmt_128/asm_src/simple/easy.rmt: 4 voices, 64 rows, 70 events, 333 MIDI bytes
- legacy/rmt_128/asm_src/music.rmt: 4 voices, 128 rows, 717 events, 2889 MIDI bytes
- legacy/rmt_128/songs/examples/trackloops.rmt: 4 voices, 128 rows, 717 events, 2889 MIDI bytes
- legacy/rmt_128/songs/examples/speedchanges.rmt: 4 voices, 30 rows, 138 events, 604 MIDI bytes
- asm/Patch-16/music.rmt: 8 voices, 2480 rows, 14843 events, 58632 MIDI bytes

## Phase 1 — Native Atari editor (0.1 initial offline editor)

Candidate name RMTMIDI.XEX. Initial 4 visible tracks with track banks,
16 logical MIDI channels, 64-row patterns, note/instrument/volume/effect
columns, song order, keyboard cursor editing, pattern copy and paste,
start/stop/loop. Use original RMT note-entry workflow as a design reference.
Start with 4 tracks, 8 patterns; four-byte cells occupy 8192 bytes; measure
actual BW-DOS MEMLO/MEMTOP before assigning memory. No BASIC cartridge.
Keep the existing commissioned MIDIMON, PIANO, AXIOM and disk services.

## Phase 2 — Pico scheduler and storage (planned)

Compile patterns into standard MIDI for reuse of the current SD player
and tempo-aware SMF engine. Initially use the existing file transfer
workflow and reserve new firmware commands until a protocol audit.
A later upload/preview API should support bounded chunks, validation,
atomic activation, lease/stop/panic, and exclusive USB-core ownership.
Reuse R receive service for MIDI keyboard entry; do not assume simultaneous
RX capture and SD playback is supported. Reuse existing tracker telemetry
for playback position feedback where applicable (currently note samples,
not pattern positions). Native song files must preserve pattern/order and
instrument metadata, not just flattened MIDI. Use FAT temporary/backup
save semantics and do not modify live PICOHD images.

## Phase 3 — RMT import fidelity (planned)

Compare against the original driver for note range, early track ends,
speed changes, loops, instrument envelope and volume semantics. Add
per-instrument GM mapping and optional supported MIDI effect mappings.
Treat POKEY-specific timbres as a separate, non-equivalent sound source;
no claim that a GM module reproduces the original chip sound.

## RMTMIDI.XEX V0.1 — commissioning build

Build from the repository root (Node.js, no packages):

```powershell
node .\PICO\rmt-midi\build-rmt-midi.mjs --self-test
node .\PICO\rmt-midi\build-rmt-midi.mjs RMTMIDI.XEX
```

Output: 10,302 bytes. A matching commissioning binary is included at `PICO/rmt-midi/RMTMIDI.XEX`. The test executes the generated 6502 instructions in a minimal mocked CPU; no ANTIC, real Atari, BW-DOS or sound hardware has been tested. Use Altirra first with 64K and BASIC disabled, then a disposable BW-DOS disk or the existing IMPORT2 workflow. Fixed memory ranges: code $4000, pattern data $6000-$7FFF, screen $8000-$83FF, display list $8400-$841E. Check BW-DOS memory configuration before loading; the XEX loader writes these ranges before entry. ESC restores display registers and returns. No firmware change, no disk writes and no SIO commands.

Eight independent 64-row patterns, four tracks, 16 visible rows at a time. Each cell is four bytes: MIDI note ($FF empty), zero-based GM program 0–127, velocity 1–127 (default 100), reserved effect byte. Hexadecimal display. Controls: I/K row, J/L track, O/P pattern, Q/W octave (0–8), F/T program down/up, U/Y velocity down/up, SPACE clears note, ESC exits. Note keys Z S X D C V G B H N A M are chromatic C through B; entry advances one row. Default octave 4 (MIDI C4=$3C). Selection wraps. Patterns are volatile and lost on reload. No MIDI audition, playback, recording, saving, file export, effects, song order or MIDI keyboard input yet. The OFFLINE label is intentional. Next: native file export and Pico scheduler integration. The initial interface uses hex notes and unmodified key presses, not the full original RMT UI.
