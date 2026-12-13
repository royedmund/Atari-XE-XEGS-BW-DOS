# MIDIMON — original-style Pico SIO port

The original Atari 8-bit MIDIMON was released into the public domain in 2017
by Ivo van Poorten. Credit and the original welcome message are retained.
Upstream: https://github.com/ivop/midimuse/tree/c97d6200f2e80d2ec6dfe625739e0fe65f08b509/software/midimon

This is a separate application, not a replacement for the commissioned
raw-packet RX TEST 0.2 built by ../tools/build_midimon.py. Existing firmware,
disk images, and applications are unchanged.

## Build

Install MADS (https://github.com/tebe6502/Mad-Assembler), then from the
repository root in PowerShell:

```powershell
python .\PICO\midimon\build.py .\MIDISIO.XEX
```

Or specify the executable with `--mads "D:/Tools/mads.exe"`. The wrapper
checks the Atari XEX header, font, code location and RUNAD before publishing
the output. The test filename MIDISIO.XEX avoids overwriting the working
MIDIMON.XEX. Rename it only after physical commissioning.

## What is retained

- Original custom font (font.fnt copied unchanged from upstream), display
  list with Active Sense and System Clock indicators, and scrolling E: output.
- Original CIO macros, channel/note/number/controller/patch formatting,
  General MIDI tables, and original note octave convention (MIDI 60 = C5).
- Original readable Note On/Off, poly aftertouch, controller, patch,
  channel pressure, pitch-bend and system-message presentation.

## What changed

- The original M: handler at $6000, CIO concurrent mode and byte-by-byte
  reads are removed. No legacy serial handler is installed.
- sio.s talks to the existing RXM! v1 protocol (device $6D, command $52,
  64-byte reply; AUX1 0 discovery, 1 polling, 2 discard/stop).
  Firmware 0.4.2 introduced this protocol; later compatible versions can
  use the same application, without reflashing.
- Each USB-MIDI event has a CIN and up to three actual bytes. Dispatch
  complete packets, not padding or guessed running status. Note On with
  zero velocity is presented as OFF. System exclusive data are shown in
  packet-sized hexadecimal groups rather than an unbounded serial line.
  Active sensing and clock toggle the original indicators without scrolling.
- ESC stops capture and returns via RTS after restoring a standard E:
  screen, font and colour settings. R discards queued events. A lost or
  malformed packet counter change produces a warning. USB receive faults
  and invalid SIO replies display an error; ESC returns to DOS.
- Code begins at $4000; the display list starts at $3800 and font at $3C00.
  No direct POKEY programming, MIDI output, THRU, recording, disk writes or
  firmware changes. The monitor is not a lossless recorder: scrolling
  and SIO polling may overflow the finite Pico queue at high input rates.

## Commissioning checklist

1. Stop SD playback; use the known-good Pico receive firmware.
2. Transfer MIDISIO.XEX to a writable BW-DOS tools directory using the
   existing FAT TRANSFER/IMPORT2 workflow. Keep MIDIMON.XEX for comparison.
3. Launch MIDISIO.XEX. Verify original-looking monochrome text and the
   Active Sense/System Clock status line. Check that no SIO error appears.
4. Send notes, note-off/velocity zero, mod wheel (CC1), sustain (CC64),
   program change, aftertouch, channel pressure and pitch bend.
5. Send clock, start/continue/stop, active sense and a short SysEx.
   Ensure padding is not displayed and the indicators do not corrupt notes.
6. Test R and ESC, then run DIR and the existing player to verify DOS
   operation and release of the capture lease. Test an older/unsupported
   firmware only if a safe recovery path is available.

## Provenance and validation

main.s preserves the public-domain credit; cio.s and font.fnt are copied
unmodified from the original application directory (no separate asset
license notice was found there). The original handler.mid and XEX are not
included. Source adaptation reviewed against PICO/firmware/midi_rx.h,
midi_wire.h and PICO/docs/midimon-bw.md. MADS compilation, emulator and
physical Atari testing have not yet been performed.
