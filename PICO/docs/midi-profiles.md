# MIDI device profiles v1

[One JSON file per model](../devices) provides shared details for Python builders and the Pico. Use MIDIDEV.COM with Pico 2 W firmware 0.7.9. Install the matching Atari suite too. Older GAIA editors may refuse the new firmware.

| Key / profile ID | Device | Identity |
| --- | --- | --- |
| 1 | Roland GAIA SH-01 | Manual or exact match |
| 2 | Roland Sound Canvas SC-55 | Manual |
| 3 | Yamaha FB-01 | Manual |
| 4 | Yamaha EMT-10 | Manual |
| 5 | M-Audio Axiom 25 | Manual |
| 6 | Arturia MiniLab 3 | Manual |
| 7 | Behringer RD-6 | Manual |
| 8 | General MIDI Level 1 | Manual, JUKEBOX shortcut 5 |

Press a number to choose a model, C to clear or ESC to return to DOS. The Pico retains the selection for other apps in the session. Reset, disconnect or starting a fresh discovery clears it. A manual choice does not send MIDI or grant write access. It describes one target and does not route USB ports or set MIDI channels.

For discovery, connect one target with MIDI in and out. Stop playback and save any GAIA work first. RETURN replaces the GAIA session cache and undo history. The Pico sends F0 7E 7F 06 01 F7 and accepts the first valid identity reply. A silent device may still work manually. Photograph both hex rows for an unknown model along with its exact revision to help verify a future match. A manufacturer alone cannot distinguish models.

## Shared API

Use [PICO Bus](pico-bus.md) with a 76-byte reply buffer. Bind only the calls you need. The service uses SIO device $6D command $6C with GSH! version 1.

| Call | AUX1 / AUX2 | Effect |
| --- | --- | --- |
| profile_current | 16 / 0 | Read active profile |
| profile_select | 16 / X | Select registered model ID 1–126 |
| profile_clear | 16 / 127 | Clear |
| profile_discover | 15 / 0 | Start universal inquiry |
| profile_poll | 0 / 0 | Read session state without resending |

Check A=1, reply byte 7 matching the operation (15 for polling), state at 5 (1/2 pending, 3 complete, 4 error), length 59 at 8 and schema 1 at 10. Bound polling and handle busy/NAK without using stale data. See [selector source](../tools/build_mididev.py).

| Reply bytes | Meaning |
| --- | --- |
| 11 | Stable application profile ID, zero for no match |
| 12–13 | Little-endian flags, bits 0 through 14 in order keys, sound, cc, program, layers, gm, gs, drums, fm, awm, pads, mmc, sliders, clock, sequencer |
| 14 | DIN bit 0, USB bit 1. Model capabilities only |
| 15, 16–18 | Manufacturer length and MIDI ID bytes (length zero for vendor-neutral GM) |
| 19–21 | Keys, parts, tones. Zero means unspecified |
| 22–43, 44–53, 54–67 | Atari screen codes for name, role and SysEx protocol |
| 68 | Actual MIDI unit address, $FF if unavailable |

On unknown discovery only, bytes starting at 22 hold the raw identity packet (15 or 17 bytes according to manufacturer length). Profile ID, manufacturer ID, MIDI unit address and MIDI channel are separate. An active profile never authorises SysEx writes. GAIA temporary edits still require the dedicated verified capture path. Other protocol descriptions are metadata only.

## Development

From the repository root with Python, py65 and the project Pico SDK environment installed, regenerate after editing JSON and rebuild with PowerShell.

```powershell
python PICO/tools/midi_profiles.py
powershell -File .\PICO\tools\build_gaia.ps1 -Suite -Firmware
```

Commit the generated firmware/midi_profiles.inc with the JSON. Builds check for drift. The existing binary profile record is compiled in and cannot be changed by copying JSON to SD. Optional host-side `voice_notes` in RD6.json contains the labelled manufacturer MIDI note table; the SDK RD-6 grid builder reads it without changing the binary profile record or the identification ABI. Python builders use midi_profiles.load() keyed by filename stem. GAIA reads parameter definitions, AXIOM and PIANO use model metadata. New native apps can read profile_current and test flags without parsing files. Older apps without profile calls retain their behaviour.

Keep IDs stable. Copy a similar profile using an uppercase alphanumeric stem of up to eight characters. Use null identity and describe_only until documented family, member and address values are verified. Identity bytes are in wire order. The first selector page fits nine models. Update tests for any new identity match and check against the physical instrument before enabling device-specific operations.
